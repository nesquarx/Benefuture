"""Sourced depth for education source-first events (P.LI140.9): standards fix the duration, the class fixes the level, code reads the figure.

The 171 education events that passed rarity (graduating from a tertiary programme, graduating with a doctorate, being enrolled in a tertiary programme, per field) carried a sourced share and no depth, and no time-use
activity matches a status. Education has its own standards, so the depth is read from them, never typed:

  level duration      the nominal duration of each tertiary level from the European Commission's ECTS page (cached verbatim, `ects_levels.json`): 60 credits are a year, a short-cycle qualification 90-120 credits, a bachelor's 180 or
                      240, a master's 90 or 120; the figure is the midpoint of the range in years (within x1.17 of either end). The doctoral level has no credit range on the page.
  doctoral duration   DERIVED (LI.142 style, code does the arithmetic, the assumptions are logged): students enrolled / graduates of the level in a year, from Eurostat educ_uoe_enrt03 and educ_uoe_grad02 (a stock over a flow
                      is the time spent per graduate), divided by the bias the same ratio shows at the levels that DO have a standard (it counts dropouts and part-timers, so it runs above the nominal duration: x1.4 to x1.9
                      at ED5 to ED7). Assumption stated in every basis: the doctoral bias equals that of ED5-7. Back-tested on every reporting country (ratio of a country and level, bias from the other two levels, against
                      the standard): the claim is P(within x4 / `source_depth.edu.doctoral_bias_band`), the band being what the untestable assumption may cost.
  weights             a class that names a set of levels (tertiary, ED5-8) takes the mean duration weighted by that field's graduates (a completion) or enrolled students (an enrolment) at each level, from the same tables: the level
                      mix is sourced, exact for the class and the year.
  frequency           a completion or an enrolment in a programme happens once in a life (typical 1 per lifetime), by the event's nature, at `source_first.depth.exact_confidence`; it is stated in the basis as nature, not a
                      measured rate. Frequency x duration must fit its period (a duration of 3.5 years does not fit once a year, so an enrolment is once per lifetime, not per year).

Confidence follows LI.141(a) by analogy: nominal level durations with the class's own level mix are the exact class (`source_depth.edu.fit.exact`, 0.8); a figure whose doctoral part exceeds `source_depth.edu.max_approx_share` of
the weight, or a doctoral class, is derived: tier `approximated`, gated by `bank.gate.depth_approx` on the back-test claim. A level that no standard or figure covers leaves the event held, loudly (`why`).

A class that names no level (the table is a head count of children by age, teachers by level) goes to a runner kind `edu_level_match`: the runner picks one ISCED level code or none, with a fit, and states no figure;
code reads the duration of that level (UNESCO UIS theoretical duration for levels 0 to 4, the standards above for 5 to 8) and the check variant must name the same level (the weaker fit wins; a proxy is under the gate).

Gaming. Picking a longer programme to inflate depth: the level is the class's own (never chosen) for table-first classes; a runner can only name a level from the list, a check variant must agree, a `broader` fit is a proxy under the
gate, and the figure is never shown to the runner. An attempt counted as a completion: a completion class is a graduates table (a count of awards), an enrolment class is an enrolment stock; each states which, the duration
of an enrolment is the programme's nominal length and is never read as completed years, and an enrolment is never admitted at the completion's confidence class (separate rules, separate bases). A stale year: weights are the
cached year's only; a class from another year is held. A thin cell (fewer graduates than `source_depth.edu.min_graduates`) falls back to the all-field doctoral ratio and says so in the basis."""
from __future__ import annotations

import json
import math
import re
import statistics
from pathlib import Path

from . import final_match as fm
from . import source_first as sf
from .canonical import content_hash
from .governed import governed
from .tasks import DEFAULT_PROMPTS, read_prefix
from .validate import ValidationError

