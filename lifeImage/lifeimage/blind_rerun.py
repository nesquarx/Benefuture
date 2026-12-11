"""S7 (LI.127): blind v12 rerun of the round-7 events whose blind answers name only a generic role ("actor").

`build_batches` builds the ordinary blind v12 tasks (`two_pass.build_blind_batches`, one variant) for exactly the ids in
`data/library/li119/s7_blind_rerun_ids.json`: the task input is `final_match.blind_event` (id, text, focus), so notes, intent and rarity never reach
the runner, and the task ids equal the original batch's (same input, same hash). Parts hold at most 25 tasks, header model "haiku".
`merge_answers` writes a new answers file in which each rerun answer that names a specific role for its focus participant replaces the
generic one; a rerun that is still generic, invalid or missing leaves the old answer. The old answers file is never touched."""
import json
from pathlib import Path

from . import final_match as fm
from . import two_pass as tp
from .validate import ValidationError, validate_blind_answer

ROOT = fm.ROOT
LI119 = fm.LI119
IDS = LI119 / "s7_blind_rerun_ids.json"
ANSWERS_OLD = LI119 / "blind_v12_r1_r7_answers.jsonl"
ANSWERS_NEW = LI119 / "blind_v12_r1_r7_2026-12-12_answers.jsonl"
BATCH_OLD = LI119 / "blind_v12_r1_r7_batch.jsonl"
VERSION = 12
MODEL = "haiku"
MAX_TASKS = 25
GENERIC_ROLES = frozenset({"actor", "person", "individual", "participant", "agent", "someone", "user", "subject", "people", "human"})


def rerun_ids(path=IDS):
    return list(json.loads(Path(path).read_text(encoding="utf-8"))["ids"])


def build_batches(events, ids, max_tasks=MAX_TASKS, model=MODEL):
    """{part: [header line, task lines...]} of the blind v12 tasks for `ids` (a missing id raises KeyError)."""
    by_id = {e["id"]: e for e in events}
    items = [fm.blind_event(fm.source_from_event(by_id[i])) for i in ids]
    b = tp.build_blind_batches(items, variants=1, max_tasks=max_tasks, prompt_version=VERSION, model=model)
    return {p: lines for (_v, p), lines in b.items()}


def write_batches(batches, out_dir=ROOT / "data" / "batches"):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for p, lines in sorted(batches.items()):
        path = out / f"blind.v{VERSION}.s7rerun.part{p}.jsonl"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        paths.append(path)
    return paths


def focus_roles(answer):
    """The roles of the answer's focus participants (every participant's when none is marked), lower-cased and stripped."""
    parts = [p for e in answer.get("events", []) for p in e["relational"]["participants"]]
    foc = [p for p in parts if p.get("focus")] or parts
    return [str(p.get("role", "")).strip().lower() for p in foc]


def names_specific_role(answer):
    """True when some focus participant has a role that is not one of the generic placeholders."""
    return any(r and r not in GENERIC_ROLES for r in focus_roles(answer))


def merge_answers(old_answers, rerun_answers, rerun_batch_lines, old_batch_lines=None):
    """(merged answer list in the old order, {"replaced": [ids], "still_generic": [ids], "invalid": {id: error}, "missing": [ids]}).

    `rerun_batch_lines` (batch files' task lines, headers allowed) map each rerun answer to its event id; `old_batch_lines` map the old answers
    (default: the original blind batch). An old answer is replaced only by a rerun that validates as blind v12 and names a specific role."""
    def item_of(lines):
        out = {}
        for l in lines:
            t = json.loads(l) if isinstance(l, str) else l
            if t.get("kind") == "task":
                out[t["task_id"]] = t["input"]["item"]["id"]
        return out

    old_item = item_of(old_batch_lines if old_batch_lines is not None else Path(BATCH_OLD).read_text(encoding="utf-8").splitlines())
    new_item = item_of(rerun_batch_lines)
    best, report = {}, {"replaced": [], "still_generic": [], "invalid": {}, "missing": []}
    for a in rerun_answers:
        eid = new_item.get(a.get("task_id"))
        if eid is None:
            continue
        try:
            validate_blind_answer(a, version=VERSION)
        except ValidationError as e:
            report["invalid"][eid] = str(e)
            continue
        if names_specific_role(a):
            best[eid] = a
        else:
            report["still_generic"].append(eid)
    merged = []
    for a in old_answers:
        eid = old_item[a["task_id"]]
        if eid in best:
            merged.append(dict(best[eid], task_id=a["task_id"]))
            report["replaced"].append(eid)
        else:
            merged.append(a)
    report["missing"] = sorted(set(new_item.values()) - set(best) - set(report["still_generic"]) - set(report["invalid"]))
    return merged, report


