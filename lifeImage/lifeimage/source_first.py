"""The source-first round (LI.137, LI.64): event specs built FROM cached official tables, one per indicator class, with the share computed by code.

The domain-first path (refinement waves, candidate events, then rarity) sourced 8 of 103 candidate events: official tables do not measure hyper-specific events. The bank's
earlier entries came largely source-first (`tools/build_registry_events.py`): the table's class defines the event, so the rate is the table's own cell. This module generalises that:

  `data/library/sources/source_first_plan.json`   the reviewed plan (tools/build_source_first_plan.py): per table the class dimension, fixed dimensions, kept classes, denominator, fit
  `registry/<cache>.json`                         the cached cubes (tools/fetch_source_tables.py): url, retrieval date, the API response unchanged
  `inventory()`                                   every class of every planned table, with its cell, year and the reason it is excluded when it is
  `used_classes()` / `audit()`                    which classes a bank entry or pending candidate already uses; counts by field and table (LI.130/131 fields first)
  `build_specs()`                                 a spec per unused usable class (share by `candidate_rarity.compute`, snippet, locator, retrieval date, denominator, field, domain hints)
  `draft_task` / `validate_draft`                the `source_statement` kind: a runner writes one plain statement of a person in the class (never given a figure, url or domain)
  `events_from_drafts`                           drafted statements joined to their specs' sourced notes: the event rows blind v12 and the final match read

Gaming notes. The exploit is a figure, class or url that no table gives, or one class entering twice (as two events, or once here and once in the bank). Guards: a class is a code read from
the cached cube's own dimension, never typed; the share, snippet and locator are produced by `candidate_rarity.compute`, and `recompute_share` re-derives them from the cube; a class id is
unique across specs, bank entries and pending candidates (`used_classes`), and a multi-class table the bank cites without a class code is held back whole; absence classes (`Never`, `None`), aggregates
and overlapping nested classes are excluded by the plan with a reason; an aggregate never repeats its parts. The runner sees the class text and the table title only: no rate, url, domain or
bank content; its statement is linted for leaked statistics and source names. Confidence is P(true share within x2) for the fit of the class to the event, never above 0.85."""
from __future__ import annotations

import hashlib
import itertools
import json
import re
from pathlib import Path

from . import candidate_rarity as cr
from .governed import governed
from .canonical import canonical_json, content_hash
from .tasks import DEFAULT_PROMPTS, read_prefix
from .validate import ValidationError

ROOT = Path(__file__).resolve().parent.parent
PLAN = cr.SOURCES / "source_first_plan.json"
LI130 = ROOT / "data" / "library" / "li130"
SPECS = LI130 / "source_first_specs.jsonl"
AUDIT = LI130 / "source_first_audit.json"
BANK = ROOT / "data" / "library" / "event_types_v4_events.jsonl"
PROPOSALS = LI130 / "promotion_proposals.jsonl"
BATCHES = ROOT / "data" / "batches" / "library"

FIELDS = ("education", "policy", "health", "academia", "science", "arts", "early_childhood", "other")
PRIORITY = FIELDS[:7]  # LI.130/131: the seven fields first (the arts weigh less, LI.131: the plan keeps them in the set but the drafting order puts them last of the seven)
DRAFT_ORDER = ("education", "policy", "health", "academia", "science", "early_childhood", "arts", "other")
FIELD_COARSE = {"education": ["c.higher_education", "c.school_education"], "policy": ["c.government_services", "c.political_participation"], "health": ["c.medical_care", "c.preventive_health"],
                "academia": ["c.research_training"], "science": ["c.science_research_work"], "arts": ["c.cultural_visits", "c.reading"], "early_childhood": ["c.early_childhood_education"], "other": []}
TASK = "source_statement"
VERSION = 1
ROUND = "sf1"
VOICES = ("diary", "message", "report", "life_story", "log")
MAX_WORDS = 50
LEAKS = re.compile(r"%|\bper ?cent\b|\bpercent|\bisced\b|\beurostat\b|\bsurvey|\bstatistic|\bindicator|\bcategory\b|\bEU-?27\b|\bEHIS\b|\btable\b|\bclass:", re.I)
PRIOR_ES = "not used"


def _bad(msg):
    raise ValidationError(f"source_first: {msg}")


