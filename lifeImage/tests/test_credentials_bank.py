"""Credentials bank (LI.102): schema, validator, shipped records. Acceptance and counterexample tests."""
import copy
import json
import math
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
    ids = set(_cr().known_domain_ids())  # coarse and fine vocabularies (LI.114: records now carry fine ids)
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


def _rs(rec, context=None, log=None):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return _cr().rarity_scores(rec, context, log)


def _pure(share_pure=0.5, **kw):
    r = _staged(None, 0.5, "adulthood")
    r["prevalence"]["share_pure"] = share_pure
    r["prevalence"].update(kw)
    return r


def test_no_context_gives_equal_scores():
    """LI.111: with no context, privileged == pure."""
    r = _pure(0.02)
    for ctx in (None, {}):
        s = _rs(r, ctx)
        assert s["privileged"]["p"] == s["pure"]["p"] == 0.02
        assert s["privileged"]["radius"] == s["pure"]["radius"] == D.prevalence_radius("adulthood", 0.02)
        assert s["privileged"]["factors"] == [] and s["privileged"]["capped_up"] is False and s["privileged"]["capped_down"] is False and s["privileged"]["unsourced"] == []


def test_pure_uses_share_pure_and_degrades_loudly_without_it():
    s = _rs(_pure(0.02))
    assert s["pure"]["p"] == 0.02
    log = []
    r = _staged(None, 0.5, "adulthood")
    s = _rs(r, None, log)
    assert s["pure"]["p"] == 0.5 and s["pure"]["radius"] == D.prevalence_radius("adulthood", 0.5)
    assert log and log[0]["mechanism"] == "credential_radius" and "share_pure" in log[0]["reason"]
    log2 = []
    _rs(_pure(0.02), None, log2)
    assert log2 == []


def test_early_stage_actor_with_far_rarer_stage_share_gets_larger_radius_but_capped():
    r = _pure(0.5, share_global_by_stage={"adolescence": 0.0001, "adulthood": 0.5}, age_source="UN WPP 2024")
    s = _rs(r, {"stage": "adolescence"})
    f = s["privileged"]["factors"]
    assert [x["name"] for x in f] == ["stage:adolescence"] and f[0]["source"] == "UN WPP 2024" and f[0]["confidence"] == r["prevalence"]["confidence"]
    raw = math.log10(0.0001 / 0.5)
    assert raw < -3 and f[0]["log_shift"] == pytest.approx(governed("rarity.privilege.softness") * raw)
    assert s["privileged"]["capped_up"] is True and s["privileged"]["capped_down"] is False
    assert s["privileged"]["p"] == pytest.approx(0.5 / governed("rarity.privilege.max_rarity_factor_up"))
    assert s["privileged"]["radius"] > s["pure"]["radius"]
    assert s["privileged"]["radius"] == pytest.approx(D.prevalence_radius("adulthood", s["privileged"]["p"]))
    adult = _rs(r, {"stage": "adulthood"})
    assert adult["privileged"]["p"] == 0.5 and adult["privileged"]["capped_up"] is False and adult["privileged"]["capped_down"] is False


def test_softness_halves_a_modest_shift_without_capping():
    r = _pure(0.5, share_global_by_stage={"adolescence": 0.05}, age_source="UN WPP 2024")
    s = _rs(r, {"stage": "adolescence"})
    assert s["privileged"]["factors"][0]["log_shift"] == pytest.approx(-0.5) and s["privileged"]["capped_up"] is False and s["privileged"]["capped_down"] is False
    assert s["privileged"]["p"] == pytest.approx(0.5 * 10 ** -0.5)


def test_regional_input_never_changes_pure():
    from tests.test_credentials_equivalence import _regional
    plain = _pure(0.1)
    withreg = _pure(0.1)
    withreg["prevalence_by_region"] = [_regional("India", 0.001), _regional("Brazil", 0.9)]
    for ctx in (None, {"region": "India"}, {"region": "Brazil"}):
        assert _rs(withreg, ctx)["pure"] == _rs(plain, ctx)["pure"]
    s = _rs(withreg, {"region": "India"})
    assert s["privileged"]["factors"][0]["name"] == "region:India" and s["privileged"]["p"] < 0.1
    assert _rs(withreg, {"region": "Brazil"})["privileged"]["p"] > 0.1


