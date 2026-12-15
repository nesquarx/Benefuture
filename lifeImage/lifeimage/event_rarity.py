"""`candidate_event_rarity` v2 (LI.139, replaces the v1 url-reading kind of LI.137): a runner approximates a candidate event's rarity from sourced anchors, and code computes the number.

A candidate event with no sourced table (`lifeimage/candidate_rarity.py`) cannot enter the bank on a runner's estimate: LI.137 forbade a rate, url or quote from recall. LI.139 allows an educated guess made
of sourced parts. A task shows the event statement, its domains and the 6 to 10 nearest anchors (`rarity_approx.nearest`: domain overlap, then text similarity; each anchor only id, plain label and share). The
runner picks one to three anchors and, for each, states the relation (`subset`, `sibling`, `superset`), a multiplicative `factor` with a `low` and `high` band and a one-line `reason`; or answers `no_basis`. It never
writes a rate, a url or a statistic of its own: an answer is only anchor ids, relations, factors and a digit-free reason, and `rarity_approx.combine` computes the share, its interval and the claim confidence.

Variants (LI.126): variant 0 shows the anchors sorted by id, variant 1 in an order seeded by the input hash. Both must pick for an event to be approximated.

Gaming notes: a number of the runner's own (a reason with a digit, a percentage, a url, an extra key), an anchor not on the card, a relation the factor contradicts (a subset larger than its anchor), a band too
wide to mean anything, and the same anchor twice are each rejected by `validate_answer`. Nothing here writes the bank."""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import rarity_approx as ra
from .canonical import canonical_json, content_hash
from .governed import governed
from .tasks import DEFAULT_PROMPTS, read_prefix, variant_order
from .validate import ValidationError

TASK = "candidate_event_rarity"
VERSION = 2
VERDICTS = ("approximated", "no_basis")
VERDICTS_V3 = ("approximated", "derived", "no_basis")  # LI.142: prompt version 3 lets a runner propose a derivation (`rarity_derive`)
ANSWER_KEYS = {"task_id", "task_type", "input_hash", "variant", "model", "prompt_version", "verdict", "reason", "picks", "derivation"}
PICK_KEYS = {"anchor", "relation", "factor", "low", "high", "reason"}
FOREIGN = re.compile(r"\d|%|https?:|www\.|percent|per cent|\bone in\b|\bin ten\b|\bout of\b", re.I)


def _bad(msg: str) -> None:
    raise ValidationError(f"{TASK}: {msg}")


def _line(v, n=300) -> bool:
    return isinstance(v, str) and bool(v.strip()) and "\n" not in v and len(v) <= n


def _pos(v) -> bool:
    return not isinstance(v, bool) and isinstance(v, (int, float)) and v > 0


def eligible_rows(promoted: list[dict], bank: list[dict]) -> list[dict]:
    """Promoted queue rows judged relevant to their domain (`relevant` true, so at or above `relevance.min_confidence`) and not already a bank entry (by id or statement), in id order."""
    have_ids = {b["task_id"] for b in bank} | {b["id"] for b in bank}
    have_text = {b["statement"] for b in bank}
    return sorted((r for r in promoted if r.get("relevant") is True and r["id"] not in have_ids and r["statement"] not in have_text), key=lambda r: r["id"])


def task_input(item: dict, variant: int = 0) -> dict:
    """What the runner sees: the statement, its domains and the nearest anchors (id, label, share), in the variant's order."""
    inp = {"event_id": item["id"], "statement": item["statement"], "domains": sorted(item["domains"]), "anchors": sorted(item["anchors"], key=lambda a: a["id"])}
    if item.get("target"):  # LI.141c: what the answer is a share of (a group's own rate), stated to the runner
        inp["target"] = item["target"]
    if variant:
        h = content_hash(inp)
        inp = dict(inp, anchors=variant_order(inp["anchors"], h, variant))
    return inp


def build_batch(items: list[dict], *, variant: int = 0, model: str = "haiku", prompt_version: int = VERSION, prompts_dir: Path = DEFAULT_PROMPTS) -> list[str]:
    """Header and one task per item. `items`: {id, statement, domains, anchors: [{id, label, share}]}. Both variants of an event share the input hash (the anchors' order is what differs)."""
    header = json.dumps({"kind": "header", "task_type": TASK, "model": model, "prompt_version": prompt_version,
                         "prefix": read_prefix(TASK, prompt_version, prompts_dir).rstrip("\n")}, sort_keys=True, ensure_ascii=False)
    lines = [header]
    for it in sorted(items, key=lambda r: r["id"]):
        h = content_hash(task_input(it, 0))
        lines.append(canonical_json({"kind": "task", "task_id": f"{h[:16]}-v{variant}", "task_type": TASK, "prompt_version": prompt_version, "input_hash": h, "variant": variant, "k": 2,
                                     "input": task_input(it, variant), "allowed_verdicts": list(VERDICTS_V3 if prompt_version >= 3 else VERDICTS)}))
    return lines