def _jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def load_plan(path=PLAN):
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ---- the classes of a planned table ----
def _labels(d, dim, code):
    return d["dimension"][dim]["category"].get("label", {}).get(code, code)


def _match(rule, code):
    """An `include` rule: a list is exact codes, a string is a regex."""
    if rule is None:
        return True
    return code in rule if isinstance(rule, list) else re.search(rule, code) is not None


def _excluded(rules, code):
    return any(re.fullmatch(r, code) for r in (rules or []))


def class_dims(tp, d):
    skip = {"time"} | ({"geo"} if tp["kind"] in ("hetus_median", "sum_over_countries") else set())
    return [k for k, n in zip(d["id"], d["size"]) if n > 1 and k not in tp["fixed"] and k not in skip]


def class_id(tp, key):
    return f"{tp['id']}|" + ",".join(f"{k}={v}" for k, v in sorted(key.items()))


def _years(d, tp, base):
    """Times of the cube, latest first, with a usable value for the class (a cell; or enough countries for the per-country kinds)."""
    out = []
    for t in sorted(d["dimension"]["time"]["category"]["index"], reverse=True):
        if tp["kind"] in ("hetus_median", "sum_over_countries"):
            n = sum(1 for g in d["dimension"]["geo"]["category"]["index"] if cr.cell(d, geo=g, time=t, **base) is not None)
            ok = n >= (5 if tp["kind"] == "hetus_median" else 15) and (tp["kind"] != "sum_over_countries" or t == "2022")  # the per-country denominators are the 2022 file's
        else:
            ok = cr.cell(d, time=t, **base) is not None
        if ok:
            out.append(t)
    return out


def _field(tp, key):
    first = key[sorted(key)[0]] if key else ""
    by = tp.get("field_by_code") or {}
    if first in by:
        return by[first]
    for prefix, f in tp.get("field_rules") or []:
        if first.startswith(prefix):
            return f
    return tp["field"]


def inventory(plan=None):
    """Every class of every planned table: {class_id, table, key, label, what, field, year, map, status, reason}; status `candidate` (usable) or `excluded` (with the reason)."""
    plan = plan or load_plan()
    out = []
    for tp in plan["tables"]:
        _, _, d = cr.load_cube(tp["cache"])
        for dim, code in (tp.get("expect") or {}).items():  # a unit the plan relies on (thousand persons) must be the cube's own
            if dim in d["dimension"] and code not in d["dimension"][dim]["category"]["index"]:
                _bad(f"{tp['id']}: the cube's {dim} is not {code}")
        dims = class_dims(tp, d)
        codes = {k: list(d["dimension"][k]["category"]["index"]) for k in dims}
        combos = [dict(zip(dims, c)) for c in itertools.product(*(codes[k] for k in dims))] if dims else [{}]
        keep, rows = [], []
        for key in combos:
            why = None
            for k, c in key.items():
                lab = _labels(d, k, c)
                if not _match((tp.get("include") or {}).get(k), c) or _excluded((tp.get("exclude") or {}).get(k), c):
                    why = "the plan keeps disjoint event-like classes: this one is an aggregate, an absence or an overlapping class of the table"
                elif tp.get("exclude_label") and re.search(tp["exclude_label"], lab, re.I):
                    why = "the class is a residual or generic category (not elsewhere classified, generic, total or none)"
            rows.append((key, why))
            if why is None:
                keep.append(key)
        for key, why in rows:
            row = {"class_id": class_id(tp, key), "table": tp["id"], "dataset": tp["table"], "key": key, "label": " / ".join(_labels(d, k, key[k]) for k in sorted(key)) if key else d["label"],
                   "field": _field(tp, key), "status": "excluded" if why else "candidate", "reason": why}
            if not why:
                base = {**tp["fixed"], **key}
                ys = [y for y in _years(d, tp, base)]
                if not ys:
                    row.update(status="excluded", reason="the cube holds no value for this class")
                elif int(ys[0]) < int(tp["min_year"]):
                    row.update(status="excluded", reason=f"the latest value is from {ys[0]}, older than the plan's {tp['min_year']} floor")
                else:
                    row["year"] = ys[0]
                    row["map"] = {"table": tp["table"], "cache": tp["cache"], "kind": tp["kind"], "filters": {**base, "time": ys[0]}, "population": tp["population"], "year": ys[0],
                                  "confidence": tp["confidence"], "stock_or_flow": tp["stock_or_flow"], "fit": tp["fit"]}
                    if tp.get("scale"):
                        row["map"]["scale"] = tp["scale"]
                    if tp["kind"] == "sum_over_countries":
                        row["map"]["filters"] = {k: v for k, v in row["map"]["filters"].items() if k != "geo"}
                    row["what"] = tp["what"].format(label=row["label"])
                    try:
                        row["computed"] = cr.compute(row["map"])
                        if row["computed"]["share_pure"] < governed("source_first.min_share"):
                            row.update(status="excluded", reason=f"the share {row['computed']['share_pure']} is below the {governed('source_first.min_share')} floor (less than one significant digit after rounding)")
                    except ValidationError as e:  # a zero cell, a share outside (0, 1] or a missing denominator: no usable share, said so
                        row.update(status="excluded", reason=f"no usable share: {str(e)[:120]}")
            out.append(row)
        if tp.get("leaf_only") and dims:  # among the classes that have a value: a class with a valued finer class under it is an aggregate of it (an aggregate never repeats its parts)
            first = dims[0]
            mine = [r for r in out if r["table"] == tp["id"] and r["status"] == "candidate"]
            for r in mine:
                if any(o is not r and o["key"][first] != r["key"][first] and o["key"][first].startswith(r["key"][first]) for o in mine):
                    r.update(status="excluded", reason="an aggregate of finer classes of the table that have values (leaf classes only)")
    return out


