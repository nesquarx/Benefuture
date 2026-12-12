#!/usr/bin/env python3
"""Cache the official Eurostat tables the stage-7 candidate rarities are computed from (LI.137, LI.64).

  python3 tools/fetch_candidate_tables.py            fetch every table below into data/library/sources/registry/<name>.json

Each file keeps {url, retrieved, data}: the request URL, the retrieval date and the API response, unchanged (JSON-stat), the way `hetus_tus_00age_ptp_rt.json` is kept. Nothing is
filtered after the fact, so a figure computed from the file is the table's own cell. The filters in the URLs only choose which part of the cube is requested.
"""
import datetime
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "library" / "sources" / "registry"
BASE = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
EU27 = "AT BE BG CY CZ DE DK EE ES FI FR EL HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK".split()
TABLES = {
    "demo_pjangroup": "demo_pjangroup?format=JSON&lang=EN&geo=EU27_2020",
    "demo_pjangroup_countries_2022": "demo_pjangroup?format=JSON&lang=EN&age=TOTAL&sex=T&time=2022&" + "&".join(f"geo={g}" for g in EU27),
    "hlth_ehis_pa1e": "hlth_ehis_pa1e?format=JSON&lang=EN&geo=EU27_2020&isced11=TOTAL&sex=T",
    "hlth_ehis_pa8e": "hlth_ehis_pa8e?format=JSON&lang=EN&geo=EU27_2020&isced11=TOTAL&time=2019",
    "hlth_ehis_cd1e": "hlth_ehis_cd1e?format=JSON&lang=EN&geo=EU27_2020&isced11=TOTAL&unit=PC&time=2019",
    "hlth_ehis_mh1e": "hlth_ehis_mh1e?format=JSON&lang=EN&geo=EU27_2020&isced11=TOTAL&sex=T",
    "hlth_ehis_ic1e": "hlth_ehis_ic1e?format=JSON&lang=EN&geo=EU27_2020&isced11=TOTAL&sex=T",
    "educ_uoe_grad02": "educ_uoe_grad02?format=JSON&lang=EN&geo=EU27_2020&isced11=ED8&sex=T",
    "crim_pris_cap": "crim_pris_cap?format=JSON&lang=EN&indic_cr=PRIS_ACT_CAP&unit=NR&time=2022",
}


def fetch(name, query, today):
    url = BASE + query
    with urllib.request.urlopen(url, timeout=120) as r:
        data = json.loads(r.read().decode("utf-8"))
    if "id" not in data:
        raise SystemExit(f"{name}: no cube in the response: {str(data)[:200]}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps({"url": url, "retrieved": today, "data": data}, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def main(argv=None):
    today = datetime.date.today().isoformat()
    for name, q in TABLES.items():
        try:
            fetch(name, q, today)
            print("ok", name)
        except Exception as e:  # recorded, never papered over: the event stays unsourced with this reason
            print("FAILED", name, e, file=sys.stderr)


if __name__ == "__main__":
    main()
