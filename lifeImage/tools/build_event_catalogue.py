#!/usr/bin/env python3
"""Build lifeImage/data/events/catalogue_v1.jsonl (wave 1 of the scale-spanning event statement catalogue, LI.76, LI.77).

Inputs (all in the repository):
  data/events/catalogue_v1_src/*.txt   authored statements, one per line: code|field,field|text
      code = band digit 1-6 [t trivial | p peak] [! harm] [@lang] [:span band digit]
  lifeimage/eventgen/catalog.py        event kinds, paraphrased (source "eventgen", seed record = kind key)
  data/events/calibration/aggregates_v1.jsonl   de-identified calibration snippets (source "eventgen", seed record = file line)
  data/fine/sources/{atus,esco_isco,onet}.jsonl and data/fine/candidates_v0.jsonl
      licence-cleared statement templates (source "seeded", seed record = source code), LI.77

Row: {id, wave, text, scale_band, span_band, sector_hint, field_hints, harm, source, lang, extreme, shapes, seed}.
Ids are "w<wave>-" + sha1(normalised text)[:8]: stable across rebuilds and across waves.
The held-out 10% is drawn with a recorded seed (the first of HELDOUT_SEED_BASE + k whose development set still meets coverage).

Run from the repository's lifeImage/ directory:  python3 tools/build_event_catalogue.py
"""
import difflib
import hashlib
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
WAVE = 1
HELDOUT_SEED_BASE = 20261128
BANDS = ["momentary", "minutes", "hours-day", "weeks-months", "years", "lifetime-generations"]
LANGS = {"es", "hi", "sw", "ja", "ar", "pt"}
OUT = ROOT / "data/events/catalogue_v1.jsonl"
OUT_HELD = ROOT / "data/events/catalogue_v1_heldout.jsonl"
SRC = ROOT / "data/events/catalogue_v1_src"


def load_fields():
    fields, sector = [], {}
    for line in open(ROOT / "data/coarse/seed_v3.jsonl"):
        r = json.loads(line)
        if r["id"].startswith("c."):
            fields.append(r["id"])
            ups = [l["id"] for l in r["links"] if l["rel"] == "upstream" and l["id"].startswith("s.")]
            sector[r["id"]] = ups[0]
    return fields, sector


FIELDS, SECTOR = load_fields()
FIELDSET = set(FIELDS)


def norm(t):
    return re.sub(r"[^\w]+", "", t.lower())


def make_id(text):
    return f"w{WAVE}-" + hashlib.sha1(norm(text).encode()).hexdigest()[:8]


REP = re.compile(r"(for the (first|second|third|\w+th|\w+dredth) time|\bevery\b|\beach\b|\bagain\b|once more|as on most days|\bfirst time\b|\bher first\b|\bhis first\b|\bnightly\b|"
                 r"every morning|as every|as she does|as he does|again and again|for the \w+ time)", re.I)
QTY = re.compile(r"(\d|\b(two|three|four|five|six|seven|eight|nine|ten|twelve|twenty|forty|fifty|hundred|thousand|dozen)\b|[０-９一二三四五六七八九十百千]|[٠-٩]|[०-९])", re.I)
COMP = re.compile(r"(\band then\b|, then\b|, and\b|\band also\b|\bwhile\b|\bbefore\b|\bafter\b|;| y luego | और फिर | kisha | そして|、.*[。]$)", re.I)
PROF = re.compile(r"(works as|serves as|qualifies as|trains as|\bas a |\bas an |\bis a\b|credential|degree|plans to|expects to|considers herself|considers himself|career|certificate|licen[cs]e|apprentice|"
                  r"occupation group|diploma|doctorate|qualif)", re.I)


def shapes(text, scale, span):
    s = []
    if COMP.search(text): s.append("compound")
    if QTY.search(text): s.append("quantity")
    if REP.search(text): s.append("repetition")
    if PROF.search(text): s.append("profile")
    if max(scale, span) >= 4: s.append("long-span")
    return s


def row(text, scale, span, fields, harm, source, lang="en", extreme=None, seed=None):
    fields = [f for f in dict.fromkeys(fields)]
    for f in fields:
        if f not in FIELDSET:
            raise ValueError(f"unknown field {f} in: {text}")
    return {"id": make_id(text), "wave": WAVE, "text": text, "scale_band": BANDS[scale], "span_band": BANDS[span], "sector_hint": SECTOR[fields[0]],
            "field_hints": fields, "harm": bool(harm), "source": source, "lang": lang, "extreme": extreme,
            "shapes": shapes(text, scale, span) if lang == "en" else [], "seed": seed}


