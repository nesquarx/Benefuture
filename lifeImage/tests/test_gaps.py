"""LI.77: the gap report of a mapped wave (`lifeimage/gaps.py`, `tools/gap_report.py`). The functions are checked on small fixtures; the committed report
(`data/events/gaps_wave1.json`) is checked for internal consistency and against its pre-registration (`data/events/gaps_wave1.md`). The wave-1 answers are gitignored,
so the report is not recomputed here."""
import json
from pathlib import Path

import pytest

import lifeimage.gaps as g

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "data" / "events" / "gaps_wave1.json"
MD = ROOT / "data" / "events" / "gaps_wave1.md"


# ---- spans ----
@pytest.mark.parametrize("ts,band", [
    ({"duration": {"value": 20, "unit": "second"}, "span_unit": "second"}, "momentary"),
    ({"duration": {"value": 5, "unit": "minute"}, "span_unit": "minute"}, "minutes"),
    ({"duration": {"value": 1, "unit": "day"}, "span_unit": "day"}, "hours-day"),
    ({"duration": {"value": 6, "unit": "month"}, "span_unit": "month"}, "weeks-months"),
    ({"duration": {"value": 5, "unit": "year"}, "span_unit": "year"}, "years"),
    ({"duration": {"value": 40, "unit": "year"}, "span_unit": "year"}, "lifetime-generations"),
    ({"duration": {"value": 2, "unit": "generation"}, "span_unit": "generation"}, "lifetime-generations"),
    ({"duration": None, "span_unit": None}, None),
])
def test_span_band_follows_the_stated_duration_not_the_authored_scale(ts, band):
    assert g.span_band_of(ts) == band


def test_a_span_unit_without_a_number_names_the_band_of_one_unit():
    assert g.span_band_of({"duration": None, "span_unit": "week"}) == "weeks-months"


# ---- life stages, regions, harm ----
@pytest.mark.parametrize("text,stage", [
    ("A baby takes her first steps.", 0),
    ("At age 7 he learns to ride a bicycle.", 1),
    ("A teenager sits the exam results envelope.", 2),
    ("A mother feeds her baby at night.", 3),
    ("A grandmother retires from the market stall.", 4),
    ("A family holds a funeral for a grandfather.", 5),
    ("Zips up a jacket against the wind.", None),
])
def test_life_stage_cues(text, stage):
    assert g.life_stage_of(text) == stage


def test_regions_are_read_from_places_and_practices_of_english_statements_only():
    assert g.regions_of("A trader in Nairobi sells phone credit.") == {"SSF"}
    assert g.regions_of("A family breaks the fast at Ramadan in Cairo.") == {"MEA"}
    assert g.regions_of("Ella compra pan en Lima.", lang="es") == set()


def _row(text, hints=(), harm=True):
    return {"text": text, "field_hints": list(hints), "harm": harm}


def test_harm_types_come_from_field_hints_or_keywords_and_only_for_harm_rows():
    assert g.harm_types_of(_row("A thief cuts a bicycle lock.", ["c.theft_property_crime"])) >= {"offence"}
    assert "fraud" in g.harm_types_of(_row("A caller runs a scam.", []))
    assert "environmental" in g.harm_types_of(_row("A factory dumps waste.", ["c.environmental_harm"]))
    assert g.harm_types_of(_row("A thief cuts a bicycle lock.", ["c.theft_property_crime"], harm=False)) == set()
    assert set(g.LI77_TYPES) <= set(g.HARM_TYPES)


# ---- matching ----
def _labels():
    return g.LabelSet({"sleeping": 3, "cooking meals": 2, "tensile strength testing": 1, "buying a house": 1})


def test_exact_match_ignores_case_and_punctuation_but_nothing_else():
    ls = _labels()
    assert ls.match("Sleeping") == "sleeping"
    assert ls.match("Cooking, meals") == "cooking meals"
    assert ls.match("Sleep") is None


def test_the_near_tier_finds_wording_variants_and_is_not_an_exact_match():
    ls = _labels()
    assert ls.match("Activities related to buying a house") is None
    assert ls.near("Activities related to buying a house") == "buying a house"
    assert ls.near("Quantum chromodynamics") is None


def test_match_records_dedups_by_normalised_text_and_counts_exact_matches_only():
    recs = [{"label": "Sleeping", "code": "01"}, {"label": "sleeping", "code": "02"}, {"label": "Buying a house", "code": "03"}, {"label": "Pottery", "code": "04"}]
    m = g.match_records(recs, _labels())
    assert m["total"] == 3 and m["matched"] == 2 and m["near_only"] == 0
    assert {r["label"] for r in m["rows"] if r["exact"]} == {"Sleeping", "Buying a house"}


