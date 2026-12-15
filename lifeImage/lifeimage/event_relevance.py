"""`candidate_event_relevance` (new kind, LI.97 stages): does a candidate event belong to the domain it was generated for?

Refinement wave 1 review, defect 3: the "Cosmology" setting event was amateur stargazing. Promotion therefore checks each candidate event against its
domain before the final matcher sees it. A task shows the domain name, its parents and the statement, nothing of the runner's own labels. The answer is
`{relevant, better_domain_hint, confidence, reason}`; `ingest` fills the queue's `relevant` flag only at or above `relevance.min_confidence`.
"""
from __future__ import annotations

import json
from pathlib import Path

from .canonical import canonical_json, content_hash
from .governed import governed
from .tasks import DEFAULT_PROMPTS, read_prefix
from .validate import ValidationError

TASK = "candidate_event_relevance"
VERSION = 1
VERDICT = "judged"
MAX_HINT_WORDS = 8
PILOT_MISFIT = "cev.f87a1f6fd7bb0db7.02"  # the known misfit: amateur stargazing under "Cosmology"


def _bad(msg: str) -> None:
    raise ValidationError(f"{TASK}: {msg}")


def card_labels(root: Path) -> dict[str, str]:
    from .render.basemap import load_all_cards
    return {c["id"]: c["label"] for c in load_all_cards(Path(root))}


def select_pilot(rows: list[dict], n: int = 10, must: tuple[str, ...] = (PILOT_MISFIT,)) -> list[dict]:
    """`n` queue rows: the `must` rows, then rows of distinct domains evenly spaced over the id-ordered queue. Deterministic."""
    by_id = {r["id"]: r for r in rows}
    picked = [by_id[i] for i in must if i in by_id]
    seen = {r["domain_proposal"]["name"] for r in picked}
    firsts: list[dict] = []
    for r in sorted(rows, key=lambda r: r["id"]):
        name = r["domain_proposal"]["name"]
        if name not in seen:
            seen.add(name)
            firsts.append(r)
    need = n - len(picked)
    if need > 0 and firsts:
        picked += [firsts[min(len(firsts) - 1, (i * len(firsts)) // need)] for i in range(need)]
    return sorted(picked, key=lambda r: r["id"])[:n]


def select_stage(rows: list[dict], n: int, exclude_ids: set[str] = frozenset(), parts: int = 4) -> list[list[dict]]:
    """`n` queue rows not in `exclude_ids`, spread across domains, dealt into `parts` equal-ish lists. Deterministic.

    Domains are taken in name order and, within a domain, rows in id order; every domain gives one row before any gives a second, and so on, so no
    domain recurs until all have appeared. The selected rows are dealt in that order round robin, so each part spans the domains."""
    by_dom: dict[str, list[dict]] = {}
    for r in sorted(rows, key=lambda r: r["id"]):
        if r["id"] not in exclude_ids:
            by_dom.setdefault(r["domain_proposal"]["name"], []).append(r)
    order, depth = [], 0
    while len(order) < n and any(len(v) > depth for v in by_dom.values()):
        order += [v[depth] for _, v in sorted(by_dom.items()) if len(v) > depth]
        depth += 1
    order = order[:n]
    return [order[i::parts] for i in range(parts)]


def task_input(row: dict, labels: dict[str, str]) -> dict:
    prop = row["domain_proposal"]
    ups = sorted((prop.get("upstream") or {}).items(), key=lambda kv: (-kv[1], kv[0]))
    parents = [{"label": labels.get(pid) or pid.split(".", 1)[-1].replace("_", " ").capitalize()} for pid, _ in ups]
    return {"event_id": row["id"], "domain": {"name": prop["name"], "parents": parents}, "statement": row["statement"]}


def build_batch(rows: list[dict], labels: dict[str, str], *, model: str = "haiku", prompt_version: int = VERSION,
                prompts_dir: Path = DEFAULT_PROMPTS) -> list[str]:
    header = json.dumps({"kind": "header", "task_type": TASK, "model": model, "prompt_version": prompt_version,
                         "prefix": read_prefix(TASK, prompt_version, prompts_dir).rstrip("\n")}, sort_keys=True, ensure_ascii=False)
    lines = [header]
    for row in sorted(rows, key=lambda r: r["id"]):
        inp = task_input(row, labels)
        h = content_hash(inp)
        lines.append(canonical_json({"kind": "task", "task_id": f"{h[:16]}-v0", "task_type": TASK, "prompt_version": prompt_version,
                                     "input_hash": h, "variant": 0, "k": 1, "input": inp, "allowed_verdicts": [VERDICT]}))
    return lines


def _conf(v, where):
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not (0.0 < float(v) < 1.0):
        _bad(f"{where} must be a number strictly in (0, 1), got {v!r}")


def _line(v) -> bool:
    return isinstance(v, str) and bool(v.strip()) and "\n" not in v


def validate_answer(answer: dict, task: dict) -> dict:
    if not isinstance(answer, dict):
        _bad("answer is not a dict")
    for f in ("task_id", "input_hash"):
        if answer.get(f) != task.get(f):
            _bad(f"{f} {answer.get(f)!r} != {task.get(f)!r}")
    if answer.get("task_type") not in (None, TASK):
        _bad(f"unexpected task_type {answer.get('task_type')!r}")
    if answer.get("verdict") != VERDICT:
        _bad(f"verdict must be {VERDICT!r}, got {answer.get('verdict')!r}")
    if not isinstance(answer.get("relevant"), bool):
        _bad("relevant must be true or false")
    hint = answer.get("better_domain_hint")
    if hint is not None and not (_line(hint) and len(hint.split()) <= MAX_HINT_WORDS):
        _bad(f"better_domain_hint is null or a short one-line name (at most {MAX_HINT_WORDS} words), got {hint!r}")
    if answer["relevant"] and hint is not None:
        _bad("better_domain_hint must be null when relevant is true")
    _conf(answer.get("confidence"), "confidence")
    if not _line(answer.get("reason")):
        _bad("reason must be one non-empty line")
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
    """Rows with the relevance answers applied: `relevance` ({relevant, better_domain_hint, confidence, reason}) always, and the `relevant` flag only at or above
    `relevance.min_confidence`. Raises `ValidationError` on an answer to an unknown task or a malformed one."""
    by_task = {t["task_id"]: t for t in tasks}
    floor = governed("relevance.min_confidence")
    out = {r["id"]: dict(r) for r in rows}
    summary = {"answered": 0, "relevant": 0, "irrelevant": 0, "undecided": 0}
    for a in answers:
        t = by_task.get(a.get("task_id"))
        if t is None:
            _bad(f"answer for unknown task {a.get('task_id')!r}")
        validate_answer(a, t)
        row = out.get(t["input"]["event_id"])
        if row is None:
            _bad(f"task {t['task_id']} names no queue row {t['input']['event_id']!r}")
        row["relevance"] = {k: a[k] for k in ("relevant", "better_domain_hint", "confidence", "reason")}
        summary["answered"] += 1
        if a["confidence"] >= floor:
            row["relevant"] = a["relevant"]
            summary["relevant" if a["relevant"] else "irrelevant"] += 1
        else:
            summary["undecided"] += 1
    return [out[r["id"]] for r in rows], summary
