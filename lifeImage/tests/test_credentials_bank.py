"""Credentials bank (LI.102): schema, validator, shipped records. Acceptance and counterexample tests."""
import copy
import json
import re
import warnings
from pathlib import Path

import pytest

from lifeimage import depth as D
from lifeimage.governed import governed
from lifeimage.validate import ValidationError

ROOT = Path(__file__).resolve().parents[1]
BANK = ROOT / "data" / "library" / "credentials" / "credentials_v1.jsonl"


def _cr():
    from lifeimage import credentials as C
    return C


def _valid():
    return {
        "id": "cred.test.b2_english",
        "names": [{"text": "B2 First", "language": "en", "region": None}, {"text": "First Certificate", "language": "en", "region": "GB"}],
        "issuer": "Cambridge University Press & Assessment",
        "kind": "certification",
        "frame": {"name": "CEFR", "level": "B2"},
        "scale": None,
        "domains": [{"id": "c.language_learning", "channel": "doing"}],
        "prevalence": {"share_engaged": 0.01, "basis": "adults holding the certificate", "cohort": "adulthood", "confidence": 0.3,
                       "source": {"kind": "estimate", "name": None, "url": None, "year": None, "region": None}},
        "source": {"kind": "statistic", "name": "CEFR descriptors", "url": "https://www.coe.int/en/web/common-european-framework-reference-languages",
                   "year": 2020, "region": "Europe"},
        "confidence": 0.8,
    }


def _bad(rec, match=None):
    with pytest.raises(ValidationError, match=match):
        _cr().validate_credential(rec)


def _bank():
    return [json.loads(l) for l in BANK.read_text().splitlines() if l.strip()]


# ---- acceptance ----

def test_valid_record_passes():
    assert _cr().validate_credential(_valid())["id"] == "cred.test.b2_english"


def test_scorecard_record_with_bands_passes():
    r = _valid()
    r.update(kind="test_score", frame={"name": "none", "level": None},
             scale={"min": 0, "max": 9, "bands": [{"label": "band 6", "min": 6, "max": 6.5}, {"label": "band 7", "min": 7, "max": 7.5}]})
    r["prevalence"]["band"] = "band 7"
    _cr().validate_credential(r)


def test_shipped_bank_has_ten_valid_records():
    recs = _bank()
    assert len(recs) >= 10
    _cr().validate_bank(recs)


def test_shipped_bank_loads_through_loader():
    assert len(_cr().load_bank(BANK)) >= 10


def test_shipped_aliases_unique_after_normalisation():
    seen = {}
    for r in _bank():
        for n in r["names"]:
            k = _cr().normalise_alias(n["text"])
            assert seen.setdefault(k, r["id"]) == r["id"], k


def test_shipped_domains_exist_in_vocabulary():
    ids = set()
    for p in (ROOT / "data" / "coarse").glob("*.json*"):
        ids |= set(re.findall(r"[csf]\.[a-z][a-z0-9_]+", p.read_text()))
    for r in _bank():
        for d in r["domains"]:
            assert d["id"] in ids, d["id"]


def test_shipped_every_record_has_sourced_or_capped_confidence():
    cap = governed("library.estimate_confidence_cap")
    for r in _bank():
        pv = r["prevalence"]
        if pv["source"]["kind"] == "estimate":
            assert pv["confidence"] <= cap
        else:
            assert pv["source"]["url"].startswith("https://")


def test_shipped_radius_follows_li100():
    exc = governed("radius.anchor.exceptional")
    for r in _bank():
        rad = _cr().credential_radius(r)
        assert 0.0 <= rad <= 1.0
        if r["prevalence"]["share_engaged"] <= governed("radius.p.exceptional"):
            assert rad >= exc


def test_near_universal_school_level_sits_by_stage_anchor():
    r = _valid()
    r["prevalence"].update(share_engaged=0.95, cohort="adolescence")
    assert abs(_cr().credential_radius(r) - governed("radius.anchor.teen")) < 0.1


def test_rare_top_score_is_in_exceptional_band():
    r = _valid()
    r["prevalence"].update(share_engaged=0.005, cohort="adulthood")
    assert _cr().credential_radius(r) >= governed("radius.anchor.exceptional")


def test_radius_uses_depth_prevalence_radius():
    r = _valid()
    r["prevalence"]["cohort"] = "adulthood"
    assert _cr().credential_radius(r) == D.prevalence_radius("adulthood", r["prevalence"]["share_engaged"])


# ---- counterexamples ----

def test_missing_source_rejected():
    r = _valid()
    del r["source"]
    _bad(r)


