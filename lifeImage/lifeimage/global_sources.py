"""Global & non-Western official statistical source adapters (WHO GHO & World Bank API v2).

Caches verbatim HTTP API responses under `data/library/sources/global/` (and
`global/regional/` for 18 major non-Western countries plus 5 World Bank regions)
with exact URL, retrieval timestamp, and raw payload, logs unreachable/empty
targets loudly in `fetch_failures.json`, and builds:
- `data/library/local_loop/global_source_specs.jsonl` (`source_first`-compatible
  specs enriched with canonical `prevalence_by_region`, LI.107), and
- `data/library/local_loop/non_western_regional_rates.json` (cross-country
  non-Western benchmark & population-weighted rates covering >5B people).
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from . import credentials as cr
from . import source_first as sf

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "library" / "sources" / "global"
REGIONAL_DIR = RAW_DIR / "regional"
FAILURES_PATH = RAW_DIR / "fetch_failures.json"
SPECS_PATH = ROOT / "data" / "library" / "local_loop" / "global_source_specs.jsonl"
REGIONAL_RATES_PATH = ROOT / "data" / "library" / "local_loop" / "non_western_regional_rates.json"

USER_AGENT = "LifeImage/1.0 (+global-sources)"
MAX_OBSERVED_YEAR = 2025

# Canonical ISO-3 -> `data/library/credentials/regions.json` names (18 major non-Western countries)
NON_WESTERN_COUNTRIES: dict[str, str] = {
    "IND": "India",
    "CHN": "China",
    "JPN": "Japan",
    "KOR": "South Korea",
    "IDN": "Indonesia",
    "PHL": "Philippines",
    "VNM": "Vietnam",
    "THA": "Thailand",
    "MYS": "Malaysia",
    "NGA": "Nigeria",
    "ETH": "Ethiopia",
    "EGY": "Egypt",
    "KEN": "Kenya",
    "ZAF": "South Africa",
    "BGD": "Bangladesh",
    "PAK": "Pakistan",
    "BRA": "Brazil",
    "MEX": "Mexico",
}

# World Bank non-Western regional aggregates -> `data/library/credentials/regions.json` names
NON_WESTERN_AGGREGATES: dict[str, str] = {
    "EAS": "East Asia & Pacific",
    "SAS": "South Asia",
    "SSF": "Sub-Saharan Africa",
    "LCN": "Latin America & Caribbean",
    "MEA": "Middle East, North Africa, Afghanistan & Pakistan",
}

REGIONAL_CODE_TO_NAME: dict[str, str] = {**NON_WESTERN_COUNTRIES, **NON_WESTERN_AGGREGATES}

# Denominator codes fetched alongside indicators so sub-population shares convert
# cleanly to total-population probabilities without synthetic estimates.
DENOM_INDICATORS: tuple[dict[str, str], ...] = (
    {"cache": "wb_SP_POP_TOTL", "adapter": "world_bank", "code": "SP.POP.TOTL", "geo": "WLD"},
    {"cache": "wb_SP_POP_0014_TO_ZS", "adapter": "world_bank", "code": "SP.POP.0014.TO.ZS", "geo": "WLD"},
    {"cache": "wb_SP_DYN_CBRT_IN", "adapter": "world_bank", "code": "SP.DYN.CBRT.IN", "geo": "WLD"},
    {"cache": "wb_SL_EMP_TOTL_SP_ZS", "adapter": "world_bank", "code": "SL.EMP.TOTL.SP.ZS", "geo": "WLD"},
    {"cache": "wb_SL_TLF_CACT_ZS", "adapter": "world_bank", "code": "SL.TLF.CACT_ZS" if False else "SL.TLF.CACT.ZS", "geo": "WLD"},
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
        "cohort_pop_label": "adults aged 18+ (age-standardized)",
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
        "cohort_pop_label": "adults aged 18+ (age-standardized)",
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
        "cohort_pop_label": "adults aged 30-79 (age-standardized)",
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
    {
        "id": "gsf.wb_sp_urb_totl",
        "adapter": "world_bank",
        "code": "SP.URB.TOTL.IN.ZS",
        "geo": "WLD",
        "field": "other",
        "fallback_domains": ["c.urban_planning", "c.neighbours_community"],
        "value_kind": "pct_pop",
        "stock_or_flow": "stock",
        "fit": "direct",
        "confidence": 0.90,
        "ages": [20, 30, 42, 55, 68],
        "class_label": "Urban population (% of total population)",
        "what": "person living in an urban city or town rather than a rural village",
    },
    {
        "id": "gsf.wb_eg_elc_accs",
        "adapter": "world_bank",
        "code": "EG.ELC.ACCS.ZS",
        "geo": "WLD",
        "field": "other",
        "fallback_domains": ["c.home_energy_utilities"],
        "value_kind": "pct_pop",
        "stock_or_flow": "stock",
        "fit": "direct",
        "confidence": 0.90,
        "ages": [20, 32, 44, 58],
        "class_label": "Access to electricity (% of population)",
        "what": "person living in a household supplied with grid or off-grid electricity",
    },
    {
        "id": "gsf.wb_eg_cft_accs",
        "adapter": "world_bank",
        "code": "EG.CFT.ACCS.ZS",
        "geo": "WLD",
        "field": "health",
        "fallback_domains": ["c.home_energy_utilities"],
        "value_kind": "pct_pop",
        "stock_or_flow": "stock",
        "fit": "direct",
        "confidence": 0.89,
        "ages": [24, 34, 46, 60],
        "class_label": "Access to clean fuels and technologies for cooking (% of population)",
        "what": "person cooking meals at home with gas, electricity, or other clean fuel",
    },
    {
        "id": "gsf.wb_sl_agr_empl",
        "adapter": "world_bank",
        "code": "SL.AGR.EMPL.ZS",
        "geo": "WLD",
        "field": "other",
        "fallback_domains": ["c.agri_forestry_fishing_work"],
        "value_kind": "pct_employed",
        "stock_or_flow": "stock",
        "fit": "direct",
        "confidence": 0.89,
        "ages": [26, 36, 48, 58],
        "class_label": "Employment in agriculture (% of total employment)",
        "what": "person working on a farm, orchard, fishery, or forestry holding",
    },
)

# High-coverage country/regional indicators that lack a WLD aggregate or need observed-year country slices.
REGIONAL_ONLY_INDICATORS: tuple[dict[str, Any], ...] = (
    {
        "id": "reg.wb_se_sec_cuat_up",
        "adapter": "world_bank",
        "code": "SE.SEC.CUAT.UP.ZS",
        "field": "education",
        "value_kind": "pct_adulthood_native",
        "cohort": "adulthood",
        "cohort_pop_label": "population aged 25+",
        "confidence": 0.88,
        "class_label": "Educational attainment, at least completed upper secondary, population 25+ (%)",
    },
    {
        "id": "reg.wb_se_ter_cuat_ba",
        "adapter": "world_bank",
        "code": "SE.TER.CUAT.BA.ZS",
        "field": "education",
        "value_kind": "pct_adulthood_native",
        "cohort": "adulthood",
        "cohort_pop_label": "population aged 25+",
        "confidence": 0.88,
        "class_label": "Educational attainment, at least Bachelor's or equivalent, population 25+ (%)",
    },
    {
        "id": "reg.wb_se_ter_cuat_ms",
        "adapter": "world_bank",
        "code": "SE.TER.CUAT.MS.ZS",
        "field": "education",
        "value_kind": "pct_adulthood_native",
        "cohort": "adulthood",
        "cohort_pop_label": "population aged 25+",
        "confidence": 0.88,
        "class_label": "Educational attainment, at least Master's or equivalent, population 25+ (%)",
    },
    {
        "id": "reg.wb_se_ter_cuat_do",
        "adapter": "world_bank",
        "code": "SE.TER.CUAT.DO.ZS",
        "field": "academia",
        "value_kind": "pct_adulthood_native",
        "cohort": "adulthood",
        "cohort_pop_label": "population aged 25+",
        "confidence": 0.88,
        "class_label": "Educational attainment, Doctoral or equivalent, population 25+ (%)",
    },
    {
        "id": "reg.wb_se_ter_enrr",
        "adapter": "world_bank",
        "code": "SE.TER.ENRR",
        "field": "education",
        "value_kind": "raw_pct",
        "cohort": "young adulthood",
        "cohort_pop_label": "five-year post-secondary age group (gross ratio %)",
        "confidence": 0.86,
        "class_label": "School enrollment, tertiary (% gross)",
    },
    {
        "id": "reg.who_smk_curr",
        "adapter": "who_gho",
        "code": "M_Est_smk_curr_std",
        "dim1": "SEX_BTSX",
        "field": "health",
        "value_kind": "pct_adulthood_native",
        "cohort": "adulthood",
        "cohort_pop_label": "population aged 15+ (age-standardized)",
        "confidence": 0.87,
        "class_label": "Current tobacco smoking prevalence among persons aged 15+ (%)",
    },
)


def who_data_url(code: str, spatial: str = "GLOBAL", *, top: int = 50, dim1: str | None = None) -> str:
    clauses = [f"SpatialDim eq '{spatial}'", f"TimeDim le {MAX_OBSERVED_YEAR}"]
    if dim1:
        clauses.append(f"Dim1 eq '{dim1}'")
    flt = urllib.parse.quote(" and ".join(clauses))
    return f"https://ghoapi.azureedge.net/api/{code}?$filter={flt}&$orderby=TimeDim%20desc&$top={top}"


def who_regional_data_url(code: str, spatial_codes: list[str], *, dim1: str | None = None, top: int = 250) -> str:
    in_list = ",".join(f"'{c}'" for c in spatial_codes)
    clauses = [f"SpatialDim in ({in_list})", f"TimeDim le {MAX_OBSERVED_YEAR}"]
    if dim1:
        clauses.append(f"Dim1 eq '{dim1}'")
    flt = urllib.parse.quote(" and ".join(clauses))
    return f"https://ghoapi.azureedge.net/api/{code}?$filter={flt}&$orderby=TimeDim%20desc&$top={top}"


def who_meta_url(code: str) -> str:
    flt = urllib.parse.quote(f"IndicatorCode eq '{code}'")
    return f"https://ghoapi.azureedge.net/api/Indicator?$filter={flt}"


def wb_data_url(code: str, geo: str = "WLD", per_page: int = 15, mrnev: int = 10) -> str:
    return f"https://api.worldbank.org/v2/country/{geo}/indicator/{code}?format=json&mrnev={mrnev}&per_page={per_page}"


def cache_name(adapter: str, code: str, *, regional: bool = False) -> str:
    slug = "".join(ch if ch.isalnum() else "_" for ch in code).strip("_")
    prefix = ("reg_who" if adapter == "who_gho" else "reg_wb") if regional else ("who" if adapter == "who_gho" else "wb")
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


def _write_failures(path: Path, today: str, failures: list[dict[str, str]]) -> None:
    if failures:
        path.write_text(json.dumps({"retrieved": today, "failures": failures}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    elif path.exists():
        path.unlink()


def fetch_all(raw_dir: Path = RAW_DIR, *, timeout: float = 25.0, retries: int = 3) -> dict[str, Any]:
    """Fetch and cache verbatim WHO GHO and World Bank global JSON payloads to `raw_dir`."""
    raw_dir = Path(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    today = datetime.now(timezone.utc).date().isoformat()
    targets: list[dict[str, Any]] = []
    seen_cache: set[str] = set()
    for t in list(DENOM_INDICATORS) + list(CATALOG):
        cn = t.get("cache") or cache_name(t["adapter"], t["code"])
        if cn in seen_cache:
            continue
        seen_cache.add(cn)
        targets.append({"cache": cn, "adapter": t["adapter"], "code": t["code"], "geo": t.get("geo", "WLD"), "dim1": t.get("dim1")})

    cached_ok: list[str] = []
    failures: list[dict[str, str]] = []
    for t in targets:
        url = who_data_url(t["code"], dim1=t.get("dim1")) if t["adapter"] == "who_gho" else wb_data_url(t["code"], t["geo"])
        try:
            payload = fetch_json_with_retries(url, timeout=timeout, retries=retries)
            record: dict[str, Any] = {"adapter": t["adapter"], "code": t["code"], "url": url, "retrieved": today, "data": payload}
            if t["adapter"] == "who_gho":
                m_url = who_meta_url(t["code"])
                record["meta_url"] = m_url
                try:
                    record["meta"] = fetch_json_with_retries(m_url, timeout=timeout, retries=retries)
                except Exception as exc:
                    record["meta"] = None
                    failures.append({"cache": t["cache"], "code": t["code"], "url": m_url, "error": str(exc)})
            (raw_dir / f"{t['cache']}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            cached_ok.append(t["cache"])
        except Exception as exc:
            failures.append({"cache": t["cache"], "code": t["code"], "url": url, "error": str(exc)})

    _write_failures(raw_dir / "fetch_failures.json", today, failures)
    return {"cached": cached_ok, "failures": failures}


def fetch_regional_all(regional_dir: Path = REGIONAL_DIR, *, timeout: float = 25.0, retries: int = 3) -> dict[str, Any]:
    """Fetch batched non-Western country + regional JSON payloads for WHO GHO and World Bank."""
    regional_dir = Path(regional_dir)
    regional_dir.mkdir(parents=True, exist_ok=True)
    today = datetime.now(timezone.utc).date().isoformat()
    wb_geo = ";".join(list(NON_WESTERN_COUNTRIES) + list(NON_WESTERN_AGGREGATES))
    who_countries = list(NON_WESTERN_COUNTRIES)

    targets: list[dict[str, Any]] = []
    seen_cache: set[str] = set()
    for t in list(DENOM_INDICATORS) + list(CATALOG) + list(REGIONAL_ONLY_INDICATORS):
        cn = cache_name(t["adapter"], t["code"], regional=True)
        if cn in seen_cache:
            continue
        seen_cache.add(cn)
        targets.append({"cache": cn, "adapter": t["adapter"], "code": t["code"], "dim1": t.get("dim1")})

    cached_ok: list[str] = []
    failures: list[dict[str, str]] = []
    for t in targets:
        url = (
            who_regional_data_url(t["code"], who_countries, dim1=t.get("dim1"))
            if t["adapter"] == "who_gho"
            else wb_data_url(t["code"], wb_geo, per_page=100, mrnev=1)
        )
        try:
            payload = fetch_json_with_retries(url, timeout=timeout, retries=retries)
            record: dict[str, Any] = {
                "adapter": t["adapter"],
                "code": t["code"],
                "url": url,
                "retrieved": today,
                "countries_or_regions": who_countries if t["adapter"] == "who_gho" else list(REGIONAL_CODE_TO_NAME),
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
            (regional_dir / f"{t['cache']}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            cached_ok.append(t["cache"])
        except Exception as exc:
            failures.append({"cache": t["cache"], "code": t["code"], "url": url, "error": str(exc)})

    _write_failures(regional_dir / "fetch_failures.json", today, failures)
    return {"cached": cached_ok, "failures": failures}


def load_cached(cache: str, raw_dir: Path = RAW_DIR) -> dict[str, Any]:
    path = Path(raw_dir) / f"{cache}.json"
    if not path.exists():
        raise FileNotFoundError(f"missing cached global source file: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _who_title(record: dict[str, Any]) -> str:
    meta_rows = ((record.get("meta") or {}).get("value") or []) if isinstance(record.get("meta"), dict) else []
    if meta_rows and meta_rows[0].get("IndicatorName"):
        return str(meta_rows[0]["IndicatorName"])
    return str(record.get("code"))


def extract_latest_who(
    record: dict[str, Any],
    *,
    dim1: str | None = None,
    preferred_year: int | None = None,
    spatial: str | None = None,
    max_year: int = MAX_OBSERVED_YEAR,
) -> dict[str, Any]:
    """Extract the most recent observed WHO GHO numeric cell (`TimeDim <= max_year`)."""
    rows = (record.get("data") or {}).get("value") or []
    filtered = [
        r for r in rows
        if r.get("NumericValue") is not None
        and int(r.get("TimeDim") or 0) <= max_year
        and (dim1 is None or r.get("Dim1") == dim1)
        and (spatial is None or r.get("SpatialDim") == spatial)
    ]
    if not filtered:
        raise ValueError(f"WHO {record.get('code')}: no non-null cell <= {max_year} for spatial={spatial!r}, dim1={dim1!r}")
    if preferred_year is not None:
        exact = [r for r in filtered if int(r.get("TimeDim") or 0) == preferred_year]
        if exact:
            filtered = exact
    filtered.sort(key=lambda r: int(r.get("TimeDim") or 0), reverse=True)
    top = filtered[0]
    return {
        "value": float(top["NumericValue"]),
        "year": int(top["TimeDim"]),
        "dim1": top.get("Dim1"),
        "title": _who_title(record),
        "geo": top.get("SpatialDim"),
        "raw_row": top,
    }


def extract_latest_wb(record: dict[str, Any], *, preferred_year: int | None = None, geo: str | None = None) -> dict[str, Any]:
    """Extract the most recent non-null World Bank WDI cell (optionally filtered by ISO code)."""
    data = record.get("data")
    rows = data[1] if isinstance(data, list) and len(data) > 1 and isinstance(data[1], list) else []
    filtered = [
        r for r in rows
        if r.get("value") is not None
        and str(r.get("date") or "").isdigit()
        and (geo is None or (r.get("countryiso3code") or (r.get("country") or {}).get("id")) == geo)
    ]
    if not filtered:
        raise ValueError(f"World Bank {record.get('code')}: no non-null observation found for geo={geo!r}")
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


def _extract_who_by_spatial(record: dict[str, Any], *, dim1: str | None, max_year: int = MAX_OBSERVED_YEAR) -> dict[str, dict[str, Any]]:
    rows = (record.get("data") or {}).get("value") or []
    by_geo: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        sd = r.get("SpatialDim")
        if not sd or r.get("NumericValue") is None or int(r.get("TimeDim") or 0) > max_year:
            continue
        if dim1 is not None and r.get("Dim1") != dim1:
            continue
        by_geo.setdefault(sd, []).append(r)
    title = _who_title(record)
    out: dict[str, dict[str, Any]] = {}
    for sd, grp in by_geo.items():
        grp.sort(key=lambda r: int(r.get("TimeDim") or 0), reverse=True)
        top = grp[0]
        out[sd] = {"value": float(top["NumericValue"]), "year": int(top["TimeDim"]), "dim1": top.get("Dim1"), "title": title, "geo": sd}
    return out


def _extract_wb_by_geo(record: dict[str, Any]) -> dict[str, dict[str, Any]]:
    data = record.get("data")
    rows = data[1] if isinstance(data, list) and len(data) > 1 and isinstance(data[1], list) else []
    by_geo: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        if r.get("value") is None or not str(r.get("date") or "").isdigit():
            continue
        iso = r.get("countryiso3code") or (r.get("country") or {}).get("id")
        if iso:
            by_geo.setdefault(iso, []).append(r)
    out: dict[str, dict[str, Any]] = {}
    for iso, grp in by_geo.items():
        grp.sort(key=lambda r: int(r["date"]), reverse=True)
        top = grp[0]
        ind = top.get("indicator") or {}
        out[iso] = {"value": float(top["value"]), "year": int(top["date"]), "title": ind.get("value") or str(record.get("code")), "geo": iso}
    return out


def _wb_denom_cell(cache: str, year: int, raw_dir: Path, *, geo: str | None = None) -> dict[str, Any]:
    rec = load_cached(cache, raw_dir=raw_dir)
    cell = extract_latest_wb(rec, preferred_year=year, geo=geo)
    cell["url"] = rec["url"]
    return cell


def _compute_prevalence(
    entry: dict[str, Any],
    ext: dict[str, Any],
    *,
    region: str,
    rec_url: str,
    source_prefix: str,
    denom_lookup: Callable[[str, int], dict[str, Any]],
) -> dict[str, Any]:
    """Shared total-population conversion & `credentials._validate_prevalence_checked` validation."""
    val = ext["value"]
    year = ext["year"]
    vk = entry["value_kind"]
    den_info: dict[str, Any] | None = None
    subpop_rate: float | None = None
    cohort = "all"

    if vk == "pct_pop":
        share = val / 100.0
        den_info = {"population": f"{region} total population", "share_of_population": 1.0, "source": f"{source_prefix} ({entry['code']}), {rec_url}"[:300]}
        basis = f"{share * 100:.3f}% of {region} population; {source_prefix} {entry['code']} ({year})"
    elif vk == "per_1k":
        share = val / 1000.0
        den_info = {"population": f"{region} total population", "share_of_population": 1.0, "source": f"{source_prefix}, {rec_url}"[:300]}
        basis = f"{share * 100:.4f}% of {region} population ({val:.3f} per 1,000); {source_prefix} {entry['code']} ({year})"
    elif vk == "per_10k":
        share = val / 10000.0
        den_info = {"population": f"{region} total population", "share_of_population": 1.0, "source": f"{source_prefix}, {rec_url}"[:300]}
        basis = f"{share * 100:.4f}% of {region} population ({val:.3f} per 10,000); {source_prefix} {entry['code']} ({year})"
    elif vk == "per_100k":
        share = val / 100000.0
        den_info = {"population": f"{region} total population", "share_of_population": 1.0, "source": f"{source_prefix}, {rec_url}"[:300]}
        basis = f"{share * 100:.5f}% of {region} population per year ({val:.3f} per 100,000); {source_prefix} {entry['code']} ({year})"
    elif vk == "per_million":
        share = val / 1_000_000.0
        den_info = {"population": f"{region} total population", "share_of_population": 1.0, "source": f"{source_prefix}, {rec_url}"[:300]}
        basis = f"{share * 100:.5f}% of {region} population ({val:.2f} per million); {source_prefix} {entry['code']} ({year})"
    elif vk == "count_per_pop":
        pop = denom_lookup("SP.POP.TOTL", year)
        share = val / pop["value"]
        den_info = {
            "population": f"{region} total population ({pop['year']}: {int(round(pop['value'])):,})",
            "share_of_population": 1.0,
            "source": f"World Bank SP.POP.TOTL, {pop['url']}"[:300],
        }
        basis = f"{share * 100:.5f}% of {region} population per year ({int(round(val)):,} of {int(round(pop['value'])):,}); {entry['code']} ({year})"
    elif vk == "pct_15plus":
        d0014 = denom_lookup("SP.POP.0014.TO.ZS", year)
        grp_share = (100.0 - d0014["value"]) / 100.0
        share = (val / 100.0) * grp_share
        subpop_rate = val / 100.0
        den_info = {
            "population": f"{region} population aged 15+ ({d0014['year']}: {grp_share * 100:.2f}% of total)",
            "share_of_population": round(grp_share, 4),
            "source": f"World Bank SP.POP.0014.TO.ZS, {d0014['url']}"[:300],
        }
        basis = f"{share * 100:.3f}% of {region} population ({val:.2f}% of 15+ x {grp_share:.4f}); {entry['code']} ({year})"
    elif vk == "pct_labor_force":
        d0014 = denom_lookup("SP.POP.0014.TO.ZS", year)
        lf = denom_lookup("SL.TLF.CACT.ZS", year)
        grp_share = ((100.0 - d0014["value"]) / 100.0) * (lf["value"] / 100.0)
        share = (val / 100.0) * grp_share
        subpop_rate = val / 100.0
        den_info = {
            "population": f"{region} labor force aged 15+ ({lf['year']}: {grp_share * 100:.2f}% of total)",
            "share_of_population": round(grp_share, 4),
            "source": f"World Bank SL.TLF.CACT.ZS + SP.POP.0014.TO.ZS, {lf['url']}"[:300],
        }
        basis = f"{share * 100:.3f}% of {region} population ({val:.2f}% of labor force x {grp_share:.4f}); {entry['code']} ({year})"
    elif vk == "pct_employed":
        d0014 = denom_lookup("SP.POP.0014.TO.ZS", year)
        emp = denom_lookup("SL.EMP.TOTL.SP.ZS", year)
        grp_share = ((100.0 - d0014["value"]) / 100.0) * (emp["value"] / 100.0)
        share = (val / 100.0) * grp_share
        subpop_rate = val / 100.0
        den_info = {
            "population": f"{region} employed population aged 15+ ({emp['year']}: {grp_share * 100:.2f}% of total)",
            "share_of_population": round(grp_share, 4),
            "source": f"World Bank SL.EMP.TOTL.SP.ZS + SP.POP.0014.TO.ZS, {emp['url']}"[:300],
        }
        basis = f"{share * 100:.3f}% of {region} population ({val:.2f}% of employed x {grp_share:.4f}); {entry['code']} ({year})"
    elif vk == "pct_infant_cohort":
        cbr = denom_lookup("SP.DYN.CBRT.IN", year)
        grp_share = cbr["value"] / 1000.0
        share = (val / 100.0) * grp_share
        subpop_rate = val / 100.0
        den_info = {
            "population": f"{region} annual birth cohort ({cbr['year']}: {cbr['value']:.2f} births per 1,000)",
            "share_of_population": round(grp_share, 4),
            "source": f"World Bank SP.DYN.CBRT.IN, {cbr['url']}"[:300],
        }
        basis = f"{share * 100:.4f}% of {region} population per year ({val:.2f}% of birth cohort x {grp_share:.4f}); {entry['code']} ({year})"
    elif vk == "pct_adulthood_native":
        cohort = entry.get("cohort", "adulthood")
        share = val / 100.0
        pop_label = f"{region} {entry.get('cohort_pop_label', 'adults')}"
        den_info = {"population": pop_label, "share_of_population": 1.0, "source": f"{source_prefix} ({entry['code']}), {rec_url}"[:300]}
        basis = f"{val:.2f}% within {pop_label} (cohort={cohort}); {entry['code']} ({year})"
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
            "url": rec_url[:500],
            "year": year,
            "region": region,
        },
        "denominator": den_info,
    }
    if subpop_rate is not None:
        sub_c = round(max(min(subpop_rate, 1.0), 1e-8), 7)
        pv["context_rates"] = {
            "demographics": {
                "subpopulation_rate": {
                    "share": sub_c,
                    "source": f"{source_prefix} {entry['code']} ({year}): rate within native demographic denominator",
                    "confidence": float(entry["confidence"]),
                }
            }
        }
    cr._validate_prevalence_checked({k: v for k, v in pv.items() if k != "denominator"})
    return pv


def compute_entry(entry: dict[str, Any], raw_dir: Path = RAW_DIR) -> dict[str, Any]:
    """Compute global share, prevalence v3 dict, verbatim snippet, and locator from cached files."""
    cn = cache_name(entry["adapter"], entry["code"])
    rec = load_cached(cn, raw_dir=raw_dir)
    if entry["adapter"] == "who_gho":
        ext = extract_latest_who(rec, dim1=entry.get("dim1"))
        source_prefix, region = "WHO GHO", "World"
    elif entry["adapter"] == "world_bank":
        ext = extract_latest_wb(rec)
        source_prefix = "World Bank WDI"
        region = "World" if ext["geo"] == "WLD" else ext["geo"]
    else:
        raise ValueError(f"unknown adapter {entry['adapter']!r}")

    def _denom(code: str, yr: int) -> dict[str, Any]:
        return _wb_denom_cell(cache_name("world_bank", code), yr, raw_dir)

    pv = _compute_prevalence(entry, ext, region=region, rec_url=rec["url"], source_prefix=source_prefix, denom_lookup=_denom)
    snippet = (
        f"{ext['title']} | year={ext['year']}, geo={region}"
        + (f", dim1={ext['dim1']}" if ext.get("dim1") else "")
        + f", value={ext['value']}"
    )
    locator = f"{rec['url']} | cache={cn}.json | code={entry['code']} | year={ext['year']}"
    return {
        "share_pure": pv["share_pure"],
        "prevalence": pv,
        "title": ext["title"],
        "year": ext["year"],
        "snippet": snippet,
        "quote": snippet[:600],
        "locator": locator,
        "retrieved_on": rec["retrieved"],
        "raw_value": ext["value"],
    }


def _load_regional_denoms(regional_dir: Path) -> dict[str, dict[str, dict[str, Any]]]:
    denoms: dict[str, dict[str, dict[str, Any]]] = {}
    for d in DENOM_INDICATORS:
        cn = cache_name("world_bank", d["code"], regional=True)
        path = Path(regional_dir) / f"{cn}.json"
        if path.exists():
            rec = json.loads(path.read_text(encoding="utf-8"))
            by_geo = _extract_wb_by_geo(rec)
            for cell in by_geo.values():
                cell["url"] = rec["url"]
            denoms[d["code"]] = by_geo
    return denoms


def compute_regional_prevalence(
    entry: dict[str, Any],
    regional_dir: Path = REGIONAL_DIR,
    *,
    denoms_cache: dict[str, dict[str, dict[str, Any]]] | None = None,
) -> dict[str, dict[str, Any]]:
    """Compute canonical `prevalence_by_region` mapping for all available non-Western countries/regions."""
    regional_dir = Path(regional_dir)
    cn = cache_name(entry["adapter"], entry["code"], regional=True)
    path = regional_dir / f"{cn}.json"
    if not path.exists():
        return {}
    rec = json.loads(path.read_text(encoding="utf-8"))
    if entry["adapter"] == "who_gho":
        by_geo = _extract_who_by_spatial(rec, dim1=entry.get("dim1"))
        source_prefix = "WHO GHO"
    else:
        by_geo = _extract_wb_by_geo(rec)
        source_prefix = "World Bank WDI"

    denoms = denoms_cache if denoms_cache is not None else _load_regional_denoms(regional_dir)
    known_reg = cr.known_regions()
    out: dict[str, dict[str, Any]] = {}
    for iso, ext in by_geo.items():
        region_name = REGIONAL_CODE_TO_NAME.get(iso)
        if not region_name or region_name not in known_reg or ext["value"] <= 0:
            continue

        def _denom(code: str, yr: int, _iso: str = iso) -> dict[str, Any]:
            table = denoms.get(code, {})
            if _iso not in table:
                raise KeyError(f"missing regional denominator {code} for {_iso}")
            return table[_iso]

        try:
            pv = _compute_prevalence(entry, ext, region=region_name, rec_url=rec["url"], source_prefix=source_prefix, denom_lookup=_denom)
            out[region_name] = {k: v for k, v in pv.items() if k != "denominator"}
        except (KeyError, ValueError):
            continue
    return dict(sorted(out.items()))


def recompute_share(spec: dict[str, Any], raw_dir: Path = RAW_DIR) -> float:
    """Re-derive `share_pure` directly from cached API files on disk."""
    table = spec.get("table")
    for entry in CATALOG:
        if entry["id"] == spec["id"] or entry["code"] == table:
            return compute_entry(entry, raw_dir=raw_dir)["share_pure"]
    raise KeyError(f"no global catalog entry matches spec {spec.get('id')!r}")


def build_global_specs(
    raw_dir: Path = RAW_DIR,
    regional_dir: Path = REGIONAL_DIR,
    cards: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Build `source_first`-compatible spec rows enriched with `prevalence_by_region`."""
    cards = cards if cards is not None else sf._cards()
    promoted = sf._promoted_fine()
    known_cards = {c["id"] for c in cards}
    denoms_cache = _load_regional_denoms(regional_dir) if Path(regional_dir).exists() else {}
    specs: list[dict[str, Any]] = []
    for entry in CATALOG:
        cn = cache_name(entry["adapter"], entry["code"])
        if not (Path(raw_dir) / f"{cn}.json").exists():
            continue
        comp = compute_entry(entry, raw_dir=raw_dir)
        cid = f"{entry['adapter']}:{entry['code']}|year={comp['year']}"
        intended = sf.suggest_domains(f"{entry['class_label']} {entry['what']}", entry["field"], cards, promoted)
        if not intended:
            intended = [
                {"id": dom_id, "channel": "doing", "reason": "coarse domain match for global indicator scope"}
                for dom_id in entry.get("fallback_domains", [])
                if dom_id in known_cards
            ]
        row: dict[str, Any] = {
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
        }
        if Path(regional_dir).exists():
            pbr = compute_regional_prevalence(entry, regional_dir=regional_dir, denoms_cache=denoms_cache)
            if pbr:
                row["prevalence_by_region"] = pbr
        specs.append(row)
    specs.sort(key=lambda s: s["id"])
    return specs


