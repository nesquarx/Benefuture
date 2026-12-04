"""Wave-2 deterministic seeded statement generators for classes C1-C5 (LI.77).

Consumes `data/events/gaps_wave1.json` (unmatched activity lists for ATUS C1, HETUS C2, ESCO/ISCO C3, ESCO skills C4) and
`data/fine/sources/onet_dwa.jsonl` (O*NET 31.0 Detailed Work Activities, C5), generating varied, schema-valid Wave-2 statements
(`id: "w2-" + sha1(norm(text))[:8]`) with explicit duration, recurrence, and cost quantities and deterministic deduplication.
"""
import difflib
import hashlib
import json
import re
from pathlib import Path

from .depth import event_depth

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BANDS = ("momentary", "minutes", "hours-day", "weeks-months", "years", "lifetime-generations")

_REP_RE = re.compile(
    r"(for the (first|second|third|\w+th|\w+dredth) time|\bevery\b|\beach\b|\bagain\b|once more|as on most days|\bfirst time\b|"
    r"\bher first\b|\bhis first\b|\bnightly\b|every morning|as every|as she does|as he does|again and again|for the \w+ time)",
    re.I,
)
_QTY_RE = re.compile(
    r"(\d|\b(two|three|four|five|six|seven|eight|nine|ten|twelve|twenty|forty|fifty|hundred|thousand|dozen)\b)",
    re.I,
)
_COMP_RE = re.compile(r"(\band then\b|, then\b|, and\b|\band also\b|\bwhile\b|\bbefore\b|\bafter\b|;)", re.I)
_PROF_RE = re.compile(
    r"(works as|serves as|qualifies as|trains as|\bas a |\bas an |\bis a\b|credential|degree|plans to|expects to|"
    r"career|certificate|licen[cs]e|apprentice|occupation group|diploma|doctorate|qualif)",
    re.I,
)

HETUS_FIELDS = {
    "study_class": ["school_education", "higher_education"],
    "entertainment_culture": ["cultural_visits", "festivals_events"],
    "free_time_study": ["self_directed_learning", "reading"],
    "visiting_feasts": ["socialising", "celebrations"],
    "hobbies_games": ["crafts_hobbies", "games_play"],
    "participatory": ["civic_participation", "volunteering"],
    "gardening_pets": ["household_gardening", "pet_ownership"],
    "construction_repairs": ["home_repair_diy", "construction_trades"],
    "walking_hiking": ["outdoor_recreation", "exercise_fitness"],
    "social_other": ["socialising", "everyday_conversation"],
    "reading_books": ["reading"],
    "travel_leisure": ["tourism_travel", "leisure_relaxing"],
    "child_teaching": ["tutoring_teaching", "parenting_young_children"],
    "travel_work": ["commuting", "employment_job"],
    "radio_music": ["music_listening"],
    "personal_care_other": ["hygiene_grooming", "physical_health"],
    "reading_periodicals": ["reading", "news_media"],
    "travel_shopping": ["shopping_errands", "commuting"],
    "transporting_child": ["parenting_young_children", "commuting"],
    "dishwashing": ["cleaning_laundry", "cooking"],
}

