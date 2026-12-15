#!/usr/bin/env python3
"""Host-Terminal official statistics fetcher for APIs blocked by the sandbox proxy.

Uses Python 3 stdlib only so it runs directly in any macOS Terminal session:
  python3 tools/fetch_host_sources.py [--sources dhs,unicef,uis,ilostat,bls_census,...] [--dry-run]

Saves verbatim responses under `data/library/sources/host/<source>/<id>.*`
with URL + retrieval timestamp metadata and writes `fetch_summary.json` (LI.64, LI.137).
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import shutil
import ssl
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "data" / "library" / "sources" / "host"
USER_AGENT = "LifeImage-HostFetch/1.0 (+mailto:lifeimage@benefuture.org)"

DHS_COUNTRIES = "IA,NG,ET,KE,BD,ID,PH,PK,EG,ZA,TZ,GH,UG"
DHS_INDICATORS = (
    "FE_FRTR_W_TFR",
    "RH_DELA_C_SKP",
    "CH_VACS_C_DP3",
    "CH_VACS_C_MSL",
    "ED_LITR_W_LIT",
    "ED_EDUC_W_HIG",
    "HC_ELEC_H_ELC",
    "HC_COOK_H_CLN",
    "WS_SRCE_H_IMP",
    "CN_NUTS_C_HA2",
)
UNICEF_GEO = "IND+CHN+JPN+IDN+NGA+ETH+BGD+PAK+PHL+VNM+BRA+MEX+EGY+KEN+ZAF"


def build_targets() -> list[dict[str, str]]:
    """Return all curated host-fetch targets grouped by source adapter."""
    t: list[dict[str, str]] = []

    # 1. DHS Program v8 API (India NFHS + Africa/South/SE Asia household surveys)
    t.append({"source": "dhs", "id": "indicators_catalog", "fmt": "json",
              "url": "https://api.dhsprogram.com/rest/dhs/v8/indicators?f=json&perpage=500"})
    t.append({"source": "dhs", "id": "countries_catalog", "fmt": "json",
              "url": "https://api.dhsprogram.com/rest/dhs/v8/countries?f=json&perpage=200"})
    for ind in DHS_INDICATORS:
        t.append({
            "source": "dhs",
            "id": f"data_{ind}",
            "fmt": "json",
            "url": f"https://api.dhsprogram.com/rest/dhs/v8/data?countryIds={DHS_COUNTRIES}&indicatorIds={ind}&f=json&perpage=500",
        })

    # 2. UNICEF SDMX Dataflows (Global / Non-Western child health, WASH, schooling)
    for flow, fid in (
        ("UNICEF,IMMUNISATION,1.0", "unicef_immunisation"),
        ("UNICEF,EDUCATION,1.0", "unicef_education"),
        ("UNICEF,WASH_HOUSEHOLDS,1.0", "unicef_wash_households"),
    ):
        t.append({
            "source": "unicef",
            "id": fid,
            "fmt": "csv",
            "url": f"https://sdmx.data.unicef.org/ws/public/sdmxapi/rest/data/{flow}/{UNICEF_GEO}..?startPeriod=2018&format=csv",
        })

    # 3. UNESCO UIS (Official ISCED durations, attainment, R&D & culture)
    t.append({"source": "uis", "id": "indicators_catalog", "fmt": "json",
              "url": "https://api.uis.unesco.org/api/public/indicators"})
    t.append({"source": "uis", "id": "geounits_catalog", "fmt": "json",
              "url": "https://api.uis.unesco.org/api/public/geo-units"})

    # 4. UN Population Portal (Official population age structures & indicators)
    t.append({"source": "unpop", "id": "indicators_catalog", "fmt": "json",
              "url": "https://population.un.org/dataportalapi/api/v1/indicators?format=json&pageSize=200"})
    t.append({"source": "unpop", "id": "locations_catalog", "fmt": "json",
              "url": "https://population.un.org/dataportalapi/api/v1/locations?format=json&pageSize=300"})

    # 5. ILOSTAT (ISCO-08 occupations, working hours, informal employment)
    for code in ("EMP_TEMP_SEX_OCU_NB_A", "HOW_TEMP_SEX_ECO_NB_A", "EMP_NIFL_SEX_RT_A"):
        t.append({
            "source": "ilostat",
            "id": code.lower(),
            "fmt": "csv",
            "url": f"https://rplumber.ilo.org/data/indicator/?id={code}&timefrom=2021&format=.csv",
        })

    # 6. FAOSTAT (Global agricultural domains)
    t.append({"source": "faostat", "id": "domains", "fmt": "json",
              "url": "https://fenixservices.fao.org/faostat/api/v1/en/definitions/domain"})

    # 7. OECD SDMX (Education at a Glance, PIAAC, time use, labor)
    t.append({"source": "oecd", "id": "dataflows_catalog", "fmt": "xml",
              "url": "https://sdmx.oecd.org/public/rest/dataflow/OECD/all/latest"})

    # 8. US BLS ATUS & US Census ACS 1-year
    for fn in ("atus.t01.htm", "atus.t02.htm"):
        t.append({"source": "bls_census", "id": fn.replace(".", "_"), "fmt": "html",
                  "url": f"https://www.bls.gov/news.release/{fn}"})
    t.append({
        "source": "bls_census",
        "id": "census_acs1_2023_us_totals",
        "fmt": "json",
        "url": "https://api.census.gov/data/2023/acs/acs1?get=NAME,B01003_001E,B15003_001E,B15003_022E,B15003_023E,B15003_025E&for=us:1",
    })

    # 9. CDC Open Data
    t.append({"source": "cdc", "id": "leading_causes_sample", "fmt": "json",
              "url": "https://data.cdc.gov/resource/bi63-dtpu.json?$limit=200"})

    # 10. OpenAlex & Crossref (Publication/academic counts)
    t.append({"source": "science", "id": "openalex_by_country", "fmt": "json",
              "url": "https://api.openalex.org/works?group_by=authorships.countries&per-page=200"})
    t.append({"source": "science", "id": "crossref_works_facets", "fmt": "json",
              "url": "https://api.crossref.org/works?rows=0&facet=published:*&mailto=lifeimage@benefuture.org"})

    return t


def filter_targets(targets: list[dict[str, str]], sources_arg: str) -> list[dict[str, str]]:
    if not sources_arg or sources_arg.strip().lower() == "all":
        return targets
    wanted = {s.strip().lower() for s in sources_arg.split(",") if s.strip()}
    known = {x["source"] for x in targets}
    unknown = sorted(wanted - known)
    if unknown:
        raise ValueError(f"unknown source group(s): {unknown}; valid: {sorted(known)}")
    return [x for x in targets if x["source"] in wanted]


def _default_ssl_context() -> ssl.SSLContext:
    """Use macOS System Keychain via `truststore` when available, else stdlib default."""
    try:
        import truststore  # type: ignore[import-not-found]
        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except Exception:
        return ssl.create_default_context()


def _curl_get_bytes(url: str, *, timeout: float = 30.0) -> bytes:
    """Fetch HTTPS payload with `/usr/bin/curl` (uses macOS System Keychain roots cleanly)."""
    curl = shutil.which("curl")
    if not curl:
        raise OSError("curl not found")
    try:
        proc = subprocess.run(
            [
                curl,
                "-fsSL",
                "--max-time",
                str(max(1, int(timeout))),
                "-H",
                f"User-Agent: {USER_AGENT}",
                url,
            ],
            capture_output=True,
            check=True,
        )
        return proc.stdout
    except subprocess.CalledProcessError as exc:
        msg = exc.stderr.decode("utf-8", "replace").strip() if exc.stderr else str(exc)
        raise urllib.error.URLError(msg) from exc


def fetch_one(
    target: dict[str, str],
    out_dir: Path,
    *,
    timeout: float = 30.0,
    retries: int = 3,
    opener: Any = None,
) -> dict[str, Any]:
    """Fetch one target URL and persist its verbatim payload + provenance metadata."""
    today = datetime.now(timezone.utc).date().isoformat()
    src_dir = Path(out_dir) / target["source"]
    src_dir.mkdir(parents=True, exist_ok=True)
    last_err: str = ""
    for attempt in range(retries):
        try:
            req = urllib.request.Request(target["url"], headers={"User-Agent": USER_AGENT})
            if opener is not None:
                with opener(req, timeout=timeout) as resp:
                    status = getattr(resp, "status", 200)
                    ctype = resp.headers.get("Content-Type", "") if getattr(resp, "headers", None) else ""
                    raw_bytes = resp.read()
            else:
                try:
                    with urllib.request.urlopen(req, timeout=timeout, context=_default_ssl_context()) as resp:
                        status = getattr(resp, "status", 200)
                        ctype = resp.headers.get("Content-Type", "") if getattr(resp, "headers", None) else ""
                        raw_bytes = resp.read()
                except urllib.error.URLError as exc:
                    if not isinstance(getattr(exc, "reason", None), ssl.SSLError):
                        raise
                    raw_bytes = _curl_get_bytes(target["url"], timeout=timeout)
                    status = 200
                    ctype = ""
                except ssl.SSLError:
                    raw_bytes = _curl_get_bytes(target["url"], timeout=timeout)
                    status = 200
                    ctype = ""
            text = raw_bytes.decode("utf-8", errors="replace")
            if target["fmt"] == "json":
                payload = json.loads(text)
                out_file = src_dir / f"{target['id']}.json"
                wrapped = {
                    "source": target["source"],
                    "id": target["id"],
                    "url": target["url"],
                    "retrieved": today,
                    "status": status,
                    "content_type": ctype,
                    "data": payload,
                }
                out_file.write_text(json.dumps(wrapped, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            else:
                ext = target["fmt"]
                out_file = src_dir / f"{target['id']}.{ext}"
                out_file.write_text(text, encoding="utf-8")
                meta_file = src_dir / f"{target['id']}.meta.json"
                meta_file.write_text(
                    json.dumps(
                        {
                            "source": target["source"],
                            "id": target["id"],
                            "url": target["url"],
                            "retrieved": today,
                            "status": status,
                            "content_type": ctype,
                            "bytes": len(raw_bytes),
                            "file": out_file.name,
                        },
                        ensure_ascii=False,
                        indent=2,
                    ) + "\n",
                    encoding="utf-8",
                )
            return {
                "source": target["source"],
                "id": target["id"],
                "url": target["url"],
                "status": "ok",
                "http_status": status,
                "bytes": len(raw_bytes),
                "path": str(out_file),
            }
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError, ValueError) as exc:
            last_err = str(exc)
            if attempt + 1 < retries:
                time.sleep(1.0 * (attempt + 1))

    return {
        "source": target["source"],
        "id": target["id"],
        "url": target["url"],
        "status": "failed",
        "error": last_err,
    }


def run_fetch(
    *,
    out_dir: Path = DEFAULT_OUT,
    sources: str = "all",
    timeout: float = 30.0,
    retries: int = 3,
    workers: int = 4,
    dry_run: bool = False,
    opener: Any = None,
) -> dict[str, Any]:
    targets = filter_targets(build_targets(), sources)
    if dry_run:
        return {
            "dry_run": True,
            "target_count": len(targets),
            "targets": targets,
        }
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, int(workers))) as ex:
        results = list(
            ex.map(
                lambda x: fetch_one(x, out_dir, timeout=timeout, retries=retries, opener=opener),
                targets,
            )
        )
    ok = [r for r in results if r["status"] == "ok"]
    failed = [r for r in results if r["status"] != "ok"]
    summary = {
        "retrieved": datetime.now(timezone.utc).date().isoformat(),
        "out_dir": str(out_dir),
        "total_targets": len(targets),
        "succeeded": len(ok),
        "failed": len(failed),
        "results": results,
    }
    (out_dir / "fetch_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Fetch official datasets directly from host macOS Terminal.")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="Output directory under data/library/sources/host")
    ap.add_argument("--sources", default="all", help="Comma-separated source groups (dhs,unicef,uis,unpop,ilostat,faostat,oecd,bls_census,cdc,science) or 'all'")
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--retries", type=int, default=3)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--dry-run", action="store_true", help="Print planned targets and exit without network requests")
    args = ap.parse_args(argv)

    summary = run_fetch(
        out_dir=Path(args.out),
        sources=args.sources,
        timeout=args.timeout,
        retries=args.retries,
        workers=args.workers,
        dry_run=args.dry_run,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
