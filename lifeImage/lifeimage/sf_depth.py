"""Depth (frequency, duration) for source-first events: from the source where its wording fixes it, from a runner's answer where it does not, never invented.

A bank entry is drawable only with frequency (per, typical) and duration (value, unit) (`bank_v4.map_ready`). The older event types got both from their own pipeline; source-first events (`source_first.py`) carry a
sourced share and nothing else, so the sf1 round admitted 0 of 329 while 80 events that passed rarity waited on depth. This module closes the gap in two steps, parsimony first:

  `code_depth(spec)`        what the class's own wording (the table's text, `what` and `class_label`) fixes: an interval ("every day", "at least once a week", "within the last year", "in the last 12 months"), a
                            count the class states ("10 books or more", "from 5 to 9 books": the lower bound, the midpoint), a length ("at least 30 minutes a day"). Each figure carries a confidence (governed
                            `source_first.depth.exact_confidence` when the wording fixes it, `bound_confidence` when it is the class's lower bound) and a basis line quoting the wording. Nothing else is read:
                            no table's reference period is assumed, and a class that states no interval has no code figure.
  `source_depth` batches    a runner kind (`prompts/source_depth.v1.md`, check variant 1) reads the event's statement and answers the frequency and duration of one occurrence of it, with a confidence
                            (capped by `source_depth.runner_cap`) and a one-line basis in words, or `no_basis` per field. Where code fixed the frequency the runner answers duration only.
  `enrich(sources)`         adds the figures to a source's notes (`frequency` {per, typical, confidence, basis}, `duration` {value, unit, confidence}, `duration_basis`), where `final_match` already reads
                            them (`_sourced_depth`, `fill_depth`): the matcher is never shown them and its input hashes do not change. A figure the notes already carry is never overwritten.

Gaming notes. A runner could inflate a confidence (capped, then the depth gate `bank.gate.depth` and the min over the main and check variants decide), write a figure that cannot happen (a visit of 30 hours
a day: the frequency x duration must fit in the period), smuggle a statistic or source into its basis (no digits, percent signs, urls or source words), contradict code (it answers null where code fixed the frequency),
or answer on a pattern instead of the statement (the check variant must agree within `source_depth.agree_factor`). Code could over-read wording: each rule names the words it reads and the basis line quotes them.
A figure below the gate is a candidate, never a bank value; a missing one leaves the event held, loudly (`depth: not drawable`)."""
from __future__ import annotations

import json
import re
import warnings
from pathlib import Path

from . import final_match as fm
from . import source_first as sf
from .canonical import content_hash
from .governed import governed
from .library import PER, UNITS, _num
from .tasks import DEFAULT_PROMPTS, read_prefix
from .validate import ValidationError

CODE_DEPTH = sf.LI130 / "source_first_depth.jsonl"  # per event id: the wording read and the figures it fixed (written from the specs, which shrink as classes enter the bank)
TASK = "source_depth"
VERSION = 2  # the prompt of new batches (v2: events that happen to a person, lasting states); v1 batches and their answers still read
PERIOD_MINUTES = {"day": 1440, "week": 10080, "month": 43200, "year": 525600}
UNIT_MINUTES = {"minute": 1, "hour": 60, "day": 1440, "week": 10080, "month": 43200, "year": 525600}
LEAKS = re.compile(r"\d|%|https?:|\bper ?cent\b|\bpercent|\bsurvey|\bstatistic|\bindicator|\beurostat|\bEHIS\b|\btable\b", re.I)
ANSWER_KEYS = {"task_id", "task_type", "input_hash", "variant", "model", "prompt_version", "verdict", "reason", "frequency", "duration"}
FREQ_KEYS = {"per", "typical", "confidence", "basis"}
DUR_KEYS = {"value", "unit", "confidence", "basis"}


def _bad(msg):
    raise ValidationError(f"source_depth: {msg}")


def _dir():
    return fm.STAGE_DIR