def test_unsourced_context_key_is_skipped_and_reported():
    r = _pure(0.1)
    s = _rs(r, {"stage": "adolescence", "community": "rural", "challenges": "disability", "region": "India", "mood": "sad"})
    pv = s["privileged"]
    assert pv["factors"] == [] and pv["p"] == 0.1 and pv["radius"] == s["pure"]["radius"]
    assert sorted(pv["unsourced"]) == ["challenges:disability", "community:rural", "mood", "region:India", "stage:adolescence"]


def test_context_rates_supply_sourced_factors_and_total_is_capped():
    r = _pure(0.1, context_rates={
        "community": {"rural": {"share": 0.01, "source": "Example survey 2020", "confidence": 0.4}},
        "challenges": {"disability": {"share": 0.0001, "source": "Example survey 2021", "confidence": 0.3}}})
    one = _rs(r, {"community": "rural"})["privileged"]
    assert one["factors"] == [{"name": "community:rural", "source": "Example survey 2020", "confidence": 0.4, "log_shift": pytest.approx(-0.5)}]
    both = _rs(r, {"community": "rural", "challenges": "disability"})["privileged"]
    assert len(both["factors"]) == 2 and both["capped_up"] is True
    assert both["p"] == pytest.approx(0.1 / governed("rarity.privilege.max_rarity_factor_up"))
    easier = _pure(0.01, context_rates={"community": {"urban": {"share": 0.5, "source": "Example survey", "confidence": 0.4}}})
    e = _rs(easier, {"community": "urban"})["privileged"]
    assert e["p"] > 0.01 and e["radius"] < _rs(easier)["pure"]["radius"] and e["p"] <= 0.01 * governed("rarity.privilege.max_rarity_factor_down") + 1e-12


def test_high_access_context_moves_privileged_at_most_a_quarter_decade_and_low_access_up_to_one():
    """LI.112: soft enough that underprivileged talent is highlighted, hard enough that identity cannot significantly disprivilege an outcome."""
    r = _pure(0.01, context_rates={"community": {"urban": {"share": 0.9, "source": "Example survey", "confidence": 0.4},
                                                  "remote": {"share": 0.00001, "source": "Example survey", "confidence": 0.4},
                                                  "mild": {"share": 0.02, "source": "Example survey", "confidence": 0.4}}})
    pure = _rs(r)["pure"]
    hi = _rs(r, {"community": "urban"})
    assert hi["pure"] == pure
    h = hi["privileged"]
    assert h["capped_down"] is True and h["capped_up"] is False
    assert h["p"] == pytest.approx(0.01 * governed("rarity.privilege.max_rarity_factor_down")) and abs(math.log10(h["p"] / 0.01)) <= 0.25 + 1e-12
    assert h["radius"] < pure["radius"]
    lo = _rs(r, {"community": "remote"})
    assert lo["pure"] == pure and lo["privileged"]["capped_up"] is True and lo["privileged"]["capped_down"] is False
    assert math.log10(lo["privileged"]["p"] / 0.01) == pytest.approx(-1.0) and lo["privileged"]["radius"] > pure["radius"]
    soft = _rs(r, {"community": "mild"})["privileged"]  # raw log10(2) = 0.30, halved 0.15: under the down cap
    assert soft["capped_down"] is False and soft["p"] == pytest.approx(0.01 * 10 ** (0.5 * math.log10(2)))


def _aged(typical=30, **kw):
    r = _pure(0.1, typical_age={"value": typical, "source": "Example median age of attainment"}, **kw)
    return r


def _age_shift(r, age):
    f = _rs(r, {"age": age})["privileged"]["factors"]
    return f[0]["log_shift"] if f else None


REL = 0.5  # rarity.privilege.age_marker_reliability for the adulthood stage (age 30, used by most tests below)


def test_age_has_no_slope_any_more():
    """LI.115: the special age slope is retired; age with a typical age but no age-share data is unsourced, privileged == pure."""
    from lifeimage.governed import GOVERNED
    assert "rarity.privilege.age_advance_slope" not in GOVERNED
    s = _rs(_aged(30), {"age": 13})["privileged"]
    assert s["factors"] == [] and s["unsourced"] == ["age:13"] and s["p"] == 0.1