SRC = sf.cr.SOURCES
ECTS = SRC / "ects_levels.json"
ENRT_LEVELS, GRAD_LEVELS = SRC / "edu_enrt03_by_level.json", SRC / "edu_grad02_by_level.json"
ENRT_COUNTRIES, GRAD_COUNTRIES = SRC / "edu_enrt03_countries.json", SRC / "edu_grad02_countries.json"
UIS = SRC / "uis_theoretical_duration.json"
EU = "EU27_2020"
AGGREGATES = ("EU27_2020", "EU28")
TERTIARY = ("ED5", "ED6", "ED7", "ED8")
STANDARD_LEVELS = ("ED5", "ED6", "ED7")  # the levels the ECTS page gives a credit range for
TABLES = {"educ_uoe_grad02_ed58": ("completion", TERTIARY), "educ_uoe_grad02_ed8": ("completion", ("ED8",)), "educ_uoe_enrt03": ("enrolment", TERTIARY)}
LIFE_YEARS = 80  # a life, as `sf_depth._comparable` reads a lifetime count
TASK = "edu_level_match"
VERSION = 1
LEVEL_CODES = ("ED0", "ED1", "ED2", "ED3", "ED4", "ED5", "ED6", "ED7", "ED8")
UIS_LEVELS = ("ED0", "ED1", "ED2", "ED3", "ED4")
ANSWER_KEYS = {"task_id", "task_type", "input_hash", "variant", "model", "prompt_version", "verdict", "reason", "level", "fit"}
FITS = ("exact", "broader")
LEAKS = re.compile(r"\d|%|https?:|\bper ?cent\b|\bpercent|\byears?\b|\bmonths?\b|\bECTS\b|\bcredits?\b|\beurostat|\bsurvey|\bstatistic", re.I)


def _bad(msg):
    raise ValidationError(f"edu_level_match: {msg}")


