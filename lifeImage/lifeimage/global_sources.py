"""Global official-statistics source adapters (WHO GHO & World Bank API v2).

Caches verbatim HTTP API responses under `data/library/sources/global/` with exact
URL, retrieval timestamp, and raw payload, logs any unreachable or empty targets in
`fetch_failures.json`, and builds `source_first`-compatible event specs in
`data/library/local_loop/global_source_specs.jsonl` (LI.64, LI.137, LI.141).
"""
from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import credentials as cr
from . import source_first as sf

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "library" / "sources" / "global"
FAILURES_PATH = RAW_DIR / "fetch_failures.json"
SPECS_PATH = ROOT / "data" / "library" / "local_loop" / "global_source_specs.jsonl"

USER_AGENT = "LifeImage/1.0 (+global-sources)"

# Denominator codes fetched alongside indicators so sub-population shares convert
# cleanly to total-population probabilities without synthetic estimates.
DENOM_INDICATORS: tuple[dict[str, str], ...] = (
    {"cache": "wb_SP_POP_TOTL", "adapter": "world_bank", "code": "SP.POP.TOTL", "geo": "WLD"},
    {"cache": "wb_SP_POP_0014_TO_ZS", "adapter": "world_bank", "code": "SP.POP.0014.TO.ZS", "geo": "WLD"},
    {"cache": "wb_SP_DYN_CBRT_IN", "adapter": "world_bank", "code": "SP.DYN.CBRT.IN", "geo": "WLD"},
    {"cache": "wb_SL_EMP_TOTL_SP_ZS", "adapter": "world_bank", "code": "SL.EMP.TOTL.SP.ZS", "geo": "WLD"},
    {"cache": "wb_SL_TLF_CACT_ZS", "adapter": "world_bank", "code": "SL.TLF.CACT.ZS", "geo": "WLD"},
)

