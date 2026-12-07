"""Regional prevalence and the equivalence ingest (LI.107): acceptance and counterexample tests."""
import copy
import json
import warnings
from pathlib import Path

import pytest

from lifeimage.governed import governed
from lifeimage.validate import ValidationError
from test_credentials_bank import BANK, _bad, _valid

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = Path(__file__).parent / "fixtures" / "equivalence_sample.json"


def _cr():
    from lifeimage import credentials as C
    return C


def _eq():
    from lifeimage import credentials_equivalence as E
    return E


def _regional(region="India", share=0.5, **kw):
    pv = {"region": region, "share_engaged": share, "basis": "equivalence: EQUIVALENCE_REPORT.md §x; y; z", "cohort": "adulthood", "confidence": 0.4,
          "source": {"kind": "statistic", "name": "Equivalence report source (provisional): example.org", "url": "https://example.org/x", "year": None, "region": region}}
    pv.update(kw)
    return pv


def _records():
    recs = _cr().load_bank(BANK)
    for r in recs:
        r.pop("prevalence_by_region", None)  # a clean base: these tests are about ingesting onto records, not onto what earlier ingests added
    t = _valid()
    t["names"] = [{"text": "Test B2 English Certificate", "language": "en", "region": None}]  # distinct from the shipped B2 record's aliases
    return recs + [t]


def _entries():
    return json.loads(FIXTURE.read_text())


def _run(entries=None):
    return _eq().ingest(_records(), entries if entries is not None else _entries())


def _row(rows, instrument, region):
    return [r for r in rows if r["instrument"] == instrument and r["region"] == region]


# ---- prevalence_by_region ----

def test_prevalence_by_region_accepted():
    r = _valid()
    r["prevalence_by_region"] = [_regional("India"), _regional("Brazil", 0.3)]
    _cr().validate_credential(r)


def test_duplicate_region_rejected():
    r = _valid()
    r["prevalence_by_region"] = [_regional("India"), _regional("India", 0.4)]
    _bad(r, "region")


def test_unknown_region_rejected_in_record():
    r = _valid()
    r["prevalence_by_region"] = [_regional("Atlantis")]
    _bad(r, "region")


def test_regional_share_outside_range_rejected():
    r = _valid()
    r["prevalence_by_region"] = [_regional("India", 1.2)]
    _bad(r, "prevalence")


def test_equivalence_confidence_above_cap_rejected_in_record():
    r = _valid()
    r["prevalence_by_region"] = [_regional("India", confidence=governed("library.estimate_confidence_cap") + 0.2)]
    _bad(r, "equivalence")


def test_regional_entry_is_a_prevalence_not_a_free_dict():
    r = _valid()
    e = _regional("India")
    del e["cohort"]
    r["prevalence_by_region"] = [e]
    _bad(r, "prevalence")


def test_regional_entries_never_change_the_pure_score():
    """LI.110/LI.111: rarity belongs to the equivalence class, not the region; regional entries are provenance and inputs of the privileged score only."""
    plain = _valid()
    withreg = _valid()
    withreg["prevalence_by_region"] = [_regional("India", 0.001), _regional("Brazil", 0.9)]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        assert _cr().credential_radius(withreg) == _cr().credential_radius(plain)
        assert _cr().rarity_scores(withreg)["pure"] == _cr().rarity_scores(plain)["pure"]


# ---- ingest ----

def test_ingest_dry_run_does_not_mutate_inputs():
    recs, ents = _records(), _entries()
    before = copy.deepcopy(recs)
    _eq().ingest(recs, ents)
    assert recs == before


def test_ingest_adds_regional_estimate_to_sourced_record():
    out, rows = _run()
    r = {x["id"]: x for x in out}["cred.isced.3_upper_secondary"]
    e = {x["region"]: x for x in r["prevalence_by_region"]}["India"]
    assert e["basis"].startswith("equivalence: EQUIVALENCE_REPORT.md §cred.isced.3_upper_secondary; Indian Class 12")
    assert "100% minus 45%" in e["basis"] and len(e["basis"]) <= 200
    assert e["source"]["url"] == "https://example.org/india-attainment"
    assert e["confidence"] == min(0.7, governed("library.estimate_confidence_cap"))
    assert _row(rows, "cred.isced.3_upper_secondary", "India")[0]["action"] == "created"
    _cr().validate_bank(out)