# ---- the cached sources ----
def _doc(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _cube(path):
    """{(geo, field, level): value} of a cached Eurostat cube; positions follow the index values, never the key order of the JSON."""
    d = _doc(path)["data"]
    ids, size = d["id"], d["size"]
    cat = {k: {i: c for c, i in d["dimension"][k]["category"]["index"].items()} for k in ids}
    out = {}
    for flat, v in d["value"].items():
        flat, idx = int(flat), []
        for n in reversed(size):
            idx.insert(0, flat % n)
            flat //= n
        k = {a: cat[a][i] for a, i in zip(ids, idx)}
        out[(k["geo"], k["iscedf13"], k["isced11"])] = v
    return out, d["dimension"]["time"]["category"]["index"]


_CACHE = {}


def _cached(key, fn):
    if key not in _CACHE:
        _CACHE[key] = fn()
    return _CACHE[key]


def clear_cache():
    _CACHE.clear()


def standard_years():
    """{level: (low, high) years} for ED5, ED6, ED7 parsed from the cached ECTS paragraph (`{}` when the paragraph does not state them: the events that need them stay held)."""
    def f():
        try:
            para = _doc(ECTS)["data"]["paragraph"]
        except (OSError, KeyError, ValueError):
            return {}
        per = re.search(r"(\d+) ECTS credits are the equivalent of a full year", para)
        short = re.search(r"short cycle qualification'? typically includes (\d+)-(\d+) ECTS", para)
        first = re.search(r"first cycle[^.]*? either (\d+) or (\d+) ECTS", para)
        second = re.search(r"second cycle[^.]*? equates to (\d+) or (\d+) ECTS", para)
        if not (per and short and first and second):
            return {}
        y = int(per.group(1))
        return {lv: (min(int(m.group(1)), int(m.group(2))) / y, max(int(m.group(1)), int(m.group(2))) / y) for lv, m in (("ED5", short), ("ED6", first), ("ED7", second))}
    return _cached("std", f)


def level_years(level):
    """Nominal years of a level with a standard: the midpoint of its credit range over the credits of a year."""
    lo, hi = standard_years()[level]
    return (lo + hi) / 2


def level_labels():
    """{level code: Eurostat's label} for ED0 to ED8, read from the cached cubes' own dimension labels (levels 0 to 5 from the registry's teacher table, 5 to 8 from the by-level tables), never typed."""
    def f():
        out = {}
        for path in (SRC / "registry" / "educ_uoe_perp01.json", GRAD_LEVELS):
            out.update(_doc(path)["data"]["dimension"]["isced11"]["category"]["label"])
        return {c: out[c] for c in LEVEL_CODES}
    return _cached("labels", f)


def _levels():
    def f():
        e, et = _cube(ENRT_LEVELS)
        g, gt = _cube(GRAD_LEVELS)
        return e, g, et, gt
    return _cached("levels", f)


def counts(table, field, geo=EU):
    """{level: count} of the weight table of a class kind for a field in the cached year: graduates for a completion, enrolled students for an enrolment."""
    e, g, _, _ = _levels()
    cube = e if table == "enrolment" else g
    return {lv: cube[(geo, field, lv)] for lv in TERTIARY if cube.get((geo, field, lv))}


def cached_year():
    _, _, et, gt = _levels()
    return sorted(set(et) & set(gt))[-1]


# ---- the doctoral derivation and its back-test ----
def _ratio(geo, field, level, e=None, g=None):
    e, g = (e, g) if e is not None else (_levels()[0], _levels()[1])
    a, b = e.get((geo, field, level)), g.get((geo, field, level))
    return a / b if a and b else None


def bias():
    """The median over ED5-7 of (enrolled / graduates) over the nominal years, EU-27, field total: how far above the nominal duration the stock-over-flow ratio runs."""
    return statistics.median(_ratio(EU, "TOTAL", lv) / level_years(lv) for lv in STANDARD_LEVELS)


def backtest():
    """{n, errors, p2, p4} of the derivation against the standards, over every reporting country and level of ED5-7 (field total): a country's ratio divided by the bias of the OTHER two levels (EU-27), against the
    level's nominal years; each error is the factor between them (at least 1). The doctoral level itself cannot be tested (no standard), which is the assumption the band pays for."""
    def f():
        e, _ = _cube(ENRT_COUNTRIES)
        g, _ = _cube(GRAD_COUNTRIES)
        b = {lv: _ratio(EU, "TOTAL", lv) / level_years(lv) for lv in STANDARD_LEVELS}
        errs = []
        for geo in sorted({k[0] for k in e} - set(AGGREGATES)):
            for lv in STANDARD_LEVELS:
                r = _ratio(geo, "TOTAL", lv, e, g)
                if r is None:
                    continue
                pred = r / statistics.median(b[x] for x in STANDARD_LEVELS if x != lv)
                errs.append(max(pred, level_years(lv)) / min(pred, level_years(lv)))
        return errs
    errs = _cached("backtest", f)
    n = len(errs)
    return {"n": n, "errors": errs, "p2": sum(x <= 2 for x in errs) / n if n else 0.0, "p4": sum(x <= 4 for x in errs) / n if n else 0.0}


def p_within(factor):
    bt = backtest()
    return sum(x <= factor for x in bt["errors"]) / bt["n"] if bt["n"] else 0.0


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 1.0)
    p, d = k / n, 1 + z * z / n
    c, h = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, (c - h) / d), min(1.0, (c + h) / d))


def derived_confidence():
    """P(the derived doctoral duration is within x4): the back-test's hit rate at x4 divided by the band of the untestable assumption (a hit within x2 of the standard stays within x4 even if the doctoral bias is x2 off)."""
    return round(p_within(4.0 / governed("source_depth.edu.doctoral_bias_band")), 3)


def doctoral_years(field):
    """(years, basis text) of the derived doctoral duration of a field, or (None, why). A thin field cell falls back to the all-field doctoral ratio and says so."""
    e, g, _, _ = _levels()
    n_g = g.get((EU, field, "ED8"), 0)
    use, note = (field, "") if n_g >= governed("source_depth.edu.min_graduates") and e.get((EU, field, "ED8")) else ("TOTAL", f"; the field's cell is thin ({n_g} graduates), so the all-field doctoral ratio stands in")
    r = _ratio(EU, use, "ED8")
    if r is None:
        return None, "no doctoral enrolment and graduate counts to derive from"
    b = bias()
    return r / b, (f"doctoral level derived by code: {e[(EU, use, 'ED8')]} enrolled / {g[(EU, use, 'ED8')]} graduates = {r:.2f} years per graduate (educ_uoe_enrt03 and educ_uoe_grad02, EU-27, {cached_year()}), divided by the bias {b:.2f} "
                   f"of the same ratio at levels 5 to 7 over their nominal duration (assumption: doctoral dropout and part-time behave as theirs, band x{governed('source_depth.edu.doctoral_bias_band')}; back-test of {backtest()['n']} country-levels, "
                   f"P(within x2) {backtest()['p2']:.2f}){note}")


