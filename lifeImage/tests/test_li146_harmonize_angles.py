"""Unit tests for LI.146 harmonious angle layout generator (`layout_harmonious_v2.json`)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import li146_harmonize_angles as ha


def test_layout_harmonious_v2_is_complete_contiguous_and_more_coherent():
    v1_path = ROOT / "data/coarse/layout_seriation_v1.json"
    v2_path = ROOT / "data/coarse/layout_harmonious_v2.json"
    v1 = json.loads(v1_path.read_text(encoding="utf-8"))
    v2 = json.loads(v2_path.read_text(encoding="utf-8"))

    # Every coarse field from v1 is placed once in v2 within [0, 360), and all 16 sector angles are in sector_angles
    assert sorted(v2["order"]) == sorted(v1["order"])
    assert len(v2["angles"]) == 247
    assert len(v2["sector_angles"]) == 16
    assert len(v2["angles"]) + len(v2["sector_angles"]) == len(v1["angles"]) == 263
    assert all(0.0 <= a < 360.0 for a in v2["angles"].values())

    # All 16 sectors are contiguous with 0 split runs and strictly higher coherence R than v1
    m1 = v2["metrics"]["v1_seriation"]
    m2 = v2["metrics"]["v2_harmonious"]
    assert m2["split_sector_runs"] == 0
    assert m2["mean_sector_R"] > m1["mean_sector_R"] + 0.30
    assert m2["same_sector_adjacent_frac"] > m1["same_sector_adjacent_frac"] + 0.30
    assert len(v2["sector_arcs"]) == len(ha.SECTOR_ORDER) == 16
