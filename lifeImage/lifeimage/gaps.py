"""LI.77 gap report: compare a mapped wave of the event catalogue with the source databases and list what is not covered. No model is run.

Inputs: the catalogue rows of the wave (`data/events/catalogue_v<n>.jsonl`), the validated `blind.v7` events of the wave (`domain_refine.collect_events`, each with its
`labels` per facet and `quantities`), the domain cards (coarse and fine) and the source pools in `data/fine/sources` and `data/events/calibration`. Every function here is
deterministic and independent of the input order. Definitions (what a match is, what a harm type is, the band cut-offs) are fixed in this module and pre-registered in
`data/events/gaps_wave1.md` before the first run.
"""
import json
import re
from collections import Counter, defaultdict
from itertools import combinations

from .domain_refine import domain_index, match_label
from .validate import norm_label

BANDS = ("momentary", "minutes", "hours-day", "weeks-months", "years", "lifetime-generations")

# ---- spans (hours per unit; calendar units are approximations, used only for banding) ----
UNIT_HOURS = {"second": 1 / 3600, "minute": 1 / 60, "hour": 1.0, "day": 24.0, "week": 168.0, "month": 730.0, "year": 8760.0, "decade": 87600.0, "century": 876000.0,
              "generation": 8760.0 * 25}
# cut-offs in hours: below 1 minute momentary, below 1 hour minutes, up to 2 days hours-day, below 1 year weeks-months, below 30 years years, else lifetime-generations
SPAN_CUTS = (1 / 60, 1.0, 48.0, 8760.0, 8760.0 * 30)


def span_band_of(timespan):
    """The span band of a `quantities.timespan` ({duration: {value, unit} | null, span_unit}), or None when it states no duration and no span unit.
    A duration decides; a `span_unit` alone (a scale without a number) maps to the band of one such unit, decade and century to years and lifetime, generation to the last."""
    if not timespan:
        return None
    d = timespan.get("duration")
    if d and d.get("unit") in UNIT_HOURS:
        hours = d["value"] * UNIT_HOURS[d["unit"]]
    elif timespan.get("span_unit") in UNIT_HOURS:
        hours = UNIT_HOURS[timespan["span_unit"]]
    else:
        return None
    for i, c in enumerate(SPAN_CUTS):
        if hours < c:
            return BANDS[i]
    return BANDS[-1]


# ---- life stages from statement cues ----
STAGES = ("birth-early-childhood", "childhood-school", "youth-transitions", "adult", "later-life", "end-of-life")
# explicit ages decide first (the lowest stage whose range holds the age); else the keyword cues, strongest (earliest in life) first
STAGE_AGES = ((0, 5, 0), (6, 14, 1), (15, 24, 2), (25, 64, 3), (65, 79, 4), (80, 130, 4))
_AGE_RE = re.compile(r"\b(?:aged?|at|age of|turns?|turned|by)\s+(\d{1,3})\b|\b(\d{1,3})[- ]years?[- ]old\b", re.I)
STAGE_CUES = (
    (0, r"\b(newborn|new-born|baby|babies|infant|toddler|nursery|kindergarten|preschool|pre-school|breastfe\w*|nappy|nappies|first steps|first word|crawl\w*|lullaby|weaned?)\b"),
    (1, r"\b(primary school|schoolchild\w*|pupil\w*|playground|classmate\w*|homework|school bus|school trip|child|children|kids?|boy|girl|class teacher|lower secondary|exercise book)\b"),
    (2, r"\b(teenager\w*|teen|teens|adolescen\w*|high school|secondary school|exam results|university|college|undergraduate|first job|apprentice\w*|graduat\w*|student\w*|school leaver|first date|"
        r"learner driver|driving test|gap year|dormitory|freshers?)\b"),
    (3, r"\b(mother|father|parents?|teacher|nurse|husband|wife|spouse|employee|manager|worker|mortgage|career|colleague\w*|workplace|salary|promoted|office|wedding|married|"
        r"divorce\w*|pregnan\w*|landlord|tenant|boss|farmer|shopkeeper\w*|mechanic|engineer|doctor|driver|customer\w*|neighbour\w*)\b"),
    (4, r"\b(retire\w*|pension\w*|grandparent\w*|grandmother|grandfather|grandchild\w*|elderly|older (?:man|woman|adult|people)|widow\w*|care home|nursing home|senior)\b"),
    (5, r"\b(dying|deathbed|palliative|hospice|funeral|last will|final days|end of life|her last|his last|bereave\w*|mourn\w*|obituary)\b"),
)
_STAGE_RES = tuple((s, re.compile(p, re.I)) for s, p in STAGE_CUES)


