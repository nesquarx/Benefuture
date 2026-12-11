"""LI.134: sample life and entity paths rebuilt from the bank, rendered, and their shapes asserted by measurable statistics.

Each path states its expected pattern (`sample_paths.PATHS[...]["pattern"]`, `["expect"]`) before it is rendered. A stated shape the current
render fails is a strict xfail naming the outcome seen (`KNOWN_RED`); it turns the suite red the day the shape starts to hold, so the entry
must then be removed. Blur is tied to granularity (`render.blur_per_granularity`): the finer the image, the smaller the blur.
"""
import dataclasses
import importlib.util
import json
import warnings
from pathlib import Path

import pytest

from lifeimage import governed as gv
from lifeimage import levels as lv
from lifeimage import sample_paths as sp
from lifeimage.render import shape as sh

ROOT = Path(__file__).resolve().parent.parent
warnings.simplefilter("ignore")

spec = importlib.util.spec_from_file_location("refresh_sample_paths", ROOT / "tools" / "refresh_sample_paths.py")
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)

# Unrestated ideals the render still fails: (path, statistic) -> (bound, outcome seen). Cause (measured): `levels.event_points` clamps an event's radius to its
# domain's radial range, so a stated depth a domain cannot host is lifted (early childhood: 31 of 61 points above stated depth, blur plays no part: sigma 0 gives
# the same centroid) or pulled down (research lab: stated depth tracks time at 0.99, rendered radius at 0.35). The shipped bounds allow for the clamp.
IDEALS = {
    ("early_childhood", "radial_centroid"): ("<=", 0.30, "centroid 0.32: fine-domain range floors lift spots off the stated depth"),
    ("research_lab", "progression"): (">=", 0.5, "time-radius correlation 0.35: domain ranges clamp the stated deepening both ways"),
}
KNOWN_RED = {}


@pytest.fixture(scope="module")
def world():
    return sp.World()


@pytest.fixture(scope="module")
def built(world, tmp_path_factory):
    out = tmp_path_factory.mktemp("paths")
    b, manifest = tool.refresh(out=out, world=world)
    return b, manifest, out


@pytest.fixture(scope="module")
def measured(world, built):
    return {pid: tool.measure(pid, built[0][pid], world)[1] for pid in sp.PATHS}


def test_refresh_is_deterministic_by_seed_and_records_the_bank_version(world, built):
    b, manifest, out = built
    again, _ = tool.refresh(out=out.parent / "again", world=world)
    other, _ = tool.refresh(seed=7, out=out.parent / "other", world=world)
    assert all(b[p]["rows"] == again[p]["rows"] for p in sp.PATHS)
    assert any(b[p]["rows"] != other[p]["rows"] for p in sp.PATHS)
    info = sp.bank_info()
    assert manifest["bank"] == info and info["entries"] == 196 and len(info["sha256"]) == 16
    assert json.loads((out / "manifest.json").read_text())["bank"]["sha256"] == info["sha256"]
    assert all((out / f"{p}.rows.jsonl").exists() for p in sp.PATHS)


def test_paths_cover_life_and_entity_kinds_and_stay_synthetic(built):
    kinds = {sp.PATHS[p]["kind"] for p in sp.PATHS}
    assert kinds == {"person", "entity"}
    for pid, b in built[0].items():
        assert len(b["rows"]) == sp.PATHS[pid]["n"]
        assert all("syn-" in r["entity"] and r["provenance"]["source"] == f"sample_path:{pid}" for r in b["rows"])


def test_a_path_the_bank_cannot_fill_degrades_loudly(world):
    thin = [e for e in sp.load_bank() if world.affinity(e, sp.PATHS["scientist"]["sectors"]) < 0.5]
    b = sp.build_path("scientist", world, thin)
    assert b["degraded"] and b["degraded"][0]["substitute"] == "domain-anchored events"
    assert len(b["rows"]) == sp.PATHS["scientist"]["n"]
    assert any(r["provenance"]["span"].startswith("anchor.") for r in b["rows"])


CASES = [(pid, stat) for pid in sp.PATHS for stat in (k.rsplit("_", 1)[0] for k in sp.PATHS[pid]["expect"])]


@pytest.mark.parametrize("pid,stat", [pytest.param(p, s, marks=pytest.mark.xfail(strict=True, reason=KNOWN_RED[(p, s)])) if (p, s) in KNOWN_RED else (p, s)
                                      for p, s in CASES])
def test_path_shape_holds(pid, stat, measured):
    results = {s: (b, v, ok) for s, b, v, ok in tool.check(pid, measured[pid])}
    bound, value, ok = results[stat]
    assert ok, f"{pid}: expected {sp.PATHS[pid]['pattern']} but {stat} {bound} fails (measured {value:.2f})"


@pytest.mark.parametrize("pid,stat", [pytest.param(p, s, marks=pytest.mark.xfail(strict=True, reason=v[2])) for (p, s), v in IDEALS.items()])
def test_unrestated_ideal_shapes_still_fail(pid, stat, measured):
    op, bound, _ = IDEALS[(pid, stat)]
    v = measured[pid][{"radial_centroid": "radial_centroid", "progression": "progression"}[stat]]
    assert v <= bound if op == "<=" else v >= bound


