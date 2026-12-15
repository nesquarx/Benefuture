"""Prevalence baselines for the event-type library (LI.101), in two deterministic steps and one tiny Haiku task.

1. Real data: an explicit, reviewed mapping (`data/library/sources/hetus_map.json`) takes a type to a row of the Eurostat HETUS participation table
   (`tools/fetch_hetus.py`); only per-day types fit a per-day rate. Source kind `survey`, with name, url, year and region.
2. `prevalence` micro-task (Haiku, tiny): estimate the share of a cohort who do the event, blind to the library's old share. The runner never gives a
   source: ingest forces kind `estimate`, name and url null, and the validator enforces the governed confidence cap (`library.estimate_confidence_cap`).

    task input: {"type_id": library task id, "event": {name, summary, roles (role, who), life_stages, age_range, frequency (per, typical), regions, setting_hint}}
    answer: verdict `estimated` with `prevalence` = {cohort, share_engaged, confidence, reason}."""
import hashlib
import json
from pathlib import Path

from . import library as lb

ROOT = Path(__file__).resolve().parent.parent
TASK, VERSION = "prevalence", 1
MODEL = "haiku-subagent-low"
SOURCES = ROOT / "data" / "library" / "sources"
MAP = SOURCES / "hetus_map.json"
ANSWER_KEYS = {"cohort", "share_engaged", "confidence", "reason"}
# Stage pr01 (about 10, LI.97): types the real data does not cover, chosen to span the scale and to hold the pre-registered anchors.
PR01 = ["et.s02.0002", "et.s02.0030", "et.s02.0080", "et.s02.0081", "et.s01.0002", "et.s01.0004", "et.s02.0037", "et.s02.0062", "et.s02.0097", "et.s02.0043"]
BATCH_SIZE = 25


def _hash(inp):
    return hashlib.sha256(json.dumps(inp, sort_keys=True).encode()).hexdigest()[:16]


# ---- real data: HETUS participation rates ----
def hetus_share(raw, acl00, age, year):
    """(median share in (0,1], number of countries) of the HETUS participation rate for an activity code, age group and year, over the countries that
    report it; `raw` is the stored table (`tools/fetch_hetus.py`). (0.0, 0) when no country reports it."""
    d = raw["data"]
    dim, ids, size = d["dimension"], d["id"], d["size"]
    vals = []
    for geo in sorted(dim["geo"]["category"]["index"]):
        pos = {"age": dim["age"]["category"]["index"][age], "acl00": dim["acl00"]["category"]["index"][acl00],
               "geo": dim["geo"]["category"]["index"][geo], "time": dim["time"]["category"]["index"][str(year)]}
        flat = 0
        for k, n in zip(ids, size):
            flat = flat * n + pos.get(k, 0)
        v = d["value"].get(str(flat))
        if v is not None:
            vals.append(float(v))
    if not vals:
        return 0.0, 0
    vals.sort()
    m = len(vals) // 2
    med = vals[m] if len(vals) % 2 else (vals[m - 1] + vals[m]) / 2
    return round(med / 100, 4), len(vals)


def real_records(v1_types, map_path=MAP):
    """The v1 types the HETUS mapping covers, as v3 records (kind `survey`)."""
    m = json.loads(Path(map_path).read_text(encoding="utf-8"))
    raw = json.loads((Path(map_path).parent / m["raw"]).read_text(encoding="utf-8"))
    rows = {r["type_id"]: r for r in m["rows"]}
    out = []
    for t in v1_types:
        r = rows.get(t["task_id"])
        if r is None:
            continue
        share, n = hetus_share(raw, r["acl00"], r["age"], r["year"])
        label = raw["data"]["dimension"]["acl00"]["category"]["label"][r["acl00"]]
        age = raw["data"]["dimension"]["age"]["category"]["label"][r["age"]].lower()
        basis = f"HETUS {label} participation rate per diary day, {age}, median of {n} countries, {r['year']} round"
        rec = dict(t)
        # A per-diary-day participation rate is how many do it on a given day, not how many ever do it (LI.101, LI.100): it is frequency
        # evidence. The share engaged stays the library's estimate (capped confidence); the survey figure rides on `frequency`.
        from .library import estimate_confidence_cap
        cap = estimate_confidence_cap()
        rec["prevalence"] = {"share_engaged": t["prevalence"]["share_engaged"], "basis": t["prevalence"].get("basis", "estimate"),
                             "cohort": r.get("type_cohort", r["cohort"]), "confidence": min(cap, r["confidence"]),
                             "source": {"kind": "estimate", "name": None, "url": None, "year": None, "region": None}}
        rec["frequency"] = dict(t["frequency"], daily_participation={
            "share_per_day": share, "basis": basis, "confidence": r["confidence"],
            "source": {"kind": "survey", "name": m["name"], "url": m["url"], "year": r["year"], "region": f"Europe (median of {n} countries)"}})
        out.append(rec)
    return out