# ---- the class mapping ----
def _frequency(kind):
    what = "a completed programme" if kind == "completion" else "an enrolment in a programme"
    return {"per": "lifetime", "typical": 1, "confidence": governed("source_first.depth.exact_confidence"), "tier": "nature",
            "basis": f"by the event's nature, not a measured rate: {what} happens once in a life (two awards count twice); once a year could not hold a duration of years"}


def fits(frequency, duration):
    """Frequency x duration fits its period (a lifetime is `LIFE_YEARS`; the unit of the duration is years)."""
    per = {"lifetime": LIFE_YEARS, "year": 1}.get(frequency["per"])
    return per is not None and frequency["typical"] * duration["value"] <= per


def class_depth(spec):
    """(notes fields {frequency, duration, duration_basis}, "") for an education spec, or (None, why it stays held). The class names its level or levels (never chosen): the table says which."""
    table = spec.get("table")
    if table not in TABLES:
        return None, "not an education class this module reads"
    kind, levels = TABLES[table]
    field = (spec.get("class_key") or {}).get("iscedf13")
    if not field:
        return None, f"{spec['id']}: the class names no field of education"
    std = standard_years()
    if not std:
        return None, f"{spec['id']}: the standards (ECTS credits per cycle) are not cached or not stated: no level duration"
    if str(spec.get("year")) != cached_year():
        return None, f"{spec['id']}: the class is {spec.get('year')}, the cached level weights are {cached_year()}"
    w = {lv: n for lv, n in counts(kind, field).items() if lv in levels}
    if not w:
        return None, f"{spec['id']}: no {'graduates' if kind == 'completion' else 'enrolled students'} by level in {field}"
    parts, years, notes_d = [], {}, ""
    for lv in w:
        if lv == "ED8":
            y, why = doctoral_years(field)
            if y is None:
                return None, f"{spec['id']}: {why}"
            years[lv], notes_d = y, why
        else:
            years[lv] = level_years(lv)
    total = sum(w.values())
    dur = sum(w[lv] * years[lv] for lv in w) / total
    share8 = w.get("ED8", 0) / total
    derived = share8 > (governed("source_depth.edu.max_approx_share") if len(levels) > 1 else 0.0)
    unit = "graduates" if kind == "completion" else "enrolled students"
    table_ = "educ_uoe_grad02" if kind == "completion" else "educ_uoe_enrt03"
    mix = ", ".join(f"{lv} {w[lv]}" for lv in w)
    basis = (f"nominal programme duration weighted by {unit} of {field} by level (Eurostat {table_}, EU-27, {cached_year()}), levels 5 to 7 from the ECTS credit ranges (60 credits a year)"
             + ("; doctoral level derived by code, assumption in duration_derivation" if "ED8" in w else "") + "; a nominal duration, not the observed time")
    derivation = f"weights ({unit}): {mix}; " + (notes_d + "; " if notes_d else "") + "levels 5 to 7: " + ", ".join(f"{lv} {years[lv]:.2f} years" for lv in w if lv != "ED8") + " (midpoints of the European Commission's ECTS credit ranges: short-cycle 90-120, bachelor's 180 or 240, master's 90 or 120, over 60 credits a year)"
    if derived:
        conf, tier = derived_confidence(), "approximated"
    else:
        conf, tier = governed("source_depth.edu.fit.exact"), "sourced"
    dur_f = {"value": round(dur, 2), "unit": "year", "confidence": conf, "tier": tier, **({"derived": True} if derived else {})}
    freq = _frequency(kind)
    if not fits(freq, dur_f):
        return None, f"{spec['id']}: frequency x duration does not fit its period"
    if not (fm._line(basis) and fm._line(freq["basis"])):
        return None, f"{spec['id']}: a basis is longer than the 300 characters a notes source may name"
    return {"frequency": freq, "duration": dur_f, "duration_basis": basis, "duration_derivation": derivation}, ""


