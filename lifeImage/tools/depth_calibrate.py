#!/usr/bin/env python3
"""Calibrate event depth (LI.82) and write the per-domain depth profiles.

Usage: python3 tools/depth_calibrate.py [--no-eventgen] [--eventgen-people N] [--eventgen-seeds K] [--check] [--mapped [MIN_WEIGHT]]

Reads the event catalogues (`data/events/catalogue_v1.jsonl`, `catalogue_v1_heldout.jsonl`, `catalogue_v2_seeded_draft.jsonl`), takes role text of
wave-1 answers (`data/answers/wave1_blind_v7/`) as derived evidence, and adds a small deterministic eventgen sample (its kinds carry fine and
coarse domains) so fine domains are profiled where rows name them. Writes:
  data/events/depth_v1.jsonl           one line per catalogue event: id, depth, depth_basis, evidence (never edits the catalogues)
  data/events/depth_profiles_v1.json   per-domain profile (quantiles, r_min/r_max, shape) and the domains left without one
Prints the basis counts loudly (a default is a flag, not a measurement). Deterministic: the same inputs give the same files; `--check` exits 1 when
the files on disk differ from a fresh run.
"""
import argparse
import glob
import json
import sys
import warnings
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lifeimage import depth as D  # noqa: E402
from lifeimage.governed import governed  # noqa: E402

CATALOGUES = ("catalogue_v1.jsonl", "catalogue_v1_heldout.jsonl", "catalogue_v2_seeded_draft.jsonl")
SCHOOL = ("c.early_childhood_education", "c.school_education")
RESEARCH = ("c.science_research_work", "c.research_training", "c.life_sciences", "c.earth_sciences", "c.materials_science", "c.neuroscience",
            "c.computer_science", "c.medicine_science")


def load_roles():
    """{item id: role text} from the wave-1 answers (the role layer of each event), derived evidence only."""
    roles = {}
    for f in sorted(glob.glob(str(ROOT / "data/answers/wave1_blind_v7/*.part*.answers.jsonl"))):
        task_item = {}
        batch = f.replace(".answers.jsonl", ".jsonl")
        for line in open(batch, encoding="utf-8"):
            r = json.loads(line)
            if r.get("kind") == "task":
                task_item[r["task_id"]] = r["input"]["item"]["id"]
        for line in open(f, encoding="utf-8"):
            a = json.loads(line)
            iid = task_item.get(a["task_id"])
            if iid:
                roles[iid] = " ".join(str(e.get("layers", {}).get("role") or "") for e in a.get("events", [])).strip()
    return roles


def load_events():
    rows = []
    for name in CATALOGUES:
        rows += [json.loads(l) for l in open(ROOT / "data/events" / name, encoding="utf-8") if l.strip()]
    return rows


def calibrate(rows, roles):
    out = []
    for r in rows:
        d = D.event_depth(r["text"], extreme=r.get("extreme"), role_text=roles.get(r["id"], ""))
        out.append({"id": r["id"], "depth": d["depth"], "depth_basis": d["basis"], "evidence": [f"{k}:{n}={v}" for k, n, v in d["evidence"]]})
    return out


def eventgen_items(people, seeds):
    from lifeimage.eventgen import calibration as cal
    from lifeimage.eventgen import relational  # noqa: F401  (registers the event kinds)
    from lifeimage.eventgen.world import World
    table, rm = cal.load_table(), cal.load_regions()
    items = []
    for s in range(1, seeds + 1):
        with warnings.catch_warnings():   # the eventgen degradations are its own record (probe), not this tool's output
            warnings.simplefilter("ignore")
            w = World(table, ("KEN", "IND", "FRA"), people, seed=s, region_map=rm)
        for row in w.rows():
            items.append(([m["domain"] for m in row["memberships"]], row["depth"], row["depth_basis"]))
    return items


def median(xs):
    xs = sorted(xs)
    return D.quantile(xs, 50) if xs else None


def mapped_fine(min_weight):
    """{item id: sorted fine domain ids} the label map (`label_map_events_v1.jsonl`, `label_map.v1`) maps an item's events to, with domain weight above `min_weight`."""
    out = {}
    for line in open(ROOT / "data/refinement/label_map_events_v1.jsonl", encoding="utf-8"):
        r = json.loads(line)
        out.setdefault(r["item"], set()).update(d for d, w in r["domains"].items() if d.startswith("f.") and w > min_weight)
    return {k: sorted(v) for k, v in sorted(out.items())}


