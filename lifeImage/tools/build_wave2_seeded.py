#!/usr/bin/env python3
"""Build Wave-2 deterministic seeded draft rows (classes C1-C5, LI.77) into data/events/catalogue_v2_seeded_draft.jsonl."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lifeimage import wave2_templates as w2  # noqa: E402

OUT = ROOT / "data" / "events" / "catalogue_v2_seeded_draft.jsonl"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args(argv)
    rows = w2.generate_wave2_seeded()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text("".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    dbs = Counter(r["seed"]["db"] for r in rows)
    shapes = Counter(s for r in rows for s in r["shapes"])
    print(f"wrote {len(rows)} Wave-2 seeded rows to {a.out}")
    print("by db:", dict(sorted(dbs.items())))
    print("shapes:", dict(sorted(shapes.items())))
    print(f"near-dup rate: {w2.near_duplicate_rate(rows):.4f}")


if __name__ == "__main__":
    main()
