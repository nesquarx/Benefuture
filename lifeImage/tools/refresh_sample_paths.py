#!/usr/bin/env python3
"""Refresh the sample life and entity paths from the current bank and promoted domains (LI.134).

    python3 tools/refresh_sample_paths.py              rebuild data/library/sample_paths/ (deterministic by --seed; records the bank version)
    python3 tools/refresh_sample_paths.py --milestone  refresh, render each path to data/tiles/shots/paths/ and write
                                                       data/library/reviews/shape_report_<bank size>.md (run at each bank milestone)
"""
import argparse
import json
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lifeimage import levels as lv  # noqa: E402
from lifeimage import sample_paths as sp  # noqa: E402
from lifeimage.render import shape as sh  # noqa: E402

OUT = ROOT / "data" / "library" / "sample_paths"
SHOTS = ROOT / "data" / "tiles" / "shots" / "paths"
REVIEWS = ROOT / "data" / "library" / "reviews"


def refresh(seed=sp.SEED, out=OUT, world=None, bank_path=sp.BANK):
    """Rebuild every path; returns {pid: path dict}. Writes `<pid>.rows.jsonl` and `manifest.json` (bank version, seed, degradations)."""
    world = world or sp.World()
    bank = sp.load_bank(bank_path)
    info = sp.bank_info(bank_path)
    built = {pid: sp.build_path(pid, world, bank, seed) for pid in sp.PATHS}
    out.mkdir(parents=True, exist_ok=True)
    for pid, b in built.items():
        (out / f"{pid}.rows.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in b["rows"]), encoding="utf-8")
    manifest = {"bank": info, "seed": seed, "basemap": world.bm.version, "paths": {
        pid: {"kind": sp.PATHS[pid]["kind"], "label": sp.PATHS[pid]["label"], "pattern": sp.PATHS[pid]["pattern"], "events": len(b["rows"]),
              "asof": b["asof"], "degraded": b["degraded"]} for pid, b in built.items()}}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return built, manifest


def measure(pid, b, world):
    ev = lv.event_points(b["rows"], world.cards, world.bm, asof=b["asof"])
    grid, sigma = sh.render(ev["points"], world.bm)
    st = sh.stats(grid, world.bm)
    st["target_share"] = sum(st["sector_share"][s] for s in sp.PATHS[pid]["sectors"])
    st["progression"] = sh.time_radius_rank_correlation(ev["points"], ev["events"])
    st["sigma"] = sigma
    return grid, st


def check(pid, st):
    """[(statistic, bound, value, holds)] for the path's stated expectation."""
    out = []
    names = {"target_share": "target_share", "radial_centroid": "radial_centroid", "effective_sectors": "effective_sectors", "progression": "progression"}
    for key, bound in sp.PATHS[pid]["expect"].items():
        stat, kind = key.rsplit("_", 1)
        v = st[names[stat]]
        out.append((stat, f"{'>=' if kind == 'min' else '<='} {bound}", v, v >= bound if kind == "min" else v <= bound))
    return out


def milestone(seed=sp.SEED):
    warnings.simplefilter("ignore")
    world = sp.World()
    built, manifest = refresh(seed, world=world)
    SHOTS.mkdir(parents=True, exist_ok=True)
    REVIEWS.mkdir(parents=True, exist_ok=True)
    n = manifest["bank"]["entries"]
    lines = [f"# Shape report at bank size {n}", "",
             f"Bank `{manifest['bank']['file']}` sha256 `{manifest['bank']['sha256']}`, seed {seed}, basemap `{manifest['basemap']}`, "
             f"{sh.granularity(world.bm)} placed domains, blur sigma {sh.blur_sigma(sh.granularity(world.bm)):.4f} (unit-disc coordinates).", ""]
    for pid in sp.PATHS:
        grid, st = measure(pid, built[pid], world)
        sh.to_png(grid, SHOTS / f"{pid}.png")
        lines += [f"## {pid} ({sp.PATHS[pid]['kind']})", f"Expected: {sp.PATHS[pid]['pattern']}", "",
                  f"Measured: target sector share {st['target_share']:.2f}, radial centroid {st['radial_centroid']:.2f}, effective sectors "
                  f"{st['effective_sectors']:.1f}, time-radius correlation {st['progression']:.2f}."]
        for stat, bound, v, ok in check(pid, st):
            lines.append(f"- {'holds' if ok else 'FAILS'}: {stat} {bound} (measured {v:.2f})")
        if built[pid]["degraded"]:
            lines.append(f"- degraded: {built[pid]['degraded'][0]['reason']}")
        lines.append("")
    path = REVIEWS / f"shape_report_{n}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=sp.SEED)
    ap.add_argument("--milestone", action="store_true", help="refresh, render to data/tiles/shots/paths/ and write the shape report")
    a = ap.parse_args()
    if a.milestone:
        print(milestone(a.seed))
    else:
        warnings.simplefilter("ignore")
        _, m = refresh(a.seed)
        print(json.dumps({"bank": m["bank"], "paths": len(m["paths"])}))


if __name__ == "__main__":
    main()