# ---- which classes the bank and the pending candidates already use ----
def _entry_blob(e):
    pv = e.get("prevalence") or {}
    src = pv.get("source") or {}
    prov = e.get("provenance") or {}
    return " ".join(str(x) for x in (pv.get("basis"), src.get("name"), src.get("url"), prov.get("notes"), json.dumps(prov.get("sources", ""))) if x)


def _has_token(blob, code):
    return re.search(r"(?<![A-Za-z0-9_])" + re.escape(code) + r"(?![A-Za-z0-9_])", blob) is not None


_GENERIC = {"internet", "use", "used", "using", "persons", "individuals", "individual", "people", "frequency", "total"}


def _stems(text):
    return {w[:5] for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in _GENERIC and w not in _STOP}


def _label_in_blob(label, blob):
    """True when the class label's distinctive words (five-letter stems; generic words dropped) are all in the entry's text."""
    want, have = _stems(label), _stems(blob)
    return bool(want) and want <= have


def used_classes(bank_path=BANK, plan=None, inv=None):
    """{"exact": {class ids a bank entry or pending candidate uses}, "table_only_multi": {plan tables the bank cites without any class code of that table, with more than one class}, "via": {class id: source}}."""
    plan = plan or load_plan()
    inv = inv if inv is not None else inventory(plan)
    by_table: dict[str, list[dict]] = {}
    for r in inv:
        by_table.setdefault(r["table"], []).append(r)
    exact, table_only, via = set(), set(), {}
    blobs = [(e.get("id"), _entry_blob(e)) for e in _jl(bank_path) if not str(e.get("id", "")).startswith("sf.")]  # a source-first event admitted to the bank IS its spec, not a second use of the class (LI.141 lets them through the rarity gate)
    for tp in plan["tables"]:
        classes = by_table.get(tp["id"], [])
        codes_of_table = {c for r in classes for c in r["key"].values()}
        for eid, blob in blobs:
            if tp["table"].lower() not in blob.lower():
                continue
            hit = False
            for r in classes:
                if (r["key"] and all(_has_token(blob, c) for c in r["key"].values())) or not r["key"]:  # a single-class table cited at all is used
                    exact.add(r["class_id"]); via[r["class_id"]] = f"bank {eid}"; hit = True
            if not hit and not any(_has_token(blob, c) for c in codes_of_table) and len([r for r in classes if r["key"]]) > 1:
                code_like = re.findall(r"(?<![A-Za-z0-9_])[A-Z][A-Z0-9_]*[0-9][A-Z0-9_\-]*(?![A-Za-z0-9_])", blob.replace(tp["table"], ""))
                if code_like:
                    continue
                # the entry names the table and no class code: match its words to the class labels; the matched classes (and the parts of a matched aggregate) are used;
                # an entry that matches none leaves its class unknown, so none of the table's classes is offered
                matched = [r for r in classes if _label_in_blob(r["label"], blob)]
                if not matched:
                    table_only.add(tp["id"])
                for r in matched:
                    exact.add(r["class_id"]); via[r["class_id"]] = f"bank {eid} (by the class's words)"
                    for part in (tp.get("parts") or {}).get(list(r["key"].values())[0], []):
                        for q in classes:
                            if part in q["key"].values():
                                exact.add(q["class_id"]); via[q["class_id"]] = f"bank {eid} (a part of the aggregate it covers)"
    m = cr.load_map()["events"]
    for eid, e in m.items():
        if e.get("verdict") != "sourced":
            continue
        for tp in plan["tables"]:
            if e["table"] not in (tp["table"], tp["cache"]):
                continue
            for r in by_table.get(tp["id"], []):
                f = e["filters"]
                if all(f.get(k) == v for k, v in r["key"].items()):
                    exact.add(r["class_id"]); via[r["class_id"]] = f"pending candidate {eid}"
    return {"exact": exact, "table_only_multi": table_only, "via": via}


