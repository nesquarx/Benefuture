"""S5 (LI.122): restate once-in-a-life events from annual flow to stock.

Pure rarity of a once-in-a-life event is the share of the whole population who have ever had it. The annual flow (graduates a year / population) understates
that by roughly the number of cohorts alive, so it is kept only as a context rate. Eurostat does not publish attainment by field of education, so the stock
of a field-and-level cell is the tertiary (or vocational, or upper-secondary) attainment stock times the cell's share of that level's 2022 graduates
(`educ_uoe_grad02`), a lower bound that treats each person as holding one degree; the basis says so and the confidence is low.

Reads the 2026-12-10 notes for each event's level and field, writes into the 2026-12-11 file. Fetches live from the Eurostat dissemination API.
Run: python3 tools/li119_restate_stock.py
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

LI119 = Path(__file__).resolve().parent.parent / "data" / "library" / "li119"
SRC, DST = LI119 / "events_r1_r7_2026-12-10.jsonl", LI119 / "events_r1_r7_2026-12-11.jsonl"
API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
Q = "format=JSON&lang=en"
STOCK_URL = API + "edat_lfs_9901?geo=EU27_2020&sex=T&age=Y15-74&time=2023&" + Q
GRAD_URL = API + "educ_uoe_grad02?geo=EU27_2020&sex=T&time=2022&unit=NR&" + Q
POP_URL = API + "demo_pjanbroad?geo=EU27_2020&sex=T&age=TOTAL&time=2023&" + Q
UPSEC_URL = API + "edat_lfse_03?geo=EU27_2020&sex=T&age=Y20-24&isced11=ED3-8&time=2023&" + Q
WDI = "https://api.worldbank.org/v2/country/WLD/indicator/"
WHO = "https://www.who.int/news-room/fact-sheets/detail/palliative-care"
IDS = [f"li119.r7.{n:03d}" for n in range(61, 89)]


def get(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return json.load(r)


def cell(d, **sel):
    """The single value of a JSON-stat cube at the given category codes."""
    idx = 0
    for dim, size in zip(d["id"], d["size"]):
        cats = d["dimension"][dim]["category"]["index"]
        i = cats[sel[dim]] if dim in sel else 0
        idx = idx * size + i
    return d["value"].get(str(idx))


def main():
    stock, grad, pop = get(STOCK_URL), get(GRAD_URL), get(POP_URL)
    N = cell(pop, age="TOTAL")
    st = {k: cell(stock, isced11=k) * 1000 for k in ("ED5-8", "ED35_45", "ED3-8")}
    g = lambda l, f: cell(grad, isced11=l, iscedf13=f)
    tert_total = g("ED5", "TOTAL") + g("ED6", "TOTAL") + g("ED7", "TOTAL") + g("ED8", "TOTAL")
    voc_total = g("ED35", "TOTAL") + g("ED45", "TOTAL")
    up = get(UPSEC_URL)
    up2024 = cell(up, isced11="ED3-8") / 100
    cds = get(WDI + "SP.DYN.CDRT.IN?format=json&date=2024")[1][0]["value"]
    wpop = get(WDI + "SP.POP.TOTL?format=json&date=2024")[1][0]["value"]
    deaths = cds / 1000 * wpop
    pal = 25.7e6 * 0.14

    old = {json.loads(l)["id"]: json.loads(l) for l in SRC.read_text().splitlines() if l.strip()}
    rows = [json.loads(l) for l in DST.read_text().splitlines() if l.strip()]
    den = {"population": f"EU-27 total population ({N / 1e6:.2f}M, 1 January 2023)", "share_of_population": 1.0,
           "source": "Eurostat demo_pjanbroad TOTAL 2023 (" + POP_URL + ")"}
    freq = {"per": "lifetime", "typical": 1, "basis": "A person is awarded a given degree or diploma once (stock restated, LI.122)", "confidence": 0.9,
            "confidence_claim": "P(true typical frequency within x2)"}
    report = {}
    for r in rows:
        i = r["id"]
        pv, notes = r["notes"]["prevalence"], r["notes"]
        if i in IDS:
            m = re.search(r"UOE (ED\w+)/(F\d+)", old[i]["notes"]["prevalence"]["basis"])
            L, F = m.groups()
            flow = g(L, F)
            if L == "ED35":
                level_stock, base_total, key, tab = st["ED35_45"], voc_total, "ED35_45", "vocational upper-secondary or post-secondary attainment"
                cv = 0.35
            else:
                level_stock, base_total, key, tab = st["ED5-8"], tert_total, "ED5-8", "tertiary attainment"
                cv = 0.40
            field_share = flow / base_total
            share = level_stock / N * field_share
            basis = (f"Stock, ever held: {level_stock / N:.2%} of EU-27 pop with {key} (edat_lfs_9901, 2023) x {field_share:.2%} share of 2022 {L} degrees "
                     f"in {F} (educ_uoe_grad02)")
            ctx_label = f"annual_graduates_{L}_{F}_per_population"
            ctx = {"share": round(flow / N, 6), "confidence": 0.85,
                   "source": f"Eurostat educ_uoe_grad02 {L}/{F} 2022: {flow:,} graduates / EU-27 population {N:,} (annual flow)"}
            conf_note = (f"Stock = {tab} stock ({level_stock / 1e6:.2f}M aged 15-74, edat_lfs_9901 2023) / population {N:,} x field share {flow:,}/{base_total:,} of 2022 graduates; "
                         "attainment by field is unpublished, so this is a lower bound (one degree per person, 75+ excluded).")
            src = {"kind": "statistic", "name": f"Eurostat edat_lfs_9901 ({key}, 15-74, 2023) and educ_uoe_grad02 ({L}, {F}, 2022)", "url": STOCK_URL, "year": 2023, "region": "EU-27"}
            new_share, conf, extra_src = share, cv, GRAD_URL
        elif i == "li119.r6.002":
            new_share = st["ED3-8"] / N
            basis = f"Stock, ever completed: {new_share:.2%} of EU-27 pop (aged 15-74 with upper-secondary or higher, edat_lfs_9901 ED3-8, 2023) over the whole population"
            ctx_label = "upper_secondary_attainment_aged_20_24"
            ctx = {"share": round(up2024, 4), "confidence": 0.85, "source": "Eurostat edat_lfse_03 ED3-8, aged 20-24, EU-27, 2023 (attainment of the age group)"}
            conf_note = ("Stock = persons 15-74 with at least upper-secondary attainment / total population; those 75+ and under 15 are not in the numerator, so it is a "
                         "slight lower bound. The age-20-24 attainment rate is kept as a context rate for age privilege.")
            src = {"kind": "statistic", "name": "Eurostat edat_lfs_9901 (ED3-8, 15-74, 2023)", "url": STOCK_URL, "year": 2023, "region": "EU-27"}
            conf, extra_src = 0.65, UPSEC_URL
        elif i == "li119.r6.016":
            new_share = pal / deaths
            basis = (f"Ever, share of lives: {new_share:.2%} = 25.7M in last year of life in need x 14% receiving (WHO palliative-care fact sheet) / {deaths / 1e6:.1f}M deaths "
                     "(WDI 2024)")
            ctx_label = "annual_crude_death_rate"
            ctx = {"share": round(cds / 1000, 6), "confidence": 0.9, "source": "World Bank WDI SP.DYN.CDRT.IN 2024: 7.55 deaths per 1,000 (annual flow)"}
            conf_note = ("Share of lives ending with palliative care = (25.7M in need in the last year of life x 14% receiving) / (crude death rate x world population). "
                         "The WHO 14% is for all 56.8M in need and is assumed to apply to the last-year group.")
            src = {"kind": "statistic", "name": "WHO palliative care fact sheet; World Bank WDI SP.DYN.CDRT.IN and SP.POP.TOTL 2024", "url": WHO, "year": 2024, "region": "World"}
            conf, extra_src = 0.3, WDI + "SP.DYN.CDRT.IN?format=json&date=2024"
        else:
            continue
        pv.update({"share_pure": round(new_share, 6), "share_engaged": round(new_share, 6), "cohort": "all", "confidence": conf, "basis": basis, "source": src,
                   "denominator": den if i != "li119.r6.016" else {"population": "world population (all ages, 8.14B)", "share_of_population": 1.0,
                                                                    "source": "World Bank WDI SP.POP.TOTL 2024 (" + WDI + "SP.POP.TOTL?format=json&date=2024)"},
                   "context_rates": {"demographics": {ctx_label: ctx}}})
        for k in ("share_global_by_stage", "share_by_relative_age", "age_source"):
            pv.pop(k, None)
        notes["frequency"] = dict(freq)
        notes["confidence_notes"] = [conf_note]
        notes["sources"] = [src["url"], extra_src]
        report[i] = (pv["share_pure"], conf)
    DST.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    json.dump(report, sys.stdout, indent=0)
    print()
    print("N", N, "stock", st, "tert_total", tert_total, "voc_total", voc_total, "up2024", up2024, "deaths", deaths)


if __name__ == "__main__":
    main()