def test_render_places_every_spot_at_its_stated_depth_clamped_to_its_domain_range(world, built):
    """The cause of the two restated shapes: the render is faithful to depth clamped to the domain's range, within the placement jitter."""
    worst = 0.0
    for pid in ("early_childhood", "research_lab"):
        rows = built[0][pid]["rows"]
        ev = lv.event_points(rows, world.cards, world.bm, asof=built[0][pid]["asof"])
        for p in (p for p in ev["points"] if p["bleed"] == 0):
            sl = world.bm.slices.get(p["id"]) or world.bm.fine.get(p["id"])
            r0, r1 = (float(sl.profile["r_min"]), float(sl.profile["r_max"])) if sl.profile else (float(sl.r0), float(sl.r1))
            margin = min(0.015, 0.15 * (r1 - r0))
            want = min(max(rows[p["ei"]]["depth"], r0 + margin), max(r0 + margin, r1 - margin))
            worst = max(worst, abs(p["r"] - want))
    assert worst <= 0.021  # jitter is at most min(0.02, 0.15 span), rounding aside


def test_counterexample_shapes_differ_between_paths(measured):
    """A scientist's image is not a carer's, and the early-childhood image is nearer the centre and wider than the scientist's."""
    sci, car, ec = measured["scientist"], measured["carer"], measured["early_childhood"]
    care = sum(sci["sector_share"][s] for s in sp.PATHS["carer"]["sectors"])
    assert care < sp.PATHS["carer"]["expect"]["target_share_min"]
    acad = sum(car["sector_share"][s] for s in sp.PATHS["scientist"]["sectors"])
    assert acad < sp.PATHS["scientist"]["expect"]["target_share_min"]
    assert ec["radial_centroid"] < sci["radial_centroid"] - 0.15
    assert ec["effective_sectors"] > sci["effective_sectors"]


def test_blur_shrinks_as_granularity_grows_and_neighbours_stay_distinguishable(world):
    coarse = dataclasses.replace(world.bm, fine={})
    half = dataclasses.replace(world.bm, fine=dict(sorted(world.bm.fine.items())[: len(world.bm.fine) // 2]))
    n = [sh.granularity(b) for b in (coarse, half, world.bm)]
    assert n[0] < n[1] < n[2]
    sig = [sh.blur_sigma(x) for x in n]
    assert sig[0] > sig[1] > sig[2] > 0
    k = float(gv.governed("render.blur_per_granularity"))
    assert sig[2] == pytest.approx(k * (3.141592653589793 / n[2]) ** 0.5)
    for count, s in zip(n, sig):
        edge = (3.141592653589793 / count) ** 0.5  # adjacent cells' spots one edge apart
        pts = [{"x": 0.5, "y": 0.0, "r": 0.5, "rgb": [0, 1, 0], "sat": 1.0}, {"x": 0.5 + edge, "y": 0.0, "r": 0.5, "rgb": [0, 1, 0], "sat": 1.0}]
        grid, _ = sh.render(pts, dataclasses.replace(world.bm, fine={}), size=800, sigma=s)
        scale = 800 / (2 * sh.EXTENT)
        row = grid[int(round(0.0 * scale + 400 - 0.5))][:, 1]
        i0, i1 = int(round((0.5 + sh.EXTENT) * scale - 0.5)), int(round((0.5 + edge + sh.EXTENT) * scale - 0.5))
        assert min(row[i0:i1 + 1]) < 0.85 * min(row[i0], row[i1])
    # counterexample: the coarse blur on the fine image's neighbours merges them
    edge = (3.141592653589793 / n[2]) ** 0.5
    pts = [{"x": 0.5, "y": 0.0, "r": 0.5, "rgb": [0, 1, 0], "sat": 1.0}, {"x": 0.5 + edge, "y": 0.0, "r": 0.5, "rgb": [0, 1, 0], "sat": 1.0}]
    grid, _ = sh.render(pts, world.bm, size=800, sigma=sig[0])
    scale = 800 / (2 * sh.EXTENT)
    row = grid[int(round(400 - 0.5))][:, 1]
    i0, i1 = int(round((0.5 + sh.EXTENT) * scale - 0.5)), int(round((0.5 + edge + sh.EXTENT) * scale - 0.5))
    assert min(row[i0:i1 + 1]) >= 0.95 * min(row[i0], row[i1])


def test_the_governed_blur_is_listed_in_the_readme():
    assert gv.governed("render.blur_per_granularity") > 0
    assert "render.blur_per_granularity" in (ROOT / "README.md").read_text(encoding="utf-8")


def test_milestone_writes_images_and_a_report(monkeypatch, tmp_path):
    monkeypatch.setattr(tool, "OUT", tmp_path / "paths")
    monkeypatch.setattr(tool, "SHOTS", tmp_path / "shots")
    monkeypatch.setattr(tool, "REVIEWS", tmp_path / "reviews")
    real = tool.refresh
    monkeypatch.setattr(tool, "refresh", lambda seed=sp.SEED, out=None, world=None, bank_path=sp.BANK: real(seed, tmp_path / "paths", world))
    report = tool.milestone()
    assert report.name == "shape_report_196.md" and "Expected:" in report.read_text()
    assert all((tmp_path / "shots" / f"{p}.png").exists() for p in sp.PATHS)
