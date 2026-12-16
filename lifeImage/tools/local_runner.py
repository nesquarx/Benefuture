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
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import canonical as can
from lifeimage import domain_refine_events as dre
from lifeimage import event_rarity as er
from lifeimage import event_relevance as ev_rel
from lifeimage import event_statement_lint as esl
from lifeimage import final_match as fm
from lifeimage import sf_depth
from lifeimage import sf_hetus
from lifeimage import source_first as sf
from lifeimage import statement_rewrite as sr
from lifeimage import style_diversity as sd
from lifeimage import validate as val
from lifeimage.fine.cards import upstream as fine_upstream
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
    fine_to_coarse: dict[str, dict[str, float]] = field(default_factory=dict)

    @classmethod
    def load_default(cls, root: Path = ROOT) -> ValidationContext:
        coarse = load_cards(root / "data/coarse/seed_v3.jsonl")
        coarse_ids = {c["id"] for c in coarse if str(c.get("id") or "").startswith("c.")}
        fine = load_fine(root / "data/fine/fine_v1.jsonl")
        fine_ids = {c["id"] for c in fine}
        fine_to_coarse: dict[str, dict[str, float]] = {}
        for c in fine:
            ups = {p: float(w) for p, w in fine_upstream(c) if p in coarse_ids and float(w) > 0}
            if ups:
                fine_to_coarse[c["id"]] = ups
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
                    ups = {
                        str(k): float(v)
                        for k, v in (row.get("upstream") or {}).items()
                        if k in coarse_ids and isinstance(v, (int, float)) and not isinstance(v, bool) and float(v) > 0
                    }
                    if ups and did not in fine_to_coarse:
                        fine_to_coarse[did] = ups
        return cls(
            coarse_ids=coarse_ids,
            fine_ids=fine_ids,
            fine_to_coarse=fine_to_coarse,
        )


_NUM_WORDS_0_19 = (
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen",
    "eighteen", "nineteen",
)
_NUM_TENS = {20: "twenty", 30: "thirty", 40: "forty", 50: "fifty", 60: "sixty", 70: "seventy", 80: "eighty", 90: "ninety"}


def _int_to_words(n: int) -> str:
    if n < 0:
        return "several"
    if n < 20:
        return _NUM_WORDS_0_19[n]
    if n < 100:
        t, r = divmod(n, 10)
        return _NUM_TENS[t * 10] if r == 0 else f"{_NUM_TENS[t * 10]}-{_NUM_WORDS_0_19[r]}"
    return "many"


def _sanitize_rarity_reason(text: str) -> str:
    """Collapse to a single line and convert digits/% into digit-free prose when no URLs exist."""
    s = " ".join((text or "").split()).strip()
    if not s:
        return s
    if not re.search(r"\d|%", s):
        return s
    if re.search(r"https?://|www\.", s, re.I):
        return s

    def _mult_sub(m: re.Match[str]) -> str:
        val_n = int(m.group(1))
        if val_n == 2:
            return "twice"
        if val_n == 3:
            return "three times"
        return f"{_int_to_words(val_n)} times"

    s = re.sub(r"\b(\d+)x\b", _mult_sub, s, flags=re.I)
    s = re.sub(
        r"\b(\d+(?:\.\d+)?)\s*%",
        lambda m: f"{_int_to_words(round(float(m.group(1))))} per hundred",
        s,
    )
    s = re.sub(r"\b(\d+)\.\d+\b", lambda m: _int_to_words(int(m.group(1))), s)
    s = re.sub(r"\b(\d+)\b", lambda m: _int_to_words(int(m.group(1))), s)
    s = re.sub(r"[%\d]+", "", s)
    return " ".join(s.split()).strip()


def _normalize_weights_map(weights: dict[str, float]) -> dict[str, float]:
    pos = {k: float(v) for k, v in weights.items() if float(v) > 0}
    if not pos:
        return {}
    tot = sum(pos.values())
    normed = {k: round(v / tot, 6) for k, v in sorted(pos.items())}
    diff = round(1.0 - sum(normed.values()), 6)
    if diff != 0:
        top_k = max(normed, key=lambda k: (normed[k], k))
        normed[top_k] = round(normed[top_k] + diff, 6)
    return normed


_PROPER_OR_TITLE_WORDS = frozenset({
    "American", "British", "Chinese", "Indian", "Japanese", "Korean", "French", "German",
    "Spanish", "Italian", "Russian", "African", "European", "Asian", "Tibetan", "Coptic",
    "Byzantine", "Buddhist", "Christian", "Islamic", "Hindu", "Jewish", "Sikh", "Roman",
    "Greek", "Latin", "English", "Arabic", "Turkish", "Persian", "Celtic", "Kyrgyz", "Uyghur",
    "Doctor", "Professor", "Sergeant", "Captain", "Major", "General", "Senator", "Mayor",
    "Judge", "Minister", "President", "Chief", "Director",
})


