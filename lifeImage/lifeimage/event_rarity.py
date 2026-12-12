"""`candidate_event_rarity` (new kind, bank-500 pipeline): the sourced rarity notes a candidate event needs before the final matcher can read it.

The final matcher admits an entry only when its `share_pure` carries confidence at or above `bank.gate.rarity` (LI.124), and a runner's unsourced estimate is capped by
`library.estimate_confidence_cap` (0.5), so a candidate event from refinement (`candidate_event_queue.jsonl`, `promoted_event_queue.jsonl`: statistic fields null) cannot enter the
bank until a source is found. This kind is that step, a work order for a runner that can read published statistics (a local or web-capable session, never recall): a task shows the
statement, the focus, the generator's source class hint and the denominator rule, and never the domain proposal (the final matcher decides domains, blind to what was intended).

Answer: verdict `sourced` with `prevalence` (the library v3 baseline `{share_engaged, basis, cohort, source, confidence}` plus `share_pure` and `denominator`, the source a `statistic` or
`survey` with its name, https url, year and region), `quote` (the source's own wording of the figure), `retrieved_on`, `stock_or_flow`, and optionally `frequency` and `duration` with their
basis and confidence; or verdict `unsourced` (no figure found: an estimate is not an answer here) with a one-line reason.

Gaming notes: an invented url or figure is the one exploit. Guards: the quote must be given and the source is recorded `unverified` until a local fetch confirms the url resolves and the quote
is on the page (`ingest` marks it; a sample is spot-checked before stage 7 is built); an estimate source is rejected (the answer is `unsourced`); the denominator share must be stated (the
final matcher's denominator gate reads it); the confidence is the runner's claim and the final matcher caps every figure by it, never raises it. Nothing here writes the bank."""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import library as lb
from .canonical import canonical_json, content_hash
from .tasks import DEFAULT_PROMPTS, read_prefix
from .validate import ValidationError

TASK = "candidate_event_rarity"
VERSION = 1
VERDICTS = ("sourced", "unsourced")
SOURCE_KINDS = ("statistic", "survey")
STOCK_FLOW = ("stock", "flow")
SOURCED_KEYS = {"task_id", "task_type", "input_hash", "variant", "model", "prompt_version", "verdict", "reason", "prevalence", "quote", "retrieved_on", "stock_or_flow", "frequency", "duration",
                "duration_basis"}
PREV_KEYS = {"share_engaged", "share_pure", "basis", "cohort", "source", "confidence", "denominator"}
DATE_RX = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _bad(msg: str) -> None:
    raise ValidationError(f"{TASK}: {msg}")


def _line(v, n=400) -> bool:
    return isinstance(v, str) and bool(v.strip()) and "\n" not in v and len(v) <= n


def _num(v, lo, hi, open_lo=False, open_hi=False) -> bool:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    return (v > lo if open_lo else v >= lo) and (v < hi if open_hi else v <= hi)


def eligible_rows(promoted: list[dict], bank: list[dict]) -> list[dict]:
    """Promoted queue rows judged relevant to their domain (`relevant` true, so at or above `relevance.min_confidence`) and not already a bank entry (by id or statement), in id order."""
    have_ids = {b["task_id"] for b in bank} | {b["id"] for b in bank}
    have_text = {b["statement"] for b in bank}
    return sorted((r for r in promoted if r.get("relevant") is True and r["id"] not in have_ids and r["statement"] not in have_text), key=lambda r: r["id"])


def task_input(row: dict) -> dict:
    """What the runner sees: the statement and the generator's own hints, never the domain proposal, relevance answer or track."""
    return {"event_id": row["id"], "statement": row["statement"], "focus": row.get("focus"), "cadence_hint": row.get("cadence_hint"),
            "source_class_hint": row.get("source_class_hint"), "denominator_rule": row["denominator_rule"]}


