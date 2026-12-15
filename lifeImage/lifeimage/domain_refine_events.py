"""Joint LLM batch schema, builder, validator, and queue exporter for `domain_refine_events` (v1 & v2).

Supports v1 (pilot backwards-compatible) and v2 (calibrated confidence scores strictly in `(0, 1)`
required on every verdict, name, alias, upstream link, typed parent, and candidate event field).
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path

from . import event_statement_lint as esl
from .canonical import canonical_json, content_hash
from .packs import ungrouped_pack
from .tasks import DEFAULT_PROMPTS, read_prefix
from .validate import ValidationError, norm_label

TASK = "domain_refine_events"
VERSION = 2
NEXT_WAVE_VERSION = 3  # prompt for waves not yet built (v3 states the alias boundary); wave 1 and its variants stay on v2
VERDICTS = ("accept_new_fine", "accept_alias", "reparent_multi", "reject")
EVENT_REL_TYPES = ("form", "content", "outcome", "setting", "competence", "impacted")
TYPED_LINK_RELS = ("via_content", "via_purpose", "via_setting", "via_competence", "overlap")
AGENCIES = ("producer", "participant", "consumer", "beneficiary", "victim", "investigator", "perpetrator")
NEG_AGENCIES = frozenset({"victim", "investigator", "perpetrator"})
TRACKS = ("universal_floor", "high_value", "negative_utility")
CADENCES = ("day", "week", "month", "year", "lifetime")
EVENT_CONF_KEYS = frozenset({"relation_type", "agency", "cadence", "track", "naturalness"})

MIN_EVENTS = 3
MAX_EVENTS = 5
MIN_DISTINCT_RELS = 3
LINKS_MAX_UPSTREAM = 3
WEIGHT_TOL = 1e-4


def _bad(msg: str) -> None:
    raise ValidationError(f"{TASK}: {msg}")


def _check_conf(val, where: str) -> float:
    if not isinstance(val, (int, float)) or isinstance(val, bool) or not (0.0 < float(val) < 1.0):
        _bad(f"{where} must be a confidence float strictly in (0, 1), got {val!r}")
    return float(val)


def build_batch(
    candidates: list[dict],
    coarse_cards: list[dict],
    *,
    model: str = "haiku",
    prompt_version: int = VERSION,
    prompts_dir: Path = DEFAULT_PROMPTS,
    fine_neighbors_by_cand: dict[str, list[dict]] | None = None,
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
        inp: dict = {"candidate": cand}
        if fine_neighbors_by_cand:
            nbrs = fine_neighbors_by_cand.get(str(cand.get("id") or ""))
            if nbrs:
                inp["fine_neighbors"] = nbrs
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


def alias_target_parents(target_id: str, cards_by_id: dict[str, dict]) -> dict[str, float]:
    """The coarse parents of an alias target, weights normalised: its `upstream` c.* links; a coarse target without them stands for itself;
    an unknown target or a fine one without coarse parents has none (empty)."""
    card = cards_by_id.get(target_id) or {}
    ups = {l["id"]: float(l.get("weight") or 0.0) for l in card.get("links") or [] if l.get("rel") == "upstream" and l["id"].startswith("c.")}
    tot = math.fsum(ups.values())
    if ups and tot > 0:
        return {k: v / tot for k, v in sorted(ups.items(), key=lambda kv: (-kv[1], kv[0]))}
    return {target_id: 1.0} if target_id.startswith("c.") else {}


def alias_upstream_flags(answer: dict, cards_by_id: dict[str, dict]) -> list[str]:
    """Flags (never rejections) for an `accept_alias` answer whose upstream omits its alias target: an alias's upstream is the target's, so the
    answer's upstream should hold the coarse target itself or share a coarse parent of the target. Promotion ignores the runner's upstream for an alias."""
    if answer.get("verdict") != "accept_alias" or answer.get("alias_target") not in cards_by_id:
        return []
    target = answer["alias_target"]
    expected = {target} if target.startswith("c.") else set(alias_target_parents(target, cards_by_id))
    if expected & set(answer.get("upstream") or {}):
        return []
    return [f"alias {answer.get('name')!r} of {target}: upstream {sorted(answer.get('upstream') or {})} omits the target's "
            f"{sorted(expected) or 'parents (none known)'}"]


def check_flags(batch_lines: list[str], answer_lines: list[str], cards_by_id: dict[str, dict]) -> list[str]:
    """Non-blocking flags over a batch's answers (one per line number), beside `check_answers`' errors."""
    out = []
    for n, line in enumerate([l for l in answer_lines if l.strip()], 1):
        try:
            a = json.loads(line)
        except ValueError:
            continue
        out += [f"line {n}: {f}" for f in alias_upstream_flags(a, cards_by_id)]
    return out


def build_variant_batches(batch_paths: list[Path], answer_paths: list[Path] | None, variant: int, parts: int,
                          only_stems: set[str] | None = None) -> list[tuple[str, list[str]]]:
    """Blind second-variant batches: the non-reject tasks of variant 0, same inputs, `variant` set and the id suffix `-v<variant>`.

    The header is the variant 0 header (the prefix holds instructions and the domain pack only); no variant 0 answer text enters.
    With `answer_paths` None every task is mirrored (a wave dispatched before its variant 0 answers exist; rejects then cost a task each and promotion skips them).
    `only_stems` (task id stems, 16 hex) restricts the tasks, e.g. to the variant 0/1 disagreements for variant 2.
    Tasks are dealt in order into `parts` near-equal files named `<stem>.wave1v<variant>.part<i>.jsonl` after the first batch's stem."""
    header, tasks = None, []
    keep: set[str] | None = None if answer_paths is None else set()
    for ap in answer_paths or []:
        keep |= {a["task_id"] for a in (json.loads(l) for l in Path(ap).read_text(encoding="utf-8").splitlines() if l.strip())
                 if a["verdict"] != "reject"}
    for bp in batch_paths:
        lines = [json.loads(l) for l in Path(bp).read_text(encoding="utf-8").splitlines() if l.strip()]
        header = header or lines[0]
        tasks += [t for t in lines[1:] if keep is None or t["task_id"] in keep]
    if only_stems is not None:
        tasks = [t for t in tasks if t["input_hash"][:16] in only_stems]
    tasks.sort(key=lambda t: t["input_hash"])
    out = []
    n, extra = divmod(len(tasks), parts)
    i = 0
    first = Path(batch_paths[0]).name
    stem = first.split(".wave")[0]
    wave = re.match(r"\.wave(\d+)\.", first[len(stem):]).group(1) if re.match(r"\.wave(\d+)\.", first[len(stem):]) else "1"
    mp = re.search(r"\.part(\d+)\.", first)
    width = len(mp.group(1)) if mp else 1
    for p in range(parts):
        size = n + (1 if p < extra else 0)
        chunk = tasks[i:i + size]
        i += size
        rows = []
        for t in chunk:
            u = dict(t)
            u["variant"] = variant
            u["task_id"] = f"{t['input_hash'][:16]}-v{variant}"
            rows.append(canonical_json(u))
        out.append((f"{stem}.wave{wave}v{variant}.part{p:0{width}d}.jsonl", [json.dumps(header, sort_keys=True, ensure_ascii=False)] + rows))
    return out