def test_age_at_13_against_typical_30_follows_the_age_rate_to_the_up_cap():
    """LI.115 outcome: a tiny attainment share at the actor's relative age drives the factor to the up-cap (it was a modest slope factor)."""
    r = _aged(30, share_by_relative_age=[[0.2, 1e-9], [1.0, 0.1]])
    s = _rs(r, {"age": 13})["privileged"]
    assert s["capped_up"] is True and s["p"] == pytest.approx(0.1 / governed("rarity.privilege.max_rarity_factor_up"))
    assert s["factors"][0]["name"] == "age:13" and s["factors"][0]["source"] == "Example median age of attainment"


def test_age_rate_is_discounted_for_the_marker_and_shares_the_softness_rule():
    r = _aged(30, share_by_relative_age=[[0.25, 0.01], [1.0, 0.1]])
    assert _age_shift(r, 30) == pytest.approx(0.0)
    assert _age_shift(r, 7.5) == pytest.approx(0.5 * 0.85 * math.log10(0.01 / 0.1))  # age 7.5 is middle childhood (LI.118)


def test_age_uses_the_explicit_life_stage_rate_without_relative_age_data():
    r = _pure(0.1, share_global_by_stage={"adolescence": 0.01}, age_source="UN WPP 2024")
    f = _rs(r, {"age": 15, "stage": "adolescence"})["privileged"]["factors"]
    assert [x["name"] for x in f] == ["age:15"] and f[0]["log_shift"] == pytest.approx(0.5 * 0.75 * math.log10(0.1))  # the stated stage, adolescence (LI.118)
    assert _rs(r, {"age": 15})["privileged"]["unsourced"] == ["age:15"]


def test_age_context_never_exceeds_the_caps_and_never_changes_pure():
    tiny = _aged(30, share_by_relative_age=[[0.1, 1e-12], [1.0, 0.1]])
    huge = _aged(30, share_by_relative_age=[[0.1, 0.1], [1.0, 0.1], [3.0, 1.0]])
    base = _rs(tiny)["pure"]
    for r, age in ((tiny, 1), (tiny, 13), (huge, 5000)):
        s = _rs(r, {"age": age})
        assert s["pure"] == _rs(r)["pure"]
        ratio = s["privileged"]["p"] / s["pure"]["p"]
        assert 1 / governed("rarity.privilege.max_rarity_factor_up") - 1e-12 <= ratio <= governed("rarity.privilege.max_rarity_factor_down") + 1e-12
    assert _rs(tiny, {"age": 13})["pure"] == base


def test_older_than_typical_is_subject_to_the_down_cap():
    r = _aged(10, share_by_relative_age=[[0.5, 0.01], [1.0, 0.1], [5.0, 1.0]])
    s = _rs(r, {"age": 1000})["privileged"]
    assert s["capped_down"] is True and s["p"] == pytest.approx(0.1 * governed("rarity.privilege.max_rarity_factor_down"))


def test_no_typical_age_skips_the_age_factor_and_lists_it():
    s = _rs(_pure(0.1), {"age": 15})["privileged"]
    assert s["factors"] == [] and s["unsourced"] == ["age:15"] and s["p"] == 0.1


def test_share_global_by_stage_serves_when_age_is_absent():
    r = _aged(30, share_global_by_stage={"adolescence": 0.05}, age_source="UN WPP 2024")
    s = _rs(r, {"stage": "adolescence"})["privileged"]
    assert [f["name"] for f in s["factors"]] == ["stage:adolescence"]
    both = _rs(r, {"stage": "adolescence", "age": 15})["privileged"]
    assert [f["name"] for f in both["factors"]] == ["age:15"]  # age wins; the stage is not counted twice


def test_typical_age_and_relative_age_data_validated():
    _cr().validate_credential(_aged(30, share_by_relative_age=[[0.5, 0.01], [1.0, 0.1]]))
    for ta in (None, {"value": 0, "source": "S"}, {"value": 30}, {"value": 30, "source": ""}, {"value": True, "source": "S"}, 30):
        r = _pure(0.1)
        r["prevalence"]["typical_age"] = ta
        _bad(r, "typical_age")
    for sra in ([], [[1.0, 0.1]], [[1.0, 0.1], [0.5, 0.01]], [[0, 0.1], [1, 0.2]], [[0.5, 0], [1, 0.2]], [[0.5, 0.1, 1], [1, 0.2]], "x"):
        _bad(_aged(30, share_by_relative_age=sra), "share_by_relative_age")
    _bad(_pure(0.1, share_by_relative_age=[[0.5, 0.01], [1.0, 0.1]]), "typical_age")