def _validate_pick(p: dict, anchors: dict) -> None:
    if not isinstance(p, dict) or set(p) != PICK_KEYS:
        _bad(f"a pick is exactly {sorted(PICK_KEYS)}: no rate, url or statistic of your own")
    if p["anchor"] not in anchors:
        _bad(f"anchor {p['anchor']!r} is not on the card")
    if p["relation"] not in ra.RELATIONS:
        _bad(f"relation is one of {list(ra.RELATIONS)}")
    f, lo, hi = p["factor"], p["low"], p["high"]
    if not (_pos(f) and _pos(lo) and _pos(hi)) or not lo <= f <= hi:
        _bad("factor, low and high are positive numbers with low <= factor <= high")
    if hi / lo > governed("rarity.approx.band_max_ratio"):
        _bad(f"the band high/low is at most rarity.approx.band_max_ratio {governed('rarity.approx.band_max_ratio')}: a wider band is no_basis")
    fm, sm = governed("rarity.approx.factor_max"), governed("rarity.approx.sibling_factor_max")
    if p["relation"] == "subset" and not (hi <= 1 and lo >= 1 / fm):
        _bad("a subset is no larger than its anchor: high <= 1 (and low within the governed factor range)")
    if p["relation"] == "superset" and not (lo >= 1 and hi <= fm):
        _bad("a superset is no smaller than its anchor: low >= 1 (and high within the governed factor range)")
    if p["relation"] == "sibling" and not (lo >= 1 / sm and hi <= sm):
        _bad(f"a sibling is within a factor of {sm} of its anchor either way")
    if not _line(p["reason"], 200) or FOREIGN.search(p["reason"]):
        _bad("a pick's reason is one line with no digits, percentages, urls or statistics (the numbers are the anchors' and the factors')")
    anchors[p["anchor"]]  # noqa: B018


def validate_answer(answer: dict, task: dict) -> dict:
    if not isinstance(answer, dict):
        _bad("answer is not a dict")
    for f in ("task_id", "input_hash"):
        if answer.get(f) != task.get(f):
            _bad(f"{f} {answer.get(f)!r} != {task.get(f)!r}")
    if answer.get("task_type") not in (None, TASK):
        _bad(f"unexpected task_type {answer.get('task_type')!r}")
    extra = set(answer) - ANSWER_KEYS
    if extra:
        _bad(f"unexpected keys {sorted(extra)}: the answer holds no rate, url or statistic")
    v = answer.get("verdict")
    allowed = VERDICTS_V3 if task.get("prompt_version", VERSION) >= 3 else VERDICTS
    if v not in allowed:
        _bad(f"verdict must be one of {list(allowed)}, got {v!r}")
    if v != "derived" and answer.get("derivation") is not None:
        _bad("only a derived answer carries a derivation")
    if not _line(answer.get("reason")) or FOREIGN.search(answer["reason"]):
        _bad("reason must be one non-empty line with no digits, percentages, urls or statistics")
    picks = answer.get("picks")
    if v == "derived":
        from . import rarity_derive as rd
        if picks:
            _bad("a derived answer carries no picks")
        card = {a["id"]: {"share_pure": a["share"], "label": a["label"], "provenance": {}} for a in task["input"]["anchors"]}
        try:
            rd.validate_derivation(answer.get("derivation"), card)  # every figure is a class on the card, which comes from the registry
        except ValidationError as e:
            _bad(str(e))
        return answer
    if v == "no_basis":
        if picks:
            _bad("a no_basis answer carries no picks")
        return answer
    anchors = {a["id"]: a for a in task["input"]["anchors"]}
    if not isinstance(picks, list) or not 1 <= len(picks) <= governed("rarity.approx.picks_max"):
        _bad(f"an approximated answer picks 1 to {governed('rarity.approx.picks_max')} anchors")
    if len({p.get("anchor") if isinstance(p, dict) else None for p in picks}) != len(picks):
        _bad("an anchor is picked once")
    for p in picks:
        _validate_pick(p, anchors)
    return answer