def test_source_without_url_rejected():
    r = _valid()
    r["source"]["url"] = None
    _bad(r, "url")


def test_level_not_on_frame_rejected():
    for frame in ({"name": "CEFR", "level": "D1"}, {"name": "ISCED-2011", "level": "9"}, {"name": "EQF", "level": "0"},
                  {"name": "none", "level": "3"}, {"name": "CEFR", "level": None}):
        r = _valid()
        r["frame"] = frame
        _bad(r, "frame")


def test_unknown_frame_rejected():
    r = _valid()
    r["frame"] = {"name": "ABC", "level": "1"}
    _bad(r, "frame")


def test_score_band_outside_scale_rejected():
    r = _valid()
    r.update(kind="test_score", frame={"name": "none", "level": None},
             scale={"min": 0, "max": 9, "bands": [{"label": "band 10", "min": 9, "max": 10}]})
    _bad(r, "scale")


def test_scale_min_not_below_max_rejected():
    r = _valid()
    r["scale"] = {"min": 5, "max": 5, "bands": []}
    _bad(r, "scale")


def test_estimate_confidence_above_cap_rejected():
    r = _valid()
    r["prevalence"]["confidence"] = governed("library.estimate_confidence_cap") + 0.1
    _bad(r, "estimate")


def test_record_confidence_above_cap_without_source_rejected():
    r = _valid()
    r["source"] = {"kind": "estimate", "name": None, "url": None, "year": None, "region": None}
    r["confidence"] = 0.9
    _bad(r, "estimate")


def test_unknown_kind_rejected():
    r = _valid()
    r["kind"] = "diploma_mill"
    _bad(r, "kind")


def test_bad_channel_rejected():
    r = _valid()
    r["domains"][0]["channel"] = "purple"
    _bad(r, "channel")


def test_empty_names_rejected():
    r = _valid()
    r["names"] = []
    _bad(r, "names")


def test_extra_key_rejected():
    r = _valid()
    r["holder"] = "Jane"
    _bad(r, "keys")


def test_duplicate_alias_across_records_rejected():
    a, b = _valid(), copy.deepcopy(_valid())
    b["id"] = "cred.test.other"
    b["names"] = [{"text": "b2  FIRST!", "language": "en", "region": None}]
    with pytest.raises(ValidationError, match="alias"):
        _cr().validate_bank([a, b])


def test_duplicate_id_rejected():
    a = _valid()
    b = copy.deepcopy(a)
    b["names"] = [{"text": "Other", "language": "en", "region": None}]
    with pytest.raises(ValidationError, match="id"):
        _cr().validate_bank([a, b])


# ---- scorecard prevalence names its band; region states the population ----

def _scorecard():
    r = _valid()
    r.update(kind="test_score", frame={"name": "none", "level": None},
             scale={"min": 0, "max": 9, "bands": [{"label": "7.0 or above", "min": 7, "max": 9}]})
    r["prevalence"]["band"] = "7.0 or above"
    return r


def test_scorecard_with_named_band_passes():
    _cr().validate_credential(_scorecard())


def test_scorecard_without_band_rejected():
    r = _scorecard()
    del r["prevalence"]["band"]
    _bad(r, "band")


def test_scorecard_band_not_on_scale_rejected():
    r = _scorecard()
    r["prevalence"]["band"] = "8.0 or above"
    _bad(r, "band")


def test_ranking_without_band_rejected():
    r = _scorecard()
    r["kind"] = "ranking"
    del r["prevalence"]["band"]
    _bad(r, "band")


def test_band_on_non_scorecard_rejected():
    r = _valid()
    r["prevalence"]["band"] = "7.0 or above"
    _bad(r, "band")


def test_band_share_must_equal_prevalence_share():
    r = _scorecard()
    r["scale"]["bands"][0]["share"] = 0.5
    _bad(r, "band")


def test_shipped_scorecards_name_their_band():
    cards = [r for r in _bank() if r["kind"] in ("test_score", "ranking")]
    assert len(cards) >= 2
    for r in cards:
        assert r["prevalence"]["band"] in {b["label"] for b in r["scale"]["bands"]}


def test_sourced_prevalence_without_region_rejected():
    r = _valid()
    r["prevalence"]["source"] = {"kind": "statistic", "name": "X", "url": "https://example.org/x", "year": 2024, "region": None}
    r["prevalence"]["confidence"] = 0.8
    _bad(r, "region")


def test_shipped_basis_states_population():
    for r in _bank():
        pv = r["prevalence"]
        if pv["source"]["kind"] != "estimate":
            assert pv["source"]["region"], r["id"]
            assert "population:" in pv["basis"], r["id"]


