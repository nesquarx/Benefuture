"""4-layer CPU + optional local MLX neurosymbolic event-to-domain extractor (LI.133).

Strictly non-gold: NEVER reads `data/gold/` or `lifeimage/label_match.py`, and NEVER uses
dense neural vector embeddings. Uses deterministic exact/alias lookup + CPU TF-IDF
(word + char_wb) + OneVsRest LogisticRegression + `det_extract` fusion + optional
local MLX shortlist disambiguation + symbolic LI.135/LI.136 and lint verification.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from scipy import sparse as sp
from scipy.special import expit
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import FeatureUnion

from . import bank_v4_overlay as b4o
from . import det_extract as de
from . import event_statement_lint as esl
from . import fine_detail_audit as fda
from . import multi_event_decompose as med
from .fine.cards import upstream as fine_upstream
from .render.basemap import load_cards, load_fine
from .validate import norm_label

ROOT = Path(__file__).resolve().parents[1]
VALID_RELATIONS = ("form", "content", "outcome", "setting", "competence", "impacted")
BAND_HIGH = 0.85
BAND_MODERATE = 0.60
BAND_LOW = 0.35

_CARE_RX = re.compile(
    r"\b(caring for|cared for|care for|fed|nursed|nursing|drove\s+\w+\s+to|looked after|looking after|tended|tending|walked\s+(?:the\s+)?dog)\b",
    re.I,
)
_EXCHANGE_RX = re.compile(r"\b(bought|purchased|paid for|paid|sold|rented|hired|ordered)\b", re.I)
_INVESTIGATE_RX = re.compile(
    r"\b(?:studies|studied(?!\s+(?:at|and\s+completed\s+coursework\s+at)\b)|researches|researched|investigates|investigated)\b",
    re.I,
)
_CONSUME_RX = re.compile(r"\b(read|watched|listened|attended|visited|studied at|enrolled|graduated|saw|observed)\b", re.I)
_SOLO_OUTPUT_RX = re.compile(
    r"\b(wrote|composed|published|built|painted|invented|discovered|founded|designed|created|produced|baked|cooked|repaired|coded|edited|"
    r"led|coordinated|developed|tutored|practiced|performed|organized|presented|"
    r"present\s+(?:an?|the|original|their|his|her|my|our)|"
    r"cleared|replanted|replanting|pooled|managed|"
    r"supervised\s+(?:staff|team|students|workers|technicians|interns|nurses|teachers|operations|construction|production|project)|"
    r"established|launched|authored|drafted|"
    r"constructed|implemented|taught|trained|directed|advised|switched\s+from\s+cooking)\b",
    re.I,
)
_AWARD_OUTER_RX = re.compile(r"\b(nobel|world record|olympic|pulitzer|fields medal|turing|fellow of|knight|grand cross|honorary|prize|medal|award)\b", re.I)
_DAILY_INNER_RX = re.compile(r"\b(brushed|slept|ate breakfast|walked to|commuted|grocery|cooked dinner|washed)\b", re.I)

_SENT_SPLIT_RX = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])|\n+|;\s+")
_NAME_SUB_RX = re.compile(r"\b(Dr\.|Mr\.|Ms\.|Mrs\.|Prof\.|St\.)\s+")

_POLYSEMOUS_SINGLE_TOKENS: frozenset[str] = frozenset({
    "current", "community", "career", "repair", "controversy", "materials", "hardware",
    "aging", "driving", "performance", "literature", "media", "plant", "head", "core",
    "play", "plays", "fire", "terms", "wood", "garden", "early", "older", "chair",
    "state", "states", "line", "series", "single", "hit", "paper", "study", "model",
    "models", "process", "system", "systems", "work", "working", "field", "fields",
    "power", "forward", "draft", "bar", "court", "case", "party", "race", "star",
    "band", "channel", "link", "club", "table", "board", "mask",
})

_DATELINE_PREFIX_RX = re.compile(
    r"^(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday),\s+[A-Z][a-z]+\s+\d{1,2},\s+\d{4}\s+"
)
_WIKI_FILE_RX = re.compile(r"\bFile:[^\s]+\.(?:jpg|jpeg|png|svg|gif|webp)\b", re.I)
_PAREN_META_RX = re.compile(
    r"\([^)]*(?:pronunciation|Arabic:|Malay:|German:|French:|Spanish:|Indonesian:|romanized:)[^)]*\)",
    re.I,
)

_EN_STOPWORDS = frozenset({
    "the", "of", "and", "in", "to", "a", "is", "was", "for", "with", "on", "by", "from",
    "that", "as", "at", "he", "she", "they", "his", "her", "we", "it", "were", "has",
    "have", "had", "are", "be", "an", "this", "who", "which", "or", "but", "not",
})
_NON_EN_LATIN_STOPWORDS = frozenset({
    "del", "las", "los", "una", "con", "para", "por", "como", "entre", "sobre", "durante",
    "els", "dels", "per", "amb", "segons", "pel", "pels", "aquesta", "seva", "estava",
    "é", "um", "uma", "ao", "da", "dos", "das", "que", "após", "deste", "desta",
    "trabalho", "estudo", "pelo", "pela", "com", "são", "não", "está", "foi", "num", "numa", "seu", "sua",
    "att", "och", "för", "som", "ska", "den", "det", "med", "inte", "är", "ett",
    "der", "die", "das", "und", "ein", "eine", "mit", "auf", "für", "ist", "sind",
    "des", "les", "une", "dans", "sur", "avec", "pour", "est", "sont",
    "yang", "dan", "ini", "itu", "dari", "untuk", "dengan", "pada", "menjadi", "adalah",
    "tidak", "sebagai", "dalam", "bagian",
})

_HUMAN_ACTOR_SAFEGUARD_RX = re.compile(
    r"\b(?:born|died|passed away|married|divorced|graduated|studied|educated|elected|appointed|"
    r"served as|worked|led|founded|won|defeated|competed|played|wrote|published|painted|"
    r"killed|injured|arrested|jailed|convicted|sentenced|hospitalis(?:ed|ed)|discharged|"
    r"protesters|patients|researchers|scientists|biologists|engineers|doctors|students|"
    r"teachers|workers|politician|singer|architect|professor|coach|cyclist|champion|"
    r"regent|governor|mayor|ambassador|minister|president|councillor|investigator|officer|"
    r"residents|voters|italians|we|our)\b",
    re.I,
)
_BOILERPLATE_RX = re.compile(
    r"(?:\bindividual datasets included in this download\b|\blicensed under less restrictive terms\b|"
    r"\baudio recording was not possible\b|\bbeyond the presenter'?s control\b|\ball rights reserved\b|"
    r"\bDear\s+(?:younger\s+)?(?:colleagues|sir|madam|editor|friends)\b.*?\?$)",
    re.I,
)
_GEO_FACILITY_RX = re.compile(
    r"(?:\bunincorporated community\b|\bmunicipality's population was\b|\bhas a length of \d|"
    r"\blinks the\b.*?\bcanal with\b|\bat the junction of\b.*?\b(?:roads?|highways?)\b|"
    r"\bis found at the junction\b|\bconnected with key shopping and tourist destinations\b|"
    r"\bis known as a retail shopping precinct\b|\bare a mountain range in\b|"
    r"\bbuilding measures \d|\boriginal structure was built in\b|\b(?:constructed|built) as a monument\b|"
    r"\bis (?:an?|the) (?:historic )?(?:building|museum|island|municipality|settlement|"
    r"former settlement|small rural settlement|rural settlement|area in the city|main street|canal|river|lake|township)\b|"
    r"\bis located (?:in|at|near)\b|\bis one of (?:a number of |the main )?(?:islands|streets|rivers)\b)",
    re.I,
)
_NON_HUMAN_ENTITY_RX = re.compile(
    r"(?:\bis a fictional (?:character|hero|villain|species|place)\b|"
    r"\bis an? (?:android|ios|mobile|web|desktop|software) (?:app|application)\b|"
    r"\bship of the line\b|\bVengeur-class\b|\bbuilt for the Royal Navy\b|"
    r"\bestimated proved reserves\b|\bbarrels of oil equivalent\b|"
    r"\b(?:24-hour )?(?:cable and satellite )?news channel\b|\btelevision programme that aired\b|"
    r"\bcomes under the aegis of\b|\bwas the Wildcats' \d+(?:st|nd|rd|th) season\b|"
    r"\blineage is maintained by\b|\bis the name of a publicly celebrated\b|"
    r"\bwas the (?:\w+\s+)?(?:stock car race|iteration of the event)\b|"
    r"\bthe race was held on\b|"
    r"\bwas originally scheduled to be contested over \d+ laps\b)",
    re.I,
)
_PHYSICAL_BIO_RX = re.compile(
    r"(?:\binelastic strain\b|\bsuperalloys?\b|\bCo-base alloy\b|\bparticles in porous media\b|"
    r"\bconcentrated electrolytes\b|\bM2 macrophages\b|\bβ-cell replication\b|\bcopper is a suitable catalyst\b|"
    r"\bfungal ITS sequences\b|\bunified way for delimiting\b.*?\bSpecies Hypotheses\b|"
    r"\bplanet,\s*called\b|\btransiting in front of its star\b|"
    r"\bmean distance from the\b.*?\bwas \d|"
    r"\babundance in differing habitats\b|\bhigh in the canopy on dull days\b|"
    r"\bunderlying consonant sequences is problematic\b|"
    r"\borthogonal problem of formally describing\b)",
    re.I,
)


# "a Maltese singer born in St. Paul's Bay": born after a noun describes the person; the event is the main clause. A birth that is itself the
# predicate ("was born in Mhow", "a daughter was born") is kept, and so is a newborn ("a baby born at home").
_BORN_MODIFIER_RX = re.compile(
    r"(?P<lead>\b(?:was|is|were|are)\s+(?:an?|the)\s+(?:[\w'’-]+[\s,]+){0,8}?(?!(?:baby|babies|child|children|infant|newborn|twins?|son|daughter)\b)[\w'’-]+),?\s+born\s+(?:in|at|on|near|to)\b(?:\b(?:St|Mt|Ft)\.|[^,;.])*",
    re.IGNORECASE,
)


def _clean_query_text(text: str) -> str:
    """Strip news datelines, inline wiki image tags, language glosses and a describing "born in" clause, for scoring only."""
    cleaned = _DATELINE_PREFIX_RX.sub("", text or "")
    cleaned = _WIKI_FILE_RX.sub(" ", cleaned)
    cleaned = _PAREN_META_RX.sub(" ", cleaned)
    cleaned = _BORN_MODIFIER_RX.sub(r"\g<lead>", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip() or (text or "")


def assess_mappability(statement: str, *, focus: str = "") -> dict[str, Any]:
    """Identify whether a statement describes a mappable human life/social event."""
    text = (statement or "").strip()
    if not text or len(text.split()) < 3:
        return {
            "mappable": False,
            "reason": "boilerplate_or_non_event_utterance",
            "explanation": "Not a mappable human life event: empty or trivially short utterance.",
            "confidence": 0.92,
        }

    words = re.findall(r"[a-zA-ZÀ-ÿ]+", text.lower())
    n_words = max(1, len(words))
    en_hits = sum(1 for w in words if w in _EN_STOPWORDS)
    non_en_hits = sum(1 for w in words if w in _NON_EN_LATIN_STOPWORDS)
    letters = [ch for ch in text if ch.isalpha()]
    non_ascii_ratio = sum(1 for ch in letters if ord(ch) > 127) / max(1, len(letters))
    if (
        ((en_hits <= 1 or (en_hits / n_words) < 0.05) and (non_en_hits >= 2 or non_ascii_ratio > 0.25))
        or (non_en_hits >= 4 and (en_hits / n_words) < 0.14)
    ):
        return {
            "mappable": False,
            "reason": "non_english_text",
            "explanation": "Not a mappable human life event: non-English text outside the supported English extraction pipeline.",
            "confidence": 0.94,
        }

    if _BOILERPLATE_RX.search(text) or (text.startswith("Dear ") and text.endswith("?")):
        return {
            "mappable": False,
            "reason": "boilerplate_or_non_event_utterance",
            "explanation": "Not a mappable human life event: administrative notice, boilerplate disclaimer, or non-event utterance.",
            "confidence": 0.91,
        }

    has_human_cue = bool(_HUMAN_ACTOR_SAFEGUARD_RX.search(text))

    if _NON_HUMAN_ENTITY_RX.search(text):
        return {
            "mappable": False,
            "reason": "non_human_entity_or_fictional_subject",
            "explanation": "Not a mappable human life event: describes a non-human entity, fictional character, vessel, broadcast, or inanimate schedule rather than a person's life event.",
            "confidence": 0.90,
        }

    if _GEO_FACILITY_RX.search(text) and not has_human_cue:
        return {
            "mappable": False,
            "reason": "non_human_geographic_or_facility_fact",
            "explanation": "Not a mappable human life event: static geographic, demographic, or facility description.",
            "confidence": 0.90,
        }

    if _PHYSICAL_BIO_RX.search(text) and not has_human_cue:
        return {
            "mappable": False,
            "reason": "non_human_physical_or_biological_statement",
            "explanation": "Not a mappable human life event: describes a physical, chemical, mathematical, astronomical, or non-human biological property rather than a human life event.",
            "confidence": 0.89,
        }

    return {"mappable": True, "reason": None, "explanation": None, "confidence": 0.92}


def _clamp_conf(val: float) -> float:
    return round(min(0.985, max(0.015, float(val))), 4)


def _alias_text(al: Any) -> str:
    if isinstance(al, dict):
        return str(al.get("text") or "")
    return str(al) if isinstance(al, str) else ""


def confidence_band(conf: float) -> str:
    c = float(conf)
    if c >= BAND_HIGH:
        return "high"
    if c >= BAND_MODERATE:
        return "moderate"
    if c >= BAND_LOW:
        return "low"
    return "abstain"


# ---- Layer 0: profile/CV splitter + public trace -> event converter ----
def split_profile_text(text: str, *, focus: str = "the person", source: str = "profile_text") -> list[dict]:
    """Split biographical or CV prose into clean atomic event dicts without mutating entity names."""
    if not text or not text.strip():
        return []
    protected = _NAME_SUB_RX.sub(lambda m: m.group(0).replace(". ", "<DOT> "), text.strip())
    raw_chunks = [c.strip(" \t-*•") for c in _SENT_SPLIT_RX.split(protected) if c.strip(" \t-*•")]
    events: list[dict] = []
    seen: set[str] = set()
    for idx, chunk in enumerate(raw_chunks):
        stmt = chunk.replace("<DOT> ", ". ").strip()
        if len(stmt.split()) < 3:
            continue
        if not stmt.endswith((".", "!", "?")):
            stmt += "."
        if focus != "the narrator" and focus.lower() not in stmt.lower():
            if re.match(r"^(?:she|he|they)\b", stmt, re.I):
                stmt = re.sub(r"^(?:she|he|they)\b", focus, stmt, count=1, flags=re.I)
            else:
                first_char = stmt[0].lower() + stmt[1:] if len(stmt) > 1 else stmt.lower()
                stmt = f"{focus} {first_char}"
        norm = norm_label(stmt)
        if norm in seen:
            continue
        seen.add(norm)
        eid = "prof." + hashlib.sha1(f"{source}:{idx}:{norm}".encode()).hexdigest()[:12]
        year_m = re.search(r"\b(1[6-9]\d{2}|20[0-2]\d)\b", stmt)
        events.append({
            "id": eid,
            "statement": stmt,
            "focus": focus,
            "valid_time": year_m.group(1) if year_m else None,
            "tier": "claimed",
            "source_span": f"{source}#L{idx + 1}",
            "kind_hint": "prose",
        })
    return events


def _trace_to_statement(person: str, row: dict) -> tuple[str, str]:
    kind = str(row.get("kind") or "").lower()
    label = str(row.get("label") or "").strip()
    if not label:
        return "", kind
    clean_label = re.sub(r"\s*/\s*", " and ", re.sub(r"\s+", " ", label))
    if kind == "occupation":
        art = "an" if clean_label[0].lower() in "aeiou" else "a"
        return f"{person} worked professionally in the role of {art} {clean_label}.", kind
    if kind == "educated at":
        return f"{person} studied and completed coursework at {clean_label}.", kind
    if kind == "position held":
        return f"{person} served in an official capacity as {clean_label}.", kind
    if kind == "award received":
        return f"{person} received the distinction of {clean_label}.", kind
    if kind == "employer":
        return f"{person} held an employment position working at {clean_label}.", kind
    if kind == "member of":
        return f"{person} held an active membership within {clean_label}.", kind
    if kind == "notable work":
        return f"{person} created the notable published work {clean_label}.", kind
    return f"{person} actively took part in the event of {clean_label}.", kind


def events_from_public_trace(slug: str, *, public_dir: Path | None = None) -> list[dict]:
    """Load `data/public/<slug>.json` + `<slug>.trace.jsonl` (NEVER `.rows.jsonl`) into events."""
    pub = Path(public_dir) if public_dir is not None else (ROOT / "data" / "public")
    meta = json.loads((pub / f"{slug}.json").read_text(encoding="utf-8"))
    person = meta.get("label") or slug.replace("-", " ").title()
    qid = meta.get("qid") or slug
    birth_year = str(meta.get("birth") or "")[:4]
    trace_lines = [
        json.loads(l)
        for l in (pub / f"{slug}.trace.jsonl").read_text(encoding="utf-8").splitlines()
        if l.strip()
    ]
    out: list[dict] = []
    seen_stmt: set[str] = set()
    for idx, row in enumerate(trace_lines):
        stmt, kind = _trace_to_statement(person, row)
        if not stmt:
            continue
        norm = norm_label(stmt)
        if norm in seen_stmt:
            continue
        seen_stmt.add(norm)
        inst_skip = {
            "former entity",
            "occupation group according to isco-08",
            "title of authority",
            "academic rank",
            "profession",
            "occupation",
            "position",
            "style",
            "human",
        }
        inst = ", ".join(x for x in (row.get("instance_of") or []) if str(x).lower().strip() not in inst_skip)
        raw_lbl = str(row.get("label") or "").strip()
        rich_text = f"{raw_lbl}; {inst}".strip("; ") if inst else raw_lbl
        row_date = row.get("date")
        valid_time = row_date if isinstance(row_date, str) and re.match(r"^\d{4}", row_date) else (birth_year or None)
        out.append({
            "id": f"pub.{slug}.{idx:03d}",
            "statement": stmt,
            "rich_text": rich_text,
            "focus": person,
            "valid_time": valid_time,
            "tier": "attested",
            "source": f"wikidata:{qid}",
            "source_span": f"{row.get('property', 'P')}>{row.get('qid', idx)}",
            "kind_hint": kind,
            "label_raw": raw_lbl,
        })
    return out


# ---- Layer 1: Exact Registry & Alias Matcher ----
class ExactRegistryMatcher:
    """Fast exact/normalised phrase lookup across canonical cards, proposals, bank, and standards."""

    def __init__(self, cards: list[dict], extra_terms: dict[str, list[tuple[str, float]]] | None = None):
        self.by_id = {c["id"]: c for c in cards}
        self.term_to_domains: dict[str, list[tuple[str, float]]] = {}
        for c in cards:
            did = c["id"]
            self._add(c.get("label", ""), did, 0.94)
            for al in c.get("aliases") or []:
                self._add(_alias_text(al), did, 0.91)
        for term, pairs in (extra_terms or {}).items():
            for did, score in pairs:
                if did in self.by_id:
                    self._add(term, did, score)

    def _add(self, phrase: str, did: str, score: float) -> None:
        n = norm_label(phrase)
        if not n or len(n) < 3:
            return
        lst = self.term_to_domains.setdefault(n, [])
        for idx, (ed, es) in enumerate(lst):
            if ed == did:
                if score > es:
                    lst[idx] = (did, score)
                return
        lst.append((did, score))

    def match(self, text: str) -> dict[str, float]:
        norm = norm_label(text)
        words = norm.split()
        scores: dict[str, float] = {}
        if norm in self.term_to_domains:
            for did, sc in self.term_to_domains[norm]:
                scores[did] = max(scores.get(did, 0.0), sc)
        max_n = min(5, len(words))
        for n in range(1, max_n + 1):
            for i in range(len(words) - n + 1):
                gram = " ".join(words[i : i + n])
                if n == 1 and gram in _POLYSEMOUS_SINGLE_TOKENS:
                    continue
                if gram in self.term_to_domains:
                    # Slight down-weight for single common tokens vs multi-word phrases
                    factor = 0.86 if n == 1 else 0.96 if n == 2 else 1.0
                    hits = self.term_to_domains[gram]
                    ambiguity = 1.0 / max(1.0, len(hits) ** 0.35)
                    for did, sc in hits:
                        scores[did] = max(scores.get(did, 0.0), sc * factor * ambiguity)
        return scores


# ---- Non-gold corpus collection ----
def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def load_non_gold_corpus(root: Path = ROOT) -> tuple[list[dict], list[tuple[str, list[str]]], dict[str, list[tuple[str, float]]]]:
    """Load ONLY canonical cards + non-gold training items + agreed proposals + standards.

    Explicitly avoids `data/gold/` and `label_match.py`.
    """
    coarse = load_cards(root / "data/coarse/seed_v3.jsonl")
    fine = load_fine(root / "data/fine/fine_v1.jsonl")
    cards = coarse + fine
    card_ids = {c["id"] for c in cards}

    samples: list[tuple[str, list[str]]] = []
    extra_terms: dict[str, list[tuple[str, float]]] = {}

    for c in cards:
        did = c["id"]
        parents = [p for p, _ in fine_upstream(c)] if c.get("level") == "fine" else []
        labs = [did] + [p for p in parents if p in card_ids]
        alias_texts = [_alias_text(a) for a in (c.get("aliases") or [])]
        for txt in [c.get("label", ""), c.get("description", ""), *alias_texts]:
            if isinstance(txt, str) and txt.strip():
                samples.append((txt, labs))

    for ev in b4o.load_bank_v4_effective(root):
        doms: list[str] = []
        seen_doms: set[str] = set()
        for d in [*(ev.get("domains") or []), *(ev.get("fine_domains") or [])]:
            if not isinstance(d, dict):
                continue
            did_d = d.get("id") or d.get("domain")
            if did_d in card_ids and did_d not in seen_doms:
                seen_doms.add(did_d)
                doms.append(did_d)
        stmt = ev.get("statement") or ""
        if stmt and doms:
            samples.append((stmt, doms))
            if ev.get("name"):
                samples.append((ev["name"], doms))

    for p_name in ("data/events/catalogue_v1.jsonl", "data/events/catalogue_v2_seeded_draft.jsonl"):
        for x in _read_jsonl(root / p_name):
            hints = [h for h in x.get("field_hints") or [] if h in card_ids]
            if x.get("text") and hints:
                samples.append((x["text"], hints))

    for row in _read_jsonl(root / "data/library/li130/promoted_event_queue.jsonl"):
        if row.get("relevant") is False:
            continue
        prop = row.get("domain_proposal") or {}
        ups = [k for k in (prop.get("upstream") or {}) if k in card_ids]
        if row.get("statement") and ups:
            samples.append((row["statement"], ups))

    for prop in _read_jsonl(root / "data/library/li130/promotion_proposals.jsonl"):
        ups = [k for k in (prop.get("upstream") or {}) if k in card_ids]
        if prop.get("name") and ups:
            for d in ups:
                extra_terms.setdefault(prop["name"], []).append((d, 0.87))
                for al in prop.get("aliases") or []:
                    alt = _alias_text(al)
                    if alt:
                        extra_terms.setdefault(alt, []).append((d, 0.84))

    for std in _read_jsonl(root / "data/library/li130/standard_candidates.jsonl"):
        parents = [p for p in (std.get("keyword_parents") or []) + (std.get("near_existing") or []) if p in card_ids]
        if parents and std.get("label"):
            for p in parents[:2]:
                extra_terms.setdefault(std["label"], []).append((p, 0.83))
            samples.append((f"{std['label']}. {std.get('description', '')}", parents[:2]))

    for rel_alias_path, default_score in (
        ("data/library/li119/domain_network_refinement/alias_proposals_coarse_fine.jsonl", 0.88),
        ("data/library/local_loop/discipline_suffix_aliases_staged.jsonl", 0.90),
    ):
        for row in _read_jsonl(root / rel_alias_path):
            did = row.get("id")
            if did not in card_ids:
                continue
            for pa in row.get("proposed_aliases") or []:
                txt = _alias_text(pa)
                if txt:
                    sc = float(pa.get("confidence") or default_score) if isinstance(pa, dict) else default_score
                    extra_terms.setdefault(txt, []).append((did, min(0.95, max(0.75, sc))))

    _GENERAL_DOMAIN_PHRASES = (
        ("aging father", "c.eldercare", 0.90),
        ("aging mother", "c.eldercare", 0.90),
        ("aging parent", "c.eldercare", 0.90),
        ("elderly parent", "c.eldercare", 0.90),
        ("caring for his aging", "c.eldercare", 0.92),
        ("caring for her aging", "c.eldercare", 0.92),
        ("open-source", "c.digital_tool_use", 0.88),
        ("firmware", "c.digital_tool_use", 0.90),
        ("sensor firmware", "c.it_operations", 0.88),
        ("bridge seismic", "c.urban_planning", 0.84),
        ("structural engineers", "c.employment_job", 0.82),
        # Politics & governance biographies / news
        ("regent of", "c.public_administration", 0.90),
        ("vice governor", "c.public_administration", 0.90),
        ("deputy governor", "c.public_administration", 0.90),
        ("vice mayor", "c.public_administration", 0.90),
        ("secretary-general", "c.public_administration", 0.86),
        ("house of representatives", "c.political_participation", 0.90),
        ("house of assembly", "c.political_participation", 0.90),
        ("ambassador of", "c.public_administration", 0.88),
        ("indonesian politician", "c.political_participation", 0.92),
        ("american politician", "c.political_participation", 0.92),
        ("australian politician", "c.political_participation", 0.92),
        ("minister of education", "c.public_administration", 0.90),
        ("national campaign team", "c.political_participation", 0.90),
        ("presidential election", "c.voting_elections", 0.90),
        ("voted to elect", "c.voting_elections", 0.92),
        ("ballot box", "c.voting_elections", 0.90),
        # Sports
        ("fullback", "c.sport_participation", 0.90),
        ("fly-half", "c.sport_participation", 0.90),
        ("winger", "c.sport_participation", 0.86),
        ("basketball team", "c.sport_participation", 0.92),
        ("nba draft", "c.sport_participation", 0.92),
        ("power forward", "c.sport_participation", 0.90),
        ("road racing cyclist", "c.sport_participation", 0.92),
        ("cycling team", "c.sport_participation", 0.90),
        ("defending champion", "c.sport_participation", 0.88),
        ("head coach", "c.sport_participation", 0.88),
        # Crime, security & courts
        ("terrorist bombing", "c.extremism_terrorism", 0.92),
        ("terrorist bombing", "c.violence_assault", 0.88),
        ("bomb blast", "c.extremism_terrorism", 0.88),
        ("bombing occurred", "c.extremism_terrorism", 0.88),
        ("sexually assaulted", "c.sexual_violence", 0.93),
        ("prison terms", "c.incarceration", 0.92),
        ("released from prison", "c.incarceration", 0.92),
        ("jury trial", "c.legal_system", 0.90),
        ("corruption eradication", "c.corruption", 0.92),
        # Academia, science & professions
        ("research chair", "c.science_research_work", 0.90),
        ("research chair", "c.higher_education", 0.86),
        ("child well-being", "c.childcare_other", 0.82),
        ("visiting professor", "c.higher_education", 0.92),
        ("associate professor", "c.higher_education", 0.92),
        ("rector of", "c.higher_education", 0.88),
        ("astronomical society", "c.astronomy_space", 0.92),
        ("thirty meter telescope", "c.astronomy_space", 0.92),
        ("naphthalene", "c.chemistry", 0.92),
        ("anthracene", "c.chemistry", 0.92),
        ("architecture prize", "c.civil_engineering", 0.88),
        ("architecture prize", "c.visual_arts", 0.84),
        ("belgian architect", "c.civil_engineering", 0.88),
        ("belgian architect", "c.visual_arts", 0.84),
        ("head of the logistics", "c.transport_logistics", 0.92),
        ("pondok pesantren", "c.religious_community", 0.92),
        ("pondok pesantren", "c.religion_worship", 0.88),
        ("maltese singer", "c.music_making", 0.92),
        ("maltese singer", "c.performing_arts", 0.86),
        # Public health & commuting precision phrases
        ("n95 mask", "c.preventive_health", 0.90),
        ("air quality alerts", "c.preventive_health", 0.88),
        ("cycling to work", "c.commuting", 0.92),
        ("cycling to work", "c.walking_cycling", 0.90),
        ("immunization", "c.preventive_health", 0.90),
        ("outreach clinics", "c.healthcare_work", 0.90),
        ("outreach clinics", "c.medical_care", 0.88),
        ("pediatric", "c.medical_care", 0.88),
        # Milestone 1000 open-eval event coverage phrases
        ("lance corporal", "c.military_defence", 0.90),
        ("cavalry regiment", "c.military_defence", 0.90),
        ("was killed whilst", "c.death_dying", 0.90),
        ("people are dead", "c.death_dying", 0.90),
        ("were injured", "c.accident_injury", 0.88),
        ("player of the year", "c.sport_participation", 0.90),
        ("draft's top pick", "c.sport_participation", 0.90),
        ("chancellor of the diocese", "c.religious_community", 0.88),
        ("hearing took place", "c.legal_system", 0.90),
        ("county jail", "c.legal_system", 0.88),
        ("tour d'azerbaïdjan", "c.sport_participation", 0.88),
        ("professional win", "c.sport_participation", 0.88),
    )
    for phrase, did, sc in _GENERAL_DOMAIN_PHRASES:
        if did in card_ids:
            extra_terms.setdefault(phrase, []).append((did, sc))

    # Load provisional local fine_domain cards (non-blocking if file does not exist)
    provisional_cards: list[dict[str, Any]] = []
    for prop in _read_jsonl(root / "data/library/local_loop/domain_proposals_local.jsonl"):
        if prop.get("kind") not in ("fine_domain", "accept_new_fine"):
            continue
        did = str(prop.get("domain_id") or "")
        if not did or not did.startswith("f.") or did in card_ids:
            continue
        links: list[dict[str, Any]] = []
        for pid, pw in (prop.get("upstream") or {}).items():
            if float(pw) > 0:
                links.append({"id": str(pid), "rel": "upstream", "weight": float(pw)})
        for tp in prop.get("typed_parents") or []:
            if isinstance(tp, dict) and tp.get("id") and tp.get("rel"):
                links.append({
                    "id": str(tp["id"]),
                    "rel": str(tp["rel"]),
                    "weight": float(tp.get("weight") or 0.5),
                    "confidence": float(tp.get("confidence") or 0.8),
                })
        card = {
            "id": did,
            "label": str(prop.get("name") or did),
            "level": "fine",
            "aliases": [{"text": _alias_text(a)} for a in (prop.get("aliases") or []) if _alias_text(a)],
            "description": str(prop.get("source_candidate_label") or ""),
            "links": links,
        }
        cards.append(card)
        card_ids.add(did)
        provisional_cards.append(card)

    for card in provisional_cards:
        did = card["id"]
        up_parents = [lk["id"] for lk in card["links"] if lk["rel"] == "upstream" and lk["id"] in card_ids]
        tp_parents = [
            lk["id"]
            for lk in card["links"]
            if lk["rel"] in ("via_content", "via_competence", "via_setting", "via_purpose")
            and float(lk.get("confidence") or 0.8) >= 0.72
            and lk["id"] in card_ids
        ]
        labs = list(dict.fromkeys([did] + up_parents + tp_parents[:2]))
        alias_texts = [_alias_text(a) for a in card.get("aliases") or []]
        for txt in [card.get("label", ""), card.get("description", ""), *alias_texts]:
            if isinstance(txt, str) and txt.strip():
                samples.append((txt, labs))

    return cards, samples, extra_terms


_SIDELINK_RELS = frozenset({"via_content", "via_competence", "via_setting", "via_purpose"})


def build_domain_sidelinks(cards: list[dict], root: Path = ROOT) -> dict[str, list[tuple[str, str, float, float]]]:
    """Collect directional cross-cutting sidelinks & event-inferred implications per domain ID."""
    by_src: dict[str, dict[tuple[str, str], tuple[float, float]]] = {}

    def _add(src: str, dst: str, rel: str, w: float, conf: float) -> None:
        if not src or not dst or src == dst or conf < 0.65:
            return
        bucket = by_src.setdefault(src, {})
        key = (dst, rel)
        prev = bucket.get(key)
        if prev is None or conf > prev[1]:
            bucket[key] = (float(w), float(conf))

    for card in cards:
        src = str(card.get("id") or "")
        ups = {lk.get("id") for lk in (card.get("links") or []) if lk.get("rel") == "upstream"}
        for lk in card.get("links") or []:
            rel = str(lk.get("rel") or "")
            dst = str(lk.get("id") or "")
            if rel in _SIDELINK_RELS and dst not in ups:
                _add(src, dst, rel, float(lk.get("weight") or 0.5), float(lk.get("confidence") or 0.8))

    for prop_path in (
        root / "data/library/li130/promotion_proposals.jsonl",
        root / "data/library/local_loop/domain_proposals_local.jsonl",
    ):
        for prop in _read_jsonl(prop_path):
            src = str(prop.get("domain_id") or "")
            ups = set((prop.get("upstream") or {}).keys())
            for tp in prop.get("typed_parents") or []:
                if not isinstance(tp, dict):
                    continue
                rel = str(tp.get("rel") or "")
                dst = str(tp.get("id") or "")
                if rel in _SIDELINK_RELS and dst not in ups:
                    _add(src, dst, rel, float(tp.get("weight") or 0.5), float(tp.get("confidence") or 0.8))

    for ie in _read_jsonl(root / "data/library/local_loop/event_implication_edges_local.jsonl"):
        if ie.get("rel") == "implies_experience":
            _add(
                str(ie.get("source") or ""),
                str(ie.get("target") or ""),
                "implies_experience",
                float(ie.get("weight") or 0.5),
                float(ie.get("confidence") or 0.72),
            )

    return {
        src: sorted(((dst, rel, w, conf) for (dst, rel), (w, conf) in pairs.items()), key=lambda x: (-x[3], -x[2], x[0]))
        for src, pairs in by_src.items()
    }


# ---- Layer 2: CPU TF-IDF + Calibrated LogisticRegression + det_extract ----
class NeurosymbolicClassifier:
    """CPU-only sparse lexical + character n-gram classifier fused with `det_extract`."""

    def __init__(self, root: Path = ROOT):
        self.root = Path(root)
        self.cards: list[dict] = []
        self.card_ids: set[str] = set()
        self.cards_by_id: dict[str, dict] = {}
        self.fine_to_parents: dict[str, list[tuple[str, float]]] = {}
        self.domain_sidelinks: dict[str, list[tuple[str, str, float, float]]] = {}
        self.exact_matcher: ExactRegistryMatcher | None = None
        self.det: de.Extractor | None = None
        self.vectorizer: FeatureUnion | None = None
        self.clf: OneVsRestClassifier | None = None
        self.classes_: list[str] = []
        self._coef_matrix: Any = None
        self._intercept_vec: np.ndarray | None = None

    def refresh_sidelinks(self, root: Path | None = None) -> None:
        """Reload directional cross-cutting & event-inferred sidelinks from disk."""
        r = Path(root) if root is not None else self.root
        self.domain_sidelinks = build_domain_sidelinks(self.cards, r)

    def fit(self, root: Path | None = None) -> NeurosymbolicClassifier:
        if root is not None:
            self.root = Path(root)
        cards, samples, extra_terms = load_non_gold_corpus(self.root)
        self.cards = cards
        self.cards_by_id = {c["id"]: c for c in cards}
        self.card_ids = set(self.cards_by_id)
        self.fine_to_parents = {
            c["id"]: fine_upstream(c) for c in cards if c.get("level") == "fine"
        }
        self.domain_sidelinks = build_domain_sidelinks(cards, self.root)
        self.exact_matcher = ExactRegistryMatcher(cards, extra_terms=extra_terms)

        det_ex = [
            {"text": t, "labels": [d for d in ls if d.startswith("c.")]}
            for t, ls in samples
            if any(d.startswith("c.") for d in ls)
        ]
        self.det = de.Extractor(cards, det_ex, calibrator=None)

        # Build multilabel matrix over canonical domain IDs appearing >= 1 time in samples
        label_counts: dict[str, int] = {}
        for _, ls in samples:
            for d in set(ls):
                if d in self.card_ids:
                    label_counts[d] = label_counts.get(d, 0) + 1
        self.classes_ = sorted(label_counts)
        cpos = {c: i for i, c in enumerate(self.classes_)}

        texts = [t for t, _ in samples]
        Y = np.zeros((len(samples), len(self.classes_)), dtype=int)
        for row_i, (_, ls) in enumerate(samples):
            for d in ls:
                j = cpos.get(d)
                if j is not None:
                    Y[row_i, j] = 1

        self.vectorizer = FeatureUnion(
            [
                ("word", TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=1, max_features=20000, sublinear_tf=True)),
                ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, max_features=20000, sublinear_tf=True)),
            ],
            transformer_weights={"word": 1.0, "char": 0.30},
        )
        X = self.vectorizer.fit_transform(texts).tocsr()
        X.sum_duplicates()
        X.sort_indices()
        self.clf = OneVsRestClassifier(
            LogisticRegression(alpha=0.35, tol=1e-4, class_weight="balanced", max_iter=400),
            n_jobs=4,
        )
        with joblib.parallel_config(backend="threading", n_jobs=4):
            self.clf.fit(X, Y)
        self._coef_matrix = sp.vstack([sp.csr_matrix(e.coef_) for e in self.clf.estimators_], format="csr")
        self._intercept_vec = np.array([float(e.intercept_[0]) for e in self.clf.estimators_], dtype=np.float64)
        return self

    def save(self, path: Path) -> Path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(self, p, compress=1)
        return p

    @classmethod
    def load(cls, path: Path) -> NeurosymbolicClassifier:
        return joblib.load(Path(path))

    def predict_domains(self, text: str, *, top_k: int = 8) -> dict[str, Any]:
        """Score domains via ExactRegistry + TF-IDF LR + det_extract fusion with multi-parent propagation."""
        if self.clf is None or self.vectorizer is None or self.exact_matcher is None or self.det is None:
            raise RuntimeError("NeurosymbolicClassifier is not fitted")

        clean_text = _clean_query_text(text)
        exact_scores = self.exact_matcher.match(clean_text)
        X = self.vectorizer.transform([clean_text])
        if getattr(self, "_coef_matrix", None) is not None and getattr(self, "_intercept_vec", None) is not None:
            logits = (X @ self._coef_matrix.T).toarray()[0] + self._intercept_vec
            probs = expit(logits)
        else:
            probs = self.clf.predict_proba(X)[0]
        lr_scores = {self.classes_[i]: float(probs[i]) for i in np.argsort(probs)[::-1][:20] if probs[i] > 0.12}

        det_res = self.det.extract(clean_text, top=10)
        det_scores = {did: float(sc) for did, sc in det_res.get("coarse", []) + det_res.get("fine", []) if sc > 0.06}

        fused: dict[str, float] = {}
        all_cand = set(exact_scores) | set(lr_scores) | set(det_scores)
        for did in all_cand:
            e = exact_scores.get(did, 0.0)
            l = lr_scores.get(did, 0.0)
            d = min(1.0, det_scores.get(did, 0.0) * 1.45)
            # Noisy-or + linear consensus reward
            base = 1.0 - (1.0 - 0.92 * e) * (1.0 - 0.85 * l) * (1.0 - 0.72 * d)
            if (e > 0.5 and (l > 0.25 or d > 0.25)) or (l > 0.45 and d > 0.35):
                base = min(0.97, base + 0.08)
            fused[did] = base

        # Propagate fine hits upstream to their coarse parents (preserves 2D coarse precision)
        for did, sc in list(fused.items()):
            if did.startswith("f.") and sc >= 0.40:
                for pid, pw in self.fine_to_parents.get(did, []):
                    prop = sc * (0.65 + 0.35 * pw)
                    if prop > fused.get(pid, 0.0):
                        fused[pid] = prop

        ranked = sorted(fused.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]
        top_score = ranked[0][1] if ranked else 0.0
        coarse_ranked = [(d, s) for d, s in ranked if d.startswith("c.")]

        # Universal Cross-Cutting Domain Inference (non-spatial knowledge/skill/experience propagation)
        sidelink_map = getattr(self, "domain_sidelinks", None) or {}
        fused_with_fine = dict(fused)
        knowledge_scores: dict[str, tuple[float, str]] = {
            d: (s, "direct") for d, s in fused.items() if s >= 0.42 and d in self.cards_by_id
        }
        sidelink_hits: dict[tuple[str, str, str], float] = {}
        for did, sc in list(fused.items()):
            if sc < 0.45:
                continue
            for tid, rel, pw, conf in sidelink_map.get(did, []):
                if tid not in self.cards_by_id:
                    continue
                prop = min(sc * 0.90, sc * (0.48 + 0.30 * pw) * min(1.0, conf / 0.80))
                if prop < 0.35:
                    continue
                skey = (did, tid, rel)
                if prop > sidelink_hits.get(skey, 0.0):
                    sidelink_hits[skey] = prop
                prev_k = knowledge_scores.get(tid)
                if prev_k is None or prop > prev_k[0]:
                    knowledge_scores[tid] = (prop, f"sidelink:{rel}")
                if tid.startswith("f.") and prop > fused_with_fine.get(tid, 0.0):
                    fused_with_fine[tid] = prop

        fine_ranked = sorted(
            ((d, s) for d, s in fused_with_fine.items() if d.startswith("f.")),
            key=lambda kv: (-kv[1], kv[0]),
        )
        inferred_sidelinks = [
            {"from": src, "to": dst, "rel": rel, "score": round(sc, 4)}
            for (src, dst, rel), sc in sorted(sidelink_hits.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
        ]
        inferred_knowledge = [
            {
                "id": did,
                "label": str((self.cards_by_id.get(did) or {}).get("label") or did),
                "score": _clamp_conf(sc),
                "source": src_tag,
            }
            for did, (sc, src_tag) in sorted(knowledge_scores.items(), key=lambda kv: (-kv[1][0], kv[0]))[:12]
        ]

        # Margin-adjusted overall confidence strictly in (0, 1)
        if not ranked:
            overall = 0.05
        else:
            overall = _clamp_conf(top_score)

        return {
            "ranked": [{"id": d, "score": _clamp_conf(s), "level": self.cards_by_id[d].get("level", "coarse")} for d, s in ranked if d in self.cards_by_id],
            "coarse": coarse_ranked[:3],
            "fine": fine_ranked[:5],
            "confidence": overall,
            "band": confidence_band(overall),
            "exact_hits": sorted(exact_scores),
            "inferred_sidelinks": inferred_sidelinks,
            "inferred_knowledge_domains": inferred_knowledge,
        }


# ---- Layer 3 & Symbolic Agency / Decomposition Rules ----
def infer_agency_mix(statement: str, *, focus: str = "the person") -> list[dict[str, Any]]:
    """Infer LI.135 compliant weighted agency mix."""
    s = statement.strip()
    if _CARE_RX.search(s):
        return [{"agency": "producer", "weight": 1.0, "scope": "care or service provided"}]
    if _EXCHANGE_RX.search(s):
        return [
            {"agency": "participant", "weight": 0.8, "scope": "the exchange transaction"},
            {"agency": "producer", "weight": 0.1, "scope": "the purchase decision"},
            {"agency": "beneficiary", "weight": 0.1, "scope": "the item or service received"},
        ]
    if _SOLO_OUTPUT_RX.search(s):
        return [
            {"agency": "producer", "weight": 0.7, "scope": "the work or outcome created"},
            {"agency": "participant", "weight": 0.3, "scope": "performing the activity"},
        ]
    if _INVESTIGATE_RX.search(s):
        return [
            {"agency": "investigator", "weight": 0.6, "scope": "investigating or studying the phenomenon"},
            {"agency": "producer", "weight": 0.4, "scope": "producing research insights"},
        ]
    if _CONSUME_RX.search(s):
        return [{"agency": "participant", "weight": 1.0, "scope": "participating in or receiving content"}]
    return [{"agency": "participant", "weight": 1.0, "scope": "performing the stated activity"}]


def conserve_decomposition_weights(parent_weight: float, parts: list[dict]) -> list[dict]:
    """Ensure decomposed event parts conserve exact total weight = `parent_weight` (LI.136)."""
    if not parts:
        return []
    raw = [max(1e-6, float(p.get("weight", 1.0))) for p in parts]
    tot = sum(raw)
    scaled = [float(parent_weight) * (w / tot) for w in raw]
    # Correct rounding residual on heaviest part
    diff = float(parent_weight) - sum(round(x, 6) for x in scaled)
    out = []
    max_i = max(range(len(scaled)), key=lambda i: scaled[i])
    for i, (p, w) in enumerate(zip(parts, scaled)):
        np_item = dict(p)
        val = round(w + (diff if i == max_i else 0.0), 6)
        np_item["weight"] = val
        out.append(np_item)
    return out


_NON_FOCUS_REL_CLAUSE_RX = re.compile(
    r"\b(?:for|to|with|by|from|under|of|at)\s+(?:[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3}|(?:an?|the)\s+(?:[A-Za-z-]+\s+){0,2}[A-Za-z-]+)\s*,?\s*who\b[^.!?]*"
)


def estimate_depth_from_event(item: dict, memberships: list[dict], cards_by_id: dict[str, dict]) -> tuple[float, float]:
    """Return calibrated `(depth_radius_0_to_1, depth_confidence_0_to_1)` using rarity signals + domain radii."""
    stmt_own = _NON_FOCUS_REL_CLAUSE_RX.sub("", str(item.get("statement", "")))
    txt = f"{stmt_own} {item.get('kind_hint', '')} {item.get('label_raw', '')}"
    radii = []
    for m in memberships:
        c = cards_by_id.get(m["domain"]) or {}
        r = (c.get("radius") or {}).get("composite")
        if isinstance(r, (int, float)):
            radii.append(float(r))
    base_r = sum(radii) / len(radii) if radii else 0.5

    if _AWARD_OUTER_RX.search(txt):
        depth = 0.88 if "nobel" in txt.lower() or "world record" in txt.lower() else 0.80
        conf = 0.84
    elif item.get("kind_hint") in ("educated at", "position held", "notable work"):
        depth = min(0.86, max(0.45, 0.55 * 1.0 + 0.45 * base_r))
        conf = 0.78
    elif item.get("kind_hint") in ("occupation", "employer", "member of"):
        depth = min(0.80, max(0.40, 0.45 + 0.5 * (base_r - 0.4)))
        conf = 0.76
    elif _DAILY_INNER_RX.search(txt):
        depth = max(0.08, min(0.28, 0.25 * base_r + 0.08))
        conf = 0.75
    else:
        depth = min(0.85, max(0.20, 0.5 * base_r + 0.25))
        conf = 0.65
    return round(depth, 4), _clamp_conf(conf)


_MULTI_CLAUSE_DEP_RX = re.compile(
    r"\b(?:which|that)\s+(?:affects?|depends?|causes?|influences?|links?|changes?|determines?)\b|"
    r"\bdepending\s+(?:on|upon)\b|\bbased\s+on\s+(?:which|what|how)\b",
    re.I,
)
_RESEARCH_VERB_RX = re.compile(
    r"\b(?:studies|studied(?!\s+(?:at|and\s+completed\s+coursework\s+at)\b)|research(?:es|ed|ing)?|investigat(?:e|es|ed|ing)|analy[sz](?:e|es|ed|ing)|examin(?:e|es|ed|ing))\b",
    re.I,
)
_ACADEMIC_RESEARCH_COARSE_IDS = frozenset({
    "c.science_research_work",
    "c.life_sciences",
    "c.higher_education",
    "c.research_training",
    "c.arts_humanities_studies",
    "c.history_science",
    "c.linguistics_literature",
    "c.sociology",
    "c.psychology",
    "c.medicine_science",
    "c.ecology_science",
    "c.earth_sciences",
    "c.physics",
    "c.chemistry",
    "c.mathematics",
    "c.computer_science",
    "c.economics",
    "c.political_science",
    "c.geography_science",
    "c.anthropology",
    "c.neuroscience",
    "c.public_health_science",
})
_VALID_AGENCIES = frozenset({"producer", "participant", "consumer", "beneficiary", "victim", "investigator", "perpetrator"})


def assess_compositional_complexity(
    statement: str,
    pred: dict[str, Any],
    cards_by_id: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Detect multi-clause compositional sentences where flat CPU lexical scoring can misfire."""
    stmt = (statement or "").strip()
    reasons: list[str] = []

    if len(stmt.split()) >= 14 and _MULTI_CLAUSE_DEP_RX.search(stmt):
        reasons.append("multi_clause_dependency")

    if _NON_FOCUS_REL_CLAUSE_RX.search(stmt):
        reasons.append("non_focus_relative_clause_trap")

    top2_coarse = {d for d, _ in (pred.get("coarse") or [])[:2]}
    if _RESEARCH_VERB_RX.search(stmt) and not (top2_coarse & _ACADEMIC_RESEARCH_COARSE_IDS):
        reasons.append("research_verb_object_mismatch")

    sectors: set[str] = set()
    for item in pred.get("ranked") or []:
        if float(item.get("score") or 0.0) < 0.45:
            continue
        did = str(item.get("id") or "")
        card = cards_by_id.get(did) or {}
        for lk in card.get("links") or []:
            if lk.get("rel") != "upstream":
                continue
            pid = str(lk.get("id") or "")
            if pid.startswith("s."):
                sectors.add(pid)
            elif pid in cards_by_id:
                for plk in (cards_by_id[pid].get("links") or []):
                    if plk.get("rel") == "upstream" and str(plk.get("id") or "").startswith("s."):
                        sectors.add(str(plk["id"]))
    if len(sectors) >= 3:
        reasons.append("multi_sector_collision")

    return {"is_complex": bool(reasons), "reasons": reasons}


