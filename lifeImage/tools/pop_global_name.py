#!/usr/bin/env python3
"""Pop fresh non-repeating names and cities from the 600+ global name database."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import global_names as gn


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Pop global names/cities from the non-repeating Life Image name deck.")
    ap.add_argument("--count", type=int, default=1, help="Number of names to pop (default: 1).")
    ap.add_argument("--given-only", action="store_true", help="Print given name only instead of First Last.")
    ap.add_argument("--with-city", action="store_true", help="Print 'Name | City' instead of just Name.")
    ap.add_argument("--region", type=str, default=None, help="Filter to a specific macro-region.")
    ap.add_argument("--gender", type=str, choices=("f", "m", "u"), default=None, help="Filter by gender tag.")
    ap.add_argument("--json", action="store_true", help="Emit structured JSON output.")
    ap.add_argument("--stats", action="store_true", help="Print database and queue cursor stats without popping.")
    ap.add_argument("--state", type=Path, default=gn.DEFAULT_STATE_PATH, help="Queue state JSON path.")
    args = ap.parse_args(argv)

    if args.stats:
        info = gn.db_stats()
        sp = Path(args.state)
        if sp.exists():
            st = json.loads(sp.read_text(encoding="utf-8"))
            info["queue_round"] = st.get("round", 0)
            info["queue_remaining"] = st.get("remaining_count", len(st.get("remaining") or []))
            info["queue_popped_total"] = st.get("popped_total", 0)
        else:
            info["queue_round"] = 0
            info["queue_remaining"] = info["given_names"]
            info["queue_popped_total"] = 0
        print(json.dumps(info, indent=2, ensure_ascii=False))
        return 0

    picked = gn.pop_names(
        args.count,
        region=args.region,
        gender=args.gender,
        include_surname=not args.given_only,
        state_path=args.state,
    )
    if args.json:
        print(json.dumps(picked if len(picked) != 1 else picked[0], indent=2, ensure_ascii=False))
        return 0

    for item in picked:
        nm = item["given"] if args.given_only else item["full_name"]
        if args.with_city:
            print(f"{nm} | {item['city']}")
        else:
            print(nm)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