def event_depths(specs=None):
    """({event id: notes fields}, [why an education event stays held]) over the specs."""
    specs = specs if specs is not None else sf.load_specs()
    out, why = {}, []
    for s in specs:
        if s.get("table") in TABLES:
            d, w = class_depth(s)
            if d:
                out[s["id"]] = d
            else:
                why.append(w)
    return out, why


# ---- levels without a table of their own: UIS for levels 0 to 4, the standards for 5 to 8 ----
def uis_years(level):
    """(median years over the EU-27 countries' latest 2020-2024 value, countries used, unmatched names) of UNESCO UIS's theoretical duration of a level 0 to 4."""
    def f():
        d = _doc(UIS)
        eu = {lab for lab in _doc(SRC / "registry" / "demo_pjangroup_countries_2022.json")["data"]["dimension"]["geo"]["category"]["label"].values()}
        geo = {}
        for gid, name in d["geounits"].items():
            for e in eu:
                if name == e or name.startswith(e + " "):
                    geo[gid] = e
        out = {}
        for lv, recs in d["data"].items():
            latest = {}
            for r in recs:
                if r["geoUnit"] in geo and r["value"] is not None and (r["geoUnit"] not in latest or r["year"] > latest[r["geoUnit"]][0]):
                    latest[r["geoUnit"]] = (r["year"], r["value"])
            out[lv] = (statistics.median(v for _, v in latest.values()), len(latest), sorted(eu - {geo[g] for g in latest})) if latest else (None, 0, sorted(eu))
        return out
    return _cached("uis", f)[level]


def level_figure(level):
    """(years, basis, confidence cap tier) of a level's duration: UIS for 0 to 4, the standard for 5 to 7, the derived all-field doctoral for 8; (None, why, None) when no figure."""
    if level in UIS_LEVELS:
        y, n, miss = uis_years(level)
        if y is None:
            return None, f"no UNESCO UIS theoretical duration for {level}", None
        return y, f"UNESCO UIS theoretical duration of {level_labels()[level].lower()}: median of {n} EU-27 countries' latest 2020-2024 value" + (f" ({len(miss)} without a value)" if miss else ""), "sourced"
    if level in STANDARD_LEVELS:
        if not standard_years():
            return None, "no cached ECTS standard", None
        return level_years(level), f"nominal duration of {level_labels()[level].lower()} from the European Commission's ECTS credit range (60 credits a year)", "sourced"
    y, why = doctoral_years("TOTAL")
    return (y, "doctoral duration derived by code (Eurostat educ_uoe_enrt03 / educ_uoe_grad02 over the bias of levels 5 to 7; assumption: doctoral behaves as they do)", "derived") if y is not None else (None, why, None)


def depth_for_level(level, fit):
    """Notes fields for an event whose runner-named level is `level` at `fit` (`exact` or `proxy`): lifetime 1 by nature, the level's nominal duration; a proxy carries `source_depth.edu.fit.proxy` (under the gate)."""
    y, basis, tier = level_figure(level)
    if y is None:
        return None
    conf = governed("source_depth.edu.fit.exact") if fit == "exact" and tier == "sourced" else (derived_confidence() if fit == "exact" else governed("source_depth.edu.fit.proxy"))
    dur = {"value": round(y, 2), "unit": "year", "confidence": conf, "tier": "approximated" if (tier == "derived" and fit == "exact") else "sourced", **({"derived": True} if tier == "derived" else {})}
    freq = _frequency("enrolment")
    text = f"{basis}; the runner named the level ({fit} fit), code read the figure; a nominal duration, not the observed time"
    return {"frequency": freq, "duration": dur, "duration_basis": text} if fits(freq, dur) and fm._line(text) else None


# ---- the runner kind ----
def edu_task(event, variant=0):
    inp = {"id": event["id"], "statement": event["statement"], "focus": event.get("focus")}
    h = content_hash(inp)
    return {"kind": "task", "task_id": f"{h[:16]}-v{variant}", "task_type": TASK, "prompt_version": VERSION, "input_hash": h, "variant": variant, "k": 1, "input": inp, "allowed_verdicts": ["matched", "none"]}


def edu_header(model="haiku", prompts_dir=DEFAULT_PROMPTS):
    return {"kind": "header", "task_type": TASK, "model": model, "prompt_version": VERSION, "prefix": read_prefix(TASK, VERSION, prompts_dir).rstrip("\n")}


