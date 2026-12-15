"""Wave-2 deterministic seeded template generators (C1-C5, LI.77): acceptance and counterexample tests."""
import json
from pathlib import Path

import pytest

from lifeimage import wave2_templates as w2

ROOT = Path(__file__).resolve().parents[1]
BANDS = {"momentary", "minutes", "hours-day", "weeks-months", "years", "lifetime-generations"}
KEYS = {"id", "wave", "text", "scale_band", "span_band", "sector_hint", "field_hints", "harm", "source", "lang", "extreme", "shapes", "seed"}
DEPTH_KEYS = {"depth", "depth_basis"}


def test_wave2_seeded_draft_matches_schema_orders_and_has_no_wave1_collisions():
    rows = w2.generate_wave2_seeded()
    assert len(rows) == 444   # C1 (169) + C2 (40) + C3 (69) + C4 (66) + C5 (100)
    ids = [r["id"] for r in rows]
    assert len(set(ids)) == len(rows)

    w1_ids = {
        json.loads(l)["id"]
        for name in ("catalogue_v1.jsonl", "catalogue_v1_heldout.jsonl")
        for l in (ROOT / "data/events" / name).read_text(encoding="utf-8").splitlines()
        if l.strip()
    }
    assert not (set(ids) & w1_ids)

    fields, sectors = w2.load_fields()
    fieldset = set(fields)
    sector_ids = set(sectors.values())
    for r in rows:
        assert set(r) == KEYS | DEPTH_KEYS
        assert r["wave"] == 2 and r["id"].startswith("w2-")
        assert r["source"] == "seeded"
        assert r["scale_band"] in BANDS and r["span_band"] in BANDS
        assert r["sector_hint"] in sector_ids
        assert r["field_hints"] and set(r["field_hints"]) <= fieldset
        assert r["seed"] and r["seed"].get("db") and r["seed"].get("record")

    # Deterministic across repeated runs
    assert rows == w2.generate_wave2_seeded()
    # Near-duplicate share strictly below 2%
    assert w2.near_duplicate_rate(rows) < 0.02


def test_wave2_quantities_include_duration_and_recurrence_cues():
    rows = w2.generate_wave2_seeded()
    has_qty = sum(1 for r in rows if "quantity" in r["shapes"])
    has_rep = sum(1 for r in rows if "repetition" in r["shapes"])
    assert has_qty >= 0.4 * len(rows)
    assert has_rep >= 0.1 * len(rows)


def test_wave2_counterexamples_reject_invalid_field_and_deduplicate_text():
    fields, sector = w2.load_fields()
    with pytest.raises(ValueError, match="unknown field"):
        w2.make_row("Spends an hour practising an unknown skill.", 2, 2, ["c.nonexistent_field"], False, {"db": "test", "record": "1"}, set(fields), sector)

    existing = {"Spends forty minutes reviewing inventory schedules in a warehouse."}
    deduped = w2.deduplicate_rows(
        [
            w2.make_row("Spends forty minutes reviewing inventory schedules in a warehouse.", 1, 1, ["c.employment_job"], False, {"db": "test", "record": "1"}, set(fields), sector),
            w2.make_row("Spends two hours calibrating optical sensors at a laboratory bench.", 2, 2, ["c.science_research_work"], False, {"db": "test", "record": "2"}, set(fields), sector),
        ],
        existing_texts=existing,
    )
    assert len(deduped) == 1 and deduped[0]["seed"]["record"] == "2"
