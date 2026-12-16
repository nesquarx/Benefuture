"""24/7 traceable local loop for domain graph refinement, event bank growth, CPU extractor retraining,
and Benefuture BTS export (LI.133).

Supports:
- `--backend mlx`: runs batches locally via Apple Silicon `tools/local_runner.py` (when cached weights exist)
- `--backend spool` with `--prepare-only` / `--ingest-only`: builds validated Cycle batches for
  orchestrated subagent workers or external runs, then ingests, agrees, re-trains CPU models,
  evaluates 5-figure public profile fidelity, and refreshes Bf Domain Graph + BTS exports.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import random
import re
import secrets
import shutil
import sys
import time
import urllib.error
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import bank_v4_overlay as b4o
from lifeimage import bf_bts_export as bts
from lifeimage import canonical as can
from lifeimage import cross_cutting_inference as cci
from lifeimage import domain_refine_events as dre
from lifeimage import epistemic_placement as ep
from lifeimage import event_rarity as er
from lifeimage import event_relevance as ev_rel
from lifeimage import event_statement_lint as esl
from lifeimage import fine_detail_audit as fda
from lifeimage import neurosymbolic_extract as nx
from lifeimage import open_text_eval as ote
from lifeimage import rarity_approx as ra
from lifeimage import refine_promote as rp
from lifeimage import sf_depth
from lifeimage import source_first as sf
from lifeimage import style_diversity as sd
from lifeimage.fine.cards import upstream as fine_upstream
from lifeimage.render.basemap import load_cards, load_fine
from lifeimage.validate import norm_label
from tools import local_runner as lr
from tools import profile_to_lifeimage as p2l

PRIORITY_ORDER = ("early_childhood", "education", "health", "science", "academia", "policy_governance", "policy", "arts")
SUBAGENT_MODEL_TAG = "local-subagent:antigravity"
_TAXONOMY_JARGON_DOMAIN_RX = re.compile(
    r"\b(?:ISCED|ISCO|NACE|COFOG|OECD|FOS)\b|\b(?:research classification|intensity standards|regulatory frameworks|not elsewhere classified)\b|\bn\.e\.c\.",
    re.I,
)
_BANNED_FILLER_RX = re.compile(
    r"\b(?:benefited from|benefiting from|demonstrating|underscoring|showcasing|was observed working|to solve a complex problem)\b",
    re.I,
)
_LOW_PRIORITY_TRACK_RX = re.compile(
    r"(?:mancy\b|theurgy|theosophy|graphology|physiognomy|iridology|numerology|arithmancy|spellcraft|"
    r"folk_magic|divination|mysticism|incomplete_primary|prison_administration|inmate_management|incarceration)",
    re.I,
)


def normalize_event_agency(statement: str, focus: str, agency: str) -> str:
    """Correct unambiguous agency inversions relative to actor focus and main verb."""
    s = (statement or "").strip()
    foc = (focus or "").strip()
    ag = (agency or "").strip()
    if not s:
        return ag
    if re.search(
        r"\b(?:was|were)\s+(?:treated|hospitalized|hospitalised|diagnosed|operated\s+on|prescribed)\b|"
        r"\bwas\s+notified\s+by\s+the\s+public\s+health\s+department\b|"
        r"\breceived\s+(?:his|her|their|a|an|the)?\s*(?:custom-fitted\s+)?"
        r"(?:orthodontic\s+retainer|prosthetic|wheelchair|specialized\s+hearing\s+aid|hearing\s+aid|"
        r"braces|dental\s+crown|implant|diagnostic\s+report|treatment\s+plan|sclerotherapy|histology\s+report)\b|"
        r"\border(?:ed|s)\s+a\s+home\s+\w+\s+test\s+for\s+(?:myself|himself|herself)\b|"
        r"\bwere\s+stabilized\b.*\bfor\s+" + re.escape(foc) + r"\b",
        s,
        re.I,
    ):
        if ag in {"investigator", "producer", "participant"}:
            return "consumer"
    active_subj = bool(foc) and bool(
        re.search(
            rf"(?:^|\b(?:year-old|researcher|biochemist|fellow|scientist|officer|archivist|specialist)\s+)"
            rf"{re.escape(foc)}\b[^.!?]{{0,50}}\b"
            rf"(?:publish(?:ed|es)?|author(?:ed|s)?|compil(?:ed|es)?|design(?:ed|s)?|develop(?:ed|s)?|document(?:ed|s)?|"
            rf"map(?:ped|s)?|measur(?:ed|es)?|analy(?:zed|zes|sed|ses)|collect(?:ed|s)?|wrote|built|"
            rf"install(?:ed|s)?|configur(?:ed|es)?|deploy(?:ed|s)?|engineer(?:ed|s)?|model(?:ed|s)?|"
            rf"catalogu(?:ed|es)?|reconstruct(?:ed|s)?|transcrib(?:ed|es)?|set\s+up|"
            rf"complet(?:ed|es)?\s+(?:a|an|the|his|her)?\s*(?:doctoral\s+)?(?:dissertation|thesis|monograph)|"
            rf"utiliz(?:ed|es)?\s+(?:his|her|their|a|an|the)\s+research\s+grant\s+to|"
            rf"appl(?:ied|ies)\s+(?:[a-z-]+\s+){{0,2}}(?:phylogenetics|analysis|methods?)(?:\s+in\s+[A-Za-z\s-]+)?\s+to|"
            rf"conduct(?:ed|s)?\s+(?:a\s+)?(?:field\s+)?(?:survey|measurements?|tests?|experiments?|inspections?|research|analyses|analysis|audits?|trials?))\b",
            s,
            re.I,
        )
    )
    if active_subj and ag in {"consumer", "beneficiary", "participant"}:
        return "producer"
    if (
        re.search(
            r"\b(?:attended|attends|participated\s+in)\s+(?:a|an|the|his|her)?\s*"
            r"(?:[A-Za-z-]+\s+){0,3}"
            r"(?:workshop|seminar|lecture|lectures|symposium|conference|class|classes|session|training)\b",
            s,
            re.I,
        )
        and not re.search(r"\b(?:presented|led|taught|organized|designed|published)\b", s, re.I)
        and ag == "consumer"
    ):
        return "participant"
    return ag


def prune_nonsensical_upstreams(domain_id: str, name: str, upstream: dict[str, float]) -> dict[str, float]:
    """Strip non-coarse s.* keys, obviously inverted/off-topic upstream parents, and renormalize."""
    up = {str(k): float(v) for k, v in (upstream or {}).items() if float(v) > 0}
    c_only = {k: v for k, v in up.items() if k.startswith("c.")}
    if c_only:
        up = c_only
    if not up:
        return {}
    key = f"{domain_id} {name}".lower()
    if "c.higher_education" in up and re.search(r"(?:lower_secondary|primary|early_childhood|kindergarten|toddler|pre_compulsory|pre_primary)", key) and not re.search(r"tertiary|upper_secondary|vocational_qualification", key):
        up.pop("c.higher_education", None)
    if "c.creative_writing" in up and "architectural_and_interior_design" in key:
        up.pop("c.creative_writing", None)
    if "c.medicine_science" in up and "volcanology" in key:
        up.pop("c.medicine_science", None)
    if "c.migration" in up and "foreign_economic_aid" in key:
        up.pop("c.migration", None)
        up.setdefault("c.economics", 0.3)
    if "c.business_science" in up and len(up) >= 2 and re.search(r"\b(?:humanities|law|education|history|literature|language|philosophy|arts|sociology|political|medical|health)\b", key):
        up.pop("c.business_science", None)
    if not up:
        raw_up = {str(k): float(v) for k, v in (upstream or {}).items() if float(v) > 0}
        raw_c = {k: v for k, v in raw_up.items() if k.startswith("c.")}
        up = raw_c or raw_up
    tot = sum(up.values()) or 1.0
    return {k: round(v / tot, 6) for k, v in sorted(up.items())}


_UPSTREAM_FIELD_HINTS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("c.public_health_science", "c.medical_care", "c.healthcare_work", "c.preventive_health", "c.nursing"), "health"),
    (
        (
            "c.physics", "c.chemistry", "c.science_research_work", "c.biology", "c.life_sciences",
            "c.earth_sciences", "c.earth_science", "c.geography_science", "c.ecology_science",
            "c.materials_science", "c.neuroscience", "c.medicine_science",
        ),
        "science",
    ),
    (("c.early_childhood_education", "c.higher_education", "c.school_education", "c.teaching_profession"), "education"),
    (("c.history_science", "c.arts_humanities_studies", "c.linguistics_literature"), "humanities"),
    (("c.border_migration_admin", "c.government_services", "c.legal_system", "c.public_administration"), "law_governance"),
)


def infer_field_from_upstream(upstream: dict[str, Any]) -> str | None:
    """Infer broad field label from the highest-weight canonical coarse upstream ID."""
    if not upstream:
        return None
    top_cid = max(upstream, key=lambda k: float(upstream.get(k) or 0.0))
    for keys, fld in _UPSTREAM_FIELD_HINTS:
        if top_cid in keys:
            return fld
    return None


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log_host_script_command(root: Path, command: str, reason: str = "") -> bool:
    """Append a host-only CLI command to `HOST_SCRIPTS_TO_RUN.sh` if not already present."""
    p = Path(root) / "HOST_SCRIPTS_TO_RUN.sh"
    if not p.exists():
        p.write_text("#!/usr/bin/env bash\nset -euo pipefail\n\n", encoding="utf-8")
    existing = p.read_text(encoding="utf-8")
    if command.strip() in existing:
        return False
    block = f"\n# [{_utc_now()}] {reason}\n{command.strip()}\n" if reason else f"\n{command.strip()}\n"
    p.write_text(existing.rstrip() + block, encoding="utf-8")
    return True


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(can.canonical_json(r) + "\n" for r in rows), encoding="utf-8")


def _append_jsonl_unique(path: Path, new_rows: list[dict], key_fn) -> int:
    existing = _read_jsonl(path)
    seen = {key_fn(r) for r in existing}
    added = 0
    for r in new_rows:
        k = key_fn(r)
        if k not in seen:
            seen.add(k)
            existing.append(r)
            added += 1
    _write_jsonl(path, existing)
    return added


def load_state(loop_dir: Path) -> dict[str, Any]:
    sp = loop_dir / "state.json"
    if sp.exists():
        return json.loads(sp.read_text(encoding="utf-8"))
    return {
        "cycle": 0,
        "seen_domain_ids": [],
        "seen_spec_ids": [],
        "seen_rarity_ids": [],
        "seen_open_eval_ids": [],
        "fixed_sentence_streaks": {},
        "fixed_mastery_milestones": [],
        "agreed_proposals_count": 0,
        "disagreements_count": 0,
        "candidate_events_count": 0,
        "drafted_events_count": 0,
        "milestone_next": 500,
    }


def save_state(loop_dir: Path, state: dict[str, Any]) -> None:
    loop_dir.mkdir(parents=True, exist_ok=True)
    (loop_dir / "state.json").write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _select_domain_candidates(
    root: Path,
    seen_ids: set[str],
    limit: int,
    *,
    loop_dir: Path | None = None,
) -> list[dict]:
    """Select next unseen candidates weighted toward LI.130/131 priority fields, skipping duplicates/jargon."""
    stds = _read_jsonl(root / "data/library/li130/standard_candidates.jsonl")
    known_names: set[str] = {
        norm_label(c.get("label", ""))
        for c in load_cards(root / "data/coarse/seed_v3.jsonl") + load_fine(root / "data/fine/fine_v1.jsonl")
        if c.get("label")
    }
    known_cand_ids: set[str] = set(seen_ids)
    for row in _read_jsonl(root / "data/library/li130/promotion_proposals.jsonl"):
        if row.get("name"):
            known_names.add(norm_label(str(row["name"])))
        if row.get("source_candidate_id"):
            known_cand_ids.add(str(row["source_candidate_id"]))
    if loop_dir is not None:
        for row in _read_jsonl(loop_dir / "domain_proposals_local.jsonl"):
            if row.get("name"):
                known_names.add(norm_label(str(row["name"])))
            if row.get("source_candidate_id"):
                known_cand_ids.add(str(row["source_candidate_id"]))

    rank = {f: i for i, f in enumerate(PRIORITY_ORDER)}
    unseen = [
        s for s in stds
        if s.get("id")
        and s["id"] not in known_cand_ids
        and not _TAXONOMY_JARGON_DOMAIN_RX.search(str(s.get("label") or ""))
        and norm_label(str(s.get("label") or "")) not in known_names
    ]
    unseen.sort(key=lambda s: (rank.get(s.get("field"), len(PRIORITY_ORDER)), s["id"]))

    # Secondary feed: missing disciplines from the 14-family suffix audit
    disc_path = root / "data/library/local_loop/discipline_suffix_missing_domains.jsonl"
    disc_extras: list[dict] = []
    for row in _read_jsonl(disc_path):
        if row.get("in_pending_queue"):
            continue
        did = f"disc.{row.get('slug', '')}"
        pname = str(row.get("proposed_name") or "").strip()
        if not pname or did in known_cand_ids or norm_label(pname) in known_names:
            continue
        if _TAXONOMY_JARGON_DOMAIN_RX.search(pname):
            continue
        known_cand_ids.add(did)
        known_names.add(norm_label(pname))
        ep_hint = ep.classify_epistemic_domain(did, pname, row.get("suggested_parents") or [], note=row.get("note", ""))
        if ep_hint["epistemic_class"] == "pseudoscience_cultural_belief":
            disc_field = "culture_belief"
        elif ep_hint["epistemic_class"] == "fictional_speculative":
            disc_field = "fiction_media"
        elif ep_hint["epistemic_class"] == "cultural_religious_belief":
            disc_field = "religion_culture"
        else:
            disc_field = "science" if row.get("track") == "high_value" else "arts"
        disc_extras.append({
            "id": did,
            "label": pname,
            "description": row.get("note", ""),
            "field": disc_field,
            "kind": "discipline_suffix_audit",
            "keyword_parents": row.get("suggested_parents") or [],
            "standard": "discipline_suffix_audit",
            "code": row.get("suffix_family") or "",
        })
    unseen.extend(disc_extras)

    # Tertiary feed: fine-detail domain proposals emitted by document/event extraction
    ext_prop_path = loop_dir / "extracted_domain_proposals_local.jsonl" if loop_dir is not None else (root / "data/library/local_loop/extracted_domain_proposals_local.jsonl")
    ext_extras: list[dict] = []
    for row in _read_jsonl(ext_prop_path):
        if row.get("status") not in (None, "", "proposed"):
            continue
        lbl = str(row.get("label") or "").strip()
        if not lbl or norm_label(lbl) in known_names or _TAXONOMY_JARGON_DOMAIN_RX.search(lbl) or not fda.is_refinable_fine_proposal(lbl):
            continue
        did = f"ext.{_slug(lbl)}"
        if did in known_cand_ids:
            continue
        known_cand_ids.add(did)
        known_names.add(norm_label(lbl))
        pid = str(row.get("parent_id") or "").strip()
        eids = list(row.get("source_event_ids") or ([row["source_event_id"]] if row.get("source_event_id") else []))
        ext_extras.append({
            "id": did,
            "label": lbl,
            "description": f"Proposed fine domain from event extraction: {str(row.get('source_statement') or '')[:180]}",
            "field": "other",
            "kind": "extracted_fine_detail",
            "keyword_parents": [pid] if pid else [],
            "standard": "extracted_fine_detail",
            "code": row.get("rel") or "content",
            "proposal_key": str(row.get("proposal_key") or norm_label(lbl)),
            "source_event_ids": eids,
        })
    ext_extras.sort(key=lambda r: (0 if len(str(r.get("label") or "").split()) >= 2 else 1, -len(r.get("source_event_ids") or []), r["id"]))
    picked: list[dict] = []

    def _to_pick(s: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": s["id"],
            "label": s["label"],
            "description": s.get("description", ""),
            "field": s.get("field"),
            "kind": s.get("kind") or "li130_standard_candidate",
            "keyword_parents": s.get("keyword_parents", []),
            "standard": s.get("standard"),
            "code": s.get("code"),
            **({"proposal_key": s["proposal_key"]} if s.get("proposal_key") else {}),
            **({"source_event_ids": s["source_event_ids"]} if s.get("source_event_ids") else {}),
        }

    # Guarantee 1 slot per cycle for high-signal extracted fine-detail proposals so fine-domain growth never starves
    reserved_ids: set[str] = set()
    if limit >= 2 and ext_extras:
        top_ext = ext_extras[0]
        picked.append(_to_pick(top_ext))
        reserved_ids.add(top_ext["id"])
    unseen.extend(ext_extras)

    # Round-robin across priority fields for breadth inside each small cycle
    by_field: dict[str, list[dict]] = {}
    for s in unseen:
        if s["id"] in reserved_ids:
            continue
        by_field.setdefault(s.get("field") or "other", []).append(s)
    depth = 0
    while len(picked) < limit and any(len(v) > depth for v in by_field.values()):
        for f in (*PRIORITY_ORDER, *sorted(set(by_field) - set(PRIORITY_ORDER))):
            lst = by_field.get(f, [])
            if len(lst) > depth and len(picked) < limit:
                picked.append(_to_pick(lst[depth]))
        depth += 1
    return picked


def _select_sf_specs(root: Path, loop_dir: Path, seen_spec_ids: set[str], limit: int) -> list[dict]:
    specs = list(sf.load_specs())
    seen_all = {s["id"] for s in specs}
    for gpath in (loop_dir / "global_source_specs.jsonl", root / "data/library/local_loop/global_source_specs.jsonl"):
        for s in _read_jsonl(gpath):
            if s["id"] not in seen_all:
                specs.append(s)
                seen_all.add(s["id"])
    existing_sf = {r["id"] for r in _read_jsonl(root / "data/library/li130/source_first_events.jsonl")}
    local_sf = {r["id"] for r in _read_jsonl(loop_dir / "drafted_sf_events.jsonl")}
    skip = seen_spec_ids | existing_sf | local_sf
    eligible = [s for s in sf.draft_order(specs) if s["id"] not in skip]
    return eligible[:limit]


def _select_relevance_rows(root: Path, loop_dir: Path, seen_ids: set[str], limit: int) -> list[dict]:
    """Select next unjudged rows from `promoted_event_queue.jsonl` across distinct domains."""
    q = _read_jsonl(root / "data/library/li130/promoted_event_queue.jsonl")
    done_local = {r["id"] for r in _read_jsonl(loop_dir / "judged_relevance_local.jsonl")}
    unjudged = [r for r in q if r.get("relevant") is None and r["id"] not in seen_ids and r["id"] not in done_local]
    by_dom: dict[str, list[dict]] = {}
    for r in sorted(unjudged, key=lambda x: x["id"]):
        by_dom.setdefault((r.get("domain_proposal") or {}).get("name", "other"), []).append(r)
    out: list[dict] = []
    depth = 0
    while len(out) < limit and any(len(v) > depth for v in by_dom.values()):
        for d in sorted(by_dom):
            if len(by_dom[d]) > depth and len(out) < limit:
                out.append(by_dom[d][depth])
        depth += 1
    return out


def _select_rarity_items(root: Path, loop_dir: Path, seen_rarity_ids: set[str], limit: int) -> list[dict]:
    """Select relevant candidate events without sourced/approximated rarity for `candidate_event_rarity.v2`."""
    if limit <= 0:
        return []
    q_rows = _read_jsonl(root / "data/library/li130/promoted_event_queue.jsonl")
    local_rel = {r["id"]: r for r in _read_jsonl(loop_dir / "judged_relevance_local.jsonl")}
    bank = b4o.load_bank_v4_effective(root, loop_dir)
    sourced = {r["id"] for r in _read_jsonl(root / "data/library/li130/candidate_rarity_sourced.jsonl") if r.get("status") == "sourced_computed"}
    done_approx = {r["event_id"] for r in _read_jsonl(loop_dir / "approximated_rarity_local.jsonl") if r.get("event_id")}
    skip = seen_rarity_ids | sourced | done_approx

    merged_q = [local_rel.get(r["id"], r) for r in q_rows]
    eligible = [r for r in er.eligible_rows(merged_q, bank) if r["id"] not in skip]
    if not eligible:
        return []

    pool = ra.build_pool(
        root / "data/library/event_types_v4_events.jsonl",
        root / "data/library/li130/candidate_rarity_sourced.jsonl",
    )
    items: list[dict] = []
    by_dom: dict[str, list[dict]] = {}
    for r in eligible:
        by_dom.setdefault((r.get("domain_proposal") or {}).get("name", "other"), []).append(r)
    picked_rows: list[dict] = []
    depth = 0
    while len(picked_rows) < limit and any(len(v) > depth for v in by_dom.values()):
        for d in sorted(by_dom):
            if len(by_dom[d]) > depth and len(picked_rows) < limit:
                picked_rows.append(by_dom[d][depth])
        depth += 1

    for r in picked_rows:
        prop = r.get("domain_proposal") or {}
        doms = sorted(({prop["id"]} if prop.get("id") else set()) | set(prop.get("upstream") or {}))
        anchors = [ra.runner_view(a) for a in ra.nearest(r["statement"], doms, pool)]
        if anchors:
            items.append({
                "id": r["id"],
                "statement": r["statement"],
                "domains": doms,
                "anchors": anchors,
            })
    return items


def _make_variant_1_dre(v0_lines: list[str]) -> list[str]:
    header = json.loads(v0_lines[0])
    out = [json.dumps(header, sort_keys=True, ensure_ascii=False)]
    for raw in v0_lines[1:]:
        t = json.loads(raw)
        t1 = dict(t)
        t1["variant"] = 1
        t1["task_id"] = f"{t['input_hash'][:16]}-v1"
        out.append(can.canonical_json(t1))
    return out


def prepare_cycle(
    *,
    root: Path = ROOT,
    loop_dir: Path | None = None,
    domains_per_cycle: int = 6,
    events_per_cycle: int = 6,
    rarity_per_cycle: int = 6,
    model_tag: str = SUBAGENT_MODEL_TAG,
) -> dict[str, Any]:
    """Build Stage A (`dre_v0`, `dre_v1`) and Stage B (`sf_draft`/`rel_judge`, `rarity_v0`/`rarity_v1`) batches."""
    root = Path(root)
    loop_dir = Path(loop_dir) if loop_dir is not None else (root / "data/library/local_loop")
    state = load_state(loop_dir)
    cycle_num = int(state["cycle"]) + 1
    cdir = loop_dir / "cycles" / f"cycle_{cycle_num:04d}"
    cdir.mkdir(parents=True, exist_ok=True)

    coarse = load_cards(root / "data/coarse/seed_v3.jsonl")
    fine_cards = load_fine(root / "data/fine/fine_v1.jsonl")
    local_proposals = _read_jsonl(loop_dir / "domain_proposals_local.jsonl")
    event_edges = _read_jsonl(loop_dir / "event_implication_edges_local.jsonl")
    seen_dom = set(state.get("seen_domain_ids") or [])
    seen_spec = set(state.get("seen_spec_ids") or [])
    seen_rar = set(state.get("seen_rarity_ids") or [])

    cands = _select_domain_candidates(root, seen_dom, domains_per_cycle, loop_dir=loop_dir)
    fine_neighbors_by_cand = {
        str(c["id"]): cci.shortlist_cross_cutting_neighbors(
            c,
            fine_cards,
            local_proposals,
            event_edges=event_edges,
            limit=12,
        )
        for c in cands
        if c.get("id")
    }
    specs = _select_sf_specs(root, loop_dir, seen_spec, events_per_cycle)
    rel_rows = [] if specs else _select_relevance_rows(root, loop_dir, seen_spec, events_per_cycle)
    rarity_items = _select_rarity_items(root, loop_dir, seen_rar, rarity_per_cycle)

    dre_v0_path = cdir / "dre_v0.jsonl"
    dre_v1_path = cdir / "dre_v1.jsonl"
    sf_batch_path = cdir / "sf_draft.jsonl"
    rel_batch_path = cdir / "rel_judge.jsonl"
    rar_v0_path = cdir / "rarity_v0.jsonl"
    rar_v1_path = cdir / "rarity_v1.jsonl"

    if cands:
        v0_lines = dre.build_batch(
            cands,
            coarse,
            model=model_tag,
            prompt_version=4,
            fine_neighbors_by_cand=fine_neighbors_by_cand,
        )
        dre_v0_path.write_text("\n".join(v0_lines) + "\n", encoding="utf-8")
        v1_lines = _make_variant_1_dre(v0_lines)
        dre_v1_path.write_text("\n".join(v1_lines) + "\n", encoding="utf-8")

    if specs:
        sf_head = json.dumps(sf.draft_header(model=model_tag), sort_keys=True, ensure_ascii=False)
        sf_tasks = [can.canonical_json(sf.draft_task(s)) for s in specs]
        sf_batch_path.write_text("\n".join([sf_head] + sf_tasks) + "\n", encoding="utf-8")
    elif rel_rows:
        labels = ev_rel.card_labels(root)
        rel_lines = ev_rel.build_batch(rel_rows, labels, model=model_tag, prompt_version=1)
        rel_batch_path.write_text("\n".join(rel_lines) + "\n", encoding="utf-8")

    if rarity_items:
        r0_lines = er.build_batch(rarity_items, variant=0, model=model_tag, prompt_version=2)
        r1_lines = er.build_batch(rarity_items, variant=1, model=model_tag, prompt_version=2)
        rar_v0_path.write_text("\n".join(r0_lines) + "\n", encoding="utf-8")
        rar_v1_path.write_text("\n".join(r1_lines) + "\n", encoding="utf-8")

    manifest = {
        "cycle": cycle_num,
        "created_at": _utc_now(),
        "model": model_tag,
        "domain_candidate_ids": [c["id"] for c in cands],
        "source_first_spec_ids": [s["id"] for s in specs],
        "relevance_row_ids": [r["id"] for r in rel_rows],
        "rarity_event_ids": [x["id"] for x in rarity_items],
        "paths": {
            "dre_v0": str(dre_v0_path) if cands else None,
            "dre_v1": str(dre_v1_path) if cands else None,
            "sf_draft": str(sf_batch_path) if specs else None,
            "rel_judge": str(rel_batch_path) if rel_rows else None,
            "rarity_v0": str(rar_v0_path) if rarity_items else None,
            "rarity_v1": str(rar_v1_path) if rarity_items else None,
        },
        "specs_snapshot": specs,
        "relevance_snapshot": rel_rows,
        "rarity_snapshot": rarity_items,
        "candidates_snapshot": cands,
    }
    (cdir / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"cycle": cycle_num, "cycle_dir": str(cdir), "manifest": manifest}


def _slug(text: str, max_len: int = 64) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    while len(s) > max_len and "_" in s:
        s = s.rsplit("_", 1)[0]
    return s[:max_len].strip("_")


def _filter_batch_answers(batch_path: Path, answers_path: Path) -> tuple[list[str], list[str], dict[str, dict]]:
    """Pair batch tasks with available valid answer lines so partial batches ingest cleanly."""
    b_lines = batch_path.read_text(encoding="utf-8").splitlines()
    a_lines = answers_path.read_text(encoding="utf-8").splitlines()
    ans_by_tid: dict[str, dict] = {}
    for l in a_lines:
        if not l.strip():
            continue
        obj = json.loads(l)
        tid = obj.get("task_id")
        if tid:
            ans_by_tid[tid] = obj
    kept_b = [b_lines[0]]
    kept_a: list[str] = []
    for l in b_lines[1:]:
        if not l.strip():
            continue
        t = json.loads(l)
        tid = t.get("task_id")
        if tid in ans_by_tid:
            kept_b.append(l)
            kept_a.append(can.canonical_json(ans_by_tid[tid]))
    return kept_b, kept_a, ans_by_tid


def _render_open_eval_markdown(
    open_eval_summary: dict[str, Any] | None,
    fixed_mastery: dict[str, Any] | None,
) -> list[str]:
    lines: list[str] = []
    if open_eval_summary is not None:
        sampled_n = open_eval_summary.get("sampled") or open_eval_summary.get("sample_size") or 100
        lines.extend(["", f"## Open-Internet Random-{sampled_n} Extraction Eval", ""])
        status = open_eval_summary.get("status")
        if status != "ok":
            lines.append(
                f"- Status: `{status}` (`pool_total={open_eval_summary.get('pool_total', 0)}`, "
                f"`pool_unseen={open_eval_summary.get('pool_unseen_before', 0)}`)"
            )
            if open_eval_summary.get("hint"):
                lines.append(f"- Populate on host macOS Terminal: `{open_eval_summary['hint']}`")
        else:
            lines.extend([
                f"- Pool: `{open_eval_summary.get('sampled', 0)}` uniform random unseen entries drawn (RNG seed `{open_eval_summary.get('seed')}`); "
                f"`pool_unseen_after={open_eval_summary.get('pool_unseen_after', 0)}` / `pool_total={open_eval_summary.get('pool_total', 0)}`",
                f"- Extraction quality: `coverage={open_eval_summary.get('coverage')}`, `bands={json.dumps(open_eval_summary.get('band_counts', {}), sort_keys=True)}`, "
                f"`bts_invalid={open_eval_summary.get('bts_invalid', 0)}`, `verification_errors={open_eval_summary.get('verification_errors', 0)}`",
                f"- Struggling items: `{open_eval_summary.get('struggling_count', 0)}/{open_eval_summary.get('sampled', 0)}` "
                f"(`rate={open_eval_summary.get('struggling_rate', 0.0)}`), reasons=`{json.dumps(open_eval_summary.get('struggle_reason_counts', {}), sort_keys=True)}`",
            ])
            if open_eval_summary.get("low_pool_warning"):
                lines.append(
                    "- Low-pool warning (<100 unseen left): run on host macOS Terminal: "
                    "`python3 tools/fetch_open_eval_corpus.py --count 600`"
                )
            top_st = open_eval_summary.get("top_struggling") or []
            if top_st:
                lines.extend([
                    "",
                    "| # | ID | Genre | Band (Conf) | Reasons | Predicted Top-3 Coarse | Text |",
                    "|---:|---|---|---|---|---|---|",
                ])
                for i, row in enumerate(top_st, 1):
                    txt = str(row.get("text") or "").replace("|", "\\|").replace("\n", " ")[:120]
                    rs = ",".join(row.get("struggle_reasons") or [])
                    crs = ",".join((row.get("predicted_top3_coarse") or [])[:3]) or "—"
                    lines.append(
                        f"| {i} | `{row.get('id', '?')}` | {row.get('genre', '?')} | "
                        f"{row.get('band', '?')} ({row.get('confidence', 0)}) | `{rs}` | `{crs}` | {txt} |"
                    )

    if fixed_mastery is not None:
        lines.extend(["", "## Fixed Regression Mastery & Retirement Check", ""])
        ready = fixed_mastery.get("ready_to_retire") or []
        lines.append(
            f"- Fixed baseline passing all checks now: `{fixed_mastery.get('passing_now_count', 0)}/{fixed_mastery.get('active_count', 0)}` "
            f"(`all_passing_now={bool(fixed_mastery.get('all_passing_now'))}`, `retire_after_milestones={fixed_mastery.get('retire_after_milestones', 2)}`)"
        )
        if ready:
            lines.append(f"- Mastered IDs eligible to retire ({len(ready)}): `{', '.join(ready)}`")
            lines.append("- Retire via: `python3 tools/local_loop.py --retire-mastered`")
        else:
            lines.append("- Mastered IDs eligible to retire: none yet.")
    return lines


def _write_milestone_audit(
    loop_dir: Path,
    milestone: int,
    bank_rows: list[dict],
    local_sf: list[dict],
    local_cand: list[dict],
    seed: int | None = None,
    open_eval_summary: dict[str, Any] | None = None,
    fixed_mastery: dict[str, Any] | None = None,
) -> tuple[Path, Path]:
    """Write deterministic 50-entry quality sample JSONL + Markdown audit summary (LI.122)."""
    pool = list(bank_rows) + list(local_sf) + list(local_cand)
    # Truly random: fresh OS entropy per milestone (recorded so the draw is reproducible/auditable), uniform without replacement.
    seed = secrets.randbits(64) if seed is None else int(seed)
    sample = random.Random(seed).sample(pool, min(50, len(pool)))
    sample_path = loop_dir / f"milestone_{milestone}_review_sample50.jsonl"
    audit_path = loop_dir / f"milestone_{milestone}_audit.md"
    _write_jsonl(sample_path, sample)

    styles = sd.audit_style_diversity([str(x.get("statement") or "") for x in sample])
    lines = [
        f"# Milestone {milestone} Random-50 Quality Audit (LI.122)",
        "",
        f"- Pool size at pause: `{len(pool)}` entries (`bank_v4={len(bank_rows)}`, `local_drafted_sf={len(local_sf)}`, `local_candidate_events={len(local_cand)}`)",
        f"- Sample size: `{len(sample)}` uniform random entries without replacement (`{sample_path.name}`), RNG seed `{seed}` (`random.Random(seed).sample(pool, 50)` over the pool in bank, drafted, candidate order)",
        f"- Style audit: `{json.dumps(styles, sort_keys=True)}`",
        "",
        "| # | ID | Track/Rel | Agency | Domain | Style | Statement |",
        "|---:|---|---|---|---|---|---|",
    ]
    for i, item in enumerate(sample, 1):
        stmt = str(item.get("canonical_statement") or item.get("statement") or "").replace("|", "\\|").replace("\n", " ")[:260]
        dom = (
            item.get("domain_id")
            or ",".join(filter(None, (d.get("domain_id") or d.get("id") or "" for d in (item.get("domains") or [])[:2])))
            or "—"
        )
        rel = item.get("track") or item.get("relation_type") or item.get("round") or "—"
        ag = item.get("agency") or item.get("primary_agency") or "—"
        st = sd.classify_style(stmt)
        lines.append(f"| {i} | `{item.get('id', '?')}` | {rel} | {ag} | `{dom}` | {st} | {stmt} |")
    lines.extend(_render_open_eval_markdown(open_eval_summary, fixed_mastery))
    audit_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return sample_path, audit_path


def _resolve_alias_upstream(
    target_id: str | None,
    coarse_by_id: dict[str, dict],
    fine_by_id: dict[str, dict],
) -> dict[str, float]:
    if not target_id:
        return {}
    if target_id in coarse_by_id:
        return {target_id: 1.0}
    if target_id in fine_by_id:
        ups = {p: round(float(w), 6) for p, w in fine_upstream(fine_by_id[target_id]) if float(w) > 0}
        if ups:
            return ups
        return {target_id: 1.0}
    return {}


def _ingest_stage_a(
    cdir: Path,
    manifest: dict,
    coarse_by_id: dict[str, dict],
    fine_ids: set[str],
    loop_dir: Path,
    *,
    root: Path = ROOT,
    fine_by_id: dict[str, dict] | None = None,
) -> dict[str, Any]:
    coarse_ids = set(coarse_by_id)
    if fine_by_id is None:
        fine_by_id = {c["id"]: c for c in load_fine(root / "data/fine/fine_v1.jsonl")}
    all_fine_ids: set[str] = set(fine_ids)
    known_prop_names: set[str] = {
        norm_label(c.get("label", ""))
        for c in list(coarse_by_id.values()) + list(fine_by_id.values())
        if c.get("label")
    }
    for row in _read_jsonl(root / "data/library/li130/promotion_proposals.jsonl"):
        if row.get("name"):
            known_prop_names.add(norm_label(str(row["name"])))
        if str(row.get("domain_id") or "").startswith("f."):
            all_fine_ids.add(str(row["domain_id"]))
    for row in _read_jsonl(loop_dir / "domain_proposals_local.jsonl"):
        if row.get("name"):
            known_prop_names.add(norm_label(str(row["name"])))
        if str(row.get("domain_id") or "").startswith("f."):
            all_fine_ids.add(str(row["domain_id"]))

    v0_b, v0_a = cdir / "dre_v0.jsonl", cdir / "dre_v0.answers.jsonl"
    v1_b, v1_a = cdir / "dre_v1.jsonl", cdir / "dre_v1.answers.jsonl"
    if not (v0_b.exists() and v0_a.exists() and v1_b.exists() and v1_a.exists()):
        return {"tasks": 0, "agreed": 0, "disagreed": 0, "rejected": 0, "candidate_events_added": 0, "quarantined": 0}

    t0 = {t["input_hash"]: t for t in _read_jsonl(v0_b)[1:]}
    a0_by = {}
    for a in _read_jsonl(v0_a):
        ih = a["input_hash"]
        dre.validate_answer(a, t0[ih], coarse_ids=coarse_ids, fine_ids=all_fine_ids)
        a0_by[ih] = a

    t1 = {t["input_hash"]: t for t in _read_jsonl(v1_b)[1:]}
    a1_by = {}
    for a in _read_jsonl(v1_a):
        ih = a["input_hash"]
        dre.validate_answer(a, t1[ih], coarse_ids=coarse_ids, fine_ids=all_fine_ids)
        a1_by[ih] = a

    proposals_new: list[dict] = []
    disagreements_new: list[dict] = []
    cand_events_new: list[dict] = []
    quarantined_new: list[dict] = []
    agreed = 0
    disagreed = 0
    rejected = 0

    for ih, task0 in sorted(t0.items()):
        if ih not in a0_by or ih not in a1_by:
            continue
        ans0, ans1 = a0_by[ih], a1_by[ih]
        cand = task0["input"]["candidate"]
        if ans0["verdict"] == "reject" and ans1["verdict"] == "reject":
            rejected += 1
            continue
        ok, why = rp.agree(ans0, ans1)
        if not ok:
            disagreed += 1
            disagreements_new.append({
                "input_hash": ih,
                "candidate_id": cand.get("id"),
                "candidate_label": cand.get("label"),
                "reasons": why,
                "v0_verdict": ans0["verdict"],
                "v1_verdict": ans1["verdict"],
            })
            continue
        agreed += 1

        if _TAXONOMY_JARGON_DOMAIN_RX.search(str(ans0.get("name") or "")) or _TAXONOMY_JARGON_DOMAIN_RX.search(str(cand.get("label") or "")):
            quarantined_new.append({
                "quarantine_id": f"qprop.{ih[:16]}",
                "quarantine_type": "domain_proposal",
                "quarantine_reason": "taxonomy_jargon_or_meta_classification",
                "cycle": manifest["cycle"],
                "name": ans0.get("name"),
                "source_candidate_id": cand.get("id"),
            })
            continue

        norm_name = norm_label(str(ans0.get("name") or ""))
        if ans0["verdict"] == "accept_new_fine" and norm_name in known_prop_names:
            quarantined_new.append({
                "quarantine_id": f"qprop.{ih[:16]}",
                "quarantine_type": "domain_proposal",
                "quarantine_reason": "duplicate_of_existing_canonical_or_promoted_domain",
                "cycle": manifest["cycle"],
                "name": ans0.get("name"),
                "source_candidate_id": cand.get("id"),
            })
            continue

        if ans0["verdict"] == "accept_alias":
            ev_upstream = _resolve_alias_upstream(ans0["alias_target"], coarse_by_id, fine_by_id)
            ep_res = ep.classify_epistemic_domain(str(ans0["alias_target"]), str(ans0["name"]), ev_upstream)
            prop = {
                "id": f"local_alias.{ih[:16]}",
                "kind": "alias",
                "alias_target": ans0["alias_target"],
                "name": ans0["name"],
                "aliases": [a["text"] for a in ans0.get("aliases") or [] if isinstance(a, dict) and a.get("text")],
                "upstream": ev_upstream,
                "epistemic_class": ep_res["epistemic_class"],
                "angle_group": ep_res["angle_group"],
                "contributes_to_progress": ep_res["contributes_to_progress"],
                "requires_experimental_rigor": ep_res["requires_experimental_rigor"],
                "verdict": "accept_alias",
                "verdict_confidence": round(min(ans0["verdict_confidence"], ans1["verdict_confidence"]), 4),
                "source_candidate_id": cand.get("id"),
                "source_candidate_label": cand.get("label"),
                "cycle": manifest["cycle"],
            }
        else:
            merged_up = {
                k: round((ans0["upstream"].get(k, 0.0) + ans1["upstream"].get(k, 0.0)) / 2.0, 6)
                for k in sorted(set(ans0["upstream"]) | set(ans1["upstream"]))
            }
            tot_u = sum(merged_up.values()) or 1.0
            merged_up = {k: round(v / tot_u, 6) for k, v in merged_up.items()}
            did = cand.get("id") if str(cand.get("id", "")).startswith("f.") else f"f.{_slug(ans0['name'])}"
            merged_up = prune_nonsensical_upstreams(did, str(ans0["name"]), merged_up)
            raw_tps = rp.agreed_typed_parents(ans0, ans1)
            seen_tp_ids = {str(t.get("id") or "") for t in raw_tps if isinstance(t, dict) and t.get("id")}
            for src_ans in (ans0, ans1):
                for tp in src_ans.get("typed_parents") or []:
                    if not isinstance(tp, dict):
                        continue
                    tid = str(tp.get("id") or "")
                    if not tid or tid in seen_tp_ids or tid in merged_up or tid == did:
                        continue
                    tconf = float(tp.get("confidence") or 0.0)
                    if tconf >= 0.78:
                        seen_tp_ids.add(tid)
                        raw_tps.append({
                            "id": tid,
                            "rel": tp.get("rel", "via_content"),
                            "weight": round(float(tp.get("weight") or 0.5), 4),
                            "confidence": round(min(0.75, tconf * 0.85), 4),
                            "variant_agreed": False,
                        })
            raw_tps = cci.enrich_cross_cutting_sidelinks(
                did,
                str(ans0["name"]),
                merged_up,
                note=f"{cand.get('label') or ''} {cand.get('description') or ''}",
                known_ids=coarse_ids | all_fine_ids | {did},
                existing_typed_parents=raw_tps,
                event_edges=_read_jsonl(loop_dir / "event_implication_edges_local.jsonl"),
            )
            cand_field = cand.get("field")
            if cand_field in (None, "", "other"):
                cand_field = infer_field_from_upstream(merged_up) or cand_field
            prop_track = (
                "universal_floor"
                if (cand_field not in PRIORITY_ORDER[:6] or _LOW_PRIORITY_TRACK_RX.search(f"{did} {ans0['name']}"))
                else "high_value"
            )
            ep_res = ep.enforce_epistemic_placement(
                did,
                str(ans0["name"]),
                merged_up,
                note=str(cand.get("description") or ""),
                typed_parents=raw_tps,
                field=cand_field,
                track=prop_track,
            )
            ev_upstream = ep_res["upstream"]
            prop_aliases = [a["text"] for a in ans0.get("aliases") or [] if isinstance(a, dict) and a.get("text")]
            cand_lbl = str(cand.get("label") or "").strip()
            if (
                cand_lbl
                and norm_label(cand_lbl) != norm_label(ans0["name"])
                and not _TAXONOMY_JARGON_DOMAIN_RX.search(cand_lbl)
                and len(cand_lbl.split()) <= 5
                and cand_lbl.lower() not in {x.lower() for x in prop_aliases}
            ):
                prop_aliases.append(cand_lbl)
            prop = {
                "id": f"local_promo.{ih[:16]}",
                "kind": "fine_domain",
                "domain_id": did,
                "name": ans0["name"],
                "name_variants": sorted({ans0["name"], ans1["name"]}),
                "aliases": prop_aliases,
                "field": ep_res["field"],
                "track": ep_res["track"],
                "upstream": ep_res["upstream"],
                "typed_parents": ep_res["typed_parents"],
                "epistemic_class": ep_res["epistemic_class"],
                "angle_group": ep_res["angle_group"],
                "contributes_to_progress": ep_res["contributes_to_progress"],
                "requires_experimental_rigor": ep_res["requires_experimental_rigor"],
                "verdict": ans0["verdict"],
                "verdict_confidence": round(min(ans0["verdict_confidence"], ans1["verdict_confidence"]), 4),
                "source_candidate_id": cand.get("id"),
                "source_candidate_label": cand.get("label"),
                "cycle": manifest["cycle"],
                "status": "proposed",
            }
            if norm_name:
                known_prop_names.add(norm_name)

        if cand.get("proposal_key"):
            prop["proposal_key"] = cand["proposal_key"]
        if cand.get("source_event_ids"):
            prop["source_event_ids"] = list(cand["source_event_ids"])
        proposals_new.append(prop)
        for idx, ev in enumerate(ans0.get("candidate_events") or []):
            stmt = str(ev.get("statement") or "")
            foc = str(ev.get("focus") or "")
            lint_errs = esl.lint_statement(stmt, foc)
            map_res = nx.assess_mappability(stmt, focus=foc)
            filler_hit = bool(_BANNED_FILLER_RX.search(stmt))
            if lint_errs or not map_res["mappable"] or filler_hit or not ev_upstream:
                reasons = [e["code"] for e in lint_errs]
                if not map_res["mappable"]:
                    reasons.append(f"non_mappable:{map_res['reason']}")
                if filler_hit:
                    reasons.append("cliche_filler")
                if not ev_upstream:
                    reasons.append("empty_upstream")
                quarantined_new.append({
                    "quarantine_id": f"lcev.{ih[:12]}.{idx:02d}",
                    "quarantine_type": "candidate_event",
                    "quarantine_reason": ",".join(reasons),
                    "cycle": manifest["cycle"],
                    "statement": stmt,
                    "focus": foc,
                })
                continue
            ev_out = {
                "id": f"lcev.{ih[:12]}.{idx:02d}",
                "source_candidate_id": cand.get("id"),
                "domain_id": prop.get("domain_id") or prop.get("alias_target"),
                "domain_name": prop["name"],
                "upstream": ev_upstream,
                "epistemic_class": prop.get("epistemic_class"),
                "angle_group": prop.get("angle_group"),
                "contributes_to_progress": prop.get("contributes_to_progress"),
                "requires_experimental_rigor": prop.get("requires_experimental_rigor"),
                **ev,
            }
            ev_out["agency"] = normalize_event_agency(stmt, foc, str(ev_out.get("agency") or ""))
            if ev_out.get("track") != "negative_utility" and (
                prop.get("track") == "universal_floor"
                or _LOW_PRIORITY_TRACK_RX.search(f"{ev_out.get('domain_id', '')} {prop['name']}")
            ):
                ev_out["track"] = "universal_floor"
            cand_events_new.append(ev_out)

    prop_cards_a = {
        str(p.get("domain_id")): {"id": str(p["domain_id"]), "label": str(p.get("name") or p["domain_id"]), "aliases": list(p.get("aliases") or [])}
        for p in _read_jsonl(loop_dir / "domain_proposals_local.jsonl") + proposals_new
        if p.get("domain_id")
    }
    cards_idx_a = {**coarse_by_id, **fine_by_id, **prop_cards_a}
    for ev_out in cand_events_new:
        did_e = str(ev_out.get("domain_id") or "")
        mems_a = [
            {"domain": str(ud), "rel": str(ev_out.get("relation_type") or "content"), "weight": float(uw or 0.5)}
            for ud, uw in (ev_out.get("upstream") or {}).items()
            if str(ud) in cards_idx_a
        ]
        if not mems_a and did_e in cards_idx_a:
            mems_a = [{"domain": did_e, "rel": "content", "weight": 1.0}]
        fine_a = [{"domain": did_e, "rel": "content", "weight": 0.7}] if (did_e.startswith("f.") and did_e in cards_idx_a) else []
        fd_a = fda.audit_and_propose_fine_details(
            str(ev_out.get("statement") or ""),
            {"fine": [], "exact_hits": [], "inferred_knowledge_domains": []},
            mems_a,
            fine_a,
            [],
            cards_idx_a,
            focus=str(ev_out.get("focus") or ""),
            auto_propose=True,
        )
        ev_out["proposed_domains"] = fd_a["proposed_domains"]
        ev_out["fine_detail_audit"] = fd_a

    p_added = _append_jsonl_unique(loop_dir / "domain_proposals_local.jsonl", proposals_new, lambda r: r["id"])
    d_added = _append_jsonl_unique(loop_dir / "domain_disagreements_local.jsonl", disagreements_new, lambda r: r["input_hash"])
    e_added = _append_jsonl_unique(loop_dir / "candidate_events_local.jsonl", cand_events_new, lambda r: r["id"])
    ext_q_added = fda.append_proposed_domains_queue(cand_events_new, loop_dir / "extracted_domain_proposals_local.jsonl") if cand_events_new else 0
    reinc_stats = fda.reincorporate_approved_fine_domains(root, loop_dir, apply=True) if p_added > 0 else {"events_updated": 0, "fine_links_reincorporated": 0}
    q_added = _append_jsonl_unique(
        loop_dir / "quarantined_pollution_local.jsonl",
        quarantined_new,
        lambda r: r.get("quarantine_id") or r.get("id") or can.canonical_json(r),
    ) if quarantined_new else 0
    return {
        "tasks": len(t0),
        "agreed": agreed,
        "disagreed": disagreed,
        "rejected": rejected,
        "proposals_added": p_added,
        "disagreements_added": d_added,
        "candidate_events_added": e_added,
        "extracted_proposals_queued": ext_q_added,
        "fine_reincorporation": reinc_stats,
        "quarantined": q_added,
        "style_audit": sd.audit_style_diversity([str(ev.get("statement") or "") for ev in cand_events_new]),
    }


def _ingest_stage_b(cdir: Path, manifest: dict, loop_dir: Path) -> dict[str, Any]:
    out: dict[str, Any] = {
        "tasks": 0,
        "drafted_added": 0,
        "code_depth_fixed": 0,
        "relevance_judged": 0,
        "relevance_relevant": 0,
        "rarity_events": 0,
        "rarity_approximated": 0,
        "rarity_no_basis": 0,
    }
    drafted_stmts: list[str] = []
    sf_b, sf_a = cdir / "sf_draft.jsonl", cdir / "sf_draft.answers.jsonl"
    if sf_b.exists() and sf_a.exists():
        b_lines, a_lines, ans_by_tid = _filter_batch_answers(sf_b, sf_a)
        if len(b_lines) > 1:
            errs = sf.check_drafts(b_lines, a_lines)
            if errs:
                raise ValueError(f"sf_draft answers invalid: {errs[:3]}")
            specs_all = manifest.get("specs_snapshot") or []
            tasks_matched = [json.loads(l) for l in b_lines[1:]]
            drafts = {t["input"]["item"]["id"]: {"statement": ans_by_tid[t["task_id"]]["statement"], "focus": ans_by_tid[t["task_id"]]["focus"]} for t in tasks_matched}
            specs = [s for s in specs_all if s["id"] in drafts]
            events = sf.events_from_drafts(specs, drafts)
            specs_by_id = {s["id"]: s for s in specs}

            clean_sf: list[dict] = []
            quarantined_sf: list[dict] = []
            fixed_depth = 0
            for ev in events:
                stmt = str(ev.get("statement") or "")
                foc = str(ev.get("focus") or "")
                if foc.strip().lower() == "the narrator" and foc.strip() not in stmt:
                    if re.search(r"\bI\b", stmt):
                        foc = "I"
                    elif re.search(r"\bmy\b", stmt):
                        foc = "my"
                    ev["focus"] = foc
                lerrs = esl.lint_statement(stmt, foc)
                if lerrs:
                    quarantined_sf.append({
                        "quarantine_id": ev["id"],
                        "quarantine_type": "drafted_sf_event",
                        "quarantine_reason": ",".join(e["code"] for e in lerrs),
                        "cycle": manifest["cycle"],
                        "statement": stmt,
                        "focus": foc,
                    })
                    continue
                cd = sf_depth.code_depth(specs_by_id[ev["id"]])
                if cd:
                    ev["notes"].update(cd)
                    fixed_depth += 1
                clean_sf.append(ev)
                drafted_stmts.append(stmt)

            added = _append_jsonl_unique(loop_dir / "drafted_sf_events.jsonl", clean_sf, lambda r: r["id"])
            if quarantined_sf:
                _append_jsonl_unique(
                    loop_dir / "quarantined_pollution_local.jsonl",
                    quarantined_sf,
                    lambda r: r.get("quarantine_id") or r.get("id") or can.canonical_json(r),
                )
            out["tasks"] += len(specs)
            out["drafted_added"] = added
            out["code_depth_fixed"] = fixed_depth

    rel_b, rel_a = cdir / "rel_judge.jsonl", cdir / "rel_judge.answers.jsonl"
    if rel_b.exists() and rel_a.exists():
        b_lines, a_lines, ans_by_tid = _filter_batch_answers(rel_b, rel_a)
        if len(b_lines) > 1:
            errs = ev_rel.check_answers(b_lines, a_lines)
            if errs:
                raise ValueError(f"rel_judge answers invalid: {errs[:3]}")
            tasks = [json.loads(l) for l in b_lines[1:]]
            answers = [json.loads(l) for l in a_lines]
            done_eids = {t["input"].get("event_id") or (t["input"].get("item") or {}).get("id") for t in tasks}
            rel_rows = [r for r in (manifest.get("relevance_snapshot") or []) if r["id"] in done_eids]
            updated_rows, rel_sum = ev_rel.ingest(rel_rows, tasks, answers)
            for row in updated_rows:
                if row.get("relevant") is False:
                    row["status"] = "rejected_irrelevant"
            _append_jsonl_unique(loop_dir / "judged_relevance_local.jsonl", updated_rows, lambda r: r["id"])
            out["tasks"] += len(rel_rows)
            out["relevance_judged"] = rel_sum["answered"]
            out["relevance_relevant"] = rel_sum["relevant"]

    rv0_b, rv0_a = cdir / "rarity_v0.jsonl", cdir / "rarity_v0.answers.jsonl"
    rv1_b, rv1_a = cdir / "rarity_v1.jsonl", cdir / "rarity_v1.answers.jsonl"
    if rv0_b.exists() and rv0_a.exists() and rv1_b.exists() and rv1_a.exists():
        b0_all, a0_all, _ = _filter_batch_answers(rv0_b, rv0_a)
        b1_all, a1_all, _ = _filter_batch_answers(rv1_b, rv1_a)
        t0_by_ih = {json.loads(l)["input_hash"]: l for l in b0_all[1:]}
        a0_by_ih = {json.loads(l)["input_hash"]: l for l in a0_all}
        t1_by_ih = {json.loads(l)["input_hash"]: l for l in b1_all[1:]}
        a1_by_ih = {json.loads(l)["input_hash"]: l for l in a1_all}
        paired_ih = sorted(set(a0_by_ih) & set(a1_by_ih) & set(t0_by_ih) & set(t1_by_ih))
        if paired_ih:
            b0 = [b0_all[0]] + [t0_by_ih[ih] for ih in paired_ih]
            a0 = [a0_by_ih[ih] for ih in paired_ih]
            b1 = [b1_all[0]] + [t1_by_ih[ih] for ih in paired_ih]
            a1 = [a1_by_ih[ih] for ih in paired_ih]
            errs0 = er.check_answers(b0, a0)
            errs1 = er.check_answers(b1, a1)
            if errs0 or errs1:
                raise ValueError(f"rarity answers invalid: {(errs0 + errs1)[:3]}")
            tasks = [json.loads(l) for l in b0[1:]] + [json.loads(l) for l in b1[1:]]
            answers = [json.loads(l) for l in a0] + [json.loads(l) for l in a1]
            cal = ra.load_calibration(ra.CALIBRATION_X4 if ra.CALIBRATION_X4.exists() else ra.CALIBRATION)
            results, r_sum = er.ingest(tasks, answers, calibration=cal)
            _append_jsonl_unique(loop_dir / "approximated_rarity_local.jsonl", results, lambda r: r["event_id"])
            out["tasks"] += r_sum["events"]
            out["rarity_events"] = r_sum["events"]
            out["rarity_approximated"] = r_sum["approximated"]
            out["rarity_no_basis"] = len(r_sum["no_basis"])

    out["style_audit"] = sd.audit_style_diversity(drafted_stmts)
    return out


def ingest_cycle(
    cycle_dir: Path,
    *,
    root: Path = ROOT,
    loop_dir: Path | None = None,
    run_profiles: bool = True,
    profile_slugs: list[str] | None = None,
    milestone_every: int = 500,
    open_pool_path: Path | None = None,
    open_eval_sample_size: int = 100,
    retrain_every: int = 1,
) -> dict[str, Any]:
    """Validate & ingest one cycle's completed answers, then run Stage C & Stage D."""
    root = Path(root)
    cdir = Path(cycle_dir)
    loop_dir = Path(loop_dir) if loop_dir is not None else (root / "data/library/local_loop")
    manifest = json.loads((cdir / "manifest.json").read_text(encoding="utf-8"))
    state = load_state(loop_dir)

    coarse = load_cards(root / "data/coarse/seed_v3.jsonl")
    fine_cards = load_fine(root / "data/fine/fine_v1.jsonl")
    coarse_by_id = {c["id"]: c for c in coarse}
    fine_by_id = {c["id"]: c for c in fine_cards}
    fine_ids = set(fine_by_id)

    st_a = _ingest_stage_a(cdir, manifest, coarse_by_id, fine_ids, loop_dir, root=root, fine_by_id=fine_by_id)
    st_b = _ingest_stage_b(cdir, manifest, loop_dir)

    bank_rows = b4o.load_bank_v4_effective(root, loop_dir)
    bank_count = len(bank_rows)
    local_proposals = _read_jsonl(loop_dir / "domain_proposals_local.jsonl")
    local_cand = _read_jsonl(loop_dir / "candidate_events_local.jsonl")
    local_sf = _read_jsonl(loop_dir / "drafted_sf_events.jsonl")
    total_bank_plus_local = bank_count + len(local_sf) + len(local_cand)
    next_m = int(state.get("milestone_next", milestone_every))
    will_trigger_milestone = milestone_every > 0 and total_bank_plus_local >= next_m

    # Stage C: CPU neurosymbolic extractor retrain (gated by retrain_every or milestone) + evals
    model_path = loop_dir / "extractor_model.joblib"
    need_retrain = (
        not model_path.exists()
        or will_trigger_milestone
        or (int(manifest["cycle"]) % max(1, int(retrain_every)) == 0)
    )
    if need_retrain:
        clf = nx.NeurosymbolicClassifier(root).fit()
        tmp_model = model_path.with_name(model_path.name + f".tmp.{os.getpid()}")
        clf.save(tmp_model)
        os.replace(tmp_model, model_path)
    else:
        clf = nx.NeurosymbolicClassifier.load(model_path)

    run_evals_now = run_profiles and need_retrain
    open_eval = ote.evaluate_open_text(clf) if run_evals_now else {"skipped": True}
    hard_eval = ote.evaluate_hard_cases(clf) if run_evals_now else {"skipped": True}
    prof_summary: dict[str, Any] = {"skipped": True}
    if run_evals_now:
        prof_summary = p2l.run_profiles(
            slugs=profile_slugs or p2l.DEFAULT_TEN_PUBLIC,
            classifier=clf,
            out_dir=loop_dir / "public_profiles",
            use_llm=False,
        )

    # Stage D: Event-implication mining + Benefuture Domain Graph & BTS Export refresh
    imp_path = loop_dir / "event_implication_edges_local.jsonl"
    known_all_ids = (
        set(coarse_by_id)
        | set(fine_by_id)
        | {str(p.get("domain_id")) for p in local_proposals if p.get("domain_id")}
    )
    cards_idx = {**coarse_by_id, **fine_by_id}
    if need_retrain or not imp_path.exists():
        imp_edges = cci.mine_event_implication_edges(
            bank_rows + local_sf + local_cand,
            known_all_ids,
            clf=clf,
            cards_by_id=cards_idx,
            local_proposals=local_proposals,
        )
        _write_jsonl(imp_path, imp_edges)
    else:
        meta_edges = cci.mine_event_implication_edges(
            bank_rows + local_sf + local_cand,
            known_all_ids,
            clf=None,
            cards_by_id=cards_idx,
            local_proposals=local_proposals,
        )
        by_pair = {(e["source"], e["target"]): e for e in _read_jsonl(imp_path)}
        for e in meta_edges:
            by_pair.setdefault((e["source"], e["target"]), e)
        _write_jsonl(imp_path, [by_pair[k] for k in sorted(by_pair)])

    graph = bts.export_domain_graph(
        root,
        include_provisional=True,
        local_proposals_path=loop_dir / "domain_proposals_local.jsonl",
        event_implications_path=imp_path,
    )
    (loop_dir / "bf_domain_graph_v1.json").write_text(json.dumps(graph, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    bts_records, bts_summary = bts.export_bank_bts_templates(root)
    _write_jsonl(loop_dir / "bf_bts_templates_v1.jsonl", bts_records)
    if bts_summary["invalid_templates"] != 0:
        raise RuntimeError(f"BTS validation failed: {bts_summary['errors']}")

    # Update persistent state
    state["cycle"] = max(int(state.get("cycle", 0)), int(manifest["cycle"]))
    state["seen_domain_ids"] = sorted(set(state.get("seen_domain_ids") or []) | set(manifest.get("domain_candidate_ids") or []))
    state["seen_spec_ids"] = sorted(set(state.get("seen_spec_ids") or []) | set(manifest.get("source_first_spec_ids") or []) | set(manifest.get("relevance_row_ids") or []))
    state["seen_rarity_ids"] = sorted(set(state.get("seen_rarity_ids") or []) | set(manifest.get("rarity_event_ids") or []))
    state["agreed_proposals_count"] = len(local_proposals)
    state["disagreements_count"] = len(_read_jsonl(loop_dir / "domain_disagreements_local.jsonl"))
    state["candidate_events_count"] = len(local_cand)
    state["drafted_events_count"] = len(local_sf)
    state["judged_relevance_count"] = len(_read_jsonl(loop_dir / "judged_relevance_local.jsonl"))
    state["approximated_rarity_count"] = len(_read_jsonl(loop_dir / "approximated_rarity_local.jsonl"))
    state["last_cycle_at"] = _utc_now()

    # Check every-500-entry milestone review gate (LI.122: pause, draw 50 random entries, & run unseen open-eval 100)
    milestone_triggered = None
    if will_trigger_milestone:
        fixed_eval = open_eval if not open_eval.get("skipped") else ote.evaluate_open_text(clf)
        fixed_mastery = ote.update_fixed_mastery(state, fixed_eval, retire_after_milestones=2)
        seen_mastery = set(state.get("fixed_mastery_milestones") or [])
        seen_mastery.add(next_m)
        state["fixed_mastery_milestones"] = sorted(seen_mastery)

        pool_p = (
            Path(open_pool_path)
            if open_pool_path is not None
            else (
                (loop_dir / "open_internet_pool.jsonl")
                if (loop_dir / "open_internet_pool.jsonl").exists()
                else ote.DEFAULT_OPEN_POOL
            )
        )
        open_m_eval = ote.evaluate_open_internet_milestone(
            clf,
            loop_dir=loop_dir,
            milestone=next_m,
            sample_size=open_eval_sample_size,
            pool_path=pool_p,
            seen_ids=set(state.get("seen_open_eval_ids") or []),
        )
        if open_m_eval.get("sampled_ids"):
            state["seen_open_eval_ids"] = sorted(set(state.get("seen_open_eval_ids") or []) | set(open_m_eval["sampled_ids"]))
        if open_m_eval.get("low_pool_warning") or open_m_eval.get("status") == "pool_empty_or_exhausted":
            log_host_script_command(
                root,
                f"cd {root} && python3 tools/fetch_open_eval_corpus.py --count 600",
                f"Milestone {next_m}: open_internet_pool.jsonl low/exhausted ({open_m_eval.get('pool_unseen_after', 0)} unseen left)",
            )

        sample_p, audit_p = _write_milestone_audit(
            loop_dir,
            next_m,
            bank_rows,
            local_sf,
            local_cand,
            open_eval_summary=open_m_eval,
            fixed_mastery=fixed_mastery,
        )
        state["paused_for_review"] = True
        state["pending_milestone"] = next_m
        state["milestone_next"] = next_m + int(milestone_every)
        milestone_triggered = {
            "milestone": next_m,
            "total_entries": total_bank_plus_local,
            "sample_path": str(sample_p),
            "audit_path": str(audit_p),
            "open_eval50": open_m_eval,
            "fixed_mastery": fixed_mastery,
        }

    save_state(loop_dir, state)

    summary = {
        "cycle": manifest["cycle"],
        "completed_at": _utc_now(),
        "stage_a": st_a,
        "stage_b": st_b,
        "stage_c_profiles": {k: v for k, v in prof_summary.items() if k != "entities"},
        "stage_c_open_text": open_eval,
        "stage_c_open_text_hard_cases": hard_eval,
        "stage_d_bf_export": {"domain_graph": graph["stats"], "bts": bts_summary},
        "milestone_triggered": milestone_triggered,
        "paused_for_review": bool(state.get("paused_for_review")),
        "state_counts": {
            "bank_v4": bank_count,
            "local_proposals": state["agreed_proposals_count"],
            "local_candidate_events": state["candidate_events_count"],
            "local_drafted_sf_events": state["drafted_events_count"],
            "total_bank_plus_local": total_bank_plus_local,
        },
    }
    (cdir / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    with (loop_dir / "cycles_log.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(can.canonical_json(summary) + "\n")
    return summary


def run_cycle_with_backend(
    backend,
    *,
    root: Path = ROOT,
    loop_dir: Path | None = None,
    domains_per_cycle: int = 6,
    events_per_cycle: int = 6,
    rarity_per_cycle: int = 6,
    model_tag: str = "local-mlx:mock",
    run_profiles: bool = True,
    profile_slugs: list[str] | None = None,
    milestone_every: int = 500,
    tolerant: bool = True,
    open_eval_sample_size: int = 100,
    retrain_every: int = 1,
) -> dict[str, Any]:
    """Run Prepare -> Run Batches via `backend` -> Ingest cleanly for one cycle."""
    ldir = Path(loop_dir) if loop_dir is not None else (Path(root) / "data/library/local_loop")
    st_pre = load_state(ldir)
    next_cdir = ldir / "cycles" / f"cycle_{int(st_pre.get('cycle', 0)) + 1:04d}"
    manifest_p = next_cdir / "manifest.json"
    if manifest_p.exists() and not (next_cdir / "summary.json").exists():
        manifest = json.loads(manifest_p.read_text(encoding="utf-8"))
        prep = {"cycle": manifest["cycle"], "cycle_dir": str(next_cdir), "manifest": manifest}
    else:
        if next_cdir.exists() and not (next_cdir / "summary.json").exists():
            shutil.rmtree(next_cdir, ignore_errors=True)
        prep = prepare_cycle(
            root=root,
            loop_dir=loop_dir,
            domains_per_cycle=domains_per_cycle,
            events_per_cycle=events_per_cycle,
            rarity_per_cycle=rarity_per_cycle,
            model_tag=model_tag,
        )
    cdir = Path(prep["cycle_dir"])
    manifest = prep["manifest"]
    ctx = lr.ValidationContext.load_default(root)

    quarantined: list[dict] = []
    for key in ("dre_v0", "dre_v1", "sf_draft", "rel_judge", "rarity_v0", "rarity_v1"):
        bp = manifest["paths"].get(key)
        if bp and Path(bp).exists():
            ap = Path(bp).with_suffix(".answers.jsonl")
            metrics = lr.run_batch(Path(bp), ap, backend=backend, ctx=ctx, resume=True, model_tag=model_tag)
            if metrics["failed"]:
                if not tolerant:
                    raise RuntimeError(f"Cycle {prep['cycle']} batch {key} had failures: {metrics['errors'][:3]}")
                for err in metrics["errors"]:
                    quarantined.append({"cycle": prep["cycle"], "batch": key, **err})

    if quarantined:
        _write_jsonl(cdir / "quarantined_tasks.jsonl", quarantined)

    summary = ingest_cycle(
        cdir,
        root=root,
        loop_dir=loop_dir,
        run_profiles=run_profiles,
        profile_slugs=profile_slugs,
        milestone_every=milestone_every,
        open_eval_sample_size=open_eval_sample_size,
        retrain_every=retrain_every,
    )
    summary["quarantined_count"] = len(quarantined)
    return summary


def main(argv: list[str] | None = None) -> int:
    os.chdir(ROOT)
    ap = argparse.ArgumentParser(description="Run 24/7 traceable Life Image + Benefuture local loop.")
    ap.add_argument("--backend", choices=("mlx", "server", "spool"), default="mlx")
    ap.add_argument("--model-id", default=lr.DEFAULT_MODEL_ID)
    ap.add_argument("--api-base", default=lr.DEFAULT_API_BASE or "http://127.0.0.1:8080/v1")
    ap.add_argument("--loop-dir", type=Path, default=ROOT / "data/library/local_loop")
    ap.add_argument("--domains-per-cycle", type=int, default=6)
    ap.add_argument("--events-per-cycle", type=int, default=6)
    ap.add_argument("--rarity-per-cycle", type=int, default=6)
    ap.add_argument("--milestone-every", type=int, default=500, help="Pause every N entries for random-50 quality audit")
    ap.add_argument("--ack-milestone", type=int, default=None, help="Clear paused milestone N after human/agent quality review")
    ap.add_argument("--run-open-eval-milestone", type=int, default=None, help="Run random-100 unseen open-internet eval for milestone N and exit")
    ap.add_argument("--open-pool", type=Path, default=None, help="Optional open_internet_pool.jsonl override path")
    ap.add_argument("--open-eval-sample-size", type=int, default=100, help="Sample size for open-internet milestone eval")
    ap.add_argument("--retrain-every", type=int, default=5, help="Retrain CPU extractor every N cycles (and always at milestones)")
    ap.add_argument("--stop-after-added", type=int, default=0, help="Stop daemon cleanly after adding >= N net new entries (0=disabled)")
    ap.add_argument("--stop-at-total", type=int, default=0, help="Stop daemon cleanly once total bank+local entries >= N (idempotent across restarts; 0=disabled)")
    ap.add_argument("--retire-mastered", action="store_true", help="Retire fixed regression sentences mastered across >=2 milestones")
    ap.add_argument("--prepare-only", action="store_true", help="Only prepare next cycle batches")
    ap.add_argument("--ingest-only", type=Path, default=None, help="Ingest completed cycle directory")
    ap.add_argument("--once", action="store_true", help="Run one cycle and exit")
    ap.add_argument("--daemon", action="store_true", help="Run continuously until paused at milestone or interrupted")
    ap.add_argument("--sleep-seconds", type=int, default=60)
    args = ap.parse_args(argv)

    if args.retire_mastered:
        st = load_state(args.loop_dir)
        streaks = st.get("fixed_sentence_streaks") or {}
        ready_ids = sorted(sid for sid, val in streaks.items() if int(val or 0) >= 2)
        res = ote.retire_mastered_sentences(
            ready_ids,
            milestone=st.get("pending_milestone") or st.get("cycle"),
        )
        print(json.dumps(res, indent=2, sort_keys=True))
        return 0

    if args.run_open_eval_milestone is not None:
        m_num = int(args.run_open_eval_milestone)
        st = load_state(args.loop_dir)
        model_path = args.loop_dir / "extractor_model.joblib"
        clf = nx.NeurosymbolicClassifier.load(model_path) if model_path.exists() else nx.NeurosymbolicClassifier(ROOT).fit()
        pool_p = (
            args.open_pool
            if args.open_pool is not None
            else (
                (args.loop_dir / "open_internet_pool.jsonl")
                if (args.loop_dir / "open_internet_pool.jsonl").exists()
                else ote.DEFAULT_OPEN_POOL
            )
        )
        open_m_eval = ote.evaluate_open_internet_milestone(
            clf,
            loop_dir=args.loop_dir,
            milestone=m_num,
            sample_size=args.open_eval_sample_size,
            pool_path=pool_p,
            seen_ids=set(st.get("seen_open_eval_ids") or []),
        )
        if open_m_eval.get("sampled_ids"):
            st["seen_open_eval_ids"] = sorted(set(st.get("seen_open_eval_ids") or []) | set(open_m_eval["sampled_ids"]))

        seen_mastery = set(st.get("fixed_mastery_milestones") or [])
        if m_num not in seen_mastery:
            fixed_eval = ote.evaluate_open_text(clf)
            fixed_mastery = ote.update_fixed_mastery(st, fixed_eval, retire_after_milestones=2)
            seen_mastery.add(m_num)
            st["fixed_mastery_milestones"] = sorted(seen_mastery)
        else:
            streaks = st.get("fixed_sentence_streaks") or {}
            ready = sorted(sid for sid, val in streaks.items() if int(val or 0) >= 2)
            fixed_mastery = {
                "retire_after_milestones": 2,
                "active_count": len(streaks),
                "passing_now_count": sum(1 for v in streaks.values() if int(v or 0) > 0),
                "all_passing_now": bool(streaks) and all(int(v or 0) > 0 for v in streaks.values()),
                "ready_to_retire": ready,
                "streaks": streaks,
            }
        save_state(args.loop_dir, st)

        audit_path = args.loop_dir / f"milestone_{m_num}_audit.md"
        if audit_path.exists():
            txt = audit_path.read_text(encoding="utf-8")
            m_hdr = re.search(r"\n## Open-Internet Random-\d+ Extraction Eval", txt)
            if m_hdr:
                txt = txt[:m_hdr.start()].rstrip() + "\n"
            extra = "\n".join(_render_open_eval_markdown(open_m_eval, fixed_mastery))
            audit_path.write_text(txt.rstrip() + "\n" + extra + "\n", encoding="utf-8")

        print(json.dumps({"milestone": m_num, "open_eval50": open_m_eval, "fixed_mastery": fixed_mastery}, indent=2, sort_keys=True))
        return 0

    if args.ack_milestone is not None:
        st = load_state(args.loop_dir)
        pending = st.get("pending_milestone")
        if st.get("paused_for_review") and pending != args.ack_milestone:
            print(f"ERROR: pending milestone is {pending}, not {args.ack_milestone}", file=sys.stderr)
            return 2
        st["paused_for_review"] = False
        st["pending_milestone"] = None
        save_state(args.loop_dir, st)
        print(json.dumps({"acknowledged_milestone": args.ack_milestone, "paused_for_review": False, "milestone_next": st.get("milestone_next")}, indent=2))
        if not (args.once or args.daemon or args.prepare_only or args.ingest_only):
            return 0

    if args.ingest_only is not None:
        summary = ingest_cycle(args.ingest_only, root=ROOT, loop_dir=args.loop_dir, milestone_every=args.milestone_every)
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0

    if args.backend == "spool" or args.prepare_only:
        tag = SUBAGENT_MODEL_TAG if args.backend == "spool" else lr.short_model_tag(args.model_id)
        prep = prepare_cycle(
            root=ROOT,
            loop_dir=args.loop_dir,
            domains_per_cycle=args.domains_per_cycle,
            events_per_cycle=args.events_per_cycle,
            rarity_per_cycle=args.rarity_per_cycle,
            model_tag=tag,
        )
        print(json.dumps({"cycle": prep["cycle"], "cycle_dir": prep["cycle_dir"], "paths": prep["manifest"]["paths"]}, indent=2))
        return 0

    if args.backend == "server":
        backend = lr.OpenAiCompatBackend(args.api_base, args.model_id)
    else:
        if not lr.model_cached_locally(args.model_id):
            print(
                f"ERROR: MLX model {args.model_id!r} is not cached locally yet.\n"
                f"Run in your macOS Terminal: hf download {args.model_id}\n"
                f"Or use `--backend spool --prepare-only` for orchestrated subagent execution.",
                file=sys.stderr,
            )
            return 2
        backend = lr.MlxBackend(args.model_id, local_files_only=True)

    tag = lr.short_model_tag(args.model_id)
    bank_base = len(b4o.load_bank_v4_effective(ROOT, args.loop_dir))
    st_init = load_state(args.loop_dir)
    start_total = bank_base + int(st_init.get("drafted_events_count", 0)) + int(st_init.get("candidate_events_count", 0))

    _lock_fh = None
    if args.daemon and not args.once:
        Path(args.loop_dir).mkdir(parents=True, exist_ok=True)
        lock_path = Path(args.loop_dir) / "grow_daemon.lock"
        _lock_fh = lock_path.open("a+", encoding="utf-8")
        try:
            fcntl.flock(_lock_fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("Another local_loop daemon is already running (lock held). Exiting.", flush=True)
            _lock_fh.close()
            return 0
        _lock_fh.seek(0)
        _lock_fh.truncate()
        _lock_fh.write(f"{os.getpid()}\n")
        _lock_fh.flush()

    try:
        while True:
            st = load_state(args.loop_dir)
            if st.get("paused_for_review"):
                m = st.get("pending_milestone")
                print(
                    f"PAUSED FOR QUALITY REVIEW at milestone {m}. "
                    f"Inspect {args.loop_dir / f'milestone_{m}_audit.md'} and acknowledge with: "
                    f"python3 tools/local_loop.py --ack-milestone {m}",
                    flush=True,
                )
                return 0
            cur_total_pre = bank_base + int(st.get("drafted_events_count", 0)) + int(st.get("candidate_events_count", 0))
            if args.stop_at_total > 0 and cur_total_pre >= args.stop_at_total:
                print(
                    f"TARGET TOTAL REACHED: total={cur_total_pre} >= {args.stop_at_total}. Exiting cleanly.",
                    flush=True,
                )
                return 0
            try:
                summary = run_cycle_with_backend(
                    backend,
                    root=ROOT,
                    loop_dir=args.loop_dir,
                    domains_per_cycle=args.domains_per_cycle,
                    events_per_cycle=args.events_per_cycle,
                    rarity_per_cycle=args.rarity_per_cycle,
                    model_tag=tag,
                    milestone_every=args.milestone_every,
                    open_eval_sample_size=args.open_eval_sample_size,
                    retrain_every=args.retrain_every,
                )
                print(json.dumps(summary, indent=2, sort_keys=True), flush=True)
                if summary.get("paused_for_review"):
                    mt = summary.get("milestone_triggered") or {}
                    print(
                        f"MILESTONE {mt.get('milestone')} REACHED ({mt.get('total_entries')} entries). "
                        f"Paused automatically for review: {mt.get('audit_path')}",
                        flush=True,
                    )
                    return 0
                cur_total = int((summary.get("state_counts") or {}).get("total_bank_plus_local") or 0)
                if args.stop_at_total > 0 and cur_total >= args.stop_at_total:
                    print(
                        f"TARGET TOTAL REACHED: total={cur_total} >= {args.stop_at_total}. Exiting cleanly.",
                        flush=True,
                    )
                    return 0
                if args.stop_after_added > 0 and (cur_total - start_total) >= args.stop_after_added:
                    print(
                        f"CANARY TARGET REACHED: added {cur_total - start_total} entries "
                        f"(total={cur_total}, target_delta={args.stop_after_added}). Exiting cleanly.",
                        flush=True,
                    )
                    return 0
            except lr.ServerPausedError:
                print("Local LLM server is paused to free RAM; sleeping until resumed...", flush=True)
                if not args.daemon or args.once:
                    return 0
            except (urllib.error.URLError, ConnectionError, TimeoutError, OSError) as exc:
                if not args.daemon or args.once:
                    raise
                print(f"[{_utc_now()}] Transient server/network error ({type(exc).__name__}: {exc}); sleeping 15s...", flush=True)
                time.sleep(15)
                continue
            if not args.daemon or args.once:
                return 0
            time.sleep(max(5, args.sleep_seconds))
    finally:
        if _lock_fh is not None:
            try:
                fcntl.flock(_lock_fh.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
            _lock_fh.close()


if __name__ == "__main__":
    raise SystemExit(main())
