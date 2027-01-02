"""LI.146(e): credentials leave the domain slots and are attached to the act as `credential` entries from the LI.102 bank.

A credential-like graph node (classified level, test, licence or status in `credential_node_map.jsonl`) is not a domain: in an act it
is replaced by `credential` {record, patch, scores, score_source, ...}. A degree named in the act's words with no node is matched by
those words. Scores are never invented: a scorecard with no stated score is `assumed_min_pass` (author: withholding gains nothing).
Used by the extractor (after selection), the bank lint and the grow guard, and the one-off bank migration."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from lifeimage import credentials as creds
from lifeimage import li146_fault_checks as fault_checks

CREDENTIAL_NODE_MAP = Path(__file__).resolve().parents[1] / "data/library/li146/credential_node_map.jsonl"
CRED_WORD_RX = re.compile(
    r"\b(degree|doctorate|doctoral|ph\.?d|diploma|licen[cs]e[ds]?|certificat\w*|bachelor\S*|master'?s|matric\w*|baccalaur\w*"
    r"|graduat(?:ed|es|ing)|graduate(?!\s+(?:students?|schools?|programs?|programmes?|courses?|level|studies|education|medical))|b\.?\s?sc|m\.?\s?sc|mba)\b", re.I
)
# Case-sensitive degree abbreviations so lowercase prose ("ba", "ma", "ms") never triggers false positives.
_DEG_ABBR_RX = re.compile(
    r"(?<![A-Za-z])(Ph\.?\s?D\.?|D\.?Phil\.?|M\.?\s?Sc\.?|M\.?\s?Phil\.?|MBA|M\.A\.|M\.S\.|B\.?\s?Sc\.?|B\.A\.|B\.S\.|A\.?A\.?S\.?|A\.A\.)(?![A-Za-z])"
)
SCORE_SOURCES = ("reported", "assumed_min_pass")
NODE_TO_RECORD = {
    "f.bachelor_s_degree": "cred.isced.6_bachelors",
    "f.academic_bachelor_s_degree_programmes": "cred.isced.6_bachelors",
    "f.professional_bachelor_s_degree_programme": "cred.isced.6_bachelors",
    "f.three_to_four_year_first_degree": "cred.isced.6_bachelors",
    "f.fine_arts_design_and_performing_arts_deg": "cred.isced.6_bachelors",
    "f.master_s_degree": "cred.isced.7_masters",
    "f.academic_master_s_level_study": "cred.isced.7_masters",
    "f.professional_master_s_level_study": "cred.isced.7_masters",
    "f.long_first_degree_of_over_four_years": "cred.isced.7_masters",
    "f.doctorate": "cred.isced.8_doctorate",
    "f.upper_secondary_general_education_completion": "cred.isced.3_upper_secondary",
    "f.lower_secondary_general_education_completion": "cred.isced.2_lower_secondary",
    "f.medical_licence_to_practise": "cred.prof.medical_licence",
    "f.sat": "cred.sat.total",
    "f.act": "cred.act.composite",
    "f.passing_a_specialty_board_examination": "cred.prof.medical_specialty_board",
    "f.teaching_licence": "cred.prof.teaching_licence",
    "f.national_university_entrance_examination": "cred.exam.national_university_entrance",
    "f.apprenticeship_completion_certificate": "cred.voc.apprenticeship_completion",
}
WORDS_TO_RECORD = [
    (re.compile(r"\b(ph\.?\s?d|doctorate|doctoral degree|d\.?phil)\b", re.I), "cred.isced.8_doctorate"),
    (re.compile(r"\b(master'?s|m\.?\s?sc|mba|m\.?\s?phil)\b", re.I), "cred.isced.7_masters"),
    (re.compile(r"(?<![A-Za-z])(M\.A\.|M\.S\.)(?![A-Za-z])"), "cred.isced.7_masters"),
    (re.compile(r"\b(bachelor'?s?|b\.?\s?sc|undergraduate degree)\b", re.I), "cred.isced.6_bachelors"),
    (re.compile(r"(?<![A-Za-z])(B\.A\.|B\.S\.)(?![A-Za-z])"), "cred.isced.6_bachelors"),
    (re.compile(r"(?<![A-Za-z])(A\.?A\.?S\.?|A\.A\.)(?![A-Za-z])"), "cred.isced.5_associate"),
    (re.compile(r"\b(high school diploma|secondary school certificate)\b", re.I), "cred.isced.3_upper_secondary"),
]


NAME_KINDS = ("qualification", "licence", "certification", "test_score", "ranking")  # awards and scholarships wait for a ruling


@lru_cache(maxsize=1)
def _name_index() -> list[tuple[re.Pattern[str], str]]:
    """The bank's own names, longest first: abbreviations match case-sensitively, other names case-insensitively."""
    _, bank, _ = credential_context()
    pairs = []
    for rid, r in bank.items():
        if r.get("kind") not in NAME_KINDS:
            continue
        for n in r.get("names") or []:
            t = str(n.get("text") if isinstance(n, dict) else n).strip()
            if len(t) < 3 and not re.fullmatch(r"[A-Z0-9&.+-]{2}", t):
                continue
            flags = 0 if re.fullmatch(r"[A-Z0-9&.+-]{2,8}", t) else re.I
            pairs.append((len(t), re.compile(r"(?<![A-Za-z])" + re.escape(t) + r"(?![A-Za-z])", flags), rid))
    return [(rx, rid) for _, rx, rid in sorted(pairs, key=lambda x: -x[0])]


