"""LI.120 bank schema v4: the current bank cannot be drawn completely; the migrated one validates, keeps v3's information, and counts its gaps exactly."""
import copy
from pathlib import Path
import json

import pytest

from lifeimage import bank_v4 as b, prevalence, writer
from lifeimage.validate import ValidationError

V3 = b.load(b.V3)
FIXTURE = Path(__file__).parent / "fixtures" / "event_types_v4_v3_migration.jsonl"  # the v3 migration output (domainless), kept apart from the bank


FLOOR = b.admit_floor()
ADMITTED = [e for e in V3 if e["prevalence"]["confidence"] >= FLOOR]


def v4():
    assert FIXTURE.exists(), "the v3 migration fixture is not written (run tools/bank_v4_migrate.py)"
    return b.load(FIXTURE)


def migrated_all():
    return [b.migrate_v3(e) for e in V3]


def test_v3_bank_cannot_be_drawn_completely():
    for e in V3:
        m = b.map_ready(e)
        assert not m["angle"] and not m["colour"] and not m["radius"]
        assert m["depth"]
    assert b.map_ready_counts(V3)["complete"] == 0


def test_migrated_bank_validates_and_keeps_v3():
    rows = v4()
    assert [r["task_id"] for r in rows] == [e["task_id"] for e in ADMITTED] and rows
    for e3, e4 in zip(ADMITTED, rows):
        b.validate_event_type_v4(e4)
        assert b.v3_view(e4) == e3
        assert e4["rarity"]["share_pure"] == e3["prevalence"]["share_engaged"]
        assert e4["provenance"]["confidence"] == e3["prevalence"]["confidence"]
        assert e4["provenance"]["sources"][0] == e3["prevalence"]["source"]
        assert all(r["migrated"] and r["agency_mix"] == [{"agency": r["agency"], "weight": 1, "scope": "the event"}]
                   and r["weight_basis"] == "production_share" for r in e4["roles"])
        assert e4["domains"] == [] and "notes" not in e4["provenance"]


def test_gap_counts_are_exact_and_map_ready_reports_them():
    rows, n = v4(), len(ADMITTED)
    g = json.loads(b.GAPS.read_text(encoding="utf-8"))
    assert g["entries"] == n == len(rows)
    assert g["missing"]["domains"] == n
    assert g["missing"]["roles"] == sum(len(e["roles"]) for e in ADMITTED)
    assert g["missing"]["roles_migrated_single_agency"] == g["missing"]["roles"]
    assert g["missing"]["agency_mix_beyond_migration"] == n and g["missing"]["provenance_notes"] == n
    for k in b.RARITY_OPTIONAL:
        assert g["missing"][f"rarity.{k}"] == n
    assert g["map_ready"] == {"angle": 0, "colour": 0, "radius": n, "depth": n, "complete": 0, "entries": n}
    cands = [json.loads(l) for l in b.CANDIDATES.read_text(encoding="utf-8").splitlines() if l.strip()]
    cands = [c for c in cands if c["id"].startswith("et.") and not c["reason"].startswith("review hold")]  # the v3 migration's below-floor rows; the final matcher (LI.122) and review holds share this file
    assert g["candidates"] == {"rows": len(cands), "entries": len(V3) - n} and len(cands) == len(V3) - n
    assert b.gap_report(rows, cands)["missing"] == g["missing"]
    assert any(d["mechanism"].startswith("domains") for d in g["degraded"])


def test_below_floor_never_in_bank_and_candidates_keep_shape():
    bank_ids = {r["task_id"] for r in v4()}
    cands = [json.loads(l) for l in b.CANDIDATES.read_text(encoding="utf-8").splitlines() if l.strip()]
    cands = [c for c in cands if c["id"].startswith("et.") and not c["reason"].startswith("review hold")]  # the v3 migration's below-floor rows only
    assert not bank_ids & {c["id"] for c in cands}
    assert bank_ids | {c["id"] for c in cands} == {e["task_id"] for e in V3}
    for c in cands:
        assert set(c) == {"id", "field", "value", "confidence", "reason", "sources"} and c["field"] == "entry"
        assert c["confidence"] < FLOOR and c["value"]["provenance"]["confidence"] == c["confidence"]
    assert all(r["provenance"]["confidence"] >= FLOOR for r in v4())


