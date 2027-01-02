#!/usr/bin/env python3
"""LI.146 Task 3: Domain graph hygiene — merge near-duplicates as aliases & generate definitional descriptions.

Non-destructive: reads `data/library/local_loop/bf_domain_graph_v1.json` and writes:
- `data/library/li146/domain_id_map.json` (old_id -> new_id map applied by `li146_score.compare`)
- `data/library/li146/bf_domain_graph_v1_clean.json` (local, gitignored cleaned graph with merged
  aliases, redirected deduplicated edges, zero self-loops, and optional LLM-authored definitions)

Rework per lead review: NO templated boilerplate filler ("is an activity, practice, or domain under ...").
Fragment descriptions are replaced with one plain-English definitional sentence describing what the
domain is and what a person does in it, authored by the local model from ONLY label, parents,
siblings, and existing aliases (never tuning paragraphs or their labels). Stray fragment aliases
(e.g. "santo domingo", "last decade", "academic pressure") are scrubbed from descriptions and aliases.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GRAPH_PATH = ROOT / "data/library/local_loop/bf_domain_graph_v1.json"
DEFAULT_OUT_GRAPH = ROOT / "data/library/li146/bf_domain_graph_v1_clean.json"
DEFAULT_OUT_MAP = ROOT / "data/library/li146/domain_id_map.json"
DEFAULT_OUT_PILOT = ROOT / "data/library/li146/domain_descriptions_sample50.jsonl"
DEFAULT_OUT_PERSON_FIXES = ROOT / "data/library/li146/domain_person_noun_fixes.jsonl"
DEFAULT_OUT_NON_FIELD_FIXES = ROOT / "data/library/li146/domain_non_field_fixes.jsonl"
DEFAULT_OUT_SHORT_DESCS = ROOT / "data/library/li146/domain_short_desc_fixes.jsonl"
DEFAULT_OUT_WIKI_DESCS = ROOT / "data/library/li146/domain_wiki_descriptions.jsonl"
DEFAULT_OUT_LINT_FIXES = ROOT / "data/library/li146/domain_lint_fixes.jsonl"
DEFAULT_OUT_FINISH_FIXES = ROOT / "data/library/li146/domain_finish_fixes.jsonl"
DEFAULT_OUT_PARENT_DECISIONS = ROOT / "data/library/li146/domain_parent_decisions.jsonl"
DEFAULT_OUT_PROPOSALS = ROOT / "data/library/li146/domain_parent_and_alias_proposals.json"
DEFAULT_PROMOTED_DOMAINS = ROOT / "data/library/li146/domain_proposals_promoted.jsonl"
DEFAULT_OVERRIDE_FILES: tuple[Path, ...] = (
    DEFAULT_OUT_WIKI_DESCS,
    DEFAULT_OUT_PILOT,
    DEFAULT_OUT_PERSON_FIXES,
    DEFAULT_OUT_NON_FIELD_FIXES,
    DEFAULT_OUT_SHORT_DESCS,
    DEFAULT_OUT_LINT_FIXES,
    DEFAULT_OUT_FINISH_FIXES,
    DEFAULT_OUT_PARENT_DECISIONS,
)
DEFAULT_MODEL = "mlx-community/Qwen3-4B-4bit"

# Explicit near-duplicate merges named in LI.146 Task 3 & structure review.
DEFAULT_MERGE_MAP: dict[str, str] = {
    "f.family_practice": "f.family_and_general_practice_medicine",
    "f.studying_dentistry": "f.dental_studies",
    "f.negotiation": "f.negotiating",
    "f.doctoral_degree_completion": "f.doctorate",
    "f.associate_complementary_medicine_professional_traditional": "f.complementary_medicine_professional_traditional",
    "f.refuse_worker": "f.disposal_management_waste",
}

_BOILERPLATE_PHRASES = (
    "is an activity, practice, or domain under",
    "is a life activity, practice, or knowledge domain",
    "also known as:",
    "atus 2025 major activity category",
)

_METADATA_RX = re.compile(r"\batus\s+20\d{2}\s+major\s+activity\s+category\b", re.I)
_THINK_RX = re.compile(r"<think>.*?</think>", re.S | re.I)
_WORD_RX = re.compile(r"[a-z0-9]+")

_STOPWORDS = frozenset({
    "a", "an", "and", "or", "of", "the", "in", "on", "at", "to", "for", "with", "by", "from",
    "as", "is", "are", "be", "that", "this", "it", "its", "other", "general", "activity",
    "activities", "practice", "work", "study", "studies", "domain", "field", "branch", "type",
})

_CLAUSE_VERB_ENDINGS = frozenset({
    "functioned", "confirming", "confirmed", "ensuring", "completed", "started", "reported",
    "showing", "causing", "making", "using", "having", "being", "getting",
})

_PREP_SPLIT_RX = re.compile(r"\b(?:for|with|of|to|against|by|from|among|between|in|on)\b", re.I)
_PHYSICS_MECHANICS_RX = re.compile(
    r"\b(?:fluid|quantum|classical|statistical|soil|structural|celestial|continuum|solid|contact|bio|wave|analytical|computational)\s+mechanics\b|\bmechanics\s+of\s+materials\b",
    re.I,
)

_PERSON_NOUNS = frozenset({
    "person", "people", "child", "children", "teenager", "teenagers", "adolescent", "adolescents",
    "youth", "adult", "adults", "elder", "elders", "infant", "infants", "baby", "babies",
    "man", "men", "woman", "women", "boy", "boys", "girl", "girls",
    "mother", "mothers", "father", "fathers", "parent", "parents", "orphan", "orphans",
    "widow", "widows", "widower", "widowers",
    "student", "students", "pupil", "pupils", "teacher", "teachers", "educator", "educators",
    "instructor", "instructors", "professor", "professors", "scholar", "scholars",
    "researcher", "researchers", "academic", "academics",
    "worker", "workers", "employee", "employees", "laborer", "laborers", "labourer", "labourers",
    "staff", "officer", "officers", "official", "officials", "clerk", "clerks",
    "secretary", "secretaries", "assistant", "assistants", "aide", "aides", "helper", "helpers",
    "doctor", "doctors", "nurse", "nurses", "midwife", "midwives", "physician", "physicians",
    "surgeon", "surgeons", "dentist", "dentists", "therapist", "therapists",
    "practitioner", "practitioners", "clinician", "clinicians", "pharmacist", "pharmacists",
    "paramedic", "paramedics", "engineer", "engineers", "scientist", "scientists",
    "technician", "technicians", "technologist", "technologists",
    "specialist", "specialists", "analyst", "analysts", "manager", "managers",
    "director", "directors", "supervisor", "supervisors", "executive", "executives",
    "administrator", "administrators", "coordinator", "coordinators",
    "planner", "planners", "surveyor", "surveyors",
    "artist", "artists", "painter", "painters", "sculptor", "sculptors",
    "writer", "writers", "author", "authors", "poet", "poets", "novelist", "novelists",
    "biographer", "autobiographer", "playwright", "journalist", "journalists",
    "reporter", "reporters", "editor", "editors", "musician", "musicians",
    "composer", "composers", "singer", "singers", "actor", "actors", "actress",
    "dancer", "dancers", "performer", "performers", "narrator", "narrators",
    "announcer", "announcers", "broadcaster", "broadcasters", "photographer", "photographers",
    "filmmaker", "filmmakers", "virtuoso", "model", "models",
    "athlete", "athletes", "competitor", "competitors", "player", "players",
    "coach", "coaches", "referee", "referees", "umpire", "umpires",
    "driver", "drivers", "pilot", "pilots", "sailor", "sailors", "captain", "captains",
    "crew", "operator", "operators", "controller", "controllers",
    "soldier", "soldiers", "fighter", "fighters", "warrior", "warriors",
    "guard", "guards", "police", "detective", "detectives", "inspector", "inspectors",
    "investigator", "investigators", "lawyer", "lawyers", "judge", "judges",
    "attorney", "attorneys", "magistrate", "magistrates", "prosecutor", "notary", "paralegal",
    "politician", "politicians", "legislator", "legislators", "minister", "ministers",
    "president", "monarch", "king", "queen", "ruler", "leader", "leaders", "diplomat", "diplomats",
    "priest", "priests", "pastor", "pastors", "monk", "monks", "nun", "nuns",
    "rabbi", "imam", "clergy", "missionary", "missionaries",
    "activist", "activists", "advocate", "advocates", "volunteer", "volunteers",
    "organizer", "organizers", "campaigner", "campaigners",
    "victim", "victims", "survivor", "survivors", "patient", "patients",
    "refugee", "refugees", "migrant", "migrants", "immigrant", "immigrants",
    "citizen", "citizens", "resident", "residents", "native", "foreigner", "exile",
    "criminal", "criminals", "prisoner", "prisoners", "inmate", "inmates",
    "offender", "offenders", "thief", "thieves", "robber", "murderer", "killer", "terrorist",
    "hacker", "hackers",
    "farmer", "farmers", "grower", "growers", "breeder", "breeders",
    "fisher", "fishers", "fisherman", "fishermen", "hunter", "hunters",
    "trapper", "trappers", "gatherer", "gatherers", "logger", "loggers", "miner", "miners",
    "carpenter", "carpenters", "plumber", "plumbers", "electrician", "electricians",
    "mechanic", "mechanics", "repairer", "repairers", "installer", "installers",
    "builder", "builders", "mason", "masons", "welder", "welders",
    "blacksmith", "blacksmiths", "toolmaker", "toolmakers", "machinist", "machinists",
    "assembler", "assemblers", "finisher", "finishers", "cleaner", "cleaners",
    "launderer", "launderers", "chef", "chefs", "cook", "cooks", "baker", "bakers",
    "butcher", "butchers", "waiter", "waiters", "bartender", "bartenders",
    "barber", "barbers", "hairdresser", "hairdressers", "beautician", "beauticians",
    "tailor", "tailors", "shoemaker", "shoemakers", "weaver", "weavers",
    "merchant", "merchants", "trader", "traders", "dealer", "dealers",
    "broker", "brokers", "banker", "bankers", "teller", "tellers", "cashier", "cashiers",
    "salesperson", "salespersons", "vendor", "vendors", "peddler",
    "accountant", "accountants", "auditor", "auditors", "actuary", "actuaries",
    "economist", "economists", "consultant", "consultants", "advisor", "advisors",
    "agent", "agents", "representative", "representatives",
    "entrepreneur", "entrepreneurs", "founder", "founders", "owner", "owners",
    "proprietor", "proprietors", "employer", "employers",
    "librarian", "librarians", "archivist", "archivists", "curator", "curators",
    "architect", "architects", "designer", "designers", "developer", "developers",
    "programmer", "programmers",
    "astronomer", "biologist", "chemist", "physicist", "geologist", "historian",
    "philosopher", "psychologist", "sociologist", "anthropologist", "archaeologist",
    "linguist", "mathematician", "statistician",
    "professional", "professionals", "expert", "experts", "apprentice", "intern",
    "fellow", "graduate", "graduates", "alumni",
    "spouse", "husband", "wife", "partner", "partners", "sibling", "siblings",
    "friend", "friends", "neighbor", "neighbour", "member", "members",
    "user", "users", "consumer", "consumers", "customer", "customers",
    "client", "clients", "donor", "donors", "recipient", "recipients",
    "beneficiary", "beneficiaries",
    "firefighter", "firefighters", "lifeguard", "caretaker", "janitor", "porter",
    "messenger", "courier", "collector", "collectors", "attendant", "attendants",
    "guide", "guides", "host", "hosts", "steward", "stewards",
    "printer", "printers", "potter", "potters", "glassmaker", "jeweller",
    "craftsperson", "craftspeople", "artisan", "artisans",
})

_DESC_PERSON_OPEN_RX = re.compile(
    r"^(?:a |an |the )?(?:person|people|individual|someone|child|teenager|worker|workers|parent|group of people|type of displaced person)\b",
    re.I,
)
_DESC_PLURAL_ROLE_START_RX = re.compile(
    r"^[A-Z][a-z]+(?:\s+(?!by\b|among\b|of\b|for\b|with\b|to\b|from\b)[a-z,&'-]+){0,3}\s+(?:workers|professionals|managers|technicians|operators|officers|assistants|clerks|secretaries|salespersons|labourers|laborers|assemblers|practitioners|artists|officials|aides|brokers|agents|developers|analysts|architects|planners|surveyors|designers|librarians|archivists|curators|cleaners|painters|finishers|blacksmiths|toolmakers|welders|farmers|fishers|hunters|miners|builders|drivers|pilots|controllers)\b",
)


def _head_ends_in_person_noun(label: str) -> bool:
    lbl = label.strip()
    if not lbl:
        return False
    if _PHYSICS_MECHANICS_RX.search(lbl):
        return False
    head = _PREP_SPLIT_RX.split(lbl)[0].strip()
    words = re.findall(r"[a-z]+", head.lower())
    if not words:
        return False
    # Gerund activity headings ("Helping Household Adults", "Working as a legislator", etc.)
    # Allow "Building" when it modifies a person noun (e.g. "Building finishers and related trades workers").
    if words[0].endswith("ing") and words[0] != "building":
        return False
    return words[-1] in _PERSON_NOUNS


_LINT_PERSON_RX = re.compile(
    r"\b(?:workers?|operators?|clerks?|technicians?|assistants?|professionals?|labourers?|supervisors?|officials?)\b",
    re.I,
)


def is_person_noun_domain(node: dict[str, Any], *, merge_map: dict[str, str] = DEFAULT_MERGE_MAP) -> bool:
    """True if a fine domain (`f.*`) names a person/role/status instead of a field, practice, or phenomenon."""
    nid = str(node.get("id") or "")
    if not nid.startswith("f.") or nid in merge_map:
        return False
    lbl = str(node.get("label") or "").strip()
    desc = str(node.get("description") or "").strip()
    if _LINT_PERSON_RX.search(lbl):
        return True
    words = re.findall(r"[a-z]+", lbl.lower())
    if words and words[0].endswith("ing") and words[0] != "building":
        return False
    if desc == "Occupation seen in public records.":
        return True
    if _DESC_PERSON_OPEN_RX.search(desc):
        return True
    return _head_ends_in_person_noun(lbl)


def clean_cutoff_isco_desc(desc: str) -> str:
    """Trim truncated ISCO 'Tasks performed usually include...' descriptions at a clean clause boundary."""
    s = str(desc or "").strip()
    if "Tasks performed usually include" not in s or s.endswith("."):
        return s
    for sep in ("; ", ", "):
        if sep in s:
            cand = s.rsplit(sep, 1)[0].rstrip(" ,;:")
            if len(cand.split()) >= 8:
                return cand + "."
    return s.rstrip(" ,;:") + "."


_NON_FIELD_ORG_RX = re.compile(
    r"^(?:a |an |the )?(?:type of )?(?:organization|organisation|association|union|political party|group of people|community|institution|club|society|nonprofit|agency|committee)\b",
    re.I,
)
_NON_FIELD_OBJ_RX = re.compile(
    r"^(?:a |an |the )?(?:type of |coin-operated |non-immigrant )?(?:(?:device|machine|tool|instrument|weapon|vehicle|software|website|platform|discussion or informational website|structure|document|visa|credential|medal|prize|award|object|artifact)\b|building,)",
    re.I,
)
_EXPLICIT_ARTIFACT_IDS = frozenset({
    "f.captcha",
    "f.admission_fee",
    "f.1_j_visa",
    "f.arcade_game_machine_video",
    "f.blog",
    "f.control_parental",
})
_CATCHALL_OTHER_RX = re.compile(
    r"(?:^other\s+|\bother job\(s\)|\bother financial services\b|\bother ranks\b|\bother transportation\b|\bn\.e\.c\.)",
    re.I,
)


def classify_non_field_domain(node: dict[str, Any], *, merge_map: dict[str, str] = DEFAULT_MERGE_MAP) -> str | None:
    """Classify non-field fine domains into cleanup categories, or None if likely a valid field/activity."""
    nid = str(node.get("id") or "")
    if not nid.startswith("f.") or nid in merge_map:
        return None
    lbl = str(node.get("label") or "").strip()
    desc = str(node.get("description") or "").strip()
    dlow = desc.lower()
    if "named in a cached answer" in dlow:
        return "meta_note"
    if "award class seen in public records" in dlow:
        return "award_class"
    if _CATCHALL_OTHER_RX.search(lbl):
        return "catchall_other"
    if nid in _EXPLICIT_ARTIFACT_IDS:
        return "object_or_artifact"
    # Skip genuine activity / gerund nodes
    low_lbl = lbl.lower()
    words = re.findall(r"[a-z]+", low_lbl)
    if low_lbl in ("constructing", "do it yourself"):
        return None
    if words and words[0].endswith("ing") and words[0] != "building":
        return None
    if _NON_FIELD_ORG_RX.search(desc):
        return "organization_or_group"
    if _NON_FIELD_OBJ_RX.search(desc):
        return "object_or_artifact"
    return None


def validate_field_rewrite(new_label: str, definition: str) -> tuple[bool, list[str]]:
    """Validate that a rewritten label & definition name a field/practice/phenomenon, not a person."""
    ok, reasons = validate_definition(definition, label=new_label)
    lbl = str(new_label or "").strip()
    if not lbl:
        reasons.append("empty_label")
    elif _head_ends_in_person_noun(lbl):
        reasons.append(f"person_noun_label({lbl})")
    d = str(definition or "").strip()
    if _DESC_PERSON_OPEN_RX.search(d) or _DESC_PLURAL_ROLE_START_RX.search(d):
        reasons.append("person_framed_def")
    return (not reasons), reasons


def _alias_text(a: Any) -> str:
    return str(a.get("text") if isinstance(a, dict) else a).strip()


_ABBREV_RX = re.compile(r"[A-Z0-9&.-]{2,8}s?")  # same rule as li146_graph_lint.ABBREVIATION


def _name_key(text: str) -> str:
    """Comparison key for a label or alias: case-insensitive, except abbreviations (ACT is not act)."""
    t = str(text).strip()
    return t if _ABBREV_RX.fullmatch(t) else t.lower()


def _content_stems(text: str) -> set[str]:
    out = set()
    for w in _WORD_RX.findall(text.lower()):
        if len(w) <= 2 or w in _STOPWORDS:
            continue
        out.add(w[:5])
    return out


def is_fragment_description(node: dict[str, Any], *, min_desc_words: int = 6) -> bool:
    """True if a fine domain (`f.*`) lacks a real plain-English definition."""
    nid = str(node.get("id") or "")
    if not nid.startswith("f."):
        return False
    desc = str(node.get("description") or "").strip()
    if not desc:
        return True
    label = str(node.get("label") or "").strip()
    if desc.lower() == label.lower():
        return True
    if _METADATA_RX.search(desc):
        return True
    if len(desc.split()) < min_desc_words:
        return True
    return False


def is_likely_stray_fragment(text: str, label: str) -> bool:
    """Conservative detector for clearly broken metadata/clause fragments stored as desc/alias.

    Does NOT drop aliases solely for lacking lexical overlap with `label`, because genuine
    synonyms (e.g. 'tasseography', 'face reading', 'health tech', 'CAM') often use different stems.
    """
    t = text.strip()
    if not t:
        return False
    words = t.split()
    if len(words) > 6:
        return False
    low = t.lower()
    if _name_key(t) == _name_key(label):
        return False
    if _METADATA_RX.search(t):
        return True
    last_w = _WORD_RX.findall(low)[-1] if _WORD_RX.findall(low) else ""
    if last_w in _CLAUSE_VERB_ENDINGS:
        return True
    return False


def select_pilot_fragments(
    graph: dict[str, Any],
    *,
    n: int = 50,
    min_desc_words: int = 6,
    merge_map: dict[str, str] = DEFAULT_MERGE_MAP,
) -> list[dict[str, Any]]:
    """Deterministic evenly-spaced selection of `n` canonical fragment `f.*` nodes sorted by id."""
    frags = sorted(
        (
            node
            for node in (graph.get("nodes") or [])
            if isinstance(node, dict)
            and str(node.get("id") or "") not in merge_map
            and is_fragment_description(node, min_desc_words=min_desc_words)
        ),
        key=lambda x: str(x["id"]),
    )
    if n <= 0 or not frags:
        return []
    if len(frags) <= n:
        return frags
    idxs = [round(i * (len(frags) - 1) / (n - 1)) for i in range(n)]
    # Guarantee exact length `n` with unique indices if rounding ever collides
    seen: set[int] = set()
    chosen: list[dict[str, Any]] = []
    for idx in idxs:
        while idx in seen and idx + 1 < len(frags):
            idx += 1
        seen.add(idx)
        chosen.append(frags[idx])
    return chosen


def build_context(graph: dict[str, Any]) -> dict[str, dict[str, list[str]]]:
    """Build parent labels and up to 6 sibling labels per node from graph edges only."""
    nodes_by_id = {str(n["id"]): n for n in (graph.get("nodes") or []) if isinstance(n, dict) and n.get("id")}
    parents_of: dict[str, list[str]] = defaultdict(list)
    children_of: dict[str, list[str]] = defaultdict(list)
    for e in graph.get("edges") or []:
        if e.get("rel") != "upstream":
            continue
        src = str(e.get("source") or "")
        dst = str(e.get("target") or "")
        if src in nodes_by_id and dst in nodes_by_id and src != dst:
            if dst not in parents_of[src]:
                parents_of[src].append(dst)
            if src not in children_of[dst]:
                children_of[dst].append(src)

    ctx: dict[str, dict[str, list[str]]] = {}
    for nid in nodes_by_id:
        pids = parents_of.get(nid, [])
        p_labels = list(dict.fromkeys(str(nodes_by_id[p].get("label") or p).strip() for p in pids))[:4]
        sib_ids: list[str] = []
        for p in pids:
            for c in sorted(children_of.get(p, [])):
                if c != nid and c not in sib_ids:
                    sib_ids.append(c)
                if len(sib_ids) >= 6:
                    break
            if len(sib_ids) >= 6:
                break
        s_labels = [str(nodes_by_id[s].get("label") or s).strip() for s in sib_ids]
        ctx[nid] = {"parents": p_labels, "siblings": s_labels}
    return ctx


def validate_definition(
    definition: str,
    *,
    label: str,
    drop_aliases: list[str] | None = None,
    min_words: int = 7,
    max_words: int = 40,
) -> tuple[bool, list[str]]:
    """Validate that a domain description is a clean single-line plain-English definition."""
    reasons: list[str] = []
    d = str(definition or "").strip()
    if not d:
        return False, ["empty"]
    if "\n" in d or "\r" in d:
        reasons.append("multiline")
    words = d.split()
    if len(words) < min_words:
        reasons.append(f"too_short({len(words)})")
    if len(words) > max_words:
        reasons.append(f"too_long({len(words)})")
    low = d.lower()
    for bp in _BOILERPLATE_PHRASES:
        if bp in low:
            reasons.append(f"boilerplate({bp})")
    if low.rstrip(".") == label.strip().lower().rstrip("."):
        reasons.append("equals_label")
    for frag in drop_aliases or []:
        f = frag.strip().lower()
        if f and len(f) >= 4 and f in low:
            reasons.append(f"dropped_fragment({frag})")
    return (not reasons), reasons


def _extract_json_object(raw: str) -> dict[str, Any] | None:
    text = _THINK_RX.sub("", raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S).strip()
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else None
    except Exception:
        pass
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


_SYSTEM_PROMPT = (
    "You write concise, plain-English dictionary definitions for life and work domains in a taxonomy. "
    "Use everyday words people actually use when describing their lives, studies, jobs, or experiences. "
    "Return strictly valid JSON with keys: definition (string), drop_aliases (array of strings), confidence (number 0.0-1.0).\n"
    "Rules:\n"
    "- `definition`: exactly ONE plain sentence (10-28 words) defining what the domain is and what a person does in it.\n"
    "- Do NOT use filler templates like 'is an activity, practice, or domain under ...' or 'Also known as: ...'.\n"
    "- Do NOT include stray parenthetical fragments, unrelated city names, timeframes, or raw transcript snippets.\n"
    "- `drop_aliases`: list any entries from `existing_aliases` (or `old_description` if it appears in aliases) that are NOT true synonyms "
    "of the domain—for example stray places ('santo domingo'), timeframes ('last decade'), unrelated nouns ('academic pressure'), "
    "or broken clause fragments ('laboratory report confirming'). Keep genuine synonyms.\n"
    "- `confidence`: 0.0-1.0 reflecting how clear and unambiguous the domain label and context are."
)


_WIKI_UA = "BenefutureLifeImage/1.0 (domain-hygiene; open-research)"


def fetch_wikipedia_summary(query: str, *, timeout_s: float = 5.0) -> dict[str, str] | None:
    """Fetch a concise Wikipedia REST lead summary as grounding context for unfamiliar fine domains.

    Polite and fail-soft: returns None on 404/network/disambiguation errors without raising.
    """
    import urllib.error
    import urllib.parse
    import urllib.request

    q = str(query or "").strip()
    if not q:
        return None

    def _get_json(url: str) -> dict[str, Any] | list[Any] | None:
        req = urllib.request.Request(url, headers={"User-Agent": _WIKI_UA, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                return json.loads(resp.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                time.sleep(2.0)
            return None
        except Exception:
            return None

    def _summary_for_title(title: str) -> dict[str, str] | None:
        slug = urllib.parse.quote(title.replace(" ", "_"), safe="")
        data = _get_json(f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}")
        if not isinstance(data, dict):
            return None
        if data.get("type") == "disambiguation":
            return None
        extract = str(data.get("extract") or "").strip()
        if not extract:
            return None
        url = str(((data.get("content_urls") or {}).get("desktop") or {}).get("page") or "")
        return {
            "title": str(data.get("title") or title).strip(),
            "extract": extract[:400],
            "url": url,
        }

    hit = _summary_for_title(q)
    if hit:
        return hit
    # One opensearch fallback when the exact label doesn't match a Wikipedia title.
    qs = urllib.parse.urlencode({"action": "opensearch", "search": q, "limit": "1", "namespace": "0", "format": "json"})
    os_data = _get_json(f"https://en.wikipedia.org/w/api.php?{qs}")
    if isinstance(os_data, list) and len(os_data) >= 2 and os_data[1]:
        first_title = str(os_data[1][0] or "").strip()
        if first_title and first_title.lower() != q.lower():
            return _summary_for_title(first_title)
    return None


def _format_user_prompt(
    node: dict[str, Any],
    ctx: dict[str, list[str]],
    retry_reason: str | None = None,
    web_context: dict[str, str] | None = None,
) -> str:
    label = str(node.get("label") or node["id"]).strip()
    old_desc = str(node.get("description") or "").strip()
    aliases = list(dict.fromkeys(_alias_text(a) for a in (node.get("aliases") or []) if _alias_text(a)))
    payload: dict[str, Any] = {
        "id": node["id"],
        "label": label,
        "parents": ctx.get("parents") or [],
        "siblings": ctx.get("siblings") or [],
        "old_description": old_desc,
        "existing_aliases": aliases,
    }
    if web_context and web_context.get("extract"):
        payload["web_reference"] = {
            "title": web_context.get("title") or label,
            "extract": str(web_context["extract"])[:320],
        }
    msg = "Define this domain from its label, parents, siblings, and aliases:\n" + json.dumps(payload, ensure_ascii=False)
    if retry_reason:
        msg += f"\n\nYour previous draft failed validation ({retry_reason}). Write one clean 10-28 word definitional sentence with no boilerplate or stray fragments."
    elif web_context and web_context.get("extract"):
        msg += "\n\nUse `web_reference` to ground the definition in plain English without copying jargon verbatim."
    return msg


def _apply_mlx_prompt(model: Any, tokenizer: Any, system: str, user: str, max_tokens: int = 220) -> str:
    from mlx_lm import generate

    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
    if hasattr(tokenizer, "apply_chat_template"):
        try:
            prompt = tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=False,
            )
        except TypeError:
            prompt = tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
            )
    else:
        prompt = f"{system}\n\n{user}\n"
    return generate(model, tokenizer, prompt=prompt, max_tokens=max_tokens, verbose=False)


def generate_definitions_mlx(
    nodes: list[dict[str, Any]],
    context: dict[str, dict[str, list[str]]],
    *,
    model_id: str = DEFAULT_MODEL,
    out_path: Path,
    resume: bool = True,
    web_fallback: bool = True,
    web_conf_threshold: float = 0.80,
) -> list[dict[str, Any]]:
    """Generate definitional descriptions for `nodes` using local MLX model; resumable JSONL with 60s heartbeats."""
    from mlx_lm import load

    done_by_id: dict[str, dict[str, Any]] = {}
    if resume and out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("id") and row.get("valid"):
                done_by_id[str(row["id"])] = row

    pending = [n for n in nodes if str(n["id"]) not in done_by_id]
    if not pending:
        return [done_by_id[str(n["id"])] for n in nodes if str(n["id"]) in done_by_id]

    t0 = time.time()
    print(f"[LOAD] Loading {model_id} for {len(pending)} domain definitions ({len(done_by_id)} cached)...", flush=True)
    model, tokenizer = load(model_id)
    print(f"[LOAD] Ready in {time.time() - t0:.1f}s", flush=True)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    t_gen = time.time()
    t_hb = t_gen
    results: list[dict[str, Any]] = list(done_by_id.values())

    mode = "a" if (resume and out_path.exists() and done_by_id) else "w"
    with out_path.open(mode, encoding="utf-8") as fh:
        for idx, node in enumerate(pending, 1):
            nid = str(node["id"])
            label = str(node.get("label") or nid).strip()
            old_desc = str(node.get("description") or "").strip()
            aliases = list(dict.fromkeys(_alias_text(a) for a in (node.get("aliases") or []) if _alias_text(a)))
            ctx = context.get(nid) or {"parents": [], "siblings": []}

            auto_drops = [a for a in aliases if is_likely_stray_fragment(a, label)]
            if old_desc and is_likely_stray_fragment(old_desc, label):
                if old_desc not in auto_drops:
                    auto_drops.append(old_desc)

            retry_reason: str | None = None
            web_context: dict[str, str] | None = None
            web_attempted = False
            best_def = ""
            best_drops: list[str] = list(auto_drops)
            best_conf = 0.0
            valid = False
            reasons: list[str] = []

            for _attempt in range(2):
                raw = _apply_mlx_prompt(
                    model,
                    tokenizer,
                    _SYSTEM_PROMPT,
                    _format_user_prompt(node, ctx, retry_reason, web_context=web_context),
                )
                parsed = _extract_json_object(raw)
                if not parsed:
                    retry_reason = "invalid_json"
                    reasons = ["invalid_json"]
                    if web_fallback and not web_attempted:
                        web_attempted = True
                        web_context = fetch_wikipedia_summary(label)
                    continue
                cand_def = re.sub(r"\s+", " ", str(parsed.get("definition") or "")).strip()
                llm_drops = [str(x).strip() for x in (parsed.get("drop_aliases") or []) if str(x).strip()]
                merged_drops = list(dict.fromkeys(auto_drops + llm_drops))
                # Only keep drop_aliases that actually appear in existing aliases (case-insensitive)
                alias_low_map = {_name_key(a): a for a in aliases}
                drop_for_check = merged_drops
                clean_drops = [alias_low_map[_name_key(d)] for d in merged_drops if _name_key(d) in alias_low_map]
                try:
                    conf = max(0.0, min(1.0, float(parsed.get("confidence", 0.75))))
                except Exception:
                    conf = 0.75
                ok, reasons = validate_definition(cand_def, label=label, drop_aliases=drop_for_check)
                if (not valid) or ok or (conf >= best_conf):
                    best_def = cand_def
                    best_drops = clean_drops
                    best_conf = round(conf, 3)
                if ok and (conf >= web_conf_threshold or not web_fallback or web_attempted):
                    valid = True
                    break
                if ok:
                    valid = True
                if web_fallback and not web_attempted:
                    web_attempted = True
                    web_context = fetch_wikipedia_summary(label)
                    if not web_context and ok:
                        break
                retry_reason = None if ok else ", ".join(reasons)

            drop_low = {_name_key(d) for d in best_drops}
            clean_aliases = [a for a in aliases if _name_key(a) not in drop_low]
            rec = {
                "id": nid,
                "label": label,
                "parents": ctx.get("parents") or [],
                "siblings": ctx.get("siblings") or [],
                "old_description": old_desc,
                "definition": best_def,
                "old_aliases": aliases,
                "drop_aliases": best_drops,
                "clean_aliases": clean_aliases,
                "confidence": best_conf,
                "web_assisted": bool(web_context),
                "web_source_url": (web_context.get("url") if web_context else None),
                "valid": valid,
                "validation_issues": [] if valid else reasons,
                "model": model_id,
            }
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            done_by_id[nid] = rec
            results.append(rec)

            now = time.time()
            if (now - t_hb) >= 60.0 or idx == len(pending):
                elapsed = now - t_gen
                rate = idx / max(elapsed, 1e-6)
                eta = (len(pending) - idx) / max(rate, 1e-6)
                print(
                    f"[PROGRESS] definitions: {idx}/{len(pending)} ({100.0 * idx / len(pending):.1f}%) "
                    f"elapsed={elapsed:.0f}s eta={eta:.0f}s valid={sum(1 for r in results if r.get('valid'))}/{len(results)}",
                    flush=True,
                )
                t_hb = now

    return [done_by_id[str(n["id"])] for n in nodes if str(n["id"]) in done_by_id]


_PERSON_FIX_SYSTEM_PROMPT = (
    "You convert person-noun, occupation-noun, or status-noun domain labels into proper FIELD, PRACTICE, WORK, or PHENOMENON domains "
    "for a life-activity taxonomy. People's roles (affected person, practitioner, researcher, contributor) are stored separately "
    "as agency/relation, NOT inside the domain name.\n"
    "Return strictly valid JSON with keys: new_label (string), definition (string), confidence (number 0.0-1.0).\n"
    "Examples:\n"
    '- "abandoned child" -> {"new_label": "Child abandonment", "definition": "Leaving a child without care or support by parents or guardians, including child welfare response and study.", "confidence": 0.96}\n'
    '- "adopted child" -> {"new_label": "Child adoption", "definition": "Legal and social process of permanently placing a child with adoptive parents, including family adjustment and welfare support.", "confidence": 0.96}\n'
    '- "Abused teenagers" -> {"new_label": "Adolescent abuse", "definition": "Physical, emotional, or sexual mistreatment of teenagers, along with prevention, support, and protection efforts.", "confidence": 0.95}\n'
    '- "Business services and administration managers" -> {"new_label": "Business services and administration management", "definition": "Planning, directing, and coordinating administrative, financial, and operational functions within organizations.", "confidence": 0.95}\n'
    '- "Assemblers" -> {"new_label": "Product assembly", "definition": "Putting together prefabricated parts and components into finished goods according to standardized procedures.", "confidence": 0.94}\n'
    '- "Librarians, archivists and curators" -> {"new_label": "Library, archive, and museum curation", "definition": "Developing, organizing, preserving, and providing access to collections in libraries, archives, and museums.", "confidence": 0.95}\n'
    '- "Shop salespersons" -> {"new_label": "Retail shop sales", "definition": "Selling goods and services directly to customers in retail stores, including assisting buyers and handling transactions.", "confidence": 0.95}\n'
    '- "autobiographer" -> {"new_label": "Autobiographical writing", "definition": "Writing and publishing accounts of one\'s own life, experiences, and personal history.", "confidence": 0.95}\n'
    '- "refugee" -> {"new_label": "Refugee displacement and asylum", "definition": "Forced displacement across borders due to conflict or persecution, along with asylum seeking and humanitarian protection.", "confidence": 0.93}\n'
    '- "single parent" -> {"new_label": "Single parenting", "definition": "Raising and caring for children as the sole primary parent or guardian in a household.", "confidence": 0.96}\n'
    "Rules:\n"
    "- `new_label`: concise noun phrase naming the field, work, practice, or phenomenon. NEVER end in a person, worker, manager, professional, technician, assistant, officer, operator, clerk, secretary, or plural group of people.\n"
    "- `definition`: exactly ONE plain-English sentence (10-28 words) defining the field/practice/phenomenon itself. "
    "NEVER start with 'A person who', 'A child who', 'Workers who', or '<Role> plan/perform/sell...'."
)


def _format_person_fix_prompt(node: dict[str, Any], ctx: dict[str, list[str]], retry_reason: str | None = None) -> str:
    payload = {
        "id": node["id"],
        "old_label": str(node.get("label") or node["id"]).strip(),
        "old_description": str(node.get("description") or "").strip(),
        "parents": ctx.get("parents") or [],
        "siblings": ctx.get("siblings") or [],
    }
    msg = "Convert this domain from a person/role noun into a field, practice, or phenomenon:\n" + json.dumps(payload, ensure_ascii=False)
    if retry_reason:
        msg += (
            f"\n\nYour previous draft failed validation ({retry_reason}). "
            "Rewrite `new_label` so it does NOT end in a person/worker/role noun, and write ONE 10-28 word sentence defining the FIELD/PRACTICE/PHENOMENON itself."
        )
    return msg


def generate_person_noun_fixes_mlx(
    nodes: list[dict[str, Any]],
    context: dict[str, dict[str, list[str]]],
    *,
    model_id: str = DEFAULT_MODEL,
    out_path: Path,
    resume: bool = True,
) -> list[dict[str, Any]]:
    """Rewrite person-noun domains into field/practice/phenomenon labels & definitions using local MLX model."""
    from mlx_lm import load

    done_by_id: dict[str, dict[str, Any]] = {}
    if resume and out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            nid = str(row.get("id") or "")
            if nid and row.get("valid"):
                ok_cached, _ = validate_field_rewrite(str(row.get("new_label") or ""), str(row.get("definition") or ""))
                if ok_cached:
                    done_by_id[nid] = row

    pending = [n for n in nodes if str(n["id"]) not in done_by_id]
    if not pending:
        ordered = [done_by_id[str(n["id"])] for n in nodes if str(n["id"]) in done_by_id]
        out_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in ordered) + "\n", encoding="utf-8")
        return ordered

    t0 = time.time()
    print(f"[LOAD] Loading {model_id} for {len(pending)} person-noun domain rewrites ({len(done_by_id)} cached)...", flush=True)
    model, tokenizer = load(model_id)
    print(f"[LOAD] Ready in {time.time() - t0:.1f}s", flush=True)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    t_gen = time.time()
    t_hb = t_gen
    results: list[dict[str, Any]] = list(done_by_id.values())

    # Rewrite file starting with valid cached rows so there are never duplicate IDs
    with out_path.open("w", encoding="utf-8") as fh:
        for r in done_by_id.values():
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        fh.flush()
        for idx, node in enumerate(pending, 1):
            nid = str(node["id"])
            old_label = str(node.get("label") or nid).strip()
            old_desc = str(node.get("description") or "").strip()
            ctx = context.get(nid) or {"parents": [], "siblings": []}

            retry_reason: str | None = None
            best_label = ""
            best_def = ""
            best_conf = 0.0
            valid = False
            reasons: list[str] = []

            for _attempt in range(3):
                raw = _apply_mlx_prompt(model, tokenizer, _PERSON_FIX_SYSTEM_PROMPT, _format_person_fix_prompt(node, ctx, retry_reason), max_tokens=220)
                parsed = _extract_json_object(raw)
                if not parsed:
                    retry_reason = "invalid_json"
                    reasons = ["invalid_json"]
                    continue
                cand_label = re.sub(r"\s+", " ", str(parsed.get("new_label") or "")).strip().rstrip(".")
                cand_def = re.sub(r"\s+", " ", str(parsed.get("definition") or "")).strip()
                try:
                    conf = max(0.0, min(1.0, float(parsed.get("confidence", 0.8))))
                except Exception:
                    conf = 0.8
                ok, reasons = validate_field_rewrite(cand_label, cand_def)
                best_label = cand_label or old_label
                best_def = cand_def
                best_conf = round(conf, 3)
                if ok:
                    valid = True
                    break
                retry_reason = ", ".join(reasons)

            rec = {
                "id": nid,
                "old_label": old_label,
                "old_description": old_desc,
                "is_person_noun": True,
                "new_label": best_label,
                "definition": best_def,
                "parents": ctx.get("parents") or [],
                "confidence": best_conf,
                "valid": valid,
                "validation_issues": [] if valid else reasons,
                "model": model_id,
            }
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            done_by_id[nid] = rec
            results.append(rec)

            now = time.time()
            if (now - t_hb) >= 60.0 or idx == len(pending):
                elapsed = now - t_gen
                rate = idx / max(elapsed, 1e-6)
                eta = (len(pending) - idx) / max(rate, 1e-6)
                print(
                    f"[PROGRESS] person-noun rewrites: {idx}/{len(pending)} ({100.0 * idx / len(pending):.1f}%) "
                    f"elapsed={elapsed:.0f}s eta={eta:.0f}s valid={sum(1 for r in results if r.get('valid'))}/{len(results)}",
                    flush=True,
                )
                t_hb = now

    ordered = [done_by_id[str(n["id"])] for n in nodes if str(n["id"]) in done_by_id]
    out_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in ordered) + "\n", encoding="utf-8")
    return ordered


_NON_FIELD_FIX_SYSTEM_PROMPT = (
    "You convert non-field domain entries (awards, objects, software, documents, organizations, residual 'other' buckets, or meta-notes) "
    "into proper FIELD, PRACTICE, or PHENOMENON domains for a life-activity taxonomy, and recommend whether to 'reframe' them in place "
    "or 'merge_to_parent'.\n"
    "Return strictly valid JSON with keys: recommended_action ('reframe' or 'merge_to_parent'), new_label (string), definition (string), confidence (number 0.0-1.0).\n"
    "Examples:\n"
    '- "blog" (object_or_artifact) -> {"recommended_action": "reframe", "new_label": "Blogging", "definition": "Writing, publishing, and maintaining informational or personal posts on a website for public readers.", "confidence": 0.96}\n'
    '- "CAPTCHA (Challenge-response test)" (object_or_artifact) -> {"recommended_action": "reframe", "new_label": "Bot detection and human verification", "definition": "Testing online users with automated challenges to prevent spam, abuse, and automated attacks on web services.", "confidence": 0.94}\n'
    '- "J-1 visa" (object_or_artifact) -> {"recommended_action": "reframe", "new_label": "Exchange visitor visa sponsorship", "definition": "Administering or using non-immigrant visas for academic, cultural, and professional exchange programs.", "confidence": 0.93}\n'
    '- "labor union" (organization_or_group) -> {"recommended_action": "reframe", "new_label": "Labor union organizing", "definition": "Collective representation, bargaining, and advocacy by workers to improve pay, safety, and workplace conditions.", "confidence": 0.95}\n'
    '- "science award" (award_class) -> {"recommended_action": "merge_to_parent", "new_label": "Scientific honors and recognition", "definition": "Formal awards, prizes, and honors recognizing significant achievements and contributions in scientific research.", "confidence": 0.92}\n'
    '- "podcast listening as media consumption" (meta_note) -> {"recommended_action": "reframe", "new_label": "Podcast listening and audio media consumption", "definition": "Listening to recorded audio shows and spoken-word series for learning, news, or entertainment.", "confidence": 0.95}\n'
    "Rules:\n"
    "- Use 'merge_to_parent' for narrow award/medal/decoration classes and catch-all 'other' residual buckets; use 'reframe' for genuine practices/phenomena.\n"
    "- `new_label`: concise noun phrase naming the field, practice, or phenomenon (never a person noun, artifact, or residual 'other' bucket).\n"
    "- `definition`: ONE plain-English sentence (10-28 words) defining the field/practice/phenomenon itself."
)


def _format_non_field_fix_prompt(node: dict[str, Any], category: str, ctx: dict[str, list[str]], retry_reason: str | None = None) -> str:
    payload = {
        "id": node["id"],
        "category": category,
        "old_label": str(node.get("label") or node["id"]).strip(),
        "old_description": str(node.get("description") or "").strip(),
        "parents": ctx.get("parents") or [],
        "siblings": ctx.get("siblings") or [],
    }
    msg = "Reframe this non-field domain into a proper field, practice, or phenomenon:\n" + json.dumps(payload, ensure_ascii=False)
    if retry_reason:
        msg += (
            f"\n\nYour previous draft failed validation ({retry_reason}). "
            "Provide a clean field/practice/phenomenon `new_label` and ONE 10-28 word sentence defining the field itself."
        )
    return msg


def generate_non_field_fixes_mlx(
    items: list[tuple[dict[str, Any], str]],
    context: dict[str, dict[str, list[str]]],
    parent_ids_by_id: dict[str, list[str]],
    *,
    model_id: str = DEFAULT_MODEL,
    out_path: Path,
    resume: bool = True,
) -> list[dict[str, Any]]:
    """Reframe non-field fine domains using local MLX model; resumable JSONL with 60s heartbeats."""
    from mlx_lm import load

    done_by_id: dict[str, dict[str, Any]] = {}
    if resume and out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("id") and row.get("valid"):
                done_by_id[str(row["id"])] = row

    pending = [(n, cat) for n, cat in items if str(n["id"]) not in done_by_id]
    if not pending:
        ordered = [done_by_id[str(n["id"])] for n, _ in items if str(n["id"]) in done_by_id]
        out_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in ordered) + "\n", encoding="utf-8")
        return ordered

    t0 = time.time()
    print(f"[LOAD] Loading {model_id} for {len(pending)} non-field domain fixes ({len(done_by_id)} cached)...", flush=True)
    model, tokenizer = load(model_id)
    print(f"[LOAD] Ready in {time.time() - t0:.1f}s", flush=True)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    t_gen = time.time()
    t_hb = t_gen
    results: list[dict[str, Any]] = list(done_by_id.values())

    with out_path.open("w", encoding="utf-8") as fh:
        for r in done_by_id.values():
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        fh.flush()
        for idx, (node, cat) in enumerate(pending, 1):
            nid = str(node["id"])
            old_label = str(node.get("label") or nid).strip()
            old_desc = str(node.get("description") or "").strip()
            ctx = context.get(nid) or {"parents": [], "siblings": []}
            pids = parent_ids_by_id.get(nid) or []

            retry_reason: str | None = None
            best_action = "merge_to_parent" if cat in ("award_class", "catchall_other") else "reframe"
            best_label = ""
            best_def = ""
            best_conf = 0.0
            valid = False
            reasons: list[str] = []

            for _attempt in range(3):
                raw = _apply_mlx_prompt(model, tokenizer, _NON_FIELD_FIX_SYSTEM_PROMPT, _format_non_field_fix_prompt(node, cat, ctx, retry_reason), max_tokens=220)
                parsed = _extract_json_object(raw)
                if not parsed:
                    retry_reason = "invalid_json"
                    reasons = ["invalid_json"]
                    continue
                act = str(parsed.get("recommended_action") or "").strip().lower()
                if act not in ("reframe", "merge_to_parent"):
                    act = "merge_to_parent" if cat in ("award_class", "catchall_other") else "reframe"
                cand_label = re.sub(r"\s+", " ", str(parsed.get("new_label") or "")).strip().rstrip(".")
                cand_def = re.sub(r"\s+", " ", str(parsed.get("definition") or "")).strip()
                try:
                    conf = max(0.0, min(1.0, float(parsed.get("confidence", 0.8))))
                except Exception:
                    conf = 0.8
                ok, reasons = validate_field_rewrite(cand_label, cand_def)
                best_action = act
                best_label = cand_label or old_label
                best_def = cand_def
                best_conf = round(conf, 3)
                if ok:
                    valid = True
                    break
                retry_reason = ", ".join(reasons)

            rec: dict[str, Any] = {
                "id": nid,
                "category": cat,
                "old_label": old_label,
                "old_description": old_desc,
                "recommended_action": best_action,
                "merge_target": (pids[0] if (best_action == "merge_to_parent" and pids) else None),
                "new_label": best_label,
                "definition": best_def,
                "parents": ctx.get("parents") or [],
                "confidence": best_conf,
                "web_assisted": bool(web_context),
                "web_source_url": (web_context.get("url") if web_context else None),
                "valid": valid,
                "validation_issues": [] if valid else reasons,
                "model": model_id,
            }
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            done_by_id[nid] = rec
            results.append(rec)

            now = time.time()
            if (now - t_hb) >= 60.0 or idx == len(pending):
                elapsed = now - t_gen
                rate = idx / max(elapsed, 1e-6)
                eta = (len(pending) - idx) / max(rate, 1e-6)
                print(
                    f"[PROGRESS] non-field fixes: {idx}/{len(pending)} ({100.0 * idx / len(pending):.1f}%) "
                    f"elapsed={elapsed:.0f}s eta={eta:.0f}s valid={sum(1 for r in results if r.get('valid'))}/{len(results)}",
                    flush=True,
                )
                t_hb = now

    ordered = [done_by_id[str(n["id"])] for n, _ in items if str(n["id"]) in done_by_id]
    out_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in ordered) + "\n", encoding="utf-8")
    return ordered


def load_overrides_jsonl(path: Path) -> dict[str, dict[str, Any]]:
    """Load validated definition / label / merge_to_parent overrides keyed by domain id."""
    overrides: dict[str, dict[str, Any]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        nid = str(row.get("id") or "").strip()
        if not nid:
            continue
        if row.get("valid", True) and (
            row.get("definition")
            or row.get("new_label")
            or row.get("replace_parents")
            or row.get("recommended_action") in ("merge_to_parent", "remove")
        ):
            entry: dict[str, Any] = {
                "definition": str(row.get("definition") or "").strip(),
                "drop_aliases": list(row.get("drop_aliases") or []),
                "confidence": row.get("confidence"),
            }
            if row.get("new_label"):
                entry["new_label"] = str(row["new_label"]).strip()
            if row.get("replace_parents"):
                entry["replace_parents"] = [str(p).strip() for p in row["replace_parents"] if str(p).strip()]
            if row.get("recommended_action"):
                entry["recommended_action"] = str(row["recommended_action"]).strip()
            if row.get("merge_target"):
                entry["merge_target"] = str(row["merge_target"]).strip()
            if row.get("parent_weights"):
                entry["parent_weights"] = [float(w) for w in row["parent_weights"]]
            if row.get("patch"):
                entry["patch"] = True
            overrides[nid] = entry
    return overrides


def load_override_files(paths: list[Path] | tuple[Path, ...]) -> dict[str, dict[str, Any]]:
    """Load override files in order; a later row for the same id replaces the earlier one.

    A row marked `patch` only sets the fields it carries, so parents can be decided apart from wording.
    """
    overrides: dict[str, dict[str, Any]] = {}
    for p in paths:
        if not (p and p.exists()):
            continue
        for nid, entry in load_overrides_jsonl(p).items():
            if entry.get("patch") and nid in overrides:
                prev = overrides[nid]
                drops = list(prev.get("drop_aliases") or []) + list(entry.get("drop_aliases") or [])
                entry = {**prev, **{k: v for k, v in entry.items() if v not in (None, "", [])}, "drop_aliases": drops}
            overrides[nid] = entry
    return overrides


def _renormalize_upstream_weights(edges: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ensure each source node's `upstream` edge weights sum to exactly 1.0."""
    by_src: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for e in edges:
        if e.get("rel") == "upstream":
            by_src[str(e["source"])].append(e)
    for src, elist in by_src.items():
        if not elist:
            continue
        raw_ws = [max(0.0, float(e.get("weight", 1.0))) for e in elist]
        total = sum(raw_ws)
        if total <= 0.0:
            raw_ws = [1.0] * len(elist)
            total = float(len(elist))
        scaled = [round(w / total, 6) for w in raw_ws]
        # Adjust residual on the largest-weight edge so sum is exact 1.0
        residual = round(1.0 - sum(scaled), 6)
        if residual != 0.0:
            max_idx = max(range(len(scaled)), key=lambda i: scaled[i])
            scaled[max_idx] = round(scaled[max_idx] + residual, 6)
        for e, w in zip(elist, scaled):
            e["weight"] = w
    return edges


