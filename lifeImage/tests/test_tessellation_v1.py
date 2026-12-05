"""Dual tests for LI4c: LI.81 overlapping full-circle tessellation & LI.82 event-driven radial profiles."""
import io
import json
import math
from pathlib import Path

from PIL import Image
import pytest

from lifeimage import depth as dp
from lifeimage import levels as lv
from lifeimage.render import basemap as bmod
from lifeimage.render import tiles as T
from lifeimage.render import tileview as V

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def cards():
    return bmod.load_all_cards()


@pytest.fixture(scope="module")
def bm_tess():
    return bmod.build_tessellation_v1(log=[])


def _all_white_levels(bm):
    ids = {i: [1.0, 1.0, 1.0, 1.0, 0.0] for i in [*bm.slices, *bm.fine]}
    return {"basemap": bm.version, "title": "All Humanity", "tone_k": lv.DEFAULT.tone_k, "ids": ids}


def test_overlapping_full_circle_tessellation_all_levels(bm_tess):
    """LI.81: sectors, fields, and fine subdomains overlap inside [0, 1] rather than disjoint outer rings."""
    assert bm_tess.version == "0.0.0-draft+tessellation_v1"
    assert bm_tess.extent == pytest.approx(1.25, abs=1e-6)

    for ring in ("sector", "field"):
        sl = sorted((s for s in bm_tess.slices.values() if s.ring == ring), key=lambda s: s.start)
        assert math.fsum(s.width for s in sl) == pytest.approx(360.0, abs=1e-5)
        for s in sl:
            assert s.r0 == pytest.approx(0.0, abs=1e-6)
            assert s.r1 == pytest.approx(1.0, abs=1e-6)

    for f in bm_tess.fine.values():
        p = bm_tess.slices[f.parent]
        assert (f.start - p.start) % 360 <= p.width + 1e-6
        assert 0.0 <= f.r0 < f.r1 <= 1.0 + 1e-6


def test_all_humanity_tessellation_is_full_white_disc_and_v0_counterexample(bm_tess):
    """LI.81 acceptance: lighting all domains renders an unbroken white disc inside r <= 0.92."""
    pyr_v1 = T.build_pyramid(bm_tess, maxzoom=0)
    arch_v1 = T.PMTiles(T.pmtiles_bytes(pyr_v1))
    assert arch_v1.metadata.get("overlapping") is True
    assert len(arch_v1.metadata.get("profiles", {})) >= 50

    png_v1 = V.render_tile(arch_v1, _all_white_levels(bm_tess), 0, 0, 0)
    arr_v1 = Image.open(io.BytesIO(png_v1)).convert("RGB")
    k = T.ppu(0, bm_tess.extent)
    checked = 0
    for py in range(256):
        for px in range(256):
            r = math.hypot(px + 0.5 - 128.0, py + 0.5 - 128.0) / k
            if r <= 0.92:
                assert arr_v1.getpixel((px, py)) == (255, 255, 255), f"black gap at r={r:.3f}"
                checked += 1
    assert checked > 20_000

    # Counterexample: v0 uses disjoint rings (0.16..0.42, 0.44..0.96), leaving center and gap black.
    bm_v0 = bmod.build_v0(log=[])
    pyr_v0 = T.build_pyramid(bm_v0, maxzoom=0)
    arch_v0 = T.PMTiles(T.pmtiles_bytes(pyr_v0))
    png_v0 = V.render_tile(arch_v0, _all_white_levels(bm_v0), 0, 0, 0)
    arr_v0 = Image.open(io.BytesIO(png_v0)).convert("RGB")
    assert arr_v0.getpixel((128, 128)) == (0, 0, 0)


def test_depth_profiles_diamond_and_dual_bell_shapes(bm_tess):
    """LI.82: domains with LI5c/LI6 profiles carry diamond/dual_bell shapes and tapered profile polygons."""
    profs = bmod.load_depth_profiles(ROOT)
    assert len(profs) >= 75
    fine_profiled = [k for k in profs if k.startswith("f.") and k in bm_tess.fine]
    assert len(fine_profiled) >= 20 and bm_tess.fine[fine_profiled[0]].profile is not None
    diamonds = [i for i, p in profs.items() if p["shape"] == "diamond" and i in bm_tess.slices]
    bells = [i for i, p in profs.items() if p["shape"] == "dual_bell" and i in bm_tess.slices]
    assert diamonds and bells

    dp_id = diamonds[0]
    p_dia = bm_tess.slices[dp_id].profile
    assert p_dia["shape"] == "diamond"
    assert T.profile_width_factor(p_dia["params"]["mode"], p_dia) == pytest.approx(1.0, abs=1e-6)
    assert T.profile_width_factor(0.0 if p_dia["params"]["a"] > 0 else 1.0, p_dia) == pytest.approx(0.0, abs=1e-6)

    bl_id = bells[0]
    p_bell = bm_tess.slices[bl_id].profile
    mu0, mu1 = p_bell["params"]["mu"]
    assert T.profile_width_factor((mu0 + mu1) / 2, p_bell) < min(
        T.profile_width_factor(mu0, p_bell), T.profile_width_factor(mu1, p_bell)
    )

    s = bm_tess.slices[dp_id]
    poly = T.profile_polygon(s.start, s.start + s.width, p_dia["r_min"], p_dia["r_max"], p_dia, z=2, ext=bm_tess.extent)
    assert len(poly) >= 16