def test_plus_in_alias_is_not_dropped():
    assert _cr().normalise_alias("KCSE C+") != _cr().normalise_alias("KCSE C")


def _work(**kw):
    w = {"kind": "thesis", "agency": "producer", "rarity": "per_work", "note": "one thesis per candidate"}
    w.update(kw)
    return w


def test_implies_work_accepted():
    r = _valid()
    r["implies_work"] = [_work(), _work(kind="capstone project")]
    _cr().validate_credential(r)


def test_implies_work_with_numeric_share_rejected():
    r = _valid()
    r["implies_work"] = [_work(rarity=0.013)]
    _bad(r, "implies_work")
    r["implies_work"] = [dict(_work(), share=0.013)]
    _bad(r, "implies_work")


def test_implies_work_agency_must_be_producer():
    r = _valid()
    r["implies_work"] = [_work(agency="participant")]
    _bad(r, "implies_work")


def test_implies_work_must_be_nonempty_list_when_present():
    r = _valid()
    r["implies_work"] = []
    _bad(r, "implies_work")


def test_shipped_doctorate_and_masters_imply_a_thesis():
    recs = {x["id"]: x for x in _bank()}
    for i in ("cred.isced.8_doctorate", "cred.isced.7_masters"):
        w = recs[i]["implies_work"]
        assert any(x["kind"] in ("thesis", "dissertation", "master's thesis") and x["rarity"] == "per_work" and x["agency"] == "producer" for x in w), i
    assert "not all" in " ".join(x["note"] for x in recs["cred.isced.7_masters"]["implies_work"]).lower()


def test_bank_carries_no_radius_for_works():
    for r in _bank():
        for w in r.get("implies_work", []):
            assert set(w) == {"kind", "agency", "rarity", "note"}


def test_note_level_and_reason_accepted():
    r = _valid()
    r.update(note="A plain-words explanation.", level=2)
    r["domains"][0]["reason"] = "the certificate tests language use"
    _cr().validate_credential(r)


def test_note_too_long_or_not_text_rejected():
    for note in ("x" * 601, "", 5):
        r = _valid()
        r["note"] = note
        _bad(r, "note")


def test_level_outside_one_to_three_rejected():
    for level in (0, 4, 1.5, True, "2"):
        r = _valid()
        r["level"] = level
        _bad(r, "level")


def test_domain_reason_must_be_a_line():
    r = _valid()
    r["domains"][0]["reason"] = ""
    _bad(r, "domain")


def test_unknown_domain_id_rejected():
    r = _valid()
    r["domains"][0]["id"] = "c.no_such_domain"
    _bad(r, "domain")


def test_fine_domain_id_accepted_and_coarse_too():
    r = _valid()
    r["domains"] = [{"id": "f.award_science", "channel": "doing"}, {"id": "c.language_learning", "channel": "doing"}]
    _cr().validate_credential(r)


def test_award_and_scholarship_kinds_accepted_with_population():
    for kind in ("award", "scholarship"):
        r = _valid()
        r["kind"] = kind
        r["prevalence"]["basis"] = "population: world adults; about 100 recipients a year"
        _cr().validate_credential(r)


def test_award_without_stated_population_rejected():
    r = _valid()
    r["kind"] = "award"
    r["prevalence"]["basis"] = "about 100 recipients a year"
    _bad(r, "population")


def _global(share=0.5, glob=0.2, age="UN WPP 2024"):
    r = _valid()
    r["prevalence"].update(share_engaged=share, share_global=glob, age_source=age, cohort="adolescence")
    return r


def test_share_global_and_age_source_accepted():
    _cr().validate_credential(_global())


def test_share_global_requires_age_source_and_back():
    r = _global()
    del r["prevalence"]["age_source"]
    _bad(r, "age_source")
    r = _valid()
    r["prevalence"]["age_source"] = "UN WPP 2024"
    _bad(r, "age_source")


def test_share_global_out_of_range_or_above_cohort_share_rejected():
    for glob in (0, -0.1, 1.2, 0.6):
        _bad(_global(0.5, glob), "share_global")


def _staged(by_stage=None, share=0.5, cohort="adulthood"):
    r = _valid()
    r["prevalence"].update(share_engaged=share, cohort=cohort)
    if by_stage is not None:
        r["prevalence"].update(share_global_by_stage=by_stage, age_source="UN WPP 2024")
    return r


