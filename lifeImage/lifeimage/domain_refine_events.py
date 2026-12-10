"""Joint LLM batch schema, builder, validator, and queue exporter for `domain_refine_events` (v1).

Couples typed multi-parent domain network refinement with generation of 3-5 relation-typed
candidate events (`form`, `content`, `outcome`, `setting`, `competence`, `impacted`) per
accepted/reparented candidate domain, guarded by `event_statement_lint.lint_statement`.
"""
from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

from . import event_statement_lint as esl
from .canonical import canonical_json, content_hash
from .packs import ungrouped_pack
from .tasks import DEFAULT_PROMPTS, read_prefix
from .validate import ValidationError, norm_label

TASK = "domain_refine_events"
VERSION = 1
VERDICTS = ("accept_new_fine", "accept_alias", "reparent_multi", "reject")
EVENT_REL_TYPES = ("form", "content", "outcome", "setting", "competence", "impacted")
TYPED_LINK_RELS = ("via_content", "via_purpose", "via_setting", "via_competence", "overlap")
AGENCIES = ("producer", "participant", "consumer", "beneficiary", "victim", "investigator", "perpetrator")
NEG_AGENCIES = frozenset({"victim", "investigator", "perpetrator"})
TRACKS = ("universal_floor", "high_value", "negative_utility")
CADENCES = ("day", "week", "month", "year", "lifetime")

MIN_EVENTS = 3
MAX_EVENTS = 5
MIN_DISTINCT_RELS = 3
LINKS_MAX_UPSTREAM = 3
WEIGHT_TOL = 1e-4


def _bad(msg: str) -> None:
    raise ValidationError(f"{TASK}: {msg}")


