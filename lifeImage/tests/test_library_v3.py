"""LI.101 library v3: every event type carries a prevalence baseline (cohort, source, confidence) so radius (LI.100) can follow from the bank.

Baseline (red before v3): the 107 types of library v1 name a share but not whose share it is, where it came from or how sure it is, so no radius input can
be computed from them. Acceptance: the v3 validator takes well-formed baselines; the prevalence micro-task hides the old share, forces the source to
`estimate`, and enforces the governed confidence cap; the real-data pass writes only `survey` sources with name, url, year and region. Counterexamples:
a share outside (0, 1], an unknown cohort, a confidence outside [0, 1], a survey or statistic without name and url, an estimate above the cap.
No model is run."""
import copy
import json
import re
from pathlib import Path

import pytest

from lifeimage import library as lb
from lifeimage import prevalence as pv
from lifeimage.governed import GOVERNED, governed
from lifeimage.validate import ValidationError, validate_answers

ROOT = Path(__file__).resolve().parent.parent
V1 = ROOT / "data" / "library" / "event_types_v1.jsonl"
V3 = ROOT / "data" / "library" / "event_types_v3.jsonl"
MAP = ROOT / "data" / "library" / "sources" / "hetus_map.json"
PREDICTIONS = ROOT / "data" / "library" / "prevalence_predictions.md"


def v1_types():
    return [json.loads(l) for l in V1.read_text(encoding="utf-8").splitlines() if l.strip()]


def _v3(**over):
    et = copy.deepcopy(v1_types()[1])  # pretend play with friends
    et["prevalence"] = {"share_engaged": 0.9, "basis": "estimate", "cohort": "early childhood",
                        "source": {"kind": "estimate", "name": None, "url": None, "year": None, "region": None}, "confidence": 0.3}
    et["prevalence"].update(over)
    return et


# ---- the baseline: v1 types cannot feed radius ----
def test_baseline_v1_types_carry_no_cohort_source_or_confidence_so_radius_cannot_follow():
    types = v1_types()
    assert len(types) == 107
    with_baseline = [t for t in types if lb.prevalence_baseline(t) is not None]
    assert with_baseline == []  # outcome: zero types give radius a (cohort, share, confidence) to work from
    assert all(set(t["prevalence"]) == {"share_engaged", "basis"} for t in types)
    with pytest.raises(ValidationError):
        lb.validate_event_type_v3(types[0])


# ---- acceptance ----
def test_v3_accepts_well_formed_records_and_gives_the_radius_input():
    et = lb.validate_event_type_v3(_v3())
    assert lb.prevalence_baseline(et) == {"cohort": "early childhood", "share_engaged": 0.9, "confidence": 0.3, "kind": "estimate"}
    survey = {"kind": "survey", "name": "HETUS participation rate", "url": "https://example.org/t", "year": 2010, "region": "Europe"}
    lb.validate_event_type_v3(_v3(source=survey, confidence=0.9, cohort="all", share_engaged=1.0))
    lb.validate_event_type_v3(_v3(source=dict(survey, kind="statistic")))
    lb.validate_event_type_v3(_v3(source=dict(survey, year=None, region=None)))


def test_v3_keeps_the_v1_keys_and_the_other_checks():
    et = _v3()
    assert {"share_engaged", "basis"} <= set(et["prevalence"])
    lb.validate_event_type_v3(et)
    bad = dict(et, age_range=[5, 1])
    with pytest.raises(ValidationError):
        lb.validate_event_type_v3(bad)


@pytest.mark.parametrize("over", [
    {"share_engaged": 0}, {"share_engaged": -0.1}, {"share_engaged": 1.2}, {"share_engaged": True},
    {"cohort": "toddlers"}, {"cohort": None},
    {"confidence": -0.1}, {"confidence": 1.1}, {"confidence": "high"},
    {"source": {"kind": "survey", "name": None, "url": "https://example.org", "year": 2010, "region": "Europe"}},
    {"source": {"kind": "statistic", "name": "x", "url": None, "year": 2010, "region": "Europe"}},
    {"source": {"kind": "rumour", "name": None, "url": None, "year": None, "region": None}},
    {"source": {"kind": "estimate", "name": None, "url": None, "year": None}},
    {"source": {"kind": "estimate", "name": "invented", "url": None, "year": None, "region": None}},
    {"source": {"kind": "survey", "name": "x", "url": "https://example.org", "year": "2010", "region": None}},
    {"confidence": 0.9},  # an estimate above the governed cap
])
def test_v3_rejects(over):
    with pytest.raises(ValidationError):
        lb.validate_event_type_v3(_v3(**over))


