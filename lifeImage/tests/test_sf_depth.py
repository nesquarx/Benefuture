"""Source-first depth (frequency and duration): outcome tests over a scratch rebuild of the bank (tools/final_match_ingest.py --all --write).

The source-first round (stage sf1) admitted 0 of 329: 80 events that pass rarity were held `depth: not drawable (map_ready incomplete: depth)`, since source-first events carry no
frequency or duration. These tests state the outcome: an event whose source encodes its depth is drawable and admitted; an event whose depth a runner answered (and code validated)
is admitted at that answer's confidence; a depth no one sourced never enters (the event waits, never a guess)."""
import json
import shutil
import sys
from pathlib import Path

import pytest

from lifeimage import bank_v4 as b
from lifeimage import final_match as fm
from lifeimage.canonical import content_hash
from test_final_match import _scratch_bank, _rows

ROOT = Path(__file__).resolve().parent.parent
SPECS = ROOT / "data" / "library" / "li130" / "source_first_specs.jsonl"
STATED = "hlth_ehis_pe6e"      # "walked or cycled at least 30 minutes a day": the class states the interval and the duration
WINDOW = "hlth_ehis_am1e"      # "visited a health professional within the last year": the class states the window, not the length of a visit


def _spec_ids(table):
    return [s["id"] for s in map(json.loads, SPECS.read_text(encoding="utf-8").splitlines()) if s["table"] == table]


def _scratch_batches(tmp_path, monkeypatch):
    d = tmp_path / "batches"
    shutil.copytree(fm.STAGE_DIR, d)
    monkeypatch.setattr(fm, "STAGE_DIR", d)
    return d


def _bank_ids(d):
    return {r["task_id"] for r in _rows(d / "events.jsonl")} | {r["task_id"] for r in _rows(d / "v4.jsonl")}


def _held_for_depth(d):
    return {r["id"] for r in _rows(d / "candidates.jsonl") if r["field"] == "entry" and "map_ready incomplete: depth" in r["reason"]}


def _depth_batch(batches, name, events, answers):
    """A `source_depth` batch with its answers and manifest, written the way the runner and `tools/source_depth.py` do."""
    header = {"kind": "header", "task_type": "source_depth", "model": "haiku", "prompt_version": 1, "prefix": "synthetic"}
    tasks, lines = [], []
    for e in events:
        inp = {"id": e, "statement": "placeholder statement", "focus": "the narrator", "known_frequency": None}
        h = content_hash(inp)
        t = {"kind": "task", "task_id": f"{h[:16]}-v0", "task_type": "source_depth", "prompt_version": 1, "input_hash": h, "variant": 0, "k": 1, "input": inp, "allowed_verdicts": ["estimated", "no_basis"]}
        tasks.append(t)
        a = {"task_id": t["task_id"], "task_type": "source_depth", "input_hash": h, "variant": 0, "model": "haiku", "prompt_version": 1, **answers[e]}
        lines.append(a)
    stem = f"source_depth.v1.{name}"
    (batches / f"{stem}.jsonl").write_text("\n".join(json.dumps(x) for x in [header] + tasks) + "\n", encoding="utf-8")
    (batches / f"{stem}.answers.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\n", encoding="utf-8")
    (batches / f"{stem}.manifest.json").write_text(json.dumps({"stage": name, "kind": "source_depth", "version": 1, "events": list(events),
                                                               "batches": {"main": [f"{stem}.jsonl"], "check": []}}) + "\n", encoding="utf-8")


def _est(freq=None, dur=None, reason="synthetic"):
    return {"verdict": "estimated", "reason": reason, "frequency": freq, "duration": dur}


def test_an_event_whose_source_states_its_depth_is_drawable_and_admitted(tmp_path, monkeypatch):
    """Today: held for depth, since source-first notes carry neither. The class text 'at least 30 minutes a day' states both."""
    d, ing = _scratch_bank(tmp_path, monkeypatch)
    ing.main(["--all", "--write"])
    (eid,) = _spec_ids(STATED)
    assert eid not in _held_for_depth(d), "an event whose source states its frequency and duration was held for depth"
    row = next(r for r in _rows(d / "events.jsonl") if r["task_id"] == eid)
    assert b.map_ready(row)["depth"] and row["frequency"]["per"] == "day" and row["duration"] == {"value": 30, "unit": "minute"}