def apply_promoted_domains(
    clean_graph: dict[str, Any],
    promoted_path: Path | None = DEFAULT_PROMOTED_DOMAINS,
) -> dict[str, int]:
    """Append validated `f.*` domains from `domain_proposals_promoted.jsonl` with upstream edges."""
    if promoted_path is None or not Path(promoted_path).exists():
        return {"promoted_added": 0, "promoted_edges_added": 0}
    nodes = list(clean_graph.get("nodes") or [])
    edges = list(clean_graph.get("edges") or [])
    by_id = {str(n["id"]): n for n in nodes if isinstance(n, dict) and n.get("id")}
    seen_edges = {
        (str(e.get("source") or ""), str(e.get("target") or ""), str(e.get("rel") or "upstream"))
        for e in edges
    }
    added = 0
    edges_added = 0
    for line in Path(promoted_path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row.get("valid") is False:
            continue
        nid = str(row.get("id") or "").strip()
        if not nid.startswith("f.") or nid in by_id:
            continue
        label = str(row.get("label") or "").strip()
        desc = str(row.get("description") or "").strip()
        parents = [str(p).strip() for p in (row.get("parents") or []) if str(p).strip() in by_id and str(p).strip() != nid]
        if len(parents) != len(row.get("parents") or []) or not (label and desc and parents):
            print(f"[DEGRADED] promoted domain {nid}: missing label, definition or parent in the map; "
                  f"{'kept under ' + str(parents) if label and desc and parents else 'left out'}", flush=True)
        if not label or not desc or not parents:
            continue
        aliases = [str(a).strip() for a in (row.get("aliases") or []) if str(a).strip() and _name_key(str(a)) != _name_key(label)]
        node = {
            "id": nid,
            "label": label,
            "level": "fine",
            "description": desc,
            "aliases": aliases,
            "source": "li146_promoted",
            "status": "promoted",
            **({"confidence": row["confidence"]} if "confidence" in row else {}),
        }
        nodes.append(node)
        by_id[nid] = node
        added += 1
        w = round(1.0 / len(parents), 4)
        for p in parents:
            key = (nid, p, "upstream")
            if key not in seen_edges:
                edges.append({"source": nid, "target": p, "rel": "upstream", "weight": w})
                seen_edges.add(key)
                edges_added += 1
    clean_graph["nodes"] = sorted(nodes, key=lambda x: str(x.get("id") or ""))
    clean_graph["edges"] = _renormalize_upstream_weights(edges)
    return {"promoted_added": added, "promoted_edges_added": edges_added}


def hygienize_graph(
    graph: dict[str, Any],
    *,
    merge_map: dict[str, str] = DEFAULT_MERGE_MAP,
    overrides: dict[str, dict[str, Any]] | None = None,
    promoted_path: Path | None = None,
) -> tuple[dict[str, Any], dict[str, str], dict[str, int]]:
    """Merge duplicate & merge_to_parent nodes as aliases, redirect edges, renormalize weights, and apply overrides."""
    raw_nodes = graph.get("nodes") or []
    raw_edges = graph.get("edges") or []
    present_ids = {str(n["id"]) for n in raw_nodes if isinstance(n, dict) and n.get("id")}

    active_map: dict[str, str] = {
        old: new for old, new in merge_map.items() if old in present_ids and new in present_ids and old != new
    }
    # Fold any merge_to_parent recommendations from overrides into active_map.
    for nid, ov in (overrides or {}).items():
        if ov.get("recommended_action") == "merge_to_parent":
            tgt = str(ov.get("merge_target") or "").strip()
            if nid in present_ids and tgt in present_ids and nid != tgt and nid not in active_map:
                active_map[nid] = tgt

    removed = {nid for nid, ov in (overrides or {}).items() if ov.get("recommended_action") == "remove"}

    # Resolve transitive chains safely (guarded against cycles).
    for old in list(active_map):
        seen = {old}
        cur = active_map[old]
        while cur in active_map and active_map[cur] not in seen:
            seen.add(cur)
            cur = active_map[cur]
        if cur != old and cur in present_ids:
            active_map[old] = cur

    by_id: dict[str, dict[str, Any]] = {}
    for n in raw_nodes:
        nid = str(n["id"])
        if nid in active_map or nid in removed:
            continue
        by_id[nid] = {
            **n,
            "aliases": list(n.get("aliases") or []),
            "description": str(n.get("description") or "").strip(),
        }

    # Fold merged nodes' labels, aliases, and richer descriptions (only for non-parent merges) into canonical targets.
    for n in raw_nodes:
        old_id = str(n["id"])
        if old_id not in active_map:
            continue
        tgt_id = active_map[old_id]
        if tgt_id not in by_id:
            continue
        tgt = by_id[tgt_id]
        existing_lower = {_name_key(_alias_text(a)) for a in tgt["aliases"] if _alias_text(a)}
        existing_lower.add(_name_key(tgt.get("label") or ""))
        cand_aliases = [str(n.get("label") or "").strip()] + [_alias_text(a) for a in (n.get("aliases") or [])]
        for al in cand_aliases:
            if al and _name_key(al) not in existing_lower:
                tgt["aliases"].append(al)
                existing_lower.add(_name_key(al))
        # Don't overwrite a coarse/sector parent's description with a child's stub description.
        is_parent_merge = str(tgt_id).startswith(("c.", "s.")) and str(old_id).startswith("f.")
        old_desc = str(n.get("description") or "").strip()
        if not is_parent_merge and len(old_desc) > len(tgt["description"]):
            tgt["description"] = old_desc

    # Redirect, deduplicate, and remove self-loops from edges.
    seen_edges: set[tuple[str, str, str]] = set()
    clean_edges: list[dict[str, Any]] = []
    for e in raw_edges:
        src = active_map.get(str(e.get("source") or ""), str(e.get("source") or ""))
        dst = active_map.get(str(e.get("target") or ""), str(e.get("target") or ""))
        rel = str(e.get("rel") or "upstream")
        if not src or not dst or src == dst or src not in by_id or dst not in by_id:
            continue
        key = (src, dst, rel)
        if key in seen_edges:
            continue
        seen_edges.add(key)
        clean_edges.append({**e, "source": src, "target": dst, "rel": rel})

    clean_edges = _renormalize_upstream_weights(clean_edges)

    # Apply explicit LLM-authored definitional overrides, rename person-noun labels, and scrub stray aliases.
    defs_applied = 0
    labels_renamed = 0
    aliases_dropped = 0
    for nid, ov in (overrides or {}).items():
        if nid in active_map:
            # Node was merged into its canonical target/parent — do not overwrite target's label/description.
            continue
        if nid not in by_id:
            continue
        node = by_id[nid]
        new_label = str(ov.get("new_label") or "").strip()
        old_label = str(node.get("label") or "").strip()
        if new_label and _name_key(new_label) != _name_key(old_label):
            existing_low = {_name_key(_alias_text(a)) for a in node["aliases"] if _alias_text(a)}
            # Do not leak renamed survey-jargon labels into aliases.
            is_survey_jargon_old_label = bool(
                re.search(
                    r"\b(?:nonhh|hh)\b|\(as a (?:primary|secondary) activity\)|\(by self\)|\(not done by self\)"
                    r"|\(other than sports\)|\(except [^)]+\)|\bMaint\.\s*&",
                    old_label,
                    re.I,
                )
            )
            if old_label and not is_survey_jargon_old_label and _name_key(old_label) not in existing_low:
                node["aliases"].append(old_label)
            node["label"] = new_label
            labels_renamed += 1
        new_def = str(ov.get("definition") or "").strip()
        if new_def:
            node["description"] = new_def
            defs_applied += 1
        drop_low = {_name_key(d) for d in (ov.get("drop_aliases") or []) if str(d).strip()}
        if drop_low:
            kept = []
            for a in node["aliases"]:
                if _name_key(_alias_text(a)) in drop_low:
                    aliases_dropped += 1
                else:
                    kept.append(a)
            node["aliases"] = kept
        rep_parents = [p for p in (ov.get("replace_parents") or []) if p in by_id and p != nid]
        if rep_parents:
            clean_edges = [e for e in clean_edges if not (e.get("rel") == "upstream" and e.get("source") == nid)]
            given = ov.get("parent_weights") or []
            weights = given if len(given) == len(ov.get("replace_parents") or []) == len(rep_parents) else [1.0 / len(rep_parents)] * len(rep_parents)
            for p, w in zip(rep_parents, weights):
                clean_edges.append({"source": nid, "target": p, "rel": "upstream", "weight": w})

    # Re-normalize upstream weights after any replace_parents edits.
    clean_edges = _renormalize_upstream_weights(clean_edges)

    # Automatically strip case-only self-duplicate aliases (alias.lower() == label.lower()).
    for node in by_id.values():
        lbl_low = _name_key(node.get("label") or "")
        if not lbl_low:
            continue
        kept_a = []
        for a in node.get("aliases") or []:
            if _name_key(_alias_text(a)) == lbl_low:
                aliases_dropped += 1
            else:
                kept_a.append(a)
        node["aliases"] = kept_a

    # Clean any truncated ISCO occupation descriptions deterministically.
    for node in by_id.values():
        if str(node.get("id") or "").startswith("f."):
            node["description"] = clean_cutoff_isco_desc(str(node.get("description") or ""))

    clean_nodes = [by_id[k] for k in sorted(by_id)]
    clean_graph = {
        **graph,
        "nodes": clean_nodes,
        "edges": clean_edges,
    }
    prom_stats = apply_promoted_domains(clean_graph, promoted_path)
    stats = {
        "nodes_before": len(raw_nodes),
        "nodes_after": len(clean_graph["nodes"]),
        "merged_nodes": len(active_map),
        "edges_before": len(raw_edges),
        "edges_after": len(clean_graph["edges"]),
        "definitions_applied": defs_applied,
        "labels_renamed": labels_renamed,
        "aliases_dropped": aliases_dropped,
        **prom_stats,
    }
    return clean_graph, active_map, stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--graph", type=Path, default=DEFAULT_GRAPH_PATH)
    ap.add_argument("--out-graph", type=Path, default=DEFAULT_OUT_GRAPH)
    ap.add_argument("--out-map", type=Path, default=DEFAULT_OUT_MAP)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--promoted", type=Path, default=DEFAULT_PROMOTED_DOMAINS, help="Promoted domains (JSONL) added to the map")
    ap.add_argument("--pilot-50", action="store_true", help="Generate 50 definitional descriptions chosen evenly across sorted fragments")
    ap.add_argument("--out-pilot", type=Path, default=DEFAULT_OUT_PILOT)
    ap.add_argument("--fix-person-nouns", action="store_true", help="Rewrite person-noun fine domains into field/practice/phenomenon labels & definitions")
    ap.add_argument("--out-person-fixes", type=Path, default=DEFAULT_OUT_PERSON_FIXES)
    ap.add_argument("--fix-non-fields", action="store_true", help="Reframe non-field fine domains (awards, objects, orgs, catch-alls, meta-notes)")
    ap.add_argument("--out-non-field-fixes", type=Path, default=DEFAULT_OUT_NON_FIELD_FIXES)
    ap.add_argument("--fill-short-descs", action="store_true", help="Generate definitions for empty/short fine domains")
    ap.add_argument("--max-words", type=int, default=0, help="Target fine nodes with description word count <= max-words (0 = empty only)")
    ap.add_argument("--out-short-descs", type=Path, default=DEFAULT_OUT_SHORT_DESCS)
    ap.add_argument("--fix-lint-faults", action="store_true", help="Rewrite all nodes flagged by tools/li146_graph_lint.py using local MLX model")
    ap.add_argument("--out-lint-fixes", type=Path, default=DEFAULT_OUT_LINT_FIXES)
    ap.add_argument("--lint-limit", type=int, default=None, help="Optional cap for --fix-lint-faults")
    ap.add_argument("--propose-parents-and-aliases", action="store_true", help="Generate parent & shared-alias proposals JSON using cached Granite embeddings")
    ap.add_argument("--out-proposals", type=Path, default=DEFAULT_OUT_PROPOSALS)
    ap.add_argument("--overrides", type=Path, action="append", default=[], help="JSONL file(s) of validated definition/label overrides to apply (defaults to DEFAULT_OVERRIDE_FILES when omitted)")
    ap.add_argument("--no-resume", action="store_true")
    ap.add_argument("--no-web-fallback", action="store_true", help="Disable Wikipedia lead-summary fallback on low-confidence/invalid drafts")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args(argv)

    graph = json.loads(args.graph.read_text(encoding="utf-8"))

    if args.pilot_50:
        frags = select_pilot_fragments(graph, n=50)
        ctx = build_context(graph)
        rows = generate_definitions_mlx(
            frags,
            ctx,
            model_id=args.model,
            out_path=args.out_pilot,
            resume=not args.no_resume,
            web_fallback=not args.no_web_fallback,
        )
        valid_n = sum(1 for r in rows if r.get("valid"))
        dropped_n = sum(len(r.get("drop_aliases") or []) for r in rows)
        print(json.dumps({
            "pilot_out": str(args.out_pilot),
            "total": len(rows),
            "valid": valid_n,
            "invalid": len(rows) - valid_n,
            "aliases_dropped": dropped_n,
        }, indent=2))
        return 0

    if args.fix_person_nouns:
        pnodes = sorted(
            (n for n in (graph.get("nodes") or []) if isinstance(n, dict) and is_person_noun_domain(n)),
            key=lambda x: str(x["id"]),
        )
        ctx = build_context(graph)
        rows = generate_person_noun_fixes_mlx(
            pnodes,
            ctx,
            model_id=args.model,
            out_path=args.out_person_fixes,
            resume=not args.no_resume,
        )
        valid_n = sum(1 for r in rows if r.get("valid"))
        pn_n = sum(1 for r in rows if r.get("is_person_noun"))
        print(json.dumps({
            "person_fixes_out": str(args.out_person_fixes),
            "total": len(rows),
            "is_person_noun": pn_n,
            "valid": valid_n,
            "invalid": len(rows) - valid_n,
        }, indent=2))
        return 0

    if args.fix_non_fields:
        person_ids = {str(n["id"]) for n in (graph.get("nodes") or []) if isinstance(n, dict) and is_person_noun_domain(n)}
        items: list[tuple[dict[str, Any], str]] = []
        for n in sorted((graph.get("nodes") or []), key=lambda x: str(x.get("id") or "")):
            if not isinstance(n, dict) or str(n.get("id") or "") in person_ids:
                continue
            cat = classify_non_field_domain(n)
            if cat:
                items.append((n, cat))
        ctx = build_context(graph)
        parent_ids_by_id: dict[str, list[str]] = defaultdict(list)
        for e in graph.get("edges") or []:
            if e.get("rel") == "upstream" and e.get("source") and e.get("target"):
                parent_ids_by_id[str(e["source"])].append(str(e["target"]))
        rows = generate_non_field_fixes_mlx(
            items,
            ctx,
            parent_ids_by_id,
            model_id=args.model,
            out_path=args.out_non_field_fixes,
            resume=not args.no_resume,
        )
        valid_n = sum(1 for r in rows if r.get("valid"))
        print(json.dumps({
            "non_field_fixes_out": str(args.out_non_field_fixes),
            "total": len(rows),
            "valid": valid_n,
            "invalid": len(rows) - valid_n,
        }, indent=2))
        return 0

    if args.fill_short_descs:
        existing_overrides = load_override_files([p for p in DEFAULT_OVERRIDE_FILES if p != args.out_short_descs])
        merged_graph, _, _ = hygienize_graph(graph, overrides=existing_overrides)
        targets = sorted(
            (
                n for n in (merged_graph.get("nodes") or [])
                if str(n.get("id") or "").startswith("f.")
                and len(str(n.get("description") or "").split()) <= args.max_words
            ),
            key=lambda x: str(x["id"]),
        )
        ctx = build_context(merged_graph)
        rows = generate_definitions_mlx(
            targets,
            ctx,
            model_id=args.model,
            out_path=args.out_short_descs,
            resume=not args.no_resume,
            web_fallback=not args.no_web_fallback,
        )
        # Bulk fill should not auto-drop genuine synonyms; clear drop_aliases unless verified separately.
        cleaned_rows = [{**r, "drop_aliases": [], "clean_aliases": r.get("old_aliases", [])} for r in rows]
        args.out_short_descs.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in cleaned_rows) + ("\n" if cleaned_rows else ""), encoding="utf-8")
        valid_n = sum(1 for r in cleaned_rows if r.get("valid"))
        print(json.dumps({
            "short_descs_out": str(args.out_short_descs),
            "max_words": args.max_words,
            "total": len(cleaned_rows),
            "valid": valid_n,
            "invalid": len(cleaned_rows) - valid_n,
        }, indent=2))
        return 0

    if args.propose_parents_and_aliases:
        existing_overrides = load_override_files(DEFAULT_OVERRIDE_FILES)
        merged_graph, _, _ = hygienize_graph(graph, overrides=existing_overrides)
        from tools import li146_graph_lint as gl
        from lifeimage import li146_extractor as ext

        has_parent = {e["source"] for e in merged_graph["edges"] if e.get("rel") == "upstream"}
        orphans = sorted(
            (n for n in merged_graph["nodes"] if str(n["id"]).startswith("f.") and n["id"] not in has_parent),
            key=lambda x: str(x["id"]),
        )
        coarse_only = {
            "nodes": [n for n in merged_graph["nodes"] if str(n["id"]).startswith("c.")],
            "edges": [],
        }
        sl = ext.GraniteShortlister(coarse_only)
        parent_props = []
        for n in orphans:
            q = f"{n.get('label') or ''}. {n.get('description') or ''}".strip()
            cands = sl.shortlist(q[:240], top_k=2)
            parent_props.append({
                "id": n["id"],
                "label": n.get("label"),
                "proposed_parents": [{"id": c["id"], "label": c["label"], "score": c["score"]} for c in cands],
            })
        alias_map: dict[str, list[str]] = defaultdict(list)
        for n in merged_graph["nodes"]:
            for a in n.get("aliases") or []:
                t = _name_key(_alias_text(a))
                if t:
                    alias_map[t].append(n["id"])
        shared_props = [
            {"alias": al, "nodes": sorted(ids), "suggested_keep": sorted(ids)[0]}
            for al, ids in sorted(alias_map.items())
            if len(ids) > 1
        ]
        rep = {
            "no_parent_count": len(parent_props),
            "no_parent_proposals": parent_props,
            "shared_alias_groups": len(shared_props),
            "shared_alias_proposals": shared_props,
        }
        args.out_proposals.parent.mkdir(parents=True, exist_ok=True)
        args.out_proposals.write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps({"out": str(args.out_proposals), "no_parent_count": len(parent_props), "shared_alias_groups": len(shared_props)}, indent=2), flush=True)
        return 0

    if args.fix_lint_faults:
        existing_overrides = load_override_files([p for p in DEFAULT_OVERRIDE_FILES if p != args.out_lint_fixes])
        merged_graph, _, _ = hygienize_graph(graph, overrides=existing_overrides)
        from tools import li146_graph_lint as gl

        nodes_by_id = {str(n["id"]): n for n in merged_graph["nodes"]}
        # Compute full fault id sets directly using li146_graph_lint rules.
        fault_ids: dict[str, set[str]] = defaultdict(set)
        for n in merged_graph["nodes"]:
            nid = str(n["id"])
            if not nid.startswith("f."):
                continue
            lbl = str(n.get("label") or "")
            desc = str(n.get("description") or "").strip()
            for kind, rx in gl.RULES.items():
                if rx.search(desc) and not (kind == "journal" and "journal" in lbl.lower()):
                    fault_ids[nid].add(kind)
            if len(desc.split()) <= 3:
                fault_ids[nid].add("short")
            if "Tasks performed usually include" in desc and not desc.endswith("."):
                fault_ids[nid].add("cut_off")
            if gl._PERSON.search(lbl):
                fault_ids[nid].add("person_noun_label")

        target_ids = sorted(fault_ids)
        if args.lint_limit is not None:
            target_ids = target_ids[: args.lint_limit]
        ctx = build_context(merged_graph)
        # Partition into label+def rewrites (person_noun_label) and def-only rewrites.
        p_targets = [nodes_by_id[i] for i in target_ids if "person_noun_label" in fault_ids[i]]
        d_targets = [nodes_by_id[i] for i in target_ids if "person_noun_label" not in fault_ids[i]]

        out_rows: list[dict[str, Any]] = []
        done_by_id: dict[str, dict[str, Any]] = {}
        if not args.no_resume and args.out_lint_fixes.exists():
            for line in args.out_lint_fixes.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    r = json.loads(line)
                    if r.get("id") and r.get("valid"):
                        done_by_id[str(r["id"])] = r
        tmp_p = args.out_lint_fixes.with_suffix(".person.jsonl")
        tmp_d = args.out_lint_fixes.with_suffix(".def.jsonl")
        if p_targets:
            p_rows = generate_person_noun_fixes_mlx(p_targets, ctx, model_id=args.model, out_path=tmp_p, resume=not args.no_resume)
            for r in p_rows:
                done_by_id[str(r["id"])] = {**r, "faults": sorted(fault_ids[str(r["id"])])}
        if d_targets:
            d_rows = generate_definitions_mlx(d_targets, ctx, model_id=args.model, out_path=tmp_d, resume=not args.no_resume, web_fallback=not args.no_web_fallback)
            for r in d_rows:
                # Never auto-drop genuine synonyms; only drop exact stray fragment matching old_description.
                od = str(r.get("old_description") or "").strip().lower()
                safe_drops = [a for a in (r.get("drop_aliases") or []) if od and a.strip().lower() == od and len(od.split()) <= 3]
                done_by_id[str(r["id"])] = {**r, "drop_aliases": safe_drops, "faults": sorted(fault_ids[str(r["id"])])}
        out_rows = [done_by_id[i] for i in target_ids if i in done_by_id]
        args.out_lint_fixes.parent.mkdir(parents=True, exist_ok=True)
        args.out_lint_fixes.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in out_rows) + ("\n" if out_rows else ""), encoding="utf-8")
        for tp in (tmp_p, tmp_d):
            if tp.exists():
                tp.unlink()
        print(json.dumps({
            "out": str(args.out_lint_fixes),
            "targets": len(target_ids),
            "person_rewrites": len(p_targets),
            "def_rewrites": len(d_targets),
            "valid": sum(1 for r in out_rows if r.get("valid")),
        }, indent=2), flush=True)
        return 0

    ov_paths = list(args.overrides) if args.overrides else list(DEFAULT_OVERRIDE_FILES)
    overrides = load_override_files(ov_paths)
    clean, id_map, stats = hygienize_graph(graph, overrides=overrides or None, promoted_path=args.promoted)
    print(json.dumps({"stats": stats, "id_map": id_map}, indent=2, sort_keys=True))
    if args.apply:
        args.out_graph.parent.mkdir(parents=True, exist_ok=True)
        args.out_graph.write_text(json.dumps(clean, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        args.out_map.write_text(json.dumps(id_map, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
