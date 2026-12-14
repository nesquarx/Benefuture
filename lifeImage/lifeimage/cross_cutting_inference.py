"""Universal non-spatial cross-cutting domain inference & event-implication mining (LI.133).

Answers the universal question across ALL human life & social interaction domains
(caregiving, social relations, civic/legal, workplace/commerce, leisure/health,
harm/recovery, academic disciplines, and languages/regions):
  "Given this sentence is true as stated, what are ALL domains we may infer
   this entity has gained knowledge, skill, or experience about?"

Decouples 2D spatial basemap placement (`upstream`, `overlap`) from non-spatial
cross-cutting relational links (`via_content`, `via_purpose`, `via_setting`,
`via_competence`, and event-mined `implies_experience`).
"""
from __future__ import annotations

import math
import re
from collections import defaultdict
from typing import Any

from . import epistemic_placement as ep
from . import regional_geography as rg
from .validate import norm_label

_STOP_TOKENS = frozenset({
    "and", "the", "for", "with", "into", "from", "study", "studies", "science",
    "sciences", "work", "activity", "activities", "practice", "research", "field",
})

_LINGUISTICS_INVARIANT_RX = re.compile(
    r"(?<!neuro[-_])\b(?:language|languages|linguist\w*|dialect\w*|philolog\w*|phonolog\w*|"
    r"lexicolog\w*|etymolog\w*|semiotic\w*|narratolog\w*|bilingual\w*|translation)\b",
    re.I,
)


def _tp(target_id: str, rel: str = "via_content", weight: float = 0.5, confidence: float = 0.85) -> dict[str, Any]:
    return {
        "id": target_id,
        "rel": rel,
        "weight": round(float(weight), 4),
        "confidence": round(float(confidence), 4),
    }


def _tokens(text: str) -> set[str]:
    return {t for t in norm_label(text).split() if len(t) >= 3 and t not in _STOP_TOKENS}


def _build_event_neighbor_map(event_edges: list[dict[str, Any]] | None) -> dict[str, list[tuple[str, float]]]:
    nbrs: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for e in event_edges or []:
        src = str(e.get("source") or "")
        dst = str(e.get("target") or "")
        if src and dst and src != dst:
            nbrs[src].append((dst, float(e.get("confidence") or e.get("weight") or 0.7)))
    return nbrs


def shortlist_cross_cutting_neighbors(
    cand: dict[str, Any],
    fine_cards: list[dict[str, Any]],
    local_proposals: list[dict[str, Any]],
    *,
    event_edges: list[dict[str, Any]] | None = None,
    limit: int = 12,
) -> list[dict[str, Any]]:
    """Rank existing `f.*` domains via lexical/alias overlap, seeded regions, and event co-activation."""
    cand_id = str(cand.get("id") or "")
    blob = " ".join(
        str(x)
        for x in (
            cand_id,
            cand.get("label") or "",
            cand.get("description") or "",
            " ".join(cand.get("keyword_parents") or []),
        )
    )
    q_toks = _tokens(blob)

    boosts: dict[str, float] = {}
    for rid in rg.match_seeded_regions(blob):
        boosts[rid] = max(boosts.get(rid, 0.0), 3.6)
        boosts["f.regional_socio_ethno_political_geography"] = max(
            boosts.get("f.regional_socio_ethno_political_geography", 0.0), 2.4
        )
    if _LINGUISTICS_INVARIANT_RX.search(blob):
        boosts["f.language_linguistics"] = max(boosts.get("f.language_linguistics", 0.0), 3.2)

    ev_nbrs = _build_event_neighbor_map(event_edges)
    for dst, w in ev_nbrs.get(cand_id, []):
        if dst.startswith("f."):
            boosts[dst] = max(boosts.get(dst, 0.0), 2.0 + 2.0 * min(1.0, w))

    by_id: dict[str, dict[str, Any]] = {}
    for card in fine_cards:
        did = str(card.get("id") or "")
        if not did.startswith("f."):
            continue
        aliases = [
            a["text"] if isinstance(a, dict) else str(a)
            for a in (card.get("aliases") or [])
            if (a.get("text") if isinstance(a, dict) else a)
        ]
        by_id[did] = {"id": did, "label": str(card.get("label") or did), "aliases": aliases[:5]}

    for prop in local_proposals:
        if prop.get("kind") not in ("fine_domain", "accept_new_fine"):
            continue
        did = str(prop.get("domain_id") or "")
        if not did.startswith("f."):
            continue
        aliases = [
            a["text"] if isinstance(a, dict) else str(a)
            for a in (prop.get("aliases") or [])
            if (a.get("text") if isinstance(a, dict) else a)
        ]
        if did not in by_id:
            by_id[did] = {"id": did, "label": str(prop.get("name") or did), "aliases": aliases[:5]}

    scored: list[tuple[float, str, dict[str, Any]]] = []
    for did, entry in by_id.items():
        if did == cand_id:
            continue
        score = boosts.get(did, 0.0)
        entry_blob = " ".join([entry["label"], *entry["aliases"]])
        e_toks = _tokens(entry_blob)
        overlap = len(q_toks & e_toks)
        if overlap:
            score += overlap * 1.5
        if score == 0.0 and q_toks and e_toks:
            stem_hits = sum(
                1
                for qt in q_toks
                if len(qt) >= 5 and any(et.startswith(qt[:5]) or qt.startswith(et[:5]) for et in e_toks if len(et) >= 5)
            )
            score += stem_hits * 0.9
        # Event co-activation via matched keyword parent `c.*` -> `f.*` or transitive hits
        for kp in cand.get("keyword_parents") or []:
            for dst, w in ev_nbrs.get(str(kp), []):
                if dst == did:
                    score += 1.2 * min(1.0, w)
        if score > 0.0:
            scored.append((score, did, entry))

    scored.sort(key=lambda x: (-x[0], x[1]))
    return [item[2] for item in scored[:limit]]