def test_estimate_confidence_cap_is_governed_and_applies_only_to_estimates():
    assert lb.estimate_confidence_cap() == governed("library.estimate_confidence_cap") == 0.5
    assert GOVERNED["library.estimate_confidence_cap"]["source"].strip()
    lb.validate_event_type_v3(_v3(confidence=0.5))
    with pytest.raises(ValidationError):
        lb.validate_event_type_v3(_v3(confidence=0.51))
    survey = {"kind": "survey", "name": "n", "url": "https://example.org", "year": 2010, "region": "Europe"}
    lb.validate_event_type_v3(_v3(source=survey, confidence=0.51))


# ---- the prevalence micro-task ----
def _task_line(et=None):
    et = et or dict(v1_types()[1], task_id="et.s01.0001")
    lines = pv.build_batch([et], "t")
    return lines, lines[1]


def _answer(t, **over):
    p = {"cohort": "early childhood", "share_engaged": 0.9, "confidence": 0.3, "reason": "most toddlers play pretend with others"}
    p.update(over)
    return {"task_id": t["task_id"], "task_type": t["task_type"], "input_hash": t["input_hash"], "variant": 0, "model": pv.MODEL,
            "prompt_version": 1, "verdict": "estimated", "reason": "r", "prevalence": p}


def test_batch_hides_the_old_share_and_names_the_type():
    lines, t = _task_line()
    assert lines[0]["task_type"] == "prevalence" and t["allowed_verdicts"] == ["estimated"] and t["task_id"] == "pv.t.0000"
    assert "share_engaged" not in json.dumps(t["input"]) and t["input"]["type_id"] == "et.s01.0001"
    assert t["input"]["event"]["life_stages"] == ["early childhood"]


def test_answer_validates_through_the_dispatch_hook():
    lines, t = _task_line()
    assert validate_answers([json.dumps(l) for l in lines], [json.dumps(_answer(t))]) == []
    for over in ({"cohort": "adulthood"}, {"share_engaged": 0}, {"share_engaged": 1.5}, {"confidence": 0.9}, {"confidence": -0.1},
                 {"reason": ""}, {"reason": "line one\nline two"}):
        errs = validate_answers([json.dumps(l) for l in lines], [json.dumps(_answer(t, **over))])
        assert errs, over
    extra = _answer(t)
    extra["prevalence"]["source"] = {"kind": "survey"}
    assert validate_answers([json.dumps(l) for l in lines], [json.dumps(extra)])  # the runner never supplies a source


def test_cohort_all_is_always_allowed():
    lines, t = _task_line()
    pv.validate_prevalence_answer(_answer(t, cohort="all"), t)


def test_ingest_forces_the_source_to_estimate_and_never_overwrites_real_data(tmp_path):
    et = dict(v1_types()[1], task_id="et.s01.0001")
    other = dict(v1_types()[0], task_id="et.s01.0000")
    lines, _ = _task_line(et)
    lines = pv.build_batch([et, other], "t")
    b = tmp_path / "b.jsonl"
    a = tmp_path / "b.answers.jsonl"
    pv.write_lines(lines, b)
    a.write_text("".join(json.dumps(_answer(t, cohort="all" if i else "early childhood")) + "\n" for i, t in enumerate(lines[1:])), encoding="utf-8")
    out = tmp_path / "v3.jsonl"
    real = copy.deepcopy(other)
    real["prevalence"] = {"share_engaged": 0.5, "basis": "real", "cohort": "adulthood", "confidence": 0.7,
                          "source": {"kind": "survey", "name": "n", "url": "https://example.org", "year": 2010, "region": "Europe"}}
    out.write_text(json.dumps(real) + "\n", encoding="utf-8")
    added, errors = pv.ingest(b, a, out, v1_types=[other, et])
    assert errors == [] and added == 1
    recs = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines()]
    assert [r["task_id"] for r in recs] == ["et.s01.0000", "et.s01.0001"]
    assert recs[0]["prevalence"]["source"]["kind"] == "survey" and recs[0]["prevalence"]["share_engaged"] == 0.5
    new = recs[1]["prevalence"]
    assert new["source"] == {"kind": "estimate", "name": None, "url": None, "year": None, "region": None}
    assert new["cohort"] == "early childhood" and new["confidence"] == 0.3
    for r in recs:
        lb.validate_event_type_v3({k: v for k, v in r.items() if k not in ("task_id", "anchor", "area")})
    added2, _ = pv.ingest(b, a, out, v1_types=[other, et])
    assert added2 == 0  # idempotent