def test_a_runner_depth_answer_makes_a_held_event_drawable_at_its_confidence(tmp_path, monkeypatch):
    base_d, base_ing = _scratch_bank(tmp_path, monkeypatch, "base")
    base_ing.main(["--all", "--write"])
    held = sorted(_held_for_depth(base_d) & set(_spec_ids(WINDOW)))
    assert len(held) >= 3, "the fixture needs held window events"
    ok, low, none = held[:3]
    d, ing = _scratch_bank(tmp_path, monkeypatch, "run")
    batches = _scratch_batches(tmp_path, monkeypatch)
    f = {"per": "year", "typical": 2, "confidence": 0.75, "basis": "a person who visits a dentist in a year usually goes for a check-up and a follow-up"}
    du = {"value": 30, "unit": "minute", "confidence": 0.75, "basis": "a dental check-up appointment is about half an hour"}
    _depth_batch(batches, "t1", [ok, low, none], {ok: _est(f, du), low: _est(dict(f, confidence=0.4), dict(du, confidence=0.4)), none: {"verdict": "no_basis", "reason": "no basis", "frequency": None, "duration": None}})
    ing.main(["--all", "--write"])
    ids = _bank_ids(d)
    assert ok in ids and low not in ids and none not in ids  # the answered event is drawable; a figure under the depth gate and an unanswered one wait as candidates
    row = next(r for r in _rows(d / "events.jsonl") if r["task_id"] == ok)
    assert row["frequency"] == {"per": "year", "typical": 1} and row["duration"] == {"value": 30, "unit": "minute"} and b.map_ready(row)["depth"]
    assert {low, none} <= _held_for_depth(d) | {r["id"] for r in _rows(d / "candidates.jsonl")}


# ---- what the class wording fixes, and nothing more ----
from lifeimage import sf_depth as sd  # noqa: E402


def _spec(what, label=""):
    return {"what": what, "class_label": label or what}


@pytest.mark.parametrize("what,label,per,typical", [
    ("drank sugar-sweetened soft drinks at least once a day", "At least once a day", "day", 1),
    ("smoked tobacco: Daily smoker", "Daily smoker", "day", 1),
    ("drank heavily on one occasion: Every month", "Every month", "month", 1),
    ("provided informal care or assistance at least once a week: Assistance", "Assistance provided mainly to relatives", "week", 1),
    ("had a colonoscopy within the last year: Less than 1 year", "Less than 1 year", "year", 1),
    ("read books in the last 12 months: 10 books or more", "10 books or more", "year", 10),
    ("read books in the last 12 months: From 5 to 9 books", "From 5 to 9 books", "year", 7),
])
def test_the_wording_fixes_an_interval_and_the_basis_quotes_it(what, label, per, typical):
    f = sd.code_depth(_spec(what, label))["frequency"]
    assert (f["per"], f["typical"]) == (per, typical) and 0 < f["confidence"] <= 0.75 and "'" in f["basis"]


@pytest.mark.parametrize("what", ["worked in this occupation (ISCO-08 two-digit group): Cleaners and helpers", "reported living with this long-standing condition: Stroke",
                                  "drank heavily on one occasion: Less than once a month", "read books in the last 12 months: Less than 5 books", "was enrolled in a tertiary education programme in the field: Law"])
def test_a_class_that_states_no_interval_gets_no_frequency(what):
    assert "frequency" not in sd.code_depth(_spec(what))  # never a guess: the runner or nothing


def test_the_only_length_the_wording_states_is_a_lower_bound_with_its_basis():
    d = sd.code_depth(_spec("walked or cycled at least 30 minutes a day"))
    assert d["duration"]["value"] == 30 and d["duration"]["unit"] == "minute" and "at least 30 minutes" in d["duration_basis"]
    assert "duration" not in sd.code_depth(_spec("had a preventive health check within the last year"))


def test_every_figure_code_gives_for_a_real_spec_is_at_or_above_the_depth_gate_or_a_stated_candidate():
    from lifeimage.governed import governed
    specs = [json.loads(l) for l in SPECS.read_text(encoding="utf-8").splitlines()]
    got = [sd.code_depth(s) for s in specs]
    assert sum("frequency" in g for g in got) >= 40 and sum("duration" in g for g in got) == 1
    gate = governed("bank.gate.depth")
    assert all(g["frequency"]["confidence"] >= gate for g in got if "frequency" in g)  # each is a figure the gate lets through, never one that would only wait