# ---- what the source's wording fixes ----
def _rules():
    exact, bound = governed("source_first.depth.exact_confidence"), governed("source_first.depth.bound_confidence")
    # (regex over the lower-cased `what | class_label`, builder of (per, typical, confidence, quoted words)); first match wins, so the specific counts come before the generic windows
    return [
        (r"(\d+) books or more", lambda m: ("year", int(m.group(1)), bound)),
        (r"from (\d+) to (\d+) books", lambda m: ("year", (int(m.group(1)) + int(m.group(2))) / 2, exact)),
        (r"less than once a month|less than \d+ books", None),  # a rate below one a month: not a count the wording fixes
        (r"\bevery day\b|\bdaily\b|\bon an average day\b|\bper day\b", lambda m: ("day", 1, exact)),
        (r"\bevery month\b", lambda m: ("month", 1, exact)),
        (r"at least once a day|\ba day\b|\bin a day\b", lambda m: ("day", 1, bound)),
        (r"at least once a week|\bevery week\b|\bweekly\b", lambda m: ("week", 1, bound)),
        (r"at least once a month", lambda m: ("month", 1, bound)),
        (r"within the last year|in the last 12 months|within the last 12 months|less than 1 year|at least once in the year", lambda m: ("year", 1, bound)),
    ]


def code_depth(spec):
    """{frequency?, duration?, duration_basis?} the spec's own wording fixes, each frequency as {per, typical, confidence, basis}; `{}` when it fixes nothing. The words read are quoted in the basis."""
    text = f"{spec.get('what', '')} | {spec.get('class_label', '')}".lower()
    out = {}
    for rx, build in _rules():
        m = re.search(rx, text)
        if m:
            if build is not None:
                per, typical, conf = build(m)
                out["frequency"] = {"per": per, "typical": typical, "confidence": conf, "basis": f"the class's own wording fixes it: '{m.group(0)}' (a count per {per} read from the class text, not a measured rate)"}
            break
    m = re.search(r"at least (\d+) minutes", text)
    if m:
        out["duration"] = {"value": int(m.group(1)), "unit": "minute", "confidence": governed("source_first.depth.bound_confidence")}
        out["duration_basis"] = f"the class's own wording fixes it: '{m.group(0)}' (a lower bound the class counts)"
    return out


def code_rows(specs):
    """The rows of `source_first_depth.jsonl`: {id, what, class_label, frequency?, duration?, duration_basis?} for each spec whose wording fixes any depth, in id order."""
    out = []
    for s in sorted(specs, key=lambda x: x["id"]):
        d = code_depth(s)
        if d:
            out.append({"id": s["id"], "what": s["what"], "class_label": s["class_label"], **d})
    return out


def write_code_rows(specs, path=CODE_DEPTH):
    Path(path).write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in code_rows(specs)), encoding="utf-8")


