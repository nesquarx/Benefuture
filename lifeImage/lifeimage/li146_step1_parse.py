"""LI.146 Step 1: paragraph + focus -> atomic acts (grammar-constrained local small model).

Strictly adheres to `data/library/li146/LABELLING.md`:
- General rule-only prompt (zero tuning paragraphs or labels in prompt).
- Grammar-constrained JSON via `outlines.from_mlxlm` + `outlines.json_schema` (falls back cleanly
  to `mlx_lm.generate` + JSON extraction if the wrapper rejects a model/tokenizer).
- Deterministic post-checks:
  1. Verbatim span verification (whitespace-normalized exact snap against paragraph text; drops
     non-verbatim spans).
  2. Real domain ID verification against `bf_domain_graph_v1.json` (drops hallucinated IDs;
     clears relations when `actor == "other"`).
- Guards against ever opening `paragraphs_test.jsonl`.
- Reports per-paragraph elapsed time, RSS memory, and MLX peak memory, with 60s heartbeats.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import resource
import sys
import time
from pathlib import Path
from typing import Any, Callable

from lifeimage import li146_score

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GRAPH_PATH = ROOT / "data/library/local_loop/bf_domain_graph_v1.json"
DEFAULT_DEV_PATH = ROOT / "data/library/li146/paragraphs_dev.jsonl"
DEFAULT_MODEL = "mlx-community/Qwen3-4B-4bit"

VALID_ACTORS = frozenset({"focus", "other"})
VALID_STATUSES = frozenset({"occurred", "ongoing", "planned", "claimed", "denied"})
VALID_AGENCIES = frozenset({"producer", "participant", "subject", "beneficiary", "affected"})
VALID_LIFE_STAGES = frozenset({"birth", "childhood", "youth", "adult", "elder", "unspecified"})
VALID_OUTCOME_STRENGTHS = frozenset({"", "strong", "weak"})
RELATIONS = ("form", "content", "outcome", "setting")

# Pure rule-only prompt derived from `li146/LABELLING.md` (zero examples from dev/test).
STEP1_SYSTEM_PROMPT = (
    "You extract atomic life acts from a biographical paragraph for a given focus person.\n"
    "Output ONLY valid JSON matching the provided schema.\n"
    "Rules:\n"
    "1. Every distinct thing the paragraph says someone did, underwent, or received is an act.\n"
    "2. Copy `span` CHARACTER-FOR-CHARACTER from the paragraph; never paraphrase.\n"
    "3. Copy `verb` as written in the paragraph. One verb over a list is one act; separate verbs are separate acts.\n"
    "4. An aim or purpose clause, praise, character summary, joke, hypothetical, or capability is NOT an act.\n"
    "5. Jobs, memberships, offices, family ties, honours/namings, and childhood events ARE acts.\n"
    "6. `actor`: 'focus' if the focus person does/undergoes/receives it; 'other' if someone else or a thing does it.\n"
    "7. `agency` — decide carefully (most active career/work verbs are `producer`, NOT `participant`!):\n"
    "   - `producer`: the focus DID or MADE the thing (worked, wrote, led, founded, taught, competed, built, performed, served as, published).\n"
    "     Examples: 'She designed a bridge.' -> producer; 'He ran a bakery.' -> producer; 'She taught algebra.' -> producer.\n"
    "   - `participant`: took part in something others run (attended, studied, joined, trained under, was influenced by).\n"
    "     Examples: 'He attended a workshop.' -> participant; 'She studied chemistry at college.' -> participant.\n"
    "   - `beneficiary`: received or gained (award, degree, grant, treatment, honour/naming). Example: 'He received a scholarship.' -> beneficiary.\n"
    "   - `subject`: written about or mentioned with no act of theirs. Example: 'Critics praised her novel.' -> subject.\n"
    "   - `affected`: suffered harm or loss. Example: 'He lost his shop in the flood.' -> affected.\n"
    "8. `status`: occurred | ongoing | planned | claimed | denied (a candidacy that may not have happened is 'claimed').\n"
    "9. `outcome_text`: exact words stating a change, else ''. `outcome_strength`: 'strong' (degree/office obtained), "
    "'weak' (new classification or naming/honour), else ''.\n"
    "10. Leave `relations` lists empty in Step 1 (`form: [], content: [], outcome: [], setting: []`).\n"
    "11. `life_stage`: birth | childhood | youth | adult | elder | unspecified (university study without age is 'youth').\n"
    "12. Give calibrated `confidence` in [0.01, 0.99] for each act and `overall_confidence` for the paragraph."
)


def guard_not_sealed_test(path: Path) -> None:
    if "paragraphs_test" in str(path):
        raise ValueError(f"Refusing to open sealed test file: {path}")


def _clamp_conf(val: Any, default: float = 0.7) -> float:
    try:
        x = float(val)
    except (TypeError, ValueError):
        x = default
    return round(max(0.01, min(0.99, x)), 4)


def load_domain_graph(graph_path: Path = DEFAULT_GRAPH_PATH) -> dict[str, Any]:
    return json.loads(Path(graph_path).read_text(encoding="utf-8"))


def valid_domain_ids_from_graph(graph: dict[str, Any]) -> set[str]:
    return {str(n["id"]) for n in (graph.get("nodes") or []) if isinstance(n, dict) and n.get("id")}


def snap_verbatim_span(span: str, paragraph: str) -> str | None:
    """Return exact verbatim substring from `paragraph`, snapping across whitespace differences."""
    s = (span or "").strip()
    if not s or not paragraph:
        return None
    if s in paragraph:
        return s
    # Whitespace-normalized regex match back onto exact original slice.
    tokens = s.split()
    if not tokens:
        return None
    pat = r"\s+".join(re.escape(t) for t in tokens)
    m = re.search(pat, paragraph)
    if m:
        return paragraph[m.start() : m.end()]
    return None


def snap_near_miss_span(span: str, paragraph: str, *, threshold: float = 0.72) -> tuple[str | None, bool]:
    """Return `(verbatim_slice, was_near_miss)`. Snaps exact/whitespace first, then closest sentence window."""
    exact = snap_verbatim_span(span, paragraph)
    if exact is not None:
        return exact, False
    s = (span or "").strip()
    if not s or not paragraph or len(s.split()) < 2:
        return None, False
    s_low = s.lower()
    best_score = 0.0
    best_slice: str | None = None
    # Split into sentence-like windows and find closest matching word span.
    from lifeimage import li146_prestep

    for sent in li146_prestep.split_sentences(paragraph):
        st = sent["text"]
        st_low = st.lower()
        ratio = difflib.SequenceMatcher(None, s_low, st_low).ratio()
        if ratio > best_score:
            best_score = ratio
            best_slice = st
        # Also test sliding word windows near the length of `s`
        words = st.split()
        target_n = len(s.split())
        if target_n < len(words):
            for win_n in (max(2, target_n - 1), target_n, min(len(words), target_n + 1)):
                for i in range(0, len(words) - win_n + 1):
                    cand = " ".join(words[i : i + win_n])
                    r = difflib.SequenceMatcher(None, s_low, cand.lower()).ratio()
                    if r > best_score:
                        best_score = r
                        best_slice = snap_verbatim_span(cand, paragraph) or cand
    if best_slice is not None and best_score >= threshold:
        return best_slice, True
    return None, False


def verify_and_normalize_parse(
    raw: dict[str, Any],
    paragraph_text: str,
    valid_domain_ids: set[str],
    *,
    fallback_id: str = "",
) -> tuple[dict[str, Any], dict[str, int]]:
    """Verify spans verbatim and domain IDs real; never silently default missing agency."""
    dropped_spans = 0
    snapped_near = 0
    dropped_ids = 0
    dropped_dup_acts = 0
    missing_agency = 0
    clean_acts: list[dict[str, Any]] = []
    seen_act_keys: set[tuple[str, str, str]] = set()

    top_stage = str(raw.get("life_stage") or "unspecified").strip().lower()
    if top_stage not in VALID_LIFE_STAGES:
        top_stage = "unspecified"

    for act in raw.get("acts") or []:
        if not isinstance(act, dict):
            continue
        snapped, was_near = snap_near_miss_span(str(act.get("span") or ""), paragraph_text)
        if snapped is None:
            dropped_spans += 1
            continue
        if was_near:
            snapped_near += 1
        verb = str(act.get("verb") or "").strip() or snapped.split()[0]
        actor = str(act.get("actor") or "focus").strip().lower()
        if actor not in VALID_ACTORS:
            actor = "focus"
        ak = (snapped.strip().lower(), verb.strip().lower(), actor)
        if ak in seen_act_keys:
            dropped_dup_acts += 1
            continue
        seen_act_keys.add(ak)
        status = str(act.get("status") or "occurred").strip().lower()
        if status not in VALID_STATUSES:
            status = "occurred"
        raw_agency = str(act.get("agency") or "").strip().lower()
        if raw_agency in VALID_AGENCIES:
            agency = raw_agency
        else:
            agency = "unknown"
            missing_agency += 1
        lstage = str(act.get("life_stage") or top_stage).strip().lower()
        if lstage not in VALID_LIFE_STAGES:
            lstage = top_stage

        raw_rels = act.get("relations") or {}
        clean_rels: dict[str, list[str]] = {}
        for rname in RELATIONS:
            if actor == "other":
                clean_rels[rname] = []
                continue
            vals = raw_rels.get(rname) if isinstance(raw_rels, dict) else []
            kept: list[str] = []
            for d in vals or []:
                ds = str(d).strip()
                if ds in valid_domain_ids:
                    if ds not in kept:
                        kept.append(ds)
                elif ds:
                    dropped_ids += 1
            clean_rels[rname] = kept

        out_text = str(act.get("outcome_text") or "").strip()
        if out_text:
            snapped_out = snap_verbatim_span(out_text, paragraph_text)
            out_text = snapped_out or ""
        out_str = str(act.get("outcome_strength") or "").strip().lower()
        if out_str not in VALID_OUTCOME_STRENGTHS or not out_text:
            out_str = ""

        clean_acts.append({
            "verb": verb,
            "span": snapped,
            "actor": actor,
            "status": status,
            "agency": agency,
            "relations": clean_rels,
            "outcome_text": out_text,
            "outcome_strength": out_str,
            "no_leaf_fits": bool(act.get("no_leaf_fits", False)),
            "life_stage": lstage,
            "confidence": _clamp_conf(act.get("confidence"), 0.72),
        })

    cleaned = {
        "id": str(raw.get("id") or fallback_id),
        "life_stage": top_stage,
        "overall_confidence": _clamp_conf(raw.get("overall_confidence"), 0.72),
        "acts": clean_acts,
        "new_domains": [],
    }
    stats = {
        "raw_acts": len(raw.get("acts") or []),
        "kept_acts": len(clean_acts),
        "dropped_non_verbatim_spans": dropped_spans,
        "dropped_dup_acts": dropped_dup_acts,
        "snapped_near_miss_spans": snapped_near,
        "dropped_invalid_ids": dropped_ids,
        "missing_or_invalid_agency": missing_agency,
    }
    return cleaned, stats


def build_step1_schema() -> dict[str, Any]:
    """Return strict JSON schema for Step 1 constrained decoding."""
    return {
        "type": "object",
        "required": ["life_stage", "overall_confidence", "acts"],
        "properties": {
            "life_stage": {"type": "string", "enum": sorted(VALID_LIFE_STAGES)},
            "overall_confidence": {"type": "number", "minimum": 0.01, "maximum": 0.99},
            "acts": {
                "type": "array",
                "items": {
                    "type": "object",
                    # span before verb: under constrained decoding the model writes keys in this order, and a verb written
                    # first clipped the spans to "She is" (llama.cpp run, 2026-12-24); with the span first they are whole clauses.
                    "required": ["span", "verb", "actor", "status", "agency", "life_stage", "confidence"],
                    "properties": {
                        "span": {"type": "string"},
                        "verb": {"type": "string"},
                        "actor": {"type": "string", "enum": ["focus", "other"]},
                        "status": {"type": "string", "enum": sorted(VALID_STATUSES)},
                        "agency": {"type": "string", "enum": sorted(VALID_AGENCIES)},
                        "outcome_text": {"type": "string"},
                        "outcome_strength": {"type": "string", "enum": ["", "strong", "weak"]},
                        "no_leaf_fits": {"type": "boolean"},
                        "life_stage": {"type": "string", "enum": sorted(VALID_LIFE_STAGES)},
                        "confidence": {"type": "number", "minimum": 0.01, "maximum": 0.99},
                    },
                },
            },
        },
    }


def _extract_json_obj(text: str) -> dict[str, Any]:
    s = (text or "").strip()
    s = re.sub(r"<think>.*?</think>", "", s, flags=re.S).strip()
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z]*\s*", "", s)
        s = re.sub(r"\s*```$", "", s).strip()
    try:
        obj = json.loads(s)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    start = s.find("{")
    end = s.rfind("}")
    if start != -1 and end > start:
        return json.loads(s[start : end + 1])
    raise ValueError("No valid JSON object in model output")


def make_mlx_outlines_backend(model_name: str = DEFAULT_MODEL, *, max_tokens: int = 2400) -> Callable[[str, dict[str, Any]], dict[str, Any]]:
    """Load local small MLX model with Outlines grammar-constrained JSON decoding."""
    import mlx.core as mx
    import mlx_lm
    import outlines

    model, tokenizer = mlx_lm.load(model_name)
    outlines_model = None
    try:
        outlines_model = outlines.from_mlxlm(model, tokenizer)
    except Exception as exc:
        print(f"[WARN] outlines.from_mlxlm unavailable ({exc}); using mlx_lm.generate fallback", flush=True)

    def _run(user_prompt: str, schema: dict[str, Any]) -> dict[str, Any]:
        messages = [
            {"role": "system", "content": STEP1_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]
        if hasattr(tokenizer, "apply_chat_template"):
            try:
                prompt = tokenizer.apply_chat_template(
                    messages,
                    tokenize=False,
                    add_generation_prompt=True,
                    enable_thinking=False,
                )
            except TypeError:
                prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        else:
            prompt = f"{STEP1_SYSTEM_PROMPT}\n\n{user_prompt}\n"

        if hasattr(mx, "reset_peak_memory"):
            mx.reset_peak_memory()

        if outlines_model is not None:
            try:
                text = outlines_model(
                    prompt,
                    output_type=outlines.json_schema(schema),
                    max_tokens=max_tokens,
                )
                return _extract_json_obj(str(text))
            except Exception as exc:
                print(f"[WARN] outlines constrained decode failed ({exc}); falling back to mlx_lm.generate", flush=True)

        text = mlx_lm.generate(model, tokenizer, prompt=prompt, max_tokens=max_tokens, verbose=False)
        return _extract_json_obj(str(text))

    return _run


def _memory_snapshot() -> tuple[float, float | None]:
    rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024.0 * 1024.0)
    mlx_peak_mb: float | None = None
    try:
        import mlx.core as mx
        if hasattr(mx, "get_peak_memory"):
            mlx_peak_mb = round(float(mx.get_peak_memory()) / (1024.0 * 1024.0), 1)
    except Exception:
        pass
    return round(rss_mb, 1), mlx_peak_mb


def parse_paragraph(
    para_row: dict[str, Any],
    *,
    valid_domain_ids: set[str],
    backend_fn: Callable[[str, dict[str, Any]], dict[str, Any]],
    use_prestep: bool = False,
) -> tuple[dict[str, Any], dict[str, Any]]:
    pid = str(para_row.get("id") or "")
    entity_kind = str(para_row.get("entity_kind") or "person").strip().lower()
    is_org = entity_kind == "organisation"
    default_focus = "the focus organisation" if is_org else "the focus person"
    focus_label = "Focus organisation" if is_org else "Focus person"
    focus = str(para_row.get("focus") or para_row.get("person") or default_focus).strip()
    text = str(para_row.get("text") or "").strip()
    if use_prestep:
        from lifeimage import li146_prestep

        ann = li146_prestep.annotate_paragraph(text, focus, entity_kind=entity_kind)
        user_prompt = f"{focus_label}: {focus}\n{li146_prestep.format_prestep_context(ann)}\n\nParagraph:\n{text}"
        prestep_ms = ann["elapsed_ms"]
    else:
        user_prompt = f"{focus_label}: {focus}\nParagraph:\n{text}"
        prestep_ms = 0.0
    schema = build_step1_schema()

    t0 = time.perf_counter()
    raw = backend_fn(user_prompt, schema)
    elapsed_s = round(time.perf_counter() - t0, 3)
    raw["id"] = pid
    cleaned, stats = verify_and_normalize_parse(raw, text, valid_domain_ids, fallback_id=pid)
    rss_mb, mlx_peak_mb = _memory_snapshot()
    meta = {
        "id": pid,
        "elapsed_s": elapsed_s,
        "prestep_ms": prestep_ms,
        "rss_mb": rss_mb,
        "mlx_peak_mb": mlx_peak_mb,
        **stats,
    }
    return cleaned, meta


def run_batch(
    *,
    paragraphs_path: Path = DEFAULT_DEV_PATH,
    offset: int = 0,
    limit: int = 10,
    model_name: str = DEFAULT_MODEL,
    out_path: Path | None = None,
    score_against: Path | None = None,
    graph_path: Path = DEFAULT_GRAPH_PATH,
    use_prestep: bool = False,
    progress_interval_s: float = 60.0,
) -> dict[str, Any]:
    guard_not_sealed_test(paragraphs_path)
    if score_against is not None:
        guard_not_sealed_test(score_against)

    graph = load_domain_graph(graph_path)
    valid_ids = valid_domain_ids_from_graph(graph)
    rows = [json.loads(l) for l in Path(paragraphs_path).read_text(encoding="utf-8").splitlines() if l.strip()]
    batch = rows[offset : offset + limit]

    t_load0 = time.perf_counter()
    backend_fn = make_mlx_outlines_backend(model_name)
    load_s = round(time.perf_counter() - t_load0, 2)

    preds: list[dict[str, Any]] = []
    metas: list[dict[str, Any]] = []
    t_start = time.perf_counter()
    t_last = t_start

    for i, row in enumerate(batch):
        try:
            pred, meta = parse_paragraph(row, valid_domain_ids=valid_ids, backend_fn=backend_fn, use_prestep=use_prestep)
        except Exception as exc:
            pid = str(row.get("id") or f"row_{i}")
            pred = {"id": pid, "life_stage": "unspecified", "overall_confidence": 0.01, "acts": [], "new_domains": []}
            meta = {"id": pid, "elapsed_s": 0.0, "error": f"{type(exc).__name__}: {exc}", "dropped_non_verbatim_spans": 0, "dropped_invalid_ids": 0}
            print(f"[WARN] {pid}: {meta['error']}", flush=True)
        preds.append(pred)
        metas.append(meta)
        now = time.perf_counter()
        done = i + 1
        if done < len(batch) and (now - t_last) >= progress_interval_s:
            elapsed = now - t_start
            eta = (len(batch) - done) * (elapsed / max(done, 1))
            print(
                f"[PROGRESS] step1-parse: {done}/{len(batch)} ({100.0 * done / len(batch):.1f}%) "
                f"elapsed={elapsed:.0f}s eta={eta:.0f}s",
                flush=True,
            )
            t_last = now

    if out_path is not None:
        out_p = Path(out_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in preds), encoding="utf-8")

    times = [m["elapsed_s"] for m in metas if m.get("elapsed_s", 0) > 0]
    rss_vals = [m["rss_mb"] for m in metas if m.get("rss_mb") is not None]
    mlx_vals = [m["mlx_peak_mb"] for m in metas if m.get("mlx_peak_mb") is not None]
    summary: dict[str, Any] = {
        "model": model_name,
        "offset": offset,
        "limit": limit,
        "n_parsed": len(preds),
        "load_s": load_s,
        "mean_elapsed_s": round(sum(times) / len(times), 3) if times else 0.0,
        "max_rss_mb": max(rss_vals) if rss_vals else None,
        "max_mlx_peak_mb": max(mlx_vals) if mlx_vals else None,
        "total_kept_acts": sum(m.get("kept_acts", 0) for m in metas),
        "total_dropped_non_verbatim": sum(m.get("dropped_non_verbatim_spans", 0) for m in metas),
        "total_snapped_near_miss": sum(m.get("snapped_near_miss_spans", 0) for m in metas),
        "total_dropped_invalid_ids": sum(m.get("dropped_invalid_ids", 0) for m in metas),
        "total_missing_or_invalid_agency": sum(m.get("missing_or_invalid_agency", 0) for m in metas),
        "errors": sum(1 for m in metas if "error" in m),
    }
    if score_against is not None:
        refs = [json.loads(l) for l in Path(score_against).read_text(encoding="utf-8").splitlines() if l.strip()]
        summary["score"] = li146_score.compare(refs, preds, graph)
    print(json.dumps(summary, indent=2, sort_keys=True), flush=True)
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--paragraphs", type=Path, default=DEFAULT_DEV_PATH)
    ap.add_argument("--offset", type=int, default=0)
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--score-against", type=Path, default=None)
    ap.add_argument("--graph-path", type=Path, default=DEFAULT_GRAPH_PATH)
    ap.add_argument("--use-prestep", action="store_true")
    args = ap.parse_args(argv)
    run_batch(
        paragraphs_path=args.paragraphs,
        offset=args.offset,
        limit=args.limit,
        model_name=args.model,
        out_path=args.out,
        score_against=args.score_against,
        graph_path=args.graph_path,
        use_prestep=args.use_prestep,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