CATALOG: tuple[dict[str, Any], ...] = (
    # ---- WHO Global Health Observatory (GHO OData API) ----
    {
        "id": "gsf.who_wsh_water",
        "adapter": "who_gho",
        "code": "WSH_WATER_SAFELY_MANAGED",
        "dim1": "RESIDENCEAREATYPE_TOTL",
        "field": "health",
        "value_kind": "pct_pop",
        "stock_or_flow": "stock",
        "fit": "direct",
        "confidence": 0.90,
        "ages": [24, 31, 38, 45, 52, 63],
        "class_label": "Population using safely managed drinking-water services (%)",
        "what": "person drinking safely managed water piped or protected at home",
    },
    {
        "id": "gsf.who_wsh_sanitation",
        "adapter": "who_gho",
        "code": "WSH_SANITATION_SAFELY_MANAGED",
        "dim1": "RESIDENCEAREATYPE_TOTL",
        "field": "health",
        "value_kind": "pct_pop",
        "stock_or_flow": "stock",
        "fit": "direct",
        "confidence": 0.90,
        "ages": [24, 31, 38, 45, 52, 63],
        "class_label": "Population using safely managed sanitation services (%)",
        "what": "person using a household toilet linked to safely managed sanitation",
    },
    {
        "id": "gsf.who_hwf_doctors",
        "adapter": "who_gho",
        "code": "HWF_0001",
        "dim1": None,
        "field": "health",
        "value_kind": "per_10k",
        "stock_or_flow": "stock",
        "fit": "direct",
        "confidence": 0.88,
        "ages": [32, 40, 48, 56],
        "class_label": "Medical doctors (per 10,000 population)",
        "what": "person working as a licensed medical doctor treating patients",
    },
    {
        "id": "gsf.who_hwf_nurses",
        "adapter": "who_gho",
        "code": "HWF_0006",
        "dim1": None,
        "field": "health",
        "value_kind": "per_10k",
        "stock_or_flow": "stock",
        "fit": "direct",
        "confidence": 0.88,
        "ages": [28, 36, 44, 54],
        "class_label": "Nursing and midwifery personnel (per 10,000 population)",
        "what": "person working as a registered nurse or midwife in healthcare",
    },
    {
        "id": "gsf.who_sdgsuicide",
        "adapter": "who_gho",
        "code": "SDGSUICIDE",
        "dim1": "SEX_BTSX",
        "field": "health",
        "value_kind": "per_100k",
        "stock_or_flow": "flow",
        "fit": "direct",
        "confidence": 0.85,
        "ages": [25, 35, 48, 60],
        "class_label": "Crude suicide mortality rate (per 100,000 population)",
        "what": "person dying by suicide within a calendar year",
    },
    {
        "id": "gsf.who_whs4_100",
        "adapter": "who_gho",
        "code": "WHS4_100",
        "dim1": None,
        "field": "health",
        "value_kind": "pct_infant_cohort",
        "stock_or_flow": "flow",
        "fit": "direct",
        "confidence": 0.88,
        "ages": [1],
        "class_label": "Diphtheria tetanus toxoid and pertussis (DTP3) immunization coverage among 1-year-olds (%)",
        "what": "infant completing a third DTP vaccination dose before age two",
    },
    {
        "id": "gsf.who_whs8_110",
        "adapter": "who_gho",
        "code": "WHS8_110",
        "dim1": None,
        "field": "health",
        "value_kind": "pct_infant_cohort",
        "stock_or_flow": "flow",
        "fit": "direct",
        "confidence": 0.88,
        "ages": [1],
        "class_label": "Measles-containing-vaccine first-dose (MCV1) immunization coverage among 1-year-olds (%)",
        "what": "infant receiving a first routine measles vaccine dose",
    },
    {
        "id": "gsf.who_ncd_bmi_30a",
        "adapter": "who_gho",
        "code": "NCD_BMI_30A",
        "dim1": "SEX_BTSX",
        "field": "health",
        "value_kind": "pct_adulthood_native",
        "cohort": "adulthood",
        "cohort_pop_label": "Global adults aged 18+ (age-standardized)",
        "stock_or_flow": "stock",
        "fit": "direct",
        "confidence": 0.88,
        "ages": [28, 36, 45, 55, 64],
        "class_label": "Obesity among adults aged 18+ (BMI >= 30 kg/m2, age-standardized %)",
        "what": "adult living with clinical obesity diagnosed by body mass index",
    },
    {
        "id": "gsf.who_ncd_pac",
        "adapter": "who_gho",
        "code": "NCD_PAC",
        "dim1": "SEX_BTSX",
        "field": "health",
        "value_kind": "pct_adulthood_native",
        "cohort": "adulthood",
        "cohort_pop_label": "Global adults aged 18+ (age-standardized)",
        "stock_or_flow": "stock",
        "fit": "direct",
        "confidence": 0.86,
        "ages": [26, 35, 46, 58, 67],
        "class_label": "Insufficient physical activity among adults aged 18+ (age-standardized %)",
        "what": "adult getting less than recommended weekly physical exercise",
    },
    {
        "id": "gsf.who_ncd_hyp_a",
        "adapter": "who_gho",
        "code": "NCD_HYP_PREVALENCE_A",
        "dim1": "SEX_BTSX",
        "field": "health",
        "value_kind": "pct_adulthood_native",
        "cohort": "adulthood",
        "cohort_pop_label": "Global adults aged 30-79 (age-standardized)",
        "stock_or_flow": "stock",
        "fit": "direct",
        "confidence": 0.86,
        "ages": [38, 48, 58, 68],
        "class_label": "Hypertension prevalence among adults aged 30-79 (age-standardized %)",
        "what": "adult managing high blood pressure diagnosed by screening",
    },
    # ---- World Bank Open Data API v2 (mirrors UNESCO UIS, ILOSTAT, ITU, Global Findex, WIPO, UNODC) ----
    {
        "id": "gsf.wb_it_net_user",
        "adapter": "world_bank",
        "code": "IT.NET.USER.ZS",
        "geo": "WLD",
        "field": "other",
        "fallback_domains": ["c.digital_tool_use", "c.subscriptions_telecom"],
        "value_kind": "pct_pop",
        "stock_or_flow": "stock",
        "fit": "direct",
        "confidence": 0.90,
        "ages": [18, 26, 35, 46, 60],
        "class_label": "Individuals using the Internet (% of population)",
        "what": "person going online from home, school, or mobile phone",
    },
    {
        "id": "gsf.wb_se_adt_litr",
        "adapter": "world_bank",
        "code": "SE.ADT.LITR.ZS",
        "geo": "WLD",
        "field": "education",
        "value_kind": "pct_15plus",
        "stock_or_flow": "stock",
        "fit": "direct",
        "confidence": 0.89,
        "ages": [22, 32, 44, 58, 70],
        "class_label": "Literacy rate, adult total (% of people ages 15 and above)",
        "what": "person aged 15 or older able to read and write everyday text",
    },
    {
        "id": "gsf.wb_fx_own_totl",
        "adapter": "world_bank",
        "code": "FX.OWN.TOTL.ZS",
        "geo": "WLD",
        "field": "policy",
        "value_kind": "pct_15plus",
        "stock_or_flow": "stock",
        "fit": "direct",
        "confidence": 0.88,
        "ages": [22, 32, 43, 55, 65],
        "class_label": "Account ownership at a financial institution or mobile-money provider (% ages 15+)",
        "what": "person holding an active bank or mobile-money account",
    },
    {
        "id": "gsf.wb_sl_tlf_cact",
        "adapter": "world_bank",
        "code": "SL.TLF.CACT.ZS",
        "geo": "WLD",
        "field": "other",
        "fallback_domains": ["c.employment_job"],
        "value_kind": "pct_15plus",
        "stock_or_flow": "stock",
        "fit": "direct",
        "confidence": 0.90,
        "ages": [24, 34, 45, 56],
        "class_label": "Labor force participation rate, total (% of total population ages 15+)",
        "what": "person working in a paid job or actively seeking employment",
    },
    {
        "id": "gsf.wb_sl_uem_totl",
        "adapter": "world_bank",
        "code": "SL.UEM.TOTL.ZS",
        "geo": "WLD",
        "field": "policy",
        "value_kind": "pct_labor_force",
        "stock_or_flow": "stock",
        "fit": "direct",
        "confidence": 0.88,
        "ages": [22, 30, 41, 53],
        "class_label": "Unemployment, total (% of total labor force)",
        "what": "worker searching for employment while currently out of a job",
    },
    {
        "id": "gsf.wb_sl_emp_self",
        "adapter": "world_bank",
        "code": "SL.EMP.SELF.ZS",
        "geo": "WLD",
        "field": "other",
        "fallback_domains": ["c.informal_gig", "c.employment_job"],
        "value_kind": "pct_employed",
        "stock_or_flow": "stock",
        "fit": "direct",
        "confidence": 0.88,
        "ages": [28, 38, 48, 58],
        "class_label": "Self-employed, total (% of total employment)",
        "what": "person working for themselves as an independent proprietor or freelancer",
    },
    {
        "id": "gsf.wb_sp_pop_scie_rd",
        "adapter": "world_bank",
        "code": "SP.POP.SCIE.RD.P6",
        "geo": "WLD",
        "field": "science",
        "value_kind": "per_million",
        "stock_or_flow": "stock",
        "fit": "direct",
        "confidence": 0.88,
        "ages": [29, 36, 44, 54],
        "class_label": "Researchers in R&D (per million people)",
        "what": "scientist or engineer conducting formal research and development",
    },
    {
        "id": "gsf.wb_ip_pat_resd",
        "adapter": "world_bank",
        "code": "IP.PAT.RESD",
        "geo": "WLD",
        "field": "science",
        "value_kind": "count_per_pop",
        "stock_or_flow": "flow",
        "fit": "direct",
        "confidence": 0.87,
        "ages": [31, 39, 47, 55],
        "class_label": "Patent applications, residents (annual global count)",
        "what": "inventor submitting a resident patent application in their home country",
    },
    {
        "id": "gsf.wb_sh_sta_brtc",
        "adapter": "world_bank",
        "code": "SH.STA.BRTC.ZS",
        "geo": "WLD",
        "field": "health",
        "value_kind": "pct_infant_cohort",
        "stock_or_flow": "flow",
        "fit": "direct",
        "confidence": 0.89,
        "ages": [24, 28, 32, 36],
        "class_label": "Births attended by skilled health staff (% of total births)",
        "what": "mother giving birth with a trained doctor, nurse, or midwife present",
    },
    {
        "id": "gsf.wb_vc_ihr_psrc",
        "adapter": "world_bank",
        "code": "VC.IHR.PSRC.P5",
        "geo": "WLD",
        "field": "policy",
        "value_kind": "per_100k",
        "stock_or_flow": "flow",
        "fit": "direct",
        "confidence": 0.88,
        "ages": [21, 29, 38, 49],
        "class_label": "Intentional homicides (per 100,000 people)",
        "what": "person killed in an intentional homicide within a calendar year",
    },
)