KW_FIELDS = [
    (r"sleep|nap|rest", ["sleep"]),
    (r"groom|bath|hygiene|personal care|dressing", ["hygiene_grooming"]),
    (r"eat|drink|meal|dine|food|cook|bake|dishwash", ["eating_drinking", "cooking"]),
    (r"laundry|clean|housework|tidy|chore|sweeping", ["cleaning_laundry"]),
    (r"repair|maintenance|fix|carpentr|plumb|paint|construct|build|structur", ["home_repair_diy", "construction_trades"]),
    (r"lawn|garden|plant|horticult|farm|crop|livestock|animal|pet|fish|forest", ["household_gardening", "agri_forestry_fishing_work"]),
    (r"child|parent|baby|toddler|infant", ["parenting_young_children"]),
    (r"elder|older adult|disabled|nursing|ill|medic|health|patient|clinic|therapy|dental|counsel", ["healthcare_work", "medical_care"]),
    (r"school|homework|class|study|learn|teach|tutor|train|educat|lecture|exam", ["school_education", "teaching_profession"]),
    (r"shop|store|purchas|real estate|buy|sell|retail|market|customer|client|sales", ["shopping_errands", "retail_work"]),
    (r"bank|financ|budget|tax|account|audit|invest|loan|insur|pay|money", ["banking_payments", "finance_accounting"]),
    (r"govern|civic|vote|public|court|legal|law|police|regulat|policy|inspect", ["government_services", "legal_profession"]),
    (r"comput|software|digital|data|code|program|network|cyber|it |database|system", ["digital_tool_use", "software_development"]),
    (r"research|scien|laborat|experim|analy|test|survey|measur|statist", ["science_research_work"]),
    (r"sport|exercis|swim|run|walk|hik|cycl|fit|athlet", ["exercise_fitness", "sport_participation"]),
    (r"gambl|casino|bet|lottery", ["gambling"]),
    (r"game|play|board|puzzle|video", ["games_play"]),
    (r"music|sing|instrument|concert|dance|theat|art|craft|paint|draw|sculpt|film|photo|design|writ|publish|media|journal", ["crafts_hobbies", "media_publishing"]),
    (r"religi|church|worship|prayer|spiritual|ceremony|ritual", ["religion_worship"]),
    (r"volunteer|charit|mutual aid|community", ["volunteering"]),
    (r"social|visit|party|host|meet|talk|convers|communicat|negotiat|collaborat", ["socialising", "everyday_conversation"]),
    (r"travel|commut|driv|transport|vehicl|ship|cargo|deliver|logistic|warehouse|freight|rail|air", ["transport_logistics", "commuting"]),
    (r"manufactur|machin|assembl|fabricat|weld|metal|wood|textile|factory|plant|equipment", ["manufacturing", "skilled_trades"]),
    (r"secur|guard|protect|military|armed|defenc|fire|emergenc", ["security_services", "public_safety_emergency"]),
    (r"hospital|hotel|restaurant|culinary|cater|waiter|chef|touris", ["hospitality_work", "restaurants_dining"]),
    (r"manag|execut|supervis|lead|direct|admin|secretar|office|clerk|hr|recruit|staff", ["management_executive", "business_administration"]),
    (r"engineer|architect|survey|draft|mechanical|electrical|civil|chemical", ["mechanical_engineering"]),
]

ACTORS = ("a resident", "an adult worker", "a local practitioner", "a community member", "a technician", "a household member", "an apprentice", "a coordinator", "a neighbour", "a commuter", "a volunteer", "a specialist")
DURATIONS = ("20 minutes", "35 minutes", "45 minutes", "50 minutes", "two hours", "three hours", "90 minutes", "half a shift", "four hours")
RECURRENCE = ("every Tuesday morning", "each weekday", "every weekend", "twice a week", "on three mornings each month", "each Saturday afternoon", "every Thursday evening")
COSTS = ("spending 12 USD on materials", "using 4 kWh of power", "paying an 18 USD local fee", "covering 6 km on foot and transit", "spending 15 EUR on supplies", "logging 25 km of travel")
PLACES = ("at home", "in a town workshop", "at a neighbourhood centre", "in a clinic", "at a market square", "on a local route", "at a public office", "in a shared studio")


def norm(text):
    return re.sub(r"[^\w]+", "", text.lower())


def make_id(text, wave=2):
    return f"w{wave}-" + hashlib.sha1(norm(text).encode("utf-8")).hexdigest()[:8]