def audit(plan=None, bank_path=BANK):
    plan = plan or load_plan()
    inv = inventory(plan)
    used = used_classes(bank_path, plan, inv)
    rows = []
    for r in inv:
        if r["status"] == "excluded":
            st = "excluded"
        elif r["class_id"] in used["exact"]:
            st = "used"
        elif r["table"] in used["table_only_multi"]:
            st = "held_back"
        else:
            st = "unused_usable"
        rows.append((r, st))
    zero = {"classes": 0, "used": 0, "held_back": 0, "unused_usable": 0, "excluded": 0}
    out = {"classes": len(rows), **{k: sum(1 for _, s in rows if s == k) for k in zero if k != "classes"}, "by_field": {}, "by_table": {}, "excluded_rows": [], "used_rows": [], "held_back_tables": sorted(used["table_only_multi"])}
    for r, st in rows:
        for bucket, key in ((out["by_field"], r["field"]), (out["by_table"], r["table"])):
            b = bucket.setdefault(key, dict(zero))
            b["classes"] += 1
            b[st] += 1
        if st == "excluded":
            out["excluded_rows"].append({"class_id": r["class_id"], "reason": r["reason"]})
        if st == "used":
            out["used_rows"].append({"class_id": r["class_id"], "via": used["via"].get(r["class_id"], "")})
    out["by_field"] = {f: out["by_field"][f] for f in FIELDS if f in out["by_field"]}
    out["by_table"] = dict(sorted(out["by_table"].items()))
    out["priority_fields_unused_usable"] = sum(out["by_field"].get(f, {}).get("unused_usable", 0) for f in PRIORITY)
    return out


# ---- domain hints (never shown to a runner; the final matcher decides from its own shortlist) ----
_STOP = set("a an the of and or in on at to for with by from as is was were be been this that these those who which their his her they it its into than then not no also but any all one two three used use using took take taken had have has did do done made make person people while within over under about per during more most least".split())


def _tokens(text):
    return {w for w in re.findall(r"[a-z]{3,}", text.lower()) if w not in _STOP}


def _cards():
    from .render.basemap import load_all_cards
    return load_all_cards(ROOT)


def _promoted_fine():
    if not PROPOSALS.exists():
        return set()
    return {r["domain_id"] for r in _jl(PROPOSALS) if r.get("kind") == "fine_domain" and r.get("domain_id")}


def suggest_domains(text, field, cards=None, promoted=None):
    """Up to two fine domains (the promoted waves 1-2 domains win ties: the "domain enhancement") and the field's default coarse domains, each `{id, channel, reason}`; hints only."""
    cards = cards if cards is not None else _cards()
    promoted = promoted if promoted is not None else _promoted_fine()
    want = _tokens(text)
    floor = governed("source_first.min_domain_overlap")
    scored = []
    for c in cards:
        if c["level"] != "fine":
            continue
        have = _tokens(c["label"] + " " + " ".join(a["text"] if isinstance(a, dict) else str(a) for a in c.get("aliases", [])[:1]))
        label_tokens = _tokens(c["label"])
        common = want & label_tokens
        if common and len(common) / len(label_tokens) >= floor and any(len(w) >= 5 for w in common):
            scored.append((len(common) / len(label_tokens) + (0.01 if c["id"] in promoted else 0.0), c["id"], c["label"], sorted(common)))
    scored.sort(key=lambda x: (-x[0], x[1]))
    out = [{"id": i, "channel": "doing", "reason": f"words shared with the class: {', '.join(w)}" + ("; a promoted fine domain of refinement waves 1-2" if i in promoted else "")} for _, i, _, w in scored[:2]]
    known = {c["id"] for c in cards}
    out += [{"id": i, "channel": "doing", "reason": f"the usual coarse domain of the {field.replace('_', ' ')} field"} for i in FIELD_COARSE.get(field, []) if i in known]
    return out


