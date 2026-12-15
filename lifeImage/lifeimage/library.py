"""The event-type library (LI.96-97): event types with metadata and typed placeholders, and the things that fill them. A type says what happens, to
whom and how often; it never names a domain (LI.92: statements are written from types and fillers, then extracted blind). Types are drafted by Haiku
runners in tiny staged runs (about 10, then 100 more, then 500 more), one source anchor per task, and checked here.

    task input: {"area": life-stage area hint, "anchor": {"source", "label"}, "known": [names of types already in the library near this area]}
    answer: verdict `drafted` with `event_type` (below), or `skip` (the anchor is not something a person does or undergoes)."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASK = "event_type"
VERSION = 2  # v2: `span` (process vs episode), the direction of follows, prevalence in the main role
MODEL = "haiku-subagent-low"
ALLOWED = ["drafted", "skip"]
AGENCY = ("producer", "participant", "subject", "beneficiary", "affected")
STAGES = ("infancy", "early childhood", "middle childhood", "adolescence", "young adulthood", "adulthood", "older age")
PER = ("day", "week", "month", "year", "lifetime")
UNITS = ("minute", "hour", "day", "week", "month", "year")
KEYS = {"name", "summary", "roles", "placeholders", "life_stages", "age_range", "frequency", "prevalence", "duration", "setting_hint",
        "prerequisites", "follows", "part_of", "regions", "variants_note"}
DOMAIN_ID = re.compile(r"\b[csf]\.[a-z][a-z0-9_]+\b")


COHORTS = STAGES + ("all",)  # v3 (LI.101): the population a prevalence share is of
SOURCE_KINDS = ("survey", "statistic", "estimate", "approximation")  # `approximation` (LI.139): a share computed from sourced anchors; names and links nothing, its confidence is calibrated, not capped as an estimate
SOURCE_KEYS = {"kind", "name", "url", "year", "region"}
PREVALENCE_V3_KEYS = {"share_engaged", "basis", "cohort", "source", "confidence"}
ESTIMATE_SOURCE = {"kind": "estimate", "name": None, "url": None, "year": None, "region": None}


def estimate_confidence_cap():
    """The most confidence an estimate (no source behind it) may claim: `library.estimate_confidence_cap` (governed, LI.101)."""
    from .governed import governed
    return governed("library.estimate_confidence_cap")


class LibraryError(ValueError):
    pass


def _line(x, n=200):
    return isinstance(x, str) and x.strip() and "\n" not in x and len(x) <= n


def _num(x, lo, hi):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and lo <= x <= hi


def validate_event_type(et, version=VERSION):
    """Raise ValidationError unless `et` is a well-formed event type of prompt `version`."""
    from .validate import ValidationError
    def bad(msg):
        raise ValidationError(f"event_type: {msg}")
    keys = KEYS | ({"span"} if version >= 2 else set())
    if not isinstance(et, dict) or set(et) != keys:
        bad(f"keys must be exactly {sorted(keys)}")
    if version >= 2 and et["span"] is not None and not (isinstance(et["span"], dict) and set(et["span"]) == {"value", "unit"} and _num(et["span"]["value"], 0, 10000) and et["span"]["unit"] in UNITS):
        bad("span is null (one episode) or {value, unit} for a process")
    if DOMAIN_ID.search(json.dumps(et)):
        bad("names a domain id; types never carry domains (LI.92)")
    for k in ("name", "summary", "setting_hint", "variants_note"):
        if not _line(et[k]):
            bad(f"{k} is one non-empty line of at most 200 characters")
    if len(et["name"].split()) > 8:
        bad("name is at most eight words")
    roles = et["roles"]
    if not isinstance(roles, list) or not 1 <= len(roles) <= 6:
        bad("roles is a list of 1 to 6")
    for r in roles:
        if not isinstance(r, dict) or set(r) != {"role", "agency", "who"} or r["agency"] not in AGENCY or not _line(r["role"], 40) or not _line(r["who"], 80):
            bad(f"each role is {{role, agency, who}} with agency one of {list(AGENCY)}")
    if len({r["role"] for r in roles}) != len(roles):
        bad("role names are distinct")
    ph = et["placeholders"]
    if not isinstance(ph, list) or len(ph) > 6:
        bad("placeholders is a list of at most 6")
    for p in ph:
        if not isinstance(p, dict) or set(p) != {"slot", "filler_class", "examples"} or not _line(p["slot"], 30) or not _line(p["filler_class"], 60):
            bad("each placeholder is {slot, filler_class, examples}")
        if not isinstance(p["examples"], list) or not 2 <= len(p["examples"]) <= 8 or not all(_line(x, 60) for x in p["examples"]):
            bad("each placeholder gives 2 to 8 example fillers")
    st = et["life_stages"]
    if not isinstance(st, list) or not st or any(s not in STAGES for s in st) or len(set(st)) != len(st):
        bad(f"life_stages is a non-empty list from {list(STAGES)}")
    ar = et["age_range"]
    if not (isinstance(ar, list) and len(ar) == 2 and all(isinstance(x, int) and not isinstance(x, bool) for x in ar) and 0 <= ar[0] <= ar[1] <= 110):
        bad("age_range is [min, max] whole years within 0 to 110")
    f = et["frequency"]
    if not (isinstance(f, dict) and set(f) == {"per", "typical", "basis"} and f["per"] in PER and _num(f["typical"], 0, 10000) and _line(f["basis"])):
        bad(f"frequency is {{per, typical, basis}} with per one of {list(PER)}")
    pv = et["prevalence"]
    if not (isinstance(pv, dict) and set(pv) == {"share_engaged", "basis"} and _num(pv["share_engaged"], 0, 1) and _line(pv["basis"])):
        bad("prevalence is {share_engaged in [0,1], basis}")
    d = et["duration"]
    if not (isinstance(d, dict) and set(d) == {"value", "unit"} and _num(d["value"], 0, 10000) and d["unit"] in UNITS):
        bad(f"duration is {{value, unit}} with unit one of {list(UNITS)}")
    for k in ("prerequisites", "follows", "part_of"):
        if not isinstance(et[k], list) or len(et[k]) > 6 or not all(_line(x, 80) for x in et[k]):
            bad(f"{k} is a list of at most 6 short names of other event types")
    if not (et["regions"] == "global" or (isinstance(et["regions"], list) and et["regions"] and all(_line(x, 60) for x in et["regions"]))):
        bad("regions is \"global\" or a non-empty list of regions")
    return et


def validate_event_type_answer(answer, task):
    from .validate import ValidationError
    v = answer.get("verdict")
    if v == "drafted":
        if "event_type" not in answer:
            raise ValidationError("a drafted answer carries `event_type`")
        validate_event_type(answer["event_type"], task["prompt_version"])
    elif "event_type" in answer:
        raise ValidationError("`event_type` only goes with the verdict drafted")
    return answer


def _hash(inp):
    return hashlib.sha256(json.dumps(inp, sort_keys=True).encode()).hexdigest()[:16]


def build_batch(anchors, stage, prompts_dir=ROOT / "prompts", version=VERSION):
    """Header + tasks for one stage's anchors (each {"area", "anchor": {"source", "label"}, "known": [...]}), task ids `et.<stage>.<nnnn>`."""
    prefix = (Path(prompts_dir) / f"{TASK}.v{version}.md").read_text(encoding="utf-8")
    lines = [{"kind": "header", "task_type": TASK, "model": MODEL, "prompt_version": version, "prefix": prefix}]
    for i, inp in enumerate(anchors):
        lines.append({"kind": "task", "task_id": f"et.{stage}.{i:04d}", "task_type": TASK, "prompt_version": version, "input_hash": _hash(inp),
                      "variant": 0, "k": 1, "input": inp, "allowed_verdicts": ALLOWED})
    return lines