CODE = re.compile(r"^([1-6])([tp])?(!)?(?:@(\w+))?(?::([1-6]))?$")


def load_authored():
    rows, errs = [], []
    for p in sorted(SRC.glob("*.txt")):
        for n, line in enumerate(p.read_text().splitlines(), 1):
            if not line.strip() or line.startswith("#"):
                continue
            try:
                code, fl, text = line.split("|", 2)
                m = CODE.match(code)
                if not m: raise ValueError("bad code " + code)
                band, ext, harm, lang, span = m.groups()
                if lang and lang not in LANGS: raise ValueError("bad lang " + lang)
                fields = ["c." + f.strip() for f in fl.split(",") if f.strip()]
                rows.append(row(text.strip(), int(band) - 1, int(span or band) - 1, fields, harm, "authored", lang or "en",
                                {"t": "trivial", "p": "peak"}.get(ext), None))
            except Exception as e:
                errs.append(f"{p.name}:{n}: {e}")
    return rows, errs


WHO = ["farmer", "teacher", "nurse", "student", "driver", "shopkeeper", "retired woman", "young man", "mother", "engineer", "fisherman", "clerk", "tailor", "father", "miner", "cook"]
PLACE = ["Kenya", "India", "Brazil", "Japan", "Egypt", "Mexico", "Poland", "Indonesia", "Nigeria", "Peru", "Vietnam", "Turkey", "Morocco", "Canada", "Bangladesh", "Tanzania",
         "Colombia", "the Philippines", "Ethiopia", "Spain", "Ghana", "Iran", "Chile", "Pakistan", "Sweden", "South Korea", "Nepal", "Senegal"]
BAND3_KEYS = {"sleep", "employment", "study_class", "sport", "walking_hiking", "travel_leisure", "cinema_visit", "live_performance", "cultural_site_visit", "sports_event",
              "visiting_feasts", "religious_service", "computer_games", "own_use_production", "television"}
TS_BAND = {"minutes/hours": 1, "day": 2, "weeks-months": 3, "years": 4, "life transition": 4}


def load_eventgen():
    from lifeimage.eventgen import catalog as c
    rows = []
    rnd = random.Random(7)
    for k in c.ALL:
        flds = ["c." + x.split("c.")[-1] if not x.startswith("c.") else x for x in list(k.content) + list(k.outcome)]
        flds = [f for f in dict.fromkeys(flds) if f in FIELDSET][:3]
        if not flds:
            continue
        band = TS_BAND.get(k.timescale, 3)
        if k.timescale == "minutes/hours" and k.key in BAND3_KEYS:
            band = 2
        for v in range(2 if k.neg else 1):
            who, place = rnd.choice(WHO), rnd.choice(PLACE)
            t = k.stmt.format(who=who, place=place)
            if t[-1] != ".": t += "."
            if v == 1:
                t = t[:-1] + (", as on most days." if k.timescale in ("minutes/hours", "day") else ", for the first time." if k.timescale == "life transition" else ".")
            rows.append(row(t, band, band, flds, k.neg, "eventgen", "en", None, {"db": "eventgen.catalog", "record": k.key}))
    return rows


HARM_RE = re.compile(r"(victim|stolen|assault|fraud|convicted|suspected|abuse|violence|attacked|burgl|robbed|defrauded|crime|harass|illness|diagnosed|lost a job|disab)", re.I)
SNIP_BAND = {"minutes/hours": 1, "day": 2, "weeks-months": 3, "years": 4, "life transition": 4}


def load_snippets(limit=30):
    seen, cand = set(), []
    for n, line in enumerate(open(ROOT / "data/events/calibration/aggregates_v1.jsonl"), 1):
        r = json.loads(line)
        for s in r.get("event_snippets", []):
            a = s["action"]
            flds = [d for d in s.get("domains", []) if d in FIELDSET]
            if a in seen or not flds:
                continue
            seen.add(a)
            cand.append((n, s, flds))
    random.Random(11).shuffle(cand)
    rows = []
    for n, s, flds in cand[:limit]:
        who = s["actor"].split(" in ")[0]
        t = f"{who[0].upper() + who[1:]} {s['action']}."
        b = SNIP_BAND.get(s.get("timescale"), 3)
        rows.append(row(t, b, b, flds, bool(HARM_RE.search(s["action"])), "eventgen", "en", None,
                        {"db": s.get("source_id", "calibration"), "record": f"aggregates_v1.jsonl:{n}"}))
    return rows