def who_data_url(code: str, spatial: str = "GLOBAL") -> str:
    flt = urllib.parse.quote(f"SpatialDim eq '{spatial}'")
    return f"https://ghoapi.azureedge.net/api/{code}?$filter={flt}&$orderby=TimeDim%20desc&$top=50"


def who_meta_url(code: str) -> str:
    flt = urllib.parse.quote(f"IndicatorCode eq '{code}'")
    return f"https://ghoapi.azureedge.net/api/Indicator?$filter={flt}"


def wb_data_url(code: str, geo: str = "WLD", per_page: int = 15) -> str:
    return f"https://api.worldbank.org/v2/country/{geo}/indicator/{code}?format=json&mrnev=10&per_page={per_page}"


def cache_name(adapter: str, code: str) -> str:
    slug = "".join(ch if ch.isalnum() else "_" for ch in code).strip("_")
    prefix = "who" if adapter == "who_gho" else "wb"
    return f"{prefix}_{slug}"


def fetch_json_with_retries(url: str, *, timeout: float = 25.0, retries: int = 3) -> dict[str, Any] | list[Any]:
    last_exc: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            last_exc = exc
            if attempt + 1 < retries:
                time.sleep(1.0 * (attempt + 1))
    raise RuntimeError(f"GET {url} failed after {retries} attempts: {last_exc}")


