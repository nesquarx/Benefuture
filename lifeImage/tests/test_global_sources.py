"""Tests for `lifeimage/global_sources.py` (WHO GHO & World Bank API v2 global + non-Western adapters)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import credentials as cr
from lifeimage import global_sources as gs
from lifeimage import source_first as sf


def _write_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def test_who_and_wb_fixture_extraction_and_projection_filter(tmp_path):
    raw_dir = tmp_path / "global"
    regional_dir = raw_dir / "regional"
    # Denominator fixtures
    _write_json(raw_dir / "wb_SP_POP_TOTL.json", {
        "adapter": "world_bank", "code": "SP.POP.TOTL",
        "url": "https://api.worldbank.org/v2/country/WLD/indicator/SP.POP.TOTL?format=json",
        "retrieved": "2026-12-13",
        "data": [{"page": 1}, [{"indicator": {"value": "Population, total"}, "countryiso3code": "WLD", "date": "2024", "value": 8000000000}]],
    })
    _write_json(raw_dir / "wb_SP_POP_0014_TO_ZS.json", {
        "adapter": "world_bank", "code": "SP.POP.0014.TO.ZS",
        "url": "https://api.worldbank.org/v2/country/WLD/indicator/SP.POP.0014.TO.ZS?format=json",
        "retrieved": "2026-12-13",
        "data": [{"page": 1}, [{"indicator": {"value": "Population ages 0-14 (% of total population)"}, "countryiso3code": "WLD", "date": "2024", "value": 25.0}]],
    })
    # WHO fixture including a future 2030 projection row that must be ignored
    who_rec = {
        "adapter": "who_gho", "code": "WSH_WATER_SAFELY_MANAGED",
        "url": "https://ghoapi.azureedge.net/api/WSH_WATER_SAFELY_MANAGED",
        "retrieved": "2026-12-13",
        "meta": {"value": [{"IndicatorName": "Safely managed drinking water (%)"}]},
        "data": {"value": [
            {"SpatialDim": "GLOBAL", "TimeDim": 2030, "Dim1": "RESIDENCEAREATYPE_TOTL", "NumericValue": 99.0},
            {"SpatialDim": "GLOBAL", "TimeDim": 2023, "Dim1": "RESIDENCEAREATYPE_TOTL", "NumericValue": 71.0},
            {"SpatialDim": "GLOBAL", "TimeDim": 2024, "Dim1": "RESIDENCEAREATYPE_RUR", "NumericValue": 55.0},
            {"SpatialDim": "GLOBAL", "TimeDim": 2024, "Dim1": "RESIDENCEAREATYPE_TOTL", "NumericValue": 74.0},
        ]},
    }
    _write_json(raw_dir / "who_WSH_WATER_SAFELY_MANAGED.json", who_rec)
    latest = gs.extract_latest_who(who_rec, dim1="RESIDENCEAREATYPE_TOTL", spatial="GLOBAL")
    assert latest["year"] == 2024 and latest["value"] == 74.0

    # Regional WHO fixture for India & China
    _write_json(regional_dir / "reg_who_WSH_WATER_SAFELY_MANAGED.json", {
        "adapter": "who_gho", "code": "WSH_WATER_SAFELY_MANAGED",
        "url": "https://ghoapi.azureedge.net/api/WSH_WATER_SAFELY_MANAGED?reg=IND,CHN",
        "retrieved": "2026-12-13",
        "meta": {"value": [{"IndicatorName": "Safely managed drinking water (%)"}]},
        "data": {"value": [
            {"SpatialDim": "IND", "TimeDim": 2024, "Dim1": "RESIDENCEAREATYPE_TOTL", "NumericValue": 76.44},
            {"SpatialDim": "CHN", "TimeDim": 2030, "Dim1": "RESIDENCEAREATYPE_TOTL", "NumericValue": 99.9},
            {"SpatialDim": "CHN", "TimeDim": 2024, "Dim1": "RESIDENCEAREATYPE_TOTL", "NumericValue": 94.0},
        ]},
    })

    # WB 15+ literacy fixture
    _write_json(raw_dir / "wb_SE_ADT_LITR_ZS.json", {
        "adapter": "world_bank", "code": "SE.ADT.LITR_ZS",
        "url": "https://api.worldbank.org/v2/country/WLD/indicator/SE.ADT.LITR.ZS?format=json",
        "retrieved": "2026-12-13",
        "data": [{"page": 1}, [{"indicator": {"value": "Literacy rate, adult total"}, "countryiso3code": "WLD", "date": "2024", "value": 80.0}]],
    })

    specs = gs.build_global_specs(raw_dir=raw_dir, regional_dir=regional_dir)
    by_id = {s["id"]: s for s in specs}
    assert set(by_id) == {"gsf.who_wsh_water", "gsf.wb_se_adt_litr"}

    water = by_id["gsf.who_wsh_water"]
    assert abs(water["share_pure"] - 0.74) < 1e-6
    assert abs(gs.recompute_share(water, raw_dir=raw_dir) - water["share_pure"]) < 1e-9
    assert abs(water["prevalence_by_region"]["India"]["share_pure"] - 0.7644) < 1e-6
    assert abs(water["prevalence_by_region"]["China"]["share_pure"] - 0.94) < 1e-6

    lit = by_id["gsf.wb_se_adt_litr"]
    assert abs(lit["share_pure"] - 0.60) < 1e-6
    assert lit["prevalence"]["context_rates"]["demographics"]["subpopulation_rate"]["share"] == 0.8
    assert sf.draft_task(lit)["allowed_verdicts"] == ["written"]


def test_cached_global_and_non_western_outputs_when_present():
    if not gs.SPECS_PATH.exists():
        return
    rows = [json.loads(l) for l in gs.SPECS_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(rows) >= 24
    known_reg = cr.known_regions()
    for s in rows:
        cr._validate_prevalence_checked({k: v for k, v in s["prevalence"].items() if k != "denominator"})
        assert abs(gs.recompute_share(s) - s["share_pure"]) < 1e-7
        assert s["field"] in sf.FIELDS
        assert isinstance(s["intended_domains"], list) and s["intended_domains"]
        for reg, pv in s.get("prevalence_by_region", {}).items():
            assert reg in known_reg
            assert pv["source"]["region"] == reg
            cr._validate_prevalence_checked(pv)

    if not gs.REGIONAL_RATES_PATH.exists():
        return
    reg = json.loads(gs.REGIONAL_RATES_PATH.read_text(encoding="utf-8"))
    assert reg["total_covered_population"] > 5_000_000_000
    for expected in ("India", "China", "Japan", "Indonesia", "Nigeria"):
        assert expected in reg["countries_covered"]
    for agg in ("South Asia", "East Asia & Pacific", "Sub-Saharan Africa"):
        assert agg in reg["regions_covered"]
    assert "reg.wb_se_ter_cuat_ba" in reg["indicators"]
    assert "reg.who_smk_curr" in reg["indicators"]