def test_event_driven_radial_depth_separates_preschool_and_frontier_events(cards):
    """LI.82: preschool science sits near core; frontier discovery sits near rim."""
    row_pre = {
        "entity": "x:pre",
        "entity_kind": "person",
        "relation": "impacted",
        "memberships": [{"domain": "c.physics", "rel": "content", "weight": 1.0}],
        "basemap_version": "0.0.0-draft+tessellation_v1",
        "channel": "positive",
        "sign": 1,
        "magnitude": 0.65,
        "valid_time": "2026-09-01",
        "record_time": "2026-09-01",
        "tier": "attested",
        "confidence": 0.85,
        "provenance": {"source": "test", "span": "Preschool child exploring magnets in science class"},
        "revoked": False,
        "production": "consumed",
        "test_kind": "knowing",
        "depth": 0.08,
        "depth_basis": "stated",
    }
    row_front = {
        **row_pre,
        "entity": "x:front",
        "relation": "agent",
        "memberships": [{"domain": "c.physics", "rel": "form", "weight": 1.0}],
        "production": "produced",
        "test_kind": "doing",
        "provenance": {"source": "test", "span": "Discovered new topological phase in condensed-matter physics"},
        "depth": 0.95,
        "depth_basis": "stated",
    }

    rad_pre = lv.radial_channel_levels([row_pre], cards, bins=10)
    bins_pre = rad_pre["solid"]["c.physics"]
    peak_pre = max(range(10), key=lambda i: bins_pre[i][0])
    assert peak_pre <= 1
    assert bins_pre[9][0] < 0.05  # counterexample: preschool never lights frontier rim

    rad_front = lv.radial_channel_levels([row_front], cards, bins=10)
    bins_front = rad_front["solid"]["c.physics"]
    peak_front = max(range(10), key=lambda i: bins_front[i][1])
    assert peak_front >= 8
    assert bins_front[0][1] < 0.05  # counterexample: frontier research never peaks at core

    # Fallback depth derivation check when optional depth field is absent
    row_no_depth = {k: v for k, v in row_pre.items() if k not in ("depth", "depth_basis")}
    rad_fb = lv.radial_channel_levels([row_no_depth], cards, bins=10)
    assert dp.event_depth(row_no_depth["provenance"]["span"])["depth"] < 0.2
    assert max(range(10), key=lambda i: rad_fb["solid"]["c.physics"][i][0]) <= 2


def test_event_points_fuzzy_dots_parent_bleed_and_counterexample(bm_tess, cards):
    """LI.89: events become positioned point sets inside member domains + dimmer parent bleed, never unrelated domains."""
    row_pre = {
        "entity": "x:pre",
        "entity_kind": "person",
        "relation": "impacted",
        "memberships": [
            {"domain": "c.self_directed_learning", "rel": "form", "weight": 1.0},
            {"domain": "c.physics", "rel": "content", "weight": 1.0},
        ],
        "basemap_version": "0.0.0-draft+tessellation_v1",
        "channel": "positive",
        "sign": 1,
        "magnitude": 0.65,
        "valid_time": "2026-09-01",
        "record_time": "2026-09-01",
        "tier": "attested",
        "confidence": 0.85,
        "provenance": {"source": "test", "span": "Preschool child exploring magnets in science class"},
        "revoked": False,
        "production": "consumed",
        "test_kind": "knowing",
        "depth": 0.08,
        "depth_basis": "stated",
    }
    row_front = {
        **row_pre,
        "entity": "x:front",
        "relation": "agent",
        "memberships": [{"domain": "c.physics", "rel": "form", "weight": 1.0}],
        "production": "produced",
        "test_kind": "doing",
        "provenance": {"source": "test", "span": "Discovered new topological phase in condensed-matter physics"},
        "depth": 0.95,
        "depth_basis": "stated",
    }
    res = lv.event_points([row_pre, row_front], cards, bm_tess)
    assert len(res["events"]) == 2
    pts = res["points"]
    direct_pre = [p for p in pts if p["ei"] == 0 and p["bleed"] == 0]
    direct_front = [p for p in pts if p["ei"] == 1 and p["bleed"] == 0]
    bleed_pre = [p for p in pts if p["ei"] == 0 and p["bleed"] == 1]

    assert {p["id"] for p in direct_pre} == {"c.self_directed_learning", "c.physics"}
    assert all(p["r"] < 0.25 for p in direct_pre)
    assert [p["id"] for p in direct_front] == ["c.physics"]
    assert direct_front[0]["r"] > 0.80
    assert (direct_pre[0]["x"], direct_pre[0]["y"]) != (direct_front[0]["x"], direct_front[0]["y"])
    # Subtle parent bleed exists and is strictly dimmer than direct dots
    assert bleed_pre and max(max(b["rgb"]) for b in bleed_pre) < max(max(d["rgb"]) for d in direct_pre)
    # Parent bleed must remain radially attached to its own event's direct point (never teleported to a core cluster)
    dir_r_by_dom = {p["id"]: p["r"] for p in direct_pre}
    for b in bleed_pre:
        assert abs(b["r"] - dir_r_by_dom[b["from"]]) <= 0.05
    # Counterexample: unrelated domains emit zero points
    all_ids = {p["id"] for p in pts}
    assert "c.cooking_food_prep" not in all_ids and "s.home_family" not in all_ids
