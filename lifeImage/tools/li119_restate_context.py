"""S2 and S3 (LI.111(3), LI.122): shares restricted by context the statement does not state are restated at the whole population.

S2, r5.023 (walking, no age stated): the whole-population walking rate from Eurostat HETUS (tus_00age, AC611, participation rate, all ages, 2010, median of the
country series), times the share of the EU-27 population aged 15+ (demo_pjanbroad); age rates (20-24, 65+) are privilege inputs.
S3, r4.27 (coordinated doxxing campaign): the Pew per-person rates of severe online harassment, adults (State of Online Harassment, 2021) and teens (Teens and
Cyberbullying, 2022), times their population shares; a superset of doxxing campaigns, so low confidence.
Reads and rewrites data/library/li119/events_r1_r7_2026-12-11.jsonl. Run: python3 tools/li119_restate_context.py
"""
import json
import statistics
import urllib.request
from pathlib import Path

DST = Path(__file__).resolve().parent.parent / "data" / "library" / "li119" / "events_r1_r7_2026-12-11.jsonl"
API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
HETUS = API + "tus_00age?acl00=AC611&sex=T&unit=PTP_RT&time=2010&format=JSON&lang=en"
POP = API + "demo_pjanbroad?geo=EU27_2020&sex=T&age=TOTAL&time=2023&format=JSON&lang=en"
POP_BROAD = API + "demo_pjanbroad?geo=EU27_2020&sex=T&age=Y_LT15&time=2023&format=JSON&lang=en"
PEW_ADULT = "https://www.pewresearch.org/internet/2021/01/13/the-state-of-online-harassment/"
PEW_TEEN = "https://www.pewresearch.org/internet/2022/12/15/teens-and-cyberbullying-2022/"
ADULT18, TEEN12_17 = 0.7079, 0.0982  # UN WPP 2024 shares used throughout the notes (https://population.un.org/wpp/)


def get(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return json.load(r)


def hetus_rates():
    d = get(HETUS)
    ages, geo = d["dimension"]["age"]["category"]["index"], d["dimension"]["geo"]["category"]["index"]
    n = len(geo)
    out = {}
    for a in ("TOTAL", "Y20-24", "Y_GE65"):
        v = [d["value"][str(ages[a] * n + gi)] for gi in geo.values() if str(ages[a] * n + gi) in d["value"]]
        out[a] = (statistics.median(v) / 100, len(v))
    return out


def main():
    rows = [json.loads(l) for l in DST.read_text().splitlines() if l.strip()]
    rates = hetus_rates()
    total = list(get(POP)["value"].values())[0]
    lt15 = list(get(POP_BROAD)["value"].values())[0]
    ge15 = 1 - lt15 / total
    for r in rows:
        pv = r["notes"]["prevalence"]
        if r["id"] == "li119.r5.023":
            rate, k = rates["TOTAL"]
            share = round(rate * ge15, 4)
            pv.update({
                "share_pure": share, "share_engaged": share, "cohort": "all", "confidence": 0.7,
                "basis": f"{rate:.1%} of people walk on a diary day (HETUS AC611, median of {k} country series, 2010) x {ge15:.2%} of the EU-27 population aged 15+; no age is stated",
                "source": {"kind": "survey", "name": "Harmonised European Time Use Surveys (Eurostat tus_00age AC611, participation rate, 2010)", "url": HETUS, "year": 2010, "region": "Europe"},
                "denominator": {"population": f"EU-27 population aged 15+ ({ge15:.2%}; the survey covers ages 15 and over)", "share_of_population": round(ge15, 4),
                                "source": "Eurostat demo_pjanbroad 2023: " + f"{total - lt15:,} aged 15+ of {total:,} (" + POP + ")"},
                "context_rates": {"demographics": {"subpopulation_rate": {"share": rate, "confidence": 0.75,
                                                                          "source": f"Eurostat tus_00age AC611 all ages, median of {k} country series, 2010"}}},
                "share_global_by_stage": {"young adulthood": round(rates["Y20-24"][0], 4), "older age": round(rates["Y_GE65"][0], 4)},
                "age_source": "Eurostat tus_00age AC611 2010: median participation rate of the country series, ages 20-24 (young adulthood) and 65+ (older age)",
            })
            pv.pop("typical_age", None)
            r["notes"].pop("typical_age", None)
            fr = r["notes"]["frequency"]
            fr["daily_participation"].update({"share_per_day": rate, "basis": f"HETUS 2010 AC611 walking and hiking, all-age diary-day participation, median of {k} country series"})
            r["notes"]["confidence_notes"] = ["Whole-population walking rate (LI.111(3)): the statement states no age, so no age group is assumed; the 65+ rate is a privilege input."]
            r["notes"]["sources"] = [HETUS, POP]
        elif r["id"] == "li119.r4.27":
            adults, teens, any_a, any_t = 0.25, 0.10, 0.41, 0.46
            sp = round(adults * ADULT18 + teens * TEEN12_17, 4)
            se = round(any_a * ADULT18 + any_t * TEEN12_17, 4)
            pv.update({
                "share_pure": sp, "share_engaged": se, "cohort": "all", "confidence": 0.3,
                "basis": "Ever: severe online harassment, 25% of US adults 18+ (Pew 2021) x 70.79% + 10% of teens physically threatened online (Pew 2022) x 9.82%; a superset of doxxing campaigns",
                "source": {"kind": "survey", "name": "Pew Research Center, The State of Online Harassment (2021)", "url": PEW_ADULT, "year": 2021, "region": "United States"},
                "denominator": {"population": "adults 18+ (70.79%) and teens 12-17 (9.82%) of the world population", "share_of_population": round(ADULT18 + TEEN12_17, 4),
                                "source": "UN WPP 2024 (18+ = 70.79%, 12-17 = 9.82%, https://population.un.org/wpp/)"},
                "context_rates": {"demographics": {
                    "us_adults_severe_online_harassment_2020": {"share": 0.25, "confidence": 0.8, "source": "Pew State of Online Harassment (2021): 25% of US adults experienced more severe harassment"},
                    "us_adults_18_29_severe_2020": {"share": 0.48, "confidence": 0.8, "source": "Pew State of Online Harassment (2021): 48% of 18-29 year olds, 32% of 30-49, 12% of 50+"},
                    "us_teens_physically_threatened_online_2022": {"share": 0.10, "confidence": 0.8, "source": "Pew Teens and Cyberbullying 2022: 10% of teens 13-17 physically threatened online"},
                    "us_teens_false_rumors_2022": {"share": 0.22, "confidence": 0.8, "source": "Pew Teens and Cyberbullying 2022: 22% of teens 13-17 had false rumors spread"}}},
                "share_global_by_stage": {"adolescence": 0.10, "young adulthood": 0.48},
                "age_source": "Pew 2021 (ages 18-29: 48% severe) and Pew 2022 (teens 13-17: 10% physically threatened); UN WPP 2024 stage shares",
            })
            pv.pop("typical_age", None)
            r["notes"].pop("typical_age", None)
            r["notes"]["sources"] = [PEW_ADULT, PEW_TEEN, "https://population.un.org/wpp/"]
            r["notes"]["confidence_notes"] = ["Per-person rate of severe online harassment across ages (S3): Pew adults 25% and teens 10% physically threatened, 'ever', US, converted to the whole population. "
                                              "A doxxing campaign is a subset of severe harassment and no source gives its rate, so this overstates and the confidence is low."]
    DST.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(rates, ge15)


if __name__ == "__main__":
    main()