def test_ingest_reports_invalid_answers(tmp_path):
    lines, t = _task_line()
    b, a = tmp_path / "b.jsonl", tmp_path / "b.answers.jsonl"
    pv.write_lines(lines, b)
    a.write_text(json.dumps(_answer(t, confidence=0.99)) + "\n", encoding="utf-8")
    added, errors = pv.ingest(b, a, tmp_path / "o.jsonl", v1_types=[dict(v1_types()[1], task_id="et.s01.0001")])
    assert added == 0 and errors


def test_prompt_rules_and_example():
    text = (ROOT / "prompts" / "prevalence.v1.md").read_text(encoding="utf-8")
    low = text.lower()
    assert "never cite" in low and "never invent" in low and "low confidence" in low and "region" in low
    assert "0.5" in text and "share of the cohort" in low
    ex = json.loads(re.findall(r"```json\n(.*?)\n```", text, re.S)[0])
    lines, t = _task_line()
    pv.validate_prevalence_answer(ex, dict(t, input=dict(t["input"], event=dict(t["input"]["event"], life_stages=["infancy"]))))
    assert "`prevalence`" in (ROOT / "prompts" / "RUNNER.md").read_text(encoding="utf-8")
    schema = json.loads((ROOT / "schemas" / "answer.schema.json").read_text(encoding="utf-8"))
    assert "prevalence" in schema["properties"]


# ---- the real-data pass ----
def test_hetus_map_rows_exist_in_the_raw_table_and_the_types_exist():
    m = json.loads(MAP.read_text(encoding="utf-8"))
    raw = json.loads((ROOT / "data" / "library" / "sources" / m["raw"]).read_text(encoding="utf-8"))
    assert m["url"].startswith("https://") and m["retrieved"] and raw["url"] == m["url"] and raw["retrieved"] == m["retrieved"]
    ids = {t["task_id"]: t for t in v1_types()}
    assert m["rows"]
    for r in m["rows"]:
        assert ids[r["type_id"]]["name"] == r["name"]  # the reviewed mapping names the type it was reviewed for
        assert ids[r["type_id"]]["frequency"]["per"] == "day"  # a per-day participation rate fits only a per-day type
        assert r["cohort"] in lb.COHORTS and 0 < r["confidence"] <= 1 and r["fit"].strip()
        assert pv.hetus_share(raw, r["acl00"], r["age"], r["year"])[0] > 0


def test_real_data_records_carry_the_per_day_rate_as_frequency_evidence_not_as_share_engaged():
    """A per-diary-day participation rate counts who do it on a given day, not who ever do it: stored as share engaged it put chatting,
    near-universal, at radius 0.42. It rides on `frequency.daily_participation` with its survey source; the share engaged stays the estimate."""
    v1 = {t["task_id"]: t for t in v1_types()}
    recs = pv.real_records(v1_types())
    assert recs and len(recs) < len(v1_types())
    for r in recs:
        d = r["frequency"]["daily_participation"]
        assert d["source"]["kind"] == "survey" and d["source"]["url"] and d["source"]["name"] and d["source"]["year"] and d["source"]["region"]
        assert 0 < d["share_per_day"] <= 1
        p = r["prevalence"]
        assert p["share_engaged"] == v1[r["task_id"]]["prevalence"]["share_engaged"] and p["source"]["kind"] == "estimate"
        lb.validate_event_type_v3({k: v for k, v in r.items() if k not in ("task_id", "anchor", "area")})


def test_staged_batches_cover_every_type_not_in_real_data_once_in_runs_of_at_most_25():
    all_ids = [t["task_id"] for t in v1_types()]
    real = {r["task_id"] for r in pv.real_records(v1_types())}
    stages = pv.stage_types(v1_types())
    assert list(stages) == ["pr01", "pr02"] and len(stages["pr01"]) == 10
    flat = [t["task_id"] for s in stages.values() for t in s]
    assert sorted(flat) == sorted(set(all_ids) - real) and len(flat) == len(set(flat))
    assert not real & set(flat)


def test_predictions_are_pre_registered():
    text = PREDICTIONS.read_text(encoding="utf-8")
    for key in ("coverage", "median confidence", "anchor"):
        assert key in text.lower()
    assert text.lower().count("anchor") >= 3
