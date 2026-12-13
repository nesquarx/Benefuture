"""Fetch and cache global & non-Western official indicators (WHO GHO & World Bank API v2)."""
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
    ap = argparse.ArgumentParser(description="Fetch WHO GHO & World Bank v2 sources and rebuild specs + non-Western regional rates")
    ap.add_argument("--rebuild-only", action="store_true", help="Skip HTTP fetches; rebuild outputs from cached files")
    ap.add_argument("--timeout", type=float, default=25.0)
    ap.add_argument("--retries", type=int, default=3)
    args = ap.parse_args()

    global_res: dict = {"cached": [], "failures": []}
    regional_res: dict = {"cached": [], "failures": []}
    if not args.rebuild_only:
        global_res = gs.fetch_all(timeout=args.timeout, retries=args.retries)
        regional_res = gs.fetch_regional_all(timeout=args.timeout, retries=args.retries)

    specs = gs.build_global_specs()
    specs_path = gs.write_global_specs(specs)
    reg_summary = gs.build_non_western_summary()
    reg_path = gs.write_non_western_summary(reg_summary)

    all_failures = list(global_res["failures"]) + list(regional_res["failures"])
    summary = {
        "cached_global_files": len(global_res["cached"]),
        "cached_regional_files": len(regional_res["cached"]),
        "failures": len(all_failures),
        "failure_details": all_failures,
        "specs_written": len(specs),
        "specs_with_regional": sum(1 for s in specs if s.get("prevalence_by_region")),
        "specs_path": str(specs_path),
        "regional_indicators": reg_summary["indicator_count"],
        "covered_countries": len(reg_summary["countries_covered"]),
        "total_covered_population": reg_summary["total_covered_population"],
        "share_of_world_population": reg_summary["share_of_world_population"],
        "regional_rates_path": str(reg_path),
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