def validate_answer(answer, task):
    if not isinstance(answer, dict) or set(answer) != ANSWER_KEYS:
        _bad(f"an answer is exactly {sorted(ANSWER_KEYS)} (the runner states no figure and no confidence)")
    for f in ("task_id", "input_hash", "variant", "prompt_version", "task_type"):
        if answer[f] != task[f]:
            _bad(f"{f} {answer[f]!r} != {task[f]!r}")
    if not fm._line(answer["reason"], 300) or LEAKS.search(answer["reason"]):
        _bad("reason is one line of words about what the event is: no digit, percent, url, length of time or source name")
    if answer["verdict"] == "none":
        if answer["level"] is not None or answer["fit"] is not None:
            _bad("none carries no level and no fit")
        return answer
    if answer["verdict"] != "matched":
        _bad(f"verdict is matched or none, not {answer['verdict']!r}")
    if answer["level"] not in LEVEL_CODES:
        _bad(f"level {answer['level']!r} is not on the offered list")
    if answer["fit"] not in FITS:
        _bad(f"fit is one of {list(FITS)}")
    return answer


def check(batch_lines, answer_lines):
    header = json.loads(batch_lines[0])
    tasks = [json.loads(l) for l in batch_lines[1:] if l.strip()]
    answers = [l for l in answer_lines if l.strip()]
    errors = [f"{len(answers)} answer lines for {len(tasks)} tasks"] if len(answers) != len(tasks) else []
    for n, (task, line) in enumerate(zip(tasks, answers), 1):
        try:
            a = json.loads(line)
            validate_answer(a, task)
            if a.get("model") != header.get("model"):
                _bad("model differs from the batch's")
        except (ValueError, ValidationError) as e:
            errors.append(f"line {n}: {e}")
    return errors


def manifests(d=None):
    return sorted((d or fm.STAGE_DIR).glob(f"{TASK}.v*.manifest.json"))


def _read(files, d):
    out = {}
    for rel in files:
        batch = Path(d) / Path(rel).name
        ans = batch.with_name(batch.stem + ".answers.jsonl")
        if not ans.exists():
            continue
        lines, al = batch.read_text(encoding="utf-8").splitlines(), ans.read_text(encoding="utf-8").splitlines()
        errs = check(lines, al)
        if errs:
            raise ValidationError(f"{ans.name}: {errs[:3]}")
        ids = {json.loads(l)["task_id"]: json.loads(l)["input"]["id"] for l in lines[1:] if l.strip()}
        for a in map(json.loads, (l for l in al if l.strip())):
            out[ids[a["task_id"]]] = a
    return out


def load_answers(d=None):
    d = d or fm.STAGE_DIR
    got = {}
    for mp in manifests(d):
        m = json.loads(mp.read_text(encoding="utf-8"))
        main, chk = _read(m["batches"]["main"], d), _read(m["batches"].get("check", []), d)
        for i, a in main.items():
            got[i] = (a, chk.get(i))
    return got


def matched(main, check_):
    """((level, fit), "") when the answers name a level: the check variant must name the same one (else no figure) and the weaker fit wins; `fit` is `exact` or `proxy`."""
    if main is None or main["verdict"] != "matched":
        return None, "no level matched"
    fit = main["fit"]
    if check_ is not None:
        if check_["verdict"] != "matched" or check_["level"] != main["level"]:
            return None, f"the check variant disagrees ({check_['level'] or 'none'} against {main['level']})"
        fit = main["fit"] if main["fit"] == check_["fit"] else "broader"
    return (main["level"], "exact" if fit == "exact" else "proxy"), ""


def runner_depths(d=None, specs=None, answers=None):
    """{event id: notes fields} for runner-matched events of classes that name no level (a table-first education class is never overridden by an answer)."""
    specs = specs if specs is not None else sf.load_specs()
    own = {s["id"] for s in specs if s.get("table") in TABLES}
    out = {}
    for i, (m, c) in (answers if answers is not None else load_answers(d)).items():
        got, _ = matched(m, c)
        if got and i not in own:
            df = depth_for_level(*got)
            if df:
                out[i] = df
    return out