def build_batch(rows: list[dict], *, model: str = "haiku", prompt_version: int = VERSION, prompts_dir: Path = DEFAULT_PROMPTS) -> list[str]:
    header = json.dumps({"kind": "header", "task_type": TASK, "model": model, "prompt_version": prompt_version,
                         "prefix": read_prefix(TASK, prompt_version, prompts_dir).rstrip("\n")}, sort_keys=True, ensure_ascii=False)
    lines = [header]
    for row in sorted(rows, key=lambda r: r["id"]):
        inp = task_input(row)
        h = content_hash(inp)
        lines.append(canonical_json({"kind": "task", "task_id": f"{h[:16]}-v0", "task_type": TASK, "prompt_version": prompt_version,
                                     "input_hash": h, "variant": 0, "k": 1, "input": inp, "allowed_verdicts": list(VERDICTS)}))
    return lines


def _validate_depth(a: dict) -> None:
    fr, du = a.get("frequency"), a.get("duration")
    if fr is not None:
        if not isinstance(fr, dict) or set(fr) != {"per", "typical", "basis", "confidence"} or not _line(fr["basis"]) or not _num(fr["typical"], 0, 1e9, open_lo=True) \
                or not _line(fr["per"], 40) or not _num(fr["confidence"], 0, 1, True, True):
            _bad("frequency is {per, typical (> 0), basis, confidence} or null")
    if du is not None:
        if not isinstance(du, dict) or set(du) != {"value", "unit", "confidence"} or not _num(du["value"], 0, 1e9, open_lo=True) or not _line(du["unit"], 40) \
                or not _num(du["confidence"], 0, 1, True, True):
            _bad("duration is {value (> 0), unit, confidence} or null")
        if not _line(a.get("duration_basis")):
            _bad("a duration needs its one-line duration_basis")
    elif a.get("duration_basis") is not None:
        _bad("duration_basis without a duration")


def validate_answer(answer: dict, task: dict) -> dict:
    if not isinstance(answer, dict):
        _bad("answer is not a dict")
    for f in ("task_id", "input_hash"):
        if answer.get(f) != task.get(f):
            _bad(f"{f} {answer.get(f)!r} != {task.get(f)!r}")
    if answer.get("task_type") not in (None, TASK):
        _bad(f"unexpected task_type {answer.get('task_type')!r}")
    extra = set(answer) - SOURCED_KEYS
    if extra:
        _bad(f"unexpected keys {sorted(extra)}")
    v = answer.get("verdict")
    if v not in VERDICTS:
        _bad(f"verdict must be one of {list(VERDICTS)}, got {v!r}")
    if not _line(answer.get("reason")):
        _bad("reason must be one non-empty line")
    if v == "unsourced":
        for k in ("prevalence", "quote", "retrieved_on", "stock_or_flow", "frequency", "duration", "duration_basis"):
            if answer.get(k) is not None:
                _bad(f"an unsourced answer carries no {k}")
        return answer
    pv = answer.get("prevalence")
    if not isinstance(pv, dict) or set(pv) != PREV_KEYS:
        _bad(f"prevalence keys must be exactly {sorted(PREV_KEYS)}")
    try:
        lb.validate_prevalence_v3({k: pv[k] for k in lb.PREVALENCE_V3_KEYS})
    except ValidationError as e:
        _bad(str(e))
    src = pv["source"]
    if src["kind"] not in SOURCE_KINDS or not str(src["url"]).startswith("https://") or src["year"] is None:
        _bad(f"a sourced answer's source is a {list(SOURCE_KINDS)} with an https url and a year (an estimate is the verdict unsourced)")
    if not _num(pv["confidence"], 0, 1, True, True):
        _bad("confidence must be strictly in (0, 1)")
    if not _num(pv["share_pure"], 0, 1, open_lo=True):
        _bad("share_pure is a number in (0, 1]")
    den = pv["denominator"]
    if not isinstance(den, dict) or set(den) != {"population", "share_of_population", "source"} or not _line(den["population"]) or not _line(den["source"], 500) \
            or not _num(den["share_of_population"], 0, 1, open_lo=True):
        _bad("denominator is {population, share_of_population in (0, 1], source}")
    if not _line(answer.get("quote"), 600):
        _bad("quote: the source's own wording of the figure, one line")
    if not isinstance(answer.get("retrieved_on"), str) or not DATE_RX.match(answer["retrieved_on"]):
        _bad("retrieved_on is a YYYY-MM-DD date")
    if answer.get("stock_or_flow") not in STOCK_FLOW:
        _bad(f"stock_or_flow is one of {list(STOCK_FLOW)}")
    _validate_depth(answer)
    return answer