# ---- the runner kind: validation (gaming guards) ----
def _task(known=None):
    inp = {"id": "sf.x", "statement": "Marta had her teeth checked.", "focus": "Marta", "known_frequency": known}
    h = content_hash(inp)
    return {"kind": "task", "task_id": f"{h[:16]}-v0", "task_type": "source_depth", "prompt_version": 1, "input_hash": h, "variant": 0, "k": 1, "input": inp, "allowed_verdicts": ["estimated", "no_basis"]}


def _ans(task, **over):
    f = {"per": "year", "typical": 2, "confidence": 0.7, "basis": "a routine check is booked a couple of times a year"}
    d = {"value": 30, "unit": "minute", "confidence": 0.7, "basis": "a check is a short appointment"}
    a = {"task_id": task["task_id"], "task_type": "source_depth", "input_hash": task["input_hash"], "variant": 0, "model": "haiku", "prompt_version": 1, "verdict": "estimated", "reason": "a routine visit",
         "frequency": f, "duration": d}
    a.update(over)
    return a


def test_a_valid_runner_answer_passes_and_each_gaming_move_is_rejected():
    from lifeimage.validate import ValidationError
    t = _task()
    sd.validate_answer(_ans(t), t)
    sd.validate_answer(_ans(t, verdict="no_basis", frequency=None, duration=None), t)
    f = _ans(t)["frequency"]
    d = _ans(t)["duration"]
    bad = [dict(frequency=dict(f, confidence=0.95)),                                  # inflated confidence
           dict(frequency=dict(f, basis="about 40% of adults do this")),             # a statistic smuggled into the basis
           dict(frequency=dict(f, basis="Eurostat says twice a year")),               # a source named
           dict(frequency=dict(f, per="fortnight")), dict(duration=dict(d, unit="parsec")),
           dict(frequency=dict(f, per="day", typical=3), duration=dict(d, value=20, unit="hour")),  # three twenty-hour visits do not fit in a day
           dict(verdict="no_basis"),                                                  # no_basis with figures
           dict(frequency=None, duration=None),                                       # estimated with nothing
           dict(frequency=dict(f, typical=0))]
    for over in bad:
        with pytest.raises(ValidationError):
            sd.validate_answer(_ans(t, **over), t)
    fixed = _task({"per": "year", "typical": 1})
    with pytest.raises(ValidationError):
        sd.validate_answer(_ans(fixed), fixed)  # the class's wording fixed the frequency: the runner may not restate it
    sd.validate_answer(_ans(fixed, frequency=None), fixed)


def test_the_check_variant_must_agree_within_the_governed_factor_and_the_lower_confidence_wins():
    t = _task()
    main = _ans(t)
    same = _ans(t, frequency=dict(main["frequency"], typical=3, confidence=0.6), duration=dict(main["duration"], value=45, unit="minute"))
    got, why = sd.runner_depth(main, same)
    assert not why and got["frequency"]["confidence"] == 0.6 and got["duration"]["confidence"] == 0.7
    far = _ans(t, frequency=dict(main["frequency"], typical=9), duration=dict(main["duration"], value=3, unit="hour"))
    got, why = sd.runner_depth(main, far)
    assert got == {} and len(why) == 2  # two answers more than x2 apart cannot both be right: nothing enters
    got, why = sd.runner_depth(main, _ans(t, duration=None))
    assert "duration" not in got and "frequency" in got and len(why) == 1  # unconfirmed fields wait, the confirmed one stays