def check_answers(batch_lines: list[str], answer_lines: list[str]) -> list[str]:
    """Errors (empty when valid): exactly one answer per task, matched by `task_id` whatever the line order (runners write answers out of order), each valid and echoing the task's variant, prompt version and the
    batch's model."""
    header = json.loads(batch_lines[0])
    tasks = [json.loads(l) for l in batch_lines[1:] if l.strip()]
    answers = [l for l in answer_lines if l.strip()]
    errors = [f"{len(answers)} answer lines for {len(tasks)} tasks"] if len(answers) != len(tasks) else []
    by_id = {t["task_id"]: t for t in tasks}
    seen = set()
    for n, line in enumerate(answers, 1):
        try:
            a = json.loads(line)
            task = by_id.get(a.get("task_id")) if isinstance(a, dict) else None
            if task is None:
                _bad(f"answer for unknown task {a.get('task_id') if isinstance(a, dict) else a!r}")
            if task["task_id"] in seen:
                _bad(f"task {task['task_id']} is answered twice")
            seen.add(task["task_id"])
            validate_answer(a, task)
            for f in ("variant", "prompt_version"):
                if a.get(f) != task.get(f):
                    _bad(f"{f} {a.get(f)!r} differs from the task's {task.get(f)!r}")
            if a.get("model") != header.get("model"):
                _bad(f"model {a.get('model')!r} differs from the batch's {header.get('model')!r}")
        except (ValueError, ValidationError) as e:
            errors.append(f"line {n}: {e}")
    missing = sorted(set(by_id) - seen)
    if missing and not errors:
        errors.append(f"tasks without an answer: {missing[:3]}")
    return errors


def ingest(tasks: list[dict], answers: list[dict], calibration=None) -> tuple[list[dict], dict]:
    """(results, summary): answers (any number of batches, both variants) validated against their tasks and grouped by event; `rarity_approx.combine` gives each event with enough variants its approximation.
    Raises `ValidationError` on an answer to an unknown task or a malformed one. Events with fewer than `rarity.approx.min_variants` approximating variants are listed under `no_basis`."""
    by_task = {t["task_id"]: t for t in tasks}
    groups = {}
    for a in answers:
        t = by_task.get(a.get("task_id"))
        if t is None:
            _bad(f"answer for unknown task {a.get('task_id')!r}")
        validate_answer(a, t)
        groups.setdefault(t["input"]["event_id"], []).append((t, a))
    results, none = [], []
    for eid in sorted(groups):
        g = sorted(groups[eid], key=lambda x: x[0]["variant"])
        if any(a["verdict"] == "derived" for _, a in g):  # LI.142: a derivation, when every variant derives; checked against the registry
            from . import rarity_derive as rd
            r = rd.combine([t for t, _ in g], [a for _, a in g])
        else:
            r = ra.combine([t for t, _ in g], [a for _, a in g], calibration)
        if r is None:
            none.append(eid)
        else:
            results.append(r)
    return results, {"events": len(groups), "approximated": len(results), "no_basis": none}


def to_event(row: dict) -> dict:
    """The event row (`events_r1_r7`-shaped: id, statement, focus, notes, intended_domains) of a stage-ready row, for `final_match.source_from_event`. The domain proposal becomes `intended_domains` (used for
    sector selection only, never shown to a runner). A sourced row carries its LI.64 snippet, locator and date; an approximated row (LI.139) carries its prevalence block (source kind `approximation`), its
    derivation as the notes line and the tier. A row that is neither stage-ready raises."""
    from .candidate_rarity import approx_ready, stage7_ready
    prop = row["domain_proposal"]
    intended = [{"id": prop["id"], "channel": "doing", "reason": "the refinement proposal this candidate event was written for"}]
    if row.get("rarity_tier") == "approximated":
        if not approx_ready(row):
            _bad(f"{row['id']} is an approximation below the rarity gate or whose notes line does not recompute (LI.139)")
        rn = row["rarity_notes"]
        notes = {"prevalence": rn["prevalence"], "note": rn["note"], "rarity_tier": "approximated"}
        return {"id": row["id"], "round": "cand7", "track": row.get("track_proposal"), "statement": row["statement"], "focus": row.get("focus"), "notes": notes, "intended_domains": intended}
    if not stage7_ready(row):
        _bad(f"{row['id']} has no computed sourced rate with snippet, locator, retrieval date and denominator (LI.137: a runner's figure never enters a stage)")
    rn = row["rarity_notes"]
    notes = {"prevalence": rn["prevalence"], "sources": [rn["prevalence"]["source"]["url"]], "quote": rn["quote"], "retrieved_on": rn["retrieved_on"], "snippet": rn["snippet"], "locator": rn["locator"],
             "rarity_tier": "sourced"}
    for k in ("frequency", "duration", "duration_basis"):
        if k in rn:
            notes[k] = rn[k]
    return {"id": row["id"], "round": "cand7", "track": row.get("track_proposal"), "statement": row["statement"], "focus": row.get("focus"), "notes": notes, "intended_domains": intended}
