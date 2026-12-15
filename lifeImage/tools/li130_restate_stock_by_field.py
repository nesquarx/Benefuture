"""LI.130: restate the credential stock events from direct per-person stocks by field, where a source supports it (LI.124 confidences).

`tools/li119_restate_stock.py` restated 28 graduation and diploma events (li119.r7.061-088) as Eurostat level stock x the field's share of annual graduates
(Eurostat publishes no attainment by field), confidence 0.35-0.40. This script replaces, in `events_r1_r7_2026-12-11.jsonl`, the figure of every event for
which a fetched per-person stock by field exists, keeping the annual flow and the superseded Eurostat estimate in `context_rates`. Also restates r5.043
(giving birth) as the share of the whole population who have ever given birth. The denominator is the source country's total population (LI.110: a rate,
not a country size). Events whose field family is far wider than the event are left on their Eurostat figure (listed in UNSOURCED).

Every number below was fetched on 2026-12-11 from the cited table; none is estimated by hand.
  PUMS  = ACS 2023 1-year PUMS person file (https://www2.census.gov/programs-surveys/acs/data/pums/2023/1-Year/csv_pus.zip), weights PWGTP, persons with
          SCHL (attainment) in the stated levels (21 bachelor's, 22 master's, 23 professional, 24 doctorate) and FOD1P (field of first bachelor's major,
          dictionary https://www2.census.gov/programs-surveys/acs/tech_docs/pums/data_dict/PUMS_Data_Dictionary_2023.csv). `pums_counts()` recomputes them from an
          extracted csv_pus.zip. Population: ACS B01003 2023 (334,914,896; equals the PUMS weight sum).
  SC    = Statistics Canada Census 2021 table 98-10-0414-01 (highest certificate, diploma or degree by major field of study, CIP 2021; Canada, all ages 15+,
          count), read through the WDS getDataFromCubePidCoordAndLatestNPeriods at the coordinate stated per event. Population: table 98-10-0001-01, 36,991,981.
  SDR   = NSF NCSES Survey of Doctorate Recipients 2021, Table 1-1 (U.S.-residing doctoral scientists and engineers by fine field of doctorate, all employment
          statuses). Population: ACS B01003 2021 (331,893,745).
  CPS   = US Census Bureau CPS Fertility Supplement, Historical Table 1 (percent childless and number of women by age, June 2024).
Run: python3 tools/li130_restate_stock_by_field.py   (idempotent)
"""
import csv
import json
import sys
from pathlib import Path

DST = Path(__file__).resolve().parent.parent / "data" / "library" / "li119" / "events_r1_r7_2026-12-11.jsonl"

POP_US23, POP_US21, POP_CA21 = 334_914_896, 331_893_745, 36_991_981
U_PUMS = "https://www2.census.gov/programs-surveys/acs/data/pums/2023/1-Year/csv_pus.zip"
U_ACS23 = "https://data.census.gov/api/access/data/table?id=ACSDT1Y2023.B01003&g=0100000US"
U_ACS21 = "https://data.census.gov/api/access/data/table?id=ACSDT1Y2021.B01003&g=0100000US"
U_SC = "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=9810041401"
U_SC_POP = "https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=9810000101"
U_SDR = "https://ncses.nsf.gov/pubs/nsf23319/assets/data-tables/tables/nsf23319-tab001-001.xlsx"
U_CPS = "https://www2.census.gov/programs-surveys/demo/tables/fertility/time-series/his-cps/h1.xlsx"

PUMS_FIELDS = {"2304": "Elementary Education", "6000+6007": "Fine Arts + Studio Arts", "6402+6403": "History + United States History", "2601": "Linguistics And Comparative Language And Literature",
               "1902": "Journalism", "6201": "Accounting", "3702": "Statistics And Decision Science", "2102": "Computer Science", "1401": "Architecture", "1302": "Forestry",
               "6107": "Nursing", "5404": "Social Work", "2414": "Mechanical Engineering", "6108": "Pharmacy Pharmaceutical Sciences And Administration"}