def build_non_western_summary(raw_dir: Path = RAW_DIR, regional_dir: Path = REGIONAL_DIR) -> dict[str, Any]:
    """Summarize cached non-Western country & regional benchmarks with population-weighted rollups."""
    regional_dir = Path(regional_dir)
    denoms = _load_regional_denoms(regional_dir)
    pop_table = denoms.get("SP.POP.TOTL", {})
    wld_pop = _wb_denom_cell("wb_SP_POP_TOTL", MAX_OBSERVED_YEAR, raw_dir)["value"] if (Path(raw_dir) / "wb_SP_POP_TOTL.json").exists() else None

    countries_covered: dict[str, dict[str, Any]] = {}
    total_cov_pop = 0.0
    for iso, name in NON_WESTERN_COUNTRIES.items():
        if iso in pop_table:
            p = int(round(pop_table[iso]["value"]))
            countries_covered[name] = {"iso3": iso, "year": pop_table[iso]["year"], "population": p}
            total_cov_pop += p

    indicators_out: dict[str, Any] = {}
    for entry in list(CATALOG) + list(REGIONAL_ONLY_INDICATORS):
        cn = cache_name(entry["adapter"], entry["code"], regional=True)
        path = regional_dir / f"{cn}.json"
        if not path.exists():
            continue
        rec = json.loads(path.read_text(encoding="utf-8"))
        by_geo = (
            _extract_who_by_spatial(rec, dim1=entry.get("dim1"))
            if entry["adapter"] == "who_gho"
            else _extract_wb_by_geo(rec)
        )
        pbr = compute_regional_prevalence(entry, regional_dir=regional_dir, denoms_cache=denoms) if entry["value_kind"] != "raw_pct" else {}
        by_region: dict[str, dict[str, Any]] = {}
        num_weighted = 0.0
        den_weighted = 0.0
        cov_names: list[str] = []

        for iso, ext in sorted(by_geo.items()):
            rname = REGIONAL_CODE_TO_NAME.get(iso)
            if not rname:
                continue
            pv = pbr.get(rname)
            row_info: dict[str, Any] = {
                "iso3": iso,
                "year": ext["year"],
                "raw_value": ext["value"],
                "share_pure": pv["share_pure"] if pv else None,
                "cohort": pv["cohort"] if pv else entry.get("cohort", "all"),
                "source_url": rec["url"],
            }
            by_region[rname] = row_info
            if iso in NON_WESTERN_COUNTRIES and iso in pop_table:
                w = pop_table[iso]["value"]
                val_for_wt = pv["share_pure"] if pv else (ext["value"] / 100.0 if entry["value_kind"] == "raw_pct" else None)
                if val_for_wt is not None:
                    num_weighted += val_for_wt * w
                    den_weighted += w
                    cov_names.append(rname)

        weighted_rollup = None
        if den_weighted > 0:
            weighted_rollup = {
                "weighted_share": round(num_weighted / den_weighted, 7),
                "covered_countries": cov_names,
                "covered_count": len(cov_names),
                "covered_population": int(round(den_weighted)),
                "basis": f"SP.POP.TOTL-weighted across {len(cov_names)} observed non-Western countries",
            }
        indicators_out[entry["id"]] = {
            "code": entry["code"],
            "adapter": entry["adapter"],
            "field": entry["field"],
            "class_label": entry["class_label"],
            "by_region": by_region,
            "non_western_pop_weighted": weighted_rollup,
        }

    return {
        "retrieved": datetime.now(timezone.utc).date().isoformat(),
        "countries_covered": countries_covered,
        "regions_covered": list(NON_WESTERN_AGGREGATES.values()),
        "total_covered_population": int(round(total_cov_pop)),
        "world_population": int(round(wld_pop)) if wld_pop else None,
        "share_of_world_population": round(total_cov_pop / wld_pop, 4) if wld_pop else None,
        "indicator_count": len(indicators_out),
        "indicators": indicators_out,
    }


def write_global_specs(specs: list[dict[str, Any]], path: Path = SPECS_PATH) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(s, ensure_ascii=False, sort_keys=True) + "\n" for s in specs), encoding="utf-8")
    return path


def write_non_western_summary(summary: dict[str, Any], path: Path = REGIONAL_RATES_PATH) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path