_SPORTS_MASTERS_RX = re.compile(
    r"\b(?:cincinnati|indian\s+wells|monte[- ]carlo|madrid|rome|paris|miami|shanghai|canada|canadian|open|atp|wta|tournament|golf|tennis|snooker|squash|polo|chess|augusta)\b.{0,20}\bmasters\b"
    r"|\bmasters\s+(?:series|1000|tournament|cup|open|title|championship|semifinal|quarterfinal|final)\b",
    re.I,
)


def record_named_in(text: str) -> str | None:
    """The credential record the words name: the bank's names first, then generic degree words."""
    sports_masters = bool(_SPORTS_MASTERS_RX.search(text or ""))
    for rx, rid in _name_index():
        if rid == "cred.isced.7_masters" and sports_masters:
            continue
        if rx.search(text):
            return rid
    return next((r for rx, r in WORDS_TO_RECORD if not (r == "cred.isced.7_masters" and sports_masters) and rx.search(text)), None)


@lru_cache(maxsize=1)
def credential_context() -> tuple[frozenset[str], dict[str, dict[str, Any]], re.Pattern[str] | None]:
    """Credential-like nodes that are not domains, the credential bank, and a case-sensitive pattern of its abbreviation names."""
    not_domains: set[str] = set()
    if CREDENTIAL_NODE_MAP.exists():
        for line in CREDENTIAL_NODE_MAP.read_text(encoding="utf-8").splitlines():
            row = json.loads(line) if line.strip() else {}
            if row.get("class") in ("level", "test", "licence", "status"):
                not_domains.add(row["id"])
    bank = creds._shipped()
    names = {str(n.get("text") if isinstance(n, dict) else n).strip() for r in bank.values() for n in r.get("names") or []}
    caps = sorted(re.escape(n) for n in names if re.fullmatch(r"[A-Z0-9&.+-]{2,8}", n))
    rx = re.compile(r"(?<![A-Za-z])(" + "|".join(caps) + r")(?![A-Za-z])") if caps else None
    assert all(r in bank for r in NODE_TO_RECORD.values()), "a mapped record is missing from the credential bank"
    return frozenset(not_domains), bank, rx


def names_a_credential(text: str) -> bool:
    _, _, caps_rx = credential_context()
    return bool(CRED_WORD_RX.search(text) or _DEG_ABBR_RX.search(text) or (caps_rx and caps_rx.search(text)))


_GRADUATE_VERB_RX = re.compile(r"^\W*(?:graduat|earn|receiv|obtain|complet)(?:e|ed|es|ing|s)?\b", re.I)