def _build_upstream_map(
    cards_by_id: dict[str, dict[str, Any]],
    local_proposals: list[dict[str, Any]] | None = None,
) -> dict[str, set[str]]:
    up_map: dict[str, set[str]] = defaultdict(set)
    for did, card in cards_by_id.items():
        for lk in card.get("links") or []:
            if lk.get("rel") == "upstream" and lk.get("id"):
                up_map[did].add(str(lk["id"]))
    for p in local_proposals or []:
        did = str(p.get("domain_id") or "")
        if did:
            up_map[did].update(str(k) for k in (p.get("upstream") or {}) if k)
    return up_map


def mine_event_implication_edges(
    events: list[dict[str, Any]],
    known_ids: set[str],
    *,
    clf: Any = None,
    cards_by_id: dict[str, dict[str, Any]] | None = None,
    local_proposals: list[dict[str, Any]] | None = None,
    min_support: int = 2,
    min_cond_prob: float = 0.25,
    min_lift: float = 1.4,
    max_per_source: int = 6,
) -> list[dict[str, Any]]:
    """Discover directional non-spatial `implies_experience` edges from event co-activation."""
    cards_by_id = cards_by_id or {}
    props_by_id = {str(p.get("domain_id")): p for p in (local_proposals or []) if p.get("domain_id")}
    up_map = _build_upstream_map(cards_by_id, local_proposals)

    ep_cache: dict[str, dict[str, Any]] = {}

    def _ep_meta(did: str) -> dict[str, Any]:
        if did not in ep_cache:
            card = cards_by_id.get(did) or {}
            prop = props_by_id.get(did) or {}
            name = str(card.get("label") or prop.get("name") or did)
            ups = sorted(up_map.get(did, set()))
            ep_cache[did] = ep.classify_epistemic_domain(
                did,
                name,
                ups,
                note=str(card.get("description") or prop.get("source_candidate_label") or ""),
            )
        return ep_cache[did]

    src_counts: dict[str, int] = defaultdict(int)
    dst_counts: dict[str, int] = defaultdict(int)
    pair_counts: dict[tuple[str, str], int] = defaultdict(int)
    n_events = 0
    prepared: list[tuple[list[str], str, list[str], str, set[str]]] = []

    for ev in events:
        if not isinstance(ev, dict):
            continue
        stmt = str(ev.get("canonical_statement") or ev.get("statement") or "").strip()
        if not stmt:
            continue

        # Collect primary source domains `A`
        explicit_doms = [
            str(d.get("domain_id") or d.get("id") or "")
            for d in (ev.get("domains") or [])
            if isinstance(d, dict) and (d.get("domain_id") or d.get("id"))
        ]
        ev_did = str(ev.get("domain_id") or "")
        ev_ups = [str(k) for k in (ev.get("upstream") or {}) if k]
        sources: list[str] = []
        if ev_did and ev_did in known_ids:
            sources.append(ev_did)
        for d in explicit_doms:
            if d in known_ids and d not in sources:
                sources.append(d)
        if not sources and ev_ups:
            for u in ev_ups[:1]:
                if u in known_ids:
                    sources.append(u)
        if not sources:
            continue

        # Collect implied / co-activated target domains `B`
        targets: set[str] = set()
        for imp in ev.get("implied_domains") or []:
            sid = str(imp)
            if sid in known_ids:
                targets.add(sid)
        for d in explicit_doms:
            if d in known_ids and d != ev_did:
                targets.add(d)
        if len(sources) > 1:
            for d in sources[1:]:
                if d in known_ids:
                    targets.add(d)
        prepared.append((sources, ev_did, ev_ups, stmt, targets))

    if clf is not None and prepared:
        vec = getattr(clf, "vectorizer", None)
        coef_m = getattr(clf, "_coef_matrix", None)
        inter_v = getattr(clf, "_intercept_vec", None)
        classes = getattr(clf, "classes_", None)
        exact_m = getattr(clf, "exact_matcher", None)
        if vec is not None and coef_m is not None and inter_v is not None and classes:
            import numpy as np
            from scipy.special import expit

            chunk = 256
            for i0 in range(0, len(prepared), chunk):
                batch = prepared[i0 : i0 + chunk]
                X = vec.transform([b[3] for b in batch])
                probs_mat = expit((X @ coef_m.T).toarray() + inter_v)
                for row_i, (_, _, _, stmt, targets) in enumerate(batch):
                    exact_scores = exact_m.match(stmt) if exact_m is not None else {}
                    row_p = probs_mat[row_i]
                    top_idx = np.argpartition(row_p, -min(16, len(classes)))[-min(16, len(classes)):]
                    lr_scores = {classes[j]: float(row_p[j]) for j in top_idx if row_p[j] >= 0.45}
                    for did in set(exact_scores) | set(lr_scores):
                        if did not in known_ids:
                            continue
                        e = exact_scores.get(did, 0.0)
                        l = lr_scores.get(did, 0.0)
                        sc = 1.0 - (1.0 - 0.92 * e) * (1.0 - 0.85 * l)
                        if e > 0.5 and l > 0.25:
                            sc = min(0.97, sc + 0.08)
                        if sc >= 0.55:
                            targets.add(did)
        else:
            for _, _, _, stmt, targets in prepared:
                try:
                    pred = clf.predict_domains(stmt, top_k=8)
                    for item in pred.get("ranked") or []:
                        did = str(item.get("id") or "")
                        sc = float(item.get("score") or 0.0)
                        if did in known_ids and sc >= 0.55:
                            targets.add(did)
                except Exception:
                    pass

    for sources, ev_did, ev_ups, _, targets in prepared:
        n_events += 1
        ev_src_set = set(sources)
        for s in ev_src_set:
            src_counts[s] += 1
        all_dst_ev = set(targets) | ev_src_set
        for d in all_dst_ev:
            dst_counts[d] += 1

        for s in ev_src_set:
            s_ups = up_map.get(s, set()) | set(ev_ups if s == ev_did else ())
            s_ep = _ep_meta(s)
            is_isolated = s_ep["epistemic_class"] in {"pseudoscience_cultural_belief", "fictional_speculative"}
            for t in all_dst_ev:
                if t == s or t in s_ups or s in up_map.get(t, set()):
                    continue
                if is_isolated and t in (ep.ALL_SCIENCE_SECTOR_COARSE_IDS | {"c.medical_care", "c.healthcare_work", "c.legal_profession", "c.legal_system"}):
                    continue
                if s_ep["epistemic_class"] == "cultural_religious_belief" and t in ep.EXPERIMENTAL_SCIENCE_COARSE_IDS:
                    continue
                pair_counts[(s, t)] += 1

    if n_events == 0:
        return []

    by_source: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for (src, dst), cnt in pair_counts.items():
        if cnt < min_support:
            continue
        scnt = src_counts[src]
        dcnt = dst_counts[dst]
        if scnt <= 0 or dcnt <= 0:
            continue
        cond_prob = cnt / scnt
        base_prob = dcnt / n_events
        lift = cond_prob / max(1e-9, base_prob)
        if cond_prob < min_cond_prob or lift < min_lift:
            continue
        # Calibrated confidence in (0.40, 0.92)
        sup_factor = min(1.0, math.log1p(cnt) / math.log1p(12))
        conf = round(min(0.92, max(0.42, 0.38 + 0.34 * cond_prob + 0.22 * sup_factor)), 4)
        by_source[src].append({
            "source": src,
            "target": dst,
            "rel": "implies_experience",
            "weight": round(min(1.0, max(0.05, cond_prob)), 4),
            "confidence": conf,
            "status": "event_inferred",
            "spatial_layout": False,
            "support_count": cnt,
            "conditional_prob": round(cond_prob, 4),
            "lift": round(lift, 3),
        })

    out: list[dict[str, Any]] = []
    for src in sorted(by_source):
        ranked = sorted(by_source[src], key=lambda e: (-e["confidence"], -e["lift"], e["target"]))
        out.extend(ranked[:max_per_source])
    return out