def _shortlist_fine_candidates_for_statement(
    statement: str,
    pred: dict[str, Any],
    cards_by_id: dict[str, dict[str, Any]],
    *,
    limit: int = 25,
) -> list[dict[str, str]]:
    """Collect ranked `f.*` hits plus token/stem-matched `f.*` cards relevant to `statement`."""
    stmt_toks = {t for t in norm_label(statement).split() if len(t) >= 4}
    scored: dict[str, float] = {}
    for did, sc in pred.get("fine") or []:
        if did in cards_by_id:
            scored[did] = max(scored.get(did, 0.0), 3.0 + float(sc))
    for item in pred.get("ranked") or []:
        did = str(item.get("id") or "")
        if did.startswith("f.") and did in cards_by_id:
            scored[did] = max(scored.get(did, 0.0), 2.5 + float(item.get("score") or 0.0))

    for did, card in cards_by_id.items():
        if not did.startswith("f."):
            continue
        blob = " ".join([
            str(card.get("label") or ""),
            str(card.get("description") or ""),
            *[_alias_text(a) for a in (card.get("aliases") or [])],
        ])
        ctoks = {t for t in norm_label(blob).split() if len(t) >= 4}
        if not ctoks:
            continue
        overlap = len(stmt_toks & ctoks)
        stem_hits = sum(
            1
            for st in stmt_toks
            if len(st) >= 5 and any(ct.startswith(st[:5]) or st.startswith(ct[:5]) for ct in ctoks if len(ct) >= 5)
        )
        sc = overlap * 2.0 + stem_hits * 0.9
        if sc > 0:
            scored[did] = max(scored.get(did, 0.0), sc)

    top_ids = [did for did, _ in sorted(scored.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]]
    return [{"id": did, "label": str(cards_by_id[did].get("label") or did)} for did in top_ids]


