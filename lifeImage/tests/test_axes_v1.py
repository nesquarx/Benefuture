"""Tests for LI.80 axes orientation v1 (North=personal, South=public/global, East=abstract, West=tangible)."""
import json
from pathlib import Path

import pytest

from lifeimage import layout_migration as lm
from lifeimage import seriation as sr
from lifeimage.layout import angle_from_axes, circ_diff
from lifeimage.render import basemap as bmod
from lifeimage.render import interactive as it
from lifeimage.render import tiles as T

ROOT = Path(__file__).resolve().parent.parent


def ax(t, g):
    return {"abstract_tangible": t, "personal_global": g}


@pytest.mark.parametrize(
    "axes,deg",
    [
        ((-1, 0), 0),     # abstract -> East (0 deg)
        ((0, -1), 90),    # personal -> North (90 deg)
        ((1, 0), 180),    # tangible -> West (180 deg)
        ((0, 1), 270),    # public/global -> South (270 deg)
        ((-1, -1), 45),   # abstract + personal -> NE
        ((1, 1), 225),    # tangible + public/global -> SW
    ],
)
def test_angle_from_axes_v1_cardinals(axes, deg):
    assert angle_from_axes(ax(*axes), orientation="v1") == pytest.approx(deg)


def test_angle_from_axes_unknown_orientation_counterexample():
    with pytest.raises(ValueError):
        angle_from_axes(ax(1, 0), orientation="v99")
    # Counterexample: v0 default keeps legacy orientation intact
    assert angle_from_axes(ax(1, 0)) == pytest.approx(0.0)


@pytest.fixture(scope="module")
def bm_v0():
    return bmod.build_v0(layout="seriation_v0", log=[])


@pytest.fixture(scope="module")
def bm_v1():
    return bmod.build_v1(log=[])


def test_build_v1_rotates_all_slices_by_180_and_keeps_widths_and_order(bm_v0, bm_v1):
    assert bm_v1.version == "0.0.0-draft+seriation_v1"
    assert bm_v0.version == "0.0.0-draft+seriation_v0"
    assert bmod.build_v1(layout="axes_v1", log=[]).version == "0.0.0-draft+axes_v1"

    assert set(bm_v1.slices) == set(bm_v0.slices)
    assert set(bm_v1.fine) == set(bm_v0.fine)

    for i, s0 in bm_v0.slices.items():
        s1 = bm_v1.slices[i]
        assert circ_diff((s0.angle + 180.0) % 360.0, s1.angle) < 1e-2
        assert circ_diff((s0.axes_angle + 180.0) % 360.0, s1.axes_angle) < 1e-4
        assert s1.width == pytest.approx(s0.width, abs=1e-6)
        assert (s1.r0, s1.r1) == pytest.approx((s0.r0, s0.r1), abs=1e-6)

    for i, f0 in bm_v0.fine.items():
        f1 = bm_v1.fine[i]
        assert circ_diff((f0.angle + 180.0) % 360.0, f1.angle) < 1e-2
        assert f1.width == pytest.approx(f0.width, abs=1e-6)
        assert f1.parent == f0.parent

    field_order_v1 = [
        i for i, _ in sorted(((i, s.start) for i, s in bm_v1.slices.items() if s.ring == "field"), key=lambda t: t[1])
    ]
    assert not any(sr.named_outliers(field_order_v1).values())


def test_build_v1_semantic_quadrants_match_li80(bm_v1):
    cards = bmod.load_cards()
    axes = bmod.axes_means(cards)
    checked = 0
    for i, a in axes.items():
        if i in bm_v1.inherited:
            continue
        ang = bm_v1.slices[i].axes_angle
        if a["personal_global"] < -0.3:
            assert 0.0 < ang < 180.0  # North = personal
            checked += 1
        elif a["personal_global"] > 0.3:
            assert 180.0 < ang < 360.0  # South = public/global
            checked += 1
        if a["abstract_tangible"] < -0.3:
            assert ang < 90.0 or ang > 270.0  # East = abstract
            checked += 1
        elif a["abstract_tangible"] > 0.3:
            assert 90.0 < ang < 270.0  # West = tangible
            checked += 1
    assert checked > 50


def test_pinned_v1_layout_migration_and_tiles_conservation(bm_v0, bm_v1):
    pin = json.loads((ROOT / "data/coarse/layout_seriation_v1.json").read_text(encoding="utf-8"))
    assert pin["orientation"] == "v1"
    assert pin["ruling"] == "LI.80"

    mig = json.loads((ROOT / "data/coarse/layout_migration_seriation_v1.json").read_text(encoding="utf-8"))
    fresh = lm.migration(bm_v0, bm_v1, ruling="LI.80")
    assert mig["fields"] == fresh["fields"]
    assert mig["stats"]["field"]["mean"] == pytest.approx(180.0, abs=1e-2)
    assert mig["from"] == "0.0.0-draft+seriation_v0" and mig["to"] == "0.0.0-draft+seriation_v1"

    ctx = it.context()
    lvl_v0 = T.levels_file(it.analyse(ctx, it.spec_single(ctx, "p023")["members"][0])["levels"], bm_v0.version, "p023")
    tot_v0 = T.luminosity_totals(lvl_v0)
    lvl_v1 = T.migrate_levels(lvl_v0, {}, bm_v1.version)
    tot_v1 = T.luminosity_totals(lvl_v1)
    assert lvl_v1["basemap"] == bm_v1.version
    for k in tot_v0:
        assert tot_v1[k] == pytest.approx(tot_v0[k], abs=1e-6)
