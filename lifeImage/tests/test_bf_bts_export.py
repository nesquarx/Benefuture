"""Tests for Benefuture Domain Graph & 4-Layer BTS Exporter (`lifeimage/bf_bts_export.py`)."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import bf_bts_export as bts


def test_export_domain_graph_acyclic_and_confidences():
    graph = bts.export_domain_graph(ROOT, include_provisional=True)
    assert graph["schema_version"] == "bf_domain_graph_v1"
    assert graph["stats"]["canonical_nodes"] >= 900
    assert graph["stats"]["provisional_nodes"] >= 1
    assert graph["stats"]["upstream_acyclic"] is True
    assert graph["stats"]["edge_counts_by_rel"].get("upstream", 0) >= 700
    for n in graph["nodes"]:
        assert 0.0 < n["confidence"] < 1.0
    for e in graph["edges"]:
        assert 0.0 < e["confidence"] < 1.0
        assert e["rel"] in bts.TYPED_EDGE_RELS


def test_export_all_bank_entries_to_bts():
    records, summary = bts.export_bank_bts_templates(ROOT)
    assert summary["total_templates"] >= 223
    assert summary["invalid_templates"] == 0, f"Unexpected BTS validation errors: {summary['errors']}"
    assert len(records) == summary["total_templates"]
    for rec in records:
        assert bts.validate_bts_record(rec) == []