def test_ingest_caps_confidence_at_estimate_cap():
    out, rows = _run()
    r = {x["id"]: x for x in out}["cred.test.b2_english"]
    e = r["prevalence_by_region"][0]
    assert e["confidence"] == min(0.9, governed("library.estimate_confidence_cap"))


def test_ingest_skips_region_with_sourced_prevalence():
    out, rows = _run()
    row = _row(rows, "cred.isced.3_upper_secondary", "European Union")[0]
    assert row["action"] == "skipped" and "sourced" in row["reason"]
    r = {x["id"]: x for x in out}["cred.isced.3_upper_secondary"]
    assert "European Union" not in {x["region"] for x in r.get("prevalence_by_region", [])}
    assert r["prevalence"]["share_engaged"] == 0.788


def test_ingest_never_overwrites_sourced_regional_entry():
    recs = _records()
    for r in recs:
        if r["id"] == "cred.isced.3_upper_secondary":
            r["prevalence_by_region"] = [_regional("India", 0.6, basis="sourced census table", source={"kind": "statistic", "name": "Census", "url": "https://example.org/c", "year": 2011, "region": "India"})]
    out, rows = _eq().ingest(recs, _entries())
    assert _row(rows, "cred.isced.3_upper_secondary", "India")[0]["action"] == "skipped"
    r = {x["id"]: x for x in out}["cred.isced.3_upper_secondary"]
    assert r["prevalence_by_region"][0]["share_engaged"] == 0.6


def test_ingest_updates_an_earlier_equivalence_entry():
    out, _ = _run()
    out2, rows2 = _eq().ingest(out, _entries())
    assert _row(rows2, "cred.isced.3_upper_secondary", "India")[0]["action"] == "updated"
    r = {x["id"]: x for x in out2}["cred.isced.3_upper_secondary"]
    assert len([x for x in r["prevalence_by_region"] if x["region"] == "India"]) == 1


def test_ingest_rejects_unknown_region_and_bad_share_and_missing_source():
    out, rows = _run()
    assert _row(rows, "cred.isced.3_upper_secondary", "Atlantis")[0]["action"] == "rejected"
    brazil = _row(rows, "cred.isced.3_upper_secondary", "Brazil")
    assert [r["action"] for r in brazil] == ["rejected", "rejected"]
    assert any("share" in r["reason"] for r in brazil) and any("source" in r["reason"] for r in brazil)
    r = {x["id"]: x for x in out}["cred.isced.3_upper_secondary"]
    assert {x["region"] for x in r["prevalence_by_region"]} == {"India"}


def test_ingest_creates_new_record_from_skeleton_as_provisional():
    out, rows = _run()
    r = {x["id"]: x for x in out}["cred.new.cloud_cert"]
    assert r["prevalence"]["basis"].startswith("equivalence:")
    assert r["prevalence"]["confidence"] == min(0.4, governed("library.estimate_confidence_cap"))
    assert _row(rows, "cred.new.cloud_cert", "World")[0]["action"] == "created"
    _cr().validate_bank(out)


def test_ingest_skips_unknown_instrument_without_skeleton():
    _, rows = _run()
    row = _row(rows, "no such instrument", "World")[0]
    assert row["action"] == "skipped" and "unknown instrument" in row["reason"]


def test_provisional_main_prevalence_is_not_protected():
    assert _eq().is_provisional({"basis": "equivalence: x", "source": {"kind": "statistic"}})
    assert _eq().is_provisional({"basis": "y", "source": {"kind": "estimate"}})
    assert not _eq().is_provisional({"basis": "population: EU", "source": {"kind": "statistic"}})