def _normalize_role_opening_and_focus(statement: str, focus: str) -> tuple[str, str]:
    s = str(statement or "")
    foc = str(focus or "")
    m_role = re.match(r"^(A|An|The)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3})\b(.*)$", s)
    if m_role and foc:
        role_phrase = m_role.group(2)
        words = role_phrase.split()
        if (
            not any(w in _PROPER_OR_TITLE_WORDS for w in words)
            and foc.strip().lower() == role_phrase.lower()
        ):
            role_low = role_phrase.lower()
            s = f"{m_role.group(1)} {role_low}{m_role.group(3)}"
            foc = role_low
        else:
            w2 = words[0]
            foc_head = foc.strip().split()[0].lower() if foc.strip() else ""
            if w2 not in _PROPER_OR_TITLE_WORDS and foc_head == w2.lower():
                w2_low = w2.lower()
                rest_words = " ".join(words[1:])
                s = f"{m_role.group(1)} {w2_low}{(' ' + rest_words) if rest_words else ''}{m_role.group(3)}"
                if foc.lower().startswith(w2_low):
                    foc = w2_low + foc[len(w2_low):]

    def _fix_a_an(m: re.Match[str]) -> str:
        full = m.group(0)
        word = m.group(1)
        nxt = word.lower()
        if (
            nxt[0] in "aeiou"
            and not nxt.startswith(esl._A_VOWEL_OK_PREFIXES)
            and not word.isupper()
            and len(nxt) >= 2
        ):
            art = "An" if full[0] == "A" else "an"
            return f"{art} {word}"
        return full

    s = esl._A_BEFORE_VOWEL_RE.sub(_fix_a_an, s)
    if foc and foc not in s:
        m_f = re.search(rf"\b{re.escape(foc)}\b", s, re.I) or re.search(re.escape(foc), s, re.I)
        if m_f:
            foc = m_f.group(0)
    return s, foc


def _fix_vocab_id(tid: str, coarse_ids: set[str], fine_ids: set[str]) -> str:
    all_vocab = coarse_ids | fine_ids
    if tid in all_vocab:
        return tid
    if tid.startswith("c."):
        alt = f"f.{tid[2:]}"
        if alt in fine_ids:
            return alt
    elif tid.startswith("f."):
        alt = f"c.{tid[2:]}"
        if alt in coarse_ids:
            return alt
    return tid