# ---- specs ----
def spec_id(class_id_):
    return "sf." + hashlib.sha1(class_id_.encode("utf-8")).hexdigest()[:10]


def build_specs(plan=None, bank_path=BANK, cards=None):
    """A spec per unused usable class, in id order. The share, snippet, locator and denominator are `candidate_rarity.compute` of the class's map entry."""
    plan = plan or load_plan()
    inv = inventory(plan)
    used = used_classes(bank_path, plan, inv)
    titles = {tp["id"]: tp for tp in plan["tables"]}
    cards = cards if cards is not None else _cards()
    promoted = _promoted_fine()
    specs = []
    for r in inv:
        if r["status"] != "candidate" or r["class_id"] in used["exact"] or r["table"] in used["table_only_multi"]:
            continue
        c = r["computed"]
        tp = titles[r["table"]]
        _, _, d = cr.load_cube(tp["cache"])
        specs.append({"id": spec_id(r["class_id"]), "class_id": r["class_id"], "table": r["table"], "dataset": r["dataset"], "class_key": r["key"], "class_label": r["label"], "what": r["what"],
                      "table_title": d["label"], "field": r["field"], "year": r["year"], "share_pure": c["share_pure"], "prevalence": c["prevalence"], "snippet": c["snippet"],
                      "locator": c["locator"], "retrieved_on": c["retrieved_on"], "quote": c["quote"], "stock_or_flow": c["stock_or_flow"], "fit": c["fit"], "map": r["map"],
                      "ages": tp.get("ages"), "population": c["prevalence"]["denominator"]["population"],
                      "intended_domains": suggest_domains(f"{r['label']} {tp.get('topic', '')}", r["field"], cards, promoted)})
    specs.sort(key=lambda s: s["id"])
    ids = [s["id"] for s in specs]
    if len(ids) != len(set(ids)):
        _bad("two classes hash to one spec id")
    return specs


def write_specs(specs, path=SPECS):
    Path(path).write_text("".join(json.dumps(s, ensure_ascii=False, sort_keys=True) + "\n" for s in specs), encoding="utf-8")


def load_specs(path=SPECS):
    return _jl(path)


def recompute_share(spec):
    """The share re-derived from the cached cube (the spec's own map entry): the guard against a figure no table gives."""
    return cr.compute(spec["map"])["share_pure"]


# ---- the drafting kind ----
def _age(spec, i=0):
    m = re.search(r"Less than (\d)\s+years?", spec["class_label"])
    if m:
        return max(0, int(m.group(1)) - 1)
    m = re.search(r"(\d)\s+years?", spec["class_label"]) if spec["table"] == "educ_uoe_enrp02" else None  # the class is the child's age
    if m:
        return int(m.group(1))
    ages = spec.get("ages") or [24, 31, 38, 45, 52, 63]
    return ages[int(hashlib.sha1(spec["id"].encode()).hexdigest(), 16) % len(ages)]


def draft_task_input(spec, voice):
    """What the runner sees: the class text, the table's title (its own wording), the kind of person and the voice. Never a figure, a url, a domain or the bank."""
    return {"item": {"id": spec["id"], "what": spec["what"], "table_title": spec["table_title"], "age_hint": _age(spec), "voice": voice, "population": spec["population"].split(" (")[0].replace("EU-27 total population", "people living in the European Union").replace("EU-27", "European Union")}}


def draft_task(spec, voice=None):
    voice = voice or VOICES[int(hashlib.sha1(spec["id"].encode()).hexdigest(), 16) % len(VOICES)]
    inp = draft_task_input(spec, voice)
    h = content_hash(inp)
    return {"kind": "task", "task_id": f"{h[:16]}-v0", "task_type": TASK, "prompt_version": VERSION, "input_hash": h, "variant": 0, "k": 1, "input": inp, "allowed_verdicts": ["written"]}