def test_ingest_merges_domains_note_and_level_keeping_existing_channel():
    out, rows = _run()
    r = {x["id"]: x for x in out}["cred.isced.3_upper_secondary"]
    ch = {d["id"]: d["channel"] for d in r["domains"]}
    assert ch["c.school_education"] == "knowing" and ch["c.reading"] == "knowing"
    assert r["level"] == 1 and r["note"].startswith("Upper secondary completion")
    assert [d for d in r["domains"] if d["id"] == "c.reading"][0]["reason"] == "school leaving examines reading"
    row = _row(rows, "cred.isced.3_upper_secondary", "India")[0]
    assert row["domains_added"] == ["c.reading"] and row["domain_conflicts"] == ["c.school_education"]
    assert row["level"] == 1 and row["note_set"] is True
    _cr().validate_bank(out)


def test_ingest_creates_level_three_scholarship_from_skeleton():
    out, rows = _run()
    r = {x["id"]: x for x in out}["cred.award.rhodes_scholarship"]
    assert r["kind"] == "scholarship" and r["level"] == 3 and "Oxford" in r["note"]
    assert {d["id"]: d["channel"] for d in r["domains"]} == {"c.higher_education": "knowing", "f.award_science": "doing"}
    assert "population:" in r["prevalence"]["basis"]
    row = _row(rows, "cred.award.rhodes_scholarship", "World")[0]
    assert row["action"] == "created" and row["domain_conflicts"] == ["c.higher_education"]
    _cr().validate_bank(out)


def test_ingest_rejects_entry_with_unknown_domain_and_changes_nothing():
    out, rows = _run()
    row = _row(rows, "cred.isced.3_upper_secondary", "Japan")[0]
    assert row["action"] == "rejected" and "c.no_such_domain" in row["reason"]
    r = {x["id"]: x for x in out}["cred.isced.3_upper_secondary"]
    assert "Japan" not in {x["region"] for x in r["prevalence_by_region"]}
    assert "c.no_such_domain" not in {d["id"] for d in r["domains"]}


def test_ingest_rejects_bad_level_and_long_note():
    e = _entries()[0]
    for bad in ({"level": 4}, {"note": "x" * 601}):
        _, rows = _eq().ingest(_records(), [dict(e, **bad)])
        assert rows[0]["action"] == "rejected"


def test_table_reports_level_domains_and_note():
    _, rows = _run()
    t = _eq().format_table(rows)
    assert "level" in t.splitlines()[0] and "domains" in t.splitlines()[0] and "note" in t.splitlines()[0]
    assert "+1" in t and "!1" in t


def _one(**kw):
    e = dict(_entries()[0], region="Japan", domains=[], **kw)
    e.pop("domains")
    e.pop("note", None)
    e.pop("level", None)
    return e


def test_ingest_stores_cohort_and_global_share_with_age_source():
    out, rows = _eq().ingest(_records(), [_one(share_cohort=0.6, share_global=0.1, age_source="UN WPP 2024")])
    r = {x["id"]: x for x in out}["cred.isced.3_upper_secondary"]
    e = [x for x in r["prevalence_by_region"] if x["region"] == "Japan"][0]
    assert e["share_engaged"] == 0.6 and e["share_global"] == 0.1 and e["age_source"] == "UN WPP 2024"
    assert rows[0]["action"] == "created"


def test_ingest_rejects_global_share_above_cohort_share_or_without_age_source():
    _, rows = _eq().ingest(_records(), [_one(share_cohort=0.3, share_global=0.4, age_source="UN WPP 2024"), _one(share_cohort=0.3, share_global=0.1)])
    assert [r["action"] for r in rows] == ["rejected", "rejected"]
    assert "share_global" in rows[0]["reason"] and "age_source" in rows[1]["reason"]


def test_target_is_read_from_equivalent_when_it_is_a_record_id():
    e = _one()
    e.update(instrument="ISCED 3 Regional Equivalent (descriptive label)", equivalent="cred.isced.3_upper_secondary")
    out, rows = _eq().ingest(_records(), [e])
    assert rows[0]["action"] == "created" and rows[0]["instrument"] == "cred.isced.3_upper_secondary"
    r = {x["id"]: x for x in out}["cred.isced.3_upper_secondary"]
    assert "ISCED 3 Regional Equivalent" in [x for x in r["prevalence_by_region"] if x["region"] == "Japan"][0]["basis"]