# ---- co-occurrence ----
def test_pair_stats_count_pairs_within_events_and_their_support():
    fields = ["c.a", "c.b", "c.c", "c.d"]
    st = g.pair_stats([{"c.a", "c.b"}, {"c.a", "c.b", "c.c"}, {"c.d"}], fields)
    assert st["pairs_possible"] == 6 and st["pairs_observed"] == 3
    assert st["pairs_support_2plus"] == 1 and st["fields_with_no_partner"] == 1


# ---- the committed report ----
@pytest.fixture(scope="module")
def rep():
    return json.loads(REPORT.read_text(encoding="utf-8"))


def test_the_committed_report_is_consistent(rep):
    f = rep["fields"]
    assert f["fields"] == 247 and f["reached_with_fine"] + len(f["unreached_with_fine"]) == 247
    assert set(f["unreached_with_fine"]).isdisjoint(f["thin_with_fine"])
    assert all(f["events_per_field_with_fine"][x] == 0 for x in f["unreached_with_fine"])
    assert all(0 < f["events_per_field_with_fine"][x] < f["thin_threshold"] for x in f["thin_with_fine"])
    fi = rep["fine"]
    assert fi["reached"] + fi["unreached"] == fi["fine_domains"] == 1634 and len(fi["unreached_list"]) == fi["unreached"]
    b = rep["bands"]
    assert sum(sum(r.values()) for r in b["cross_scale_by_span"].values()) == b["statements_with_a_stated_span"]
    assert b["statements_with_a_stated_span"] + b["statements_without_a_stated_span"] == rep["corpus"]["statements"]
    assert sum(b["scale_band"].values()) == rep["corpus"]["statements"]
    q = rep["quantities"]
    assert q["events"] == rep["corpus"]["events"] and all(0 <= v <= 1 for v in q["share"].values())


def test_the_prereg_verdicts_follow_from_the_measurements(rep):
    a = rep["activities"]["atus"]
    assert a["share"] == pytest.approx(a["matched"] / a["distinct_labels"])
    assert len(a["unmatched"]) == a["distinct_labels"] - a["matched"]
    pr = rep["prereg"]
    assert pr["atus_ge_50pct"] == (a["share"] >= 0.5)
    assert pr["onet_lt_30pct"] == (rep["activities"]["onet"]["share"] < 0.3)
    assert pr["harm_all_reached"] == (not rep["harm"]["types_missed"])
    assert set(rep["harm"]["by_type_statement_level"]) >= set(g.LI77_TYPES)


def test_the_wave2_plan_is_sized_and_names_its_seeds(rep):
    p = rep["wave2_plan"]
    assert p["total"] == sum(c["statements"] for c in p["classes"])
    assert abs(p["total"] - p["target_total"]) <= 0.1 * p["target_total"]
    assert all(c["statements"] == c["gross"] - c["overlay_credit"] for c in p["classes"] if c["class"] in "DEGH")
    assert len(p["seeds"]["B"]) == next(c["statements"] for c in p["classes"] if c["class"] == "B")
    assert len(p["seeds"]["C1"]) == next(c["statements"] for c in p["classes"] if c["class"] == "C1")
    assert all(s["id"].startswith("f.") for s in p["seeds"]["B"])
    # no fine seed of B sits under a field the A order already covers
    assert not {s["parent"] for s in p["seeds"]["B"]} & set(p["seeds"]["A"])


def test_the_life_level_sizing_is_bounded_by_the_generators_fields(rep):
    ll = rep["life_level_sizing"]
    cap = 162 * 161 // 2
    for row in ll["by_population"]:
        for unit in ("event", "person_year", "person_life"):
            assert row[unit]["pairs_ge1"] <= cap or row["fields_reached"] > 162
            assert row[unit]["pairs_ge10"] <= row[unit]["pairs_ge3"] <= row[unit]["pairs_ge1"]
        assert row["person_year"]["pairs_ge1"] >= row["event"]["pairs_ge1"]
    pops = [r["people"] for r in ll["by_population"]]
    assert pops == sorted(pops)


def test_the_markdown_keeps_its_preregistration_above_the_measurements():
    text = MD.read_text(encoding="utf-8")
    pre, _, rest = text.partition("<!-- generated -->")
    assert "Pre-registration" in pre and "At least 50% of the distinct ATUS" in pre
    assert "## Measured" in rest and "Wave-2 generation plan" in rest and "life-level co-occurrence" in rest
    assert "<!-- reading -->" in rest
    assert pre.index("Predictions:") < len(pre)  # written before the measured sections
