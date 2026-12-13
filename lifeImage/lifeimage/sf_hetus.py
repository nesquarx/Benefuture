"""Sourced depth from Eurostat HETUS time use (P.LI140.8): a runner classifies, code reads the figure.

The depth of a source-first event (how often, how long) was left to runner estimates, which showed no skill over a constant guess (`sf_depth_calibration`: within x2 0.44 against 0.62). Where the event is an
activity the harmonised European time-use surveys measure, the figure is sourced instead. The cached cube (`tus_00age`, 2010 round, age and sex total; `tools/fetch_hetus.py`) holds, per activity and country:

  PTP_TIME   minutes spent on the activity on a diary day among the people who did it that day (the duration: time per PARTICIPATING DAY, a sum of that day's episodes, never one episode)
  PTP_RT     the share of people who did it on a diary day (the frequency: a daily rate, the share of days with the activity, never a count of episodes)

The dataset offers one more unit, TIME_SP (the population-average time, the product of the two), and no per-episode figure; the figures here are the median over the countries reporting.

The runner's task (`hetus_match`) is a classification: the statement and the list of activities (codes and labels) in, one activity code or `none` out, with a fit (`exact`: the activity is what the event is;
`broader`: the activity also covers quite different things, or the event is a part of it) and a reason in words. It states no figure and no confidence. Code reads the figures and sets the confidence by the fit
(LI.141(a) by analogy: an exact activity with the survey's median over countries is the 'other' tier, 0.8; a broader activity is a proxy, 0.65, under the depth gate, so it is held).

Gaming guards. Picking a broad activity to get some figure: aggregates and catch-alls are never offered (`BROAD`) and are proxies by code wherever a class itself is one (a table-first class), and a proxy waits. A per-day sum standing in for an occurrence: every figure's
basis says per diary day, not per occurrence, and only the frequency the wording does not fix is filled from the rate. A runner choosing the activity by the figure it wants: it is never shown a figure (the prompt lists codes
and labels only); a check variant must give the same code (else no figure) and the weaker fit wins. A code outside the list (an aggregate, a catch-all, the total or an unspecified-time code are not on it): rejected. A figure smuggled into the reason: rejected."""
from __future__ import annotations

import json
import re
import statistics
from pathlib import Path

from . import final_match as fm
from . import source_first as sf
from .canonical import content_hash
from .governed import governed
from .tasks import DEFAULT_PROMPTS, read_prefix
from .validate import ValidationError

HETUS_TIME = sf.cr.SOURCES / "hetus_tus_00age_ptp_time.json"
HETUS_RT = sf.cr.SOURCES / "hetus_tus_00age_ptp_rt.json"
TASK = "hetus_match"
VERSION = 2  # the prompt of new batches (v2: an item done within an activity is a part of it); v1 batches and their answers still read
ROUND = "2010"
ANSWER_KEYS = {"task_id", "task_type", "input_hash", "variant", "model", "prompt_version", "verdict", "reason", "activity", "fit"}
FITS = ("exact", "broader")
# aggregates (they contain other listed activities) and catch-alls: a match to one is a proxy whatever the runner says
BROAD = frozenset({"AC0", "AC03", "AC1_TR", "AC2", "AC3", "AC37_39", "AC4-8", "AC9A"})
# activities whose day-time is a container of many items (the whole of every meal, not an apple or a glass within it): never an exact fit by code, so an item within one waits. Rule: the day's time of such an
# activity is the sum of whole occasions; a figure for one item cannot be read from it. Cost: a whole-meal event also waits. Extend with a reviewed activity, never from a runner's answer.
CONTAINER = frozenset({"AC02"})
LEAKS = re.compile(r"\d|%|https?:|\bper ?cent\b|\bpercent|\bminutes?\b|\bhours?\b|\beurostat|\bHETUS\b|\bsurvey|\bstatistic", re.I)


def _bad(msg):
    raise ValidationError(f"hetus_match: {msg}")