# id -> (kind, count, field label, extra, confidence, note)
# kind PUMS: count of persons with that FOD1P and SCHL in `extra`; SC: Census 2021 cell at `extra` (coordinate); SDR: table row; OCC: PUMS OCCP 3250.
SPEC = {
    "069": ("PUMS", 2_597_019, "FOD1P 2304 Elementary Education", "SCHL 21-24", 0.82, "exact field (primary school education = elementary education)"),
    "070": ("PUMS", 1_120_395, "FOD1P 6000 Fine Arts + 6007 Studio Arts", "SCHL 21-24", 0.78, "exact field, two ACS codes"),
    "071": ("PUMS", 1_713_139, "FOD1P 6402 History + 6403 United States History", "SCHL 21-24", 0.78, "field-level history; the event's European focus is a subset"),
    "072": ("PUMS", 188_915, "FOD1P 2601 Linguistics And Comparative Language And Literature", "SCHL 21-24", 0.72, "close field: literary translation partly sits in foreign-language codes 2602-2603"),
    "073": ("PUMS", 707_381, "FOD1P 1902 Journalism", "SCHL 21-24", 0.82, "exact field"),
    "074": ("PUMS", 3_088_202, "FOD1P 6201 Accounting", "SCHL 21-24", 0.72, "close field: organizational management sits in business management codes"),
    "075": ("SC", 113_315, "CIP 22 Legal professions and studies, bachelor's degree highest (Canada; LLB/JD are bachelor-level there)", "1.21.1.1.4.12.1.0.0.0", 0.65,
            "close field: the United States has no undergraduate law degree, so the nearest per-field stock is Canadian"),
    "076": ("PUMS", 92_743, "FOD1P 3702 Statistics And Decision Science", "SCHL 21-24", 0.80, "exact field"),
    "077": ("PUMS", 2_074_811, "FOD1P 2102 Computer Science", "SCHL 21-24", 0.78, "exact field, software systems sit within computer science"),
    "078": ("PUMS", 624_847, "FOD1P 1401 Architecture", "SCHL 21-24", 0.80, "exact field"),
    "079": ("PUMS", 105_950, "FOD1P 1302 Forestry", "SCHL 21-24", 0.80, "exact field"),
    "080": ("PUMS", 4_005_894, "FOD1P 6107 Nursing", "SCHL 21-24", 0.85, "exact field"),
    "081": ("PUMS", 855_439, "FOD1P 5404 Social Work", "SCHL 21-24", 0.85, "exact field"),
    "082": ("SC", 36_215, "CIP 22 Legal professions and studies, master's degree highest (Canada)", "1.21.1.1.4.15.1.0.0.0", 0.60, "2-digit family, mostly law; includes LLM holders"),
    "083": ("OCC", 117_030, "PUMS OCCP 3250 Veterinarians (employed persons)", "all SCHL", 0.45,
            "proxy: practising veterinarians stand for holders of the professional veterinary degree (the degree itself has no field-by-level table); a lower bound"),
    "084": ("PUMS", 426_223, "FOD1P 2414 Mechanical Engineering", "SCHL 22", 0.50, "proxy: master's holders whose bachelor's was mechanical engineering (the master's field is not asked); excludes doctorate-level holders and other bachelor's routes"),
    "085": ("PUMS", 155_134, "FOD1P 6108 Pharmacy Pharmaceutical Sciences And Administration", "SCHL 22 + 23", 0.50, "proxy: pharmacy bachelor's field with a master's or professional degree (PharmD)"),
    "086": ("SC", 5_460, "CIP 38 Philosophy and religious studies, earned doctorate highest (Canada)", "1.13.1.1.4.16.1.0.0.0", 0.55, "2-digit family; includes religious studies; highest-degree field only"),
    "087": ("SDR", 36_000, "Cell, cellular biology, and molecular biology (fine field of doctorate)", "Table 1-1", 0.78, "exact fine field; U.S.-residing science and engineering doctorates from U.S. institutions, under 76: a lower bound"),
    "088": ("SDR", 48_900, "Physics (fine field of doctorate)", "Table 1-1", 0.75, "field-level physics; condensed matter is a subfield; a lower bound as for 087"),
    "064": ("SC2", (44_450, 110_375), "CIP 01 Agricultural and veterinary sciences, apprenticeship/trades + college diploma highest (Canada)", ("1.49.1.1.4.6.1.0.0.0", "1.49.1.1.4.9.1.0.0.0"), 0.40,
            "2-digit family wider than crop husbandry (about 2-3x); non-university sub-bachelor credentials"),
    "066": ("SC2", (2_475, 95_340), "CIP 44 Public administration and social service professions, apprenticeship/trades + college diploma highest (Canada)", ("1.27.1.1.4.6.1.0.0.0", "1.27.1.1.4.9.1.0.0.0"), 0.40,
            "2-digit family wider than elder-care social work (about 2-3x); non-university sub-bachelor credentials"),
    "068": ("SC2", (23_560, 171_940), "CIP 43 Security and protective services, apprenticeship/trades + college diploma highest (Canada)", ("1.61.1.1.4.6.1.0.0.0", "1.61.1.1.4.9.1.0.0.0"), 0.55,
            "2-digit family close to public-safety responder diplomas; non-university sub-bachelor credentials"),
}
UNSOURCED = {
    "061": "CIP 50 (visual and performing arts) is 3-5x wider than a stage-craft conservatory certificate",
    "062": "CIP 46 (construction trades) is about 4x wider than industrial electrical installation",
    "063": "CIP 46 (construction trades) is about 4x wider than timber framing",
    "065": "CIP 51 (health professions) is about 5x wider than nursing-assistant diplomas",
    "067": "CIP 12 (culinary, entertainment and personal services) is dominated by personal services (hairdressing) and is about 3x wider",
}
# CPS June 2024: women (thousands) and percent childless by age group, 15-19 ... 45-50 (Historical Table 1, rows 'PERCENT CHILDLESS' and 'NUMBER OF WOMEN', year 2024)
CPS_N = [10758, 10677, 10743, 11575, 11228, 10946, 11934]
CPS_CHILDLESS = [97.8, 85.0, 63.0, 40.3, 23.2, 18.8, 14.9]
PUMS_WOMEN_51P = 62_223_842  # PUMS 2023, SEX=2 and AGEP>=51, sum PWGTP