def test_raising_the_floor_moves_entries_out_and_never_fabricates():
    base, _ = b.admit_bank(migrated_all())
    assert base
    hi, cands = b.admit_bank(migrated_all(), floor=0.55)
    assert hi == [] and len(cands) == len(V3)  # all admitted entries are at 0.5: they move out, nothing is invented to replace them
    lo, _ = b.admit_bank(migrated_all(), floor=0.3)
    assert len(lo) > len(base) and all(e in lo for e in base)  # lowering admits more of what v3 holds, still nothing new
    assert {e["task_id"] for e in lo} <= {e["task_id"] for e in V3}


def test_no_stated_confidence_is_a_candidate_loudly():
    e = migrated_all()[0]
    del e["provenance"]["confidence"]
    got, cands = b.admit(e)
    assert got is None and cands[0]["confidence"] is None and "no stated confidence" in cands[0]["reason"]


def test_field_level_floor_drops_domains_not_renormalised():
    e = _full(next(x for x in migrated_all() if x["provenance"]["confidence"] >= FLOOR))
    e["provenance"]["confidence"] = 0.9
    e["domains"][0].update(confidence=0.3)
    e["domains"][1].update(confidence=0.8)
    got, cands = b.admit(e)
    assert got is not None and [d["id"] for d in got["domains"]] == ["f.accessing_analysing_data_digital"]
    assert [c["field"] for c in cands] == ["domains.coarse"] and cands[0]["value"]["id"] == "s.self_care"
    # two coarse domains, one dropped: remaining weight 0.5 no longer sums to 1 -> that level leaves whole
    e2 = copy.deepcopy(e)
    e2["domains"] = [{"id": "s.self_care", "channel": "doing", "weight": 0.5, "reason": "x", "confidence": 0.9},
                     {"id": "s.family", "channel": "doing", "weight": 0.5, "reason": "x", "confidence": 0.2}] + e["domains"][1:]
    got2, cands2 = b.admit(e2)
    assert [d["id"] for d in got2["domains"]] == ["f.accessing_analysing_data_digital"]
    assert any(c["field"] == "domains.coarse" and c["confidence"] is None for c in cands2)


def _full(e):
    e = copy.deepcopy(e)
    e["domains"] = [{"id": "s.self_care", "channel": "doing", "weight": 1, "reason": "x"},
                    {"id": "f.accessing_analysing_data_digital", "channel": "knowing", "weight": 1, "reason": "y"}]
    return e


def test_valid_domains_make_angle_and_colour_ready():
    e = _full(v4()[0])
    b.validate_event_type_v4(e)
    assert b.map_ready(e) == {"angle": True, "colour": True, "radius": True, "depth": True}


def test_domain_weights_must_sum_to_one_per_level():
    e = _full(v4()[0])
    e["domains"][0]["weight"] = 0.6
    with pytest.raises(ValidationError, match="sum to 1"):
        b.validate_event_type_v4(e)


def test_unknown_domain_id_rejected():
    e = _full(v4()[0])
    e["domains"][0]["id"] = "c.no_such_domain_anywhere"
    with pytest.raises(ValidationError, match="vocabular"):
        b.validate_event_type_v4(e)


def test_rarity_and_mix_validators_apply():
    e = copy.deepcopy(v4()[0])
    e["rarity"]["share_pure"] = 1.5
    with pytest.raises(ValidationError):
        b.validate_event_type_v4(e)
    e = copy.deepcopy(v4()[0])
    e["roles"][0]["agency_mix"][0]["weight"] = 0.5
    with pytest.raises(ValidationError, match="sum to 1"):
        b.validate_event_type_v4(e)


NOTE = "SENTINEL-NOTE-do-not-leak"


def test_notes_never_reach_task_builders():
    e = copy.deepcopy(v4()[0])
    e["provenance"]["notes"] = NOTE
    b.validate_event_type_v4(e)
    assert NOTE not in json.dumps(b.blind_view(e))
    inp = prevalence.task_input(e)
    assert NOTE not in json.dumps(inp)
    w, _ = writer.compose(e, e["roles"][0]["role"], 1)
    assert NOTE not in json.dumps(w)
    assert "agency_mix" not in json.dumps(w) and "migrated" not in json.dumps(w)  # the writer sees the v3 role keys only
    lines, _ = writer.build_batch([(w, "producer")], "t")
    assert NOTE not in json.dumps(lines)
    with pytest.raises(ValidationError):
        b.assert_notes_absent({"event": e}, e)
    b.assert_notes_absent(inp, e)


def test_no_bank_entry_lacks_domains():
    """A bank entry without domains cannot be drawn: the bank files hold none (v3 migrations without domains are held as candidates)."""
    from lifeimage import final_match as fm
    for path in (b.V4, fm.EVENTS_V4):
        assert [r["task_id"] for r in b.load(path) if not r.get("domains")] == [], path.name