def life_stage_of(text):
    """The index into STAGES of a statement's life stage from its cues, or None (no cue: unspecified). An explicit age wins; the end-of-life and later-life cues come before
    the youth cues so that a funeral for a child is end of life; otherwise the earliest-life cue present."""
    for m in _AGE_RE.finditer(text):
        age = int(m.group(1) or m.group(2))
        for lo, hi, s in STAGE_AGES:
            if lo <= age <= hi:
                return s
    hits = {s for s, rx in _STAGE_RES if rx.search(text)}
    if not hits:
        return None
    if 3 in hits and not hits & {2, 4, 5}:  # an adult role beside a child word (a parent of a baby, a teacher of a class) is an adult statement
        return 3
    if 5 in hits:
        return 5
    if 4 in hits:
        return 4
    return min(hits)


# ---- regions and languages ----
REGIONS = {
    "EAS": ("China", "Chinese", "Japan", "Japanese", "Korea", "Korean", "Vietnam", "Vietnamese", "Thailand", "Thai", "Indonesia", "Indonesian", "Philippines", "Filipino", "Malaysia",
            "Mongolia", "Australia", "Australian", "New Zealand", "Tokyo", "Beijing", "Shanghai", "Manila", "Jakarta", "Hanoi", "Seoul", "Pacific island", "Samoa", "Fiji"),
    "ECS": ("Europe", "European", "Germany", "German", "France", "French", "Spain", "Spanish", "Italy", "Italian", "Poland", "Polish", "Sweden", "Swedish", "Norway", "Finland",
            "Netherlands", "Dutch", "Belgium", "Portugal", "Portuguese", "Greece", "Greek", "Turkey", "Turkish", "Ukraine", "Ukrainian", "Russia", "Russian", "Kazakhstan", "Romania",
            "Serbia", "Britain", "British", "England", "Ireland", "Irish", "Scotland", "Berlin", "Paris", "Madrid", "Lisbon", "Warsaw", "Istanbul", "Vienna", "Denmark", "Switzerland"),
    "LCN": ("Brazil", "Brazilian", "Mexico", "Mexican", "Peru", "Peruvian", "Chile", "Chilean", "Argentina", "Colombia", "Colombian", "Bolivia", "Ecuador", "Venezuela", "Cuba",
            "Haiti", "Jamaica", "Andean", "Caribbean", "Guatemala", "Honduras", "Latin America", "Sao Paulo", "Bogota", "Lima", "Havana", "Amazon", "favela"),
    "MEA": ("Egypt", "Egyptian", "Morocco", "Moroccan", "Iran", "Iranian", "Iraq", "Syria", "Syrian", "Lebanon", "Jordan", "Saudi", "Yemen", "Algeria", "Tunisia", "Libya",
            "Cairo", "Tehran", "Gulf", "Dubai", "Ramadan", "Eid", "Mecca", "Arab", "Middle East", "Israel", "Palestin"),
    "NAC": ("Canada", "Canadian", "United States", "American", "America", "Texas", "California", "New York", "Chicago", "Toronto", "Ohio", "Florida", "Alaska", "Thanksgiving", "Super Bowl"),
    "SAS": ("India", "Indian", "Pakistan", "Pakistani", "Bangladesh", "Nepal", "Sri Lanka", "Afghanistan", "Bhutan", "Delhi", "Mumbai", "Dhaka", "Karachi", "Kolkata", "Kerala",
            "Holi", "Diwali", "Himalaya", "monsoon"),
    "SSF": ("Kenya", "Kenyan", "Nigeria", "Nigerian", "Ghana", "Ghanaian", "Ethiopia", "Ethiopian", "Tanzania", "Uganda", "Rwanda", "Senegal", "Mali", "Zambia", "Zimbabwe",
            "South Africa", "Malawi", "Mozambique", "Congo", "Sudan", "Somalia", "Africa", "African", "Nairobi", "Lagos", "Accra", "Addis", "Kampala", "Swahili", "M-Pesa"),
}
REGION_NAMES = {"EAS": "East Asia and Pacific", "ECS": "Europe and Central Asia", "LCN": "Latin America and Caribbean", "MEA": "Middle East and North Africa",
                "NAC": "North America", "SAS": "South Asia", "SSF": "Sub-Saharan Africa"}