def build_batch(
    candidates: list[dict],
    coarse_cards: list[dict],
    *,
    model: str = "gemini-flash",
    prompt_version: int = VERSION,
    prompts_dir: Path = DEFAULT_PROMPTS,
) -> list[str]:
    """Return [header_json, task_json...] for joint domain refinement + relation-typed event generation."""
    instructions = read_prefix(TASK, prompt_version, prompts_dir)
    pack = ungrouped_pack(coarse_cards, variant=0)
    header = json.dumps(
        {
            "kind": "header",
            "task_type": TASK,
            "model": model,
            "prompt_version": prompt_version,
            "prefix": instructions.rstrip("\n") + "\n\n" + pack,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    lines = [header]
    for cand in sorted(candidates, key=lambda c: str(c.get("id") or c.get("label") or "")):
        inp = {"candidate": cand}
        h = content_hash(inp)
        task = {
            "kind": "task",
            "task_id": f"{h[:16]}-v0",
            "task_type": TASK,
            "prompt_version": prompt_version,
            "input_hash": h,
            "variant": 0,
            "k": 1,
            "input": inp,
            "allowed_verdicts": list(VERDICTS),
        }
        lines.append(canonical_json(task))
    return lines


def validate_answer(
    answer: dict,
    task: dict,
    *,
    coarse_ids: set[str],
    fine_ids: set[str] | None = None,
) -> dict:
    """Validate one `domain_refine_events` v1 answer strictly against its task, graph IDs, and semantic lint."""
    if not isinstance(answer, dict):
        _bad("answer is not a dict")
    if answer.get("task_type") not in (None, TASK):
        _bad(f"unexpected task_type {answer.get('task_type')!r}")
    if answer.get("task_id") != task.get("task_id"):
        _bad(f"task_id {answer.get('task_id')!r} != {task.get('task_id')!r}")
    if answer.get("input_hash") != task.get("input_hash"):
        _bad(f"input_hash mismatch for {task.get('task_id')}")

    verdict = answer.get("verdict")
    if verdict not in VERDICTS:
        _bad(f"verdict {verdict!r} not in {VERDICTS}")
    reason = answer.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        _bad("reason must be a non-empty string")

    all_domain_ids = set(coarse_ids) | (set(fine_ids) if fine_ids else set())
    cand_events = answer.get("candidate_events")
    if not isinstance(cand_events, list):
        _bad("candidate_events must be a list")

    if verdict == "reject":
        if cand_events:
            _bad("verdict='reject' must have empty candidate_events")
        return answer

    # Non-reject: check domain refinement fields
    name = answer.get("name")
    if not isinstance(name, str) or not name.strip() or len(name.split()) > 10:
        _bad(f"invalid name {name!r} (expected concise string)")

    if verdict == "accept_alias":
        at = answer.get("alias_target")
        if at not in all_domain_ids:
            _bad(f"accept_alias requires known alias_target, got {at!r}")

    up = answer.get("upstream")
    if not isinstance(up, dict) or not (1 <= len(up) <= LINKS_MAX_UPSTREAM):
        _bad(f"upstream must contain 1..{LINKS_MAX_UPSTREAM} coarse domain entries, got {up!r}")
    for cid, w in up.items():
        if cid not in coarse_ids:
            _bad(f"upstream id {cid!r} is not a canonical coarse c.* domain")
        if not isinstance(w, (int, float)) or isinstance(w, bool) or not (0 < w <= 1.0):
            _bad(f"invalid upstream weight {cid}: {w!r}")
    if abs(math.fsum(up.values()) - 1.0) > WEIGHT_TOL:
        _bad(f"upstream weights sum to {math.fsum(up.values())}, not 1.0")

    tps = answer.get("typed_parents") or []
    if not isinstance(tps, list):
        _bad("typed_parents must be a list")
    for tp in tps:
        if not isinstance(tp, dict):
            _bad("typed_parents entry must be a dict")
        if tp.get("id") not in all_domain_ids:
            _bad(f"typed_parents id {tp.get('id')!r} not in domain vocabulary")
        if tp.get("rel") not in TYPED_LINK_RELS:
            _bad(f"typed_parents rel {tp.get('rel')!r} not in {TYPED_LINK_RELS}")
        w = tp.get("weight")
        if not isinstance(w, (int, float)) or isinstance(w, bool) or not (0 < w <= 1.0):
            _bad(f"invalid typed_parents weight {w!r}")

    # Candidate events: 3..5 events covering >=3 distinct relation types, 0 lint errors
    if not (MIN_EVENTS <= len(cand_events) <= MAX_EVENTS):
        _bad(f"expected {MIN_EVENTS}..{MAX_EVENTS} candidate_events, got {len(cand_events)}")

    seen_rels = set()
    seen_stmts = set()
    for idx, ev in enumerate(cand_events):
        if not isinstance(ev, dict):
            _bad(f"candidate_events[{idx}] is not a dict")
        rt = ev.get("relation_type")
        if rt not in EVENT_REL_TYPES:
            _bad(f"candidate_events[{idx}].relation_type {rt!r} not in {EVENT_REL_TYPES}")
        seen_rels.add(rt)

        ag = ev.get("agency")
        if ag not in AGENCIES:
            _bad(f"candidate_events[{idx}].agency {ag!r} not in {AGENCIES}")
        tr = ev.get("track")
        if tr not in TRACKS:
            _bad(f"candidate_events[{idx}].track {tr!r} not in {TRACKS}")
        if tr == "negative_utility" and ag not in NEG_AGENCIES:
            _bad(f"candidate_events[{idx}] negative_utility requires agency in {sorted(NEG_AGENCIES)}, got {ag!r}")

        cad = ev.get("cadence_hint")
        if cad not in CADENCES:
            _bad(f"candidate_events[{idx}].cadence_hint {cad!r} not in {CADENCES}")

        hint = ev.get("suggested_source_hint")
        if not isinstance(hint, str) or not hint.strip():
            _bad(f"candidate_events[{idx}].suggested_source_hint must be non-empty")

        stmt = ev.get("statement", "")
        focus = ev.get("focus", "")
        lint_errs = esl.lint_statement(stmt, focus)
        if lint_errs:
            _bad(f"candidate_events[{idx}] failed event_statement_lint: {lint_errs[0]}")
        n_stmt = norm_label(stmt)
        if n_stmt in seen_stmts:
            _bad(f"candidate_events[{idx}] duplicate statement")
        seen_stmts.add(n_stmt)

    if len(seen_rels) < MIN_DISTINCT_RELS:
        _bad(f"expected >= {MIN_DISTINCT_RELS} distinct relation_type values, got {sorted(seen_rels)}")
    return answer


def extract_bank_event_queue(
    batch_path: Path,
    answers_path: Path,
    *,
    coarse_ids: set[str],
    fine_ids: set[str] | None = None,
) -> tuple[list[dict], dict]:
    """Validate batch+answers and compile relation-typed candidate events into a rarity-sourcing queue."""
    batch_lines = [json.loads(l) for l in Path(batch_path).read_text(encoding="utf-8").splitlines() if l.strip()]
    tasks = {t["task_id"]: t for t in batch_lines[1:]}
    ans_lines = [json.loads(l) for l in Path(answers_path).read_text(encoding="utf-8").splitlines() if l.strip()]
    by_tid = {a["task_id"]: a for a in ans_lines}
    if set(by_tid) != set(tasks):
        missing = sorted(set(tasks) - set(by_tid))
        extra = sorted(set(by_tid) - set(tasks))
        _bad(f"task/answer mismatch: missing={missing[:5]}, extra={extra[:5]}")

    queue: list[dict] = []
    verdict_counts: Counter = Counter()
    rel_counts: Counter = Counter()
    track_counts: Counter = Counter()
    all_typed_rels: Counter = Counter()

    seq = 0
    for tid in tasks:
        task = tasks[tid]
        ans = validate_answer(by_tid[tid], task, coarse_ids=coarse_ids, fine_ids=fine_ids)
        verdict_counts[ans["verdict"]] += 1
        for tp in ans.get("typed_parents") or []:
            all_typed_rels[tp["rel"]] += 1

        if ans["verdict"] == "reject":
            continue

        cand = task["input"]["candidate"]
        cand_domain_id = ans.get("alias_target") or cand.get("id") or f"cand.{norm_label(ans['name']).replace(' ', '_')[:40]}"
        top_up = sorted(ans["upstream"].items(), key=lambda x: (-x[1], x[0]))

        for ev in ans["candidate_events"]:
            seq += 1
            rel_counts[ev["relation_type"]] += 1
            track_counts[ev["track"]] += 1
            intended = [{"id": cid, "channel": ev["relation_type"], "weight": w} for cid, w in top_up]
            queue.append(
                {
                    "id": f"dre.q1.{seq:04d}",
                    "status": "awaiting_rarity_sourcing",
                    "source_task_id": tid,
                    "source_candidate_id": cand.get("id"),
                    "source_candidate_label": cand.get("label"),
                    "refined_domain_id": cand_domain_id,
                    "refined_domain_name": ans["name"],
                    "source_verdict": ans["verdict"],
                    "relation_type": ev["relation_type"],
                    "agency": ev["agency"],
                    "track": ev["track"],
                    "cadence_hint": ev["cadence_hint"],
                    "focus": ev["focus"],
                    "statement": ev["statement"],
                    "suggested_source_hint": ev["suggested_source_hint"],
                    "upstream_coarse": ans["upstream"],
                    "typed_parents": ans.get("typed_parents") or [],
                    "intended_domains_coarse": intended,
                    "lint_passed": True,
                }
            )

    summary = {
        "tasks": len(tasks),
        "verdict_counts": dict(verdict_counts),
        "typed_parent_rel_counts": dict(all_typed_rels),
        "queued_candidate_events": len(queue),
        "event_relation_type_counts": dict(rel_counts),
        "event_track_counts": dict(track_counts),
        "distinct_refined_domains": len({q["refined_domain_id"] for q in queue}),
    }
    return queue, summary