def draft_header(model="haiku", prompts_dir=DEFAULT_PROMPTS):
    return {"kind": "header", "task_type": TASK, "model": model, "prompt_version": VERSION, "prefix": read_prefix(TASK, VERSION, prompts_dir).rstrip("\n")}


def validate_draft(answer, task):
    if not isinstance(answer, dict):
        _bad("answer is not a dict")
    for f in ("task_id", "input_hash"):
        if answer.get(f) != task.get(f):
            _bad(f"{f} {answer.get(f)!r} != {task.get(f)!r}")
    if answer.get("verdict") != "written":
        _bad(f"verdict must be 'written', got {answer.get('verdict')!r}")
    st, focus, reason = answer.get("statement"), answer.get("focus"), answer.get("reason")
    if not isinstance(st, str) or not st.strip() or "\n" in st:
        _bad("statement must be one non-empty line")
    n = len(st.split())
    if not 6 <= n <= MAX_WORDS:
        _bad(f"statement must be 6 to {MAX_WORDS} words, got {n}")
    if LEAKS.search(st):
        _bad(f"statement leaks a statistic or source word: {LEAKS.search(st).group(0)!r}")
    if not isinstance(focus, str) or not focus.strip() or "\n" in focus or (focus != "the narrator" and focus not in st):
        _bad("focus must be 'the narrator' or the name or phrase the statement uses for the person, copied word for word")
    if not isinstance(reason, str) or not reason.strip() or "\n" in reason:
        _bad("reason must be one non-empty line")
    return answer


def check_drafts(batch_lines, answer_lines):
    header = json.loads(batch_lines[0])
    tasks = [json.loads(l) for l in batch_lines[1:] if l.strip()]
    answers = [l for l in answer_lines if l.strip()]
    errors = [f"{len(answers)} answer lines for {len(tasks)} tasks"] if len(answers) != len(tasks) else []
    for n, (task, line) in enumerate(zip(tasks, answers), 1):
        try:
            a = json.loads(line)
            validate_draft(a, task)
            for f in ("variant", "prompt_version"):
                if a.get(f) != task.get(f):
                    _bad(f"{f} differs from the task's")
            if a.get("model") != header.get("model"):
                _bad("model differs from the batch's")
        except (ValueError, ValidationError) as e:
            errors.append(f"line {n}: {e}")
    return errors


def draft_order(specs):
    """Priority fields first (LI.130/131), then by id."""
    rank = {f: i for i, f in enumerate(DRAFT_ORDER)}
    return sorted(specs, key=lambda s: (rank[s["field"]], s["id"]))


def pilot_ids(specs, n=10):
    """About ten specs for the first run (LI.97): one per field in draft order, then the next of each field, so the pilot spans the fields."""
    by = {}
    for s in draft_order(specs):
        by.setdefault(s["field"], []).append(s["id"])
    out, depth = [], 0
    while len(out) < n and any(len(v) > depth for v in by.values()):
        for f in DRAFT_ORDER:
            if len(by.get(f, [])) > depth and len(out) < n:
                out.append(by[f][depth])
        depth += 1
    return out