def is_graduate_as_producer(act: dict[str, Any]) -> bool:
    """A focus act of taking a credential (graduated, earned, received) labelled as making it."""
    return (act.get("actor") == "focus" and act.get("agency") == "producer"
            and bool(_GRADUATE_VERB_RX.match(str(act.get("verb") or "")))
            and names_a_credential(str(act.get("span") or "")))


def field_patch(record: str, rels: dict[str, Any]) -> str | None:
    """The field studied: the first content, then form, domain that `instantiate` paints as this qualification's field patch with a
    sourced share of graduates at its level. The record's own domains are the achievement, not a field."""
    rec = credential_context()[1].get(record) or {}
    table = creds.field_table()
    if rec.get("kind") != "qualification":
        return None
    code = table["record_level"].get(record) or (
        table["level_of_frame"].get(rec["frame"]["level"]) if rec["frame"]["name"] == "ISCED-2011" else None)
    own = {d["id"] for d in rec["domains"]}
    for d in [*(rels.get("content") or []), *(rels.get("form") or [])]:
        if code and d not in own and d in creds.graph_domain_ids() and table["percent"][code].get(creds.field_of(d), 0) > 0:
            return d
    return None


def attach_credential(act: dict[str, Any], entity_kind: str | None = None) -> str:
    """Moves a credential out of the act's domain slots into `credential`, with the field studied as its `patch`.
    Returns 'moved', 'matched', 'patched' (an attached credential gained its patch), 'no_record' or ''."""
    if act.get("actor") != "focus":
        return ""
    if entity_kind == "organisation":  # an organisation awards or teaches degrees, never holds one
        if isinstance(act.get("credential"), dict) and act["credential"].get("migrated_from") == "words":
            del act["credential"]
            return "removed"
        return ""
    not_domains, bank, _ = credential_context()
    rels = act.get("relations") or {}
    had = act.get("credential")
    if isinstance(had, dict):
        patch = None if had.get("patch") else field_patch(had.get("record"), rels)
        if patch is None:
            return ""
        had["patch"] = patch
        return "patched"
    found = [d for slot in list(rels) for d in (rels.get(slot) or []) if d in not_domains]
    mapped = [d for d in found if d in NODE_TO_RECORD]
    record = NODE_TO_RECORD[mapped[0]] if mapped else None
    how = "moved"
    if record is None and found:
        return "no_record"
    if record is None:
        said = f"{act.get('span') or ''} {act.get('outcome_text') or ''}"
        # by words only for acts the focus undergoes: a producer naming a degree confers it on others (advised 76 Ph.D. graduates)
        if act.get("status") not in ("occurred", "claimed") or act.get("agency") == "producer" or not names_a_credential(said):
            return ""
        record = record_named_in(said)
        if record is None:
            return "no_record"
        # a role (fellow, student, lecturer) with no completion stated confers no degree (category H)
        if record.startswith("cred.isced.") and fault_checks.role_without_completion(str(act.get("span") or "")):
            return ""
        how = "matched"
    for slot in list(rels):
        rels[slot] = [d for d in (rels.get(slot) or []) if d not in mapped]
    for key in ("domain_weights", "domain_confidences"):
        if isinstance(act.get(key), dict):
            act[key] = {d: v for d, v in act[key].items() if d not in mapped}
    scored = bank[record].get("kind") in creds.SCORECARD_KINDS
    act["credential"] = {"record": record, "patch": field_patch(record, rels), "scores": None,
                         "score_source": "assumed_min_pass" if scored else None, "migrated_from": mapped or "words"}
    if not any(rels.get(s) for s in rels):
        act["no_leaf_fits"] = True
    return how


def migrate_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deep copies of labelled rows with credentials attached, so references labelled before LI.146(e) score like-for-like."""
    out = json.loads(json.dumps(rows))
    for r in out:
        for a in r.get("acts") or []:
            attach_credential(a, r.get("entity_kind"))
    return out