def write_batch(lines, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8")
    return path


def ingest(batch_path, answers_path, library_path):
    """Validate a stage's answers and append its drafted types to the library (JSONL, one type per line with its task id and anchor). Returns (added, skipped, errors)."""
    from .validate import validate_answers
    bl = Path(batch_path).read_text(encoding="utf-8").splitlines()
    al = Path(answers_path).read_text(encoding="utf-8").splitlines()
    errors = validate_answers(bl, al)
    if errors:
        return 0, 0, errors
    tasks = {json.loads(l)["task_id"]: json.loads(l) for l in bl[1:]}
    lib = Path(library_path)
    have = set()
    if lib.exists():
        have = {json.loads(l)["task_id"] for l in lib.read_text(encoding="utf-8").splitlines() if l.strip()}
    added = skipped = 0
    with lib.open("a", encoding="utf-8") as fh:
        for l in al:
            a = json.loads(l)
            if a["verdict"] == "skip":
                skipped += 1
                continue
            if a["task_id"] in have:
                continue
            fh.write(json.dumps({"task_id": a["task_id"], "anchor": tasks[a["task_id"]]["input"]["anchor"], "area": tasks[a["task_id"]]["input"]["area"],
                                 **a["event_type"]}, ensure_ascii=False) + "\n")
            added += 1
    return added, skipped, []


# ---- library v3: prevalence baselines (LI.101) ----
def validate_prevalence_v3(pv):
    """Raise ValidationError unless `pv` is {share_engaged in (0,1], basis, cohort, source, confidence}; the source of a survey or statistic names
    itself and links; an estimate carries no source and a confidence at most `estimate_confidence_cap()`."""
    from .validate import ValidationError
    def bad(msg):
        raise ValidationError(f"prevalence: {msg}")
    if not isinstance(pv, dict) or set(pv) != PREVALENCE_V3_KEYS:
        bad(f"keys must be exactly {sorted(PREVALENCE_V3_KEYS)}")
    if not (_num(pv["share_engaged"], 0, 1) and pv["share_engaged"] > 0):
        bad("share_engaged is a number in (0, 1]")
    if not _line(pv["basis"]):
        bad("basis is one non-empty line")
    if pv["cohort"] not in COHORTS:
        bad(f"cohort is one of {list(COHORTS)}")
    if not _num(pv["confidence"], 0, 1):
        bad("confidence is a number in [0, 1]")
    src = pv["source"]
    if not isinstance(src, dict) or set(src) != SOURCE_KEYS or src["kind"] not in SOURCE_KINDS:
        bad(f"source is {{kind, name, url, year, region}} with kind one of {list(SOURCE_KINDS)}")
    if not (src["year"] is None or (isinstance(src["year"], int) and not isinstance(src["year"], bool) and 1800 <= src["year"] <= 2100)):
        bad("source year is a whole year or null")
    if not (src["region"] is None or _line(src["region"], 100)):
        bad("source region is one line or null")
    if src["kind"] == "estimate":
        if src["name"] is not None or src["url"] is not None:
            bad("an estimate names no source and links none (never invent a citation)")
        if pv["confidence"] > estimate_confidence_cap():
            bad(f"an estimate's confidence is at most {estimate_confidence_cap()} (library.estimate_confidence_cap)")
    elif src["kind"] == "approximation":
        if src["name"] is not None or src["url"] is not None:
            bad("an approximation names no source and links none (its anchors are in the entry's notes)")
        from .governed import governed
        if pv["confidence"] > governed("rarity.approx.max_confidence"):
            bad(f"an approximation's confidence is at most {governed('rarity.approx.max_confidence')} (rarity.approx.max_confidence)")
    elif not (_line(src["name"], 200) and _line(src["url"], 500) and src["url"].startswith(("http://", "https://"))):
        bad(f"a {src['kind']} source needs a name and an http(s) url")
    return pv


def validate_event_type_v3(et):
    """A v3 event type: every v2 check, with `prevalence` replaced by the v3 baseline. Library records may carry `task_id`, `anchor` and `area` beside it."""
    from .validate import ValidationError
    if not isinstance(et, dict):
        raise ValidationError("event_type: not an object")
    et = {k: v for k, v in et.items() if k not in ("task_id", "anchor", "area")}
    pv = et.get("prevalence")
    validate_prevalence_v3(pv)
    fr = et.get("frequency")
    if isinstance(fr, dict) and "daily_participation" in fr:  # LI.101: a survey's per-day rate is frequency evidence, sourced like a baseline
        d = fr["daily_participation"]
        if not isinstance(d, dict) or set(d) != {"share_per_day", "basis", "confidence", "source"}:
            raise ValidationError("event_type: frequency.daily_participation is {share_per_day, basis, confidence, source}")
        validate_prevalence_v3({"share_engaged": d["share_per_day"], "basis": d["basis"], "cohort": "all", "confidence": d["confidence"],
                                "source": d["source"]})
        et = dict(et, frequency={k: v for k, v in fr.items() if k != "daily_participation"})
    v2 = dict(et, prevalence={"share_engaged": pv["share_engaged"], "basis": pv["basis"]})
    validate_event_type(v2, 2 if "span" in et else 1)  # the library mixes prompt v1 types (stage s01, no span) and v2 types
    return et


def prevalence_baseline(et):
    """The radius input of a type (LI.100): {cohort, share_engaged, confidence, kind}, or None when the type carries no v3 baseline."""
    pv = et.get("prevalence") if isinstance(et, dict) else None
    if not isinstance(pv, dict) or not PREVALENCE_V3_KEYS <= set(pv):
        return None
    return {"cohort": pv["cohort"], "share_engaged": pv["share_engaged"], "confidence": pv["confidence"], "kind": pv["source"]["kind"]}
