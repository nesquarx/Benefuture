"""Crash-safe, resumable local MLX LLM batch runner for Life Image micro-tasks (LI.133).

Supports every batch schema in the repository (`domain_refine_events`, `source_statement`,
`source_depth`, `hetus_match`, `candidate_event_rarity`, `candidate_event_relevance`,
`statement_rewrite`, `blind`, `final_match`, and generic header/task batches) with:
- Exact task validator checking (`lifeimage.*`) and validator-guided retry feedback
- Variant-aware determinism (`variant == 0` -> temp=0.0; `variant >= 1` -> seeded temp>0)
- Crash-safe `--resume` reading existing valid lines in the answers JSONL
- Sidecar `.metrics.json` telemetry (sec/task, tok/s, peak memory, retries)
- Explicit `"model": "local-mlx:<short_name>"` tagging
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import canonical as can
from lifeimage import domain_refine_events as dre
from lifeimage import event_rarity as er
from lifeimage import event_relevance as ev_rel
from lifeimage import final_match as fm
from lifeimage import sf_depth
from lifeimage import sf_hetus
from lifeimage import source_first as sf
from lifeimage import statement_rewrite as sr
from lifeimage import style_diversity as sd
from lifeimage import validate as val
from lifeimage.render.basemap import load_cards, load_fine

DEFAULT_MODEL_ID = os.environ.get("LIFEIMAGE_LOCAL_MODEL", "mlx-community/Qwen3.6-35B-A3B-4bit")
DEFAULT_API_BASE = os.environ.get("LIFEIMAGE_LOCAL_LLM_URL", "")

MAX_TOKENS_BY_TASK = {
    "domain_refine_events": 1600,
    "blind": 1400,
    "final_match": 1100,
    "candidate_event_rarity": 1200,
    "source_depth": 450,
    "hetus_match": 350,
    "source_statement": 350,
    "candidate_event_relevance": 350,
    "statement_rewrite": 450,
}


def short_model_tag(model_id: str) -> str:
    """Return canonical `local-mlx:<short>` model identifier."""
    if model_id.startswith("local-mlx:"):
        return model_id
    leaf = model_id.rstrip("/").split("/")[-1].lower()
    leaf = re.sub(r"[^a-z0-9._-]+", "-", leaf).strip("-")
    return f"local-mlx:{leaf}"


def local_snapshot_path(model_id: str = DEFAULT_MODEL_ID) -> Path | None:
    """Resolve `model_id` to an offline snapshot directory if cached locally, else None."""
    local_dir = Path(model_id)
    if local_dir.is_dir():
        has_cfg = (local_dir / "config.json").is_file()
        has_weights = any(local_dir.glob("*.safetensors")) or (local_dir / "weights.npz").is_file()
        return local_dir if (has_cfg and has_weights) else None
    try:
        from huggingface_hub import snapshot_download
        snap = Path(snapshot_download(model_id, local_files_only=True))
        has_cfg = (snap / "config.json").is_file()
        has_weights = any(snap.glob("*.safetensors")) or (snap / "weights.npz").is_file()
        return snap if (has_cfg and has_weights) else None
    except Exception:
        return None


def model_cached_locally(model_id: str = DEFAULT_MODEL_ID) -> bool:
    """Return True iff `model_id` is a local directory with config/weights or cached in HF hub cache."""
    return local_snapshot_path(model_id) is not None


class GenerationBackend(Protocol):
    """Minimal generation interface for local MLX or test doubles."""

    def generate_json(
        self,
        messages: list[dict[str, str]],
        *,
        temp: float,
        max_tokens: int,
        seed: int,
    ) -> tuple[str, int]:
        """Return `(raw_text, output_token_count)`."""


class MlxBackend:
    """In-process Apple Silicon MLX backend via `mlx_lm`."""

    def __init__(self, model_id: str = DEFAULT_MODEL_ID, *, local_files_only: bool = False):
        import mlx.core as mx
        from mlx_lm import load

        self.mx = mx
        self.model_id = model_id
        snap = local_snapshot_path(model_id) if local_files_only else None
        if local_files_only and snap is None:
            raise FileNotFoundError(
                f"MLX model {model_id!r} is not cached locally. "
                f"Download in host Terminal via: hf download {model_id}"
            )
        t0 = time.perf_counter()
        self.model, self.tokenizer = load(str(snap) if snap is not None else model_id)
        self.load_seconds = time.perf_counter() - t0

    def generate_json(
        self,
        messages: list[dict[str, str]],
        *,
        temp: float,
        max_tokens: int,
        seed: int,
    ) -> tuple[str, int]:
        from mlx_lm import generate
        from mlx_lm.sample_utils import make_sampler

        self.mx.random.seed(int(seed))
        try:
            prompt = self.tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=False,
            )
        except TypeError:
            prompt = self.tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
            )
        sampler = make_sampler(temp=float(temp), top_p=0.92 if temp > 0 else 1.0)
        raw = generate(
            self.model,
            self.tokenizer,
            prompt=prompt,
            max_tokens=int(max_tokens),
            sampler=sampler,
            verbose=False,
        )
        tok_count = len(self.tokenizer.encode(raw))
        return raw, tok_count

    def peak_gb(self) -> float:
        return round(self.mx.get_peak_memory() / (1024 ** 3), 3)


class ServerPausedError(RuntimeError):
    """Raised when the local LLM supervisor is intentionally paused to free RAM."""


class OpenAiCompatBackend:
    """HTTP client backend targeting the shared local `mlx_lm.server` OpenAI-compatible API."""

    def __init__(self, base_url: str = "http://127.0.0.1:8080/v1", model_id: str = DEFAULT_MODEL_ID, *, timeout: int = 300):
        self.base_url = base_url.rstrip("/")
        self.model_id = model_id
        self.timeout = int(timeout)
        self.load_seconds = 0.0

    def generate_json(
        self,
        messages: list[dict[str, str]],
        *,
        temp: float,
        max_tokens: int,
        seed: int,
    ) -> tuple[str, int]:
        import urllib.error
        import urllib.request

        payload = json.dumps({
            "model": self.model_id,
            "messages": messages,
            "temperature": float(temp),
            "top_p": 0.92 if temp > 0 else 1.0,
            "max_tokens": int(max_tokens),
            "seed": int(seed),
            "chat_template_kwargs": {"enable_thinking": False},
        }).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        opener = (
            urllib.request.build_opener(urllib.request.ProxyHandler({}))
            if self.base_url.startswith(("http://127.0.0.1", "http://localhost", "http://[::1]"))
            else urllib.request.build_opener()
        )
        try:
            with opener.open(req, timeout=self.timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            err_body = err.read().decode("utf-8", "replace")
            if err.code == 503 and "server_paused" in err_body:
                raise ServerPausedError("Local LLM server is paused to free RAM") from err
            raise
        content = body["choices"][0]["message"]["content"]
        ntok = int((body.get("usage") or {}).get("completion_tokens") or max(1, len(content.split())))
        return content, ntok


def strip_thinking(raw: str) -> str:
    """Strip any `<think>...</think>` reasoning blocks emitted by local models."""
    text = re.sub(r"<think>.*?</think>", "", raw, flags=re.S | re.I)
    return re.sub(r"<think>.*$", "", text, flags=re.S | re.I).strip()


def extract_json_object(raw: str) -> dict:
    """Parse the first balanced JSON object from raw model text (stripping any `<think>` blocks)."""
    text = strip_thinking(raw)
    if "```" in text:
        for chunk in text.split("```"):
            c = chunk.strip()
            if c.startswith("json"):
                c = c[4:].strip()
            if c.startswith("{"):
                text = c
                break
    start = text.find("{")
    if start < 0:
        raise ValueError("no JSON object opening brace found")
    depth = 0
    in_str = False
    escape = False
    for idx in range(start, len(text)):
        ch = text[idx]
        if escape:
            escape = False
            continue
        if ch == "\\" and in_str:
            escape = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if in_str:
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return json.loads(text[start : idx + 1])
    return json.loads(text[start:])


@dataclass
class ValidationContext:
    """Cached canonical card IDs loaded once per batch run."""

    coarse_ids: set[str]
    fine_ids: set[str]

    @classmethod
    def load_default(cls, root: Path = ROOT) -> ValidationContext:
        coarse = load_cards(root / "data/coarse/seed_v3.jsonl")
        fine = load_fine(root / "data/fine/fine_v1.jsonl")
        fine_ids = {c["id"] for c in fine}
        for rel_prop in (
            root / "data/library/li130/promotion_proposals.jsonl",
            root / "data/library/local_loop/domain_proposals_local.jsonl",
        ):
            if not rel_prop.exists():
                continue
            for line in rel_prop.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                did = str(row.get("domain_id") or "")
                if did.startswith("f."):
                    fine_ids.add(did)
        return cls(
            coarse_ids={c["id"] for c in coarse},
            fine_ids=fine_ids,
        )


def _copy_task_echo_fields(ans: dict, task: dict, model_tag: str) -> dict:
    """Ensure immutable envelope echo keys match header/task without touching semantic judgements."""
    out = dict(ans)
    out["task_id"] = task["task_id"]
    out["task_type"] = task["task_type"]
    out["input_hash"] = task["input_hash"]
    out["variant"] = task["variant"]
    out["prompt_version"] = task["prompt_version"]
    out["model"] = model_tag
    return out


def validate_task_answer(
    ans: dict,
    task: dict,
    header: dict,
    ctx: ValidationContext,
) -> dict:
    """Validate one parsed answer against its exact task_type schema."""
    tt = task["task_type"]
    pv = int(task.get("prompt_version") or header.get("prompt_version") or 1)
    model_expected = header["model"]

    if ans.get("model") != model_expected:
        raise val.ValidationError(f"model {ans.get('model')!r} != {model_expected!r}")
    for key in ("task_id", "task_type", "input_hash", "variant", "prompt_version"):
        if ans.get(key) != task.get(key):
            raise val.ValidationError(f"{key} {ans.get(key)!r} != {task.get(key)!r}")
    if ans.get("verdict") not in task.get("allowed_verdicts", []):
        raise val.ValidationError(f"verdict {ans.get('verdict')!r} not in {task.get('allowed_verdicts')}")

    if tt == "domain_refine_events":
        return dre.validate_answer(ans, task, coarse_ids=ctx.coarse_ids, fine_ids=ctx.fine_ids)
    if tt == "source_statement":
        return sf.validate_draft(ans, task)
    if tt == "source_depth":
        return sf_depth.validate_answer(ans, task)
    if tt == "hetus_match":
        return sf_hetus.validate_answer(ans, task)
    if tt == "candidate_event_rarity":
        return er.validate_answer(ans, task)
    if tt == "candidate_event_relevance":
        return ev_rel.validate_answer(ans, task)
    if tt == "statement_rewrite":
        return sr.validate_rewrite_answer(ans, task)
    if tt == "blind":
        return val.validate_blind_answer(ans, ids=ctx.coarse_ids | ctx.fine_ids, version=pv)
    if tt == "final_match":
        return fm.validate_final_match_answer(ans, task)

    # Generic fallback for simple verdicts (e.g. fine_audit)
    reason = ans.get("reason")
    if not isinstance(reason, str) or not reason.strip() or "\n" in reason:
        raise val.ValidationError("reason must be a non-empty single line")
    return ans


def _build_initial_messages(header: dict, task: dict) -> list[dict[str, str]]:
    prefix = header["prefix"]
    style_cue = sd.style_directive_for_task(task["task_id"], task["task_type"])
    payload = {
        "task_id": task["task_id"],
        "task_type": task["task_type"],
        "prompt_version": task["prompt_version"],
        "input_hash": task["input_hash"],
        "variant": task["variant"],
        "allowed_verdicts": task["allowed_verdicts"],
        "model": header["model"],
        "input": task["input"],
    }
    cue_inline = f"Variation Cue: {' '.join(style_cue.split())} " if style_cue else ""
    user_msg = (
        f"{cue_inline}"
        "Answer ONLY with a single valid JSON object (no markdown fences, no commentary) "
        "satisfying every instruction above for this task:\n"
        + json.dumps(payload, ensure_ascii=False)
    )
    return [
        {"role": "system", "content": prefix},
        {"role": "user", "content": user_msg},
    ]


def _task_seed(task: dict, attempt: int) -> int:
    raw = f"{task['task_id']}:{task.get('variant', 0)}:{attempt}".encode("utf-8")
    return int(hashlib.sha256(raw).hexdigest()[:8], 16)


def _load_existing_valid(
    answers_path: Path,
    tasks_by_id: dict[str, dict],
    header: dict,
    ctx: ValidationContext,
) -> dict[str, dict]:
    existing: dict[str, dict] = {}
    if not answers_path.exists():
        return existing
    for line in answers_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            ans = json.loads(line)
            tid = ans.get("task_id")
            if tid in tasks_by_id:
                validate_task_answer(ans, tasks_by_id[tid], header, ctx)
                existing[tid] = ans
        except Exception:
            continue
    return existing


def run_batch(
    batch_path: Path,
    answers_path: Path,
    *,
    backend: GenerationBackend,
    ctx: ValidationContext | None = None,
    max_retries: int = 3,
    resume: bool = True,
    max_tokens: int | None = None,
    model_tag: str | None = None,
) -> dict:
    """Run one Life Image batch JSONL and write validated answers in task order.

    Returns a telemetry dict that is also saved to `<answers_path>.metrics.json`.
    """
    batch_path = Path(batch_path)
    answers_path = Path(answers_path)
    answers_path.parent.mkdir(parents=True, exist_ok=True)
    ctx = ctx or ValidationContext.load_default()

    lines = [json.loads(l) for l in batch_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not lines or lines[0].get("kind") != "header":
        raise ValueError(f"{batch_path} missing header line")
    header = lines[0]
    tasks = lines[1:]
    if model_tag is not None:
        header = dict(header, model=model_tag)
    effective_model = header["model"]

    tasks_by_id = {t["task_id"]: t for t in tasks}
    resumed = _load_existing_valid(answers_path, tasks_by_id, header, ctx) if resume else {}

    t_start = time.perf_counter()
    first_pass_ok = 0
    retried_ok = 0
    total_tokens = 0
    errors: list[dict] = []
    ordered_answers: list[dict | None] = [resumed.get(t["task_id"]) for t in tasks]

    # Write partial/resumed lines atomically via append or full flush after each new answer
    partial_path = answers_path.with_suffix(".partial.jsonl")
    if resumed:
        partial_path.write_text(
            "".join(can.canonical_json(a) + "\n" for a in ordered_answers if a is not None),
            encoding="utf-8",
        )

    for idx, task in enumerate(tasks):
        if ordered_answers[idx] is not None:
            continue
        tt = task["task_type"]
        tok_limit = int(max_tokens or MAX_TOKENS_BY_TASK.get(tt, 1000))
        variant = int(task.get("variant") or 0)
        messages = _build_initial_messages(header, task)
        last_err = ""
        solved = None
        for attempt in range(max_retries + 1):
            temp = 0.0 if (variant == 0 and attempt == 0) else min(0.6, 0.25 + 0.1 * attempt)
            seed = _task_seed(task, attempt)
            raw, ntok = backend.generate_json(messages, temp=temp, max_tokens=tok_limit, seed=seed)
            total_tokens += ntok
            try:
                parsed = extract_json_object(raw)
                parsed = _copy_task_echo_fields(parsed, task, effective_model)
                validated = validate_task_answer(parsed, task, header, ctx)
                solved = validated
                if attempt == 0:
                    first_pass_ok += 1
                else:
                    retried_ok += 1
                break
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                messages.append({"role": "assistant", "content": raw})
                extra_hint = ""
                if tt == "candidate_event_rarity":
                    extra_hint = (
                        "\nReminder: reason must be one line with NO digits (write numbers as words), "
                        "no %, no URLs; for relation='superset' ensure low >= 1.0 and factor >= 1.0 "
                        "(use 'subset' if smaller, or 'no_basis' if uncertain)."
                    )
                messages.append({
                    "role": "user",
                    "content": (
                        f"Your previous JSON failed validation: {last_err}{extra_hint}\n"
                        "Return ONLY the corrected single JSON object."
                    ),
                })

        if solved is None:
            errors.append({"task_id": task["task_id"], "error": last_err})
            continue

        ordered_answers[idx] = solved
        with partial_path.open("a", encoding="utf-8") as fh:
            fh.write(can.canonical_json(solved) + "\n")
            fh.flush()
            os.fsync(fh.fileno())

    completed = [a for a in ordered_answers if a is not None]
    if len(completed) == len(tasks):
        answers_path.write_text(
            "".join(can.canonical_json(a) + "\n" for a in completed),
            encoding="utf-8",
        )
        if partial_path.exists():
            partial_path.unlink()
    elif completed:
        # Preserve valid completed subset so `--resume` never loses progress
        answers_path.write_text(
            "".join(can.canonical_json(a) + "\n" for a in completed),
            encoding="utf-8",
        )

    elapsed = time.perf_counter() - t_start
    newly_done = first_pass_ok + retried_ok
    metrics = {
        "batch": str(batch_path),
        "answers": str(answers_path),
        "model": effective_model,
        "load_seconds": round(float(getattr(backend, "load_seconds", 0.0)), 3),
        "tasks_total": len(tasks),
        "tasks_resumed": len(resumed),
        "tasks_newly_completed": newly_done,
        "tasks_completed": len(completed),
        "first_pass_valid": first_pass_ok,
        "retried_valid": retried_ok,
        "failed": len(errors),
        "errors": errors,
        "elapsed_seconds": round(elapsed, 3),
        "sec_per_task": round(elapsed / newly_done, 3) if newly_done else 0.0,
        "output_tokens": total_tokens,
        "tok_per_s": round(total_tokens / elapsed, 2) if elapsed > 0 and total_tokens else 0.0,
        "peak_gb": float(backend.peak_gb()) if hasattr(backend, "peak_gb") else 0.0,
    }
    metrics_path = answers_path.with_name(answers_path.name + ".metrics.json")
    metrics_path.write_text(json.dumps(metrics, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return metrics


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Run a Life Image JSONL batch on local Apple Silicon MLX.")
    ap.add_argument("batch", type=Path, help="Input batch JSONL path")
    ap.add_argument("answers", type=Path, help="Output answers JSONL path")
    ap.add_argument("--model-id", default=DEFAULT_MODEL_ID, help="HuggingFace MLX model id")
    ap.add_argument("--max-retries", type=int, default=3, help="Validator-guided retries per task")
    ap.add_argument("--max-tokens", type=int, default=None, help="Override max output tokens per task")
    ap.add_argument("--no-resume", action="store_true", help="Ignore existing answers and rerun all tasks")
    ap.add_argument("--local-only", action="store_true", help="Fail fast unless model weights are cached locally")
    ap.add_argument("--api-base", default=DEFAULT_API_BASE, help="Shared OpenAI-compatible URL (e.g. http://127.0.0.1:8080/v1)")
    ap.add_argument("--use-header-model", action="store_true", help="Keep header model string instead of local-mlx:<model>")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.api_base:
        backend: GenerationBackend = OpenAiCompatBackend(args.api_base, args.model_id)
    else:
        backend = MlxBackend(args.model_id, local_files_only=args.local_only)
    tag = None if args.use_header_model else short_model_tag(args.model_id)
    metrics = run_batch(
        args.batch,
        args.answers,
        backend=backend,
        max_retries=args.max_retries,
        resume=not args.no_resume,
        max_tokens=args.max_tokens,
        model_tag=tag,
    )
    print(json.dumps(metrics, indent=2, sort_keys=True))
    return 0 if metrics["failed"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