_REGION_RES = {r: re.compile(r"\b(?:" + "|".join(re.escape(w) for w in ws) + r")") for r, ws in REGIONS.items()}
LANGS = ("en", "es", "hi", "sw", "ja", "ar", "pt")


def regions_of(text, lang="en"):
    """The set of world-region codes a statement names (a place, nationality, city or regional practice); non-English statements (written in their own language) are not
    scanned by the English lexicon and carry no region cue here, which the report states."""
    if lang != "en":
        return set()
    return {r for r, rx in _REGION_RES.items() if rx.search(text)}


# ---- harm types ----
# Each type: the coarse fields that mark it, and keywords in the statement. A harm statement is of the type when it carries one of the fields (the catalogue's `field_hints`)
# or a keyword. `neglect` is a sub-type of abuse reported alone; it is not a separate entry of the LI.77 list (offence, accident, abuse, fraud, exploitation, environmental
# harm, self-directed harm).
HARM_TYPES = {
    "offence": (("theft_property_crime", "violence_assault", "sexual_violence", "cybercrime", "drug_crime", "corruption", "traffic_offences", "incarceration", "legal_system",
                 "policing_enforcement", "extremism_terrorism", "human_rights"),
                r"\b(stole|stolen|theft|thief|robbed|robbery|burgl\w*|assault\w*|attacked|stabb\w*|convicted|arrested|sentenced|shoplift\w*|vandal\w*|bribe\w*|smuggl\w*|mugged|looted|"
                r"arson|kidnap\w*|jailed|prison\w*)\b"),
    "accident": (("accident_injury", "road_safety", "occupational_safety", "disaster_experience", "public_safety_emergency", "medical_care", "negligence_recklessness"),
                 r"\b(crash\w*|collid\w*|collision|fell from|falls?|accident\w*|injur\w*|burn\w*|drown\w*|fractur\w*|broke (?:a|her|his) (?:leg|arm|wrist|rib)|fire|flood\w*|earthquake|"
                 r"landslide|mine collapse|electrocut\w*)\b"),
    "abuse": (("domestic_abuse", "child_abuse_neglect", "bullying_harassment", "online_harassment", "harassment_discrimination", "stalking_privacy", "sexual_violence",
               "inclusion_discrimination"),
              r"\b(abus\w*|bull(?:y|ied|ies|ying)|harass\w*|stalk\w*|beaten|beats|battered|humiliat\w*|discriminat\w*|slurs?|threaten\w*|coerc\w*|controlling)\b"),
    "neglect": (("child_abuse_neglect",),
                r"\b(neglect\w*|left alone|unattended|abandon\w*|not fed|without food|unsupervised|malnourish\w*|ignored for)\b"),
    "fraud": (("fraud_deception", "misinformation_defamation", "academic_dishonesty", "taxation_compliance"),
              r"\b(fraud\w*|scam\w*|swindl\w*|fake|forg(?:ed|ery)|counterfeit\w*|defraud\w*|phishing|ponzi|embezzl\w*|cheat\w*|plagiaris\w*|misleading|rolled-back)\b"),
    "exploitation": (("exploitation_trafficking", "human_rights"),
                     r"\b(traffick\w*|forced labou?r|exploit\w*|bonded|child labou?r|sweatshop|slave\w*|unpaid wages|withheld wages|sex work\w* under|debt bondage|underpaid)\b"),
    "environmental": (("environmental_harm",),
                      r"\b(pollut\w*|spill\w*|toxic|deforest\w*|contaminat\w*|poison\w*|dumped|illegal logging|overfish\w*|poach\w*|smog|oil leak|fly-tipp\w*)\b"),
    "self-directed": (("self_harm_suicide", "substance_use", "gambling", "mental_health"),
                      r"\b(self-harm\w*|suicid\w*|overdos\w*|addict\w*|binge\w*|relaps\w*|gambl\w*|starv\w* herself|starv\w* himself|eating disorder|drinks to excess|alcoholi\w*)\b"),
}
LI77_TYPES = ("offence", "accident", "abuse", "fraud", "exploitation", "environmental", "self-directed")
_HARM_RES = {t: re.compile(p, re.I) for t, (_, p) in HARM_TYPES.items()}