def validate_answer(
    answer: dict,
    task: dict,
    *,
    coarse_ids: set[str],
    fine_ids: set[str] | None = None,
) -> dict:
    """Validate one `domain_refine_events` answer (v1 or strict confidence-required v2)."""
    if not isinstance(answer, dict):
        _bad("answer is not a dict")
    if answer.get("task_type") not in (None, TASK):
        _bad(f"unexpected task_type {answer.get('task_type')!r}")
    if answer.get("task_id") != task.get("task_id"):
        _bad(f"task_id {answer.get('task_id')!r} != {task.get('task_id')!r}")
    if answer.get("input_hash") != task.get("input_hash"):
        _bad(f"input_hash mismatch for {task.get('task_id')}")

    pv = int(answer.get("prompt_version") or task.get("prompt_version") or 1)
    require_conf = pv >= 2

    verdict = answer.get("verdict")
    if verdict not in VERDICTS:
        _bad(f"verdict {verdict!r} not in {VERDICTS}")
    if require_conf:
        _check_conf(answer.get("verdict_confidence"), "verdict_confidence")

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

    name = answer.get("name")
    if not isinstance(name, str) or not name.strip() or len(name.split()) > 10:
        _bad(f"invalid name {name!r} (expected concise string)")
    if require_conf:
        _check_conf(answer.get("name_confidence"), "name_confidence")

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

    if require_conf:
        up_confs = answer.get("upstream_confidences")
        if not isinstance(up_confs, dict) or set(up_confs) != set(up):
            _bad(f"upstream_confidences keys {set(up_confs) if isinstance(up_confs, dict) else up_confs!r} != upstream keys {set(up)!r}")
        for cid, cval in up_confs.items():
            _check_conf(cval, f"upstream_confidences[{cid!r}]")

    for i, al in enumerate(answer.get("aliases") or []):
        if require_conf:
            if not isinstance(al, dict) or not isinstance(al.get("text"), str) or not al["text"].strip():
                _bad(f"aliases[{i}] in v2 must be {{text, confidence}}, got {al!r}")
            _check_conf(al.get("confidence"), f"aliases[{i}].confidence")
        elif isinstance(al, dict):
            if not isinstance(al.get("text"), str) or not al["text"].strip():
                _bad(f"aliases[{i}].text invalid")
        elif not isinstance(al, str) or not al.strip():
            _bad(f"aliases[{i}] invalid: {al!r}")

    tps = answer.get("typed_parents") or []
    if not isinstance(tps, list):
        _bad("typed_parents must be a list")
    for idx_tp, tp in enumerate(tps):
        if not isinstance(tp, dict):
            _bad("typed_parents entry must be a dict")
        if tp.get("id") not in all_domain_ids:
            _bad(f"typed_parents id {tp.get('id')!r} not in domain vocabulary")
        if tp.get("rel") not in TYPED_LINK_RELS:
            _bad(f"typed_parents rel {tp.get('rel')!r} not in {TYPED_LINK_RELS}")
        w = tp.get("weight")
        if not isinstance(w, (int, float)) or isinstance(w, bool) or not (0 < w <= 1.0):
            _bad(f"invalid typed_parents weight {w!r}")
        if require_conf:
            _check_conf(tp.get("confidence"), f"typed_parents[{idx_tp}].confidence")
    if pv >= 4:
        up_keys = set(up)
        if not any(isinstance(tp, dict) and tp.get("id") not in up_keys for tp in tps):
            _bad("typed_parents in v4 must include at least 1 cross-cutting sidelink id NOT already in upstream")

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

        if require_conf:
            ec = ev.get("confidences")
            if not isinstance(ec, dict) or set(ec) != EVENT_CONF_KEYS:
                _bad(f"candidate_events[{idx}].confidences must have exact keys {sorted(EVENT_CONF_KEYS)}, got {ec!r}")
            for ck, cv in ec.items():
                _check_conf(cv, f"candidate_events[{idx}].confidences[{ck!r}]")

        stmt = ev.get("statement", "")
        focus = ev.get("focus", "")
        lint_errs = esl.lint_statement(stmt, focus)
        if lint_errs:
            _bad(f"candidate_events[{idx}] failed event_statement_lint: {lint_errs[0]}")
        n_stmt = norm_label(stmt)
        if n_stmt in seen_stmts:
            _bad(f"candidate_events[{idx}] duplicate statement")
        seen_stmts.add(n_stmt)
        imp = ev.get("implied_domains")
        if imp is not None:
            if not isinstance(imp, list) or any(not isinstance(x, str) or x not in all_domain_ids for x in imp):
                _bad(f"candidate_events[{idx}].implied_domains must be a list of known c.*/f.* ids, got {imp!r}")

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
    """Validate batch+answers and export relation-typed candidate events with confidence scores."""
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
    all_confs: list[float] = []

    seq = 0
    for tid in tasks:
        task = tasks[tid]
        ans = validate_answer(by_tid[tid], task, coarse_ids=coarse_ids, fine_ids=fine_ids)
        verdict_counts[ans["verdict"]] += 1
        if "verdict_confidence" in ans:
            all_confs.append(float(ans["verdict_confidence"]))
        for tp in ans.get("typed_parents") or []:
            all_typed_rels[tp["rel"]] += 1
            if "confidence" in tp:
                all_confs.append(float(tp["confidence"]))

        if ans["verdict"] == "reject":
            continue

        cand = task["input"]["candidate"]
        cand_domain_id = ans.get("alias_target") or cand.get("id") or f"cand.{norm_label(ans['name']).replace(' ', '_')[:40]}"
        top_up = sorted(ans["upstream"].items(), key=lambda x: (-x[1], x[0]))
        up_confs = ans.get("upstream_confidences") or {}

        for ev in ans["candidate_events"]:
            seq += 1
            rel_counts[ev["relation_type"]] += 1
            track_counts[ev["track"]] += 1
            ev_confs = ev.get("confidences") or {}
            all_confs.extend(float(v) for v in ev_confs.values())
            intended = [
                {
                    "id": cid,
                    "channel": ev["relation_type"],
                    "weight": w,
                    **({"confidence": up_confs[cid]} if cid in up_confs else {}),
                }
                for cid, w in top_up
            ]
            rec = {
                "id": f"dre.q.{seq:04d}",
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
            if "verdict_confidence" in ans:
                rec["verdict_confidence"] = ans["verdict_confidence"]
            if "name_confidence" in ans:
                rec["name_confidence"] = ans["name_confidence"]
            if up_confs:
                rec["upstream_confidences"] = up_confs
            if ev_confs:
                rec["event_confidences"] = ev_confs
            queue.append(rec)

    summary = {
        "tasks": len(tasks),
        "verdict_counts": dict(verdict_counts),
        "typed_parent_rel_counts": dict(all_typed_rels),
        "queued_candidate_events": len(queue),
        "event_relation_type_counts": dict(rel_counts),
        "event_track_counts": dict(track_counts),
        "distinct_refined_domains": len({q["refined_domain_id"] for q in queue}),
    }
    if all_confs:
        summary["confidence_stats"] = {
            "count": len(all_confs),
            "min": round(min(all_confs), 4),
            "max": round(max(all_confs), 4),
            "mean": round(sum(all_confs) / len(all_confs), 4),
        }
    return queue, summary


def check_answers(batch_lines: list[str], answer_lines: list[str], *, coarse_ids: set[str],
                  fine_ids: set[str] | None = None) -> list[str]:
    """Errors (empty when valid) of an answers file against its `domain_refine_events` batch file.

    One answer per task, in task order, each passing `validate_answer` (the generic `validate_answers`
    rejects this task's extra keys, so runners check with this instead).
    """
    header = json.loads(batch_lines[0])
    tasks = [json.loads(l) for l in batch_lines[1:] if l.strip()]
    answers = [l for l in answer_lines if l.strip()]
    errors: list[str] = []
    if len(answers) != len(tasks):
        errors.append(f"{len(answers)} answer lines for {len(tasks)} tasks")
    for n, (task, line) in enumerate(zip(tasks, answers), 1):
        try:
            a = json.loads(line)
            validate_answer(a, task, coarse_ids=coarse_ids, fine_ids=fine_ids)
            for f in ("variant", "prompt_version"):
                if a.get(f) != task.get(f):
                    _bad(f"{f} {a.get(f)!r} differs from the task's {task.get(f)!r}")
            if a.get("model") != header.get("model"):
                _bad(f"model {a.get('model')!r} differs from the batch's {header.get('model')!r}")
        except (ValueError, ValidationError) as e:
            errors.append(f"line {n}: {e}")
    return errors
