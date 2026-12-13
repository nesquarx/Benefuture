"""Fetch and cache global official statistical indicators (WHO GHO & World Bank API v2)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import global_sources as gs


def main() -> int:
    ap = argparse.ArgumentParser(description="Fetch WHO GHO & World Bank v2 sources and rebuild global_source_specs.jsonl")
    ap.add_argument("--rebuild-only", action="store_true", help="Skip HTTP fetches; rebuild specs from cached files")
    ap.add_argument("--timeout", type=float, default=25.0)
    ap.add_argument("--retries", type=int, default=3)
    args = ap.parse_args()

    fetch_res: dict = {"cached": [], "failures": []}
    if not args.rebuild_only:
        fetch_res = gs.fetch_all(timeout=args.timeout, retries=args.retries)

    specs = gs.build_global_specs()
    out_path = gs.write_global_specs(specs)
    summary = {
        "cached_files": len(fetch_res["cached"]),
        "failures": len(fetch_res["failures"]),
        "failure_details": fetch_res["failures"],
        "specs_written": len(specs),
        "specs_path": str(out_path),
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
