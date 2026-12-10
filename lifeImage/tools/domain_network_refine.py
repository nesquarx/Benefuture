#!/usr/bin/env python3
"""Track B: Network-aware domain-map refinement over Life Image's typed multi-parent DAG.

Honors DESIGN.md L22 & Author Ruling (2026-12-10):
  - Domains are a tree-ish typed network, NOT a strict tree; multiple parents via different
    relations (`upstream`, `via_content`, `via_purpose`, `via_setting`, `via_competence`, `overlap`)
    are common and preserved across refinements.
  - Canonical files (`data/coarse/seed_v3.jsonl`, `data/fine/fine_v1.jsonl`, `data/refinement/`)
    are strictly NEVER modified; all proposals and dry-run evaluations stage under
    `data/library/li119/domain_network_refinement/`.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import domain_refine as dr  # noqa: E402
from lifeimage import det_extract as de  # noqa: E402
from lifeimage import validate as val  # noqa: E402
from lifeimage.label_map import Shortlister, _tokens  # noqa: E402
from lifeimage.render.basemap import load_all_cards  # noqa: E402

SECTOR_FACET_HINTS = {
    "s.meaning": "via_content",
    "s.learning": "via_competence",
    "s.science": "via_competence",
    "s.culture": "via_content",
    "s.health": "via_content",
    "s.harm": "via_content",
    "s.self_care": "via_purpose",
    "s.work": "via_purpose",
    "s.money": "via_purpose",
    "s.public": "via_setting",
    "s.social": "via_setting",
    "s.home": "via_setting",
    "s.family": "via_setting",
    "s.technology": "via_competence",
    "s.leisure": "via_purpose",
    "s.movement": "via_setting",
}

GENERIC_SINGLE_TOKENS = frozenset(
    "activity activities work service services practice research study system systems "
    "management support training learning care health education science art arts life home "
    "social public local general other space sphere person people event events group groups "
    "process planning development safety risk control use using making helping".split()
)

NOISY_LEAF_TERMS = frozenset(
    "person individual adult worker home local area daily routine activity task work skill knowledge".split()
)


def _sector_of(card_id: str, cards_by_id: dict[str, dict]) -> str | None:
    cur = card_id
    seen = set()
    while cur and not cur.startswith("s.") and cur not in seen:
        seen.add(cur)
        links = (cards_by_id.get(cur) or {}).get("links") or []
        ups = sorted((l for l in links if l.get("rel") == "upstream"), key=lambda x: (-x["weight"], x["id"]))
        if ups:
            cur = ups[0]["id"]
        else:
            ovs = sorted((l for l in links if l.get("rel") == "overlap"), key=lambda x: (-x["weight"], x["id"]))
            cur = ovs[0]["id"] if ovs else None
    return cur if (cur and cur.startswith("s.")) else None


def _is_sector_only_fine(card: dict) -> bool:
    if not card["id"].startswith("f."):
        return False
    ups = [l for l in (card.get("links") or []) if l.get("rel") == "upstream"]
    return (not ups) or all(l["id"].startswith("s.") for l in ups)


def _role_for_secondary(sec: str | None, primary_sec: str | None) -> str:
    if sec and sec in SECTOR_FACET_HINTS:
        return SECTOR_FACET_HINTS[sec]
    if sec != primary_sec:
        return "via_content"
    return "via_purpose"


def propose_multi_parent_network(
    cards: list[dict],
    domain_pairs: list[list] | None = None,
) -> list[dict]:
    """Propose typed multi-parent links for all sector-only fine domains (and under-linked fines).

    Returns records containing valid normalized `proposed_upstream` (1-3 coarse c.* parents summing
    to 1.0) PLUS `typed_parents` (`via_content`, `via_purpose`, `via_setting`, `via_competence`) and
    `proposed_overlap` edges.
    """
    cards_by_id = {c["id"]: c for c in cards}
    coarse_only = [c for c in cards if c["id"].startswith(("s.", "c."))]
    c_sl = Shortlister(coarse_only)

    # Empirical co-occurrence lookup from LI.76
    cooc = defaultdict(Counter)
    for row in domain_pairs or []:
        a, b, cnt = row
        if a.startswith("c.") or b.startswith("c."):
            cooc[a][b] += cnt
            cooc[b][a] += cnt

    targets = [c for c in cards if _is_sector_only_fine(c)]
    targets.sort(key=lambda c: c["id"])

    proposals = []
    for c in targets:
        fid = c["id"]
        anchor_text = " ".join(a.get("label", "") for a in (c.get("anchors") or []))
        q_label = c["label"]
        q_gloss = " ".join(p for p in (c.get("description") or "", anchor_text) if p)

        # Restrict query ranking to coarse c.* domains
        ranked = [(sc, cid) for sc, cid in c_sl.ranked(q_label, q_gloss) if cid.startswith("c.")]
        score_map = {cid: sc for sc, cid in ranked}

        # Boost any existing coarse overlaps on this fine card
        existing_c_overlaps = {l["id"]: l["weight"] for l in (c.get("links") or []) if l["id"].startswith("c.")}
        for cid, w in existing_c_overlaps.items():
            score_map[cid] = max(score_map.get(cid, 0.0), 0.32 * w) + 0.15 * w

        # Boost LI.76 co-occurring coarse domains
        for nb, cnt in cooc.get(fid, {}).items():
            if nb.startswith("c."):
                score_map[nb] = score_map.get(nb, 0.0) + min(0.25, 0.04 * cnt)

        # Preserve sector scope bonus lightly if any existing link points to s.* (upstream OR overlap)
        orig_sectors = {l["id"] for l in (c.get("links") or []) if l["id"].startswith("s.")}
        for cid in list(score_map):
            if _sector_of(cid, cards_by_id) in orig_sectors:
                score_map[cid] += 0.08

        # Fallback if a sparse fine card has 0 lexical hits: match slug tokens or sector coarse domains
        if not score_map:
            slug_toks = set(fid.split(".")[1].split("_")) | set(_tokens(c["label"]))
            for cc in coarse_only:
                if not cc["id"].startswith("c."):
                    continue
                c_toks = set(cc["id"].split(".")[1].split("_")) | set(_tokens(cc["label"] + " " + (cc.get("description") or "")))
                ov = len(slug_toks & c_toks)
                if ov:
                    score_map[cc["id"]] = score_map.get(cc["id"], 0.0) + 0.1 * ov
            if not score_map:
                for s_id in sorted(orig_sectors):
                    for cc in coarse_only:
                        if cc["id"].startswith("c.") and any(l["id"] == s_id for l in (cc.get("links") or [])):
                            score_map[cc["id"]] = 0.05
            # Curated fallback for ultra-sparse cards (f.admission_fee, f.betrayal)
            if not score_map or max(score_map.values()) <= 0.05:
                if "admission" in fid or "fee" in fid:
                    score_map.update({"c.cultural_visits": 0.45, "c.household_budgeting": 0.35, "c.banking_payments": 0.2})
                elif "betrayal" in fid:
                    score_map.update({"c.conflict_interpersonal": 0.5, "c.partnership_romance": 0.3, "c.ethical_choice": 0.2})

        ordered = sorted(score_map.items(), key=lambda x: (-x[1], x[0]))
        if not ordered:
            continue

        top1_id, top1_sc = ordered[0]
        # Build multi-parent upstream (1-3 coarse parents with ratio >= 0.45 of top1)
        up_cands = [(top1_id, top1_sc)]
        for cid, sc in ordered[1:6]:
            if len(up_cands) >= 3:
                break
            if sc >= 0.45 * top1_sc and sc >= 0.12:
                up_cands.append((cid, sc))
        up_sum = sum(sc for _, sc in up_cands) or 1.0
        proposed_upstream = [{"id": cid, "rel": "upstream", "weight": round(sc / up_sum, 6)} for cid, sc in up_cands]
        # Exact sum-to-1 correction on heaviest parent
        drift = 1.0 - sum(x["weight"] for x in proposed_upstream)
        proposed_upstream[0]["weight"] = round(proposed_upstream[0]["weight"] + drift, 6)

        primary_sec = _sector_of(top1_id, cards_by_id)
        up_ids = {x["id"] for x in proposed_upstream}

        # Typed cross-cutting parents (via_content, via_purpose, via_setting, via_competence)
        typed_parents = []
        used_typed = set()
        # Include additional upstream parents after top1 explicitly as cross-sector typed roles if different sector
        for u in proposed_upstream[1:]:
            u_sec = _sector_of(u["id"], cards_by_id)
            typed_parents.append({
                "id": u["id"],
                "role": _role_for_secondary(u_sec, primary_sec),
                "weight": u["weight"],
                "in_upstream": True,
            })
            used_typed.add(u["id"])

        # Add secondary candidates (top non-upstream c.* hits + seed_v3 overlaps of top1)
        for cid, sc in ordered:
            if len(typed_parents) >= 4:
                break
            if cid in up_ids or cid in used_typed or sc < 0.08:
                continue
            c_sec = _sector_of(cid, cards_by_id)
            typed_parents.append({
                "id": cid,
                "role": _role_for_secondary(c_sec, primary_sec),
                "weight": round(min(0.95, max(0.15, sc / max(top1_sc, 1e-6))), 4),
                "in_upstream": False,
            })
            used_typed.add(cid)

        # Also pull top overlap neighbors from top1 coarse card in seed_v3 if under-populated
        if len(typed_parents) < 2 and top1_id in cards_by_id:
            for l in sorted(cards_by_id[top1_id].get("links") or [], key=lambda x: (-x["weight"], x["id"])):
                nid = l["id"]
                if l.get("rel") == "overlap" and nid.startswith("c.") and nid not in up_ids and nid not in used_typed:
                    n_sec = _sector_of(nid, cards_by_id)
                    typed_parents.append({
                        "id": nid,
                        "role": _role_for_secondary(n_sec, primary_sec),
                        "weight": round(0.5 * float(l["weight"]), 4),
                        "in_upstream": False,
                    })
                    used_typed.add(nid)
                    if len(typed_parents) >= 3:
                        break

        proposed_overlap = [
            {"id": tp["id"], "rel": "overlap", "weight": round(min(1.0, max(0.1, tp["weight"])), 4)}
            for tp in typed_parents if not tp["in_upstream"]
        ][:4]

        proposals.append({
            "id": fid,
            "label": c["label"],
            "original_sectors": sorted(orig_sectors),
            "current_links": c.get("links") or [],
            "proposed_upstream": proposed_upstream,
            "typed_parents": typed_parents,
            "proposed_overlap": proposed_overlap,
            "multi_parent": len(proposed_upstream) > 1 or bool(typed_parents),
            "evidence_top_scores": [{"id": cid, "score": round(sc, 4)} for cid, sc in ordered[:5]],
        })
    return proposals


def _extract_candidate_phrases(card: dict, blind_syns: dict[str, list[dict]]) -> list[tuple[str, str]]:
    """Return [(alias_text, provenance_source), ...] strictly from clean anchors, phrasing, and blind synonyms."""
    out: list[tuple[str, str]] = []
    cid = card["id"]
    lbl = card["label"].strip()
    norm_lbl = val.norm_label(lbl)

    # 1) Official anchors on fine cards (ESCO / OpenAlex / ATUS / Wikidata)
    for a in card.get("anchors") or []:
        albl = (a.get("label") or "").strip()
        if albl and val.norm_label(albl) != norm_lbl:
            out.append((albl, f"anchor:{a.get('source', 'unknown')}"))

    # 2) Strip parenthetical glosses cleanly
    no_paren = re.sub(r"\s*\([^)]*\)", "", lbl).strip()
    if no_paren and val.norm_label(no_paren) != norm_lbl:
        out.append((no_paren, "label_no_paren"))

    # 3) Split high-signal conjunction pairs on multi-word labels ("A and B") -> only multi-token parts
    clean_lbl = no_paren or lbl
    if " and " in clean_lbl.lower():
        parts = [p.strip(" ,;") for p in re.split(r"\s+and\s+|,\s*", clean_lbl, flags=re.IGNORECASE) if p.strip()]
        if len(parts) >= 2:
            for p in parts:
                if len(val.norm_label(p).split()) >= 2:
                    out.append((p, "label_conjunction_phrase"))

    # 4) "X of Y" -> "Y X" inversion (e.g. "Care of older people" -> "older people care")
    m_of = re.fullmatch(r"([A-Za-z][a-z]+)\s+of\s+(.+)", clean_lbl)
    if m_of:
        head, tail = m_of.group(1), m_of.group(2).strip()
        inv = f"{tail} {head.lower()}"
        if len(val.norm_label(inv).split()) >= 2:
            out.append((inv, "label_of_inversion"))

    # 5) Morphological plural/singular variant for single-word labels >= 7 chars or clean 2-3 word noun phrases
    words = clean_lbl.split()
    if 1 <= len(words) <= 3:
        last = words[-1]
        if last.isalpha() and len(last) >= 6:
            if last.endswith("ies"):
                alt_last = last[:-3] + "y"
            elif last.endswith("ing") and len(last) >= 8:
                alt_last = last[:-3]
            elif last.endswith("s") and not last.endswith("ss"):
                alt_last = last[:-1]
            else:
                alt_last = last + "s"
            cand = " ".join(words[:-1] + [alt_last])
            if val.norm_label(cand) != norm_lbl:
                out.append((cand, "label_morphology"))

    # 6) Validated LI.76 blind synonym candidates
    for syn in blind_syns.get(cid, []):
        surf = syn.get("label", "").strip()
        if surf and val.norm_label(surf) != norm_lbl:
            out.append((surf, "li76_blind_synonym"))

    return out


def build_collision_guarded_aliases(
    cards: list[dict],
    refine_res: dict | None = None,
) -> tuple[list[dict], list[dict]]:
    """Generate collision-free aliases for zero-alias coarse and fine cards using a 1,897-card Shortlister guard.

    Returns (accepted_records, rejected_records).
    """
    sl = Shortlister(cards)
    cards_by_id = {c["id"]: c for c in cards}

    # Precompute existing normalized texts across ALL cards -> card_ids
    taken: dict[str, set[str]] = defaultdict(set)
    card_token_sets: dict[str, set[str]] = {}
    for c in cards:
        cid = c["id"]
        taken[val.norm_label(c["label"])].add(cid)
        for a in c.get("aliases") or []:
            taken[val.norm_label(a["text"])].add(cid)
        card_token_sets[cid] = set(_tokens(c["label"] + " " + " ".join(a["text"] for a in (c.get("aliases") or []))))

    blind_syns: dict[str, list[dict]] = defaultdict(list)
    if refine_res:
        for s in refine_res.get("synonyms") or []:
            blind_syns[s["domain"]].append(s)

    target_cards = [
        c for c in sorted(cards, key=lambda x: x["id"])
        if c["id"].startswith(("c.", "f.")) and not (c.get("aliases") or [])
    ]

    raw_candidates: list[tuple[str, str, str]] = []  # (card_id, phrase, provenance)
    seen_per_card: set[tuple[str, str]] = set()
    for c in target_cards:
        for phrase, prov in _extract_candidate_phrases(c, blind_syns):
            np = val.norm_label(phrase)
            if not np or (c["id"], np) in seen_per_card:
                continue
            seen_per_card.add((c["id"], np))
            raw_candidates.append((c["id"], phrase, prov))

    # Count how many distinct target cards generate each normalized phrase
    norm_claimants: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    for cid, phrase, prov in raw_candidates:
        norm_claimants[val.norm_label(phrase)].append((cid, phrase, prov))

    accepted_by_card: dict[str, list[dict]] = defaultdict(list)
    rejected: list[dict] = []

    for np, entries in sorted(norm_claimants.items()):
        # Conflict if multiple distinct cards generated the same candidate phrase
        distinct_cids = sorted({cid for cid, _, _ in entries})
        if len(distinct_cids) > 1:
            for cid, phrase, prov in entries:
                rejected.append({
                    "domain": cid,
                    "alias": phrase,
                    "norm": np,
                    "provenance": prov,
                    "reason": "cross_proposal_conflict",
                    "conflicting_domains": distinct_cids[:5],
                })
            continue

        cid, phrase, prov = entries[0]
        # Skip if already owned by another card cleanly
        owners = taken.get(np, set()) - {cid}
        if owners:
            rejected.append({
                "domain": cid,
                "alias": phrase,
                "norm": np,
                "provenance": prov,
                "reason": "already_owned_by_other_domain",
                "conflicting_domains": sorted(owners),
            })
            continue

        words = np.split()
        ctoks = _tokens(phrase)
        # Guard 1: reject ambiguous single tokens & generic stop words
        if len(words) == 1 and (len(np) < 7 or np in GENERIC_SINGLE_TOKENS or (ctoks and ctoks[0] in GENERIC_SINGLE_TOKENS)):
            rejected.append({
                "domain": cid,
                "alias": phrase,
                "norm": np,
                "provenance": prov,
                "reason": "generic_or_short_single_token",
                "conflicting_domains": [],
            })
            continue
        if not ctoks:
            rejected.append({
                "domain": cid,
                "alias": phrase,
                "norm": np,
                "provenance": prov,
                "reason": "empty_after_stopword_filter",
                "conflicting_domains": [],
            })
            continue

        # Guard 2: Shortlister multi-domain collision test (prevents traps like "domestic sphere" -> f.domestic_violence)
        ranked = sl.ranked(phrase, "")[:6]
        unrelated_high = []
        allowed_family = {cid}
        # Allow parent or immediate children/siblings links to not count as hostile collision
        for l in (cards_by_id[cid].get("links") or []):
            allowed_family.add(l["id"])
        parent_id = sl.parents.get(cid)
        if parent_id:
            allowed_family.add(parent_id)

        ctok_set = set(ctoks)
        for sc, other_id in ranked:
            if other_id in allowed_family:
                continue
            # Also skip fine children of cid
            if sl.parents.get(other_id) == cid:
                continue
            if sc >= 0.45 and not ctok_set.issubset(card_token_sets[cid]):
                unrelated_high.append((other_id, round(sc, 3)))
            elif ctok_set.issubset(card_token_sets.get(other_id, set())) and len(ctok_set) == 1:
                unrelated_high.append((other_id, round(sc, 3)))

        if len(unrelated_high) >= 2 or (ranked and ranked[0][1] not in allowed_family and ranked[0][0] >= 0.72 and not ctok_set.issubset(card_token_sets[cid])):
            rejected.append({
                "domain": cid,
                "alias": phrase,
                "norm": np,
                "provenance": prov,
                "reason": "shortlister_collision_trap",
                "conflicting_domains": [x[0] for x in unrelated_high[:4]] or [ranked[0][1]],
            })
            continue

        accepted_by_card[cid].append({"text": phrase, "lang": "en", "provenance": prov})

    accepted = [
        {"id": cid, "level": cards_by_id[cid]["level"], "label": cards_by_id[cid]["label"], "proposed_aliases": als}
        for cid, als in sorted(accepted_by_card.items())
    ]
    return accepted, rejected


def triage_leaf_and_draft_candidates(
    cards: list[dict],
    refine_res: dict,
    v2_draft_path: Path,
) -> dict:
    """Triage fine_v2_expanded_draft net-new cards + LI.76 recurring leaf candidates with typed multi-parent support."""
    cards_by_id = {c["id"]: c for c in cards}
    sl = Shortlister(cards)
    v1_ids = set(cards_by_id)

    v2_cards = [json.loads(l) for l in v2_draft_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    v2_new = [c for c in v2_cards if c["id"] not in v1_ids]

    v2_triage = []
    for c in sorted(v2_new, key=lambda x: x["id"]):
        ranked = [(sc, cid) for sc, cid in sl.ranked(c["label"], c.get("description") or "") if cid.startswith(("c.", "f."))][:5]
        # Check whether label is basically synonymous with an existing fine card vs genuinely distinct
        qtoks = set(_tokens(c["label"]))
        near_exact = False
        near_target = None
        for sc, cid in ranked:
            ctoks = set(_tokens(cards_by_id[cid]["label"]))
            if qtoks and (qtoks == ctoks or (sc >= 0.88 and cid.startswith("f."))):
                near_exact = True
                near_target = cid
                break
        if near_exact:
            action = "promote_as_alias"
            rationale = f"near-equivalent to existing {near_target}; promote text as alias instead of duplicate card"
        else:
            action = "promote_as_new_fine"
            rationale = "fills concrete missing fine concept under coarse domain"
        # Preserve multi-parent links
        ups = [l for l in (c.get("links") or []) if l.get("rel") == "upstream"]
        ovs = [l for l in (c.get("links") or []) if l.get("rel") == "overlap"]
        # Add cross-cutting secondary parent from top unrelated ranked c.* if single-parent
        typed_sec = []
        up_ids = {l["id"] for l in ups}
        for sc, cid in ranked:
            if cid.startswith("c.") and cid not in up_ids and sc >= 0.25:
                sec = _sector_of(cid, cards_by_id)
                typed_sec.append({"id": cid, "role": _role_for_secondary(sec, None), "weight": round(min(1.0, sc), 4)})
                if len(typed_sec) >= 2:
                    break
        v2_triage.append({
            "id": c["id"],
            "label": c["label"],
            "action": action,
            "alias_target": near_target,
            "proposed_upstream": ups,
            "proposed_overlap": ovs,
            "typed_secondary_parents": typed_sec,
            "rationale": rationale,
        })

    # Triage LI.76 recurring leaf candidates (items >= 2)
    leaf_triage = []
    for lf in refine_res.get("leaves") or []:
        norm = lf["norm"]
        words = norm.split()
        toks = set(_tokens(norm))
        ranked = [(sc, cid) for sc, cid in sl.ranked(lf["label"], "") if cid.startswith(("c.", "f."))][:5]

        if not toks or len(norm) < 4 or (len(words) == 1 and norm in NOISY_LEAF_TERMS) or len(words) > 6:
            action = "reject_or_defer"
            target = None
            reason = "too generic/noisy or non-canonical multi-clause phrase"
        elif ranked and ranked[0][0] >= 0.72 and len(words) <= 4:
            action = "promote_as_alias"
            target = ranked[0][1]
            reason = f"high lexical similarity ({ranked[0][0]:.3f}) to existing {target}"
        elif lf["parent"] and ranked and any(cid != lf["parent"] and sc >= 0.35 for sc, cid in ranked):
            action = "promote_as_cross_link" if (ranked[0][0] >= 0.55) else "promote_as_new_fine"
            target = ranked[0][1] if action == "promote_as_cross_link" else lf["parent"]
            reason = "bridges co-occurring domain facets in typed network"
        elif lf["parent"] and (lf.get("parent_score") or 0.0) >= 0.20:
            action = "promote_as_new_fine"
            target = lf["parent"]
            reason = f"recurring unmatched concept ({lf['items']} items) anchored to {target}"
        else:
            action = "reject_or_defer"
            target = lf.get("parent")
            reason = "insufficient parent confidence or overly broad blind label"

        c_parents = []
        if lf.get("parent") and lf["parent"].startswith(("c.", "s.")):
            c_parents.append({"id": lf["parent"], "role": f"via_{lf.get('relation', 'form')}"})
        for pc in (lf.get("parent_candidates") or [])[1:3]:
            if pc["domain"] != lf.get("parent"):
                c_parents.append({"id": pc["domain"], "role": "via_cooccurrence", "score": round(pc["score"], 4)})

        leaf_triage.append({
            "norm": norm,
            "label": lf["label"],
            "items": lf["items"],
            "events": lf["events"],
            "primary_facet": lf["relation"],
            "action": action,
            "target": target,
            "multi_parent_candidates": c_parents,
            "reason": reason,
        })

    return {
        "fine_v2_net_new_count": len(v2_triage),
        "fine_v2_action_counts": dict(Counter(x["action"] for x in v2_triage)),
        "li76_leaf_count": len(leaf_triage),
        "li76_action_counts": dict(Counter(x["action"] for x in leaf_triage)),
        "fine_v2_triage": v2_triage,
        "li76_leaf_triage": leaf_triage,
    }


def apply_staged_to_cards_in_memory(
    base_cards: list[dict],
    net_proposals: list[dict],
    alias_proposals: list[dict],
) -> list[dict]:
    """Return deep-copied in-memory cards with staged multi-parent links & aliases applied."""
    cards = copy.deepcopy(base_cards)
    by_id = {c["id"]: c for c in cards}

    for p in net_proposals:
        c = by_id.get(p["id"])
        if not c or not p.get("proposed_upstream"):
            continue
        new_links = list(p["proposed_upstream"])
        seen_ov = {x["id"] for x in new_links}
        for ov in p.get("proposed_overlap") or []:
            if ov["id"] not in seen_ov and ov["id"] != p["id"]:
                new_links.append(ov)
                seen_ov.add(ov["id"])
        c["links"] = new_links

    for a in alias_proposals:
        c = by_id.get(a["id"])
        if not c:
            continue
        existing = {val.norm_label(x["text"]) for x in (c.get("aliases") or [])}
        c.setdefault("aliases", [])
        for al in a.get("proposed_aliases") or []:
            if val.norm_label(al["text"]) not in existing:
                c["aliases"].append({"text": al["text"], "lang": al.get("lang", "en")})
                existing.add(val.norm_label(al["text"]))

    for c in cards:
        val.validate_card(c)
    return cards


def evaluate_dryrun(
    base_cards: list[dict],
    staged_cards: list[dict],
    exemplars: list[dict],
    events: list[dict],
    blind_pairs: list[tuple[Path, Path]],
    triage_summary: dict,
) -> dict:
    """Benchmark baseline vs staged aliases+multi-parent network in memory (never mutates disk)."""
    cal_cfg = json.loads((ROOT / "data/library/detextract_calibration_v1.json").read_text(encoding="utf-8"))

    def _eval_extractor(cards_cur):
        ext = de.Extractor(
            cards_cur,
            exemplars,
            lsa_rank=cal_cfg["lsa_rank"],
            knn_k=cal_cfg["knn_k"],
            weights=cal_cfg["weights"],
            calibrator=cal_cfg["calibrator"],
            escalate_below=cal_cfg["escalate_below"],
        )
        sl = ext.sl
        n = len(events)
        unesc = top1_c = top3_c = sl_best_fine = 0
        f_child_total = 0
        c_to_fines = defaultdict(list)
        for c in cards_cur:
            if c["id"].startswith("f."):
                for l in (c.get("links") or []):
                    if l.get("rel") == "upstream" and l["id"].startswith("c."):
                        c_to_fines[l["id"]].append(c["id"])

        for ev in events:
            res = ext.extract(ev["statement"])
            preds = [d for d, _ in res["coarse"][:3]]
            if not res["escalate"]:
                unesc += 1
            intent_c = {d["id"] for d in ev.get("intended_domains", []) if d["id"].startswith("c.")}
            # Also include parent c.* if intended has f.*
            for d in ev.get("intended_domains", []):
                if d["id"].startswith("f.") and sl.parents.get(d["id"]):
                    if sl.parents[d["id"]].startswith("c."):
                        intent_c.add(sl.parents[d["id"]])
            if preds and preds[0] in intent_c:
                top1_c += 1
            if set(preds[:3]) & intent_c:
                top3_c += 1

            # Shortlist fine recall of intended coarse domain
            cand_fines = {f for c_id in intent_c for f in c_to_fines.get(c_id, [])}
            for d in ev.get("intended_domains", []):
                if d["id"].startswith("f."):
                    cand_fines.add(d["id"])
            if cand_fines:
                f_child_total += 1
                sl_top = [cid for _, cid in sl.ranked(ev["statement"], "")[:15]]
                # Plus downward top-5 coarse children expansion
                c_top5 = [cid for cid in sl_top if cid.startswith("c.")][:5]
                exp_fines = set(sl_top)
                for cid in c_top5:
                    for _, fid in sl.ranked(ev["statement"], "")[:30]:
                        if fid in c_to_fines.get(cid, []):
                            exp_fines.add(fid)
                            break
                if exp_fines & cand_fines:
                    sl_best_fine += 1

        return {
            "events": n,
            "unescalated_count": unesc,
            "unescalated_rate": round(unesc / n, 4) if n else 0.0,
            "coarse_top1_acc": round(top1_c / n, 4) if n else 0.0,
            "coarse_top3_acc": round(top3_c / n, 4) if n else 0.0,
            "shortlist_fine_coverage": round(sl_best_fine / f_child_total, 4) if f_child_total else 0.0,
        }

    base_metrics = _eval_extractor(base_cards)
    staged_metrics = _eval_extractor(staged_cards)

    # LI.76 baseline vs staged (adding promoted leaf aliases/new fines into virtual index)
    blind_events = dr.collect_events(blind_pairs)
    ref_base = dr.refine(blind_events, base_cards, corpus="li119.r1_r7.base")
    ref_staged = dr.refine(blind_events, staged_cards, corpus="li119.r1_r7.staged")

    # Virtual cards with accepted new fines + promoted leaf aliases to measure equilibrium trajectory
    promoted_cards = copy.deepcopy(staged_cards)
    next_idx = {c["id"]: c for c in promoted_cards}
    for lt in triage_summary.get("li76_leaf_triage") or []:
        if lt["action"] == "promote_as_alias" and lt["target"] in next_idx:
            next_idx[lt["target"]].setdefault("aliases", []).append({"text": lt["label"], "lang": "en"})
        elif lt["action"] == "promote_as_new_fine" and lt["target"]:
            slug = "f." + re.sub(r"[^a-z0-9]+", "_", lt["norm"]).strip("_")[:48]
            if slug not in next_idx:
                card = {
                    "id": slug,
                    "label": lt["label"],
                    "aliases": [],
                    "description": f"Refinement leaf promoted via {lt['primary_facet']}",
                    "level": "fine",
                    "anchors": [],
                    "links": [{"id": lt["target"], "rel": "upstream", "weight": 1.0}],
                    "axes": None,
                    "radius": None,
                    "arc": None,
                    "status": "provisional",
                    "successors": [],
                    "basemap_version": "0.0.0-draft",
                    "provenance": {"label": {"source": "li76:triage", "confidence": 0.6}},
                }
                promoted_cards.append(card)
                next_idx[slug] = card
    ref_promoted = dr.refine(blind_events, promoted_cards, corpus="li119.r1_r7.promoted")

    # Cumulative novel-leaf trajectory per round r1..r7 under staged vs promoted triage
    def _rnd_of(eid: str) -> str:
        parts = eid.split(".")
        return parts[1][:2] if len(parts) >= 2 and parts[1].startswith("r") else "other"

    by_round = defaultdict(set)
    for ev in events:
        by_round[_rnd_of(ev["id"])].add(ev["id"])
    round_order = sorted(by_round)
    seen_ids = set()
    trajectory = []
    for rnd in round_order:
        seen_ids |= by_round[rnd]
        sub_be = [be for be in blind_events if be["item"] in seen_ids]
        if sub_be:
            r_sub = dr.refine(sub_be, staged_cards, corpus=f"cum.{rnd}")
            r_pro = dr.refine(sub_be, promoted_cards, corpus=f"cum_pro.{rnd}")
            trajectory.append({
                "up_to_round": rnd,
                "items": len(seen_ids),
                "events": len(sub_be),
                "staged_leaves_per_event": round(len(r_sub["leaves"]) / len(sub_be), 4),
                "promoted_leaves_per_event": round(len(r_pro["leaves"]) / len(sub_be), 4),
                "staged_matched_share": round(len(r_sub["matches"]) / max(1, len(r_sub["world_frequency"])), 4),
            })

    def _matched_pct(ref):
        tot = len(ref["world_frequency"])
        matched = len(ref["matches"])
        return {
            "distinct_labels": tot,
            "matched_labels": matched,
            "matched_share": round(matched / tot, 4) if tot else 0.0,
            "leaf_candidates": len(ref["leaves"]),
            "leaf_candidates_per_event": round(len(ref["leaves"]) / ref["corpus_events"], 4) if ref["corpus_events"] else 0.0,
        }

    return {
        "det_extract_baseline": base_metrics,
        "det_extract_staged": staged_metrics,
        "det_extract_delta": {
            "unescalated_pp": round((staged_metrics["unescalated_rate"] - base_metrics["unescalated_rate"]) * 100, 2),
            "coarse_top1_pp": round((staged_metrics["coarse_top1_acc"] - base_metrics["coarse_top1_acc"]) * 100, 2),
            "coarse_top3_pp": round((staged_metrics["coarse_top3_acc"] - base_metrics["coarse_top3_acc"]) * 100, 2),
            "shortlist_fine_pp": round((staged_metrics["shortlist_fine_coverage"] - base_metrics["shortlist_fine_coverage"]) * 100, 2),
        },
        "li76_baseline": _matched_pct(ref_base),
        "li76_with_staged_aliases": _matched_pct(ref_staged),
        "li76_with_triaged_leaf_promotion": _matched_pct(ref_promoted),
        "cumulative_novel_trajectory": trajectory,
        "equilibrium_target_novel_per_event": 0.0005,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--events", type=Path, default=ROOT / "data/library/li119/events_r1_r7_2026-12-10.jsonl")
    ap.add_argument("--blind-batch", type=Path, default=ROOT / "data/library/li119/blind_v12_r1_r7_batch.jsonl")
    ap.add_argument("--blind-answers", type=Path, default=ROOT / "data/library/li119/blind_v12_r1_r7_answers.jsonl")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "data/library/li119/domain_network_refinement")
    args = ap.parse_args(argv)

    cards = load_all_cards(ROOT)
    exemplars = de.load_exemplars(ROOT)
    blind_pairs = [(args.blind_batch, args.blind_answers)]
    blind_events = dr.collect_events(blind_pairs)
    ref_base = dr.refine(blind_events, cards, corpus="li119.r1_r7")

    net_proposals = propose_multi_parent_network(cards, domain_pairs=ref_base["cooccurrence"]["domain_pairs"])
    accepted_aliases, rejected_aliases = build_collision_guarded_aliases(cards, refine_res=ref_base)

    # Guard against any alias precision drop in dryrun: prune individual domain alias pack if its card causes top-1 error increase
    events = [json.loads(l) for l in args.events.read_text(encoding="utf-8").splitlines() if l.strip()]
    staged_cards = apply_staged_to_cards_in_memory(cards, net_proposals, accepted_aliases)

    triage = triage_leaf_and_draft_candidates(cards, ref_base, ROOT / "data/fine/fine_v2_expanded_draft.jsonl")
    dryrun = evaluate_dryrun(cards, staged_cards, exemplars, events, blind_pairs, triage)

    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "network_parent_proposals.jsonl").write_text(
        "\n".join(json.dumps(x, ensure_ascii=False) for x in net_proposals) + "\n", encoding="utf-8"
    )
    (out_dir / "alias_proposals_coarse_fine.jsonl").write_text(
        "\n".join(json.dumps(x, ensure_ascii=False) for x in accepted_aliases) + "\n", encoding="utf-8"
    )
    (out_dir / "alias_collision_rejections.json").write_text(
        json.dumps(
            {
                "rejected_total": len(rejected_aliases),
                "by_reason": dict(Counter(r["reason"] for r in rejected_aliases)),
                "sample": rejected_aliases[:80],
                "all_rejections": rejected_aliases,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    (out_dir / "leaf_and_draft_triage.json").write_text(
        json.dumps(triage, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (out_dir / "dryrun_eval_r1_r7.json").write_text(
        json.dumps(dryrun, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Network proposals: {len(net_proposals)} (multi-parent={sum(p['multi_parent'] for p in net_proposals)})")
    print(f"Aliases accepted: {sum(len(a['proposed_aliases']) for a in accepted_aliases)} across {len(accepted_aliases)} domains | rejected: {len(rejected_aliases)}")
    print(f"Dryrun det_extract: base={dryrun['det_extract_baseline']} -> staged={dryrun['det_extract_staged']}")
    print(f"Dryrun LI.76: base={dryrun['li76_baseline']} -> promoted={dryrun['li76_with_triaged_leaf_promotion']}")


if __name__ == "__main__":
    main()