def load_fields(data=DATA):
    fields, sector = [], {}
    for line in (data / "coarse" / "seed_v3.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if r["id"].startswith("c."):
            fields.append(r["id"])
            ups = [l["id"] for l in r.get("links", []) if l.get("rel") == "upstream" and l["id"].startswith("s.")]
            sector[r["id"]] = ups[0]
    return fields, sector


def _shapes(text, scale, span):
    s = []
    if _COMP_RE.search(text):
        s.append("compound")
    if _QTY_RE.search(text):
        s.append("quantity")
    if _REP_RE.search(text):
        s.append("repetition")
    if _PROF_RE.search(text):
        s.append("profile")
    if max(scale, span) >= 4:
        s.append("long-span")
    return s


def make_row(text, scale, span, field_hints, harm, seed, fieldset, sector_of, wave=2):
    fields = [f for f in dict.fromkeys(field_hints)]
    if not fields:
        raise ValueError(f"empty field_hints in: {text}")
    for f in fields:
        if f not in fieldset:
            raise ValueError(f"unknown field {f} in: {text}")
    d = event_depth(text)   # LI.82: depth with basis from the text (seeded statements state few stages, so mostly default, flagged)
    return {
        "id": make_id(text, wave=wave),
        "wave": wave,
        "text": text,
        "scale_band": BANDS[scale],
        "span_band": BANDS[span],
        "sector_hint": sector_of[fields[0]],
        "field_hints": fields,
        "harm": bool(harm),
        "source": "seeded",
        "lang": "en",
        "extreme": None,
        "shapes": _shapes(text, scale, span),
        "seed": seed,
        "depth": d["depth"],
        "depth_basis": d["basis"],
    }


def _match_fields(text, fieldset, default="c.employment_job"):
    low = text.lower()
    for pat, cands in KW_FIELDS:
        if re.search(pat, low):
            hits = ["c." + c for c in cands if ("c." + c) in fieldset]
            if hits:
                return hits
    return [default if default in fieldset else sorted(fieldset)[0]]


def _clean_phrase(s):
    s = s.strip().rstrip(".")
    return s[0].lower() + s[1:] if s else s


def _idx_hash(key):
    return int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:12], 16)


def _select_onet_dwas(dwa_rows, target=100):
    """Deterministic stratified selection of `target` DWAs across GWA Element IDs."""
    by_gwa = {}
    for r in sorted(dwa_rows, key=lambda x: x["code"]):
        by_gwa.setdefault(r.get("gwa_id", ""), []).append(r)
    chosen, keys = [], sorted(by_gwa)
    pos = {k: 0 for k in keys}
    while len(chosen) < target and any(pos[k] < len(by_gwa[k]) for k in keys):
        for k in keys:
            if len(chosen) >= target:
                break
            i = pos[k]
            if i < len(by_gwa[k]):
                chosen.append(by_gwa[k][i])
                pos[k] += 1
    return chosen


def _is_near(nt, prev, near):
    if abs(len(nt) - len(prev)) > (1.0 - near) * max(len(nt), len(prev), 1) + 2:
        return False
    sm = difflib.SequenceMatcher(None, nt, prev)
    return sm.real_quick_ratio() >= near and sm.quick_ratio() >= near and sm.ratio() >= near


def deduplicate_rows(rows, existing_texts=(), near=0.9):
    """Drop rows whose normalised text collides or has SequenceMatcher ratio >= `near` against `existing_texts` or earlier rows."""
    seen_norm = {norm(t) for t in existing_texts}
    seen_list = list(seen_norm)
    kept = []
    for r in rows:
        nt = norm(r["text"])
        if nt in seen_norm or any(_is_near(nt, prev, near) for prev in seen_list):
            continue
        seen_norm.add(nt)
        seen_list.append(nt)
        kept.append(r)
    return kept


def near_duplicate_rate(rows, near=0.9):
    """Share of rows that match an earlier row in `rows` at ratio >= `near` on normalised text."""
    seen = []
    dups = 0
    for r in rows:
        nt = norm(r["text"])
        if any(_is_near(nt, prev, near) for prev in seen):
            dups += 1
        seen.append(nt)
    return dups / len(rows) if rows else 0.0