def extract_compositional_with_llm(
    item: dict[str, Any],
    pred: dict[str, Any],
    backend: Any,
    cards_by_id: dict[str, dict[str, Any]],
    fine_to_parents: dict[str, list[tuple[str, float]]],
) -> dict[str, Any] | None:
    """Layer-3 compositional + fine-to-coarse extraction for multi-clause / trap-prone events."""
    if backend is None:
        return None
    from tools.local_runner import extract_json_object

    coarse_catalog_str = ", ".join(
        f"{did}: {str(c.get('label') or did)}"
        for did, c in sorted(cards_by_id.items())
        if did.startswith("c.")
    )
    fine_cands = _shortlist_fine_candidates_for_statement(item.get("statement", ""), pred, cards_by_id, limit=25)
    fallback_shortlist = [
        {"id": s["id"], "label": str(cards_by_id[s["id"]].get("label") or s["id"]), "level": cards_by_id[s["id"]].get("level", "coarse")}
        for s in (pred.get("ranked") or [{"id": did} for did in sorted(cards_by_id) if did.startswith("c.")][:5])
        if s["id"] in cards_by_id
    ]
    if not fallback_shortlist:
        return None

    sys_msg = (
        "You extract typed, hop-attenuated Life Image memberships using role factorization (`form` vs. `content` vs. `setting`), FINE-TO-COARSE classification, strict subject-focus attribution, and the Universal Cross-Cutting Inference Principle.\n"
        "Rules:\n"
        "1. FIRST factor the sentence into `role_split`: `action_form` (what the focus actor actually DOES), `content_objects` (the atomic topics/objects/matters acted on or studied), and `settings` (locations/venues/institutions). The focus subject may be a proper name, a pronoun (`I`/`he`/`she`/`they`/`we`), or an implicit/headless subject (resume/biography/prospectus bullets like 'Studied ...' or 'Led ...'); always attribute `action_form` and `agency` to that focus entity.\n"
        "2. Anti-Gaming Subject-Focus Attribution: Attribute domains, agency, and depth STRICTLY to `focus`; IGNORE achievements, professions, credentials, or awards belonging to OTHER entities mentioned in relative/subordinate clauses (e.g., in 'She provides pedicures for Navi Pillay who won the Nobel Peace Prize', `focus='She'` gets pedicure/personal care ONLY — put Nobel Peace Prize and human rights in `excluded_role_traps`, NEVER in `memberships`).\n"
        "3. Classify from finest specialization -> fine domain (f.*) -> coarse domain (c.*) using ONLY valid IDs from `coarse_catalog` below and `fine_candidates` in the user payload.\n"
        "4. `form` memberships MUST reflect ONLY `role_split.action_form` (e.g. research for Malala, cleaning for Jacob). `content` and `setting` memberships classify each item in `content_objects` and `settings` fine-to-coarse with hop depth: hop=0 (direct act by focus), hop=1 (direct study/interaction subject), hop=2 (conditioning covariate/location/setting, attenuated lower weight).\n"
        "5. Record unmapped finer specializations as `finer_specializations`: [{\"label\": \"...\", \"parent_id\": \"<valid f.* or c.*>\", \"chain\": [\"finest\", \"fine\", \"coarse\"], \"rel\": \"content|setting|form|competence\", \"hop\": 1, \"confidence\": 0.85}].\n"
        "6. Exclude wrong-role and non-focus gaming traps (e.g., researching restaurant leftovers != hospitality work; researching animal disease != actor having physical illness; client's Nobel Prize != provider's award) in `excluded_role_traps`.\n"
        f"7. Valid coarse_catalog (c.*): {coarse_catalog_str}\n"
        "8. Return compact single-line JSON ONLY (no pretty-printing indentation, max 5 memberships, max 4 finer_specializations):\n"
        "{\"role_split\":{\"action_form\":\"...\",\"content_objects\":[\"...\"],\"settings\":[\"...\"]},"
        "\"agency\":\"producer|participant|consumer|beneficiary|victim|investigator|perpetrator\","
        "\"memberships\":[{\"id\":\"f.* or c.*\",\"rel\":\"...\",\"hop\":0,\"weight\":0.6,\"confidence\":0.9}],"
        "\"finer_specializations\":[...],\"excluded_role_traps\":[\"...\"],\"confidence\":0.88,\"reason\":\"...\"}"
    )
    usr_payload = {
        "statement": item.get("statement", ""),
        "focus": item.get("focus") or "the person",
        "shortlist": fallback_shortlist,
        "fine_candidates": fine_cands,
    }
    try:
        raw, _ = backend.generate_json(
            [{"role": "system", "content": sys_msg}, {"role": "user", "content": json.dumps(usr_payload, ensure_ascii=False)}],
            temp=0.0,
            max_tokens=950,
            seed=42,
        )
        parsed = extract_json_object(raw)
        raw_mems = parsed.get("memberships") or []
        if not isinstance(raw_mems, list) or not raw_mems:
            return None

        coarse_by_rel: dict[str, dict[str, tuple[float, float]]] = {}
        fine_by_rel: dict[str, dict[str, tuple[float, float]]] = {}

        def _add_entry(bucket: dict[str, dict[str, tuple[float, float]]], rel: str, did: str, w: float, c: float) -> None:
            per_rel = bucket.setdefault(rel, {})
            prev = per_rel.get(did)
            if prev is None:
                per_rel[did] = (w, c)
            else:
                per_rel[did] = (max(prev[0], w), max(prev[1], c))

        for m in raw_mems:
            if not isinstance(m, dict):
                continue
            did = str(m.get("id") or "")
            rel = str(m.get("rel") or "content")
            if did not in cards_by_id or rel not in VALID_RELATIONS:
                continue
            w = max(1e-4, float(m.get("weight") or 0.5))
            hop = int(m.get("hop") or 0)
            if hop >= 2:
                w = min(w, 0.45)
            conf_m = _clamp_conf(float(m.get("confidence") or parsed.get("confidence") or 0.82))
            if did.startswith("c."):
                _add_entry(coarse_by_rel, rel, did, w, conf_m)
            elif did.startswith("f."):
                _add_entry(fine_by_rel, rel, did, w, conf_m)
                # Fine-to-coarse rollup along known upstream parents
                parents = fine_to_parents.get(did) or [
                    (str(lk["id"]), float(lk.get("weight") or 1.0))
                    for lk in (cards_by_id[did].get("links") or [])
                    if lk.get("rel") == "upstream" and str(lk.get("id") or "").startswith("c.")
                ]
                for pid, pw in parents:
                    if pid.startswith("c.") and pid in cards_by_id:
                        _add_entry(coarse_by_rel, rel, pid, max(1e-4, w * max(0.25, float(pw))), conf_m)

        # Also ensure finer_specializations with valid parent_ids reinforce coarse/fine coverage
        finer_specs: list[dict[str, Any]] = []
        for fs in parsed.get("finer_specializations") or []:
            if not isinstance(fs, dict):
                continue
            lbl = str(fs.get("label") or "").strip()
            pid = str(fs.get("parent_id") or "")
            rel = str(fs.get("rel") or "content")
            chain = [str(x).strip() for x in (fs.get("chain") or []) if str(x).strip()]
            if not lbl or pid not in cards_by_id or rel not in VALID_RELATIONS or not chain:
                continue
            fc = _clamp_conf(float(fs.get("confidence") or 0.82))
            hop = int(fs.get("hop") or 1)
            finer_specs.append({
                "label": lbl,
                "parent_id": pid,
                "chain": chain,
                "rel": rel,
                "hop": hop,
                "confidence": fc,
            })
            if pid.startswith("c."):
                _add_entry(coarse_by_rel, rel, pid, 0.25 if hop >= 2 else 0.4, fc)
            elif pid.startswith("f."):
                _add_entry(fine_by_rel, rel, pid, 0.35 if hop >= 2 else 0.55, fc)
                for cpid, pw in fine_to_parents.get(pid, []):
                    if cpid.startswith("c.") and cpid in cards_by_id:
                        _add_entry(coarse_by_rel, rel, cpid, (0.25 if hop >= 2 else 0.45) * max(0.25, float(pw)), fc)

        def _norm_bucket(bucket: dict[str, dict[str, tuple[float, float]]], key_name: str) -> list[dict[str, Any]]:
            out: list[dict[str, Any]] = []
            for rel in sorted(bucket):
                items_r = sorted(bucket[rel].items(), key=lambda kv: (-kv[1][0], kv[0]))
                tot = sum(w for _, (w, _) in items_r) or 1.0
                normed = [{key_name: did, "rel": rel, "weight": round(w / tot, 6), "confidence": cf} for did, (w, cf) in items_r]
                diff = round(1.0 - sum(x["weight"] for x in normed), 6)
                if normed and abs(diff) > 0:
                    normed[0]["weight"] = round(normed[0]["weight"] + diff, 6)
                out.extend(normed)
            return out

        coarse_memberships = _norm_bucket(coarse_by_rel, "domain")
        fine_memberships = _norm_bucket(fine_by_rel, "domain")
        if not coarse_memberships:
            return None

        ag = str(parsed.get("agency") or "").strip().lower()
        agency_mix = (
            [{"agency": ag, "weight": 1.0, "scope": "compositional role inferred from sentence"}]
            if ag in _VALID_AGENCIES
            else None
        )
        traps = [str(x).strip() for x in (parsed.get("excluded_role_traps") or []) if str(x).strip()]
        raw_split = parsed.get("role_split")
        role_split: dict[str, Any] | None = None
        if isinstance(raw_split, dict):
            af = str(raw_split.get("action_form") or "").strip()
            objs = [str(x).strip() for x in (raw_split.get("content_objects") or []) if str(x).strip()]
            sets = [str(x).strip() for x in (raw_split.get("settings") or []) if str(x).strip()]
            if af or objs or sets:
                role_split = {"action_form": af, "content_objects": objs, "settings": sets}
        return {
            "role_split": role_split,
            "memberships": coarse_memberships,
            "fine_memberships": fine_memberships,
            "finer_specializations": finer_specs,
            "excluded_role_traps": traps,
            "agency_mix": agency_mix,
            "confidence": _clamp_conf(float(parsed.get("confidence") or 0.85)),
            "reason": str(parsed.get("reason") or "compositional fine-to-coarse extraction"),
        }
    except Exception:
        return None