def stage_types(v1_types, map_path=MAP):
    """{"pr01": [...], "pr02": [...]}: the v1 types the real data does not cover, the first ten chosen, the rest after in library order."""
    real = {r["task_id"] for r in real_records(v1_types, map_path)}
    rest = [t for t in v1_types if t["task_id"] not in real]
    first = [next(t for t in rest if t["task_id"] == i) for i in PR01]
    return {"pr01": first, "pr02": [t for t in rest if t["task_id"] not in set(PR01)]}


# ---- the micro-task ----
def task_input(et):
    """The type with its old share hidden: the estimate is made afresh, not anchored on the drafted one."""
    from .bank_v4 import assert_notes_absent
    inp = {"type_id": et["task_id"],
           "event": {"name": et["name"], "summary": et["summary"], "roles": [{"role": r["role"], "who": r["who"]} for r in et["roles"]],
                     "life_stages": et["life_stages"], "age_range": et["age_range"],
                     "frequency": {"per": et["frequency"]["per"], "typical": et["frequency"]["typical"]},
                     "regions": et["regions"], "setting_hint": et["setting_hint"]}}
    return assert_notes_absent(inp, et)  # LI.120: the final matcher's notes never reach a task


def build_batch(types, stage, prompts_dir=ROOT / "prompts", version=VERSION):
    prefix = (Path(prompts_dir) / f"{TASK}.v{version}.md").read_text(encoding="utf-8")
    lines = [{"kind": "header", "task_type": TASK, "model": MODEL, "prompt_version": version, "prefix": prefix}]
    for i, et in enumerate(types):
        inp = task_input(et)
        lines.append({"kind": "task", "task_id": f"pv.{stage}.{i:04d}", "task_type": TASK, "prompt_version": version, "input_hash": _hash(inp),
                      "variant": 0, "k": 1, "input": inp, "allowed_verdicts": ["estimated"]})
    return lines


def write_lines(lines, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8")
    return path


def validate_prevalence_answer(answer, task):
    from .validate import ValidationError
    p = answer.get("prevalence")
    if not isinstance(p, dict) or set(p) != ANSWER_KEYS:
        raise ValidationError(f"`prevalence` is exactly {sorted(ANSWER_KEYS)} (the source is never the runner's to give)")
    allowed = list(task["input"]["event"]["life_stages"]) + ["all"]
    if p["cohort"] not in allowed:
        raise ValidationError(f"`cohort` is one of the type's life stages or \"all\": {allowed}")
    if not lb._num(p["share_engaged"], 0, 1) or p["share_engaged"] <= 0:
        raise ValidationError("`share_engaged` is a number in (0, 1]")
    cap = lb.estimate_confidence_cap()
    if not lb._num(p["confidence"], 0, cap):
        raise ValidationError(f"`confidence` is a number in [0, {cap}] (library.estimate_confidence_cap)")
    if not lb._line(p["reason"]):
        raise ValidationError("`reason` is one non-empty line of at most 200 characters")
    return answer


def ingest(batch_path, answers_path, out_path, v1_types=None):
    """Validate a batch's answers and merge their types into the v3 file `out_path` (JSONL, library order). Types already there keep their record
    (real data wins). Returns (added, errors)."""
    from .validate import ValidationError, validate_answers
    bl = Path(batch_path).read_text(encoding="utf-8").splitlines()
    al = Path(answers_path).read_text(encoding="utf-8").splitlines()
    errors = validate_answers(bl, al)
    if errors:
        return 0, errors
    if v1_types is None:
        v1_types = [json.loads(l) for l in (ROOT / "data" / "library" / "event_types_v1.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    by_id = {t["task_id"]: t for t in v1_types}
    tasks = {json.loads(l)["task_id"]: json.loads(l) for l in bl[1:]}
    out = Path(out_path)
    have = {}
    if out.exists():
        have = {json.loads(l)["task_id"]: json.loads(l) for l in out.read_text(encoding="utf-8").splitlines() if l.strip()}
    added = 0
    for l in al:
        a = json.loads(l)
        tid = tasks[a["task_id"]]["input"]["type_id"]
        if tid in have:
            continue
        p = a["prevalence"]
        rec = dict(by_id[tid])
        rec["prevalence"] = {"share_engaged": p["share_engaged"], "basis": p["reason"], "cohort": p["cohort"], "confidence": p["confidence"],
                             "source": dict(lb.ESTIMATE_SOURCE)}
        try:
            lb.validate_event_type_v3(rec)
        except ValidationError as e:
            errors.append(f"{a['task_id']}: {e}")
            continue
        have[tid] = rec
        added += 1
    if errors:
        return 0, errors
    order = {t["task_id"]: i for i, t in enumerate(v1_types)}
    recs = sorted(have.values(), key=lambda r: order.get(r["task_id"], len(order)))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs), encoding="utf-8")
    return added, []