def jl(path):
    return [json.loads(l) for l in open(ROOT / path)]


ATUS_KW = [("sleep", ["sleep"]), ("groom|bath|personal care", ["hygiene_grooming"]), ("health-related self", ["physical_health"]), ("eating|drinking", ["eating_drinking"]),
           ("food and drink prep|cooking", ["cooking"]), ("laundry|clean|housework|interior", ["cleaning_laundry"]), ("repair|maintenance|vehicle", ["home_repair_diy"]),
           ("lawn|garden|plants", ["household_gardening"]), ("pet|animal", ["pet_ownership"]), ("telephone|calls", ["everyday_conversation"]),
           ("socializ|visit|attending or hosting", ["socialising"]), ("religious|church", ["religion_worship"]), ("volunteer", ["volunteering"]),
           ("sport|exercise|recreation", ["sport_participation", "exercise_fitness"]), ("game", ["games_play"]), ("television|movie", ["film_tv_video"]), ("reading", ["reading"]),
           ("music|playing", ["music_making"]), ("art|craft|hobb", ["crafts_hobbies"]), ("shopping|store|purchas", ["shopping_errands"]), ("travel", ["commuting"]),
           ("caring for|child", ["parenting_young_children"]), ("homework|class|school|taking", ["school_education"]), ("work|job", ["employment_job"]),
           ("financial|bank", ["banking_payments"]), ("medical|health", ["medical_care"]), ("government", ["government_services"]), ("computer|internet", ["digital_tool_use"])]
ATUS_T = ["Spends about an hour on {x}.", "Spends part of the day on {x}.", "Gives some time to {x} after the day's other tasks."]
ISCO_MAJOR = {"0": ["military_defence", "security_services"], "1": ["management_executive"], "2": ["science_research_work"], "3": ["business_administration"], "4": ["business_administration"],
              "5": ["personal_services_work", "retail_work"], "6": ["agri_forestry_fishing_work"], "7": ["skilled_trades", "construction_trades"],
              "8": ["manufacturing", "transport_logistics"], "9": ["elementary_occupations"]}
ISCO_2 = {"22": ["healthcare_work"], "23": ["teaching_profession"], "24": ["finance_accounting"], "26": ["legal_profession"], "25": ["software_development"], "21": ["mechanical_engineering"],
          "34": ["media_publishing"], "53": ["care_of_ill_disabled"], "54": ["security_services"], "51": ["hospitality_work"], "52": ["retail_work"], "31": ["science_research_work"], "32": ["healthcare_work"],
          "33": ["finance_accounting"], "35": ["it_operations"], "41": ["business_administration"], "42": ["customer_service"], "92": ["agri_forestry_fishing_work"], "96": ["waste_recycling"]}
DISC_KW = [("math", "mathematics"), ("physic", "physics"), ("chemi", "chemistry"), ("biolog", "life_sciences"), ("econom", "economics"), ("psycholog", "psychology"),
           ("sociolog", "sociology"), ("histor", "history_science"), ("computer", "computer_science"), ("medic", "medicine_science"), ("ecolog", "ecology_science"),
           ("geolog|earth", "earth_sciences"), ("astronom", "astronomy_space"), ("linguist|literat", "linguistics_literature"), ("law|legal|politic", "political_science"),
           ("statist", "statistics_data"), ("neuro", "neuroscience"), ("anthropol", "anthropology"), ("agricult", "agricultural_science"), ("material", "materials_science"),
           ("account|financ", "finance_accounting"), ("engineer", "mechanical_engineering"), ("educat", "school_education"), ("philosoph", "philosophical_inquiry")]