def check_answers(batch_lines: list[str], answer_lines: list[str]) -> list[str]:
    """Errors (empty when valid): one answer per task in task order, each valid and echoing the task's variant, prompt version and the batch's model."""
    header = json.loads(batch_lines[0])
    tasks = [json.loads(l) for l in batch_lines[1:] if l.strip()]
    answers = [l for l in answer_lines if l.strip()]
    errors = [f"{len(answers)} answer lines for {len(tasks)} tasks"] if len(answers) != len(tasks) else []
    for n, (task, line) in enumerate(zip(tasks, answers), 1):
        try:
            a = json.loads(line)
            validate_answer(a, task)
            for f in ("variant", "prompt_version"):
                if a.get(f) != task.get(f):
                    _bad(f"{f} {a.get(f)!r} differs from the task's {task.get(f)!r}")
            if a.get("model") != header.get("model"):
                _bad(f"model {a.get('model')!r} differs from the batch's {header.get('model')!r}")
        except (ValueError, ValidationError) as e:
            errors.append(f"line {n}: {e}")
    return errors


def ingest(rows: list[dict], tasks: list[dict], answers: list[dict]) -> tuple[list[dict], dict]:
    """Queue rows with the sourcing answers applied. A `sourced` answer fills `share_pure`, `denominator`, `stock_or_flow`, `source`, `confidence` and a `rarity_notes` record (the answer's
    prevalence, frequency, duration, quote and date) and sets `status` `sourced_unverified`: a local fetch must confirm the url and the quote before stage 7. An `unsourced` answer records its
    reason and leaves the row awaiting. Raises `ValidationError` on an answer to an unknown task or a malformed one."""
    by_task = {t["task_id"]: t for t in tasks}
    out = {r["id"]: dict(r) for r in rows}
    summary = {"answered": 0, "sourced": 0, "unsourced": 0}
    for a in answers:
        t = by_task.get(a.get("task_id"))
        if t is None:
            _bad(f"answer for unknown task {a.get('task_id')!r}")
        validate_answer(a, t)
        row = out.get(t["input"]["event_id"])
        if row is None:
            _bad(f"task {t['task_id']} names no queue row {t['input']['event_id']!r}")
        summary["answered"] += 1
        summary[a["verdict"]] += 1
        if a["verdict"] == "unsourced":
            row["rarity_sourcing"] = {"verdict": "unsourced", "reason": a["reason"]}
            continue
        pv = a["prevalence"]
        row.update(share_pure=pv["share_pure"], denominator=pv["denominator"], stock_or_flow=a["stock_or_flow"], source=pv["source"], confidence=pv["confidence"],
                   status="sourced_unverified",
                   rarity_notes={"prevalence": pv, "quote": a["quote"], "retrieved_on": a["retrieved_on"], "reason": a["reason"],
                                 **{k: a[k] for k in ("frequency", "duration", "duration_basis") if a.get(k) is not None}})
    return [out[r["id"]] for r in rows], summary


def to_event(row: dict) -> dict:
    """The event row (`events_r1_r7`-shaped: id, statement, focus, notes, intended_domains) of a sourced row, for `final_match.source_from_event`. The domain proposal becomes
    `intended_domains` (used for sector selection only, never shown to a runner); a row that is not sourced raises."""
    from .candidate_rarity import stage7_ready
    if not stage7_ready(row):
        _bad(f"{row['id']} has no computed sourced rate with snippet, locator, retrieval date and denominator (LI.137: a runner's figure never enters a stage)")
    rn = row["rarity_notes"]
    notes = {"prevalence": rn["prevalence"], "sources": [rn["prevalence"]["source"]["url"]], "quote": rn["quote"], "retrieved_on": rn["retrieved_on"], "snippet": rn["snippet"], "locator": rn["locator"]}
    for k in ("frequency", "duration", "duration_basis"):
        if k in rn:
            notes[k] = rn[k]
    prop = row["domain_proposal"]
    return {"id": row["id"], "round": "cand7", "track": row.get("track_proposal"), "statement": row["statement"], "focus": row.get("focus"), "notes": notes,
            "intended_domains": [{"id": prop["id"], "channel": "doing", "reason": "the refinement proposal this candidate event was written for"}]}