def test_context_is_explicit_input_only():
    r = _pure(0.1, share_global_by_stage={"adolescence": 0.001}, age_source="UN WPP 2024")
    assert _rs(r)["privileged"]["factors"] == []  # never inferred from the record's own cohort or stage data
    with pytest.raises(TypeError):
        _cr().rarity_scores(r, None, None, region="India")


def test_credential_radius_returns_the_pure_radius():
    r = _pure(0.02)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert _cr().credential_radius(r) == _rs(r)["pure"]["radius"] == D.prevalence_radius("adulthood", 0.02)


def test_rarity_governed_defaults():
    assert governed("rarity.privilege.softness") == 0.5 and governed("rarity.privilege.max_rarity_factor_up") == 10.0 and governed("rarity.privilege.max_rarity_factor_down") == 1.778 and governed("rarity.privilege.age_marker_reliability") == {"early childhood": 0.9, "middle childhood": 0.85, "adolescence": 0.75, "young adulthood": 0.6, "adulthood": 0.5, "older age": 0.6}


def test_share_pure_and_context_rates_validated():
    _cr().validate_credential(_pure(0.02, context_rates={"community": {"rural": {"share": 0.1, "source": "S", "confidence": 0.4}}}))
    for v in (0, -0.1, 1.5, True, "0.1"):
        _bad(_pure(v), "share_pure")
    good = {"share": 0.1, "source": "S", "confidence": 0.4}
    for cr in ({}, {"mood": {"x": good}}, {"community": {}}, {"community": {"": good}}, {"community": {"x": {**good, "share": 0}}},
               {"community": {"x": {**good, "source": ""}}}, {"community": {"x": {**good, "confidence": 2}}}, {"community": {"x": {"share": 0.1}}}, [good]):
        _bad(_pure(0.02, context_rates=cr), "context_rates")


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


# ---- LI.118: the age marker's reliability is governed by life stage ----
def test_same_sourced_age_rate_shifts_a_child_further_than_an_adult():
    """LI.118 outcome: one sourced age rate, reliability 0.85 at 9 and 0.5 at 40, so the child's privileged score moves further."""
    flat = _aged(30, share_by_relative_age=[[0.1, 0.01], [2.0, 0.01]])  # the same rate (0.01 vs p 0.1) at every age
    raw = math.log10(0.01 / 0.1)
    assert _age_shift(flat, 9) == pytest.approx(0.5 * 0.85 * raw)
    assert _age_shift(flat, 40) == pytest.approx(0.5 * 0.5 * raw)
    assert abs(_age_shift(flat, 9)) > abs(_age_shift(flat, 40))


def test_age_reliability_uses_stated_stage_else_the_age_stage_else_adulthood_loudly():
    base = math.log10(0.1)
    r = _pure(0.1, share_global_by_stage={"adolescence": 0.01}, age_source="UN WPP 2024")
    f = _rs(r, {"age": 40, "stage": "adolescence"})["privileged"]["factors"][0]
    assert f["log_shift"] == pytest.approx(0.5 * 0.75 * base)  # the stated stage wins over the stage containing 40
    ra = _aged(30, share_by_relative_age=[[0.1, 0.01], [2.0, 0.01]])
    assert _age_shift(ra, 15) == pytest.approx(0.5 * 0.75 * base)
    assert _age_shift(ra, 70) == pytest.approx(0.5 * 0.6 * base)
    log = []
    assert _cr()._age_reliability(None, None, log) == 0.5
    assert log and log[-1]["mechanism"] == "age_marker_reliability" and log[-1]["substitute"] == "adulthood"


def test_pure_never_changes_with_the_reliability_table():
    ra = _aged(30, share_by_relative_age=[[0.1, 0.0001], [1.0, 0.1]])
    assert _rs(ra, {"age": 9})["pure"] == _rs(ra)["pure"]


def test_reliability_table_values_outside_unit_interval_are_rejected():
    c = _cr()
    good = governed("rarity.privilege.age_marker_reliability")
    c._validate_age_reliability(good)
    for bad in (1.5, -0.1, True, "0.5"):
        with pytest.raises(ValueError):
            c._validate_age_reliability(dict(good, adulthood=bad))
    with pytest.raises(ValueError):
        c._validate_age_reliability({"early childhood": 0.9})  # every stage needs a value