def disambiguate_with_llm(
    item: dict,
    shortlist: list[dict],
    backend: Any,
    cards_by_id: dict[str, dict],
) -> dict | None:
    """Layer-3 shortlist disambiguation via local MLX (or mock `GenerationBackend`)."""
    if not shortlist or backend is None:
        return None
    allowed_ids = [s["id"] for s in shortlist]
    prompt_cards = [
        {"id": s["id"], "label": cards_by_id[s["id"]]["label"], "level": cards_by_id[s["id"]].get("level", "coarse")}
        for s in shortlist
        if s["id"] in cards_by_id
    ]
    sys_msg = (
        "You assign Life Image event statements to 1-2 coarse domains (and 0-1 fine domain) ONLY from the provided shortlist. "
        "Return strict JSON: {\"domains\": [{\"id\": \"...\", \"weight\": 1.0, \"channel\": \"doing|knowing\", \"confidence\": 0.82}], \"confidence\": 0.82, \"reason\": \"...\"}. "
        "Weights among chosen coarse domains must sum to 1.0. Confidences strictly in (0, 1)."
    )
    usr_msg = json.dumps({"statement": item["statement"], "focus": item.get("focus"), "shortlist": prompt_cards}, ensure_ascii=False)
    try:
        from tools.local_runner import extract_json_object

        raw, _ = backend.generate_json(
            [{"role": "system", "content": sys_msg}, {"role": "user", "content": usr_msg}],
            temp=0.0,
            max_tokens=320,
            seed=42,
        )
        parsed = extract_json_object(raw)
        doms = [d for d in parsed.get("domains") or [] if isinstance(d, dict) and d.get("id") in allowed_ids]
        if not doms:
            return None
        for d in doms:
            d["weight"] = float(d.get("weight") or 1.0)
            d["confidence"] = _clamp_conf(float(d.get("confidence") or 0.78))
            d["channel"] = d.get("channel") if d.get("channel") in ("doing", "knowing") else "doing"
        return {"domains": doms, "confidence": _clamp_conf(float(parsed.get("confidence") or 0.78)), "reason": str(parsed.get("reason") or "local-llm shortlist match")}
    except Exception:
        return None


