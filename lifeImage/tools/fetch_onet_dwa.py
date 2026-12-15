#!/usr/bin/env python3
"""Fetch or import O*NET 31.0 Detailed Work Activities (CC BY 4.0) into data/fine/sources/onet_dwa.jsonl and update network.json."""
import argparse
import csv
import io
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lifeimage.fine import sources as S  # noqa: E402

ONET_DWA_URL = "https://www.onetcenter.org/dl_files/database/db_31_0_csv/gwas_to_iwas_to_dwas.csv"
OUT = ROOT / "data" / "fine" / "sources" / "onet_dwa.jsonl"
NET = ROOT / "data" / "fine" / "sources" / "network.json"


def parse_dwa_csv(text):
    """Deduplicated O*NET DWA rows {code, label, iwa_id, iwa_name, gwa_id, gwa_name, source}."""
    seen = set()
    rows = []
    for r in csv.DictReader(io.StringIO(text)):
        code = (r.get("DWA Element ID") or "").strip()
        label = (r.get("DWA Element Name") or "").strip().rstrip(".")
        if not code or not label or code in seen:
            continue
        seen.add(code)
        rows.append({
            "code": code,
            "label": label,
            "iwa_id": (r.get("IWA Element ID") or "").strip(),
            "iwa_name": (r.get("IWA Element Name") or "").strip().rstrip("."),
            "gwa_id": (r.get("GWA Element ID") or "").strip(),
            "gwa_name": (r.get("GWA Element Name") or "").strip(),
            "source": "onet_dwa",
        })
    return sorted(rows, key=lambda x: x["code"])


def fetch_csv_text(from_csv=None):
    if from_csv is not None:
        return Path(from_csv).read_text(encoding="utf-8-sig")
    try:
        return S.fetch_text(ONET_DWA_URL, retries=1).decode("utf-8-sig")
    except Exception:
        res = subprocess.run(["curl", "-fsSL", "--max-time", "30", ONET_DWA_URL], capture_output=True, check=True)
        return res.stdout.decode("utf-8-sig")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--from-csv", type=Path, default=None, help="Optional local CSV path")
    a = ap.parse_args(argv)
    net = json.loads(NET.read_text(encoding="utf-8")) if NET.exists() else {}
    try:
        text = fetch_csv_text(a.from_csv)
        rows = parse_dwa_csv(text)
        S.write_jsonl(rows, OUT)
        net["onet_dwa"] = {"status": "fetched", "url": ONET_DWA_URL, "release": "O*NET 31.0", "rows": len(rows)}
    except Exception as exc:
        net["onet_dwa"] = {"status": "blocked", "url": ONET_DWA_URL, "rows": 0, "detail": repr(exc)}
        raise
    finally:
        NET.write_text(json.dumps(net, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"onet_dwa: wrote {len(rows)} rows to {OUT}")


if __name__ == "__main__":
    main()