def enrich_cross_cutting_sidelinks(
    domain_id: str,
    name: str,
    upstream: dict[str, float] | None,
    *,
    note: str = "",
    known_ids: set[str] | None = None,
    existing_typed_parents: list[dict[str, Any]] | None = None,
    event_edges: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Enrich `typed_parents` with non-spatial cross-cutting sidelinks & event-inferred edges."""
    up_map = {str(k): float(v) for k, v in (upstream or {}).items() if float(v) > 0}
    up_ids = set(up_map)
    existing = [dict(tp) for tp in (existing_typed_parents or []) if isinstance(tp, dict) and tp.get("id")]
    ep_meta = ep.classify_epistemic_domain(domain_id, name, up_map, note=note)

    if ep_meta["epistemic_class"] in {"pseudoscience_cultural_belief", "fictional_speculative"}:
        out: list[dict[str, Any]] = []
        seen: set[str] = set()
        for tp in existing:
            tid = str(tp["id"])
            if tid not in seen and tid != domain_id:
                seen.add(tid)
                out.append(tp)
        fallback_ids = (
            ("c.cultural_identity", "c.spirituality", "c.folk_belief", "c.religion_worship")
            if ep_meta["epistemic_class"] == "pseudoscience_cultural_belief"
            else ("c.creative_writing", "c.reading", "c.film_tv_video", "c.games_play")
        )
        for fid in fallback_ids:
            if fid in up_ids or fid in seen or fid == domain_id:
                continue
            if known_ids is not None and fid not in known_ids:
                continue
            seen.add(fid)
            out.append(_tp(fid, "via_content", 0.45, 0.8))
            if len([t for t in out if t["id"] not in up_ids]) >= 2:
                break
        return out

    blob = f"{domain_id or ''} {name or ''} {note or ''}".lower()
    suggestions: list[tuple[str, str, float, float]] = []

    # Data-driven seeded region detection
    matched_regions = rg.match_seeded_regions(blob)
    for rid in matched_regions[:2]:
        suggestions.append((rid, "via_content", 0.72, 0.90))
    if matched_regions:
        suggestions.append(("c.geography_science", "via_setting", 0.52, 0.86))

    # Minimal linguistic invariant: language/dialect/philology implies linguistics
    if _LINGUISTICS_INVARIANT_RX.search(blob):
        suggestions.append(("c.linguistics_literature", "via_content", 0.65, 0.89))
        suggestions.append(("f.language_linguistics", "via_content", 0.60, 0.88))

    # Event-mined directional implications
    for ev_edge in event_edges or []:
        if str(ev_edge.get("source") or "") != domain_id:
            continue
        conf = float(ev_edge.get("confidence") or 0.0)
        tid = str(ev_edge.get("target") or "")
        if conf >= 0.72 and tid and tid not in up_ids and tid != domain_id:
            suggestions.append((tid, "via_content", float(ev_edge.get("weight") or 0.5), conf))

    out = []
    seen = set()
    for tp in existing:
        tid = str(tp.get("id") or "")
        if tid and tid not in seen and tid != domain_id:
            seen.add(tid)
            out.append(tp)

    for tid, rel, w, conf in suggestions:
        if tid in seen or tid in up_ids or tid == domain_id:
            continue
        if known_ids is not None and tid not in known_ids:
            continue
        seen.add(tid)
        out.append(_tp(tid, rel, w, conf))

    return out