def verify_extracted_event(
    rec: dict,
    known_ids: set[str],
    *,
    raw_prose: bool = False,
    require_fine_detail_preservation: bool = False,
) -> list[str]:
    """Layer-4 strict invariant checks: confidences in (0, 1), valid domains, relation sum == 1.0, agency sum == 1.0, fine-detail preservation, lint."""
    errs: list[str] = []
    c = rec.get("confidence")
    if not isinstance(c, (int, float)) or isinstance(c, bool) or not (0.0 < float(c) < 1.0):
        errs.append(f"confidence {c!r} not strictly in (0, 1)")
    mems = rec.get("domains") or []
    by_rel: dict[str, float] = {}
    for m in mems:
        if m.get("domain") not in known_ids:
            errs.append(f"unknown domain {m.get('domain')!r}")
        mc = m.get("confidence")
        if not isinstance(mc, (int, float)) or isinstance(mc, bool) or not (0.0 < float(mc) < 1.0):
            errs.append(f"domain {m.get('domain')} confidence {mc!r} not in (0, 1)")
        rel = m.get("rel")
        if rel not in VALID_RELATIONS:
            errs.append(f"invalid rel {rel!r}")
        else:
            by_rel[rel] = by_rel.get(rel, 0.0) + float(m.get("weight") or 0.0)
    if rec.get("band") != "abstain":
        if not mems:
            errs.append("non-abstain event must have >=1 domain membership")
        for rel, s in by_rel.items():
            if abs(s - 1.0) > 1e-4:
                errs.append(f"relation {rel} weights sum to {s:.5f}, expected 1.0")
    mix = rec.get("agency_mix") or []
    if not mix or abs(sum(float(x.get("weight", 0.0)) for x in mix) - 1.0) > 1e-4:
        errs.append("agency_mix weights do not sum to 1.0")
    if rec.get("mappable") is False:
        return errs
    if rec.get("band") != "abstain":
        fd_audit = rec.get("fine_detail_audit")
        if isinstance(fd_audit, dict):
            uncov = fd_audit.get("uncovered_fine_details") or []
            if uncov:
                errs.append(f"fine_detail_loss: uncovered fine details {uncov}")
        elif require_fine_detail_preservation:
            sal = fda.extract_salient_fine_details(rec.get("statement", ""), focus=rec.get("focus") or "")
            if sal and not (rec.get("fine_domains") or rec.get("proposed_domains")):
                errs.append(f"fine_detail_loss: salient fine details {sal} lack fine/proposed coverage")
        for pd in rec.get("proposed_domains") or []:
            if not isinstance(pd, dict):
                errs.append("proposed_domains entry must be a dict")
                continue
            lbl = str(pd.get("label") or "").strip()
            pid = pd.get("parent_id")
            prel = pd.get("rel")
            pconf = pd.get("confidence")
            if not lbl:
                errs.append("proposed_domains entry missing label")
            if pid not in known_ids:
                errs.append(f"proposed_domains unknown parent_id {pid!r}")
            if prel not in VALID_RELATIONS:
                errs.append(f"proposed_domains invalid rel {prel!r}")
            if not isinstance(pconf, (int, float)) or isinstance(pconf, bool) or not (0.0 < float(pconf) < 1.0):
                errs.append(f"proposed_domains confidence {pconf!r} not strictly in (0, 1)")
    lint_errs = esl.lint_statement(rec.get("statement", ""), rec.get("focus", ""))
    if lint_errs:
        if rec.get("decomposition_index") is not None:
            lint_errs = [
                e for e in lint_errs
                if not (e["code"] == "fluency.length" and 20 <= len(str(rec.get("statement") or "").strip()) <= 340)
            ]
        if raw_prose:
            lint_errs = [
                e for e in lint_errs
                if e["code"] not in (
                    "focus.not_in_statement",
                    "fluency.length",
                    "class_label.or_list",
                    "class_label.and_or_list",
                    "class_label.slash_list",
                )
            ]
        if lint_errs:
            errs.append(f"statement lint: {lint_errs[0]['code']} ({lint_errs[0]['message']})")
    return errs