# ---- the sourced figures ----
def medians(path, unit, parse=float, year=ROUND):
    """{acl00: (median over countries, countries)} of the cube's `unit` for age total, sex total and `year`; positions follow the cube's index values, never the key order of the JSON."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))["data"]
    ids, size = d["id"], d["size"]
    cat = {k: d["dimension"][k]["category"]["index"] for k in ids}
    strides, acc = [], 1
    for n in reversed(size):
        strides.insert(0, acc)
        acc *= n
    out = {}
    for code in cat["acl00"]:
        vals = []
        for g in cat["geo"]:
            pos = {"freq": cat["freq"]["A"], "unit": cat["unit"][unit], "sex": cat["sex"]["T"], "age": cat["age"]["TOTAL"], "acl00": cat["acl00"][code], "geo": cat["geo"][g], "time": cat["time"][year]}
            v = d["value"].get(str(sum(pos[k] * strides[j] for j, k in enumerate(ids))))
            if v:
                vals.append(parse(v))
        if vals:
            out[code] = (statistics.median(vals), len(vals))
    return out


def _minutes(v):
    h, m = v.split(":")
    return int(h) * 60 + int(m)


_CACHE = {}


def _tables():
    key = (str(HETUS_TIME), str(HETUS_RT))
    if key not in _CACHE:
        labels = json.loads(Path(HETUS_TIME).read_text(encoding="utf-8"))["data"]["dimension"]["acl00"]["category"]
        order = [c for c, _ in sorted(labels["index"].items(), key=lambda kv: kv[1])]
        _CACHE[key] = (labels["label"], order, medians(HETUS_TIME, "PTP_TIME", _minutes), medians(HETUS_RT, "PTP_RT", float))
    return _CACHE[key]


def all_activities():
    """[(code, label)] with both a time and a rate, in the cube's order, without the total and the unspecified-time codes (aggregates included: a table-first class may be one)."""
    labels, order, tm, rt = _tables()
    return [(c, labels[c]) for c in order if c != "TOTAL" and not c.endswith("NSP") and c in tm and c in rt]


def activities():
    """[(code, label)] the runner may name: the specific activities. Aggregates and catch-alls (`BROAD`) are never offered, since a match to one gives no figure; the runner answers none."""
    return [(c, l) for c, l in all_activities() if c not in BROAD]


def figures(code):
    """{code, label, minutes, n_time, rate, n_rate} of one activity: minutes per participating diary day and the share of people doing it on a diary day (0 to 1), medians over countries."""
    labels, _, tm, rt = _tables()
    return {"code": code, "label": labels[code], "minutes": tm[code][0], "n_time": tm[code][1], "rate": rt[code][0] / 100.0, "n_rate": rt[code][1]}


def fit_of(code, runner_fit):
    """`exact` only when the runner says exact and the activity is specific; the runner can downgrade, code downgrades aggregates, catch-alls and container activities (`CONTAINER`), nothing upgrades."""
    return "exact" if runner_fit == "exact" and code not in BROAD and code not in CONTAINER else "proxy"


def depth_for(code, fit, wording_frequency=False):
    """{frequency?, duration, duration_basis} notes fields from the cube for an activity: the duration is the participating-day minutes, the frequency the daily participation rate (left out when the class wording
    already fixes one). Each carries the confidence of its fit and a basis that says per diary day, not per occurrence."""
    f = figures(code)
    conf = governed("source_depth.hetus.fit.exact") if fit == "exact" else governed("source_depth.hetus.fit.proxy")
    where = f"Eurostat HETUS tus_00age 2010, activity {code} ({f['label']})"
    out = {}
    if not wording_frequency:
        out["frequency"] = {"per": "day", "typical": round(f["rate"], 3), "confidence": conf, "tier": "sourced",
                            "basis": f"{where}: median of {f['n_rate']} countries of the share of people doing it on a diary day, as a daily rate (per diary day, not per occurrence); fit {fit}"}
    out["duration"] = {"value": round(f["minutes"], 1), "unit": "minute", "confidence": conf, "tier": "sourced"}
    out["duration_basis"] = f"{where}: median of {f['n_time']} countries of minutes per diary day among those who did it, a day's total (per diary day, not per occurrence); fit {fit}"
    return out


