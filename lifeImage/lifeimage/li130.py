"""LI.130: the six high-value fields and the weighted, deterministic selection of refinement candidates.

Benefuture's concerns are simulated by common sense for now (education, policy and governance, health, academia,
science, the arts); refinement batches take candidates from them first. A candidate's field comes from the sectors of
its coarse parents (or its own sectors) plus label keywords for the two fields that sit inside broader sectors
(the arts inside play and media; academia inside learning and science). A candidate with no evidence is `None`
(outside the six), never forced into one.
"""
from __future__ import annotations

import math
import re

from .governed import governed

FIELDS = ("education", "policy_governance", "health", "academia", "science", "arts")

SECTOR_FIELD = {
    "s.learning": "education",
    "s.public": "policy_governance",
    "s.self_care": "health",
    "s.science": "science",
}
ARTS_RX = re.compile(
    r"\b(art|arts|artist|artistic|painting|drawing|sculpt\w*|ceramic\w*|pottery|music\w*|song\w*|choir|orchestra|"
    r"danc\w*|theatre|theater|acting|film\w*|cinema|poetry|poem\w*|novel\w*|literature|photograph\w*|design|"
    r"museum|gallery|craft\w*|weaving|opera|curat\w*|illustrat\w*|animation|calligraphy)\b", re.I)
ACADEMIA_RX = re.compile(
    r"\b(university|universities|college|doctoral|doctorate|phd|postgraduate|graduate|undergraduate|bachelor\w*|"
    r"master\w*|thesis|dissertation|professor\w*|lecturer|tenure|faculty|academic\w*|scholar\w*|peer review\w*|"
    r"research training|supervis\w*|postdoc\w*|higher education|degree\w*|transcript\w*|accreditation)\b", re.I)
SCIENCE_RX = re.compile(
    r"\b(research|laborator\w*|experiment\w*|scientific|scientist\w*|r&d|clinical trial\w*|peer review\w*|"
    r"patent\w*|grant\w*|journal\w*|publication\w*)\b", re.I)


def _text(cand: dict) -> str:
    return " ".join(str(cand.get(k) or "") for k in ("label", "description", "field_hint"))


def candidate_sectors(cand: dict, cards_by_id: dict[str, dict]) -> set[str]:
    """Sectors reached by the candidate itself and by its coarse parents (existing, hinted or proposed)."""
    ids: list[str] = [str(cand.get("id") or "")]
    for key in ("existing_links", "hint_parents", "proposed_parents"):
        # hinted parents are ranked guesses: only the strongest counts as evidence
        cands = cand.get(key) or []
        if key == "hint_parents":  # co-occurrence parents scoring at most 0.5 are noise, not evidence
            cands = [p for p in cands if not isinstance(p, dict) or p.get("score", 1.0) > 0.5]
        for p in cands[: 1 if key != "existing_links" else None]:
            ids.append(p["id"] if isinstance(p, dict) else str(p))
    out: set[str] = set(cand.get("original_sectors") or [])
    for cid in ids:
        if cid.startswith("s."):
            out.add(cid)
        card = cards_by_id.get(cid)
        if card:
            for l in card.get("links") or []:
                if l["id"].startswith("s.") and l["rel"] == "upstream":
                    out.add(l["id"])
    return out


def field_of(cand: dict, cards_by_id: dict[str, dict]) -> str | None:
    """The high-value field of a candidate, or None when outside the six."""
    if cand.get("field"):
        return cand["field"] if cand["field"] in FIELDS else None
    text = _text(cand)
    secs = candidate_sectors(cand, cards_by_id)
    # keyword fields refine a broader sector
    if "s.leisure" in secs and ARTS_RX.search(text):
        return "arts"
    if secs & {"s.learning", "s.science"} and ACADEMIA_RX.search(text):
        return "academia"
    for s in ("s.self_care", "s.learning", "s.public", "s.science"):
        if s in secs:
            return SECTOR_FIELD[s]
    if ARTS_RX.search(text) and not secs:
        return "arts"
    if ACADEMIA_RX.search(text):
        return "academia"
    return None


def in_share(cands: list[dict], cards_by_id: dict[str, dict]) -> float:
    return sum(field_of(c, cards_by_id) is not None for c in cands) / len(cands) if cands else 0.0


def required_in_field(n: int, share: float | None = None) -> int:
    share = governed("refine.li130_share") if share is None else share
    return min(n, math.ceil(n * share - 1e-9))


def _round_robin(pools: list[list[dict]]) -> list[dict]:
    out: list[dict] = []
    i = 0
    while any(i < len(p) for p in pools):
        for p in pools:
            if i < len(p):
                out.append(p[i])
        i += 1
    return out


def _interleave_by_field(in_pool: list[dict], cards_by_id: dict[str, dict]) -> list[dict]:
    """Order in-field candidates so consecutive picks cycle through the six fields, then source kinds."""
    by_field: dict[str, list[dict]] = {f: [] for f in FIELDS}
    for c in in_pool:
        by_field[field_of(c, cards_by_id)].append(c)
    return _round_robin([by_field[f] for f in FIELDS])


def split_weighted(in_pool: list[dict], out_pool: list[dict], sizes: list[int], cards_by_id: dict[str, dict],
                   share: float | None = None) -> list[list[dict]]:
    """Deal candidates into batches of the given sizes; each batch holds at least ceil(share * size) in-field.

    Deterministic: pools are consumed in their given order (in-field interleaved across the six fields).
    Raises ValueError when a pool cannot fill its quota (never silently dilutes the share).
    """
    ordered_in = _interleave_by_field(in_pool, cards_by_id)
    need_in = [required_in_field(n, share) for n in sizes]
    need_out = [n - k for n, k in zip(sizes, need_in)]
    if sum(need_in) > len(ordered_in) or sum(need_out) > len(out_pool):
        raise ValueError(f"li130 pools too small: need {sum(need_in)} in-field and {sum(need_out)} other, have "
                         f"{len(ordered_in)} and {len(out_pool)}")
    batches, ii, oo = [], 0, 0
    for k, o in zip(need_in, need_out):
        batches.append(ordered_in[ii:ii + k] + out_pool[oo:oo + o])
        ii, oo = ii + k, oo + o
    return batches
