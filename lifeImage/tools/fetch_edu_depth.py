#!/usr/bin/env python3
"""Fetch the sourced figures behind education depth (P.LI140.9) and cache them beside their provenance (LI.64: url, retrieval date, table, dimensions; the response unchanged).

  python3 tools/fetch_edu_depth.py            fetch everything below (idempotent: rewrites the files with a new retrieval date)

Files under data/library/sources/ (each `{url, retrieved, table, dimensions, data}`):
  edu_enrt03_by_level.json      Eurostat educ_uoe_enrt03, students enrolled in tertiary education, EU-27, 2024, all fields, by ISCED 2011 level ED5, ED6, ED7, ED8 (unit NR, sex total)
  edu_grad02_by_level.json      Eurostat educ_uoe_grad02, graduates, same cut
  edu_enrt03_countries.json     the same table for the field total, every reporting country (the back-test of the doctoral derivation: `lifeimage/sf_edu.py`)
  edu_grad02_countries.json     likewise for graduates
  ects_levels.json              the European Commission's ECTS page: its paragraph on the credits of each cycle, verbatim, with a hash of the page text (the standard for programme durations: 60 credits a year)
  uis_theoretical_duration.json UNESCO UIS theoretical duration (years) of early childhood, primary, lower and upper secondary and post-secondary non-tertiary education, national values, 2020 to 2024
  aes_instruction_hours.json    Eurostat trng_aes_151, average instruction hours spent on education and training (adult education survey), EU-27, by age and kind of learning

Never invents a figure: a file holds what the API or page returned. A fetch that fails leaves the old file and the events that need it stay held (`lifeimage/sf_edu.py` says so loudly)."""
import hashlib
import html
import json
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "library" / "sources"
ESTAT = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
ECTS_URL = "https://education.ec.europa.eu/education-levels/higher-education/inclusive-and-connected-higher-education/european-credit-transfer-and-accumulation-system"
UIS = "https://api.uis.unesco.org/api/public/"
UIS_INDICATORS = {"ED0": "999974", "ED1": "299932", "ED2": "999976", "ED3": "999978", "ED4": "999988"}  # indicator codes from the UIS definitions list, by name, 2026-12-13
LEVELS = "&isced11=ED5&isced11=ED6&isced11=ED7&isced11=ED8"


def get(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": "lifeimage-edu-depth-fetch/1.0"})
    with urllib.request.urlopen(req, timeout=180) as r:
        raw = r.read()
    return raw if binary else json.loads(raw.decode("utf-8"))


def save(name, url, table, dims, data, **extra):
    doc = {"url": url, "retrieved": date.today().isoformat(), "table": table, "dimensions": dims, "data": data, **extra}
    (OUT / name).write_text(json.dumps(doc, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    print(name, table, len(json.dumps(data)), "bytes")


def eurostat():
    for ds, stem in (("educ_uoe_enrt03", "enrt03"), ("educ_uoe_grad02", "grad02")):
        u = f"{ESTAT}{ds}?format=JSON&lang=EN&geo=EU27_2020&sex=T&unit=NR&time=2024{LEVELS}"
        save(f"edu_{stem}_by_level.json", u, ds, "geo EU27_2020; sex T; unit NR; time 2024; isced11 ED5,ED6,ED7,ED8; every iscedf13", get(u))
        u = f"{ESTAT}{ds}?format=JSON&lang=EN&sex=T&unit=NR&time=2024&iscedf13=TOTAL{LEVELS}"
        save(f"edu_{stem}_countries.json", u, ds, "every geo; sex T; unit NR; time 2024; isced11 ED5,ED6,ED7,ED8; iscedf13 TOTAL", get(u))


def ects():
    raw = get(ECTS_URL, binary=True).decode("utf-8", "replace")
    text = re.sub(r"<script.*?</script>|<style.*?</style>", "", raw, flags=re.S)
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text)))
    i, j = text.find("How does it work?"), text.find("ECTS is applied")
    if i < 0 or j < i:
        raise SystemExit("ECTS page: the paragraph on credits was not found; nothing cached")
    para = text[i:j].strip()
    save("ects_levels.json", ECTS_URL, "ECTS credits of each cycle (European Commission, education.ec.europa.eu)", "the page's paragraph between 'How does it work?' and 'ECTS is applied'", {"paragraph": para},
         page_text_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest())


def uis():
    out = {}
    for level, ind in UIS_INDICATORS.items():
        out[level] = get(f"{UIS}data/indicators?indicator={ind}&start=2020&end=2024")["records"]
    geo = get(f"{UIS}definitions/geounits")
    save("uis_theoretical_duration.json", f"{UIS}data/indicators?indicator=<code>&start=2020&end=2024", "UNESCO UIS theoretical duration of education (years) by level",
         "indicators " + ", ".join(f"{l}={i}" for l, i in UIS_INDICATORS.items()) + "; national values 2020 to 2024", out, geounits={g["id"]: g["name"] for g in geo if g.get("type") == "NATIONAL"})


def aes():
    u = f"{ESTAT}trng_aes_151?format=JSON&lang=EN&geo=EU27_2020&sex=T"
    save("aes_instruction_hours.json", u, "trng_aes_151", "geo EU27_2020; sex T; unit HR; all ages, kinds of learning (FE formal, NFE non-formal) and rounds", get(u))


def main():
    for f in (eurostat, ects, uis, aes):
        try:
            f()
        except Exception as e:  # noqa: BLE001  (a failed source stays as it was; the events that need it stay held, loudly)
            print(f"FAILED {f.__name__}: {e}", file=sys.stderr)


if __name__ == "__main__":
    main()