def test_radius_detail_reports_shares_stage_and_no_fallback():
    from lifeimage.depth import prevalence_radius
    d = _cr().credential_radius_detail(_global(0.5, 0.2), stage="adolescence")
    assert d["share_cohort"] == 0.5 and d["share_global"] == 0.2 and d["share_used"] == 0.5 and d["stage"] == "adolescence" and d["stage_fallback"] is False
    assert d["radius"] == prevalence_radius("adolescence", 0.5)


def test_actor_stage_with_a_share_at_that_stage_sets_the_radius():
    """LI.110: an act advanced for the stage is rarer: the adolescent actor's class share is far below the adult's."""
    from lifeimage.depth import prevalence_radius
    r = _staged({"adolescence": 0.0005, "adulthood": 0.5})
    teen = _cr().credential_radius_detail(r, stage="adolescence")
    adult = _cr().credential_radius_detail(r, stage="adulthood")
    assert teen["share_used"] == 0.0005 and adult["share_used"] == 0.5 and teen["stage_fallback"] is adult["stage_fallback"] is False
    assert teen["radius"] == prevalence_radius("adolescence", 0.0005) > adult["radius"] == prevalence_radius("adulthood", 0.5)
    assert teen["radius"] >= governed("radius.anchor.exceptional")


def test_record_share_serves_the_records_own_cohort_stage():
    d = _cr().credential_radius_detail(_staged(None, 0.5, "adulthood"), stage="adulthood")
    assert d["share_used"] == 0.5 and d["stage_fallback"] is False
    assert _cr().credential_radius_detail(_staged(None, 0.5, "adulthood"))["stage_fallback"] is False


def test_missing_stage_share_degrades_loudly_and_flags_stage_fallback():
    log = []
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        d = _cr().credential_radius_detail(_staged(None, 0.5, "adulthood"), stage="adolescence", log=log)
    assert d["stage_fallback"] is True and d["share_used"] == 0.5
    assert log and log[0]["mechanism"] == "credential_radius" and "adolescence" in log[0]["reason"]


def test_share_global_by_stage_validated():
    _cr().validate_credential(_staged({"adolescence": 0.001, "adulthood": 0.4}))
    for bad in ({}, {"adolescence": 0}, {"adolescence": 1.5}, {"teenager": 0.1}, {"adolescence": True}, [0.1]):
        _bad(_staged(bad), "share_global_by_stage")
    r = _staged({"adolescence": 0.1})
    del r["prevalence"]["age_source"]
    _bad(r, "age_source")


def test_coarse_field_of_domains():
    f = _cr().coarse_field
    assert f("c.driving").startswith("s.") and f("s.self_care") == "s.self_care"
    assert f("f.award_science").startswith("s.") and f("c.no_such") is None


def test_field_balance_counts_and_flags_over_a_quarter():
    recs = []
    for i in range(6):
        r = _valid()
        r["id"] = f"cred.t.x{i}"
        r["domains"] = [{"id": "c.driving" if i < 4 else "c.language_learning", "channel": "doing"}]
        recs.append(r)
    b = _cr().field_balance(recs)
    top = max(b["counts"], key=b["counts"].get)
    assert b["counts"][top] == 4 and top in b["flagged"] and abs(b["share"][top] - 4 / 6) < 1e-9
    assert sum(b["counts"].values()) == 6


def test_note_without_a_source_warns_but_is_accepted():
    r = _valid()
    r["note"] = "A plain explanation with no citation."
    with pytest.warns(RuntimeWarning, match="note"):
        _cr().validate_credential(r)


def test_note_naming_a_source_domain_does_not_warn():
    r = _valid()
    r["note"] = "Defined by the Council of Europe (coe.int) framework."
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        _cr().validate_credential(r)


def test_accents_fold_in_alias_normalisation():
    n = _cr().normalise_alias
    assert n("Führerschein Klasse B") == n("Fuhrerschein Klasse B") == "fuhrerschein klasse b"
    assert n("Baccalauréat général") == "baccalaureat general"


def test_shipped_bank_reaches_forty_records_with_few_estimates():
    recs = _bank()
    assert len(recs) >= 40
    est = [r["id"] for r in recs if r["prevalence"]["source"]["kind"] == "estimate"]
    assert len(est) <= 6, est


def test_shipped_doctorate_uses_oecd_figure():
    r = {x["id"]: x for x in _bank()}["cred.isced.8_doctorate"]
    assert r["prevalence"]["source"]["kind"] == "statistic"
    assert abs(r["prevalence"]["share_engaged"] - 0.0133) < 0.0005


def test_shipped_scorecards_cover_major_tests():
    ids = {x["id"] for x in _bank()}
    assert {"cred.act.composite_30_plus", "cred.toefl.ibt_100_plus", "cred.gmat.focus_705_plus"} <= ids