def load_seeded():
    rows = []
    rnd = random.Random(13)
    # ATUS third-tier activities (time-use activity list)
    atus = [r for r in jl("data/fine/sources/atus.jsonl") if r["depth"] == 3]
    cand = []
    for r in atus:
        lab = r["label"].lower()
        flds = next((["c." + x for x in f] for kw, f in ATUS_KW if re.search(kw, lab + " " + r["broader"].lower())), None)
        if flds:
            cand.append((r, flds))
    rnd.shuffle(cand)
    for r, flds in cand[:50]:
        b = 2 if r["code"][:2] in ("05", "06") else 1
        t = ATUS_T[int(r["code"]) % 3].format(x=r["label"][0].lower() + r["label"][1:])
        rows.append(row(t, b, b, flds, False, "seeded", "en", None, {"db": "atus", "record": r["code"]}))
    # ESCO/ISCO occupation groups (every second group, by code order): a forty-year career
    isco = [r for r in jl("data/fine/sources/esco_isco.jsonl") if r["depth"] == 2]
    for r in isco[1::2]:
        flds = ["c." + x for x in ISCO_2.get(r["code"][:2], ISCO_MAJOR[r["code"][0]])]
        lab = r["label"][0].lower() + r["label"][1:]
        rows.append(row(f"Spends a forty-year career in the occupation group of {lab}.", 5, 5, flds, False, "seeded", "en", None, {"db": "esco_isco", "record": r["code"]}))
    # O*NET work activities
    for r in jl("data/fine/sources/onet.jsonl"):
        f = "c." + r["target"]
        if f in FIELDSET:
            rows.append(row(f"At work, spends an hour on a task: {r['label'][0].lower() + r['label'][1:]}.", 2, 2, [f], False, "seeded", "en", None, {"db": "onet", "record": r["code"]}))
    # fine-domain candidate pool: disciplines as degree programmes
    disc = [r for r in jl("data/fine/candidates_v0.jsonl") if "discipline" in r.get("kinds", [])]
    rnd.shuffle(disc)
    n = 0
    for r in disc:
        lab = r["label"].lower()
        f = next((x for kw, x in DISC_KW if re.search(kw, lab)), None)
        if not f or n >= 20:
            continue
        n += 1
        rows.append(row(f"Spends a three-year degree programme studying {lab}.", 4, 4, ["c." + f, "c.higher_education"], False, "seeded", "en", None,
                        {"db": "candidates_v0", "record": r["id"]}))
    return rows


def sim(a, b):
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def near_dups(rows, thr=0.9):
    """Pairs with normalised similarity >= thr (bucketed by length for speed)."""
    items = [(r["id"], norm(r["text"])) for r in rows]
    items.sort(key=lambda x: len(x[1]))
    out = []
    for i, (ia, a) in enumerate(items):
        for ib, b in items[i + 1:]:
            if len(b) > len(a) / thr + 1:
                break
            if difflib.SequenceMatcher(None, a, b, autojunk=False).quick_ratio() >= thr and sim(a, b) >= thr:
                out.append((ia, ib))
    return out


def dedupe(rows):
    """Keep the first of exact or near duplicates (authored rows come first)."""
    seen, keep = set(), []
    for r in rows:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        keep.append(r)
    drop = set()
    byid = {r["id"]: r for r in keep}
    order = {r["id"]: i for i, r in enumerate(keep)}
    for a, b in near_dups(keep):
        drop.add(a if order[a] > order[b] else b)
    return [r for r in keep if r["id"] not in drop], len(drop)


def main():
    from check_event_catalogue import coverage_problems
    authored, errs = load_authored()
    if errs:
        print("\n".join(errs)); sys.exit(1)
    rows = authored + load_eventgen() + load_snippets() + load_seeded()
    rows, dropped = dedupe(rows)
    rows.sort(key=lambda r: r["id"])
    for k in range(200):
        seed = HELDOUT_SEED_BASE + k
        ids = [r["id"] for r in rows]
        held = set(random.Random(seed).sample(ids, round(len(ids) * 0.1)))
        dev = [r for r in rows if r["id"] not in held]
        probs = coverage_problems(dev, strict_dev=True)
        if not probs:
            break
    else:
        print(f"no held-out draw keeps coverage; total {len(rows)} (dropped {dropped}); last problems:")
        print("\n".join(probs[:60])); sys.exit(1)
    heldout = [dict(r, heldout_seed=seed) for r in rows if r["id"] in held]
    with open(OUT, "w") as f:
        for r in dev:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    with open(OUT_HELD, "w") as f:
        for r in heldout:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    print(f"total {len(rows)} (dropped {dropped} near-duplicates), dev {len(dev)}, heldout {len(heldout)}, heldout seed {seed}")


if __name__ == "__main__":
    main()
