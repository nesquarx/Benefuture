"""Fetch Eurostat's HETUS participation rates (dataset tus_00age: share of people doing an activity on an average diary day, by age group, country, 2000 and
2010 rounds) for the prevalence baselines (LI.101), and store the raw table beside its URL and retrieval date.

  python3 tools/fetch_hetus.py            writes data/library/sources/hetus_tus_00age_ptp_rt.json
  python3 tools/fetch_hetus.py --time     writes data/library/sources/hetus_tus_00age_ptp_time.json: the same cube's participation time (unit PTP_TIME, hh:mm per diary day among those who did the
                                          activity), the sourced duration truth of the depth back-test (`lifeimage/sf_depth_calibration.py`)

Never invents a figure: the file holds what the API returned. The BLS American Time Use Survey tables were tried first and the host refused the request
(HTTP 403 `Access Denied`); that refusal is recorded in `data/library/sources/README.md`, not bypassed."""
import json
import sys
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "library" / "sources" / "hetus_tus_00age_ptp_rt.json"
URL = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/tus_00age?format=JSON&lang=en&unit=PTP_RT&sex=T"
OUT_TIME = ROOT / "data" / "library" / "sources" / "hetus_tus_00age_ptp_time.json"
URL_TIME = URL.replace("unit=PTP_RT", "unit=PTP_TIME")


def main():
    time = "--time" in sys.argv[1:]
    url, out = (URL_TIME, OUT_TIME) if time else (URL, OUT)
    req = urllib.request.Request(url, headers={"User-Agent": "lifeimage-prevalence-fetch/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read().decode("utf-8"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"url": url, "retrieved": date.today().isoformat(), "data": data}, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    print(out, data.get("updated"), len(data.get("value", {})), "values")


if __name__ == "__main__":
    sys.exit(main())
