"""Tests for non-destructive canonical `bank_v4` overlays (`lifeimage/bank_v4_overlay.py`)."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import bank_v4_overlay as b4o
from lifeimage import bf_bts_export as bts
from lifeimage import fine_detail_audit as fda
from tools import cleanup_and_reprocess_bank as crb


def _seed_temp_workspace(tmp_path: Path, bank_rows: list[dict]) -> tuple[Path, Path, Path]:
    (tmp_path / "data" / "coarse").mkdir(parents=True)
    (tmp_path / "data" / "fine").mkdir(parents=True)
    (tmp_path / "data" / "library" / "li130").mkdir(parents=True)
    loop_dir = tmp_path / "data" / "library" / "local_loop"
    loop_dir.mkdir(parents=True)

    (tmp_path / "data" / "coarse" / "seed_v3.jsonl").symlink_to(ROOT / "data" / "coarse" / "seed_v3.jsonl")
    (tmp_path / "data" / "fine" / "fine_v1.jsonl").symlink_to(ROOT / "data" / "fine" / "fine_v1.jsonl")
    (tmp_path / "data" / "library" / "li130" / "promotion_proposals.jsonl").symlink_to(
        ROOT / "data" / "library" / "li130" / "promotion_proposals.jsonl"
    )
    (tmp_path / "data" / "library" / "li119").symlink_to(ROOT / "data" / "library" / "li119")

    bank_path = tmp_path / "data" / "library" / "event_types_v4_events.jsonl"
    bank_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in bank_rows),
        encoding="utf-8",
    )
    return tmp_path, loop_dir, bank_path


def _sample_bank_rows() -> list[dict]:
    return [
        {
            "id": "b4test.elena",
            "bank_id": "bk.b4test1",
            "task_id": "b4test.elena",
            "statement": "During her scheduled weekday shift, Dr. Elena calibrated watershed runoff sensors.",
            "roles": [{"role": "hydrologist", "agency": "producer", "agency_mix": [{"agency": "producer", "weight": 1.0, "scope": "sensors"}]}],
            "prevalence": {"share_engaged": 0.01, "cohort": "all", "confidence": 0.8},
            "domains": [
                {"id": "c.science_research_work", "channel": "doing", "weight": 0.6, "confidence": 0.9},
                {"id": "c.environment_stewardship", "channel": "doing", "weight": 0.4, "confidence": 0.85},
            ],
            "rarity": {"share_pure": 0.01},
            "provenance": {"sources": [{"kind": "survey", "name": "test"}], "confidence": 0.8},
            "frequency": {"per": "week", "typical": 1},
            "duration": {"value": 30, "unit": "minute"},
            "rarity_tier": "sourced",
        },
        {
            "id": "b4test.lucas",
            "bank_id": "bk.b4test2",
            "task_id": "b4test.lucas",
            "statement": "Lucas browsed an online storefront to purchase a replacement smartphone charger.",
            "roles": [{"role": "customer", "agency": "participant", "agency_mix": [{"agency": "participant", "weight": 1.0, "scope": "checkout"}]}],
            "prevalence": {"share_engaged": 0.5, "cohort": "all", "confidence": 0.8},
            "domains": [
                {"id": "c.online_commerce", "channel": "doing", "weight": 1.0, "confidence": 0.9},
                {"id": "f.online_shopping", "channel": "doing", "weight": 1.0, "confidence": 0.9},
            ],
            "rarity": {"share_pure": 0.45},
            "provenance": {"sources": [{"kind": "survey", "name": "test"}], "confidence": 0.8},
            "frequency": {"per": "month", "typical": 2},
            "duration": {"value": 15, "unit": "minute"},
            "rarity_tier": "sourced",
        },
        {
            "id": "b4test.marcus1",
            "bank_id": "bk.b4test3",
            "task_id": "b4test.marcus1",
            "statement": "Marcus spends Saturday walking through the local history museum.",
            "roles": [{"role": "visitor", "agency": "participant", "agency_mix": [{"agency": "participant", "weight": 1.0, "scope": "museum"}]}],
            "prevalence": {"share_engaged": 0.4, "cohort": "all", "confidence": 0.8},
            "domains": [
                {"id": "c.cultural_visits", "channel": "doing", "weight": 1.0, "confidence": 0.9},
                {"id": "f.attending_museum", "channel": "doing", "weight": 1.0, "confidence": 0.9},
            ],
            "rarity": {"share_pure": 0.35},
            "provenance": {"sources": [{"kind": "survey", "name": "test"}], "confidence": 0.8},
            "frequency": {"per": "year", "typical": 2},
            "duration": {"value": 2, "unit": "hour"},
            "rarity_tier": "sourced",
        },
        {
            "id": "b4test.marcus2",
            "bank_id": "bk.b4test4",
            "task_id": "b4test.marcus2",
            "statement": "Marcus joined a community choir rehearsal on Thursday evening.",
            "roles": [{"role": "singer", "agency": "participant", "agency_mix": [{"agency": "participant", "weight": 1.0, "scope": "choir"}]}],
            "prevalence": {"share_engaged": 0.1, "cohort": "all", "confidence": 0.8},
            "domains": [{"id": "c.music_listening", "channel": "doing", "weight": 1.0, "confidence": 0.9}],
            "rarity": {"share_pure": 0.08},
            "provenance": {"sources": [{"kind": "survey", "name": "test"}], "confidence": 0.8},
            "frequency": {"per": "week", "typical": 1},
            "duration": {"value": 60, "unit": "minute"},
            "rarity_tier": "sourced",
        },
    ]


def test_load_bank_v4_effective_noop_and_overlay_merge(tmp_path):
    rows = _sample_bank_rows()
    tmp_root, loop_dir, _ = _seed_temp_workspace(tmp_path, rows)

    plain = b4o.load_bank_v4_effective(tmp_root, loop_dir)
    assert plain == rows

    b4o.write_bank_v4_overrides(loop_dir, [
        {
            "id": "b4test.lucas",
            "statement": "Nadia browsed an online storefront to purchase a replacement smartphone charger.",
            "epistemic_class": "everyday_practice",
            "angle_group": "practice_daily",
            "contributes_to_progress": False,
            "requires_experimental_rigor": False,
        },
        {
            "id": "b4test.marcus2",
            "quarantined": True,
            "quarantine_reason": "test_quarantine",
        },
    ])
    (loop_dir / b4o.FINE_REINC_FILENAME).write_text(
        json.dumps({
            "event_id": "b4test.elena",
            "domain_id": "f.attending_museum",
            "from_proposal_label": "museum exhibition",
            "proposal_key": "museum_exhibition",
            "resolution": "canonical_fine",
            "approved_via": "fine_v1",
        }) + "\n",
        encoding="utf-8",
    )

    eff = b4o.load_bank_v4_effective(tmp_root, loop_dir)
    eff_by_id = {r["id"]: r for r in eff}
    assert "b4test.marcus2" not in eff_by_id
    assert len(eff) == 3
    assert eff_by_id["b4test.lucas"]["statement"].startswith("Nadia ")
    assert eff_by_id["b4test.lucas"]["epistemic_class"] == "everyday_practice"
    assert any(d["domain"] == "f.attending_museum" for d in eff_by_id["b4test.elena"]["fine_domains"])

    eff_with_q = b4o.load_bank_v4_effective(tmp_root, loop_dir, include_quarantined=True)
    assert len(eff_with_q) == 4
    assert any(r["id"] == "b4test.marcus2" and r.get("quarantined") is True for r in eff_with_q)


def test_cleanup_writes_overlay_preserves_canonical_and_exports_bts(tmp_path):
    rows = _sample_bank_rows()
    tmp_root, loop_dir, bank_path = _seed_temp_workspace(tmp_path, rows)
    before_sha = hashlib.sha256(bank_path.read_bytes()).hexdigest()

    (loop_dir / "domain_proposals_local.jsonl").write_text(
        json.dumps({
            "id": "local_promo.b4test_ws",
            "kind": "fine_domain",
            "domain_id": "f.watershed_monitoring",
            "name": "Watershed runoff sensors",
            "aliases": ["watershed runoff sensors"],
            "upstream": {"c.environment_stewardship": 0.6, "c.science_research_work": 0.4},
            "typed_parents": [{"id": "c.science_research_work", "rel": "via_competence", "weight": 0.5, "confidence": 0.85}],
            "verdict": "accept_new_fine",
            "proposal_key": "watershed_runoff_sensors",
            "source_candidate_id": "ext.watershed_runoff_sensors",
            "source_candidate_label": "watershed runoff sensors",
        }) + "\n",
        encoding="utf-8",
    )

    stats1 = crb.cleanup_and_reprocess(
        root=tmp_root,
        loop_dir=loop_dir,
        apply=True,
        audit_fine_details=True,
        reincorporate_fine_domains=True,
    )
    after_sha = hashlib.sha256(bank_path.read_bytes()).hexdigest()
    assert after_sha == before_sha, "Canonical bank_v4 file must remain byte-for-byte untouched"

    assert stats1["bank_v4_before"] == 4
    assert stats1["bank_v4_epistemic_tagged"] == 4
    assert stats1["bank_v4_names_replaced"] == 2  # Always-replace Elena + 2nd soft-cliche Marcus
    assert stats1["bank_v4_quarantined"] == 0
    assert stats1["fine_detail_audit"]["post_depollution_bank_v4_failures"] == 0
    assert stats1["bts_invalid_templates"] == 0

    ov_map = b4o.load_bank_v4_overrides(loop_dir)
    assert len(ov_map) == 4
    assert "Dr. " in ov_map["b4test.elena"]["statement"]
    assert "Elena" not in ov_map["b4test.elena"]["statement"]
    assert "statement" not in ov_map["b4test.lucas"]  # compact diff omits unchanged statement
    assert "statement" not in ov_map["b4test.marcus1"]
    assert "Marcus" not in ov_map["b4test.marcus2"]["statement"]

    eff_init = {r["id"]: r for r in b4o.load_bank_v4_effective(tmp_root, loop_dir)}
    assert "Lucas" in eff_init["b4test.lucas"]["statement"]
    assert "Marcus" in eff_init["b4test.marcus1"]["statement"]

    # Idempotency on second run: 0 more cliché names replaced
    stats2 = crb.cleanup_and_reprocess(
        root=tmp_root,
        loop_dir=loop_dir,
        apply=True,
        audit_fine_details=True,
        reincorporate_fine_domains=True,
    )
    assert stats2["bank_v4_names_replaced"] == 0
    assert stats2["bank_v4_epistemic_tagged"] == 0

    # Approve a fine domain matching Marcus's museum sentence & reincorporate into both overlay files
    reinc_stats = fda.reincorporate_approved_fine_domains(tmp_root, loop_dir, apply=True)
    eff = {r["id"]: r for r in b4o.load_bank_v4_effective(tmp_root, loop_dir)}
    assert "b4test.elena" in eff

    # BTS export picks up overrides cleanly and validates 0 invalid templates
    # Add an explicit pending proposed_domain to test reincorporation into fine_domains + BTS fine_memberships
    ov_elena = dict(b4o.load_bank_v4_overrides(loop_dir)["b4test.elena"])
    ov_elena["proposed_domains"] = [{
        "label": "watershed runoff sensors",
        "proposal_key": "watershed_runoff_sensors",
        "parent_id": "c.environment_stewardship",
        "rel": "content",
        "confidence": 0.85,
        "status": "proposed",
    }]
    ov_all = b4o.load_bank_v4_overrides(loop_dir)
    ov_all["b4test.elena"] = ov_elena
    b4o.write_bank_v4_overrides(loop_dir, list(ov_all.values()))

    reinc_stats2 = fda.reincorporate_approved_fine_domains(tmp_root, loop_dir, apply=True)
    assert reinc_stats2["bank_v4_overlay_count"] >= 0
    ov_elena_after = b4o.load_bank_v4_overrides(loop_dir)["b4test.elena"]
    assert any(d["domain"] == "f.watershed_monitoring" for d in ov_elena_after.get("fine_domains") or [])
    assert ov_elena_after["proposed_domains"] == []

    bts_recs, bts_sum = bts.export_bank_bts_templates(tmp_root)
    assert bts_sum["total_templates"] == 4
    assert bts_sum["invalid_templates"] == 0
    elena_bts = next(r for r in bts_recs if r["id"] == "b4test.elena")
    assert any(
        m["domain_id"] == "f.watershed_monitoring"
        for m in elena_bts["fine_memberships"].get("content", [])
    )
    assert reinc_stats is not None