def _normalize_parsed_answer(ans: dict, task: dict, ctx: ValidationContext) -> dict:
    """Apply safe, deterministic vocabulary & formatting hygiene before validation."""
    out = dict(ans)
    tt = task.get("task_type")
    pv = int(task.get("prompt_version") or 1)
    allowed = list(task.get("allowed_verdicts") or [])

    if out.get("verdict") is None and len(allowed) == 1:
        out["verdict"] = allowed[0]

    if tt == "domain_refine_events" and out.get("verdict") != "reject":
        coarse_ids = ctx.coarse_ids
        fine_ids = ctx.fine_ids
        all_vocab = coarse_ids | fine_ids

        # 1. Upstream hygiene: map f.* or c.<fine_slug> to canonical c.* parents, or drop invalid only if >=1 valid remains
        up = out.get("upstream")
        if isinstance(up, dict) and up:
            old_confs = out.get("upstream_confidences") if isinstance(out.get("upstream_confidences"), dict) else None
            new_up: dict[str, float] = {}
            new_confs: dict[str, float] = {}
            unresolved_invalid = False
            for uid, raw_w in up.items():
                if not isinstance(raw_w, (int, float)) or isinstance(raw_w, bool) or float(raw_w) <= 0:
                    continue
                w_val = float(raw_w)
                c_val = old_confs.get(uid) if old_confs else None
                if uid in coarse_ids:
                    new_up[uid] = new_up.get(uid, 0.0) + w_val
                    if c_val is not None:
                        new_confs[uid] = float(c_val)
                else:
                    f_alt = f"f.{uid[2:]}" if str(uid).startswith("c.") else str(uid)
                    parents = ctx.fine_to_coarse.get(f_alt)
                    if parents:
                        ptot = sum(parents.values()) or 1.0
                        for pk, pw in parents.items():
                            new_up[pk] = new_up.get(pk, 0.0) + w_val * (pw / ptot)
                            if c_val is not None and pk not in new_confs:
                                new_confs[pk] = float(c_val)
                    else:
                        unresolved_invalid = True
            if new_up and (not unresolved_invalid or len(new_up) >= 1):
                out["upstream"] = _normalize_weights_map(new_up)
                if old_confs is not None:
                    cleaned_c = {k: round(float(new_confs[k]), 4) for k in out["upstream"] if k in new_confs}
                    if len(cleaned_c) == len(out["upstream"]):
                        out["upstream_confidences"] = cleaned_c
                    else:
                        out["upstream_confidences"] = {
                            k: float(new_confs.get(k, min(old_confs.values(), default=0.82)))
                            for k in out["upstream"]
                        }

        # 2. typed_parents hygiene: remap c.<fine> <-> f.<coarse> exact swaps and drop unknown IDs if valid non-upstream remain
        tps = out.get("typed_parents")
        if isinstance(tps, list):
            cleaned_tps: list[dict[str, Any]] = []
            seen_tp_ids: set[str] = set()
            for tp in tps:
                if not isinstance(tp, dict):
                    continue
                tid = _fix_vocab_id(str(tp.get("id") or ""), coarse_ids, fine_ids)
                if tid in all_vocab and tid not in seen_tp_ids:
                    seen_tp_ids.add(tid)
                    tp_copy = dict(tp)
                    tp_copy["id"] = tid
                    cleaned_tps.append(tp_copy)
            up_keys = set(out.get("upstream") or {})
            has_valid_sidelink = (
                bool(cleaned_tps)
                and (pv < 4 or any(tp["id"] not in up_keys for tp in cleaned_tps))
            )
            if has_valid_sidelink:
                out["typed_parents"] = cleaned_tps

        # 3. candidate_events[*].implied_domains hygiene
        c_events = out.get("candidate_events")
        if isinstance(c_events, list):
            new_events: list[Any] = []
            for ev in c_events:
                if not isinstance(ev, dict):
                    new_events.append(ev)
                    continue
                ev_copy = dict(ev)
                if isinstance(ev_copy.get("statement"), str) and isinstance(ev_copy.get("focus"), str):
                    s_norm, f_norm = _normalize_role_opening_and_focus(ev_copy["statement"], ev_copy["focus"])
                    ev_copy["statement"] = s_norm
                    ev_copy["focus"] = f_norm
                imp = ev_copy.get("implied_domains")
                if isinstance(imp, list):
                    cleaned_imp: list[str] = []
                    seen_imp: set[str] = set()
                    for raw_id in imp:
                        if not isinstance(raw_id, str):
                            continue
                        fixed_id = _fix_vocab_id(raw_id, coarse_ids, fine_ids)
                        if fixed_id in all_vocab and fixed_id not in seen_imp:
                            seen_imp.add(fixed_id)
                            cleaned_imp.append(fixed_id)
                    ev_copy["implied_domains"] = cleaned_imp
                new_events.append(ev_copy)
            out["candidate_events"] = new_events

    elif tt == "candidate_event_rarity":
        if isinstance(out.get("reason"), str):
            out["reason"] = _sanitize_rarity_reason(out["reason"])
        picks = out.get("picks")
        if isinstance(picks, list):
            new_picks: list[Any] = []
            for pk in picks:
                if isinstance(pk, dict) and isinstance(pk.get("reason"), str):
                    pk_copy = dict(pk)
                    pk_copy["reason"] = _sanitize_rarity_reason(pk["reason"])
                    new_picks.append(pk_copy)
                else:
                    new_picks.append(pk)
            out["picks"] = new_picks

    return out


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
    partial_path = answers_path.with_suffix(".partial.jsonl")
    resumed: dict[str, dict] = {}
    if resume:
        resumed = _load_existing_valid(answers_path, tasks_by_id, header, ctx)
        for tid_p, ans_p in _load_existing_valid(partial_path, tasks_by_id, header, ctx).items():
            resumed.setdefault(tid_p, ans_p)

    t_start = time.perf_counter()
    first_pass_ok = 0
    retried_ok = 0
    total_tokens = 0
    errors: list[dict] = []
    ordered_answers: list[dict | None] = [resumed.get(t["task_id"]) for t in tasks]

    # Write partial/resumed lines atomically via append or full flush after each new answer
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
        base_messages = _build_initial_messages(header, task)
        messages = list(base_messages)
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
                parsed = _normalize_parsed_answer(parsed, task, ctx)
                validated = validate_task_answer(parsed, task, header, ctx)
                solved = validated
                if attempt == 0:
                    first_pass_ok += 1
                else:
                    retried_ok += 1
                break
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"
                extra_hint = ""
                if tt == "candidate_event_rarity":
                    extra_hint = (
                        "\nReminder: reason must be one line with NO digits (write numbers as words), "
                        "no %, no URLs; for relation='superset' ensure low >= 1.0 and factor >= 1.0; "
                        "if high/low > 10.0 or a sibling factor is outside [0.1, 10.0], tighten the band, "
                        "change relation ('subset'/'superset'), or return verdict='no_basis'."
                    )
                elif tt == "domain_refine_events":
                    nbr_ids = [
                        str(n.get("id"))
                        for n in ((task.get("input") or {}).get("fine_neighbors") or [])[:12]
                        if isinstance(n, dict) and n.get("id")
                    ]
                    nbr_txt = ", ".join(nbr_ids) if nbr_ids else "(none)"
                    extra_hint = (
                        f"\nReminder: ONLY use exact c.* IDs from the coarse catalog in the system prompt "
                        f"or exact f.* IDs from input.fine_neighbors (e.g. [{nbr_txt}]); NEVER invent c.* IDs."
                    )
                messages = [
                    *base_messages,
                    {"role": "assistant", "content": raw},
                    {
                        "role": "user",
                        "content": (
                            f"Your previous JSON failed validation: {last_err}{extra_hint}\n"
                            "Return ONLY the corrected single JSON object."
                        ),
                    },
                ]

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
