"""LI.146(e): a credential is a position in domains, built from a standard template plus a patch; an unreported score is the minimum pass."""
import copy
import json
import re
from pathlib import Path

import pytest

from lifeimage import degradation
from lifeimage import depth as D
from lifeimage import credentials as C
from lifeimage.validate import ValidationError

DATA = Path(__file__).resolve().parents[1] / "data"
SAT, DOC, MED = "cred.sat.total", "cred.isced.8_doctorate", "cred.prof.medical_licence"
BANK = DATA / "library/credentials/credentials_v1.jsonl"
RW, MATH = "c.reading", "c.mathematics"
CORE = {"f.poetics_and_literary_theory", "f.language_and_literature_research", "f.anglistics_and_anglophone_literary_studies"}
LEVEL = {"c.higher_education", "c.science_research_work"}  # the doctorate record's own domains, any field


def _records():
    return {r["id"]: r for r in C.load_bank(BANK)}


def _intensity(got):
    return {e["domain"]: e["intensity"] for e in got["domains"]}


def _depth(got):
    return {e["domain"]: e["depth"] for e in got["domains"]}


def test_sat_without_a_score_is_the_minimum_pass_per_section():
    got = C.instantiate(SAT)
    assert _intensity(got) == {RW: 0.0, "f.writing": 0.0, MATH: 0.0}  # the SAT floor is the bottom of each range
    assert got["score_source"] == "assumed_min_pass"


def test_sat_reported_scores_are_pro_rated_per_section():
    got = C.instantiate(SAT, scores={"reading_and_writing": 700, "math": 600})
    assert _intensity(got)[RW] == (700 - 200) / 600 and _intensity(got)[MATH] == (600 - 200) / 600
    assert got["score_source"] == "reported"


def test_withholding_a_score_never_gains():
    silent = _intensity(C.instantiate(SAT))
    for score in range(200, 801, 10):
        told = _intensity(C.instantiate(SAT, scores={"reading_and_writing": score, "math": score}))
        assert all(told[d] >= silent[d] for d in silent)


def test_one_withheld_section_takes_the_minimum_and_is_recorded():
    got = C.instantiate(SAT, scores={"math": 800})
    assert _intensity(got)[MATH] == 1.0 and _intensity(got)[RW] == 0.0
    assert got["score_source"] == "assumed_min_pass"
    assert got["section_score_source"] == {"reading_and_writing": "assumed_min_pass", "math": "reported"}


def test_a_total_score_is_pro_rated_against_the_total():
    got = C.instantiate(SAT, scores={"total": 1200})
    assert _intensity(got)[RW] == _intensity(got)[MATH] == (1200 - 400) / 1200
    assert got["score_source"] == "reported"


@pytest.mark.parametrize("scores", [{"math": 900}, {"math": 100}, {"verbal": 500}, {"math": "700"}, {"math": True}, {"total": 1700},
                                    {"total": 1200, "math": 600}])
def test_impossible_scores_are_refused(scores):
    with pytest.raises(ValidationError):
        C.instantiate(SAT, scores=scores)


def test_phd_with_thesis_patch_keeps_the_core_and_adds_the_specialisation():
    core = C.instantiate(DOC, patch="English literature")
    patched = C.instantiate(DOC, patch="Victorian fiction", issuer="University of Leeds")
    assert {e["domain"] for e in core["achievement"]["domains"]} == LEVEL
    assert set(_intensity(core)) == CORE
    assert all(_intensity(patched)[d] == _intensity(core)[d] and _depth(patched)[d] == _depth(core)[d] for d in CORE)
    assert set(_intensity(patched)) == CORE | {"c.linguistics_literature"}
    assert patched["achievement"] == core["achievement"] and patched["issuer"] == "University of Leeds"
    assert patched["score_source"] is None and patched["patch"] == "victorian_fiction"


def test_a_credential_paints_the_achievement_and_the_knowledge_at_their_own_depths():
    """LI.146(e): the doctorate at its level's rarity; the field rarer; the thesis rarer still."""
    degradation.reset_warned()
    with pytest.warns(RuntimeWarning):
        got = C.instantiate(DOC, patch="Victorian fiction")
    level = got["achievement"]["depth"]
    assert got["achievement"]["level"] == {"name": "ISCED-2011", "level": "8"}
    assert level == C.credential_radius(_records()[DOC]) == D.prevalence_radius("adulthood", 0.013292)
    share = 0.013292 * 1017 / 58131
    assert _depth(got)["f.poetics_and_literary_theory"] == D.prevalence_radius("adulthood", share)
    assert _depth(got)["c.linguistics_literature"] == D.prevalence_radius("adulthood", share * 0.1)
    assert level < _depth(got)["f.poetics_and_literary_theory"] < _depth(got)["c.linguistics_literature"]
    assert [e["mechanism"] for e in got["degraded"]] == ["credential_assumed_share"]
    assert C.instantiate(DOC, patch="English literature")["degraded"] == []


def test_a_field_without_a_share_keeps_the_level_depth_loudly():
    rec = copy.deepcopy(_records()[DOC])
    del rec["patches"]["english_literature"]["field_share"]
    got = C.instantiate(rec, patch="English literature")
    assert set(_depth(got).values()) == {got["achievement"]["depth"]}
    assert [e["mechanism"] for e in got["degraded"]] == ["credential_field_share"]