def _chunks(items, size):
    n = -(-len(items) // size)
    q, r = divmod(len(items), n) if n else (0, 0)
    out, i = [], 0
    for k in range(n):
        m = q + (1 if k < r else 0)
        out.append(items[i:i + m])
        i += m
    return out


def stage_split(specs, pilot=10, s100=100, size=25):
    """{name: specs}: the pilot of about 10, the next about 100 in parts of about 25, then the rest in parts of about 25 (LI.97 stages: 10, 100, 500)."""
    ordered = draft_order(specs)
    pil = set(pilot_ids(specs, pilot))
    first = [s for s in ordered if s["id"] in pil]
    rest = [s for s in ordered if s["id"] not in pil]
    out = {"pilot10": first}
    for i, ch in enumerate(_chunks(rest[:s100], size)):
        out[f"s100.part{i}"] = ch
    for i, ch in enumerate(_chunks(rest[s100:], size)):
        out[f"s500.part{i}"] = ch
    return out


def write_draft_batches(specs, out_dir=BATCHES, model="haiku"):
    """Writes `source_statement.v1.sf1.<stage>.jsonl`; returns {name: task count}."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    head = json.dumps(draft_header(model), sort_keys=True, ensure_ascii=False)
    done = {}
    for stage, part in stage_split(specs).items():
        name = f"{TASK}.v{VERSION}.{ROUND}.{stage}.jsonl"
        (out_dir / name).write_text("\n".join([head] + [canonical_json(draft_task(s)) for s in part]) + "\n", encoding="utf-8")
        done[name] = len(part)
    return done


# ---- from drafts to events, blind batches and the final match ----
def events_from_drafts(specs, drafts):
    """The event rows (`final_match.source_from_event` shape) of the specs, each with its drafted statement and focus. A spec without a draft raises: no statement, no event."""
    out = []
    for s in specs:
        d = drafts.get(s["id"])
        if d is None:
            _bad(f"{s['id']} has no drafted statement")
        notes = {"prevalence": s["prevalence"], "sources": [s["prevalence"]["source"]["url"]], "quote": s["quote"], "retrieved_on": s["retrieved_on"], "snippet": s["snippet"], "locator": s["locator"]}
        out.append({"id": s["id"], "round": ROUND, "track": "source_first", "statement": d["statement"], "focus": d["focus"], "notes": notes, "intended_domains": s["intended_domains"]})
    return out


def load_drafts(batch_answer_pairs):
    """{spec id: {statement, focus}} from validated draft answers joined through their batches."""
    got = {}
    for batch, answers in batch_answer_pairs:
        lines = Path(batch).read_text(encoding="utf-8").splitlines()
        errs = check_drafts(lines, Path(answers).read_text(encoding="utf-8").splitlines())
        if errs:
            _bad(f"{Path(answers).name}: " + "; ".join(errs[:3]))
        tasks = [json.loads(l) for l in lines[1:] if l.strip()]
        for t, a in zip(tasks, (json.loads(l) for l in Path(answers).read_text(encoding="utf-8").splitlines() if l.strip())):
            got[t["input"]["item"]["id"]] = {"statement": a["statement"], "focus": a["focus"]}
    return got


def write_blind_batches(events, out_dir=BATCHES, size=25):
    from . import two_pass as tp
    names = []
    for i, part in enumerate(_chunks(sorted(events, key=lambda e: e["id"]), size)):
        b = tp.build_blind_batches([{"id": e["id"], "text": e["statement"], "focus": e.get("focus")} for e in part], variants=1, max_tasks=len(part), prompt_version=12, model="haiku")
        (lines,) = b.values()
        p = Path(out_dir) / f"blind.v12.{ROUND}.part{i}.jsonl"
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        names.append(p.name)
    return names


def blind_batches(batches_dir=BATCHES, name=ROUND):
    """Every `blind.v12.<name>.partN.jsonl`, whatever the number of digits in N, in numeric order."""
    import re
    got = [p for p in Path(batches_dir).glob(f"blind.v12.{name}.part*.jsonl") if re.fullmatch(rf"blind\.v12\.{re.escape(name)}\.part\d+\.jsonl", p.name)]
    return sorted(got, key=lambda p: int(re.search(r"part(\d+)\.jsonl$", p.name).group(1)))


def build_final_match(events, batches_dir=BATCHES, out_dir=None, name=ROUND):
    """`final_match.v3.<name>.partN[.check].jsonl` from the events and their blind answers (`blind.v12.<name>.partN.answers.jsonl`); blocked while an event has no blind answer."""
    from . import final_match as fm
    got = {}
    for batch in blind_batches(batches_dir, name):
        ans = batch.with_name(batch.stem + ".answers.jsonl")
        if ans.exists():
            got.update(fm.load_blind(batch, ans))
    missing = [e["id"] for e in events if e["id"] not in got]
    if missing:
        return {"blocked": f"{len(missing)} of {len(events)} events have no blind v12 answer yet", "missing_blind": missing}
    builder = fm.Builder(version=cr.STAGE7_VERSION)
    sources = sorted((fm.source_from_event(e) for e in events), key=lambda s: s["id"])
    paths = fm.write_stage(sources, got, builder, name, out_dir or fm.STAGE_DIR, max_tasks=25, version=cr.STAGE7_VERSION)
    manifest = fm.write_manifest(name, "source_first", cr.STAGE7_VERSION, sources, paths, builder, out_dir or fm.STAGE_DIR)  # the rebuild replays a stage only through its manifest
    return {"manifest": str(manifest), "built": {k: [str(p) for p in v] for k, v in paths.items()}, "events": [s["id"] for s in sources]}