def harm_types_of(row, extra_fields=()):
    """The set of harm types of a harm-flagged catalogue row: its `field_hints` (plus `extra_fields`, e.g. the coarse fields its mapped events reach) intersect the type's
    fields, or its text matches the type's keywords. A row that is not harm-flagged has none."""
    if not row["harm"]:
        return set()
    fs = {f[2:] for f in row["field_hints"] if f.startswith("c.")} | {f[2:] for f in extra_fields if f.startswith("c.")}
    return {t for t, (fields, _) in HARM_TYPES.items() if fs & set(fields) or _HARM_RES[t].search(row["text"])}


# ---- source matching ----
STOP = {"a", "an", "the", "of", "and", "or", "in", "on", "to", "for", "with", "by", "at", "as", "from", "into", "n.e.c.", "nec", "other", "related", "activities", "activity",
        "general", "all", "not", "elsewhere", "classified", "services", "service"}


def stems(text):
    """Crude stems of the content words of `text` (case folded, stop words dropped, plural and -ing/-ed endings stripped)."""
    out = set()
    for w in norm_label(text).split():
        if w in STOP or len(w) < 2:
            continue
        for suf in ("ing", "ed", "es", "s"):
            if w.endswith(suf) and len(w) - len(suf) >= 4:
                w = w[: -len(suf)]
                break
        out.add(w)
    return frozenset(out)


class LabelSet:
    """The mapped labels of a wave: `exact` (normalised text -> events carrying it) and the stem sets for the near tier."""

    def __init__(self, label_events):
        self.exact = dict(label_events)
        self._stem = {n: stems(n) for n in self.exact}
        self._by_stem = defaultdict(set)
        for n, s in self._stem.items():
            for w in s:
                self._by_stem[w].add(n)

    def match(self, text):
        n = norm_label(text)
        return n if n in self.exact else None

    def near(self, text):
        """The best mapped label sharing content words with `text` (all of the source's stems contained, or Jaccard >= 0.5), or None. Never counted toward verdicts."""
        s = stems(text)
        if not s:
            return None
        cands = set.intersection(*(self._by_stem.get(w, set()) for w in s)) if all(w in self._by_stem for w in s) else set()
        best = None
        for n in sorted(cands):
            sc = 1.0  # all stems contained
            if best is None or (sc, -len(self._stem[n])) > best[0]:
                best = ((sc, -len(self._stem[n])), n)
        if best:
            return best[1]
        pool = set()
        for w in s:
            pool |= self._by_stem.get(w, set())
        for n in sorted(pool):
            t = self._stem[n]
            j = len(s & t) / len(s | t)
            if j >= 0.5 and (best is None or j > best[0]):
                best = (j, n)
        return best[1] if best else None