# ---- the runner kind ----
def hetus_task(event, variant=0, version=None):
    inp = {"id": event["id"], "statement": event["statement"], "focus": event.get("focus")}
    h = content_hash(inp)
    return {"kind": "task", "task_id": f"{h[:16]}-v{variant}", "task_type": TASK, "prompt_version": version or VERSION, "input_hash": h, "variant": variant, "k": 1, "input": inp, "allowed_verdicts": ["matched", "none"]}


def hetus_header(model="haiku", prompts_dir=DEFAULT_PROMPTS, version=None):
    version = version or VERSION
    return {"kind": "header", "task_type": TASK, "model": model, "prompt_version": version, "prefix": read_prefix(TASK, version, prompts_dir).rstrip("\n")}


def validate_answer(answer, task):
    if not isinstance(answer, dict) or set(answer) != ANSWER_KEYS:
        _bad(f"an answer is exactly {sorted(ANSWER_KEYS)} (the runner states no figure and no confidence)")
    for f in ("task_id", "input_hash", "variant", "prompt_version", "task_type"):
        if answer[f] != task[f]:
            _bad(f"{f} {answer[f]!r} != {task[f]!r}")
    r = answer["reason"]
    if not fm._line(r, 300) or LEAKS.search(r):
        _bad("reason is one line of words about what the event is: no digit, percent, url, duration word or source name")
    if answer["verdict"] == "none":
        if answer["activity"] is not None or answer["fit"] is not None:
            _bad("none carries no activity and no fit")
        return answer
    if answer["verdict"] != "matched":
        _bad(f"verdict is matched or none, not {answer['verdict']!r}")
    if answer["activity"] not in {c for c, _ in activities()}:
        _bad(f"activity {answer['activity']!r} is not on the offered list")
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
    """{event id: (main answer, check answer or None)} over every manifest's batches that have answers."""
    d = d or fm.STAGE_DIR
    got = {}
    for mp in manifests(d):
        m = json.loads(mp.read_text(encoding="utf-8"))
        main, chk = _read(m["batches"]["main"], d), _read(m["batches"].get("check", []), d)
        for i, a in main.items():
            got[i] = (a, chk.get(i))
    return got


def matched(main, check):
    """((code, fit), "") for an event whose answers name an activity: with a check variant it must name the same code (else no figure), and the weaker fit wins; (None, why) otherwise. `fit` is as `fit_of` gives it."""
    if main is None or main["verdict"] != "matched":
        return None, "no activity matched"
    if check is not None:
        if check["verdict"] != "matched" or check["activity"] != main["activity"]:
            return None, f"the check variant disagrees ({check['activity'] or 'none'} against {main['activity']})"
        fit = main["fit"] if main["fit"] == check["fit"] else "broader"
    else:
        fit = main["fit"]
    return (main["activity"], fit_of(main["activity"], fit)), ""


def table_first(specs):
    """{event id: (activity code, fit)} for events whose own table is the HETUS class: the activity is given by the class, so no runner is involved (its fit is exact unless the class is broad)."""
    return {s["id"]: (s["class_key"]["acl00"], fit_of(s["class_key"]["acl00"], "exact")) for s in specs
            if s["table"].startswith("hetus") and s.get("class_key", {}).get("acl00") in {c for c, _ in all_activities()}}


def event_matches(d=None, specs=None, answers=None):
    """{event id: (code, fit)}: table-first classes, then runner matches that agree (a class's own activity is never overridden by an answer)."""
    specs = specs if specs is not None else sf.load_specs()
    answers = answers if answers is not None else load_answers(d)
    out = {}
    for i, (m, c) in answers.items():
        got, _ = matched(m, c)
        if got:
            out[i] = got
    out.update(table_first(specs))
    return out