def test_region_aliases_fold_to_the_vocabulary():
    e = _one()
    e.update(region="European Union (EU-27)")
    _, rows = _eq().ingest(_records(), [e])
    assert rows[0]["action"] == "skipped" and "sourced" in rows[0]["reason"]
    e.update(region="World (population-weighted composite)", instrument="cred.isced.8_doctorate", equivalent="cred.isced.8_doctorate")
    out, rows = _eq().ingest(_records(), [e])
    assert rows[0]["action"] == "created" and rows[0]["region"] == "World"


def test_note_citation_warning_is_reported_not_fatal():
    e = _one()
    e.update(note="No citation in this note.")
    _, rows = _eq().ingest(_records(), [e])
    assert rows[0]["action"] == "created" and rows[0]["warnings"] and "note" in rows[0]["warnings"][0]
    e.update(note="Eurostat figure from example.org.", sources=["https://example.org/jp"], region="Brazil")
    _, rows = _eq().ingest(_records(), [e])
    assert rows[0]["warnings"] == []


def test_cli_prints_field_balance(tmp_path):
    import shutil
    import subprocess
    import sys
    bank = tmp_path / "credentials_v1.jsonl"
    shutil.copy(BANK, bank)
    p = subprocess.run([sys.executable, str(ROOT / "tools" / "credentials_equivalence.py"), "--bank", str(bank), "--equivalence", str(FIXTURE)],
                       capture_output=True, text=True, cwd=ROOT)
    assert "field balance" in p.stdout.lower()


def test_shipped_doctorate_keeps_oecd_main_and_has_world_regional_estimate():
    r = {x["id"]: x for x in _cr().load_bank(BANK)}["cred.isced.8_doctorate"]
    assert r["prevalence"]["source"]["region"] == "OECD average" and r["prevalence"]["share_engaged"] == 0.013292
    w = [e for e in r["prevalence_by_region"] if e["region"] == "World"][0]
    assert w["share_engaged"] < r["prevalence"]["share_engaged"] and w["basis"].startswith("equivalence:")
    assert _cr().credential_radius(r) == _cr().credential_radius({**r, "prevalence_by_region": [w]})  # the world entry is provenance, not the radius


def test_cli_dry_run_then_write(tmp_path):
    import shutil
    import subprocess
    import sys
    bank = tmp_path / "credentials_v1.jsonl"
    shutil.copy(BANK, bank)
    cmd = [sys.executable, str(ROOT / "tools" / "credentials_equivalence.py"), "--bank", str(bank), "--equivalence", str(FIXTURE)]
    before = bank.read_text()
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    assert p.returncode == 0, p.stderr
    assert "created" in p.stdout and "skipped" in p.stdout and "rejected" in p.stdout
    assert bank.read_text() == before
    p = subprocess.run(cmd + ["--write"], capture_output=True, text=True, cwd=ROOT)
    assert p.returncode == 0, p.stderr
    after = [json.loads(l) for l in bank.read_text().splitlines()]
    assert any(r["id"] == "cred.new.cloud_cert" for r in after)
    _cr().validate_bank(after)


def test_world_entry_without_age_source_is_accepted_but_flagged():
    """LI.116: the pre-LI.110 World entries stay accepted and are counted in the ingest report until the local agent backfills age_source."""
    es = [e for e in _entries() if e.get("region") == "World" and not e.get("age_source")]
    if not es:
        pytest.skip("fixture has no age-source-less World entry")
    _, rows = _run(es)
    flagged = [r for r in rows if r["missing_age_source"]]
    assert flagged and all(r["region"] == "World" for r in flagged)
    assert "NO age_source" in _eq().format_table(rows)
    assert not any(r["missing_age_source"] for r in _run([e for e in _entries() if e.get("region") != "World"])[1])
