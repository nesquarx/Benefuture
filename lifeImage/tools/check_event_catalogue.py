#!/usr/bin/env python3
"""Coverage check for the event statement catalogue (wave 1). Usage: python3 tools/check_event_catalogue.py [--report]

Requirements (task brief, LI.76/LI.77): six scale bands >= 150; >= 30 near-trivial and >= 30 rare-peak statements; every coarse field >= 4 hints and
every sector >= 40; harm share >= 15%; non-English share 3.5-7% across the six languages; every shape present; schema complete, ids unique and stable;
near-duplicates (SequenceMatcher ratio >= 0.9 on normalised text) under 2% of the union.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT))
BANDS = ["momentary", "minutes", "hours-day", "weeks-months", "years", "lifetime-generations"]
KEYS = {"id", "wave", "text", "scale_band", "span_band", "sector_hint", "field_hints", "harm", "source", "lang", "extreme", "shapes", "seed"}
OPTIONAL_KEYS = {"heldout_seed", "depth", "depth_basis"}   # depth: LI.82, optional and backwards compatible
SOURCES = {"eventgen", "authored", "seeded"}
LANGS = {"es", "hi", "sw", "ja", "ar", "pt"}
SHAPES = ["compound", "quantity", "repetition", "profile", "long-span"]


def load(name):
    p = ROOT / "data/events" / name
    return [json.loads(l) for l in open(p)]


def universe():
    fields, sectors = [], set()
    for l in open(ROOT / "data/coarse/seed_v3.jsonl"):
        r = json.loads(l)
        (fields if r["id"].startswith("c.") else []).append(r["id"])
        if r["id"].startswith("s."):
            sectors.add(r["id"])
    return fields, sectors


def coverage_problems(rows, strict_dev=False):
    fields, sectors = universe()
    p = []
    bands = Counter(r["scale_band"] for r in rows)
    for b in BANDS:
        if bands[b] < 150: p.append(f"band {b}: {bands[b]} < 150")
    if sum(r.get("extreme") == "trivial" for r in rows) < 30: p.append("trivial < 30")
    if sum(r.get("extreme") == "peak" for r in rows) < 30: p.append("peak < 30")
    fc = Counter(f for r in rows for f in r["field_hints"])
    for f in fields:
        if fc[f] < 4: p.append(f"field {f}: {fc[f]} < 4")
    sc = Counter(r["sector_hint"] for r in rows)
    for s in sectors:
        if sc[s] < 40: p.append(f"sector {s}: {sc[s]} < 40")
    if sum(r["harm"] for r in rows) < 0.15 * len(rows): p.append("harm share < 15%")
    sh = Counter(s for r in rows for s in r.get("shapes", []))
    for s in SHAPES:
        if sh[s] < 40: p.append(f"shape {s}: {sh[s]} < 40")
    return p


def schema_problems(rows):
    p = []
    ids = [r["id"] for r in rows]
    if len(set(ids)) != len(ids): p.append("duplicate ids")
    fields, sectors = universe()
    for r in rows:
        if set(r) - KEYS - OPTIONAL_KEYS or KEYS - set(r): p.append(f"keys {r['id']}")
        if ("depth" in r) != ("depth_basis" in r): p.append(f"depth pair {r['id']}")
        elif "depth" in r:
            from lifeimage.depth import check_fields
            try: check_fields(r)
            except ValueError as e: p.append(f"depth {r['id']}: {e}")
        if r["scale_band"] not in BANDS or r["span_band"] not in BANDS: p.append(f"band {r['id']}")
        if r["source"] not in SOURCES: p.append(f"source {r['id']}")
        if r["lang"] != "en" and r["lang"] not in LANGS: p.append(f"lang {r['id']}")
        if r["sector_hint"] not in sectors or not set(r["field_hints"]) <= set(fields) or not r["field_hints"]: p.append(f"hints {r['id']}")
        if not re.fullmatch(r"w\d+-[0-9a-f]{8}", r["id"]) or r["wave"] != int(r["id"][1:].split("-")[0]): p.append(f"id scheme {r['id']}")
        if r["source"] == "seeded" and not (r["seed"] and r["seed"].get("db") and r["seed"].get("record")): p.append(f"seed {r['id']}")
    return p


def dup_rate(rows):
    from build_event_catalogue import near_dups
    return len(near_dups(rows)) / len(rows)


def main():
    dev, held = load("catalogue_v1.jsonl"), load("catalogue_v1_heldout.jsonl")
    union = dev + held
    probs = coverage_problems(dev) + coverage_problems(union) + schema_problems(union)
    if len(set(r["id"] for r in dev) & set(r["id"] for r in held)): probs.append("dev and held-out overlap")
    langshare = sum(r["lang"] != "en" for r in union) / len(union)
    if not 0.035 <= langshare <= 0.07: probs.append(f"language share {langshare:.3f}")
    dr = dup_rate(union)
    if dr >= 0.02: probs.append(f"near-duplicate rate {dr:.4f}")
    if "--report" in sys.argv or probs:
        print("rows", len(union), "dev", len(dev), "held-out", len(held))
        for name, key in (("scale", "scale_band"), ("span", "span_band"), ("sector", "sector_hint"), ("source", "source"), ("lang", "lang")):
            print(name, dict(sorted(Counter(r[key] for r in union).items())))
        fc = Counter(f for r in union for f in r["field_hints"])
        fields, _ = universe()
        print("field min", min(fc[f] for f in fields), "dev field min", min(Counter(f for r in dev for f in r["field_hints"])[f] for f in fields))
        print("harm share", round(sum(r["harm"] for r in union) / len(union), 3), "lang share", round(langshare, 3), "dup rate", round(dr, 4))
        print("extremes", Counter(r["extreme"] for r in union), "shapes", Counter(s for r in union for s in r["shapes"]))
    for q in probs[:40]: print("PROBLEM", q)
    return 1 if probs else 0


if __name__ == "__main__":
    sys.exit(main())