def match_records(records, labels, key=lambda r: r["label"]):
    """Match source `records` (dicts) against a LabelSet. Records are deduplicated by normalised text (frequency carried over by summing); returns
    {total, matched, near_only, rows: [{label, exact, near, ...}]} where `exact` is the matching mapped label or None."""
    seen = {}
    for r in records:
        n = norm_label(key(r))
        if n in seen:
            seen[n]["records"] += 1
            continue
        seen[n] = {"label": key(r), "norm": n, "records": 1, **{k: v for k, v in r.items() if k in ("code", "broader", "freq", "depth", "target")}}
    rows = []
    for n in sorted(seen):
        row = seen[n]
        row["exact"] = labels.match(row["label"])
        row["near"] = None if row["exact"] else labels.near(row["label"])
        rows.append(row)
    matched = sum(1 for r in rows if r["exact"])
    return {"total": len(rows), "matched": matched, "near_only": sum(1 for r in rows if not r["exact"] and r["near"]), "rows": rows}


# ---- event-level resolution ----
def resolve_events(events, cards, synonym_log=None):
    """{(item, variant, event id): set of domain ids} the labels of each event resolve to (label or alias match, plus the pass-2 synonym log), as in `domain_refine.refine`."""
    index = domain_index(cards)
    ids = {c["id"] for c in cards}
    logged = defaultdict(set)
    for r in synonym_log or []:
        if r["domain"] in ids:
            logged[norm_label(r["label"])].add(r["domain"])
    surfaces = defaultdict(set)
    for e in events:
        for rel, ls in e["labels"].items():
            for n in ls:
                surfaces[n].add(e["surface"][n])
    resolved = {n: set(match_label(n, ss, index)) | logged.get(n, set()) for n, ss in surfaces.items()}
    out = {}
    for e in events:
        ds = set()
        for ls in e["labels"].values():
            for n in ls:
                ds |= resolved[n]
        out[(e["item"], e["variant"], e["event"])] = ds
    return out


def to_fields(domains, upstream_of):
    """The coarse fields (c.*) a set of domain ids touches: a coarse id itself, a fine id through its upstream links."""
    out = set()
    for d in domains:
        if d.startswith("c."):
            out.add(d)
        else:
            out.update(upstream_of.get(d, ()))
    return out


def pair_stats(per_event_fields, fields):
    """Co-occurrence of coarse field pairs within events: {pairs possible, observed, share, by support (1, 2, 3-4, 5+), fields with no partner, partners per field summary}."""
    pairs = Counter()
    for fs in per_event_fields:
        pairs.update(combinations(sorted(fs), 2))
    possible = len(fields) * (len(fields) - 1) // 2
    deg = Counter()
    for (a, b), k in pairs.items():
        deg[a] += 1
        deg[b] += 1
    sup = Counter("1" if k == 1 else "2" if k == 2 else "3-4" if k < 5 else "5+" for k in pairs.values())
    degs = sorted(deg.get(f, 0) for f in fields)
    return {"pairs_possible": possible, "pairs_observed": len(pairs), "share": len(pairs) / possible, "pairs_support_2plus": sum(1 for k in pairs.values() if k >= 2),
            "share_support_2plus": sum(1 for k in pairs.values() if k >= 2) / possible, "support_histogram": dict(sup),
            "fields_with_no_partner": sum(1 for f in fields if deg.get(f, 0) == 0), "partners_per_field_median": degs[len(degs) // 2], "partners_per_field_max": degs[-1],
            "partners_per_field_min": degs[0], "_pairs": pairs}


def read_jsonl(path):
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
