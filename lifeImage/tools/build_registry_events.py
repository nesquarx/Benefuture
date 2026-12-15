#!/usr/bin/env python3
"""Build source-first, multi-dimensional Life Image event specs from official registry cubes.

Reads cached Eurostat JSON-stat tables (HETUS, EU-SILC, EHIS, ISOC, UOE graduates, LFS, Crime/Justice),
EU-27 demographic denominators (`demo_pjanbroad`, `demo_pjangroup`), and O*NET 31.0 DWAs (`data/fine/sources/onet_dwa.jsonl`)
to emit structured Round 7+ event specifications carrying both verified whole-population `share_pure`
and multi-band privileged rarities (`share_global_by_stage`, `share_by_relative_age`, `context_rates`).

Strict guarantees:
  - Never generates Cartesian/nonsense text templates; emits clean semantic action hints for LLM drafting + linting.
  - Strictly satisfies `library.validate_prevalence_v3` and `credentials._validate_prevalence_checked`
    (with `denominator` stored alongside for T1 verification).
  - Verifies every intended domain ID against canonical `seed_v3.jsonl` + `fine_v1.jsonl`.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import credentials as cred  # noqa: E402
from lifeimage import library as lib  # noqa: E402
from lifeimage.render.basemap import load_all_cards  # noqa: E402

EU27_POP_2023 = 448268023
AGE_SRC_SHORT = "Eurostat demo_pjangroup 2023 & UN WPP 2024"
AGE_SRC_FULL = "Eurostat demo_pjangroup 2023 (EU-27 total=448.27M) & UN WPP 2024 (https://population.un.org/wpp/)"


def q_stat(d: dict, **filters):
    """Query a single cell from an Eurostat JSON-stat cube."""
    ids = d["id"]
    sizes = d["size"]
    strides = [1] * len(ids)
    for i in range(len(ids) - 2, -1, -1):
        strides[i] = strides[i + 1] * sizes[i + 1]
    off = 0
    for k, s in zip(ids, strides):
        m = d["dimension"][k]["category"]["index"]
        v = filters.get(k)
        if v is None:
            if len(m) != 1:
                raise KeyError(f"missing dimension filter for {k}: {list(m.keys())[:5]}")
            pos = next(iter(m.values()))
        else:
            if v not in m:
                return None
            pos = m[v]
        off += pos * s
    return d["value"].get(str(off))


def _load_raw(raw_dir: Path, name: str) -> tuple[str, dict]:
    obj = json.loads((raw_dir / f"{name}.json").read_text(encoding="utf-8"))
    return obj["url"], obj["data"]


def _trunc(text: str, limit: int) -> str:
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def _eu_demographics(raw_dir: Path) -> dict[str, int]:
    _, dp = _load_raw(raw_dir, "demo_pjangroup")
    idx = dp["dimension"]["age"]["category"]["index"]
    vals = dp["value"]
    band = {a: int(vals[str(pos)]) for a, pos in idx.items() if str(pos) in vals and vals[str(pos)] is not None}
    total = band["TOTAL"]
    y15_19 = band["Y15-19"]
    y20_24 = band["Y20-24"]
    y25_29 = band["Y25-29"]
    y15_24 = y15_19 + y20_24
    y25_49 = band["Y25-29"] + band["Y30-34"] + band["Y35-39"] + band["Y40-44"] + band["Y45-49"]
    y50_64 = band["Y50-54"] + band["Y55-59"] + band["Y60-64"]
    y65p = total - (band["Y_LT5"] + band["Y5-9"] + band["Y10-14"] + y15_24 + y25_49 + y50_64)
    y15p = total - (band["Y_LT5"] + band["Y5-9"] + band["Y10-14"])
    y16_74 = int(0.8 * y15_19) + y20_24 + y25_49 + y50_64 + band["Y65-69"] + band["Y70-74"]
    y16p = int(0.8 * y15_19) + y20_24 + y25_49 + y50_64 + y65p
    y18p = int(0.4 * y15_19) + y20_24 + y25_49 + y50_64 + y65p
    return {
        "TOTAL": total,
        "Y15-19": y15_19,
        "Y20-24": y20_24,
        "Y25-29": y25_29,
        "Y15-24": y15_24,
        "Y25-49": y25_49,
        "Y50-64": y50_64,
        "Y65+": y65p,
        "Y15+": y15p,
        "Y16-74": y16_74,
        "Y16+": y16p,
        "Y18+": y18p,
        "SINGLE_YR_22": y20_24 // 5,
        "SINGLE_YR_27": y25_29 // 5,
    }


def _rel_age_curve(age_points: list[tuple[float, float]], typical_age: float) -> list[list[float]]:
    pts = sorted((round(a / typical_age, 4), round(min(1.0, max(1e-6, s)), 6)) for a, s in age_points if a > 0 and 0 < s <= 1.0)
    dedup = []
    seen_x = -1.0
    for x, y in pts:
        if x > seen_x + 1e-4:
            dedup.append([x, y])
            seen_x = x
    return dedup


def _make_pv(
    *,
    share_pure: float,
    basis: str,
    src_name: str,
    src_url: str,
    year: int,
    region: str,
    kind: str,
    confidence: float,
    den_pop: str,
    den_share: float,
    den_url: str,
    typical_age_val: float,
    stage_rates: dict[str, float] | None = None,
    rel_age_points: list[tuple[float, float]] | None = None,
    subpop_share: float | None = None,
    subpop_label: str | None = None,
    extra_context: dict | None = None,
    regional_input: float | None = None,
) -> dict:
    sp = round(min(1.0, max(1e-7, float(share_pure))), 7)
    pv = {
        "share_engaged": sp,
        "share_pure": sp,
        "cohort": "all",
        "confidence": round(confidence, 2),
        "basis": _trunc(basis, 200),
        "source": {
            "kind": kind,
            "name": _trunc(src_name, 200),
            "url": _trunc(src_url, 500),
            "year": int(year),
            "region": _trunc(region, 100),
        },
        "denominator": {
            "population": _trunc(den_pop, 160),
            "share_of_population": round(float(den_share), 4),
            "source": _trunc(den_url, 300),
        },
        "typical_age": {"value": round(float(typical_age_val), 1), "source": _trunc(AGE_SRC_SHORT, 200)},
    }
    if stage_rates:
        sr = {k: round(min(1.0, max(1e-7, float(v))), 7) for k, v in stage_rates.items() if k in lib.COHORTS and v is not None and v > 0}
        if sr:
            pv["share_global_by_stage"] = sr
            pv["age_source"] = _trunc(AGE_SRC_FULL, 600)
    if rel_age_points and len(rel_age_points) >= 2:
        curve = _rel_age_curve(rel_age_points, typical_age_val)
        if len(curve) >= 2:
            pv["share_by_relative_age"] = curve
    ctx: dict[str, dict] = {}
    if subpop_share is not None:
        ctx.setdefault("demographics", {})["subpopulation_rate"] = {
            "share": round(min(1.0, max(1e-7, float(subpop_share))), 7),
            "source": _trunc(subpop_label or src_name, 200),
            "confidence": round(confidence, 2),
        }
    if extra_context:
        for k, d_sub in extra_context.items():
            if k in cred.CONTEXT_RATE_KEYS:
                ctx.setdefault(k, {}).update(d_sub)
    if ctx:
        pv["context_rates"] = ctx
    if regional_input is not None:
        pv["regional_input_share"] = round(min(1.0, max(1e-7, float(regional_input))), 7)
    return pv


def _spec(
    idx: int,
    *,
    track: str,
    negative_role: str | None,
    action_hint: str,
    age_hint: int,
    cadence_hint: str,
    domains: list[tuple[str, str, str]],
    level: int,
    freq: dict,
    dur: dict,
    dur_basis: str,
    pv: dict,
    conf_note: str,
) -> dict:
    return {
        "id": f"li119.r7.{idx:03d}",
        "round": "r7",
        "track": track,
        "negative_role": negative_role,
        "action_hint": action_hint,
        "age_hint": age_hint,
        "cadence_hint": cadence_hint,
        "notes": {
            "prevalence": pv,
            "typical_age": dict(pv["typical_age"]),
            "sources": [pv["source"]["url"]],
            "level": level,
            "frequency": freq,
            "duration": dur,
            "duration_basis": dur_basis,
            "confidence_claims": {
                "prevalence": "P(true share within x2 of the stated figure)",
                "frequency": "P(true typical frequency within x2)",
                "duration": "P(true typical episode duration within x2)",
            },
            "confidence_notes": [conf_note],
        },
        "intended_domains": [{"id": d, "channel": ch, "reason": rsn} for d, ch, rsn in domains],
    }


def adapt_hetus(hetus_path: Path, pop: dict[str, int]) -> list[dict]:
    """22 universal-floor specs from Eurostat HETUS tus_00age (multi-age + 18-country medians)."""
    raw = json.loads(hetus_path.read_text(encoding="utf-8"))
    src_url, d = raw["url"], raw["data"]
    geos = list(d["dimension"]["geo"]["category"]["index"].keys())
    den_15p = pop["Y15+"] / pop["TOTAL"]

    # Fresh HETUS activities not identically covered in R1-R6
    items = [
        ("AC332", "ironing shirts and household linens with a steam iron on a weekday evening", 42, "twice a week", ("week", 2, 0.78), (30, "minute", 0.78), [("c.cleaning_laundry", "doing", "ironing household laundry"), ("f.laundry", "doing", "laundry upkeep")]),
        ("AC342", "feeding, watering, and checking bedding for backyard hens or small domestic livestock", 48, "every morning", ("day", 1, 0.85), (25, "minute", 0.75), [("c.pet_ownership", "doing", "tending domestic animals"), ("f.animal_care_pet", "doing", "animal care")]),
        ("AC38B", "reading a storybook aloud and helping a young child sound out words before bedtime", 35, "every evening", ("day", 1, 0.82), (25, "minute", 0.82), [("c.parenting_young_children", "doing", "reading with child"), ("f.children_household_reading", "doing", "reading with household children")]),
        ("AC938", "driving a child to morning school drop-off and picking them up after afternoon clubs", 38, "each weekday", ("week", 5, 0.85), (30, "minute", 0.8), [("c.parenting_young_children", "doing", "child transport"), ("c.commuting", "doing", "daily school escort travel")]),
        ("AC42", "helping an elderly neighbor carry groceries upstairs and sort household mail", 52, "once a week", ("week", 1, 0.72), (40, "minute", 0.72), [("c.mutual_aid", "doing", "informal help to another household"), ("c.volunteering", "doing", "community help")]),
        ("AC733", "playing a strategy computer game at a home desk after finishing evening chores", 22, "three times a week", ("week", 3, 0.78), (60, "minute", 0.78), [("c.video_gaming", "doing", "computer gaming"), ("c.games_play", "doing", "digital play")]),
        ("AC7B", "working on a tabletop jigsaw puzzle and model-building hobby in the living room", 40, "every weekend", ("week", 1, 0.75), (60, "minute", 0.75), [("c.crafts_hobbies", "doing", "crafts and hobbies"), ("c.games_play", "doing", "tabletop hobbies")]),
        ("AC811", "reading morning newspaper columns and current-affairs magazines over breakfast", 54, "every morning", ("day", 1, 0.84), (25, "minute", 0.8), [("c.reading", "doing", "reading periodicals"), ("c.news_media", "doing", "following news media")]),
        ("AC83", "listening attentively to an evening classical music radio broadcast in the study", 36, "every evening", ("day", 1, 0.78), (45, "minute", 0.78), [("c.music_listening", "doing", "listening to music"), ("c.crafts_hobbies", "doing", "leisure listening")]),
        ("AC53", "taking a quiet afternoon rest in an armchair without screens or household work", 58, "every afternoon", ("day", 1, 0.82), (35, "minute", 0.78), [("f.leisure_relaxing", "doing", "resting during leisure time"), ("c.sleep", "doing", "daytime rest")]),
        ("AC21A", "attending morning high-school classes and taking notes in a notebook", 17, "each weekday", ("week", 5, 0.88), (5, "hour", 0.82), [("c.school_education", "doing", "attending school classes"), ("f.class_taking", "doing", "taking a class")]),
        ("AC9B", "taking a municipal tram across town to reach morning university lectures", 21, "each weekday", ("week", 5, 0.85), (35, "minute", 0.8), [("c.commuting", "doing", "study-related travel"), ("c.higher_education", "doing", "university attendance")]),
        ("AC22", "studying an independent evening textbook module in free time outside formal schooling", 31, "twice a week", ("week", 2, 0.75), (45, "minute", 0.75), [("c.self_directed_learning", "doing", "free-time self-study"), ("f.homework_research", "doing", "independent study")]),
        ("AC51A", "hosting visiting friends around the dining table for a Saturday evening dinner gathering", 41, "every weekend", ("week", 1, 0.78), (2, "hour", 0.8), [("c.socialising", "doing", "visiting and hosting"), ("c.celebrations", "doing", "social feasts")]),
        ("AC936", "travelling by neighborhood bus to run errands and buy fresh produce at the market", 44, "twice a week", ("week", 2, 0.8), (30, "minute", 0.78), [("c.shopping_errands", "doing", "shopping travel"), ("c.commuting", "doing", "local transit errands")]),
        ("AC33A", "mending a torn winter coat sleeve with needle and thread by hand", 56, "once a month", ("month", 1, 0.72), (35, "minute", 0.74), [("c.crafts_hobbies", "doing", "handicraft and textile care"), ("c.home_repair_diy", "doing", "clothing repair")]),
        ("AC34A", "pruning backyard rosebushes and turning compost in garden beds on Sunday morning", 55, "every weekend", ("week", 1, 0.78), (50, "minute", 0.78), [("c.household_gardening", "doing", "home gardening"), ("f.care_garden_houseplant_lawn", "doing", "garden care")]),
        ("AC35", "patching a cracked hallway wall with plaster and repainting the baseboard", 46, "once a month", ("month", 1, 0.74), (90, "minute", 0.75), [("c.home_repair_diy", "doing", "home repair and maintenance"), ("f.construction_decor_home_maint_repair", "doing", "home maintenance and repair")]),
        ("AC37_39", "sorting utility invoices, filing warranty receipts, and planning the week's household schedule", 47, "once a week", ("week", 1, 0.78), (35, "minute", 0.78), [("c.household_budgeting", "doing", "household management"), ("f.budget_finance_manage", "doing", "managing household finances")]),
        ("AC41", "running a monthly committee planning meeting as secretary of a local sports association", 50, "once a month", ("month", 1, 0.75), (90, "minute", 0.75), [("c.political_participation", "doing", "organisational civic work"), ("f.activity_volunteer", "doing", "organisational volunteering")]),
        ("AC611", "hiking along a wooded regional footpath on a crisp weekend morning", 43, "every weekend", ("week", 1, 0.8), (90, "minute", 0.8), [("c.outdoor_recreation", "doing", "walking and hiking"), ("f.walking", "doing", "walking")]),
        ("AC9D", "driving across the county on Saturday afternoon for a leisure outing to a lakeside town", 37, "once a month", ("month", 1, 0.76), (50, "minute", 0.76), [("c.tourism_travel", "doing", "leisure travel"), ("c.socialising", "doing", "social outing travel")]),
    ]
    out = []
    for acl, hint, age_h, cad_h, (per, typ, fconf), (dval, dunit, dconf), doms in items:
        tot_vals = sorted(v for g in geos if (v := q_stat(d, acl00=acl, age="Y20-74", geo=g, time="2010")) is not None)
        med = tot_vals[len(tot_vals) // 2] / 100.0
        sub_y15 = sorted(v for g in geos if (v := q_stat(d, acl00=acl, age="Y15-20", geo=g, time="2010")) is not None)
        sub_y20 = sorted(v for g in geos if (v := q_stat(d, acl00=acl, age="Y20-24", geo=g, time="2010")) is not None)
        sub_y25 = sorted(v for g in geos if (v := q_stat(d, acl00=acl, age="Y25-44", geo=g, time="2010")) is not None)
        sub_y45 = sorted(v for g in geos if (v := q_stat(d, acl00=acl, age="Y45-64", geo=g, time="2010")) is not None)
        m15 = sub_y15[len(sub_y15) // 2] / 100.0 if sub_y15 else med
        m20 = sub_y20[len(sub_y20) // 2] / 100.0 if sub_y20 else med
        m25 = sub_y25[len(sub_y25) // 2] / 100.0 if sub_y25 else med
        m45 = sub_y45[len(sub_y45) // 2] / 100.0 if sub_y45 else med
        med_adult = round((m25 + m45) / 2.0, 4)

        # Whole-pop estimate: EU pop 15+ (0.8516) weighted daily participation -> capped slightly by 15+ age average
        sub_total = sorted(v for g in geos if (v := q_stat(d, acl00=acl, age="TOTAL", geo=g, time="2010")) is not None)
        raw_tot = (sub_total[len(sub_total) // 2] / 100.0) if sub_total else med
        share_pure = round(max(1e-5, raw_tot * den_15p), 6)

        stages = {
            "adolescence": max(1e-5, m15),
            "young adulthood": max(1e-5, m20),
            "adulthood": max(1e-5, med_adult),
        }
        rel_pts = [(17.5, max(1e-5, m15)), (22.0, max(1e-5, m20)), (34.5, max(1e-5, m25)), (54.5, max(1e-5, m45))]
        country_lo, country_hi = round(tot_vals[0] / 100.0, 4), round(tot_vals[-1] / 100.0, 4)
        extra_ctx = {
            "community": {
                "eu_country_min": {"share": max(1e-5, country_lo), "source": f"Eurostat HETUS {acl} min across {len(tot_vals)} EU countries", "confidence": 0.85},
                "eu_country_max": {"share": max(1e-5, country_hi), "source": f"Eurostat HETUS {acl} max across {len(tot_vals)} EU countries", "confidence": 0.85},
            }
        }
        pv = _make_pv(
            share_pure=share_pure,
            basis=f"{share_pure*100:.2f}% whole-pop daily rate ({raw_tot*100:.1f}% of EU pop 15+ x {den_15p:.2f}); HETUS {acl} 2010",
            src_name=f"Eurostat HETUS tus_00age ({acl}, 2010)",
            src_url=src_url,
            year=2010,
            region="EU-27",
            kind="survey",
            confidence=0.84,
            den_pop="EU-27 population aged 15+ (85.16% of total)",
            den_share=den_15p,
            den_url="Eurostat demo_pjanbroad 2023 (https://population.un.org/wpp/)",
            typical_age_val=float(age_h),
            stage_rates=stages,
            rel_age_points=rel_pts,
            subpop_share=raw_tot,
            subpop_label=f"Eurostat HETUS {acl} Y20-74/TOTAL diary-day participation",
            extra_context=extra_ctx,
            regional_input=raw_tot,
        )
        freq = {
            "per": per,
            "typical": typ,
            "basis": f"Matches statement cadence ('{cad_h}') grounded in HETUS diary rate {raw_tot*100:.1f}%/day",
            "confidence": fconf,
            "confidence_claim": "P(true typical frequency within x2)",
            "daily_participation": {
                "share_per_day": round(max(1e-5, raw_tot), 4),
                "basis": f"HETUS {acl} 2010 cross-country median",
                "confidence": 0.84,
                "source": {"kind": "survey", "name": f"Eurostat HETUS {acl}", "url": src_url, "year": 2010, "region": "EU-27"},
            },
        }
        dur = {"value": dval, "unit": dunit, "confidence": dconf}
        out.append(_spec(
            len(out) + 1,
            track="universal_floor",
            negative_role=None,
            action_hint=hint,
            age_hint=age_h,
            cadence_hint=cad_h,
            domains=doms,
            level=1,
            freq=freq,
            dur=dur,
            dur_basis=f"Typical {dval}-{dunit} episode duration for HETUS {acl}.",
            pv=pv,
            conf_note=f"Direct multi-country diary survey (n={len(tot_vals)} EU states) with full age curve.",
        ))
    return out


def adapt_isoc(raw_dir: Path, pop: dict[str, int]) -> list[dict]:
    """16 specs from Eurostat isoc_ci_ac_i across age bands 16-74."""
    url, d = _load_raw(raw_dir, "isoc_ci_ac_i")
    den_16_74 = pop["Y16-74"] / pop["TOTAL"]
    specs_cfg = [
        ("I_IUBK", "universal_floor", "logging into a personal mobile banking app to transfer monthly rent to a landlord", 34, "once a month", ("month", 1, 0.84), (10, "minute", 0.82), [("c.banking_payments", "doing", "internet banking"), ("f.banking", "doing", "banking")]),
        ("I_IUMAPP", "universal_floor", "booking a routine outpatient dental checkup through a clinic website", 41, "once a year", ("year", 1, 0.8), (10, "minute", 0.8), [("c.medical_care", "doing", "booking medical appointment online"), ("c.digital_tool_use", "doing", "online healthcare booking")]),
        ("I_IUAPR", "universal_floor", "reviewing recent blood-test laboratory results in an online patient health portal", 45, "once a year", ("year", 1, 0.78), (15, "minute", 0.78), [("c.preventive_health", "doing", "accessing personal health records"), ("c.digital_tool_use", "doing", "online portal use")]),
        ("I_IUOHC", "universal_floor", "submitting a prescription-renewal request through a national telehealth app instead of visiting a clinic", 43, "once a year", ("year", 1, 0.78), (15, "minute", 0.78), [("c.medical_care", "doing", "telehealth service use"), ("c.medication_adherence", "doing", "online prescription refill")]),
        ("I_IUSELL", "universal_floor", "photographing a used bicycle and listing it for sale on a neighborhood marketplace app", 32, "once a year", ("year", 1, 0.75), (25, "minute", 0.78), [("c.online_commerce", "doing", "selling goods online"), ("c.household_budgeting", "doing", "household resale")]),
        ("I_IUPCAST", "universal_floor", "listening to a 40-minute science history podcast while commuting home on the train", 29, "twice a week", ("week", 2, 0.8), (40, "minute", 0.82), [("c.media_publishing", "doing", "listening to podcasts"), ("c.commuting", "doing", "commute listening")]),
        ("I_IHIFMH", "universal_floor", "reading hospital-reviewed articles on sleep hygiene and stress recovery online", 36, "once a month", ("month", 1, 0.76), (25, "minute", 0.78), [("c.mental_health", "doing", "seeking mental health information"), ("c.self_directed_learning", "doing", "health education")]),
        ("I_IUIFSP", "universal_floor", "checking an official consumer recall database for baby-stroller safety notices before buying", 39, "once a month", ("month", 1, 0.76), (20, "minute", 0.78), [("c.shopping_errands", "doing", "checking product safety online"), ("c.online_commerce", "doing", "consumer diligence")]),
        ("I_IUVOTE", "high_value", "submitting a reasoned comment on a municipal transit plan through the city's public consultation portal", 36, "once a year", ("year", 1, 0.78), (25, "minute", 0.78), [("c.political_participation", "doing", "online civic consultation"), ("c.political_participation", "doing", "public engagement")]),
        ("I_IUOW", "high_value", "completing a self-paced compliance and technical skills module for workplace continuing education", 38, "once a month", ("month", 1, 0.78), (60, "minute", 0.78), [("c.self_directed_learning", "doing", "work-related online learning"), ("c.self_directed_learning", "doing", "professional learning")]),
        ("I_IUOFE", "high_value", "joining an interactive video seminar and submitting a weekly problem set for a university degree course", 21, "each weekday", ("week", 5, 0.82), (90, "minute", 0.8), [("c.higher_education", "doing", "formal online university learning"), ("f.class_taking", "doing", "attending remote class")]),
        ("I_IUPOL2", "high_value", "writing a detailed civic commentary thread on local school-board budget priorities online", 33, "once a month", ("month", 1, 0.76), (30, "minute", 0.78), [("c.political_participation", "doing", "expressing civic opinions online"), ("c.public_administration", "doing", "local budget debate")]),
        ("I_IUJOB", "high_value", "tailoring a cover letter and uploading a structured work CV to an employer application portal", 30, "once a month", ("month", 1, 0.76), (45, "minute", 0.78), [("c.job_search", "doing", "online job application"), ("c.employment_transition", "doing", "job searching")]),
        ("I_IUOCIS1", "high_value", "participating in a live video language tutoring session with an instructor and small peer group", 25, "twice a week", ("week", 2, 0.78), (60, "minute", 0.8), [("c.language_learning", "doing", "online instructor-led class"), ("f.class_taking", "doing", "remote class session")]),
        ("I_IUNW1", "universal_floor", "reading morning digital editions of two national newspapers over coffee before starting work", 49, "every morning", ("day", 1, 0.84), (25, "minute", 0.8), [("c.news_media", "doing", "reading online news"), ("c.reading", "doing", "daily news reading")]),
        ("I_IUPH1", "universal_floor", "calling adult children in another city on an evening video call to catch up on family news", 46, "twice a week", ("week", 2, 0.82), (35, "minute", 0.8), [("c.socialising", "doing", "telephoning and video calls"), ("c.family_ties", "doing", "staying connected with relatives")]),
    ]
    out = []
    for ind, track, hint, age_h, cad_h, (per, typ, fconf), (dval, dunit, dconf), doms in specs_cfg:
        yr = next((y for y in ("2025", "2024", "2023", "2022") if q_stat(d, indic_is=ind, unit="PC_IND", ind_type="IND_TOTAL", time=y) is not None), None)
        assert yr is not None, f"missing {ind} in isoc_ci_ac_i"
        vtot = q_stat(d, indic_is=ind, unit="PC_IND", ind_type="IND_TOTAL", time=yr)
        a16 = q_stat(d, indic_is=ind, unit="PC_IND", ind_type="Y16_24", time=yr)
        a25 = q_stat(d, indic_is=ind, unit="PC_IND", ind_type="Y25_34", time=yr)
        a35 = q_stat(d, indic_is=ind, unit="PC_IND", ind_type="Y35_44", time=yr)
        a45 = q_stat(d, indic_is=ind, unit="PC_IND", ind_type="Y45_54", time=yr)
        a55 = q_stat(d, indic_is=ind, unit="PC_IND", ind_type="Y55_64", time=yr)
        a65 = q_stat(d, indic_is=ind, unit="PC_IND", ind_type="Y65_74", time=yr)
        raw_tot = float(vtot) / 100.0
        share_pure = round(raw_tot * den_16_74, 6)
        stages = {
            "young adulthood": max(1e-5, float(a16 if a16 is not None else vtot) / 100.0),
            "adulthood": max(1e-5, float(a35 if a35 is not None else vtot) / 100.0),
            "older age": max(1e-5, float(a65 if a65 is not None else vtot) / 100.0),
        }
        rel_pts = [
            (20.0, float(a16 or vtot) / 100.0),
            (29.5, float(a25 or vtot) / 100.0),
            (39.5, float(a35 or vtot) / 100.0),
            (49.5, float(a45 or vtot) / 100.0),
            (59.5, float(a55 or vtot) / 100.0),
            (69.5, float(a65 or vtot) / 100.0),
        ]
        pv = _make_pv(
            share_pure=share_pure,
            basis=f"{share_pure*100:.2f}% whole-pop ({raw_tot*100:.1f}% of EU pop aged 16-74 x {den_16_74:.3f}); isoc_ci_ac_i {yr}",
            src_name=f"Eurostat ICT Survey isoc_ci_ac_i ({ind}, {yr})",
            src_url=url,
            year=int(yr),
            region="EU-27",
            kind="survey",
            confidence=0.84,
            den_pop="EU-27 residents aged 16-74 (75.54% of total)",
            den_share=den_16_74,
            den_url="Eurostat demo_pjangroup 2023 (https://population.un.org/wpp/)",
            typical_age_val=float(age_h),
            stage_rates=stages,
            rel_age_points=rel_pts,
            subpop_share=raw_tot,
            subpop_label=f"Eurostat isoc_ci_ac_i {ind} IND_TOTAL ({yr})",
            regional_input=raw_tot,
        )
        freq = {"per": per, "typical": typ, "basis": f"Literal statement cadence ('{cad_h}')", "confidence": fconf, "confidence_claim": "P(true typical frequency within x2)"}
        dur = {"value": dval, "unit": dunit, "confidence": dconf}
        out.append(_spec(
            100 + len(out) + 1,
            track=track,
            negative_role=None,
            action_hint=hint,
            age_hint=age_h,
            cadence_hint=cad_h,
            domains=doms,
            level=2 if track == "high_value" else 1,
            freq=freq,
            dur=dur,
            dur_basis=f"Typical {dval}-{dunit} session duration.",
            pv=pv,
            conf_note=f"Direct Eurostat EU-27 ICT household survey ({ind}, {yr}) with 6-band age curve.",
        ))
    return out


def adapt_ehis_and_ilc(raw_dir: Path, pop: dict[str, int]) -> list[dict]:
    """22 specs (12 EHIS health + 10 EU-SILC culture/art/civic) with age + ISCED education tiers."""
    den_15p = pop["Y15+"] / pop["TOTAL"]
    den_16p = pop["Y16+"] / pop["TOTAL"]
    out = []

    # 1) hlth_ehis_cd1e + hlth_ehis_fv3e + hlth_ehis_mh1e (12 specs)
    url_cd, d_cd = _load_raw(raw_dir, "hlth_ehis_cd1e")
    ehis_items = [
        ("LW_CHR_BACK", "performing prescribed lumbar mobility stretches after work to manage chronic lower back stiffness", 52, "every evening", ("day", 1, 0.8), (20, "minute", 0.78), [("c.physical_health", "doing", "managing chronic back disorder"), ("c.exercise_fitness", "doing", "rehabilitative stretching")]),
        ("HBLPR", "checking morning systolic blood pressure with an upper-arm cuff and logging the reading", 61, "every morning", ("day", 1, 0.82), (10, "minute", 0.82), [("c.medication_adherence", "doing", "hypertension home monitoring"), ("c.physical_health", "doing", "chronic condition self-care")]),
        ("DIAB", "measuring pre-meal capillary blood glucose and adjusting daily carbohydrate portions", 59, "every day", ("day", 1, 0.84), (10, "minute", 0.82), [("c.physical_health", "doing", "daily diabetes care"), ("c.nutrition_diet", "doing", "dietary monitoring")]),
        ("ASTHMA", "using a prescribed preventive inhaler before brisk morning cold-air walks", 34, "every morning", ("day", 1, 0.8), (5, "minute", 0.82), [("c.medication_adherence", "doing", "daily asthma controller use"), ("c.physical_health", "doing", "respiratory management")]),
        ("ALLGY", "taking a daily antihistamine tablet and checking spring tree-pollen forecasts", 28, "every morning", ("day", 1, 0.76), (5, "minute", 0.8), [("c.physical_health", "doing", "managing seasonal allergies"), ("c.medication_adherence", "doing", "allergy treatment")]),
        ("ARTHRO", "attending a weekly warm-pool aquatic therapy session to ease chronic knee joint pain", 66, "once a week", ("week", 1, 0.8), (45, "minute", 0.78), [("c.physical_health", "doing", "managing chronic arthrosis"), ("c.medical_care", "doing", "joint physiotherapy")]),
        ("HBLLIP", "reviewing fasting lipid panel numbers with a family physician during a routine checkup", 58, "twice a year", ("year", 2, 0.78), (20, "minute", 0.78), [("c.preventive_health", "doing", "managing high blood lipids"), ("c.medical_care", "doing", "lipid monitoring")]),
        ("CHR_LW_RES", "practicing pursed-lip breathing exercises during an outpatient pulmonary rehab class", 67, "twice a week", ("week", 2, 0.78), (45, "minute", 0.76), [("c.physical_health", "doing", "chronic respiratory rehab"), ("c.medical_care", "doing", "outpatient therapy")]),
        ("CHRT_ANGPEC", "attending a cardiology follow-up visit to review stable angina medication and exercise limits", 68, "twice a year", ("year", 2, 0.8), (30, "minute", 0.78), [("c.medical_care", "doing", "coronary heart care"), ("c.physical_health", "doing", "cardiac health management")]),
        ("DPR_CHR", "meeting with a primary-care psychologist once a month to review mood logs and sleep habits", 45, "once a month", ("month", 1, 0.78), (50, "minute", 0.8), [("c.mental_health", "doing", "chronic depression care"), ("c.healthcare_work", "impacted", "mental health support")]),
    ]
    for hp, hint, age_h, cad_h, (per, typ, fconf), (dval, dunit, dconf), doms in ehis_items:
        vtot = q_stat(d_cd, hlth_pb=hp, unit="PC", isced11="TOTAL", age="TOTAL", time="2019")
        a15 = q_stat(d_cd, hlth_pb=hp, unit="PC", isced11="TOTAL", age="Y15-24", time="2019")
        a35 = q_stat(d_cd, hlth_pb=hp, unit="PC", isced11="TOTAL", age="Y35-44", time="2019")
        a55 = q_stat(d_cd, hlth_pb=hp, unit="PC", isced11="TOTAL", age="Y55-64", time="2019")
        a65 = q_stat(d_cd, hlth_pb=hp, unit="PC", isced11="TOTAL", age="Y_GE65", time="2019")
        e_lo = q_stat(d_cd, hlth_pb=hp, unit="PC", isced11="ED0-2", age="TOTAL", time="2019")
        e_hi = q_stat(d_cd, hlth_pb=hp, unit="PC", isced11="ED5-8", age="TOTAL", time="2019")
        raw_tot = float(vtot) / 100.0
        share_pure = round(raw_tot * den_15p, 6)
        stages = {
            "young adulthood": max(1e-5, float(a15) / 100.0),
            "adulthood": max(1e-5, float((a35 + a55) / 2.0) / 100.0),
            "older age": max(1e-5, float(a65) / 100.0),
        }
        rel_pts = [(19.5, float(a15) / 100.0), (39.5, float(a35) / 100.0), (59.5, float(a55) / 100.0), (72.0, float(a65) / 100.0)]
        ed_ctx = {}
        if e_lo is not None and e_hi is not None:
            ed_ctx = {
                "community": {
                    "education_isced_0_2": {"share": max(1e-5, float(e_lo) / 100.0), "source": f"Eurostat EHIS {hp} ISCED 0-2 (2019)", "confidence": 0.84},
                    "education_isced_5_8": {"share": max(1e-5, float(e_hi) / 100.0), "source": f"Eurostat EHIS {hp} ISCED 5-8 (2019)", "confidence": 0.84},
                }
            }
        pv = _make_pv(
            share_pure=share_pure,
            basis=f"{share_pure*100:.2f}% whole-pop ({raw_tot*100:.1f}% of EU pop 15+ x {den_15p:.3f}); EHIS {hp} 2019",
            src_name=f"Eurostat EHIS Chronic Conditions hlth_ehis_cd1e ({hp}, 2019)",
            src_url=url_cd,
            year=2019,
            region="EU-27",
            kind="survey",
            confidence=0.83,
            den_pop="EU-27 residents aged 15+ (85.16% of total)",
            den_share=den_15p,
            den_url="Eurostat demo_pjanbroad 2023 (https://population.un.org/wpp/)",
            typical_age_val=float(age_h),
            stage_rates=stages,
            rel_age_points=rel_pts,
            subpop_share=raw_tot,
            subpop_label=f"Eurostat EHIS {hp} 15+ prevalence (2019)",
            extra_context=ed_ctx,
            regional_input=raw_tot,
        )
        freq = {"per": per, "typical": typ, "basis": f"Literal statement cadence ('{cad_h}')", "confidence": fconf, "confidence_claim": "P(true typical frequency within x2)"}
        dur = {"value": dval, "unit": dunit, "confidence": dconf}
        out.append(_spec(
            200 + len(out) + 1,
            track="universal_floor",
            negative_role=None,
            action_hint=hint,
            age_hint=age_h,
            cadence_hint=cad_h,
            domains=doms,
            level=1,
            freq=freq,
            dur=dur,
            dur_basis=f"Typical {dval}-{dunit} routine care episode.",
            pv=pv,
            conf_note="Direct Eurostat EHIS survey with multi-age and educational attainment strata.",
        ))

    # Fruit & veg >= 5 portions daily (hlth_ehis_fv3e)
    url_fv, d_fv = _load_raw(raw_dir, "hlth_ehis_fv3e")
    v_fv = float(q_stat(d_fv, n_portion="GE5", isced11="TOTAL", age="TOTAL", time="2019")) / 100.0
    a_fv15 = float(q_stat(d_fv, n_portion="GE5", isced11="TOTAL", age="Y15-24", time="2019")) / 100.0
    a_fv35 = float(q_stat(d_fv, n_portion="GE5", isced11="TOTAL", age="Y35-44", time="2019")) / 100.0
    a_fv65 = float(q_stat(d_fv, n_portion="GE5", isced11="TOTAL", age="Y_GE65", time="2019")) / 100.0
    sp_fv = round(v_fv * den_15p, 6)
    out.append(_spec(
        200 + len(out) + 1,
        track="universal_floor",
        negative_role=None,
        action_hint="preparing five measured servings of fresh seasonal vegetables and fruit across daily meals",
        age_hint=42,
        cadence_hint="every day",
        domains=[("c.nutrition_diet", "doing", "eating 5+ portions fruit and veg"), ("c.cooking", "doing", "daily produce preparation")],
        level=1,
        freq={"per": "day", "typical": 1, "basis": "Daily dietary benchmark (>=5 portions/day)", "confidence": 0.85, "confidence_claim": "P(true typical frequency within x2)"},
        dur={"value": 30, "unit": "minute", "confidence": 0.78},
        dur_basis="Combined daily fruit/vegetable meal prep (~30 minutes).",
        pv=_make_pv(
            share_pure=sp_fv,
            basis=f"{sp_fv*100:.2f}% whole-pop ({v_fv*100:.1f}% of EU pop 15+ x {den_15p:.3f}); EHIS hlth_ehis_fv3e 2019",
            src_name="Eurostat EHIS Fruit & Vegetable Consumption hlth_ehis_fv3e (2019)",
            src_url=url_fv,
            year=2019,
            region="EU-27",
            kind="survey",
            confidence=0.84,
            den_pop="EU-27 residents aged 15+ (85.16% of total)",
            den_share=den_15p,
            den_url="Eurostat demo_pjanbroad 2023 (https://population.un.org/wpp/)",
            typical_age_val=42.0,
            stage_rates={"young adulthood": a_fv15, "adulthood": a_fv35, "older age": a_fv65},
            rel_age_points=[(19.5, a_fv15), (39.5, a_fv35), (72.0, a_fv65)],
            subpop_share=v_fv,
            subpop_label="Eurostat EHIS GE5 daily fruit & vegetables (2019)",
            regional_input=v_fv,
        ),
        conf_note="Direct Eurostat EHIS nutrition survey with age breakdown.",
    ))

    # Acute current depressive symptoms (hlth_ehis_mh1e)
    url_mh, d_mh = _load_raw(raw_dir, "hlth_ehis_mh1e")
    v_mh = float(q_stat(d_mh, hlth_pb="DPR_MJR", isced11="TOTAL", age="TOTAL", time="2019")) / 100.0
    a_mh15 = float(q_stat(d_mh, hlth_pb="DPR_MJR", isced11="TOTAL", age="Y15-24", time="2019")) / 100.0
    a_mh35 = float(q_stat(d_mh, hlth_pb="DPR_MJR", isced11="TOTAL", age="Y35-44", time="2019")) / 100.0
    a_mh65 = float(q_stat(d_mh, hlth_pb="DPR_MJR", isced11="TOTAL", age="Y_GE65", time="2019")) / 100.0
    sp_mh = round(v_mh * den_15p, 6)
    out.append(_spec(
        200 + len(out) + 1,
        track="universal_floor",
        negative_role=None,
        action_hint="attending a structured weekly therapy intake group while coping with persistent low mood",
        age_hint=38,
        cadence_hint="once a week",
        domains=[("c.mental_health", "doing", "managing major depressive symptoms"), ("c.medical_care", "doing", "clinical mental health support")],
        level=1,
        freq={"per": "week", "typical": 1, "basis": "Weekly outpatient support attendance", "confidence": 0.78, "confidence_claim": "P(true typical frequency within x2)"},
        dur={"value": 50, "unit": "minute", "confidence": 0.8},
        dur_basis="Standard 50-minute outpatient therapy session.",
        pv=_make_pv(
            share_pure=sp_mh,
            basis=f"{sp_mh*100:.2f}% whole-pop ({v_mh*100:.1f}% of EU pop 15+ x {den_15p:.3f}); EHIS DPR_MJR 2019",
            src_name="Eurostat EHIS Mental Health hlth_ehis_mh1e (DPR_MJR, 2019)",
            src_url=url_mh,
            year=2019,
            region="EU-27",
            kind="survey",
            confidence=0.82,
            den_pop="EU-27 residents aged 15+ (85.16% of total)",
            den_share=den_15p,
            den_url="Eurostat demo_pjanbroad 2023 (https://population.un.org/wpp/)",
            typical_age_val=38.0,
            stage_rates={"young adulthood": a_mh15, "adulthood": a_mh35, "older age": a_mh65},
            rel_age_points=[(19.5, a_mh15), (39.5, a_mh35), (72.0, a_mh65)],
            subpop_share=v_mh,
            subpop_label="Eurostat EHIS DPR_MJR major depressive symptoms (2019)",
            regional_input=v_mh,
        ),
        conf_note="Direct Eurostat EHIS mental health survey.",
    ))

    # 2) EU-SILC ilc_scp03 (cultural/sport events), ilc_scp07 (artistic practice), ilc_scp19 (volunteering) -> 10 specs
    url_s3, d_s3 = _load_raw(raw_dir, "ilc_scp03")
    url_s7, d_s7 = _load_raw(raw_dir, "ilc_scp07")
    url_s19, d_s19 = _load_raw(raw_dir, "ilc_scp19")
    silc_specs = [
        (d_s3, url_s3, 2015, {"acl00": "AC521", "frequenc": "GE4"}, "universal_floor", "buying weekend matinee cinema tickets four times a year with college classmates", 23, "four times a year", ("year", 4, 0.8), (2, "hour", 0.82), [("c.film_tv_video", "doing", "frequent cinema attendance"), ("c.crafts_hobbies", "doing", "recreational film outing")]),
        (d_s3, url_s3, 2015, {"acl00": "AC522A", "frequenc": "GE4"}, "universal_floor", "attending seasonal symphony and stage theatre matinees at the municipal concert hall", 44, "four times a year", ("year", 4, 0.8), (2, "hour", 0.82), [("c.performing_arts", "doing", "frequent live performance attendance"), ("f.concert", "doing", "attending live performances")]),
        (d_s3, url_s3, 2015, {"acl00": "AC523H", "frequenc": "GE4"}, "universal_floor", "touring regional archaeological ruins and historic abbey collections on weekend excursions", 48, "four times a year", ("year", 4, 0.8), (90, "minute", 0.8), [("c.cultural_visits", "doing", "frequent heritage site visits"), ("f.attending_museum", "doing", "attending museums and cultural sites")]),
        (d_s3, url_s3, 2015, {"acl00": "AC525", "frequenc": "GE4"}, "universal_floor", "cheering from stadium bleachers at regional league football matches across the season", 31, "four times a year", ("year", 4, 0.8), (2, "hour", 0.82), [("c.sport_spectating", "doing", "attending live sports matches"), ("c.sport_participation", "impacted", "sports event community")]),
        (d_s7, url_s7, 2015, {"frequenc": "DAY"}, "high_value", "practicing charcoal figure drawing and watercolor studies at a sunlit studio easel", 26, "every day", ("day", 1, 0.85), (60, "minute", 0.78), [("c.visual_arts", "doing", "daily artistic practice"), ("f.art_art_performing_visual", "doing", "visual arts practice")]),
        (d_s7, url_s7, 2015, {"frequenc": "WEEK"}, "high_value", "rehearsing polyphonic choral pieces and brass arrangements with a community arts ensemble", 33, "once a week", ("week", 1, 0.85), (90, "minute", 0.78), [("c.performing_arts", "doing", "weekly artistic practice"), ("f.activity_cultural_participating_performance", "doing", "participating in performance activities")]),
        (d_s7, url_s7, 2015, {"frequenc": "1M"}, "universal_floor", "throwing stoneware mugs at a neighborhood ceramics workshop once a month", 37, "once a month", ("month", 1, 0.84), (2, "hour", 0.78), [("c.visual_arts", "doing", "monthly artistic craft"), ("c.crafts_hobbies", "doing", "monthly pottery hobby")]),
        (d_s19, url_s19, 2022, {"acl00": "AC41A"}, "high_value", "coordinating weekend food-pantry inventory and donor logistics for a registered charity", 46, "once a week", ("week", 1, 0.78), (3, "hour", 0.78), [("c.volunteering", "doing", "formal volunteering"), ("f.activity_volunteer", "doing", "volunteer activities")]),
        (d_s19, url_s19, 2022, {"acl00": "AC42A"}, "universal_floor", "driving an elderly neighbor to outpatient pharmacy pickups and helping carry parcels", 50, "once a week", ("week", 1, 0.75), (45, "minute", 0.76), [("c.mutual_aid", "doing", "informal voluntary help"), ("c.neighbours_community", "doing", "neighborhood mutual aid")]),
        (d_s19, url_s19, 2022, {"acl00": "AC43A"}, "high_value", "speaking at a municipal zoning hearing and drafting a residents' bike-lane petition", 43, "once a year", ("year", 1, 0.8), (90, "minute", 0.76), [("c.political_participation", "doing", "active citizenship"), ("c.political_participation", "doing", "local civic advocacy")]),
    ]
    for d_cur, url_cur, yr, fkw, track, hint, age_h, cad_h, (per, typ, fconf), (dval, dunit, dconf), doms in silc_specs:
        v16 = float(q_stat(d_cur, age="Y_GE16", isced11="TOTAL", time=str(yr), **fkw)) / 100.0
        a16 = float(q_stat(d_cur, age="Y16-24", isced11="TOTAL", time=str(yr), **fkw) or v16*100) / 100.0
        a25 = float(q_stat(d_cur, age="Y25-34", isced11="TOTAL", time=str(yr), **fkw) or v16*100) / 100.0
        a45 = float(q_stat(d_cur, age="Y45-54", isced11="TOTAL", time=str(yr), **fkw) or v16*100) / 100.0
        a65 = float(q_stat(d_cur, age="Y_GE65", isced11="TOTAL", time=str(yr), **fkw) or v16*100) / 100.0
        e_lo = q_stat(d_cur, age="Y_GE16", isced11="ED0-2", time=str(yr), **fkw)
        e_hi = q_stat(d_cur, age="Y_GE16", isced11="ED5-8", time=str(yr), **fkw)
        sp = round(v16 * den_16p, 6)
        extra_ctx = {}
        if e_lo is not None and e_hi is not None:
            extra_ctx = {
                "community": {
                    "education_isced_0_2": {"share": max(1e-5, float(e_lo) / 100.0), "source": f"Eurostat EU-SILC ISCED 0-2 ({yr})", "confidence": 0.84},
                    "education_isced_5_8": {"share": max(1e-5, float(e_hi) / 100.0), "source": f"Eurostat EU-SILC ISCED 5-8 ({yr})", "confidence": 0.84},
                }
            }
        pv = _make_pv(
            share_pure=sp,
            basis=f"{sp*100:.2f}% whole-pop ({v16*100:.1f}% of EU pop 16+ x {den_16p:.3f}); EU-SILC {yr}",
            src_name=f"Eurostat EU-SILC {yr} ({','.join(fkw.values())})",
            src_url=url_cur,
            year=yr,
            region="EU-27",
            kind="survey",
            confidence=0.84,
            den_pop="EU-27 residents aged 16+ (84.12% of total)",
            den_share=den_16p,
            den_url="Eurostat demo_pjangroup 2023 (https://population.un.org/wpp/)",
            typical_age_val=float(age_h),
            stage_rates={"young adulthood": a16, "adulthood": (a25 + a45) / 2.0, "older age": a65},
            rel_age_points=[(20.0, a16), (29.5, a25), (49.5, a45), (70.0, a65)],
            subpop_share=v16,
            subpop_label=f"Eurostat EU-SILC 16+ participation ({yr})",
            extra_context=extra_ctx,
            regional_input=v16,
        )
        freq = {"per": per, "typical": typ, "basis": f"Literal frequency/cadence ('{cad_h}')", "confidence": fconf, "confidence_claim": "P(true typical frequency within x2)"}
        dur = {"value": dval, "unit": dunit, "confidence": dconf}
        out.append(_spec(
            200 + len(out) + 1,
            track=track,
            negative_role=None,
            action_hint=hint,
            age_hint=age_h,
            cadence_hint=cad_h,
            domains=doms,
            level=2 if track == "high_value" else 1,
            freq=freq,
            dur=dur,
            dur_basis=f"Typical {dval}-{dunit} activity episode.",
            pv=pv,
            conf_note="Direct EU-SILC survey with age and educational attainment strata.",
        ))
    return out


def adapt_uoe_graduates(raw_dir: Path, pop: dict[str, int]) -> list[dict]:
    """28 high_value graduation credentials across Arts, Care, Law, Trades, Agri, Humanities, Science."""
    url, d = _load_raw(raw_dir, "educ_uoe_grad02")
    yr = "2022"
    # Tuple: (isced11, iscedf13, action_hint, age_hint, single_yr_cohort_key, domains)
    configs = [
        ("ED35", "F021", "completing a vocational conservatory certificate in stage craftsmanship and fine arts", 19, "SINGLE_YR_22", [("c.visual_arts", "doing", "vocational arts credential"), ("c.performing_arts", "doing", "studio arts training")]),
        ("ED35", "F071", "earning a vocational trade certificate in industrial electrical installation and testing", 19, "SINGLE_YR_22", [("c.skilled_trades", "doing", "vocational engineering trades diploma"), ("c.electrical_engineering", "doing", "electrical trade credential")]),
        ("ED35", "F073", "completing a secondary apprenticeship diploma in timber framing and building construction", 19, "SINGLE_YR_22", [("c.construction_trades", "doing", "vocational building trades"), ("f.building_construction", "doing", "building and construction")]),
        ("ED35", "F081", "receiving an upper-secondary agricultural vocational qualification in sustainable crop husbandry", 19, "SINGLE_YR_22", [("c.agri_forestry_fishing_work", "doing", "vocational agriculture qualification"), ("f.crop_gardener_grower_market", "doing", "crop growing")]),
        ("ED35", "F091", "graduating from a vocational nursing-assistant diploma program with hospital ward rotations", 20, "SINGLE_YR_22", [("c.healthcare_work", "doing", "vocational health credential"), ("c.eldercare", "doing", "care training")]),
        ("ED35", "F092", "earning a vocational social-care credential for supporting older adults in residential homes", 20, "SINGLE_YR_22", [("c.eldercare", "doing", "vocational welfare credential"), ("f.social_work", "doing", "social welfare training")]),
        ("ED35", "F101", "finishing a culinary and hotel-hospitality vocational qualification after kitchen practicums", 19, "SINGLE_YR_22", [("c.hospitality_work", "doing", "vocational culinary/hospitality qualification"), ("c.cooking", "doing", "culinary training")]),
        ("ED35", "F103", "earning a vocational public-safety and civil-protection responder diploma", 20, "SINGLE_YR_22", [("c.public_safety_emergency", "doing", "vocational security/safety credential"), ("c.security_services", "doing", "civil security training")]),
        ("ED6", "F011", "receiving a bachelor's degree in primary school education after completing student teaching", 22, "SINGLE_YR_22", [("c.teaching_profession", "doing", "bachelor's degree in education"), ("f.childhood_early_primary_school_teacher", "doing", "primary school teaching")]),
        ("ED6", "F021", "graduating with a bachelor's degree in studio fine arts after a public thesis exhibition", 22, "SINGLE_YR_22", [("c.visual_arts", "doing", "bachelor's in arts"), ("f.art_art_performing_visual", "doing", "visual and performing arts")]),
        ("ED6", "F022", "completing a bachelor's degree in modern European history and archival criticism", 22, "SINGLE_YR_22", [("c.history_science", "doing", "bachelor's in humanities"), ("f.history", "doing", "history scholarship")]),
        ("ED6", "F023", "earning a bachelor's degree in applied linguistics and literary translation", 22, "SINGLE_YR_22", [("c.language_learning", "doing", "bachelor's in languages"), ("f.language_linguistics", "doing", "language and linguistics")]),
        ("ED6", "F032", "graduating with a bachelor's degree in investigative journalism and broadcast reporting", 22, "SINGLE_YR_22", [("c.media_publishing", "doing", "bachelor's in journalism"), ("f.author_journalist_linguist", "doing", "journalism and writing")]),
        ("ED6", "F041", "completing a bachelor's degree in accounting and organizational management", 22, "SINGLE_YR_22", [("c.business_administration", "doing", "bachelor's in business"), ("f.accounting", "doing", "accounting studies")]),
        ("ED6", "F042", "receiving an undergraduate LLB law degree after moots in civil and constitutional procedure", 22, "SINGLE_YR_22", [("c.legal_profession", "doing", "bachelor's law degree"), ("c.legal_system", "doing", "legal studies")]),
        ("ED6", "F054", "earning a bachelor's degree in probability theory and applied statistics", 22, "SINGLE_YR_22", [("c.mathematics", "doing", "bachelor's in math and stats"), ("f.applied_mathematics", "doing", "applied mathematics")]),
        ("ED6", "F061", "completing a bachelor's degree in software systems and distributed computing", 22, "SINGLE_YR_22", [("c.computer_science", "doing", "bachelor's in ICT"), ("f.software", "doing", "software studies")]),
        ("ED6", "F073", "graduating with a bachelor's degree in architectural design and urban building science", 23, "SINGLE_YR_22", [("c.urban_planning", "doing", "bachelor's in architecture"), ("f.architecture", "doing", "architecture")]),
        ("ED6", "F082", "receiving a bachelor's degree in forest ecology and timberland management", 22, "SINGLE_YR_22", [("c.agri_forestry_fishing_work", "doing", "bachelor's in forestry"), ("c.ecology_science", "doing", "forest ecosystems")]),
        ("ED6", "F091", "earning a bachelor's degree in clinical nursing after completing surgical ward placements", 22, "SINGLE_YR_22", [("c.healthcare_work", "doing", "bachelor's in health/nursing"), ("f.midwifery_nursing_professional", "doing", "nursing profession")]),
        ("ED6", "F092", "graduating with a bachelor's degree in social work and family advocacy", 22, "SINGLE_YR_22", [("c.therapy_social_work", "doing", "bachelor's in social welfare"), ("f.social_work", "doing", "social work")]),
        ("ED7", "F042", "completing a master of laws degree specializing in European commercial arbitration", 25, "SINGLE_YR_27", [("c.legal_profession", "doing", "master's in law"), ("c.business_administration", "doing", "commercial regulation")]),
        ("ED7", "F084", "graduating with a professional master's qualification in clinical veterinary medicine", 25, "SINGLE_YR_27", [("c.healthcare_work", "doing", "veterinary degree"), ("f.assistant_technician_veterinary", "doing", "veterinary care")]),
        ("ED7", "F071", "receiving a master's degree in mechanical engineering after designing a wind-turbine gearbox", 25, "SINGLE_YR_27", [("c.mechanical_engineering", "doing", "master's in engineering"), ("f.architecture", "purpose", "structural design")]),
        ("ED7", "F091", "completing a master's degree in clinical pharmacy and hospital therapeutics", 25, "SINGLE_YR_27", [("c.healthcare_work", "doing", "master's in pharmacy/medicine"), ("f.pharmacy", "doing", "pharmacy")]),
        ("ED8", "F022", "defending a doctoral PhD dissertation in comparative philosophy and classical manuscripts", 30, "SINGLE_YR_27", [("c.philosophical_inquiry", "doing", "doctorate in humanities"), ("f.philosophy", "doing", "philosophy research")]),
        ("ED8", "F051", "receiving a PhD doctorate in molecular cell biology after defending peer-reviewed research", 29, "SINGLE_YR_27", [("c.life_sciences", "doing", "doctorate in biological sciences"), ("f.applied_biotechnology_microbiology", "doing", "biological sciences")]),
        ("ED8", "F053", "earning a PhD doctorate in experimental condensed-matter physics", 29, "SINGLE_YR_27", [("c.physics", "doing", "doctorate in physical sciences"), ("f.acoustics_ultrasonics", "doing", "physics research")]),
    ]
    out = []
    for ed, fc, hint, age_h, syr_key, doms in configs:
        cnt = q_stat(d, isced11=ed, iscedf13=fc, time=yr)
        assert cnt is not None and cnt > 0, f"missing UOE count for {ed}/{fc}"
        grads = int(cnt)
        # Annual EU-27 commencement incidence across whole population:
        sp = round(grads / pop["TOTAL"], 6)
        syr_pop = pop[syr_key]
        cohort_share = round(min(1.0, grads / syr_pop), 6)
        den_share = round(syr_pop / pop["TOTAL"], 4)
        pv = _make_pv(
            share_pure=sp,
            basis=f"Annual EU-27 graduation incidence: {grads:,} grads / 448.27M ({cohort_share*100:.2f}% single-yr cohort); UOE {ed}/{fc} {yr}",
            src_name=f"Eurostat UOE Graduates educ_uoe_grad02 ({ed}, {fc}, {yr})",
            src_url=url,
            year=int(yr),
            region="EU-27",
            kind="statistic",
            confidence=0.84,
            den_pop="EU-27 total population (448.27M; annual commencement flow)",
            den_share=1.0,
            den_url="Eurostat demo_pjanbroad 2023 (https://population.un.org/wpp/)",
            typical_age_val=float(age_h),
            stage_rates={"young adulthood": cohort_share} if age_h <= 25 else {"adulthood": cohort_share},
            extra_context={
                "demographics": {
                    "single_year_age_cohort_rate": {
                        "share": cohort_share,
                        "source": f"Eurostat UOE {ed}/{fc} grads ({grads:,}) / single-year cohort ({syr_pop:,}, share={den_share:.4f})",
                        "confidence": 0.85,
                    }
                }
            },
        )
        freq = {
            "per": "year",
            "typical": 1,
            "basis": "Annual EU-27 graduating-class commencement incidence (1 ceremony/year flow)",
            "confidence": 0.85,
            "confidence_claim": "P(true typical frequency within x2)",
        }
        dur = {"value": 2, "unit": "hour", "confidence": 0.8}
        out.append(_spec(
            300 + len(out) + 1,
            track="high_value",
            negative_role=None,
            action_hint=hint,
            age_hint=age_h,
            cadence_hint="at this year's summer commencement ceremony",
            domains=doms,
            level=2 if ed in ("ED35", "ED6") else 3,
            freq=freq,
            dur=dur,
            dur_basis="Formal university/vocational commencement or dissertation defense ceremony (~2 hours).",
            pv=pv,
            conf_note=f"Direct Eurostat UOE census count ({grads:,} graduates in EU-27, {yr}).",
        ))
    return out


def adapt_lfs_with_onet(raw_dir: Path, onet_path: Path, pop: dict[str, int]) -> list[dict]:
    """28 high_value work accomplishment & role specs combining Eurostat LFS (multi-age + NACE) & O*NET 31.0 DWAs."""
    url_eg, d_eg = _load_raw(raw_dir, "lfsa_egais")
    url_ei, d_ei = _load_raw(raw_dir, "lfsa_eisn2")
    dwas = {r["label"].lower(): r for r in (json.loads(l) for l in onet_path.read_text(encoding="utf-8").splitlines() if l.strip())}

    def pick_dwa(kw: str) -> str:
        for lbl in dwas:
            if kw in lbl:
                return dwas[lbl]["label"]
        return kw

    # (isco08, nace_or_None, dwa_kw, action_hint, age_h, cadence, freq_tup, dur_tup, conf, doms)
    items = [
        ("OC1", None, "develop organizational policies", "leading an executive budget and multi-year strategic planning review", 46, "once a month", ("month", 1, 0.78), (2, "hour", 0.78), 0.75, [("c.management_executive", "doing", "executive management"), ("f.administration_business_manager_service", "doing", "business administration management")]),
        ("OC1", "I", "maintain food, beverage, or equipment inventories", "overseeing kitchen supply costs and staffing rosters as a hotel operations manager", 43, "each weekday", ("week", 5, 0.8), (8, "hour", 0.78), 0.78, [("c.hospitality_work", "doing", "hospitality management"), ("c.management_executive", "doing", "operations supervision")]),
        ("OC2", "Q", "develop treatment plans for patients", "examining hospital ward charts and updating inpatient clinical care plans", 38, "each weekday", ("week", 5, 0.85), (8, "hour", 0.82), 0.78, [("c.healthcare_work", "doing", "healthcare professional practice"), ("f.doctor_medical", "doing", "medical practice")]),
        ("OC2", "P", "review professional literature", "delivering a morning undergraduate lecture and advising graduate seminar papers", 41, "each weekday", ("week", 5, 0.85), (8, "hour", 0.8), 0.8, [("c.teaching_profession", "doing", "higher/school teaching"), ("c.higher_education", "doing", "university teaching")]),
        ("OC2", "M", "verify accuracy of records", "auditing statutory balance sheets and signing off on annual corporate tax filings", 36, "each weekday", ("week", 5, 0.84), (8, "hour", 0.8), 0.76, [("c.finance_accounting", "doing", "professional accounting and audit"), ("f.accounting", "doing", "accounting")]),
        ("OC2", "J", "enter commands, instructions", "designing backend database migrations and reviewing production software code", 33, "each weekday", ("week", 5, 0.85), (8, "hour", 0.82), 0.78, [("c.software_development", "doing", "software engineering"), ("f.analyst_application_developer_software", "doing", "software development")]),
        ("OC2", "R", "review art or design materials", "curating archival conservation notes for a regional museum sculpture exhibition", 39, "each weekday", ("week", 5, 0.8), (7, "hour", 0.78), 0.76, [("c.cultural_visits", "purpose", "museum curation"), ("c.visual_arts", "doing", "arts and cultural professional work")]),
        ("OC2", "O", "interpret the meaning of information", "drafting administrative regulatory guidance for a municipal public-transit authority", 44, "each weekday", ("week", 5, 0.82), (8, "hour", 0.8), 0.76, [("c.government_services", "doing", "public administration professional"), ("c.public_administration", "doing", "policy drafting")]),
        ("OC3", "Q", "test patient heart or lung functioning", "calibrating bedside ECG telemetry and assisting nurses during cardiology clinics", 35, "each weekday", ("week", 5, 0.84), (8, "hour", 0.8), 0.76, [("c.healthcare_work", "doing", "health associate technician"), ("f.associate_midwifery_nursing_professional", "doing", "clinical support")]),
        ("OC3", "C", "determine design criteria or specifications", "running quality-control tolerance tests on precision turbine castings on a factory line", 37, "each weekday", ("week", 5, 0.82), (8, "hour", 0.8), 0.76, [("c.manufacturing", "doing", "industrial engineering technician"), ("c.mechanical_engineering", "doing", "quality specifications")]),
        ("OC3", "J", "monitor broadcasting operations", "coordinating live studio audio feeds and microwave links during evening television news", 34, "each weekday", ("week", 5, 0.8), (8, "hour", 0.78), 0.75, [("c.media_publishing", "doing", "broadcast engineering technician"), ("c.digital_tool_use", "doing", "broadcast control")]),
        ("OC3", "K", "estimate costs of products", "underwriting commercial property insurance policies and reviewing client claim risk files", 38, "each weekday", ("week", 5, 0.82), (8, "hour", 0.8), 0.76, [("c.insurance_risk", "doing", "insurance associate professional"), ("f.associate_financial_mathematical_professional", "doing", "financial associate work")]),
        ("OC4", "O", "classify materials according to standard systems", "indexing civil land-deed filings and issuing certified municipal birth extracts", 42, "each weekday", ("week", 5, 0.82), (8, "hour", 0.82), 0.78, [("c.government_services", "doing", "public registry clerical work"), ("c.business_administration", "doing", "administrative records")]),
        ("OC4", "H", "verify accuracy of records", "verifying customs freight manifests and scheduling port warehouse dock slots", 40, "each weekday", ("week", 5, 0.82), (8, "hour", 0.8), 0.76, [("c.transport_logistics", "doing", "transport recording clerk"), ("f.clerk_material_recording_transport", "doing", "material-recording and transport clerks")]),
        ("OC5", "G", "refer customers to appropriate personnel", "advising hardware-store customers on timber fasteners and ringing up contractor orders", 29, "each weekday", ("week", 5, 0.82), (8, "hour", 0.8), 0.8, [("c.retail_work", "doing", "retail sales work"), ("c.customer_service", "doing", "in-store client assistance")]),
        ("OC5", "I", "maintain food, beverage, or equipment inventories", "preparing dinner mise-en-place and grilling main courses during a busy bistro service", 31, "each weekday", ("week", 5, 0.82), (8, "hour", 0.8), 0.78, [("c.hospitality_work", "doing", "commercial kitchen and service work"), ("f.cook", "doing", "professional cooking")]),
        ("OC5", "Q", "teach basic living", "assisting older assisted-living residents with morning mobility routines and meals", 41, "each weekday", ("week", 5, 0.82), (8, "hour", 0.8), 0.78, [("c.eldercare", "doing", "personal care worker"), ("f.adult_care_household_physical", "doing", "physical care support")]),
        ("OC6", "A", "locate natural resources", "operating a combine harvester during late-summer wheat harvest and logging grain moisture", 48, "each weekday", ("week", 5, 0.8), (9, "hour", 0.78), 0.8, [("c.agri_forestry_fishing_work", "doing", "skilled agricultural production"), ("f.crop_gardener_grower_market", "doing", "crop farming")]),
        ("OC6", None, "communicate with the public on environmental", "marking selective-felling timber stands and checking sapling survival in a municipal forest", 49, "each weekday", ("week", 5, 0.78), (8, "hour", 0.78), 0.75, [("c.agri_forestry_fishing_work", "doing", "skilled forestry work"), ("c.environmental_stewardship", "doing", "sustainable forest stewardship")]),
        ("OC7", "F", "measure materials to mark reference points", "framing roof rafters and squaring custom oak window sills on a residential building site", 39, "each weekday", ("week", 5, 0.84), (8, "hour", 0.8), 0.8, [("c.construction_trades", "doing", "skilled building trade"), ("f.building_construction", "doing", "building and construction")]),
        ("OC7", "C", "maintain mechanical equipment", "machining precision steel pump shafts on a CNC lathe to blueprint tolerances", 41, "each weekday", ("week", 5, 0.84), (8, "hour", 0.8), 0.78, [("c.skilled_trades", "doing", "metalwork craft and trade"), ("c.manufacturing", "doing", "precision fabrication")]),
        ("OC7", "G", "maintain mechanical equipment", "diagnosing hybrid vehicle brake hydraulics and calibrating wheel alignment sensors", 34, "each weekday", ("week", 5, 0.82), (8, "hour", 0.8), 0.76, [("c.skilled_trades", "doing", "automotive repair trade"), ("c.driving", "purpose", "vehicle safety repair")]),
        ("OC8", "H", "operate ships or other watercraft", "piloting a scheduled regional freight haul across overnight highway corridors", 45, "each weekday", ("week", 5, 0.84), (9, "hour", 0.8), 0.8, [("c.transport_logistics", "doing", "commercial freight operator"), ("c.driving", "doing", "heavy transport driving")]),
        ("OC8", "C", "confer with others to resolve production problems", "monitoring automated bottling line sensors and clearing packaging conveyor jams", 40, "each weekday", ("week", 5, 0.82), (8, "hour", 0.8), 0.78, [("c.manufacturing", "doing", "industrial plant and machine operation"), ("c.skilled_trades", "overlap", "equipment troubleshooting")]),
        ("OC9", "E", "maintain facilities", "sorting curbside household recycling streams along an automated municipal recovery belt", 42, "each weekday", ("week", 5, 0.8), (8, "hour", 0.8), 0.76, [("c.waste_recycling", "doing", "municipal waste sorting and recovery"), ("f.disposal_management_waste", "doing", "waste management")]),
        ("OC9", "I", "prepare compounds or solutions", "sanitizing hotel guest rooms and restocking fresh linens between midday checkouts", 38, "each weekday", ("week", 5, 0.82), (7, "hour", 0.78), 0.76, [("c.cleaning_laundry", "doing", "commercial housekeeping"), ("c.hospitality_work", "doing", "hotel support service")]),
        ("OC0", None, "supervise maintenance workers", "leading morning readiness inspections and field radio drills for an engineering platoon", 28, "each weekday", ("week", 5, 0.8), (9, "hour", 0.78), 0.8, [("c.military_defence", "doing", "armed forces service"), ("c.security_services", "doing", "defence operations")]),
        ("OC2", "K", "prepare financial documents", "building stress-test liquidity models for corporate bond portfolios at an asset manager", 34, "each weekday", ("week", 5, 0.82), (9, "hour", 0.78), 0.76, [("c.finance_accounting", "doing", "financial analytics professional"), ("f.econometrics_economics_finance_general", "doing", "finance and economics")]),
    ]
    out = []
    for oc, nace, dwa_kw, hint, age_h, cad_h, (per, typ, fconf), (dval, dunit, dconf), rconf, doms in items:
        dwa_lbl = pick_dwa(dwa_kw)
        # Age curve always comes from lfsa_egais for exact ISCO major group
        tot_oc = float(q_stat(d_eg, isco08=oc, age="Y_GE15", wstatus="EMP", time="2023")) * 1000.0
        n15 = float(q_stat(d_eg, isco08=oc, age="Y15-24", wstatus="EMP", time="2023")) * 1000.0
        n25 = float(q_stat(d_eg, isco08=oc, age="Y25-49", wstatus="EMP", time="2023")) * 1000.0
        n50 = float(q_stat(d_eg, isco08=oc, age="Y50-64", wstatus="EMP", time="2023")) * 1000.0
        n65 = q_stat(d_eg, isco08=oc, age="Y_GE65", wstatus="EMP", time="2023")
        n65 = float(n65) * 1000.0 if n65 else None

        if nace is not None:
            v_cell = q_stat(d_ei, isco08=oc, nace_r2=nace, age="Y_GE15", time="2023")
            assert v_cell is not None, f"missing lfsa_eisn2 for {oc}/{nace}"
            emp_cnt = float(v_cell) * 1000.0
            src_url = url_ei
            src_name = f"Eurostat LFS lfsa_eisn2 ({oc} x NACE {nace}, 2023)"
            code_tag = f"lfsa_eisn2 {oc}x{nace}"
        else:
            emp_cnt = tot_oc
            src_url = url_eg
            src_name = f"Eurostat LFS lfsa_egais ({oc}, 2023)"
            code_tag = f"lfsa_egais {oc}"

        sp = round(emp_cnt / pop["TOTAL"], 6)
        scale = emp_cnt / tot_oc if tot_oc > 0 else 1.0
        s15 = min(1.0, (n15 * scale) / pop["Y15-24"])
        s25 = min(1.0, (n25 * scale) / pop["Y25-49"])
        s50 = min(1.0, (n50 * scale) / pop["Y50-64"])
        stages = {"young adulthood": s15, "adulthood": (s25 * pop["Y25-49"] + s50 * pop["Y50-64"]) / (pop["Y25-49"] + pop["Y50-64"])}
        rel_pts = [(19.5, s15), (37.0, s25), (57.0, s50)]
        if n65 is not None and n65 > 0:
            s65 = min(1.0, (n65 * scale) / pop["Y65+"])
            stages["older age"] = s65
            rel_pts.append((70.0, s65))
        pv = _make_pv(
            share_pure=sp,
            basis=f"{sp*100:.2f}% EU pop ({emp_cnt/1000:.1f}k workers / 448.27M); {code_tag} 2023; work focus: {dwa_lbl[:45]}",
            src_name=src_name,
            src_url=src_url,
            year=2023,
            region="EU-27",
            kind="statistic",
            confidence=rconf,
            den_pop="EU-27 total population (448.27M; all ages)",
            den_share=1.0,
            den_url="Eurostat demo_pjanbroad 2023 (https://population.un.org/wpp/)",
            typical_age_val=float(age_h),
            stage_rates=stages,
            rel_age_points=rel_pts,
        )
        freq = {"per": per, "typical": typ, "basis": f"Standard full-time occupational workweek ('{cad_h}')", "confidence": fconf, "confidence_claim": "P(true typical frequency within x2)"}
        dur = {"value": dval, "unit": dunit, "confidence": dconf}
        out.append(_spec(
            400 + len(out) + 1,
            track="high_value",
            negative_role=None,
            action_hint=hint,
            age_hint=age_h,
            cadence_hint=cad_h,
            domains=doms,
            level=2,
            freq=freq,
            dur=dur,
            dur_basis=f"Typical {dval}-{dunit} occupational shift.",
            pv=pv,
            conf_note=f"Eurostat LFS {code_tag} + O*NET 31.0 DWA ('{dwa_lbl}'); conf calibrated for ISCO/NACE breadth.",
        ))
    return out


def adapt_crime_justice(raw_dir: Path) -> list[dict]:
    """14 non-graphic negative_utility specs balanced across investigator, victim, perpetrator."""
    url_cj, d_cj = _load_raw(raw_dir, "crim_just_job_de")
    url_cr, d_cr = _load_raw(raw_dir, "crim_off_cat_de")
    yr = "2022"

    out = []
    # Investigator roles (5): 3 from crim_just_job_de + 2 specialized enforcement from crim_off_cat_de
    inv_jobs = [
        ("OC2612A", "presiding over a morning civil-fraud evidentiary hearing and issuing a written judicial ruling", 49, "each weekday", ("week", 5, 0.84), (7, "hour", 0.8), 0.84, [("c.legal_system", "doing", "professional judge adjudication"), ("c.legal_profession", "doing", "judicial work")]),
        ("OC5412", "interviewing neighborhood witnesses and securing forensic CCTV logs after a store break-in", 35, "each weekday", ("week", 5, 0.84), (8, "hour", 0.8), 0.84, [("c.public_safety_emergency", "doing", "police detective investigation"), ("c.theft_property_crime", "purpose", "investigating property crime")]),
        ("PRISA", "supervising correctional education workshops and afternoon headcounts at a regional prison facility", 42, "each weekday", ("week", 5, 0.82), (8, "hour", 0.8), 0.84, [("c.incarceration", "doing", "correctional prison supervision"), ("c.security_services", "doing", "institutional security")]),
    ]
    for oc, hint, age_h, cad_h, (per, typ, fconf), (dval, dunit, dconf), rconf, doms in inv_jobs:
        p100k = float(q_stat(d_cj, isco08=oc, unit="P_HTHAB", time=yr))
        sp = round(p100k / 100000.0, 6)
        pv = _make_pv(
            share_pure=sp,
            basis=f"{p100k:.2f} per 100k ({sp*100:.4f}% of DE pop); Eurostat crim_just_job {oc} {yr}",
            src_name=f"Eurostat Criminal Justice Personnel crim_just_job ({oc}, DE {yr})",
            src_url=url_cj,
            year=int(yr),
            region="Germany",
            kind="statistic",
            confidence=rconf,
            den_pop="Germany total population (~83.24M, all ages)",
            den_share=1.0,
            den_url=url_cj,
            typical_age_val=float(age_h),
            stage_rates={"adulthood": sp},
        )
        out.append(_spec(
            500 + len(out) + 1,
            track="negative_utility",
            negative_role="investigator",
            action_hint=hint,
            age_hint=age_h,
            cadence_hint=cad_h,
            domains=doms,
            level=2,
            freq={"per": per, "typical": typ, "basis": f"Literal workday cadence ('{cad_h}')", "confidence": fconf, "confidence_claim": "P(true typical frequency within x2)"},
            dur={"value": dval, "unit": dunit, "confidence": dconf},
            dur_basis="Standard full-time public justice/investigative shift.",
            pv=pv,
            conf_note="Direct Eurostat national registry of justice personnel.",
        ))

    offenses = [
        ("ICCS07041", "investigator", "tracing layered shell-company wire transfers for a municipal anti-money-laundering task force", 40, "once a month", ("month", 1, 0.72), (3, "hour", 0.75), 0.74, [("c.fraud_deception", "purpose", "investigating money laundering"), ("c.finance_accounting", "doing", "forensic financial tracing")]),
        ("ICCS0903", "investigator", "capturing server intrusion logs and locking compromised accounts during a municipal cyber audit", 33, "once a month", ("month", 1, 0.72), (3, "hour", 0.75), 0.74, [("c.cybersecurity", "doing", "investigating cyber intrusion"), ("f.cyberattack", "doing", "responding to acts against computer systems")]),
        ("ICCS05012", "victim", "filing an official police report and insurance inventory after discovering a broken patio lock at home", 44, "once a year", ("year", 1, 0.75), (90, "minute", 0.75), 0.82, [("c.theft_property_crime", "impacted", "victim of residential burglary"), ("c.insurance_risk", "doing", "filing property claim")]),
        ("ICCS0502", "victim", "reporting stolen merchandise and handing store inventory receipts to a responding patrol officer", 38, "once a year", ("year", 1, 0.74), (60, "minute", 0.75), 0.82, [("c.theft_property_crime", "impacted", "victim of theft"), ("f.theft", "impacted", "theft")]),
        ("ICCS0701", "victim", "disputing unauthorized invoice wire transfers with her bank's fraud department after an online scam", 47, "once a year", ("year", 1, 0.75), (60, "minute", 0.75), 0.82, [("c.fraud_deception", "impacted", "victim of fraud"), ("f.fraud", "impacted", "fraud")]),
        ("ICCS05021", "victim", "completing a stolen-vehicle police affidavit and municipal registration freeze for a missing hatchback", 36, "once a year", ("year", 1, 0.74), (90, "minute", 0.75), 0.8, [("c.theft_property_crime", "impacted", "motor vehicle theft victim"), ("c.driving", "impacted", "vehicle loss")]),
        ("ICCS0401", "victim", "providing a non-graphic police statement after having a locked backpack snatched at a tram stop", 29, "once a year", ("year", 1, 0.74), (60, "minute", 0.75), 0.82, [("c.theft_property_crime", "impacted", "robbery victim reporting"), ("f.robbery", "impacted", "robbery")]),
        ("ICCS0701", "perpetrator", "entering a court plea after falsifying municipal commercial-grant expense invoices for personal gain", 41, "once a year", ("year", 1, 0.74), (2, "hour", 0.75), 0.78, [("c.fraud_deception", "doing", "commercial fraud offense"), ("f.fraud", "doing", "fraud")]),
        ("ICCS0703", "perpetrator", "facing formal prosecution after offering a concealed cash kickback to skew a municipal tender", 46, "once a year", ("year", 1, 0.72), (2, "hour", 0.75), 0.78, [("c.corruption", "doing", "corruption and bribery offense"), ("f.bribery", "doing", "bribery")]),
        ("ICCS1002", "perpetrator", "being fined in environmental court for unlawfully dumping commercial construction solvents on vacant land", 43, "once a year", ("year", 1, 0.74), (2, "hour", 0.75), 0.78, [("c.environmental_harm", "doing", "unlawful waste dumping"), ("f.disposal_management_waste", "doing", "illegal waste disposal")]),
        ("ICCS0903", "perpetrator", "being charged with unauthorized credential harvesting against a regional logistics database", 28, "once a year", ("year", 1, 0.72), (2, "hour", 0.75), 0.78, [("c.cybersecurity", "doing", "unlawful act against computer systems"), ("f.cyberattack", "doing", "computer system intrusion")]),
    ]
    for iccs, role, hint, age_h, cad_h, (per, typ, fconf), (dval, dunit, dconf), rconf, doms in offenses:
        p100k = q_stat(d_cr, iccs=iccs, unit="P_HTHAB", time=yr)
        if p100k is None:
            p100k = q_stat(d_cr, iccs=iccs, unit="P_HTHAB", time="2021")
        assert p100k is not None, f"missing crim_off_cat for {iccs}"
        sp = round(float(p100k) / 100000.0, 6)
        pv = _make_pv(
            share_pure=sp,
            basis=f"{float(p100k):.2f} recorded cases/100k ({sp*100:.4f}% pop/yr); Eurostat crim_off_cat {iccs} {yr}",
            src_name=f"Eurostat Police-Recorded Offences crim_off_cat ({iccs}, DE {yr})",
            src_url=url_cr,
            year=int(yr),
            region="Germany",
            kind="statistic",
            confidence=rconf,
            den_pop="Germany total population (~83.24M, all ages)",
            den_share=1.0,
            den_url=url_cr,
            typical_age_val=float(age_h),
            stage_rates={"adulthood": sp},
        )
        out.append(_spec(
            500 + len(out) + 1,
            track="negative_utility",
            negative_role=role,
            action_hint=hint,
            age_hint=age_h,
            cadence_hint=cad_h,
            domains=doms,
            level=2,
            freq={"per": per, "typical": typ, "basis": f"Annual police-recorded incidence ('{cad_h}')", "confidence": fconf, "confidence_claim": "P(true typical frequency within x2)"},
            dur={"value": dval, "unit": dunit, "confidence": dconf},
            dur_basis="Official reporting or court appearance duration.",
            pv=pv,
            conf_note=f"Eurostat crim_off_cat {iccs}; role={role}, non-graphic institutional framing.",
        ))
    return out


def build_all_specs(raw_dir: Path, hetus_path: Path, onet_path: Path, existing_path: Path | None = None) -> list[dict]:
    pop = _eu_demographics(raw_dir)
    cards = load_all_cards(ROOT)
    known = {c["id"] for c in cards}

    specs = []
    specs.extend(adapt_hetus(hetus_path, pop))
    specs.extend(adapt_isoc(raw_dir, pop))
    specs.extend(adapt_ehis_and_ilc(raw_dir, pop))
    specs.extend(adapt_uoe_graduates(raw_dir, pop))
    specs.extend(adapt_lfs_with_onet(raw_dir, onet_path, pop))
    specs.extend(adapt_crime_justice(raw_dir))

    # Re-index cleanly 001..N & assert domain validity + strict prevalence schema
    seen_hints = set()
    if existing_path and existing_path.exists():
        for l in existing_path.read_text(encoding="utf-8").splitlines():
            if l.strip():
                seen_hints.add(" ".join(json.loads(l)["statement"].lower().split()[:8]))

    final = []
    for i, s in enumerate(specs, 1):
        s["id"] = f"li119.r7.{i:03d}"
        for d in s["intended_domains"]:
            assert d["id"] in known, f"{s['id']}: unknown domain {d['id']}"
        pv = s["notes"]["prevalence"]
        cred._validate_prevalence_checked({k: v for k, v in pv.items() if k != "denominator"})
        final.append(s)
    return final


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw-dir", type=Path, default=Path("/tmp/li125_r7/raw"))
    ap.add_argument("--hetus", type=Path, default=ROOT / "data/library/sources/hetus_tus_00age_ptp_rt.json")
    ap.add_argument("--onet", type=Path, default=ROOT / "data/fine/sources/onet_dwa.jsonl")
    ap.add_argument("--existing", type=Path, default=ROOT / "data/library/li119/events_r1_r6_2026-12-09.jsonl")
    ap.add_argument("--out", type=Path, default=Path("/tmp/li125_r7/r7_registry_specs.jsonl"))
    args = ap.parse_args(argv)

    specs = build_all_specs(args.raw_dir, args.hetus, args.onet, args.existing)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(json.dumps(s, ensure_ascii=False) for s in specs) + "\n", encoding="utf-8")

    from collections import Counter
    tracks = Counter(s["track"] for s in specs)
    roles = Counter(s["negative_role"] for s in specs if s["negative_role"])
    fines = {d["id"] for s in specs for d in s["intended_domains"] if d["id"].startswith("f.")}
    rel_age_cnt = sum("share_by_relative_age" in s["notes"]["prevalence"] for s in specs)
    stage_cnt = sum("share_global_by_stage" in s["notes"]["prevalence"] for s in specs)
    ctx_cnt = sum("context_rates" in s["notes"]["prevalence"] for s in specs)
    print(f"Wrote {len(specs)} R7 specs -> {args.out}")
    print(f"Tracks: {dict(tracks)} | Negative roles: {dict(roles)}")
    print(f"Distinct fine domains covered: {len(fines)} | stage={stage_cnt}, rel_age={rel_age_cnt}, ctx={ctx_cnt}")


if __name__ == "__main__":
    main()
