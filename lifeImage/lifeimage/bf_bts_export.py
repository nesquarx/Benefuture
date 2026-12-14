"""Benefuture Initial Domain Graph & 4-Layer BTS Schema Exporter (LI.133).

Exports:
1. `bf_domain_graph_v1.json`: typed multi-parent Domain Graph (`s.*`, `c.*`, `f.*` + agreed
   provisional proposals) preserving `DESIGN.md` L22 multiple-parent relations (`upstream`,
   `via_content`, `via_purpose`, `via_setting`, `via_competence`, `overlap`) with strict
   acyclic containment check on `upstream` and calibrated confidences in `(0, 1)`.
2. `bf_bts_templates_v1.jsonl`: 4-layer Behavioural Transaction Substrate (BTS) records:
   - Layer 1: `domain_memberships` obeying Lean `8.156` per-relation partition of unity (`sum(w) == 1.0`)
   - Layer 2: `participants` with LI.135 weighted `agency_mix` (`sum(w) == 1.0`)
   - Layer 3: `rarity_and_provenance` (`share_pure`, `rarity_tier`, `frequency`, `duration`, `sources`, `confidence`)
   - Layer 4: `event_links` (multi-parent structural trace & optional decomposition/part links)
"""
from __future__ import annotations

import json
import math
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

from . import bank_v4_overlay as b4o
from . import epistemic_placement as ep
from .multi_event_decompose import VALID_EVENT_RELATIONS
from .render.basemap import load_cards, load_fine

ROOT = Path(__file__).resolve().parents[1]
VALID_RELATIONS = ("form", "content", "outcome", "setting", "competence", "impacted")
TYPED_EDGE_RELS = ("upstream", "via_content", "via_purpose", "via_setting", "via_competence", "overlap", "implies_experience")
SPATIAL_EDGE_RELS = frozenset({"upstream", "overlap"})


