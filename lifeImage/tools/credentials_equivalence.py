"""Ingest an equivalence JSON (LI.107) into the credentials bank. Dry run by default; `--write` applies it.

    python3 tools/credentials_equivalence.py --equivalence data/library/credentials/equivalence_2026-12-06.json [--write]
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lifeimage import credentials as C  # noqa: E402
from lifeimage.credentials_equivalence import format_field_balance, format_table, ingest  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bank", default=str(ROOT / "data/library/credentials/credentials_v1.jsonl"))
    ap.add_argument("--equivalence", required=True)
    ap.add_argument("--write", action="store_true", help="apply the changes (default is a dry run)")
    a = ap.parse_args(argv)
    records = C.load_bank(a.bank)
    entries = json.loads(Path(a.equivalence).read_text(encoding="utf-8"))
    out, rows = ingest(records, entries)
    C.validate_bank(out)
    print(format_table(rows))
    counts = {k: sum(r["action"] == k for r in rows) for k in ("created", "updated", "skipped", "rejected")}
    print("\n" + format_field_balance(out))
    missing = sum(bool(r.get("missing_age_source")) for r in rows)
    warns = sum(len(r["warnings"]) for r in rows)
    if missing:
        print(f"\nWARNING: {missing} World entries lack age_source (accepted, flagged; LI.116 backfill pending)")
    print(f"\n{counts}, {warns} warnings, {missing} World entries without age_source  ({'written' if a.write else 'dry run, nothing written; pass --write to apply'})")
    if a.write:
        with open(a.bank, "w", encoding="utf-8") as f:
            for r in out:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