def generate_wave2_seeded(data=DATA):
    """Build deterministic Wave-2 seeded statements for C1 (ATUS), C2 (HETUS), C3 (ESCO/ISCO), C4 (ESCO skills), and C5 (O*NET DWAs)."""
    fields, sector_of = load_fields(data)
    fieldset = set(fields)
    gaps = json.loads((data / "events" / "gaps_wave1.json").read_text(encoding="utf-8"))
    acts = gaps["activities"]

    existing = []
    for fname in ("catalogue_v1.jsonl", "catalogue_v1_heldout.jsonl"):
        p = data / "events" / fname
        if p.exists():
            existing.extend(json.loads(l)["text"] for l in p.read_text(encoding="utf-8").splitlines() if l.strip())

    rows = []

    # C1: ATUS unmatched third-tier (169)
    c1 = sorted([r for r in acts["atus"]["unmatched"] if r.get("depth") == 3 and not r.get("seeded_in_wave1")], key=lambda x: x["code"])
    for idx, r in enumerate(c1):
        h = _idx_hash(f"atus:{r['code']}")
        actor = ACTORS[(h + idx) % len(ACTORS)]
        dur = DURATIONS[(h >> 3 ^ idx) % len(DURATIONS)]
        place = PLACES[(h >> 7 ^ idx) % len(PLACES)]
        lab = _clean_phrase(r["label"])
        flds = _match_fields(f"{r['label']} {r.get('broader', '')}", fieldset, default="c.leisure_relaxing")
        mode = idx % 6
        if mode == 0:
            rep = RECURRENCE[(h >> 6 ^ idx) % len(RECURRENCE)]
            text = f"{actor.capitalize()} spends {dur} on {lab} {rep} {place}."
            band, span = 1, 3
        elif mode == 1:
            cost = COSTS[(h >> 6 ^ idx) % len(COSTS)]
            text = f"Over {dur} {place}, {actor} handles {lab}, {cost}."
            band, span = 2, 2
        elif mode == 2:
            text = f"{lab.capitalize()} takes {actor} {dur} {place} during a quiet morning."
            band, span = 1, 1
        elif mode == 3:
            text = f"After midday chores, {actor} focuses on {lab} for {dur}."
            band, span = 2, 2
        elif mode == 4:
            rep = RECURRENCE[(h >> 5 ^ idx) % len(RECURRENCE)]
            text = f"In the weekly log {place}, {lab} occupies {actor} for {dur} {rep}."
            band, span = 1, 3
        else:
            text = f"Recording {lab} {place}, {actor} finishes the session in {dur}."
            band, span = 2, 2
        rows.append(make_row(text, band, span, flds, False, {"db": "atus", "record": r["code"]}, fieldset, sector_of))

    # C2: HETUS unmatched (20 x 2 = 40: weekday and weekend)
    c2 = sorted(acts["hetus"]["unmatched"], key=lambda x: x["code"])
    wd_frames = (
        "On a Tuesday weekday, {actor} logs {dur} of {lab} {place}.",
        "Between Wednesday work shifts, {actor} spends {dur} on {lab}.",
        "During a Thursday afternoon, {lab} takes {dur} for {actor} {place}.",
        "On a Monday diary day, {actor} records {dur} given to {lab}.",
    )
    we_frames = (
        "Each Sunday weekend, {actor} spends {dur} on {lab} {place}.",
        "On Saturday morning, {lab} fills {dur} of free time for {actor}.",
        "Across a quiet weekend afternoon, {actor} turns to {lab} for {dur} {place}.",
        "Every weekend, {actor} sets aside {dur} for {lab} with neighbours.",
    )
    for idx, r in enumerate(c2):
        h = _idx_hash(f"hetus:{r['code']}")
        lab = _clean_phrase(r["label"])
        flds = ["c." + c for c in HETUS_FIELDS.get(r["code"], []) if ("c." + c) in fieldset] or _match_fields(lab, fieldset, default="c.leisure_relaxing")
        a1 = ACTORS[(h + idx) % len(ACTORS)]
        a2 = ACTORS[(h + idx + 5) % len(ACTORS)]
        d1 = DURATIONS[(h + idx) % len(DURATIONS)]
        d2 = DURATIONS[(h + idx + 3) % len(DURATIONS)]
        p1 = PLACES[(h + idx) % len(PLACES)]
        p2 = PLACES[(h + idx + 4) % len(PLACES)]
        t_wd = wd_frames[idx % len(wd_frames)].format(actor=a1, dur=d1, lab=lab, place=p1)
        t_we = we_frames[idx % len(we_frames)].format(actor=a2, dur=d2, lab=lab, place=p2)
        rows.append(make_row(t_wd, 1, 1, flds, False, {"db": "hetus", "record": f"{r['code']}:weekday"}, fieldset, sector_of))
        rows.append(make_row(t_we, 2, 3, flds, False, {"db": "hetus", "record": f"{r['code']}:weekend"}, fieldset, sector_of))

    # C3: ESCO/ISCO depth-2 unmatched occupation groups (69)
    c3 = sorted([r for r in acts["esco_isco"]["unmatched"] if r.get("depth") == 2 and not r.get("seeded_in_wave1")], key=lambda x: x["code"])
    for idx, r in enumerate(c3):
        h = _idx_hash(f"isco:{r['code']}")
        lab = _clean_phrase(r["label"])
        flds = _match_fields(f"{r['label']} {r.get('broader', '')}", fieldset, default="c.employment_job")
        dur = DURATIONS[(h >> 2 ^ idx) % len(DURATIONS)]
        rep = RECURRENCE[(h >> 5 ^ idx) % len(RECURRENCE)]
        place = PLACES[(h >> 8 ^ idx) % len(PLACES)]
        mode = idx % 5
        if mode == 0:
            text = f"Working among {lab}, a practitioner handles a {dur} shift task {rep}."
        elif mode == 1:
            cost = COSTS[(h >> 5 ^ idx) % len(COSTS)]
            text = f"In the {lab} occupation group, a worker completes a {dur} assignment, {cost}."
        elif mode == 2:
            text = f"Placed {place}, a member of {lab} delivers a {dur} job block before closing."
        elif mode == 3:
            text = f"Across {dur} on duty {place}, a crew in {lab} finishes an urgent work order."
        else:
            text = f"Assigned to {lab} {place}, a technician checks and wraps up a {dur} task."
        rows.append(make_row(text, 2, 2, flds, False, {"db": "esco_isco", "record": r["code"]}, fieldset, sector_of))

    # C4: ESCO skills unmatched (66)
    c4 = sorted(acts["esco_skills"]["unmatched"], key=lambda x: x["code"])
    for idx, r in enumerate(c4):
        h = _idx_hash(f"esco_skill:{r['code']}")
        lab = _clean_phrase(r["label"])
        flds = _match_fields(f"{r['label']} {r.get('broader', '')}", fieldset, default="c.basic_skills")
        dur = DURATIONS[(h >> 2 ^ idx) % len(DURATIONS)]
        place = PLACES[(h >> 6 ^ idx) % len(PLACES)]
        mode = idx % 4
        if mode == 0:
            rep = RECURRENCE[(h >> 5 ^ idx) % len(RECURRENCE)]
            text = f"At a bench {place}, a trainee applies {lab} for {dur} {rep}."
            span = 3
        elif mode == 1:
            text = f"In a team workshop {place}, a specialist practises {lab} across {dur}."
            span = 2
        elif mode == 2:
            text = f"During an afternoon review, an analyst demonstrates {lab} over {dur}."
            span = 2
        else:
            cost = COSTS[(h >> 4 ^ idx) % len(COSTS)]
            text = f"Using {lab} for {dur} {place}, a practitioner completes a task, {cost}."
            span = 2
        rows.append(make_row(text, 2, span, flds, False, {"db": "esco_skills", "record": r["code"]}, fieldset, sector_of))

    # C5: O*NET 31.0 Detailed Work Activities (100 stratified across GWAs)
    dwa_path = data / "fine" / "sources" / "onet_dwa.jsonl"
    if dwa_path.exists():
        dwa_rows = [json.loads(l) for l in dwa_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        for idx, r in enumerate(_select_onet_dwas(dwa_rows, target=100)):
            h = _idx_hash(f"onet_dwa:{r['code']}")
            lab = _clean_phrase(r["label"])
            flds = _match_fields(f"{r['label']} {r.get('iwa_name', '')} {r.get('gwa_name', '')}", fieldset, default="c.employment_job")
            dur = DURATIONS[(h >> 2 ^ idx) % len(DURATIONS)]
            place = PLACES[(h >> 7 ^ idx) % len(PLACES)]
            mode = idx % 4
            if mode == 0:
                rep = RECURRENCE[(h >> 5 ^ idx) % len(RECURRENCE)]
                text = f"On duty {place}, an employee takes {dur} to {lab} {rep}."
                span = 3
            elif mode == 1:
                cost = COSTS[(h >> 5 ^ idx) % len(COSTS)]
                text = f"During a work shift, a specialist spends {dur} to {lab}, {cost}."
                span = 2
            elif mode == 2:
                text = f"In daily operations {place}, a staff member spends {dur} to {lab}."
                span = 2
            else:
                text = f"Assigned to {lab}, a coordinator completes the {dur} procedure {place}."
                span = 2
            rows.append(make_row(text, 2, span, flds, False, {"db": "onet_dwa", "record": r["code"]}, fieldset, sector_of))

    return deduplicate_rows(rows, existing_texts=existing)