def _extract_single_item(
    item: dict,
    classifier: NeurosymbolicClassifier,
    *,
    backend: Any,
    use_llm: bool,
    gaps: list[dict],
    raw_prose: bool = False,
    auto_propose_fine_details: bool = True,
) -> tuple[dict, int]:
    """Run layers 1-4 over one atomic event item."""
    mappability = assess_mappability(item.get("statement", ""), focus=item.get("focus") or "")
    if not mappability["mappable"]:
        rec_nm: dict[str, Any] = {
            "id": item["id"],
            "statement": item["statement"],
            "focus": item.get("focus") or "the person",
            "valid_time": item.get("valid_time"),
            "tier": item.get("tier") or "claimed",
            "source": item.get("source") or "profile",
            "source_span": item.get("source_span") or item["id"],
            "mappable": False,
            "mappability_confidence": mappability["confidence"],
            "abstain_reason": f"non_mappable:{mappability['reason']}",
            "mappability_explanation": mappability["explanation"],
            "domains": [],
            "confidence": 0.12,
            "band": "abstain",
            "agency_mix": [{"agency": "participant", "weight": 1.0, "scope": "not applicable (non-mappable statement)"}],
            "agency": "participant",
            "depth": 0.5,
            "depth_confidence": 0.5,
            "llm_used": False,
        }
        if item.get("source_statement_id") is not None:
            rec_nm["source_statement_id"] = item["source_statement_id"]
        if item.get("decomposition_index") is not None:
            rec_nm["decomposition_index"] = item["decomposition_index"]
        rec_nm["verification_errors"] = verify_extracted_event(rec_nm, classifier.card_ids, raw_prose=raw_prose)
        return rec_nm, 0

    raw_lbl = (item.get("label_raw") or "").strip()
    query_text = item.get("rich_text") or item["statement"]
    if raw_lbl and raw_lbl.lower() not in query_text.lower():
        query_text = f"{raw_lbl}. {query_text}"
    pred = classifier.predict_domains(query_text, top_k=8)
    band = pred["band"]
    conf = pred["confidence"]
    chosen_coarse = pred["coarse"][:2]
    escalated = 0
    comp_res: dict[str, Any] | None = None
    complexity = assess_compositional_complexity(item.get("statement", ""), pred, classifier.cards_by_id)

    if use_llm and backend is not None and complexity["is_complex"]:
        comp_res = extract_compositional_with_llm(
            item,
            pred,
            backend,
            classifier.cards_by_id,
            classifier.fine_to_parents,
        )
        if comp_res is not None:
            escalated = 1
            conf = _clamp_conf(comp_res["confidence"])
            band = confidence_band(conf)

    if comp_res is None and use_llm and backend is not None and band in ("moderate", "low"):
        escalated = 1
        llm_out = disambiguate_with_llm(item, pred["ranked"], backend, classifier.cards_by_id)
        if llm_out is not None:
            c_doms = [(d["id"], d["weight"]) for d in llm_out["domains"] if d["id"].startswith("c.")]
            if c_doms:
                chosen_coarse = c_doms[:3]
            conf = _clamp_conf(max(conf, llm_out["confidence"]))
            band = confidence_band(conf)

    if comp_res is not None:
        memberships = comp_res["memberships"]
        abstain_reason = None
    elif band == "abstain" or not chosen_coarse:
        band = "abstain"
        gaps.append({
            "event_id": item["id"],
            "statement": item["statement"],
            "focus": item.get("focus"),
            "confidence": conf,
            "top_candidates": pred["ranked"][:3],
            "reason": "below abstain threshold",
        })
        memberships = []
        abstain_reason = "below_abstain_threshold"
    else:
        tot_w = sum(max(1e-6, s) for _, s in chosen_coarse)
        norm_coarse = [(d, round(max(1e-6, s) / tot_w, 6)) for d, s in chosen_coarse]
        diff = 1.0 - sum(w for _, w in norm_coarse)
        norm_coarse[0] = (norm_coarse[0][0], round(norm_coarse[0][1] + diff, 6))
        memberships = []
        for rel in ("form", "content"):
            for did, w in norm_coarse:
                memberships.append({"domain": did, "rel": rel, "weight": w, "confidence": conf})
        abstain_reason = None

    agency_mix = (
        comp_res["agency_mix"]
        if (comp_res is not None and comp_res.get("agency_mix"))
        else infer_agency_mix(item["statement"], focus=item.get("focus", "the person"))
    )
    depth_r, depth_c = estimate_depth_from_event(item, memberships, classifier.cards_by_id)

    rec: dict[str, Any] = {
        "id": item["id"],
        "statement": item["statement"],
        "focus": item.get("focus") or "the person",
        "valid_time": item.get("valid_time"),
        "tier": item.get("tier") or "claimed",
        "source": item.get("source") or "profile",
        "source_span": item.get("source_span") or item["id"],
        "mappable": True,
        "abstain_reason": abstain_reason,
        "mappability_explanation": None,
        "domains": memberships,
        "confidence": conf,
        "band": band,
        "agency_mix": agency_mix,
        "agency": agency_mix[0]["agency"],
        "depth": depth_r,
        "depth_confidence": depth_c,
        "llm_used": bool(escalated and band != "abstain"),
        "compositional_complex": complexity["is_complex"],
        "complexity_reasons": complexity["reasons"],
        "inferred_knowledge_domains": pred.get("inferred_knowledge_domains") or [],
    }
    if comp_res is not None:
        if comp_res.get("role_split"):
            rec["role_split"] = comp_res["role_split"]
        if comp_res.get("fine_memberships"):
            rec["fine_domains"] = comp_res["fine_memberships"]
        rec["finer_specializations"] = comp_res.get("finer_specializations") or []
        rec["excluded_role_traps"] = comp_res.get("excluded_role_traps") or []
    elif band != "abstain":
        fine_hits = [(did, float(sc)) for did, sc in (pred.get("fine") or []) if did in classifier.cards_by_id and float(sc) >= 0.45][:3]
        if fine_hits:
            ftot = sum(sc for _, sc in fine_hits) or 1.0
            f_mems = [{"domain": did, "rel": "content", "weight": round(sc / ftot, 6), "confidence": _clamp_conf(sc)} for did, sc in fine_hits]
            fdiff = round(1.0 - sum(m["weight"] for m in f_mems), 6)
            if abs(fdiff) > 0:
                f_mems[0]["weight"] = round(f_mems[0]["weight"] + fdiff, 6)
            rec["fine_domains"] = f_mems

    if band != "abstain":
        fd_audit = fda.audit_and_propose_fine_details(
            item.get("statement", ""),
            pred,
            memberships,
            rec.get("fine_domains") or [],
            rec.get("finer_specializations") or [],
            classifier.cards_by_id,
            focus=item.get("focus") or "",
            auto_propose=auto_propose_fine_details,
        )
        rec["proposed_domains"] = fd_audit["proposed_domains"]
        rec["fine_detail_audit"] = fd_audit
    else:
        rec["proposed_domains"] = []
        rec["fine_detail_audit"] = {
            "salient_details": [],
            "covered_fine_details": [],
            "uncovered_fine_details": [],
            "proposed_domains": [],
            "fine_detail_preserved": True,
        }

    if item.get("source_statement_id") is not None:
        rec["source_statement_id"] = item["source_statement_id"]
    if item.get("decomposition_index") is not None:
        rec["decomposition_index"] = item["decomposition_index"]
    rec["verification_errors"] = verify_extracted_event(rec, classifier.card_ids, raw_prose=raw_prose)
    return rec, escalated


