#!/usr/bin/env python3
"""Cache the official Eurostat tables of the source-first plan (LI.137, LI.64), the way `tools/fetch_candidate_tables.py` does.

  python3 tools/fetch_source_tables.py [name ...]      fetch every plan table (or the named cache files) into data/library/sources/registry/<cache>.json

Each file keeps {url, retrieved, data}: the request URL, the retrieval date and the API response, unchanged (JSON-stat). The URL filters (`fixed` in the plan) only choose which part of the cube is
requested, so a figure computed from the file is the table's own cell. A filter on a dimension the table does not have is dropped (the API answers 400 naming it) and the URL kept is the one that
worked. A table that fails is reported and stays unsourced with that reason; nothing is filled in from elsewhere. Write nothing from memory: the plan holds no rate, url or quote.
"""
import datetime
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "data" / "library" / "sources" / "source_first_plan.json"
OUT = ROOT / "data" / "library" / "sources" / "registry"
BASE = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"


def _get(table, fixed):
    fixed = dict(fixed)
    for _ in range(8):
        url = f"{BASE}{table}?format=JSON&lang=EN&" + "&".join(f"{k}={v}" for k, v in sorted(fixed.items()))
        try:
            with urllib.request.urlopen(url, timeout=180) as r:
                return url, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            bad = [k for k in fixed if k.upper() in body.upper() or k in body]
            if e.code == 400 and bad:
                for k in bad:
                    fixed.pop(k)
                continue
            raise RuntimeError(f"HTTP {e.code}: {body[:200]}")
    raise RuntimeError("too many dropped filters")


def main(argv=None):
    names = set((argv if argv is not None else sys.argv[1:]))
    today = datetime.date.today().isoformat()
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    seen, failed = set(), []
    for t in plan["tables"]:
        if t["cache"] in seen or t.get("cached") or (names and t["cache"] not in names):
            continue
        seen.add(t["cache"])
        try:
            url, data = _get(t["table"], t["fixed"])
            if "id" not in data or not data.get("value"):
                raise RuntimeError(f"no cube or no values: {str(data)[:150]}")
            (OUT / f"{t['cache']}.json").write_text(json.dumps({"url": url, "retrieved": today, "data": data}, ensure_ascii=False, sort_keys=True), encoding="utf-8")
            print("ok", t["cache"], len(data["value"]), "values")
        except Exception as e:  # recorded, never papered over
            failed.append((t["cache"], str(e)))
            print("FAILED", t["cache"], e, file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