def test_unknown_thesis_field_degrades_loudly_to_the_level():
    degradation.reset_warned()
    with pytest.warns(RuntimeWarning):
        got = C.instantiate(DOC, patch="Klingon opera")
    assert got["domains"] == [] and got["patch"] is None
    assert got["achievement"] == C.instantiate(DOC)["achievement"]
    assert got["degraded"] == [{"mechanism": "credential_patch", "substitute": "record domains", "reason": "no patch 'Klingon opera'"},
                               {"mechanism": "credential_field_share", "substitute": "no content domains", "reason": "no sourced field share for 'Klingon opera'"}]


def test_medical_licence_is_threshold_only():
    got = C.instantiate(MED)
    assert _intensity(got)["f.doctor_medical"] == 1.0 and got["score_source"] is None and got["strength"] == "strong"
    with pytest.raises(ValidationError):
        C.instantiate(MED, scores={"total": 90})


def test_achievement_depth_is_the_bank_radius_and_rarer_credentials_sit_further_out():
    recs = _records()
    sat, phd, med = (C.instantiate(t)["achievement"]["depth"] for t in (SAT, DOC, MED))
    assert (sat, phd, med) == tuple(C.credential_radius(recs[t]) for t in (SAT, DOC, MED))
    assert 0 < sat < phd < med < 1
    assert set(_depth(C.instantiate(SAT)).values()) == {sat} and set(_depth(C.instantiate(MED)).values()) == {med}


def test_a_scorecard_without_sections_takes_the_scale_floor_loudly():
    degradation.reset_warned()
    rec = copy.deepcopy(_records()["cred.gmat.focus_705_plus"])
    del rec["sections"]
    with pytest.warns(RuntimeWarning):
        silent = C.instantiate(rec)
    assert silent["score_source"] == "assumed_min_pass" and set(_intensity(silent).values()) == {0.0}
    assert silent["degraded"][0]["mechanism"] == "credential_min_pass"
    told = C.instantiate(rec, scores={"total": 705})
    assert set(_intensity(told).values()) == {(705 - 205) / 600} and told["score_source"] == "reported"


def test_every_record_in_the_bank_instantiates():
    for r in _records().values():
        got = C.instantiate(r)
        entries = got["domains"] + got["achievement"]["domains"]
        assert entries and all(0 <= e["intensity"] <= 1 for e in entries), r["id"]


def test_the_three_records_use_domains_of_the_cleaned_graph():
    recs = _records()
    for i in (SAT, DOC, MED):
        domains = list(recs[i]["domains"]) + [d for p in recs[i].get("patches", {}).values() for d in p["domains"]]
        assert {d["id"] for d in domains} <= C.graph_domain_ids()


def test_every_new_number_is_sourced_or_marked_assumed():
    for i in (SAT, DOC, MED):
        r = _records()[i]
        blocks = [r["shape_provenance"]] + [p["provenance"] for p in r.get("patches", {}).values()]
        for sec in r.get("sections", []):
            blocks += [sec["provenance"], sec["min_pass_provenance"]]
        for p in blocks:
            assert p.get("assumed") is True and p["note"] or p["url"].startswith("https://")


@pytest.mark.parametrize("record, mutate", [
    (DOC, lambda r: r["patches"]["english_literature"]["domains"][0].update(id="f.literary_history")),
    (DOC, lambda r: r["patches"]["english_literature"]["domains"][0].update(id="f.family_practice")),  # merged away by hygiene
    (DOC, lambda r: r["patches"]["victorian_fiction"].update(extends="missing")),
    (DOC, lambda r: r.pop("shape_provenance")),
    (DOC, lambda r: r["patches"]["english_literature"]["field_share"].pop("provenance")),
    (DOC, lambda r: r["patches"]["english_literature"]["field_share"].update(share=0)),
    (SAT, lambda r: r["sections"][0].update(min_pass_provenance={"note": "trust me"})),
    (SAT, lambda r: r["sections"][0].update(min_pass=900)),
    (SAT, lambda r: r["sections"][0].update(domains=["c.higher_education"])),
])
def test_a_record_with_an_invented_domain_or_unsourced_number_is_refused(record, mutate):
    bad = copy.deepcopy(_records()[record])
    mutate(bad)
    with pytest.raises(ValidationError):
        C.validate_credential(bad)


def test_every_credential_like_node_is_classified():
    rows = [json.loads(l) for l in (DATA / "library/li146/credential_node_map.jsonl").read_text().splitlines()]
    mapped = {r["id"]: r for r in rows}
    assert len(mapped) == len(rows)
    merged = set(json.loads((DATA / "library/li146/domain_id_map.json").read_text()))
    nodes = json.loads((DATA / "library/local_loop/bf_domain_graph_v1.json").read_text())["nodes"]
    words = re.compile(r"(?i:\b(degrees?|diplomas?|certificat\w*|licen[cs]\w*|exam\w*|tests?|testing|bachelor\w*|master|master.s|doctor\w*|phd|qualification\w*|completion)\b)|\b(NEET|SAT|ACT)\b")
    expected = {n["id"] for n in nodes if n["level"] == "fine" and n["id"] not in merged and words.search(n["label"])}
    assert expected - set(mapped) == set()
    assert set(mapped) - {n["id"] for n in nodes} == set()
    assert all(r["class"] in {"level", "test", "licence", "status", "activity"} and r["reason"] for r in rows)
    assert mapped["f.supervising_doctoral_students"]["class"] == "activity"
    assert mapped["f.neet"]["class"] == "status" and mapped["f.sat"]["class"] == "test"
    assert mapped["f.doctorate"]["class"] == "level" and mapped["f.medical_licence_to_practise"]["class"] == "licence"