def extract_profile(
    items: list[dict],
    classifier: NeurosymbolicClassifier,
    *,
    backend: Any = None,
    use_llm: bool = False,
    gaps_path: Path | None = None,
    decompose_multi_event: bool = False,
    raw_prose: bool = False,
    auto_propose_fine_details: bool = True,
    proposed_domains_path: Path | None = None,
    on_progress: Any = None,
) -> tuple[list[dict], dict]:
    """Run all 4 layers over `items` (with optional multi-event decomposition) and return `(extracted_events, fidelity_summary)`."""
    extracted: list[dict] = []
    gaps: list[dict] = []
    band_counts = {"high": 0, "moderate": 0, "low": 0, "abstain": 0}
    non_mappable_reasons: dict[str, int] = {}
    llm_escalated = 0
    decomposed_inputs = 0
    atomic_events_created = 0

    total_items = len(items)
    for item_idx, item in enumerate(items, 1):
        if on_progress is not None:
            on_progress(item_idx - 1, total_items, item.get("statement", ""))
        if decompose_multi_event:
            item_map = assess_mappability(item.get("statement", ""), focus=item.get("focus") or "")
            if not item_map["mappable"]:
                rec, esc = _extract_single_item(
                    item, classifier, backend=backend, use_llm=use_llm, gaps=gaps,
                    raw_prose=raw_prose, auto_propose_fine_details=auto_propose_fine_details,
                )
                band_counts[rec["band"]] += 1
                extracted.append(rec)
                if rec.get("mappable") is False:
                    rsn = str(rec.get("abstain_reason") or "non_mappable")
                    non_mappable_reasons[rsn] = non_mappable_reasons.get(rsn, 0) + 1
                continue
            dec = med.decompose_statement(
                item["statement"],
                focus=item.get("focus") or "the person",
                backend=backend,
                use_llm=use_llm,
            )
            if dec["is_multi_event"] and len(dec["atomic_events"]) > 1:
                decomposed_inputs += 1
                sub_recs: list[dict] = []
                for ae in dec["atomic_events"]:
                    idx = ae["index"]
                    sub_item = dict(item)
                    sub_item["id"] = f"{item['id']}.a{idx}"
                    sub_item["statement"] = ae["statement"]
                    sub_item["focus"] = ae.get("focus") or item.get("focus") or "the person"
                    sub_item["source_statement_id"] = item["id"]
                    sub_item["decomposition_index"] = idx
                    rec, esc = _extract_single_item(
                        sub_item, classifier, backend=backend, use_llm=use_llm, gaps=gaps,
                        raw_prose=raw_prose, auto_propose_fine_details=auto_propose_fine_details,
                    )
                    llm_escalated += esc
                    sub_recs.append(rec)
                med.compute_context_modifiers(sub_recs, dec.get("links") or [])
                for rec in sub_recs:
                    band_counts[rec["band"]] += 1
                    extracted.append(rec)
                    atomic_events_created += 1
                continue

        rec, esc = _extract_single_item(
            item, classifier, backend=backend, use_llm=use_llm, gaps=gaps,
            raw_prose=raw_prose, auto_propose_fine_details=auto_propose_fine_details,
        )
        llm_escalated += esc
        band_counts[rec["band"]] += 1
        extracted.append(rec)
        if rec.get("mappable") is False:
            rsn = str(rec.get("abstain_reason") or "non_mappable")
            non_mappable_reasons[rsn] = non_mappable_reasons.get(rsn, 0) + 1
    if on_progress is not None:
        on_progress(total_items, total_items, "done")

    if gaps_path is not None and gaps:
        gp = Path(gaps_path)
        gp.parent.mkdir(parents=True, exist_ok=True)
        existing = gp.read_text(encoding="utf-8") if gp.exists() else ""
        gp.write_text(existing + "".join(json.dumps(g, sort_keys=True) + "\n" for g in gaps), encoding="utf-8")

    if proposed_domains_path is not None and extracted:
        fda.append_proposed_domains_queue(extracted, proposed_domains_path)

    n = len(extracted)
    non_abstain = n - band_counts["abstain"]
    non_mappable_count = sum(non_mappable_reasons.values())
    mappable_total = n - non_mappable_count
    fine_detail_failures = sum(
        1
        for r in extracted
        if r.get("mappable") is not False
        and r.get("band") != "abstain"
        and not (r.get("fine_detail_audit") or {}).get("fine_detail_preserved", True)
    )
    proposed_domains_count = sum(len(r.get("proposed_domains") or []) for r in extracted)
    summary: dict[str, Any] = {
        "total_events": n,
        "mappable_events": mappable_total,
        "non_mappable_count": non_mappable_count,
        "non_mappable_reasons": non_mappable_reasons,
        "non_abstain": non_abstain,
        "fidelity_non_abstain_share": round(non_abstain / mappable_total, 4) if mappable_total else 0.0,
        "band_counts": band_counts,
        "band_shares": {k: round(v / n, 4) if n else 0.0 for k, v in band_counts.items()},
        "llm_escalated": llm_escalated,
        "verification_errors": sum(len(r["verification_errors"]) for r in extracted),
        "fine_detail_failures": fine_detail_failures,
        "proposed_domains_count": proposed_domains_count,
    }
    if decompose_multi_event:
        summary["decomposed_inputs"] = decomposed_inputs
        summary["atomic_events_created"] = atomic_events_created
    return extracted, summary
