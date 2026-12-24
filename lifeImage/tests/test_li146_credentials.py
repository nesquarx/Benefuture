"""LI.146(e): a credential is a position in domains, built from a standard template plus a patch; an unreported score is the minimum pass."""
import copy
import json
import re
from pathlib import Path

import pytest

from lifeimage import degradation
from lifeimage import li146_credentials as C
from lifeimage.validate import ValidationError

DATA = Path(__file__).resolve().parents[1] / "data"
SAT, PHD, MED = "tmpl.sat", "tmpl.phd_english_literature", "tmpl.medical_licence"
RW, MATH = "c.reading", "c.mathematics"
CORE = {"f.poetics_and_literary_theory", "f.language_and_literature_research", "f.anglistics_and_anglophone_literary_studies"}


def test_sat_without_a_score_is_the_minimum_pass_per_section():
    got = C.instantiate(SAT)
    assert got["intensities"] == {RW: 200 / 800, "f.writing": 200 / 800, MATH: 200 / 800}
    assert got["score_source"] == "assumed_min_pass"


def test_sat_reported_scores_are_pro_rated_per_section():
    got = C.instantiate(SAT, scores={"reading_and_writing": 700, "math": 600})
    assert got["intensities"][RW] == 700 / 800 and got["intensities"][MATH] == 600 / 800
    assert got["score_source"] == "reported"


def test_withholding_a_score_never_gains():
    silent = C.instantiate(SAT)["intensities"]
    for score in range(200, 801, 10):
        told = C.instantiate(SAT, scores={"reading_and_writing": score, "math": score})["intensities"]
        assert all(told[d] >= silent[d] for d in silent)


def test_one_withheld_section_takes_the_minimum_and_is_recorded():
    got = C.instantiate(SAT, scores={"math": 800})
    assert got["intensities"][MATH] == 1.0 and got["intensities"][RW] == 0.25
    assert got["score_source"] == "assumed_min_pass"
    assert got["section_score_source"] == {"reading_and_writing": "assumed_min_pass", "math": "reported"}


def test_a_total_score_is_pro_rated_against_the_total():
    got = C.instantiate(SAT, scores={"total": 1200})
    assert got["intensities"][RW] == got["intensities"][MATH] == 1200 / 1600
    assert got["score_source"] == "reported"


@pytest.mark.parametrize("scores", [{"math": 900}, {"math": 100}, {"verbal": 500}, {"math": "700"}, {"math": True}, {"total": 1700},
                                    {"total": 1200, "math": 600}])
def test_impossible_scores_are_refused(scores):
    with pytest.raises(ValidationError):
        C.instantiate(SAT, scores=scores)


def test_phd_with_thesis_patch_keeps_the_core_and_adds_the_specialisation():
    core = C.instantiate(PHD)
    patched = C.instantiate(PHD, patch="Victorian fiction", issuer="University of Leeds")
    assert set(core["intensities"]) == CORE
    assert all(patched["intensities"][d] == core["intensities"][d] for d in CORE)
    assert set(patched["intensities"]) == CORE | {"c.linguistics_literature"}
    assert patched["depth"] == core["depth"] and patched["issuer"] == "University of Leeds"
    assert patched["score_source"] is None and patched["patch"] == "victorian_fiction"


def test_unknown_thesis_field_degrades_loudly_to_the_core():
    degradation.reset_warned()
    with pytest.warns(RuntimeWarning):
        got = C.instantiate(PHD, patch="Klingon opera")
    assert set(got["intensities"]) == CORE and got["patch"] is None
    assert got["degraded"] == [{"mechanism": "credential_patch", "substitute": "template core", "reason": "no patch 'Klingon opera'"}]


def test_medical_licence_is_threshold_only():
    got = C.instantiate(MED)
    assert got["intensities"]["f.doctor_medical"] == 1.0 and got["score_source"] is None and got["strength"] == "strong"
    with pytest.raises(ValidationError):
        C.instantiate(MED, scores={"total": 90})


def test_depth_is_rarity_distance_from_the_centre():
    sat, phd, med = (C.instantiate(t)["depth"] for t in (SAT, PHD, MED))
    assert 0 < sat < phd < 1 and sat < med < 1


def test_every_number_is_sourced_or_marked_assumed():
    for t in C.load_templates().values():
        blocks = [t["depth"]["provenance"], t["weights_provenance"]]
        for s in t["sections"]:
            if "score" in s:
                blocks += [s["score"]["scale_provenance"], s["score"]["min_pass_provenance"]]
        for p in blocks:
            assert p.get("assumed") is True and p["note"] or p["url"].startswith("https://")


def test_a_template_with_an_invented_domain_or_unsourced_number_is_refused():
    good = C.load_templates()[PHD]
    for mutate in (lambda t: t["sections"][0]["domains"][0].update(id="f.literary_history"),
                   lambda t: t["depth"].update(provenance={"note": "trust me"}),
                   lambda t: t["sections"][0]["domains"][0].update(id="f.family_practice")):  # merged away by hygiene
        bad = copy.deepcopy(good)
        mutate(bad)
        with pytest.raises(ValidationError):
            C.validate_template(bad)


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