def ingest(rerun_batch_paths, rerun_answer_paths, old=ANSWERS_OLD, dst=ANSWERS_NEW):
    """Read the rerun batches and answers, write `dst` (the old answers with the accepted reruns replacing the generic ones); returns the report."""
    batch = [l for p in rerun_batch_paths for l in Path(p).read_text(encoding="utf-8").splitlines()[1:]]
    new = [json.loads(l) for p in rerun_answer_paths for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]
    merged, report = merge_answers(fm._rd(old), new, batch)
    Path(dst).write_text("".join(json.dumps(a, ensure_ascii=False) + "\n" for a in merged), encoding="utf-8")
    return report


# ---- S1 rewrite: the blind answers of the rewritten events belong to their old text ----
ANSWERS_S1 = LI119 / "blind_v12_r1_r7_2026-12-13_answers.jsonl"


def s1_ids(events):
    """Ids of the events whose statement the S1 rewrite changed (`provenance.previous_statement`), in file order."""
    return [e["id"] for e in events if "previous_statement" in (e.get("provenance") or {})]


def build_s1_batches(events, max_tasks=MAX_TASKS, model=MODEL):
    """{part: [header, task lines...]}: the blind v12 tasks of the S1-rewritten events, carrying the new statement only (parts of at most 25)."""
    return build_batches(events, s1_ids(events), max_tasks=max_tasks, model=model)


def write_s1_batches(batches, out_dir=ROOT / "data" / "batches"):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for p, lines in sorted(batches.items()):
        path = out / f"blind.v{VERSION}.s1rewrite.part{p}.jsonl"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        paths.append(path)
    return paths


def _task_lines(lines):
    return [json.loads(l) if isinstance(l, str) else l for l in lines]


def stale_s1_blind_ids(events, answers=None, batch=None):
    """Sorted ids of S1-rewritten events with no blind answer given on their current statement: no answer at all, or one whose input hash is not the hash of
    the task built from the current text (a pre-rewrite answer)."""
    want = {t["input"]["item"]["id"]: t["input_hash"] for ls in build_s1_batches(events).values() for t in _task_lines(ls[1:])}
    have = fm.load_blind(batch if batch is not None else fm.BLIND_BATCH, answers if answers is not None else fm.BLIND_ANSWERS)
    return sorted(i for i, h in want.items() if i not in have or have[i].get("input_hash") != h)


def ingest_s1(batch_paths, answer_paths, events, old=None, old_batch=None, dst=None):
    """Write `dst`: `old` (blind answers keyed by the original blind batch's task ids) with the S1-rewritten events' answers replaced by the rerun's.
    Any answer that validates as blind v12, carries the new task's input hash and the batch's model replaces the old one (the text changed, so the old answer is
    never kept); an event with no valid answer leaves the file entirely and is `flagged` for rerun. Idempotent over its own output (events missing from `old` are filled).
    Returns {"replaced": [ids], "invalid": {id: error}, "missing": [ids], "flagged": [ids]}."""
    old = Path(old if old is not None else fm.BLIND_ANSWERS)
    old_batch = Path(old_batch if old_batch is not None else fm.BLIND_BATCH)
    dst = Path(dst if dst is not None else ANSWERS_S1)
    tasks, model = {}, None
    for p in batch_paths:
        lines = Path(p).read_text(encoding="utf-8").splitlines()
        model = json.loads(lines[0])["model"]
        for t in _task_lines(lines[1:]):
            tasks[t["task_id"]] = t
    ids = {t["input"]["item"]["id"] for t in tasks.values()}
    best, invalid = {}, {}
    for ap in answer_paths:
        for l in Path(ap).read_text(encoding="utf-8").splitlines():
            if not l.strip():
                continue
            a = json.loads(l)
            t = tasks.get(a.get("task_id"))
            if t is None:
                continue
            eid = t["input"]["item"]["id"]
            try:
                validate_blind_answer(a, version=VERSION)
                if a.get("input_hash") != t["input_hash"]:
                    raise ValidationError("input_hash is not the rewritten text's task hash: the answer is for another text")
                if a.get("model") != model:
                    raise ValidationError(f"model {a.get('model')!r} differs from the batch's {model!r}")
            except ValidationError as e:
                invalid.setdefault(eid, str(e))
                continue
            best.setdefault(eid, a)
    for eid in best:
        invalid.pop(eid, None)
    old_answers = fm._rd(old)
    batch_lines = _task_lines(fm._rd(old_batch)[1:])
    old_item = {t["task_id"]: t["input"]["item"]["id"] for t in batch_lines}
    by_item = {old_item[a["task_id"]]: a for a in old_answers}
    merged = []
    for t in batch_lines:  # the original batch's order, one answer per event at most
        eid = t["input"]["item"]["id"]
        if eid in ids:
            if eid in best:
                merged.append(dict(best[eid], task_id=t["task_id"]))
        elif eid in by_item:
            merged.append(by_item[eid])
    rep = {"replaced": sorted(best), "invalid": dict(sorted(invalid.items())), "missing": sorted(ids - set(best) - set(invalid))}
    rep["flagged"] = sorted(set(rep["invalid"]) | set(rep["missing"]))
    dst.write_text("".join(json.dumps(a, ensure_ascii=False) + "\n" for a in merged), encoding="utf-8")
    return rep