def _clamp_conf(val: float | None, default: float = 0.85) -> float:
    if val is None or isinstance(val, bool) or not isinstance(val, (int, float)):
        return default
    return round(min(0.985, max(0.015, float(val))), 4)


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _normalize_partition(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return copy of domain membership items with weights summing strictly to 1.0."""
    if not entries:
        return []
    tot = math.fsum(max(1e-9, float(e["weight"])) for e in entries)
    normed: list[dict[str, Any]] = []
    for e in entries:
        item = dict(e)
        item["weight"] = round(max(1e-9, float(e["weight"])) / tot, 6)
        item["confidence"] = _clamp_conf(item.get("confidence"), 0.82)
        normed.append(item)
    diff = round(1.0 - math.fsum(x["weight"] for x in normed), 6)
    if abs(diff) > 0:
        max_idx = max(range(len(normed)), key=lambda i: normed[i]["weight"])
        normed[max_idx]["weight"] = round(normed[max_idx]["weight"] + diff, 6)
    return normed


def check_upstream_acyclic(nodes: list[dict], edges: list[dict]) -> list[str]:
    """Verify `upstream` edges (child -> parent) form a strict DAG; return cycle node IDs if any."""
    in_deg: dict[str, int] = {n["id"]: 0 for n in nodes}
    adj: dict[str, list[str]] = defaultdict(list)
    node_ids = set(in_deg)
    for e in edges:
        if e.get("rel") != "upstream":
            continue
        src, dst = e.get("source"), e.get("target")
        if src in node_ids and dst in node_ids and src != dst:
            adj[src].append(dst)
            in_deg[dst] += 1
    q = deque([nid for nid, deg in in_deg.items() if deg == 0])
    visited = 0
    while q:
        cur = q.popleft()
        visited += 1
        for nxt in adj[cur]:
            in_deg[nxt] -= 1
            if in_deg[nxt] == 0:
                q.append(nxt)
    if visited == len(node_ids):
        return []
    return sorted(nid for nid, deg in in_deg.items() if deg > 0)


def export_domain_graph(
    root: Path = ROOT,
    *,
    include_provisional: bool = True,
    local_proposals_path: Path | None = None,
    event_implication_edges: list[dict[str, Any]] | None = None,
    event_implications_path: Path | None = None,
) -> dict[str, Any]:
    """Build Benefuture Initial Domain Graph JSON (`bf_domain_graph_v1`)."""
    root = Path(root)
    coarse = load_cards(root / "data/coarse/seed_v3.jsonl")
    fine = load_fine(root / "data/fine/fine_v1.jsonl")

    nodes_by_id: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []
    seen_edges: set[tuple[str, str, str]] = set()

    def add_edge(
        src: str,
        dst: str,
        rel: str,
        weight: float,
        conf: float,
        status: str = "canonical",
        extra: dict[str, Any] | None = None,
    ) -> None:
        if src == dst or rel not in TYPED_EDGE_RELS:
            return
        key = (src, dst, rel)
        if key in seen_edges:
            return
        seen_edges.add(key)
        edge_obj: dict[str, Any] = {
            "source": src,
            "target": dst,
            "rel": rel,
            "weight": round(max(1e-6, min(1.0, float(weight))), 6),
            "confidence": _clamp_conf(conf, 0.85),
            "status": status,
            "spatial_layout": rel in SPATIAL_EDGE_RELS,
        }
        if extra:
            edge_obj.update(extra)
        edges.append(edge_obj)

    for card in coarse + fine:
        did = card["id"]
        card_up = {lk["id"]: float(lk.get("weight") or 1.0) for lk in (card.get("links") or []) if lk.get("rel") == "upstream"}
        ep_meta = ep.classify_epistemic_domain(did, card.get("label", did), card_up, note=card.get("description") or "")
        nodes_by_id[did] = {
            "id": did,
            "label": card.get("label", did),
            "level": card.get("level", "sector" if did.startswith("s.") else "coarse"),
            "status": "canonical",
            "aliases": list(card.get("aliases") or []),
            "description": card.get("description") or "",
            "radius_composite": (card.get("radius") or {}).get("composite"),
            "confidence": _clamp_conf(card.get("confidence"), 0.90),
            **ep_meta,
        }

    for card in coarse + fine:
        src = card["id"]
        for lk in card.get("links") or []:
            dst = lk.get("id")
            rel = lk.get("rel", "overlap")
            if dst in nodes_by_id and rel in TYPED_EDGE_RELS:
                add_edge(src, dst, rel, float(lk.get("weight") or 1.0), lk.get("confidence", 0.85), "canonical")

    if include_provisional:
        prop_sources = [_read_jsonl(root / "data/library/li130/promotion_proposals.jsonl")]
        if local_proposals_path is not None and Path(local_proposals_path).exists():
            prop_sources.append(_read_jsonl(Path(local_proposals_path)))
        provisional_edge_specs: list[tuple[str, dict[str, Any], float]] = []
        # Pass 1: register all provisional nodes and alias attachments before emitting edges
        # so provisional-to-provisional edges (e.g. f.tibetology -> f.region_tibet) are preserved.
        for rows in prop_sources:
            for p in rows:
                kind = p.get("kind")
                if kind == "alias" and p.get("alias_target") in nodes_by_id:
                    target_node = nodes_by_id[p["alias_target"]]
                    name = p.get("name")
                    if name and name not in target_node["aliases"]:
                        target_node["aliases"].append(name)
                    continue
                if kind not in ("fine_domain", "accept_new_fine"):
                    continue
                did = p.get("domain_id")
                if not did or did in nodes_by_id:
                    continue
                vconf = _clamp_conf(p.get("verdict_confidence"), 0.72)
                ep_res = ep.enforce_epistemic_placement(
                    did,
                    str(p.get("name") or did),
                    p.get("upstream") or {},
                    note=str(p.get("source_candidate_label") or ""),
                    typed_parents=p.get("typed_parents") or [],
                    field=p.get("field"),
                    track=p.get("track"),
                )
                nodes_by_id[did] = {
                    "id": did,
                    "label": p.get("name") or did,
                    "level": "fine",
                    "status": "provisional",
                    "aliases": list(p.get("aliases") or []),
                    "description": p.get("source_candidate_label") or "",
                    "field": ep_res["field"],
                    "track": ep_res["track"],
                    "confidence": vconf,
                    "epistemic_class": ep_res["epistemic_class"],
                    "angle_group": ep_res["angle_group"],
                    "contributes_to_progress": ep_res["contributes_to_progress"],
                    "requires_experimental_rigor": ep_res["requires_experimental_rigor"],
                }
                provisional_edge_specs.append((did, ep_res, vconf))

        # Pass 2: emit all provisional upstream & typed_parents edges
        for did, ep_res, vconf in provisional_edge_specs:
            for pid, w in ep_res["upstream"].items():
                if pid in nodes_by_id:
                    add_edge(did, pid, "upstream", float(w), vconf, "provisional")
            for tp in ep_res["typed_parents"]:
                pid = tp.get("id")
                rel = tp.get("rel")
                if pid in nodes_by_id and rel in TYPED_EDGE_RELS:
                    add_edge(did, pid, rel, float(tp.get("weight") or 0.5), tp.get("confidence", vconf), "provisional")

    imp_rows = list(event_implication_edges or [])
    if event_implications_path is not None and Path(event_implications_path).exists():
        imp_rows.extend(_read_jsonl(Path(event_implications_path)))
    for ie in imp_rows:
        src = str(ie.get("source") or "")
        dst = str(ie.get("target") or "")
        if src in nodes_by_id and dst in nodes_by_id and src != dst:
            extra = {k: ie[k] for k in ("support_count", "conditional_prob", "lift") if k in ie}
            add_edge(
                src,
                dst,
                "implies_experience",
                float(ie.get("weight") or 0.5),
                float(ie.get("confidence") or 0.72),
                str(ie.get("status") or "event_inferred"),
                extra=extra,
            )

    nodes = [nodes_by_id[k] for k in sorted(nodes_by_id)]
    cycles = check_upstream_acyclic(nodes, edges)
    if cycles:
        raise ValueError(f"upstream DAG cycle detected involving: {cycles[:10]}")

    rel_counts: dict[str, int] = defaultdict(int)
    non_spatial_edges = 0
    event_inferred_edges = 0
    for e in edges:
        rel_counts[e["rel"]] += 1
        if not e.get("spatial_layout"):
            non_spatial_edges += 1
        if e.get("status") == "event_inferred" or e["rel"] == "implies_experience":
            event_inferred_edges += 1
    ep_counts: dict[str, int] = defaultdict(int)
    angle_counts: dict[str, int] = defaultdict(int)
    for n in nodes:
        ep_counts[str(n.get("epistemic_class") or "unknown")] += 1
        angle_counts[str(n.get("angle_group") or "unknown")] += 1

    return {
        "schema_version": "bf_domain_graph_v1",
        "stats": {
            "total_nodes": len(nodes),
            "canonical_nodes": sum(1 for n in nodes if n["status"] == "canonical"),
            "provisional_nodes": sum(1 for n in nodes if n["status"] == "provisional"),
            "total_edges": len(edges),
            "non_spatial_edges": non_spatial_edges,
            "event_inferred_edges": event_inferred_edges,
            "edge_counts_by_rel": dict(sorted(rel_counts.items())),
            "epistemic_class_counts": dict(sorted(ep_counts.items())),
            "angle_group_counts": dict(sorted(angle_counts.items())),
            "upstream_acyclic": True,
        },
        "nodes": nodes,
        "edges": edges,
    }


def event_to_bts_record(event: dict[str, Any]) -> dict[str, Any]:
    """Convert a v4 bank entry OR extracted profile event dict into a 4-layer BTS record."""
    eid = event.get("id") or event.get("task_id") or event.get("bank_id")
    raw_doms = event.get("domains") or []

    # Group domains either by explicit `rel` (extracted format) or default ("form", "content") for bank v4 entries
    coarse_by_rel: dict[str, list[dict[str, Any]]] = defaultdict(list)
    fine_by_rel: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen_did_rel: set[tuple[str, str]] = set()

    for d in [*(event.get("domains") or []), *(event.get("fine_domains") or [])]:
        if not isinstance(d, dict):
            continue
        did = d.get("domain") or d.get("id")
        if not did:
            continue
        w = float(d.get("weight") or 1.0)
        ch = d.get("channel") or "doing"
        cf = _clamp_conf(d.get("confidence"), 0.82)
        rels = [d["rel"]] if d.get("rel") in VALID_RELATIONS else ["form", "content"]
        target = fine_by_rel if did.startswith("f.") else coarse_by_rel
        for rel in rels:
            if (did, rel) in seen_did_rel:
                continue
            seen_did_rel.add((did, rel))
            target[rel].append({"domain_id": did, "weight": w, "channel": ch, "confidence": cf})

    # If an extracted event only mapped fine domains cleanly or only coarse, ensure primary domain_memberships is populated
    primary_raw = coarse_by_rel if coarse_by_rel else fine_by_rel
    domain_memberships = {rel: _normalize_partition(lst) for rel, lst in sorted(primary_raw.items()) if lst}
    fine_memberships = {rel: _normalize_partition(lst) for rel, lst in sorted(fine_by_rel.items()) if lst}

    # Layer 2: Participants + LI.135 agency_mix
    participants: list[dict[str, Any]] = []
    if event.get("roles"):
        for idx, r in enumerate(event["roles"]):
            mix = r.get("agency_mix") or [{"agency": r.get("agency") or "participant", "weight": 1.0, "scope": "the event"}]
            mix_norm = _normalize_agency_mix(mix)
            participants.append({
                "role": r.get("role") or "actor",
                "agency": mix_norm[0]["agency"],
                "agency_mix": mix_norm,
                "weight_basis": r.get("weight_basis") or "production_share",
                "focus": idx == 0,
            })
    else:
        mix = event.get("agency_mix") or [{"agency": event.get("agency") or "participant", "weight": 1.0, "scope": "the event"}]
        mix_norm = _normalize_agency_mix(mix)
        participants.append({
            "role": event.get("focus") or "actor",
            "agency": mix_norm[0]["agency"],
            "agency_mix": mix_norm,
            "weight_basis": "production_share",
            "focus": True,
        })

    # Layer 3: Rarity & Provenance
    pv = event.get("prevalence") or {}
    rarity_blk = event.get("rarity") or {}
    prov = event.get("provenance") or {}
    share_pure = rarity_blk.get("share_pure") if isinstance(rarity_blk, dict) else None
    if share_pure is None:
        share_pure = pv.get("share_engaged")
    conf = prov.get("confidence") or event.get("confidence") or pv.get("confidence") or 0.75
    rarity_and_provenance: dict[str, Any] = {
        "share_pure": share_pure,
        "rarity_tier": event.get("rarity_tier") or ("sourced" if prov.get("sources") else "approximated"),
        "frequency": event.get("frequency"),
        "duration": event.get("duration"),
        "depth": event.get("depth"),
        "tier": event.get("tier") or "canonical_template",
        "sources": list(prov.get("sources") or ([pv["source"]] if pv.get("source") else [{"kind": "profile", "name": event.get("source") or "local"}])),
        "confidence": _clamp_conf(conf, 0.78),
    }
    if event.get("context_modifiers") is not None:
        rarity_and_provenance["context_modifiers"] = event["context_modifiers"]

    # Layer 4: Event Links
    all_parent_ids = sorted({m["domain_id"] for lst in domain_memberships.values() for m in lst} | {m["domain_id"] for lst in fine_memberships.values() for m in lst})
    event_links = {
        "bank_id": event.get("bank_id"),
        "parent_domain_ids": all_parent_ids,
        "relations": sorted(domain_memberships),
        "unassigned_weight": event.get("unassigned_weight"),
        "valid_time": event.get("valid_time"),
        "source_span": event.get("source_span"),
        "source_statement_id": event.get("source_statement_id"),
        "decomposition_index": event.get("decomposition_index"),
        "related_events": list(event.get("related_events") or []),
    }

    return {
        "schema_version": "bf_bts_v1",
        "id": eid,
        "statement": event.get("statement", ""),
        "focus": event.get("focus") or (participants[0]["role"] if participants else "actor"),
        "domain_memberships": domain_memberships,
        "fine_memberships": fine_memberships,
        "participants": participants,
        "rarity_and_provenance": rarity_and_provenance,
        "event_links": event_links,
    }


def _normalize_agency_mix(mix: list[dict[str, Any]]) -> list[dict[str, Any]]:
    tot = math.fsum(max(1e-9, float(x.get("weight") or 0.0)) for x in mix)
    out = []
    for x in mix:
        item = dict(x)
        item["weight"] = round(max(1e-9, float(x.get("weight") or 0.0)) / tot, 6)
        out.append(item)
    diff = round(1.0 - math.fsum(x["weight"] for x in out), 6)
    if out and abs(diff) > 0:
        mi = max(range(len(out)), key=lambda i: out[i]["weight"])
        out[mi]["weight"] = round(out[mi]["weight"] + diff, 6)
    out.sort(key=lambda x: (-x["weight"], x.get("agency", "")))
    return out


def validate_bts_record(rec: dict[str, Any]) -> list[str]:
    """Validate Lean 8.156 partition of unity, LI.135 agency weights, and strict (0, 1) confidences."""
    errs: list[str] = []
    if rec.get("schema_version") != "bf_bts_v1":
        errs.append("invalid schema_version")
    dm = rec.get("domain_memberships") or {}
    if not dm:
        errs.append("empty domain_memberships")
    for rel, entries in dm.items():
        if rel not in VALID_RELATIONS:
            errs.append(f"invalid relation {rel!r}")
        if not entries:
            errs.append(f"empty partition for relation {rel}")
            continue
        tot = math.fsum(float(e.get("weight") or 0.0) for e in entries)
        if abs(tot - 1.0) > 1e-5:
            errs.append(f"relation {rel} weights sum to {tot:.6f} != 1.0")
        for e in entries:
            c = e.get("confidence")
            if not isinstance(c, (int, float)) or isinstance(c, bool) or not (0.0 < float(c) < 1.0):
                errs.append(f"membership confidence {c!r} not strictly in (0, 1)")
    for rel, entries in (rec.get("fine_memberships") or {}).items():
        if entries:
            tot = math.fsum(float(e.get("weight") or 0.0) for e in entries)
            if abs(tot - 1.0) > 1e-5:
                errs.append(f"fine relation {rel} weights sum to {tot:.6f} != 1.0")
    parts = rec.get("participants") or []
    if not parts:
        errs.append("empty participants")
    for p in parts:
        mix = p.get("agency_mix") or []
        mtot = math.fsum(float(x.get("weight") or 0.0) for x in mix)
        if abs(mtot - 1.0) > 1e-5:
            errs.append(f"participant {p.get('role')} agency_mix sums to {mtot:.6f} != 1.0")
    rp = rec.get("rarity_and_provenance") or {}
    pc = rp.get("confidence")
    if not isinstance(pc, (int, float)) or isinstance(pc, bool) or not (0.0 < float(pc) < 1.0):
        errs.append(f"rarity_and_provenance.confidence {pc!r} not strictly in (0, 1)")
    for idx_rel, rel_ev in enumerate((rec.get("event_links") or {}).get("related_events") or []):
        if not isinstance(rel_ev, dict) or not rel_ev.get("target_id"):
            errs.append(f"related_events[{idx_rel}] missing target_id")
            continue
        if rel_ev.get("relation") not in VALID_EVENT_RELATIONS:
            errs.append(f"related_events[{idx_rel}] invalid relation {rel_ev.get('relation')!r}")
        rc = rel_ev.get("confidence")
        if not isinstance(rc, (int, float)) or isinstance(rc, bool) or not (0.0 < float(rc) < 1.0):
            errs.append(f"related_events[{idx_rel}] confidence {rc!r} not strictly in (0, 1)")
    return errs


def export_bank_bts_templates(root: Path = ROOT, *, extra_events_paths: list[Path] | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Convert all bank v4 entries (plus optional staged local entries) into validated BTS records."""
    root = Path(root)
    rows = b4o.load_bank_v4_effective(root)
    for ep in extra_events_paths or []:
        if Path(ep).exists():
            rows.extend(_read_jsonl(Path(ep)))
    records: list[dict[str, Any]] = []
    invalid: list[dict[str, Any]] = []
    for ev in rows:
        bts = event_to_bts_record(ev)
        errs = validate_bts_record(bts)
        if errs:
            invalid.append({"id": bts.get("id"), "errors": errs})
        records.append(bts)
    summary = {
        "total_templates": len(records),
        "valid_templates": len(records) - len(invalid),
        "invalid_templates": len(invalid),
        "errors": invalid[:10],
    }
    return records, summary