def load_code_rows(path=CODE_DEPTH):
    """{event id: {frequency?, duration?, duration_basis?}} as written: a class that entered the bank leaves the specs, but its figures stay for every later rebuild."""
    if not Path(path).exists():
        return {}
    rows = [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
    return {r["id"]: {k: v for k, v in r.items() if k in ("frequency", "duration", "duration_basis")} for r in rows}


def needs_runner(spec):
    d = code_depth(spec) if spec else {}
    return {"frequency": "frequency" not in d, "duration": "duration" not in d}


# ---- the runner kind ----
def _statement_index():
    out = {}
    for kind, path in fm.EVENT_SOURCES.items():
        if Path(path).exists():
            for e in fm.load_events(path):
                out.setdefault(e["id"], e)
    return out


def task_input(event, spec):
    code = code_depth(spec) if spec else {}
    kf = code.get("frequency")
    return {"id": event["id"], "statement": event["statement"], "focus": event.get("focus"), "known_frequency": ({"per": kf["per"], "typical": kf["typical"]} if kf else None)}


def depth_task(event, spec, variant=0, hide_frequency=False, version=None):
    """One card. `hide_frequency` (back-test cards only) shows no known frequency, so the runner must estimate it; production cards never hide it."""
    inp = task_input(event, spec)
    if hide_frequency:
        inp["known_frequency"] = None
    h = content_hash(inp)
    return {"kind": "task", "task_id": f"{h[:16]}-v{variant}", "task_type": TASK, "prompt_version": version or VERSION, "input_hash": h, "variant": variant, "k": 1, "input": inp, "allowed_verdicts": ["estimated", "no_basis"]}


def depth_header(model="haiku", prompts_dir=DEFAULT_PROMPTS, version=None):
    version = version or VERSION
    return {"kind": "header", "task_type": TASK, "model": model, "prompt_version": version, "prefix": read_prefix(TASK, version, prompts_dir).rstrip("\n")}


def _period_minutes(per):
    return PERIOD_MINUTES.get(per)


def validate_answer(answer, task):
    if not isinstance(answer, dict) or set(answer) != ANSWER_KEYS:
        _bad(f"an answer is exactly {sorted(ANSWER_KEYS)}")
    for f in ("task_id", "input_hash", "variant", "prompt_version", "task_type"):
        if answer[f] != task[f]:
            _bad(f"{f} {answer[f]!r} != {task[f]!r}")
    if not fm._line(answer["reason"], 300):
        _bad("reason is one non-empty line")
    inp = task["input"]
    if answer["verdict"] == "no_basis":
        if answer["frequency"] is not None or answer["duration"] is not None:
            _bad("no_basis carries no frequency or duration")
        return answer
    if answer["verdict"] != "estimated":
        _bad(f"verdict is estimated or no_basis, not {answer['verdict']!r}")
    f, d = answer["frequency"], answer["duration"]
    if f is None and d is None:
        _bad("estimated carries a frequency or a duration (else answer no_basis)")
    cap = governed("source_depth.runner_cap")
    if f is not None:
        if inp["known_frequency"] is not None:
            _bad("the frequency is fixed by the class's own wording: answer frequency null")
        if not isinstance(f, dict) or set(f) != FREQ_KEYS or f["per"] not in PER or not _num(f["typical"], 0, 1000) or not f["typical"] > 0:
            _bad(f"frequency is {{per in {list(PER)}, typical in (0, 1000], confidence, basis}}")
        _gate_fields(f, cap, "frequency")
    if d is not None:
        if not isinstance(d, dict) or set(d) != DUR_KEYS or d["unit"] not in UNITS or not _num(d["value"], 0, 10000) or not d["value"] > 0:
            _bad(f"duration is {{value in (0, 10000], unit in {list(UNITS)}, confidence, basis}}")
        _gate_fields(d, cap, "duration")
    fr = f or inp["known_frequency"]
    if fr is not None and d is not None and _period_minutes(fr["per"]):  # an occurrence must fit its period: typical x duration <= period
        if fr["typical"] * d["value"] * UNIT_MINUTES[d["unit"]] > _period_minutes(fr["per"]):
            _bad(f"{fr['typical']} x {d['value']} {d['unit']} does not fit in a {fr['per']}")
    return answer


def _gate_fields(x, cap, name):
    c = x["confidence"]
    if not _num(c, 0, 1) or not c > 0 or c > cap:
        _bad(f"{name} confidence is a number in (0, {cap}]: a statement alone sources nothing beyond it")
    if not fm._line(x["basis"], 200) or LEAKS.search(x["basis"]):
        _bad(f"{name} basis is one line of words about what the event is, with no digit, percent, url or source word")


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


# ---- the answers, gathered through the manifests ----
def manifests(d=None):
    return sorted((d or _dir()).glob(f"{TASK}.v*.manifest.json"))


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


def load_answers(d=None, role="production"):
    """{event id: (main answer, check answer or None)} over every manifest's batches that have answers. A back-test's manifests (`role: backtest`) calibrate (`sf_depth_calibration`) and never become an event's
    depth: they are read only with `role="backtest"`, production ones otherwise."""
    d = d or _dir()
    got = {}
    for mp in manifests(d):
        m = json.loads(mp.read_text(encoding="utf-8"))
        if m.get("role", "production") != role:
            continue
        main, chk = _read(m["batches"]["main"], d), _read(m["batches"].get("check", []), d)
        for i, a in main.items():
            got[i] = (a, chk.get(i))
    return got


def _within(a, b, factor):
    return a > 0 and b > 0 and max(a, b) / min(a, b) <= factor


def _agree(f, g, key, factor):
    if key == "frequency":
        if f["per"] not in PERIOD_MINUTES or g["per"] not in PERIOD_MINUTES:
            return f["per"] == g["per"] and _within(f["typical"], g["typical"], factor)
        rate = lambda x: x["typical"] / PERIOD_MINUTES[x["per"]]
        return _within(rate(f), rate(g), factor)
    return _within(f["value"] * UNIT_MINUTES[f["unit"]], g["value"] * UNIT_MINUTES[g["unit"]], factor)


def _comparable(figure, key):
    """The figure in the unit its calibration is stated in: minutes for a duration, occurrences per day for a frequency (a lifetime count over an 80-year life)."""
    if key == "duration":
        return figure["value"] * UNIT_MINUTES[figure["unit"]]
    return figure["typical"] / (80 * 365.0) if figure["per"] == "lifetime" else figure["typical"] / (PERIOD_MINUTES[figure["per"]] / 1440.0)


def runner_depth(main, check, calibration=None):
    """({frequency?, duration?, duration_basis?}, [rejection and degradation reasons]): the runner's figures as notes fields, only where the check (when there is one) gives the same field within
    `source_depth.agree_factor` and the runner's own confidence is at least `source_depth.min_runner_confidence` (below it the runner says it is guessing between very different cases).

    The confidence is never the runner's (P.LI140.7): a figure inside the range a calibrated back-test covered gets tier `approximated` with `confidence` P(within x4) from the back-test
    (`sf_depth_calibration.calibrated_claim`), the gate `bank.gate.depth_approx` (LI.141 (b) by analogy); any other figure keeps the runner's confidence, capped at `source_depth.uncalibrated_cap` (below every gate), so it
    is held, and the reason is listed (the caller warns loudly)."""
    from . import sf_depth_calibration as cal  # noqa: PLC0415  (the calibration module reads this one)
    out, why = {}, []
    if main["verdict"] != "estimated":
        return out, why
    factor, floor, cap = governed("source_depth.agree_factor"), governed("source_depth.min_runner_confidence"), governed("source_depth.uncalibrated_cap")
    for key in ("frequency", "duration"):
        f = main[key]
        if f is None:
            continue
        g = None if check is None else check[key]
        if check is not None and (g is None or not _agree(f, g, key, factor)):
            why.append(f"{key}: the check variant {'gave none' if g is None else 'disagrees beyond x' + str(factor)}")
            continue
        c = f["confidence"] if g is None else min(f["confidence"], g["confidence"])
        if c < floor:
            why.append(f"{key}: the runner's own confidence {c} is below source_depth.min_runner_confidence {floor} (guessing between very different cases)")
            continue
        claim, reason = cal.calibrated_claim(calibration, key, _comparable(f, key))
        if claim is None:
            why.append(f"{key}: UNCALIBRATED, held at the runner's confidence capped at {cap} ({reason})")
            figure = {"confidence": min(c, cap), "tier": "approximated"}
        else:
            figure = {**claim, "tier": "approximated"}
        if key == "frequency":
            out["frequency"] = {"per": f["per"], "typical": f["typical"], "basis": f["basis"], **figure}
        else:
            out["duration"] = {"value": f["value"], "unit": f["unit"], **figure}
            out["duration_basis"] = f["basis"]
    return out, why


def enrich(sources, d=None, code=None, answers=None, calibration=False, hetus=None, edu=None):
    """The sources with depth added to their notes (the class wording's figures first, then the sourced HETUS time-use figures of a table-first or matched activity (`sf_hetus`, P.LI140.8), then the runner's for what neither fixed); a figure the notes already carry stays. Inputs are not modified.
    Rejected runner figures warn loudly once."""
    code = code if code is not None else load_code_rows()
    answers = answers if answers is not None else load_answers(d)
    if calibration is False:  # not given: the stored calibration, if the back-test has been run
        from . import sf_depth_calibration as cal  # noqa: PLC0415
        calibration = cal.load_calibration()
    from . import sf_hetus as sh  # noqa: PLC0415
    hetus = hetus if hetus is not None else sh.event_matches(d)
    from . import sf_edu as se  # noqa: PLC0415
    if edu is None:  # P.LI140.9: education classes name their level (standards fix the duration); a runner-named level serves a class that names none
        edu, edu_why = se.event_depths()
        edu = {**se.runner_depths(d), **edu}
    else:
        edu_why = []
    out, rejected = [], [f"{w} (education depth)" for w in edu_why]
    for s in sources:
        add = {}
        if s.get("kind") == "event":
            add = dict(code.get(s["id"], {}))
            if s["id"] in hetus:  # a sourced figure outranks a runner's estimate; the class wording stays first
                for key, v in sh.depth_for(*hetus[s["id"]], wording_frequency="frequency" in add).items():
                    add.setdefault(key, v)
            for key, v in edu.get(s["id"], {}).items():  # sourced standards outrank a runner's estimate; the class wording stays first
                add.setdefault(key, v)
            if s["id"] in answers:
                got, why = runner_depth(*answers[s["id"]], calibration=calibration)
                rejected += [f"{s['id']}: {w}" for w in why]
                for key in ("frequency", "duration"):
                    if key not in add and key in got:
                        add[key] = got[key]
                        if key == "duration":
                            add["duration_basis"] = got["duration_basis"]
        if add:
            notes = dict(s["notes"])
            for k, v in add.items():
                notes.setdefault(k, v)
            s = dict(s, notes=notes)
        out.append(s)
    if rejected:
        warnings.warn("DEGRADED source depth (answer rejected or held uncalibrated): " + "; ".join(rejected)[:600])
    return out