def pums_counts(csv_dir):
    """Recompute the PUMS counts from the extracted csv_pus.zip (psam_pusa.csv, psam_pusb.csv): {(fod1p, schl): weight}, total weight, women 51+, OCCP 3250."""
    agg, tot, w51, vet = {}, 0, 0, 0
    for f in ("psam_pusa.csv", "psam_pusb.csv"):
        with open(Path(csv_dir) / f, newline="") as fh:
            for row in csv.DictReader(fh):
                w = int(row["PWGTP"])
                tot += w
                if row["SEX"] == "2" and int(row["AGEP"]) >= 51:
                    w51 += w
                if row["OCCP"].strip() == "3250":
                    vet += w
                if row["FOD1P"].strip():
                    k = (row["FOD1P"].strip(), row["SCHL"].strip())
                    agg[k] = agg.get(k, 0) + w
    return agg, tot, w51, vet


def main():
    rows = [json.loads(line) for line in DST.read_text().splitlines() if line.strip()]
    report = {}
    ever_f = sum(n * 1000 * (1 - c / 100) for n, c in zip(CPS_N, CPS_CHILDLESS))
    older = PUMS_WOMEN_51P * (1 - CPS_CHILDLESS[-1] / 100)
    parity_share = (ever_f + older) / POP_US23
    for r in rows:
        i = r["id"]
        n, pv, notes = i.split(".")[-1], r["notes"]["prevalence"], r["notes"]
        if i == "li119.r5.043":
            old = dict(share=pv["share_pure"], conf=pv["confidence"])
            flow = {"share": old["share"], "confidence": 0.88, "source": "World Bank WDI SP.DYN.CBRT.IN 2024: crude birth rate 16.27 per 1,000, global (annual flow)"}
            if "women_ever_given_birth" in (pv.get("context_rates") or {}).get("demographics", {}):
                continue
            src = {"kind": "statistic", "name": "US Census Bureau CPS Fertility Supplement, Historical Table 1 (June 2024), with ACS 2023 PUMS", "url": U_CPS, "year": 2024, "region": "United States"}
            basis = (f"Stock, ever given birth: {parity_share:.2%} = women 15-50 with a child ever born ({ever_f / 1e6:.1f}M, CPS 2024 Table 1) + women 51+ ({PUMS_WOMEN_51P / 1e6:.1f}M, PUMS) x 85.1% parous, over {POP_US23 / 1e6:.1f}M")
            pv.update({"share_pure": round(parity_share, 6), "share_engaged": round(parity_share, 6), "cohort": "all", "confidence": 0.70, "basis": basis, "source": src,
                       "denominator": {"population": f"US total population ({POP_US23 / 1e6:.2f}M, ACS 2023)", "share_of_population": 1.0, "source": f"ACS B01003 2023 ({U_ACS23})"},
                       "context_rates": {"demographics": {"births_per_population_per_year_world": flow, "women_ever_given_birth_15_50_per_women_15_50": {
                           "share": round(ever_f / (sum(CPS_N) * 1000), 4), "confidence": 0.85, "source": "CPS June 2024 Historical Table 1, women 15-50 (percent with a child ever born)"}}}})
            notes["sources"] = [U_CPS, U_PUMS, U_ACS23]
            cn = (f"Women 15-50: {ever_f / 1e6:.2f}M = sum of women by age group (thousands {CPS_N}) x (1 - percent childless {CPS_CHILDLESS}); women 51+ {PUMS_WOMEN_51P:,} (ACS 2023 PUMS, SEX 2, AGEP 51+) x (1 - 14.9%); population {POP_US23:,} (ACS B01003 2023). "
                  "Share of the whole population who have ever given birth (men are in the denominator). Direct for women 15-50 (CPS); women 51+ are not tabulated there, so "
                  "their share is taken equal to the 45-50 group's completed parity (older cohorts were somewhat less often childless, so a slight lower bound); "
                  "CPS June 2024 and ACS 2023 are one year apart. The annual crude birth rate it replaced is kept in context_rates. One country (US), not the world; a rate, not a size (LI.110).")
            notes["confidence_notes"] = cn if isinstance(notes.get("confidence_notes"), str) else [cn]
            report[i] = (pv["share_pure"], 0.70)
            continue
        if not i.startswith("li119.r7.") or n not in SPEC:
            continue
        kind, cnt, label, extra, conf, note = SPEC[n]
        if not str(pv["source"]["name"]).startswith("Eurostat"):
            continue  # already restated
        old_share, old_conf = pv["share_pure"], pv["confidence"]
        if kind == "SC2":
            cnt_total = sum(cnt)
        else:
            cnt_total = cnt
        if kind in ("PUMS", "OCC"):
            pop, popname, popurl, tab, url = POP_US23, "US total population (334.91M, ACS 2023)", U_ACS23, "ACS 2023 1-year PUMS", U_PUMS
            how = f"{cnt_total:,} persons ({label}; {extra}; PWGTP)"
            tabname = f"ACS 2023 PUMS ({label})"
        elif kind == "SDR":
            pop, popname, popurl, tab, url = POP_US21, "US total population (331.89M, ACS 2021)", U_ACS21, "NSF NCSES SDR 2021 Table 1-1", U_SDR
            how = f"{cnt_total:,} US-residing doctoral scientists and engineers ({label}; NSF SDR 2021 Table 1-1, nsf23319-tab001-001)"
            tabname = f"NSF NCSES SDR 2021 Table 1-1 ({label})"
        else:
            pop, popname, popurl, tab, url = POP_CA21, "Canada total population (36.99M, Census 2021)", U_SC_POP, "Statistics Canada 98-10-0414-01", U_SC
            how = f"{cnt_total:,} persons aged 15+ ({label}; Statistics Canada Census 2021 table 98-10-0414-01, coordinate {extra if kind == 'SC' else ' + '.join(extra)}, Count)"
            tabname = f"Statistics Canada Census 2021 98-10-0414-01 ({label})"
        share = cnt_total / pop
        short = label.split(" (")[0].split(", ")[0] if kind in ("SC", "SC2") else label.split(" (")[0]
        basis = f"Stock, ever held: {share:.3%} = {cnt_total:,} / {pop:,} ({tab}, {short})"[:200]
        assert "\n" not in basis
        src = {"kind": "statistic", "name": tabname, "url": url, "year": 2023 if kind in ("PUMS", "OCC") else (2021), "region": "United States" if kind != "SC" and kind != "SC2" else "Canada"}
        ctx = dict(pv.get("context_rates", {}).get("demographics", {}))
        ctx["superseded_eurostat_stock_lower_bound"] = {"share": old_share, "confidence": old_conf, "source": "Eurostat edat_lfs_9901 level stock x educ_uoe_grad02 field share of annual graduates (LI.122), no attainment by field published"}
        pv.update({"share_pure": round(share, 6), "share_engaged": round(share, 6), "cohort": "all", "confidence": conf, "basis": basis, "source": src,
                   "denominator": {"population": popname, "share_of_population": 1.0, "source": f"{popname.split(' (')[0]} ({popurl})"}, "context_rates": {"demographics": ctx}})
        notes["sources"] = [url, popurl]
        notes["confidence_notes"] = [f"Direct per-person stock by field: {how}; {note}. Whole-population share over {pop:,}; the annual graduate flow and the superseded Eurostat estimate are kept in context_rates."]
        report[i] = (pv["share_pure"], conf)
    DST.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    json.dump(report, sys.stdout, indent=0)
    print()
    print("unsourced", UNSOURCED)


if __name__ == "__main__":
    main()