# ---- the pilot batch ----
def test_the_pilot_batch_is_ten_tasks_with_a_check_variant_and_shows_no_figure():
    d = fm.STAGE_DIR
    main, check = d / "source_depth.v1.sd1.pilot10.jsonl", d / "source_depth.v1.sd1.pilot10.check.jsonl"
    if not main.exists():
        pytest.skip("pilot batch not built in this checkout")
    ml, cl = main.read_text(encoding="utf-8").splitlines(), check.read_text(encoding="utf-8").splitlines()
    assert len(ml) == 11 and len(cl) == 11  # header + 10 tasks (LI.97: a new kind starts with about 10)
    mt, ct = [json.loads(l) for l in ml[1:]], [json.loads(l) for l in cl[1:]]
    assert [t["input"] for t in mt] == [t["input"] for t in ct] and {t["variant"] for t in mt} == {0} and {t["variant"] for t in ct} == {1}
    assert len({t["input"]["id"] for t in mt}) == 10
    body = "\n".join(json.dumps(t["input"]) for t in mt)
    for banned in ("share_pure", "snippet", "locator", "https://", "data/gold", "intended"):
        assert banned not in body
    man = json.loads((d / "source_depth.v1.sd1.manifest.json").read_text(encoding="utf-8"))
    assert man["events"] == [t["input"]["id"] for t in mt] and man["batches"] == {"main": [main.name], "check": [check.name]}
    prefix = json.loads(ml[0])["prefix"]
    assert "https://" not in prefix and "data/gold" not in prefix and prefix == (ROOT / "prompts" / "source_depth.v1.md").read_text(encoding="utf-8").rstrip("\n")


def test_enrich_adds_depth_after_the_match_and_never_overwrites_the_notes_own():
    ev = {"id": "sf.fe56e1f3ed", "kind": "event", "statement": "s", "focus": "f", "notes": {"prevalence": {}}, "intended_domains": [], "roles": None}
    (out,) = sd.enrich([ev], answers={})  # the figures come from the stored rows, not from the specs (a class that entered the bank leaves them)
    assert out["notes"]["frequency"]["per"] == "day" and out["notes"]["duration"]["value"] == 30 and "frequency" not in ev["notes"]  # input untouched
    own = dict(ev, notes={"frequency": {"per": "week", "typical": 3, "confidence": 0.9, "basis": "own"}})
    (out,) = sd.enrich([own], answers={})
    assert out["notes"]["frequency"]["per"] == "week"


def test_the_stored_code_rows_are_what_the_rules_give_for_their_own_wording():
    rows = [json.loads(l) for l in sd.CODE_DEPTH.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert rows and len({r["id"] for r in rows}) == len(rows)
    for r in rows:
        got = sd.code_depth({"what": r["what"], "class_label": r["class_label"]})
        assert {k: v for k, v in r.items() if k in got or k in ("frequency", "duration", "duration_basis")} == got, r["id"]
    specs = {s["id"]: s for s in map(json.loads, SPECS.read_text(encoding="utf-8").splitlines())}
    stored = {r["id"] for r in rows}
    assert all((i in stored) == bool(sd.code_depth(s)) for i, s in specs.items())  # no spec's wording fixes a figure the file lacks, and the file holds no figure a spec's wording does not


# ---- the generic validator accepts the null figures a source_depth answer is allowed (v2 round) ----
def _answer_line(task, **over):
    base = {"task_id": task["task_id"], "task_type": "source_depth", "input_hash": task["input_hash"], "variant": task["variant"], "model": "haiku", "prompt_version": task["prompt_version"],
            "verdict": "estimated", "reason": "a visit of stated length", "frequency": None, "duration": {"value": 30, "unit": "minute", "confidence": 0.5, "basis": "a short visit"}}
    base.update(over)
    return json.dumps(base)


def _one_task_batch():
    from lifeimage import sf_depth as sd
    ev = {"id": "x.1", "statement": "Went to the dentist for a check-up.", "focus": "the narrator"}
    return [json.dumps(sd.depth_header()), json.dumps(sd.depth_task(ev, None, 0))], sd.depth_task(ev, None, 0)


def test_null_frequency_or_duration_passes_the_generic_validator_for_source_depth():
    """Outcome: a source_depth answer with a null frequency (code fixed it, or the runner has no basis for it) is a valid answer line, not a schema error that discards the whole batch."""
    from lifeimage import validate as v
    batch, task = _one_task_batch()
    assert v.validate_answers(batch, [_answer_line(task)]) == []
    assert v.validate_answers(batch, [_answer_line(task, frequency={"per": "year", "typical": 1, "confidence": 0.4, "basis": "once a year"}, duration=None)]) == []


def test_null_figures_stay_invalid_for_other_task_types():
    """Counterexample: the loosening is for source_depth only; another kind's answer with a null frequency is still a schema error."""
    from lifeimage import validate as v
    _, task = _one_task_batch()
    line = json.loads(_answer_line(task))
    line["task_type"] = "final_match"
    with pytest.raises(v.ValidationError):
        v.validate_answer(line)