def fetch_all(raw_dir: Path = RAW_DIR, *, timeout: float = 25.0, retries: int = 3) -> dict[str, Any]:
    """Fetch and cache verbatim WHO GHO and World Bank JSON payloads to `raw_dir`."""
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    today = datetime.now(timezone.utc).date().isoformat()
    targets: list[dict[str, Any]] = []
    seen_cache: set[str] = set()
    for d in DENOM_INDICATORS:
        cn = d["cache"]
        if cn not in seen_cache:
            seen_cache.add(cn)
            targets.append({"cache": cn, "adapter": d["adapter"], "code": d["code"], "geo": d.get("geo", "WLD"), "dim1": None})
    for c in CATALOG:
        cn = cache_name(c["adapter"], c["code"])
        if cn not in seen_cache:
            seen_cache.add(cn)
            targets.append({"cache": cn, "adapter": c["adapter"], "code": c["code"], "geo": c.get("geo", "WLD"), "dim1": c.get("dim1")})

    cached_ok: list[str] = []
    failures: list[dict[str, str]] = []
    for t in targets:
        url = who_data_url(t["code"]) if t["adapter"] == "who_gho" else wb_data_url(t["code"], t["geo"])
        try:
            payload = fetch_json_with_retries(url, timeout=timeout, retries=retries)
            record: dict[str, Any] = {
                "adapter": t["adapter"],
                "code": t["code"],
                "url": url,
                "retrieved": today,
                "data": payload,
            }
            if t["adapter"] == "who_gho":
                m_url = who_meta_url(t["code"])
                record["meta_url"] = m_url
                try:
                    record["meta"] = fetch_json_with_retries(m_url, timeout=timeout, retries=retries)
                except Exception as exc:
                    record["meta"] = None
                    failures.append({"cache": t["cache"], "code": t["code"], "url": m_url, "error": str(exc)})
            (raw_dir / f"{t['cache']}.json").write_text(
                json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            cached_ok.append(t["cache"])
        except Exception as exc:
            failures.append({"cache": t["cache"], "code": t["code"], "url": url, "error": str(exc)})

    FAILURES_PATH.parent.mkdir(parents=True, exist_ok=True)
    if failures:
        (raw_dir / "fetch_failures.json").write_text(
            json.dumps({"retrieved": today, "failures": failures}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    elif (raw_dir / "fetch_failures.json").exists():
        (raw_dir / "fetch_failures.json").unlink()
    return {"cached": cached_ok, "failures": failures}


def load_cached(cache: str, raw_dir: Path = RAW_DIR) -> dict[str, Any]:
    path = Path(raw_dir) / f"{cache}.json"
    if not path.exists():
        raise FileNotFoundError(f"missing cached global source file: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def extract_latest_who(record: dict[str, Any], *, dim1: str | None = None, preferred_year: int | None = None) -> dict[str, Any]:
    """Extract the most recent numeric WHO GHO GLOBAL cell (matching `dim1` when given)."""
    rows = (record.get("data") or {}).get("value") or []
    filtered = [
        r for r in rows
        if r.get("NumericValue") is not None and (dim1 is None or r.get("Dim1") == dim1)
    ]
    if not filtered:
        raise ValueError(f"WHO {record.get('code')}: no non-null GLOBAL cell for dim1={dim1!r}")
    if preferred_year is not None:
        exact = [r for r in filtered if int(r.get("TimeDim") or 0) == preferred_year]
        if exact:
            filtered = exact
    filtered.sort(key=lambda r: int(r.get("TimeDim") or 0), reverse=True)
    top = filtered[0]
    meta_rows = ((record.get("meta") or {}).get("value") or []) if isinstance(record.get("meta"), dict) else []
    title = meta_rows[0]["IndicatorName"] if meta_rows and meta_rows[0].get("IndicatorName") else str(record.get("code"))
    return {
        "value": float(top["NumericValue"]),
        "year": int(top["TimeDim"]),
        "dim1": top.get("Dim1"),
        "title": title,
        "raw_row": top,
    }


def extract_latest_wb(record: dict[str, Any], *, preferred_year: int | None = None) -> dict[str, Any]:
    """Extract the most recent non-null World Bank WDI cell (preferring `preferred_year` if present)."""
    data = record.get("data")
    rows = data[1] if isinstance(data, list) and len(data) > 1 and isinstance(data[1], list) else []
    filtered = [r for r in rows if r.get("value") is not None and str(r.get("date") or "").isdigit()]
    if not filtered:
        raise ValueError(f"World Bank {record.get('code')}: no non-null observation found")
    if preferred_year is not None:
        exact = [r for r in filtered if int(r["date"]) == preferred_year]
        if exact:
            filtered = exact
    filtered.sort(key=lambda r: int(r["date"]), reverse=True)
    top = filtered[0]
    ind = top.get("indicator") or {}
    return {
        "value": float(top["value"]),
        "year": int(top["date"]),
        "title": ind.get("value") or str(record.get("code")),
        "geo": (top.get("countryiso3code") or (top.get("country") or {}).get("id") or "WLD"),
        "raw_row": top,
    }


def _wb_denom_cell(cache: str, year: int, raw_dir: Path) -> dict[str, Any]:
    rec = load_cached(cache, raw_dir=raw_dir)
    cell = extract_latest_wb(rec, preferred_year=year)
    cell["url"] = rec["url"]
    return cell


def compute_entry(entry: dict[str, Any], raw_dir: Path = RAW_DIR) -> dict[str, Any]:
    """Compute share, prevalence v3 dict, verbatim snippet, and locator from cached files."""
    cn = cache_name(entry["adapter"], entry["code"])
    rec = load_cached(cn, raw_dir=raw_dir)
    if entry["adapter"] == "who_gho":
        ext = extract_latest_who(rec, dim1=entry.get("dim1"))
        source_prefix = "WHO GHO"
        region = "Global"
    elif entry["adapter"] == "world_bank":
        ext = extract_latest_wb(rec)
        source_prefix = "World Bank WDI"
        region = "Global" if ext["geo"] == "WLD" else ext["geo"]
    else:
        raise ValueError(f"unknown adapter {entry['adapter']!r}")

    val = ext["value"]
    year = ext["year"]
    vk = entry["value_kind"]
    den_info: dict[str, Any] | None = None
    subpop_rate: float | None = None
    cohort = "all"

    if vk == "pct_pop":
        share = val / 100.0
        den_info = {
            "population": "Global total population",
            "share_of_population": 1.0,
            "source": f"{source_prefix} ({entry['code']}), {rec['url']}"[:300],
        }
        basis = f"{share * 100:.3f}% of global population; {source_prefix} {entry['code']} ({year})"
    elif vk == "per_1k":
        share = val / 1000.0
        den_info = {"population": "Global total population", "share_of_population": 1.0, "source": f"{source_prefix}, {rec['url']}"[:300]}
        basis = f"{share * 100:.4f}% of global population ({val:.3f} per 1,000); {source_prefix} {entry['code']} ({year})"
    elif vk == "per_10k":
        share = val / 10000.0
        den_info = {"population": "Global total population", "share_of_population": 1.0, "source": f"{source_prefix}, {rec['url']}"[:300]}
        basis = f"{share * 100:.4f}% of global population ({val:.3f} per 10,000); {source_prefix} {entry['code']} ({year})"
    elif vk == "per_100k":
        share = val / 100000.0
        den_info = {"population": "Global total population", "share_of_population": 1.0, "source": f"{source_prefix}, {rec['url']}"[:300]}
        basis = f"{share * 100:.5f}% of global population per year ({val:.3f} per 100,000); {source_prefix} {entry['code']} ({year})"
    elif vk == "per_million":
        share = val / 1_000_000.0
        den_info = {"population": "Global total population", "share_of_population": 1.0, "source": f"{source_prefix}, {rec['url']}"[:300]}
        basis = f"{share * 100:.5f}% of global population ({val:.2f} per million); {source_prefix} {entry['code']} ({year})"
    elif vk == "count_per_pop":
        pop = _wb_denom_cell("wb_SP_POP_TOTL", year, raw_dir)
        share = val / pop["value"]
        den_info = {
            "population": f"Global total population ({pop['year']}: {int(round(pop['value'])):,})",
            "share_of_population": 1.0,
            "source": f"World Bank SP.POP.TOTL, {pop['url']}"[:300],
        }
        basis = f"{share * 100:.5f}% of global population per year ({int(round(val)):,} of {int(round(pop['value'])):,}); {entry['code']} ({year})"
    elif vk == "pct_15plus":
        d0014 = _wb_denom_cell("wb_SP_POP_0014_TO_ZS", year, raw_dir)
        grp_share = (100.0 - d0014["value"]) / 100.0
        share = (val / 100.0) * grp_share
        subpop_rate = val / 100.0
        den_info = {
            "population": f"Global population aged 15+ ({d0014['year']}: {grp_share * 100:.2f}% of total)",
            "share_of_population": round(grp_share, 4),
            "source": f"World Bank SP.POP.0014.TO.ZS, {d0014['url']}"[:300],
        }
        basis = f"{share * 100:.3f}% of global population ({val:.2f}% of 15+ x {grp_share:.4f}); {entry['code']} ({year})"
    elif vk == "pct_labor_force":
        d0014 = _wb_denom_cell("wb_SP_POP_0014_TO_ZS", year, raw_dir)
        lf = _wb_denom_cell("wb_SL_TLF_CACT_ZS", year, raw_dir)
        grp_share = ((100.0 - d0014["value"]) / 100.0) * (lf["value"] / 100.0)
        share = (val / 100.0) * grp_share
        subpop_rate = val / 100.0
        den_info = {
            "population": f"Global labor force aged 15+ ({lf['year']}: {grp_share * 100:.2f}% of total population)",
            "share_of_population": round(grp_share, 4),
            "source": f"World Bank SL.TLF.CACT.ZS + SP.POP.0014.TO.ZS, {lf['url']}"[:300],
        }
        basis = f"{share * 100:.3f}% of global population ({val:.2f}% of labor force x {grp_share:.4f}); {entry['code']} ({year})"
    elif vk == "pct_employed":
        d0014 = _wb_denom_cell("wb_SP_POP_0014_TO_ZS", year, raw_dir)
        emp = _wb_denom_cell("wb_SL_EMP_TOTL_SP_ZS", year, raw_dir)
        grp_share = ((100.0 - d0014["value"]) / 100.0) * (emp["value"] / 100.0)
        share = (val / 100.0) * grp_share
        subpop_rate = val / 100.0
        den_info = {
            "population": f"Global employed population aged 15+ ({emp['year']}: {grp_share * 100:.2f}% of total population)",
            "share_of_population": round(grp_share, 4),
            "source": f"World Bank SL.EMP.TOTL.SP.ZS + SP.POP.0014.TO.ZS, {emp['url']}"[:300],
        }
        basis = f"{share * 100:.3f}% of global population ({val:.2f}% of employed x {grp_share:.4f}); {entry['code']} ({year})"
    elif vk == "pct_infant_cohort":
        cbr = _wb_denom_cell("wb_SP_DYN_CBRT_IN", year, raw_dir)
        grp_share = cbr["value"] / 1000.0
        share = (val / 100.0) * grp_share
        subpop_rate = val / 100.0
        den_info = {
            "population": f"Global annual birth / 1-year-old cohort ({cbr['year']}: {cbr['value']:.2f} births per 1,000 people)",
            "share_of_population": round(grp_share, 4),
            "source": f"World Bank SP.DYN.CBRT.IN, {cbr['url']}"[:300],
        }
        basis = f"{share * 100:.4f}% of global population per year ({val:.2f}% of birth cohort x {grp_share:.4f}); {entry['code']} ({year})"
    elif vk == "pct_adulthood_native":
        cohort = entry.get("cohort", "adulthood")
        share = val / 100.0
        den_info = {
            "population": entry.get("cohort_pop_label", "Global adults"),
            "share_of_population": 1.0,
            "source": f"{source_prefix} ({entry['code']}), {rec['url']}"[:300],
        }
        basis = f"{val:.2f}% within {entry.get('cohort_pop_label', 'global adults')} (cohort={cohort}); {entry['code']} ({year})"
    else:
        raise ValueError(f"unsupported value_kind {vk!r}")

    share = round(max(min(share, 1.0), 1e-8), 7)
    pv: dict[str, Any] = {
        "share_engaged": share,
        "share_pure": share,
        "basis": basis[:200],
        "cohort": cohort,
        "confidence": float(entry["confidence"]),
        "source": {
            "kind": "statistic",
            "name": f"{source_prefix} {entry['code']}: {ext['title']}"[:200],
            "url": rec["url"][:500],
            "year": year,
            "region": region,
        },
        "denominator": den_info,
    }
    if subpop_rate is not None:
        pv["context_rates"] = {
            "demographics": {
                "subpopulation_rate": {
                    "share": round(subpop_rate, 7),
                    "source": f"{source_prefix} {entry['code']} ({year}): rate within native demographic denominator",
                    "confidence": float(entry["confidence"]),
                }
            }
        }
    cr._validate_prevalence_checked({k: v for k, v in pv.items() if k != "denominator"})
    snippet = (
        f"{ext['title']} | year={year}, geo={region}"
        + (f", dim1={ext['dim1']}" if ext.get("dim1") else "")
        + f", value={val}"
    )
    locator = f"{rec['url']} | cache={cn}.json | code={entry['code']} | year={year}"
    return {
        "share_pure": share,
        "prevalence": pv,
        "title": ext["title"],
        "year": year,
        "snippet": snippet,
        "quote": snippet[:600],
        "locator": locator,
        "retrieved_on": rec["retrieved"],
        "raw_value": val,
    }


def recompute_share(spec: dict[str, Any], raw_dir: Path = RAW_DIR) -> float:
    """Re-derive `share_pure` directly from cached API files on disk."""
    table = spec.get("table")
    for entry in CATALOG:
        if entry["id"] == spec["id"] or entry["code"] == table:
            return compute_entry(entry, raw_dir=raw_dir)["share_pure"]
    raise KeyError(f"no global catalog entry matches spec {spec.get('id')!r}")


def build_global_specs(raw_dir: Path = RAW_DIR, cards: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Build `source_first`-compatible spec rows for all cached global indicators."""
    cards = cards if cards is not None else sf._cards()
    promoted = sf._promoted_fine()
    specs: list[dict[str, Any]] = []
    for entry in CATALOG:
        cn = cache_name(entry["adapter"], entry["code"])
        if not (Path(raw_dir) / f"{cn}.json").exists():
            continue
        comp = compute_entry(entry, raw_dir=raw_dir)
        cid = f"{entry['adapter']}:{entry['code']}|year={comp['year']}"
        intended = sf.suggest_domains(
            f"{entry['class_label']} {entry['what']}", entry["field"], cards, promoted
        )
        if not intended:
            known = {c["id"] for c in cards}
            intended = [
                {"id": dom_id, "channel": "doing", "reason": "coarse domain match for global indicator scope"}
                for dom_id in entry.get("fallback_domains", [])
                if dom_id in known
            ]
        specs.append({
            "id": entry["id"],
            "class_id": cid,
            "table": entry["code"],
            "dataset": entry["adapter"],
            "class_key": {"code": entry["code"], "year": str(comp["year"])},
            "class_label": entry["class_label"],
            "what": entry["what"],
            "table_title": comp["title"],
            "field": entry["field"],
            "year": comp["year"],
            "share_pure": comp["share_pure"],
            "prevalence": comp["prevalence"],
            "snippet": comp["snippet"],
            "locator": comp["locator"],
            "retrieved_on": comp["retrieved_on"],
            "quote": comp["quote"],
            "stock_or_flow": entry["stock_or_flow"],
            "fit": entry["fit"],
            "ages": entry["ages"],
            "population": comp["prevalence"]["denominator"]["population"],
            "intended_domains": intended,
        })
    specs.sort(key=lambda s: s["id"])
    return specs


def write_global_specs(specs: list[dict[str, Any]], path: Path = SPECS_PATH) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(s, ensure_ascii=False, sort_keys=True) + "\n" for s in specs), encoding="utf-8")
    return path