def run(eventgen=True, people=60, seeds=1, mapped_w=None):
    rows = load_events()
    cal_rows = calibrate(rows, load_roles())
    by_id = {c["id"]: c for c in cal_rows}
    extra = mapped_fine(mapped_w) if mapped_w is not None else {}
    items = [(sorted(set(r["field_hints"]) | set(extra.get(r["id"], ()))), by_id[r["id"]]["depth"], by_id[r["id"]]["depth_basis"]) for r in rows]
    n_cat = len(items)
    if eventgen:
        items += eventgen_items(people, seeds)
    profiles = D.build_profiles(items)
    coarse = [json.loads(l)["id"] for l in open(ROOT / "data/coarse/seed_v3.jsonl") if json.loads(l)["id"].startswith("c.")]
    seen = {x["domain"] for x in profiles["no_profile"]} | set(profiles["domains"])
    for c in coarse:
        if c not in seen:
            profiles["no_profile"].append({"domain": c, "n": 0, "n_default": 0, "reason": "no events name this domain"})
    profiles["no_profile"].sort(key=lambda x: x["domain"])
    basis = Counter(c["depth_basis"] for c in cal_rows)
    eg_basis = Counter(b for _, _, b in items[n_cat:])
    pooled = lambda ids: [d for doms, d, b in items[:n_cat] if b != "default" and set(doms) & set(ids)]   # noqa: E731
    meta = {
        "version": 2 if mapped_w is not None else 1, **({"mapped_min_weight": mapped_w} if mapped_w is not None else {}), "events": len(cal_rows), "basis_counts": dict(sorted(basis.items())), "eventgen_rows": len(items) - n_cat,
        "eventgen_basis_counts": dict(sorted(eg_basis.items())),
        "median_depth_school_learning": median(pooled(SCHOOL)), "median_depth_research": median(pooled(RESEARCH)),
        "n_school_learning": len(pooled(SCHOOL)), "n_research": len(pooled(RESEARCH)),
        "domains_reaching_above_0.9": sorted({d for doms, x, b in items if b != "default" and x > 0.9 for d in doms}),
        "profiles": len(profiles["domains"]), "profiles_coarse": sum(d.startswith("c.") for d in profiles["domains"]),
        "profiles_fine": sum(d.startswith("f.") for d in profiles["domains"]),
        "shapes": dict(sorted(Counter(p["shape"] for p in profiles["domains"].values()).items())),
        "no_profile": len(profiles["no_profile"]),
    }
    return cal_rows, {**profiles, "meta": meta}


def dumps_rows(rows):
    return "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-eventgen", action="store_true")
    ap.add_argument("--eventgen-people", type=int, default=60)
    ap.add_argument("--eventgen-seeds", type=int, default=1)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--mapped", type=float, nargs="?", const=0.1, default=None, metavar="MIN_WEIGHT",
                    help="add the fine domains the label map assigns each item's events (weight above MIN_WEIGHT, default 0.1); writes depth_profiles_v2.json beside v1 and leaves v1 untouched")
    a = ap.parse_args()
    cal_rows, prof = run(not a.no_eventgen, a.eventgen_people, a.eventgen_seeds, a.mapped)
    side, pj = dumps_rows(cal_rows), json.dumps(prof, indent=1, sort_keys=True) + "\n"
    sp, pp = ROOT / "data/events/depth_v1.jsonl", ROOT / f"data/events/depth_profiles_v{2 if a.mapped is not None else 1}.json"
    if a.check:
        ok = sp.read_text() == side and pp.read_text() == pj
        print("depth files up to date" if ok else "depth files differ from a fresh run")
        return 0 if ok else 1
    if a.mapped is None:
        sp.write_text(side)
    pp.write_text(pj)
    m = prof["meta"]
    n = m["events"]
    print(f"DEPTH BASIS (catalogue, {n} events): " + ", ".join(f"{k} {v} ({100 * v / n:.1f}%)" for k, v in m["basis_counts"].items()))
    print(f"  default = governed {governed('depth.default')}, flagged, excluded from profiles; eventgen rows {m['eventgen_rows']}: {m['eventgen_basis_counts']}")
    print(f"median depth: school learning {m['median_depth_school_learning']} (n {m['n_school_learning']}), research {m['median_depth_research']} (n {m['n_research']})")
    print(f"domains with an event above 0.9: {len(m['domains_reaching_above_0.9'])}")
    print(f"profiles: {m['profiles']} ({m['profiles_coarse']} coarse, {m['profiles_fine']} fine), shapes {m['shapes']}; no profile: {m['no_profile']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
