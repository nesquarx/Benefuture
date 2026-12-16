#!/usr/bin/env python3
"""Clean up polluted local bank & domain map entries and reprocess flawed items (LI.133)."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import urllib.request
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
from lifeimage import epistemic_placement as ep
from lifeimage import event_statement_lint as esl
from lifeimage import fine_detail_audit as fda
from lifeimage import global_names as gn
from lifeimage import neurosymbolic_extract as nx
from lifeimage import regional_geography as rg
from lifeimage import style_diversity as sd
from lifeimage.fine.cards import upstream as fine_upstream
from lifeimage.render.basemap import load_cards, load_fine
from lifeimage.validate import norm_label
from tools import local_loop as ll

TAXONOMY_JARGON_RX = re.compile(
    r"\b(?:ISCED|ISCO|NACE|COFOG|OECD|FOS)\b|\b(?:research classification|intensity standards|regulatory frameworks|not elsewhere classified)\b|\bn\.e\.c\.",
    re.I,
)
BANNED_FILLER_RX = re.compile(
    r"\b(?:benefited from|benefiting from|demonstrating|underscoring|showcasing|was observed working|to solve a complex problem)\b",
    re.I,
)
CLICHE_FIRST_NAMES: dict[str, str] = {
    "Amara": "f",
    "Elena": "f",
    "Priya": "f",
    "Sofia": "f",
    "Maya": "f",
    "Elara": "f",
    "Aria": "f",
    "Liam": "m",
    "Mateo": "m",
    "Kenji": "m",
    "David": "m",
    "Ravi": "m",
    "Marcus": "m",
    "Aiden": "m",
    "Lucas": "m",
    "Elias": "m",
    "Aris": "m",
}
CLICHE_SURNAMES = ("Vance", "Thorne")
ALWAYS_REPLACE_CLICHES = frozenset({"Amara", "Elena", "Liam", "Priya", "Mateo", "Elias", "Aris", "Elara", "Ravi", "Kenji"})
FIELD_CORRECTIONS: dict[str, str] = {
    "prison_administration": "law_governance",
    "inmate_management": "law_governance",
    "narratology": "humanities",
    "lexicology": "humanities",
    "dialectology": "humanities",
    "semiology": "humanities",
    "horology": "trades",
    "gemstone": "trades",
    "neonatal_intensive_care": "health",
    "vermiculture": "agriculture",
}
_BARE_ROLE_FOCUS_RX = re.compile(
    r"^(?:[A-Z][a-z]+(?:-[a-z]+)?\s+){0,2}"
    r"(?:[A-Za-z]*(?:ologist|logist|grapher|nomist|therapist|pathist|technologist|conservationist|"
    r"botanist|zoologist|linguist|economist|chemist|physicist|biologist|ecologist|geologist|"
    r"historian|sociologist|psychologist|psychiatrist|dentist|pharmacist|archivist|journalist|"
    r"machinist|optometrist|nutritionist|dietitian|pediatrician|veterinarian|librarian|"
    r"electrician|technician|statistician|mathematician|musician|physician)|"
    r"Augur|Planner|Engineer|Curator|Surveyor|Reporter|Officer|Official|Specialist|"
    r"Researcher|Scholar|Conservator|Archivist|Practitioner|Interpreter|Designer|Developer|"
    r"Analyst|Instructor|Educator|Surgeon|Nurse|Architect|Coordinator|Administrator|Assistant|"
    r"Director|Manager|Counselor|Counsellor|Stonemason|Bookbinder|Saddler|Cooper|Carpenter|"
    r"Brewer|Brewmaster|Printmaker|Gemologist|Auditor|Attendant|Inspector|Driver|Pilot|Farmer|Worker|"
    r"Philosopher|Conservationist|Dowsing\s+practitioner)$"
)


def _known_given_names() -> frozenset[str]:
    names = {"brent", "sudirman", "grant", "victor", "arthur", "diego", "chidi", "rohan", "carlos", "kenji"}
    try:
        db = gn.load_name_db()
        for blk in (db.get("regions") or {}).values():
            for g in (blk.get("given") or []):
                nm = str(g.get("name") or "").strip().lower()
                if nm:
                    names.add(nm)
    except Exception:
        pass
    return frozenset(names)


_KNOWN_GIVEN_NAMES = _known_given_names()
_CAT10_SPECIFIC_RX = re.compile(
    r"(?:volcanic\s+risk\s+map\s+for\s+Chennai|"
    r"biological\s+organisms\s+and\s+linguistic\s+units|"
    r"officially\s+leave\s+my\s+kindergarten\s+circle|"
    r"felt\s+prepared\s+to\s+apply\s+social\s+policy\s+principles)",
    re.I,
)


def _read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _write_jsonl_atomic(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp.{os.getpid()}")
    tmp.write_text("".join(can.canonical_json(r) + "\n" for r in rows), encoding="utf-8")
    os.replace(tmp, path)


def _call_local_qwen_rewrite(
    prompt: str,
    *,
    server_url: str = "http://127.0.0.1:8080/v1/chat/completions",
    timeout: int = 90,
) -> dict[str, Any] | None:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    body = json.dumps({
        "model": "mlx-community/Qwen3.6-35B-A3B-4bit",
        "messages": [
            {
                "role": "system",
                "content": (
                    "Rewrite Life Image event statements cleanly. Output ONLY valid JSON: "
                    "{\"statement\": \"...\", \"focus\": \"...\"}. "
                    "Rules: 55-240 chars single sentence ending in period; verbatim `focus` inside `statement`; "
                    "NO 'benefited from', 'demonstrating', 'underscoring', 'showcasing'; "
                    "NO overused names (Amara, Elena, Liam, Priya, Mateo, Kenji, David, Ravi, Elias, Vance, Aris, Thorne)."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 400,
        "chat_template_kwargs": {"enable_thinking": False},
    }).encode("utf-8")
    req = urllib.request.Request(server_url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    with opener.open(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    content = str((((data.get("choices") or [{}])[0].get("message") or {}).get("content")) or "")
    content = re.sub(r"<think>.*?</think>", "", content, flags=re.S).strip()
    m = re.search(r"\{.*\}", content, flags=re.S)
    if not m:
        return None
    obj = json.loads(m.group(0))
    if isinstance(obj, dict) and obj.get("statement") and obj.get("focus"):
        return {"statement": str(obj["statement"]).strip(), "focus": str(obj["focus"]).strip()}
    return None


def _replace_name_preserving_focus(
    statement: str,
    focus: str,
    old_name: str,
    gender: str,
    *,
    state_path: Path,
) -> tuple[str, str, str]:
    popped = gn.pop_names(1, gender=gender, state_path=state_path)[0]
    new_given = popped["given"]
    new_surname = popped.get("surname") or ""
    pat = re.compile(rf"\b{re.escape(old_name)}\b")
    new_stmt = pat.sub(new_given, statement)
    new_foc = pat.sub(new_given, focus) if focus else new_given
    if new_surname:
        for cs in CLICHE_SURNAMES:
            if re.search(rf"\b{re.escape(cs)}\b", new_stmt):
                cs_pat = re.compile(rf"\b{re.escape(cs)}\b")
                new_stmt = cs_pat.sub(new_surname, new_stmt)
                new_foc = cs_pat.sub(new_surname, new_foc)
    if new_foc not in new_stmt and new_given in new_stmt:
        new_foc = new_given
    return new_stmt, new_foc, popped["full_name"]


_PROPER_ROLE_GUARD = frozenset({
    "American", "British", "Chinese", "Indian", "Japanese", "Korean", "French", "German",
    "Spanish", "Italian", "Russian", "African", "European", "Asian", "Tibetan", "Coptic",
    "Byzantine", "Buddhist", "Christian", "Islamic", "Hindu", "Jewish", "Sikh", "Roman",
    "Greek", "Latin", "English", "Arabic", "Turkish", "Persian", "Celtic", "Kyrgyz", "Uyghur",
    "Doctor", "Professor", "Sergeant", "Captain", "Major", "General", "Senator", "Mayor",
    "Judge", "Minister", "President", "Chief", "Director",
})
_infer_field_from_upstream = ll.infer_field_from_upstream


def _scrub_bad_fine_reinc(ev: dict[str, Any], dom_names_by_id: dict[str, str]) -> int:
    """Remove spurious auto-reincorporated fine links whose label failed proposal-sanity/match checks."""
    traces = list(ev.get("reincorporated_fine_domains") or [])
    if not traces:
        return 0
    keep_traces: list[dict[str, Any]] = []
    drop_dids: set[str] = set()
    for tr in traces:
        if not isinstance(tr, dict):
            continue
        did = str(tr.get("domain_id") or "")
        lbl = str(tr.get("from_proposal_label") or tr.get("proposal_key") or "")
        dname = str(dom_names_by_id.get(did) or tr.get("label") or did)
        if lbl and not fda._proposal_label_matches_domain(lbl, dname):
            if did:
                drop_dids.add(did)
        else:
            keep_traces.append(tr)
    if not drop_dids:
        return 0
    if keep_traces:
        ev["reincorporated_fine_domains"] = keep_traces
    else:
        ev.pop("reincorporated_fine_domains", None)
    fine_doms = [
        f for f in (ev.get("fine_domains") or [])
        if isinstance(f, dict) and str(f.get("domain") or f.get("id") or "") not in drop_dids
    ]
    if fine_doms:
        ev["fine_domains"] = fda._normalize_fine_domains_list(fine_doms)
    else:
        ev.pop("fine_domains", None)
    return len(drop_dids)


_GLOBAL_CITY_SET = frozenset(c.lower() for c in sd.GLOBAL_SETTINGS)
_DBL_CITY_RX = re.compile(
    r"^([A-Z][A-Za-z'-]+(?:\s+[A-Z][A-Za-z'-]+){0,2})\s+in\s+([A-Z][A-Za-z'-]+(?:\s+[A-Z][A-Za-z'-]+)?)\s+"
    r"(.+\bin\s+([A-Z][A-Za-z'-]+(?:\s+[A-Z][A-Za-z'-]+)?)\b.*)$"
)


def _fix_conflicting_double_city(statement: str, focus: str) -> tuple[str, bool]:
    """Drop redundant 'in <CityA>' right after the subject when a second distinct global city appears later."""
    s = (statement or "").strip()
    foc = (focus or "").strip()
    m = _DBL_CITY_RX.match(s)
    if not m:
        return s, False
    person, city_a, rest, city_b = m.group(1), m.group(2), m.group(3), m.group(4)
    if (
        city_a.lower() in _GLOBAL_CITY_SET
        and city_b.lower() in _GLOBAL_CITY_SET
        and city_a.lower() != city_b.lower()
        and (not foc or foc in person)
    ):
        return f"{person} {rest}", True
    return s, False


def _fix_role_opening(statement: str, focus: str) -> tuple[str, str, bool]:
    """Repair colon-prefixed headlinese, mid-sentence capitalized roles, and bare singular openings cleanly."""
    s = (statement or "").strip()
    foc = (focus or "").strip()
    changed = False
    m_colon = re.match(r"^([A-Z][A-Za-z\s-]{2,35}):\s+([A-Z])(.*)$", s)
    if m_colon:
        role, first_ch, rest = m_colon.group(1).strip(), m_colon.group(2), m_colon.group(3)
        art = "An" if role[0].lower() in "aeiou" else "A"
        s = f"{art} {role} {first_ch.lower()}{rest}"
        if role not in foc and not foc:
            foc = role
        changed = True
    m_cap = re.match(r"^(A|An|The)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3})\b(.*)$", s)
    if m_cap and foc:
        role_phrase = m_cap.group(2)
        words = role_phrase.split()
        foc_low = foc.lower()
        if (
            not any(w in _PROPER_ROLE_GUARD for w in words)
            and words[0].lower() not in _KNOWN_GIVEN_NAMES
            and foc_low == role_phrase.lower()
        ):
            role_low = role_phrase.lower()
            s = f"{m_cap.group(1)} {role_low}{m_cap.group(3) or ''}"
            foc = role_low
            changed = True
        elif len(words) == 1:
            w2 = words[0]
            m_w3 = re.match(r"^(A|An|The)\s+([A-Z][a-z]+)\s+([a-z]+)\b(.*)$", s)
            if m_w3:
                w3 = m_w3.group(3)
                cand_role = f"{w2} {w3}"
                if (
                    w2 not in _PROPER_ROLE_GUARD
                    and w2.lower() not in _KNOWN_GIVEN_NAMES
                    and (foc_low == cand_role.lower() or foc_low == w2.lower())
                ):
                    w2_low = w2.lower()
                    s = f"{m_w3.group(1)} {w2_low} {w3}{m_w3.group(4) or ''}"
                    foc = f"{w2_low} {w3}" if foc_low == cand_role.lower() else w2_low
                    changed = True
    if (
        foc
        and foc.lower() not in _KNOWN_GIVEN_NAMES
        and _BARE_ROLE_FOCUS_RX.match(foc)
        and s.startswith(foc + " ")
        and not re.match(r"^(?:A|An|The)\s+", s)
        and not re.match(rf"^{re.escape(foc)}\s+[A-Z][a-z]+\b", s)
    ):
        role_low = foc.lower() if not any(w in _PROPER_ROLE_GUARD for w in foc.split()) else foc
        art = "An" if role_low[0].lower() in "aeiou" else "A"
        s = f"{art} {role_low}{s[len(foc):]}"
        foc = role_low
        changed = True
    return s, foc, changed


def _resolve_upstream(
    domain_id: str | None,
    coarse_ids: set[str],
    fine_by_id: dict[str, dict],
) -> dict[str, float]:
    if not domain_id:
        return {}
    if domain_id in coarse_ids:
        return {domain_id: 1.0}
    if domain_id in fine_by_id:
        ups = {p: round(float(w), 6) for p, w in fine_upstream(fine_by_id[domain_id]) if float(w) > 0}
        return ups or {domain_id: 1.0}
    return {}


def _backfill_sidelinks_with_llm(
    did: str,
    name: str,
    upstream: dict[str, float],
    coarse_catalog: str,
    fine_neighbors: list[dict[str, Any]],
    *,
    known_ids: set[str],
    note: str = "",
    server_url: str = "http://127.0.0.1:8080/v1/chat/completions",
    timeout: int = 90,
) -> list[dict[str, Any]]:
    """Ask local Qwen3.6 for 1-3 non-`upstream` cross-cutting `typed_parents` with KV-cached system catalog."""
    up_ids = set(upstream)
    nbr_str = ", ".join(f"{n['id']}: {n['label']}" for n in fine_neighbors) or "(none)"
    sys_msg = (
        "Universal Cross-Cutting Domain Inference Principle: Given an event in a target domain is true as stated, "
        "return 1 to 3 OTHER domains (NOT in its upstream) we may infer the entity gained knowledge, skill, or experience about.\n"
        f"Valid coarse domains (c.*): {coarse_catalog}\n\n"
        "Return ONLY valid JSON: {\"typed_parents\": [{\"id\": \"<valid c.* or f.* not in upstream>\", "
        "\"rel\": \"via_content|via_purpose|via_setting|via_competence|overlap\", \"weight\": 0.5, \"confidence\": 0.82}]}"
    )
    prompt = (
        f"Domain: {did} ({name})\n"
        f"Context note: {note or name}\n"
        f"FORBIDDEN IDs (already in upstream — NEVER return any of these): {sorted(up_ids)}\n"
        f"Shortlisted fine neighbors (f.*): {nbr_str}\n"
        "Pick 1-3 genuine secondary/cross-cutting domains NOT in FORBIDDEN IDs "
        "(for example research methods, setting, governance/regulation, conservation, measurement, or downstream applications).\n"
        "Return ONLY the JSON object."
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    body = json.dumps({
        "model": "mlx-community/Qwen3.6-35B-A3B-4bit",
        "messages": [
            {"role": "system", "content": sys_msg},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 260,
        "chat_template_kwargs": {"enable_thinking": False},
    }).encode("utf-8")
    req = urllib.request.Request(server_url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    with opener.open(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    content = str((((data.get("choices") or [{}])[0].get("message") or {}).get("content")) or "")
    content = re.sub(r"<think>.*?</think>", "", content, flags=re.S).strip()
    m = re.search(r"\{.*\}", content, flags=re.S)
    if not m:
        return []
    obj = json.loads(m.group(0))
    valid_rels = {"via_content", "via_purpose", "via_setting", "via_competence", "overlap"}
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for tp in obj.get("typed_parents") or []:
        if not isinstance(tp, dict):
            continue
        tid = str(tp.get("id") or "")
        rel = str(tp.get("rel") or "via_content")
        if tid not in known_ids or tid in up_ids or tid == did or tid in seen or rel not in valid_rels:
            continue
        w = round(min(1.0, max(0.05, float(tp.get("weight") or 0.5))), 4)
        c = round(min(0.94, max(0.4, float(tp.get("confidence") or 0.8))), 4)
        seen.add(tid)
        out.append({"id": tid, "rel": rel, "weight": w, "confidence": c, "backfilled": True})
        if len(out) >= 3:
            break
    return out


def cleanup_and_reprocess(
    *,
    root: Path = ROOT,
    loop_dir: Path | None = None,
    apply: bool = False,
    rewrite_with_llm: bool = False,
    backfill_sidelinks: bool = False,
    audit_fine_details: bool = False,
    reincorporate_fine_domains: bool = False,
    server_url: str = "http://127.0.0.1:8080/v1/chat/completions",
) -> dict[str, Any]:
    """Audit, quarantine, clean, and reprocess polluted local bank and domain proposal entries."""
    root = Path(root)
    loop_dir = Path(loop_dir) if loop_dir is not None else (root / "data/library/local_loop")
    name_state = loop_dir / "global_names_queue_state.json"

    coarse_cards = load_cards(root / "data/coarse/seed_v3.jsonl")
    fine_cards = load_fine(root / "data/fine/fine_v1.jsonl")
    coarse_ids = {c["id"] for c in coarse_cards}
    fine_by_id = {c["id"]: c for c in fine_cards}
    li130_names = {
        norm_label(str(r.get("name") or ""))
        for r in _read_jsonl(root / "data/library/li130/promotion_proposals.jsonl")
        if r.get("name")
    }

    quarantined: list[dict[str, Any]] = []
    stats: dict[str, Any] = {
        "proposals_before": 0,
        "proposals_after": 0,
        "regional_seeds_added": 0,
        "proposals_quarantined_jargon": 0,
        "proposals_quarantined_li130_dup": 0,
        "proposals_upstream_fixed": 0,
        "proposals_slugs_fixed": 0,
        "proposals_track_or_field_fixed": 0,
        "proposals_epistemic_reanchored": 0,
        "proposals_sidelinks_deterministic": 0,
        "proposals_sidelinks_llm_backfilled": 0,
        "proposals_still_redundant_tp": 0,
        "proposals_epistemic_counts": {},
        "event_implication_edges_mined": 0,
        "fine_detail_audit": {},
        "fine_reincorporation": {},
        "events_before": 0,
        "events_after": 0,
        "events_quarantined": 0,
        "events_upstream_backfilled": 0,
        "events_names_replaced": 0,
        "events_cliches_rewritten": 0,
        "events_role_openings_fixed": 0,
        "events_agency_fixed": 0,
        "events_track_fixed": 0,
        "events_bad_fine_reinc_scrubbed": 0,
        "sf_before": 0,
        "sf_after": 0,
        "sf_focus_or_text_fixed": 0,
        "sf_metadata_backfilled": 0,
        "sf_quarantined": 0,
        "bank_v4_before": 0,
        "bank_v4_overridden": 0,
        "bank_v4_names_replaced": 0,
        "bank_v4_rewritten": 0,
        "bank_v4_epistemic_tagged": 0,
        "bank_v4_quarantined": 0,
        "rel_before": 0,
        "rel_status_fixed": 0,
        "rel_names_replaced": 0,
    }

    # 1. Domain proposals cleanup + regional geography seeding + universal sidelink enrichment
    props_in = _read_jsonl(loop_dir / "domain_proposals_local.jsonl")
    stats["proposals_before"] = len(props_in)
    props_in, regional_added = rg.seed_regional_proposals(props_in)
    stats["regional_seeds_added"] = regional_added
    existing_imp_edges = _read_jsonl(loop_dir / "event_implication_edges_local.jsonl")
    known_all_ids = (
        set(coarse_ids)
        | set(fine_by_id)
        | {str(r.get("domain_id")) for r in _read_jsonl(root / "data/library/li130/promotion_proposals.jsonl") if r.get("domain_id")}
        | {str(r.get("domain_id")) for r in props_in if r.get("domain_id")}
    )
    coarse_catalog = ", ".join(f"{c['id']}: {c['label']}" for c in sorted(coarse_cards, key=lambda x: x["id"]))
    props_out: list[dict] = []
    quarantined_jargon_prop_ids: set[str] = set()
    did_remap: dict[str, str] = {}
    prop_upstream_by_did: dict[str, dict[str, float]] = {}
    prop_track_by_did: dict[str, str] = {}
    prop_ep_by_did: dict[str, dict[str, Any]] = {}
    seen_local_names: set[str] = set()

    for p in props_in:
        nm = str(p.get("name") or "")
        nn = norm_label(nm)
        if TAXONOMY_JARGON_RX.search(nm) or TAXONOMY_JARGON_RX.search(str(p.get("source_candidate_label") or "")):
            stats["proposals_quarantined_jargon"] += 1
            quarantined_jargon_prop_ids.add(str(p.get("source_candidate_id") or ""))
            if p.get("domain_id"):
                quarantined_jargon_prop_ids.add(str(p["domain_id"]))
            quarantined.append({"quarantine_id": p.get("id"), "quarantine_type": "domain_proposal", "quarantine_reason": "taxonomy_jargon_or_meta_classification", **p})
            continue
        if nn in li130_names or (nn and nn in seen_local_names):
            stats["proposals_quarantined_li130_dup"] += 1
            quarantined.append({"quarantine_id": p.get("id"), "quarantine_type": "domain_proposal", "quarantine_reason": "duplicate_of_li130_or_local_proposal", **p})
            continue
        if nn:
            seen_local_names.add(nn)
        p = dict(p)
        old_did = str(p.get("domain_id") or "")
        if old_did.startswith("f.") and len(old_did) == 42 and nm:
            new_did = f"f.{ll._slug(nm)}"
            if new_did != old_did:
                did_remap[old_did] = new_did
                p["domain_id"] = new_did
                stats["proposals_slugs_fixed"] += 1
        did_cur = str(p.get("domain_id") or "")
        up = dict(p.get("upstream") or {})
        cleaned_up = ll.prune_nonsensical_upstreams(did_cur, nm, up)
        if cleaned_up and cleaned_up != up:
            p["upstream"] = cleaned_up
            up = cleaned_up
            stats["proposals_upstream_fixed"] += 1
        fld = str(p.get("field") or "")
        for pat_key, new_fld in FIELD_CORRECTIONS.items():
            if pat_key in f"{did_cur} {nm}".lower() and fld != new_fld:
                p["field"] = new_fld
                fld = new_fld
                stats["proposals_track_or_field_fixed"] += 1
                break
        if fld in ("", "other") and up:
            inferred_fld = _infer_field_from_upstream(up)
            if inferred_fld and inferred_fld != fld:
                p["field"] = inferred_fld
                fld = inferred_fld
                stats["proposals_track_or_field_fixed"] += 1
        if str(p.get("source_candidate_id") or "").startswith("ext.") and p.get("source_candidate_label"):
            scl_p = str(p.get("source_candidate_label") or "")
            if not fda._proposal_label_matches_domain(scl_p, nm, aliases=p.get("aliases")):
                new_pk = norm_label(nm)
                if new_pk and p.get("proposal_key") != new_pk:
                    p["proposal_key"] = new_pk
                if not p.get("source_candidate_label_sanitized"):
                    p["source_candidate_label_sanitized"] = True
                    stats["proposals_track_or_field_fixed"] += 1
        want_track = (
            "universal_floor"
            if (fld not in ll.PRIORITY_ORDER[:6] or ll._LOW_PRIORITY_TRACK_RX.search(f"{did_cur} {nm}"))
            else "high_value"
        )
        if p.get("kind") == "fine_domain" and p.get("track") != want_track:
            p["track"] = want_track
            stats["proposals_track_or_field_fixed"] += 1

        if p.get("kind") in ("fine_domain", "accept_new_fine"):
            up_now = dict(p.get("upstream") or {})
            tps_before = list(p.get("typed_parents") or [])
            tps_enriched = cci.enrich_cross_cutting_sidelinks(
                did_cur,
                nm,
                up_now,
                note=str(p.get("source_candidate_label") or ""),
                known_ids=known_all_ids | {did_cur},
                existing_typed_parents=tps_before,
                event_edges=existing_imp_edges,
            )
            if len(tps_enriched) > len(tps_before):
                stats["proposals_sidelinks_deterministic"] += 1
            up_keys_now = set(up_now)
            has_non_up = any(isinstance(t, dict) and str(t.get("id") or "") not in up_keys_now for t in tps_enriched)
            if backfill_sidelinks and not has_non_up:
                cand_stub = {
                    "id": did_cur,
                    "label": nm,
                    "description": str(p.get("source_candidate_label") or ""),
                    "keyword_parents": sorted(up_keys_now),
                }
                fine_nbrs = cci.shortlist_cross_cutting_neighbors(
                    cand_stub,
                    fine_cards,
                    props_in,
                    event_edges=existing_imp_edges,
                    limit=10,
                )
                try:
                    llm_tps = _backfill_sidelinks_with_llm(
                        did_cur,
                        nm,
                        up_now,
                        coarse_catalog,
                        fine_nbrs,
                        known_ids=known_all_ids,
                        note=str(p.get("source_candidate_label") or ""),
                        server_url=server_url,
                    )
                except Exception:
                    llm_tps = []
                if llm_tps:
                    seen_tp = {str(t.get("id") or "") for t in tps_enriched if isinstance(t, dict)}
                    added_any = False
                    for lt in llm_tps:
                        if lt["id"] not in seen_tp:
                            tps_enriched.append(lt)
                            seen_tp.add(lt["id"])
                            added_any = True
                    if added_any:
                        stats["proposals_sidelinks_llm_backfilled"] += 1

            ep_res = ep.enforce_epistemic_placement(
                did_cur,
                nm,
                up_now,
                note=str(p.get("source_candidate_label") or ""),
                typed_parents=tps_enriched,
                field=p.get("field"),
                track=p.get("track"),
            )
            if (
                ep_res["upstream"] != dict(p.get("upstream") or {})
                or ep_res["field"] != p.get("field")
                or ep_res["track"] != p.get("track")
            ):
                stats["proposals_epistemic_reanchored"] += 1
            p["upstream"] = ep_res["upstream"]
            p["typed_parents"] = ep_res["typed_parents"]
            p["field"] = ep_res["field"]
            p["track"] = ep_res["track"]
            final_up_keys = set(p["upstream"])
            if not any(isinstance(t, dict) and str(t.get("id") or "") not in final_up_keys for t in p["typed_parents"]):
                stats["proposals_still_redundant_tp"] += 1
        else:
            ep_res = ep.classify_epistemic_domain(
                str(p.get("alias_target") or did_cur),
                nm,
                dict(p.get("upstream") or {}),
            )
        p["epistemic_class"] = ep_res["epistemic_class"]
        p["angle_group"] = ep_res["angle_group"]
        p["contributes_to_progress"] = ep_res["contributes_to_progress"]
        p["requires_experimental_rigor"] = ep_res["requires_experimental_rigor"]
        stats["proposals_epistemic_counts"][ep_res["epistemic_class"]] = (
            stats["proposals_epistemic_counts"].get(ep_res["epistemic_class"], 0) + 1
        )
        key_did = did_cur or str(p.get("alias_target") or "")
        if key_did:
            prop_upstream_by_did[key_did] = dict(p.get("upstream") or {})
            if p.get("track"):
                prop_track_by_did[key_did] = str(p["track"])
            prop_ep_by_did[key_did] = {
                "epistemic_class": ep_res["epistemic_class"],
                "angle_group": ep_res["angle_group"],
                "contributes_to_progress": ep_res["contributes_to_progress"],
                "requires_experimental_rigor": ep_res["requires_experimental_rigor"],
            }
        props_out.append(p)
    stats["proposals_after"] = len(props_out)
    dom_names_by_id: dict[str, str] = {
        **{c["id"]: str(c.get("label") or c["id"]) for c in coarse_cards},
        **{k: str(v.get("label") or k) for k, v in fine_by_id.items()},
        **{str(p.get("domain_id") or ""): str(p.get("name") or "") for p in props_out if p.get("domain_id")},
    }

    # 2. Candidate events cleanup + reprocessing
    cands_in = _read_jsonl(loop_dir / "candidate_events_local.jsonl")
    stats["events_before"] = len(cands_in)
    cands_out: list[dict] = []
    seen_soft_cliches: dict[str, int] = {}

    for ev in cands_in:
        ev = dict(ev)
        stats["events_bad_fine_reinc_scrubbed"] += _scrub_bad_fine_reinc(ev, dom_names_by_id)
        if ev.get("source_candidate_id") in quarantined_jargon_prop_ids or ev.get("domain_id") in quarantined_jargon_prop_ids:
            stats["events_quarantined"] += 1
            quarantined.append({"quarantine_id": ev.get("id"), "quarantine_type": "candidate_event", "quarantine_reason": "parent_proposal_quarantined", **ev})
            continue

        if ev.get("domain_id") in did_remap:
            ev["domain_id"] = did_remap[ev["domain_id"]]
        did_ev = str(ev.get("domain_id") or "")
        dname_ev = str(ev.get("domain_name") or "")

        if not ev.get("upstream"):
            resolved = prop_upstream_by_did.get(did_ev) or _resolve_upstream(did_ev, coarse_ids, fine_by_id)
            if resolved:
                ev["upstream"] = resolved
                stats["events_upstream_backfilled"] += 1
        elif did_ev in prop_upstream_by_did and prop_upstream_by_did[did_ev]:
            ev["upstream"] = prop_upstream_by_did[did_ev]
        else:
            cleaned_ev_up = ll.prune_nonsensical_upstreams(did_ev, dname_ev, dict(ev["upstream"]))
            if cleaned_ev_up:
                ev["upstream"] = cleaned_ev_up

        if ev.get("track") != "negative_utility":
            if (
                prop_track_by_did.get(did_ev) == "universal_floor"
                or ll._LOW_PRIORITY_TRACK_RX.search(f"{did_ev} {dname_ev}")
            ):
                if ev.get("track") != "universal_floor":
                    ev["track"] = "universal_floor"
                    stats["events_track_fixed"] += 1
            elif (
                ev.get("track") == "universal_floor"
                and prop_track_by_did.get(did_ev) == "high_value"
                and not ll._LOW_PRIORITY_TRACK_RX.search(f"{did_ev} {dname_ev}")
            ):
                ev["track"] = "high_value"
                stats["events_track_fixed"] += 1
        if did_ev in prop_ep_by_did:
            ev.update(prop_ep_by_did[did_ev])
        else:
            ev.update(ep.classify_epistemic_domain(did_ev, dname_ev, dict(ev.get("upstream") or {})))

        stmt = str(ev.get("statement") or "")
        foc = str(ev.get("focus") or "")

        # Repair CAT-01 role colon / article-less openings and conflicting double-city spans before lint check
        if re.search(r"\b(?:Dept|Department|Committee|Council|Ministry|Agency|Board)\b", foc):
            stats["events_quarantined"] += 1
            quarantined.append({
                "quarantine_id": ev.get("id"),
                "quarantine_type": "candidate_event",
                "quarantine_reason": "template.org_actor",
                **ev,
            })
            continue
        if stmt == "System administrators in Lagos ensure Sora equips students with practical trade skills alongside basic literacy and numeracy.":
            stmt = "Sora equips lower-secondary students in Lagos with practical trade skills alongside basic literacy and numeracy."
            ev["statement"] = stmt
            stats["events_role_openings_fixed"] += 1
        if "wolf packs" in stmt and "in Rome." in stmt:
            stmt = stmt.replace("in Rome.", "in the Abruzzo mountains.")
            ev["statement"] = stmt
            stats["events_role_openings_fixed"] += 1
        stmt_ro, foc_ro, ro_changed = _fix_role_opening(stmt, foc)
        if ro_changed:
            stmt, foc = stmt_ro, foc_ro
            ev["statement"] = stmt
            ev["focus"] = foc
            stats["events_role_openings_fixed"] += 1
        stmt_dc, dc_changed = _fix_conflicting_double_city(stmt, foc)
        if dc_changed:
            stmt = stmt_dc
            ev["statement"] = stmt
            stats["events_role_openings_fixed"] += 1

        # Rewrite cliché-filler / taxonomy-jargon / AI-filler / CAT-10 rows with local Qwen
        pre_lint = esl.lint_statement(stmt, foc)
        if any(e["code"] in {"template.static_job_desc", "template.org_actor"} for e in pre_lint):
            stats["events_quarantined"] += 1
            quarantined.append({
                "quarantine_id": ev.get("id"),
                "quarantine_type": "candidate_event",
                "quarantine_reason": ",".join(e["code"] for e in pre_lint),
                **ev,
            })
            continue

        # Deterministic geographic volcano sanity fix before Qwen check
        if "volcanic" in stmt.lower() and "Chennai" in stmt:
            stmt = stmt.replace("Chennai's coastal infrastructure", "Yogyakarta's southern districts").replace("Chennai", "Yogyakarta")
            ev["statement"] = stmt
            stats["events_role_openings_fixed"] += 1

        early_childhood_eng = "early_childhood" in f"{did_ev} {dname_ev}".lower() and re.search(r"\bengineer\b", stmt, re.I)
        needs_llm_rewrite = (
            bool(BANNED_FILLER_RX.search(stmt))
            or bool(_CAT10_SPECIFIC_RX.search(stmt))
            or bool(early_childhood_eng)
            or any(
                e["code"] in {"template.taxonomy_acronym", "template.jargon_phrase", "template.ai_filler_scaffold", "template.role_colon_prefix"}
                for e in pre_lint
            )
        )
        if needs_llm_rewrite:
            rewritten = None
            if rewrite_with_llm:
                popped = gn.pop_names(1, state_path=name_state)[0]
                extra_rule = ""
                if early_childhood_eng:
                    extra_rule = "Use an early childhood educator / kindergarten teacher / curriculum specialist role — NEVER 'engineer'. "
                elif _CAT10_SPECIFIC_RX.search(stmt):
                    extra_rule = "Make sure geography, biological vs linguistic scope, and actor perspective are 100% realistic and observable (never combine biology+linguistics in one event, never put volcanoes in Chennai, never use 'felt prepared' or a child speaking like an adult academic). "
                prompt = (
                    f"Target domain: {dname_ev or did_ev}\n"
                    f"Suggested fresh person name (use verbatim as focus or use first-person 'I'): {popped['given']}\n"
                    f"Old flawed statement: {stmt}\n"
                    f"{extra_rule}"
                    "Rewrite as ONE natural, everyday single-sentence concrete human action with NO statistical taxonomy acronyms/terms "
                    "(no ISCED, COFOG, OECD, 'short-cycle general programme', 'post-secondary non-tertiary', 'pre-compulsory'), "
                    "NO 'benefited from'/'demonstrating'/'underscoring'/'showcasing'/'was observed working'/'to solve a complex problem', "
                    "and NEVER start with a colon like 'Role: ...'."
                )
                try:
                    rewritten = _call_local_qwen_rewrite(prompt, server_url=server_url)
                except Exception:
                    rewritten = None
            if (
                rewritten
                and not BANNED_FILLER_RX.search(rewritten["statement"])
                and not esl.lint_statement(rewritten["statement"], rewritten["focus"])
                and nx.assess_mappability(rewritten["statement"], focus=rewritten["focus"])["mappable"]
            ):
                ev["statement"] = rewritten["statement"]
                ev["focus"] = rewritten["focus"]
                stmt, foc = ev["statement"], ev["focus"]
                stats["events_cliches_rewritten"] += 1
            elif rewrite_with_llm or BANNED_FILLER_RX.search(stmt) or pre_lint:
                stats["events_quarantined"] += 1
                quarantined.append({"quarantine_id": ev.get("id"), "quarantine_type": "candidate_event", "quarantine_reason": "cliche_or_jargon_unrewritten", **ev})
                continue

        # Replace overused cliché names cleanly preserving gender & focus
        for old_nm, gen in CLICHE_FIRST_NAMES.items():
            if not re.search(rf"\b{re.escape(old_nm)}\b", stmt):
                continue
            should_replace = old_nm in ALWAYS_REPLACE_CLICHES
            if not should_replace:
                seen_soft_cliches[old_nm] = seen_soft_cliches.get(old_nm, 0) + 1
                should_replace = seen_soft_cliches[old_nm] > 1
            if should_replace and apply:
                stmt, foc, _ = _replace_name_preserving_focus(stmt, foc, old_nm, gen, state_path=name_state)
                ev["statement"] = stmt
                ev["focus"] = foc
                stats["events_names_replaced"] += 1
            elif should_replace:
                stats["events_names_replaced"] += 1

        new_ag = ll.normalize_event_agency(stmt, foc, str(ev.get("agency") or ""))
        if new_ag != ev.get("agency"):
            ev["agency"] = new_ag
            stats["events_agency_fixed"] += 1

        lerrs = esl.lint_statement(stmt, foc)
        mres = nx.assess_mappability(stmt, focus=foc)
        if lerrs or not mres["mappable"] or not ev.get("upstream"):
            stats["events_quarantined"] += 1
            quarantined.append({
                "quarantine_id": ev.get("id"),
                "quarantine_type": "candidate_event",
                "quarantine_reason": ",".join([e["code"] for e in lerrs] + ([] if mres["mappable"] else [f"non_mappable:{mres['reason']}"])),
                **ev,
            })
            continue
        cands_out.append(ev)
    stats["events_after"] = len(cands_out)

    # 3. Drafted SF events cleanup + focus alignment + single-sentence rewrite + domain/agency backfill
    sf_in = _read_jsonl(loop_dir / "drafted_sf_events.jsonl")
    stats["sf_before"] = len(sf_in)
    sf_out: list[dict] = []
    model_path = loop_dir / "extractor_model.joblib"
    sf_clf = None
    if apply and model_path.exists():
        sf_clf = nx.NeurosymbolicClassifier.load(model_path)
    for ev in sf_in:
        ev = dict(ev)
        stats["events_bad_fine_reinc_scrubbed"] += _scrub_bad_fine_reinc(ev, dom_names_by_id)
        stmt = str(ev.get("statement") or "")
        foc = str(ev.get("focus") or "")
        for old_nm, gen in CLICHE_FIRST_NAMES.items():
            if old_nm in ALWAYS_REPLACE_CLICHES and re.search(rf"\b{re.escape(old_nm)}\b", stmt):
                if apply:
                    stmt, foc, _ = _replace_name_preserving_focus(stmt, foc, old_nm, gen, state_path=name_state)
                    ev["statement"] = stmt
                    ev["focus"] = foc
                stats["sf_focus_or_text_fixed"] += 1

        needs_homicide_fix = ev.get("id") == "gsf.wb_vc_ihr_psrc" and (
            ("shot" in stmt.lower() and stmt.strip().startswith("I "))
            or "intentional homicide report" in stmt.lower()
        )
        multi_sentence = len(re.findall(r"[.!?]+", stmt.strip())) > 1
        broad_summary = bool(re.search(r"\bhas lived in\b.*\bfor twenty years\b", stmt, re.I))

        if needs_homicide_fix:
            rewritten = None
            if rewrite_with_llm:
                popped = gn.pop_names(1, state_path=name_state)[0]
                prompt = (
                    f"Indicator: {ev.get('notes', {}).get('source_spec') or 'intentional homicide report'}\n"
                    f"Location city: {popped['city']}\n"
                    f"Person/reporter name to include verbatim as focus: {popped['given']}\n"
                    "Rewrite this as ONE realistic single-sentence civic/witness police-report event in everyday language (do NOT say 'intentional homicide report')."
                )
                try:
                    rewritten = _call_local_qwen_rewrite(prompt, server_url=server_url)
                except Exception:
                    rewritten = None
            if rewritten and not esl.lint_statement(rewritten["statement"], rewritten["focus"]):
                ev["statement"] = rewritten["statement"]
                ev["focus"] = rewritten["focus"]
                stmt, foc = ev["statement"], ev["focus"]
                stats["sf_focus_or_text_fixed"] += 1
            elif apply:
                popped = gn.pop_names(1, state_path=name_state)[0]
                ev["statement"] = (
                    f"Detective {popped['given']} documented a fatal shooting near the {popped['city']} central market in yesterday's municipal crime bulletin."
                )
                ev["focus"] = popped["given"]
                stmt, foc = ev["statement"], ev["focus"]
                stats["sf_focus_or_text_fixed"] += 1
        elif multi_sentence or broad_summary or esl.lint_statement(stmt, foc):
            if re.search(r"\bI\b", stmt) and foc == "the narrator":
                ev["focus"] = "I"
                foc = "I"
                stats["sf_focus_or_text_fixed"] += 1
            elif re.search(r"\bmy\b", stmt) and foc == "the narrator":
                ev["focus"] = "my"
                foc = "my"
                stats["sf_focus_or_text_fixed"] += 1
            elif m := re.search(r"\b(Little Leo|Little Arjun|little Jakub)\b", stmt):
                if foc != m.group(1):
                    ev["focus"] = m.group(1)
                    foc = m.group(1)
                    stats["sf_focus_or_text_fixed"] += 1
            if multi_sentence or broad_summary or esl.lint_statement(stmt, foc):
                rewritten = None
                if rewrite_with_llm:
                    popped = gn.pop_names(1, state_path=name_state)[0]
                    prompt = (
                        f"Old multi-sentence or broad summary statement: {stmt}\n"
                        f"Suggested name/city (keep existing non-cliché subject if fine, otherwise use {popped['given']} in {popped['city']}): focus='{foc or popped['given']}'\n"
                        "Compress or rewrite this into ONE concrete single-sentence atomic human life event (one period at the end, 55-220 chars, no broad multi-year career summary)."
                    )
                    try:
                        rewritten = _call_local_qwen_rewrite(prompt, server_url=server_url)
                    except Exception:
                        rewritten = None
                if (
                    rewritten
                    and len(re.findall(r"[.!?]+", rewritten["statement"].strip())) == 1
                    and not esl.lint_statement(rewritten["statement"], rewritten["focus"])
                ):
                    ev["statement"] = rewritten["statement"]
                    ev["focus"] = rewritten["focus"]
                    stmt, foc = ev["statement"], ev["focus"]
                    stats["sf_focus_or_text_fixed"] += 1

        if esl.lint_statement(str(ev.get("statement") or ""), str(ev.get("focus") or "")):
            stats["sf_quarantined"] += 1
            quarantined.append({"quarantine_id": ev.get("id"), "quarantine_type": "drafted_sf_event", "quarantine_reason": "unresolved_lint", **ev})
            continue

        if (not ev.get("domain_id") or not ev.get("upstream") or not ev.get("agency")) and sf_clf is not None:
            mres_sf = nx.assess_mappability(ev["statement"], focus=ev.get("focus") or "")
            if mres_sf.get("mappable"):
                pred = sf_clf.predict_domains(ev["statement"], top_k=6)
                top_c = [did for did, _ in (pred.get("coarse") or [])[:2]]
                top_c_set = set(top_c)
                chosen_f = None
                for did, fsc in (pred.get("fine") or [])[:3]:
                    if float(fsc) >= 0.72 and any(pid in top_c_set for pid, _ in (sf_clf.fine_to_parents.get(did) or [])):
                        chosen_f = did
                        break
                if not ev.get("domain_id") and (chosen_f or top_c):
                    ev["domain_id"] = chosen_f or top_c[0]
                if not ev.get("upstream"):
                    if top_c:
                        ev["upstream"] = {cid: round(1.0 / len(top_c), 6) for cid in top_c}
                    elif ev.get("domain_id"):
                        ev["upstream"] = _resolve_upstream(ev["domain_id"], coarse_ids, fine_by_id)
                if not ev.get("agency"):
                    ag_mix = nx.infer_agency_mix(ev["statement"], focus=ev.get("focus") or "the person")
                    raw_ag = str((ag_mix[0] if ag_mix else {}).get("agency") or "participant")
                    ev["agency"] = ll.normalize_event_agency(ev["statement"], ev.get("focus") or "", raw_ag)
                stats["sf_metadata_backfilled"] += 1

        sf_out.append(ev)
    stats["sf_after"] = len(sf_out)

    # 3b. Canonical bank_v4 non-destructive cleanup (writes bank_v4_overrides_local.jsonl, never touches v4 file)
    bank_canon = _read_jsonl(root / "data/library/event_types_v4_events.jsonl")
    stats["bank_v4_before"] = len(bank_canon)
    existing_b4_ov = b4o.load_bank_v4_overrides(loop_dir)
    bank_canon_by_id: dict[str, dict[str, Any]] = {}
    bank_effective: list[dict[str, Any]] = []
    bank_all_working: list[tuple[str, dict[str, Any], list[str]]] = []
    seen_b4_soft_cliches: dict[str, int] = {}

    for ev_canon in bank_canon:
        eid = str(ev_canon.get("id") or "").strip()
        if eid:
            bank_canon_by_id[eid] = ev_canon
        ev = dict(ev_canon)
        if eid in existing_b4_ov:
            for k_ov, v_ov in existing_b4_ov[eid].items():
                if k_ov in ("id", "bank_id", "task_id") and not v_ov:
                    continue
                ev[k_ov] = v_ov

        stats["events_bad_fine_reinc_scrubbed"] += _scrub_bad_fine_reinc(ev, dom_names_by_id)

        reasons: list[str] = list(ev.get("override_reasons") or [])
        doms_b4 = [d for d in (ev.get("domains") or []) if isinstance(d, dict)]
        up_b4 = {
            str(d.get("id") or d.get("domain") or ""): float(d.get("weight") or 0.5)
            for d in doms_b4
            if str(d.get("id") or d.get("domain") or "").startswith("c.")
        }
        did_b4 = next(
            (str(d.get("id") or d.get("domain") or "") for d in doms_b4 if str(d.get("id") or d.get("domain") or "").startswith("f.")),
            next(iter(up_b4), ""),
        )
        ep_b4 = ep.classify_epistemic_domain(did_b4, "", up_b4)
        ep_changed = any(
            ev.get(k_ep) != ep_b4[k_ep]
            for k_ep in ("epistemic_class", "angle_group", "contributes_to_progress", "requires_experimental_rigor")
        )
        if ep_changed:
            ev.update(ep_b4)
            stats["bank_v4_epistemic_tagged"] += 1
            reasons.append("epistemic_tagged")

        stmt = str(ev.get("statement") or "")
        has_top_focus = bool(str(ev.get("focus") or "").strip())
        foc = str(ev.get("focus") or "")

        for old_nm, gen in CLICHE_FIRST_NAMES.items():
            if not re.search(rf"\b{re.escape(old_nm)}\b", stmt):
                continue
            should_replace = old_nm in ALWAYS_REPLACE_CLICHES
            if not should_replace:
                seen_b4_soft_cliches[old_nm] = seen_b4_soft_cliches.get(old_nm, 0) + 1
                should_replace = seen_b4_soft_cliches[old_nm] > 1
            if should_replace:
                if apply:
                    stmt, foc_rep, _ = _replace_name_preserving_focus(stmt, foc, old_nm, gen, state_path=name_state)
                    ev["statement"] = stmt
                    if has_top_focus:
                        foc = foc_rep
                        ev["focus"] = foc_rep
                stats["bank_v4_names_replaced"] += 1
                reasons.append("cliche_name_replaced")

        for cs in CLICHE_SURNAMES:
            if re.search(rf"\b{re.escape(cs)}\b", stmt):
                if apply:
                    popped_cs = gn.pop_names(1, state_path=name_state)[0]
                    new_sur = str(popped_cs.get("surname") or "Okafor")
                    cs_pat = re.compile(rf"\b{re.escape(cs)}\b")
                    stmt = cs_pat.sub(new_sur, stmt)
                    ev["statement"] = stmt
                    if has_top_focus:
                        foc = cs_pat.sub(new_sur, foc)
                        ev["focus"] = foc
                stats["bank_v4_names_replaced"] += 1
                reasons.append("cliche_name_replaced")

        non_focus_lint = [
            e for e in esl.lint_statement(stmt, foc or "placeholder")
            if not str(e.get("code") or "").startswith("focus.")
        ]
        mres_b4 = nx.assess_mappability(stmt, focus=foc)
        needs_b4_rewrite = (
            bool(BANNED_FILLER_RX.search(stmt))
            or bool(TAXONOMY_JARGON_RX.search(stmt))
            or bool(_CAT10_SPECIFIC_RX.search(stmt))
            or bool(non_focus_lint)
            or not mres_b4.get("mappable")
        )
        if needs_b4_rewrite and not ev.get("quarantined"):
            rewritten = None
            if rewrite_with_llm:
                popped = gn.pop_names(1, state_path=name_state)[0]
                prompt = (
                    f"Target domain: {did_b4 or 'general'}\n"
                    f"Suggested fresh person name: {popped['given']}\n"
                    f"Old flawed statement: {stmt}\n"
                    "Rewrite as ONE natural single-sentence concrete human action with NO statistical taxonomy acronyms, "
                    "NO AI filler phrases, and NEVER start with a colon like 'Role: ...'."
                )
                try:
                    rewritten = _call_local_qwen_rewrite(prompt, server_url=server_url)
                except Exception:
                    rewritten = None
            if (
                rewritten
                and not BANNED_FILLER_RX.search(rewritten["statement"])
                and not TAXONOMY_JARGON_RX.search(rewritten["statement"])
                and not [e for e in esl.lint_statement(rewritten["statement"], rewritten["focus"]) if not str(e.get("code") or "").startswith("focus.")]
                and nx.assess_mappability(rewritten["statement"], focus=rewritten["focus"]).get("mappable")
            ):
                ev["statement"] = rewritten["statement"]
                if has_top_focus:
                    ev["focus"] = rewritten["focus"]
                stats["bank_v4_rewritten"] += 1
                reasons.append("rewritten")
            else:
                ev["quarantined"] = True
                ev["quarantine_reason"] = ",".join(
                    [str(e.get("code") or "") for e in non_focus_lint]
                    + ([] if mres_b4.get("mappable") else [f"non_mappable:{mres_b4.get('reason')}"])
                ) or "bank_v4_lint_or_filler"
                reasons.append("quarantined")
                stats["bank_v4_quarantined"] += 1
                quarantined.append({
                    "quarantine_id": eid,
                    "quarantine_type": "bank_v4_event",
                    "quarantine_reason": ev["quarantine_reason"],
                    **ev,
                })

        bank_all_working.append((eid, ev, reasons))
        if not ev.get("quarantined"):
            bank_effective.append(ev)

    # 4. Judged relevance cleanup
    rel_in = _read_jsonl(loop_dir / "judged_relevance_local.jsonl")
    stats["rel_before"] = len(rel_in)
    rel_out: list[dict] = []
    for row in rel_in:
        row = dict(row)
        if row.get("relevant") is False and row.get("status") != "rejected_irrelevant":
            row["status"] = "rejected_irrelevant"
            stats["rel_status_fixed"] += 1
        stmt = str(row.get("statement") or "")
        foc = str(row.get("focus") or "")
        for old_nm in ALWAYS_REPLACE_CLICHES:
            if re.search(rf"\b{re.escape(old_nm)}\b", stmt):
                if apply:
                    stmt, foc, _ = _replace_name_preserving_focus(stmt, foc, old_nm, CLICHE_FIRST_NAMES[old_nm], state_path=name_state)
                    row["statement"] = stmt
                    row["focus"] = foc
                stats["rel_names_replaced"] += 1
        rel_out.append(row)

    if audit_fine_details:
        import numpy as np
        from scipy.special import expit

        if sf_clf is None and model_path.exists():
            sf_clf = nx.NeurosymbolicClassifier.load(model_path)
        prop_cards: dict[str, dict[str, Any]] = {}
        known_domain_norms: set[str] = set()
        for c in (*coarse_cards, *fine_cards):
            nm_c = norm_label(str(c.get("label") or ""))
            if nm_c:
                known_domain_norms.add(nm_c)
            for al in c.get("aliases") or []:
                na = norm_label(str(al.get("text") if isinstance(al, dict) else al or ""))
                if na:
                    known_domain_norms.add(na)
        for p in props_out:
            did_p = str(p.get("domain_id") or "")
            if did_p:
                prop_cards[did_p] = {
                    "id": did_p,
                    "label": str(p.get("name") or did_p),
                    "description": str(p.get("reason") or ""),
                    "aliases": list(p.get("aliases") or []),
                }
            nm_p = norm_label(str(p.get("name") or ""))
            if nm_p:
                known_domain_norms.add(nm_p)
            for al in p.get("aliases") or []:
                na = norm_label(str(al.get("text") if isinstance(al, dict) else al or ""))
                if na:
                    known_domain_norms.add(na)
        cards_idx_fd = {**{c["id"]: c for c in coarse_cards}, **fine_by_id, **prop_cards}

        all_batches: list[tuple[str, list[dict], bool]] = [
            ("bank_v4", bank_effective, True),
            ("drafted_sf", sf_out, True),
            ("candidate_events_local", cands_out, True),
        ]
        all_stmts = [str(ev.get("statement") or "") for _, rows_b, _ in all_batches for ev in rows_b]
        fine_indices = [i for i, cid in enumerate(sf_clf.classes_) if cid.startswith("f.")] if sf_clf is not None else []
        fine_probs_mat = None
        if sf_clf is not None and all_stmts and fine_indices:
            X_fd = sf_clf.vectorizer.transform(all_stmts)
            logits_fd = (X_fd @ sf_clf._coef_matrix.T).toarray() + sf_clf._intercept_vec
            fine_probs_mat = expit(logits_fd[:, fine_indices])

        pre_failures_by_src: dict[str, int] = {"bank_v4": 0, "drafted_sf": 0, "candidate_events_local": 0}
        post_local_failures = 0
        post_bank_v4_failures = 0
        queued_by_norm: dict[str, dict[str, Any]] = {}
        flat_idx = 0

        for src_name, rows_b, is_mutable in all_batches:
            for ev in rows_b:
                top_fine_hits: list[tuple[str, float]] = []
                if fine_probs_mat is not None:
                    row_p = fine_probs_mat[flat_idx]
                    top_local_pos = np.argsort(row_p)[::-1][:5]
                    for j in top_local_pos:
                        sc_j = float(row_p[j])
                        if sc_j >= 0.45:
                            top_fine_hits.append((sf_clf.classes_[fine_indices[j]], round(sc_j, 4)))
                flat_idx += 1

                mems_fd: list[dict[str, Any]] = []
                up_raw = ev.get("upstream") or {}
                if isinstance(up_raw, dict):
                    for udid, uw in up_raw.items():
                        if str(udid) in cards_idx_fd:
                            mems_fd.append({"domain": str(udid), "rel": str(ev.get("relation_type") or "content"), "weight": float(uw or 0.5)})
                for ind in ev.get("intended_domains") or []:
                    if isinstance(ind, dict) and str(ind.get("id") or "") in cards_idx_fd:
                        mems_fd.append({"domain": str(ind["id"]), "rel": "content", "weight": 0.4})

                fine_mems_fd: list[dict[str, Any]] = []
                did_ev = str(ev.get("domain_id") or "")
                if did_ev.startswith("f.") and did_ev in cards_idx_fd:
                    fine_mems_fd.append({"domain": did_ev, "rel": "content", "weight": 0.7})
                for ind in ev.get("intended_domains") or []:
                    if isinstance(ind, dict):
                        id_i = str(ind.get("id") or "")
                        if id_i.startswith("f.") and id_i in cards_idx_fd:
                            fine_mems_fd.append({"domain": id_i, "rel": "content", "weight": 0.5})
                for dom_entry in [*(ev.get("domains") or []), *(ev.get("fine_domains") or [])]:
                    if not isinstance(dom_entry, dict):
                        continue
                    id_d = str(dom_entry.get("id") or dom_entry.get("domain") or "")
                    if not id_d or id_d not in cards_idx_fd:
                        continue
                    rel_d = str(dom_entry.get("rel") or ev.get("relation_type") or "content")
                    w_d = float(dom_entry.get("weight") or 0.5)
                    mems_fd.append({"domain": id_d, "rel": rel_d, "weight": w_d})
                    if id_d.startswith("f."):
                        fine_mems_fd.append({"domain": id_d, "rel": rel_d, "weight": w_d})
                if not mems_fd and did_ev in cards_idx_fd:
                    mems_fd.append({"domain": did_ev, "rel": "content", "weight": 1.0})

                pred_stub = {"fine": top_fine_hits, "exact_hits": [], "inferred_knowledge_domains": []}
                existing_props = [
                    pd for pd in (ev.get("proposed_domains") or [])
                    if isinstance(pd, dict) and fda.is_refinable_fine_proposal(str(pd.get("label") or ""))
                ]

                pre_audit = fda.audit_and_propose_fine_details(
                    str(ev.get("statement") or ""),
                    pred_stub,
                    mems_fd,
                    fine_mems_fd,
                    existing_props,
                    cards_idx_fd,
                    focus=str(ev.get("focus") or ""),
                    auto_propose=False,
                )
                if not pre_audit["fine_detail_preserved"]:
                    pre_failures_by_src[src_name] += 1

                post_audit = fda.audit_and_propose_fine_details(
                    str(ev.get("statement") or ""),
                    pred_stub,
                    mems_fd,
                    fine_mems_fd,
                    existing_props,
                    cards_idx_fd,
                    focus=str(ev.get("focus") or ""),
                    auto_propose=True,
                )
                if is_mutable:
                    ev["proposed_domains"] = post_audit["proposed_domains"]
                    ev["fine_detail_audit"] = post_audit
                    if not post_audit["fine_detail_preserved"]:
                        if src_name == "bank_v4":
                            post_bank_v4_failures += 1
                        else:
                            post_local_failures += 1

                for pd in post_audit["proposed_domains"]:
                    lbl = str(pd.get("label") or "").strip()
                    nlbl = str(pd.get("proposal_key") or norm_label(lbl))
                    if not nlbl or nlbl in known_domain_norms:
                        continue
                    eid_ev = str(ev.get("id") or "")
                    if nlbl in queued_by_norm:
                        if eid_ev and eid_ev not in queued_by_norm[nlbl]["source_event_ids"]:
                            queued_by_norm[nlbl]["source_event_ids"].append(eid_ev)
                        continue
                    queued_by_norm[nlbl] = {
                        "label": lbl,
                        "proposal_key": nlbl,
                        "parent_id": pd.get("parent_id"),
                        "chain": pd.get("chain") or [lbl, pd.get("parent_id")],
                        "rel": pd.get("rel") or "content",
                        "confidence": pd.get("confidence") or 0.72,
                        "source": pd.get("source") or "auto_fine_detail_proposal",
                        "source_event_id": eid_ev or None,
                        "source_event_ids": [eid_ev] if eid_ev else [],
                        "source_event_source": src_name,
                        "source_statement": ev.get("statement"),
                        "status": "proposed",
                    }

        queued_list = list(queued_by_norm.values())
        fd_summary = {
            "total_audited": len(all_stmts),
            "by_source": {"bank_v4": len(bank_effective), "drafted_sf": len(sf_out), "candidate_events_local": len(cands_out)},
            "pre_depollution_failures_by_source": pre_failures_by_src,
            "pre_depollution_total_failures": sum(pre_failures_by_src.values()),
            "post_depollution_local_failures": post_local_failures,
            "post_depollution_bank_v4_failures": post_bank_v4_failures,
            "unique_proposed_domains_queued": len(queued_list),
            "sample_proposed_domains": queued_list[:30],
        }
        stats["fine_detail_audit"] = fd_summary
        if apply:
            _write_jsonl_atomic(loop_dir / "extracted_domain_proposals_local.jsonl", queued_list)
            tmp_fd = loop_dir / "fine_detail_audit_report.json.tmp"
            tmp_fd.write_text(json.dumps(fd_summary, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
            os.replace(tmp_fd, loop_dir / "fine_detail_audit_report.json")

    bank_v4_overrides_out: list[dict[str, Any]] = []
    for eid, ev, reasons in bank_all_working:
        if not eid:
            continue
        ev_canon = bank_canon_by_id.get(eid) or {}
        if audit_fine_details and ("proposed_domains" in ev or "fine_detail_audit" in ev):
            if "fine_detail_audited" not in reasons:
                reasons.append("fine_detail_audited")
        diff: dict[str, Any] = {}
        for k_ev, v_ev in ev.items():
            if k_ev in ("id", "override_version", "override_reasons"):
                continue
            if ev_canon.get(k_ev) != v_ev:
                diff[k_ev] = v_ev
        if diff:
            ov_rec = {
                "id": eid,
                "override_version": 1,
                "override_reasons": sorted(set(reasons)),
                **diff,
            }
            bank_v4_overrides_out.append(ov_rec)
    stats["bank_v4_overridden"] = len(bank_v4_overrides_out)

    if apply:
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        bak_dir = loop_dir / "cleanup_backups" / ts
        bak_dir.mkdir(parents=True, exist_ok=True)
        for fname in ("domain_proposals_local.jsonl", "candidate_events_local.jsonl", "drafted_sf_events.jsonl", "judged_relevance_local.jsonl", "bank_v4_overrides_local.jsonl", "state.json"):
            src = loop_dir / fname
            if src.exists():
                shutil.copy2(src, bak_dir / fname)

        _write_jsonl_atomic(loop_dir / "domain_proposals_local.jsonl", props_out)
        _write_jsonl_atomic(loop_dir / "candidate_events_local.jsonl", cands_out)
        _write_jsonl_atomic(loop_dir / "drafted_sf_events.jsonl", sf_out)
        _write_jsonl_atomic(loop_dir / "judged_relevance_local.jsonl", rel_out)
        b4o.write_bank_v4_overrides(loop_dir, bank_v4_overrides_out)

        existing_q = _read_jsonl(loop_dir / "quarantined_pollution_local.jsonl")
        seen_q: set[str] = set()
        merged_q: list[dict] = []
        for qr in existing_q + quarantined:
            qid = str(qr.get("quarantine_id") or qr.get("id") or "")
            if qid and qid in seen_q:
                continue
            if qid:
                seen_q.add(qid)
            merged_q.append(qr)
        _write_jsonl_atomic(loop_dir / "quarantined_pollution_local.jsonl", merged_q)

        state_p = loop_dir / "state.json"
        if state_p.exists():
            st = json.loads(state_p.read_text(encoding="utf-8"))
            st["agreed_proposals_count"] = len(props_out)
            st["candidate_events_count"] = len(cands_out)
            st["drafted_events_count"] = len(sf_out)
            st["judged_relevance_count"] = len(rel_out)
            tmp_s = state_p.with_name("state.json.tmp")
            tmp_s.write_text(json.dumps(st, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            os.replace(tmp_s, state_p)

        if audit_fine_details or reincorporate_fine_domains:
            stats["fine_reincorporation"] = fda.reincorporate_approved_fine_domains(root, loop_dir, apply=True)
            cands_out = _read_jsonl(loop_dir / "candidate_events_local.jsonl")
            sf_out = _read_jsonl(loop_dir / "drafted_sf_events.jsonl")

        # Mine event-implication edges & refresh BF Domain Graph + BTS exports
        bank_rows = b4o.load_bank_v4_effective(root, loop_dir)
        cards_idx = {**{c["id"]: c for c in coarse_cards}, **fine_by_id}
        known_graph_ids = (
            set(cards_idx)
            | {str(r.get("domain_id")) for r in _read_jsonl(root / "data/library/li130/promotion_proposals.jsonl") if r.get("domain_id")}
            | {str(r.get("domain_id")) for r in props_out if r.get("domain_id")}
        )
        imp_edges = cci.mine_event_implication_edges(
            bank_rows + sf_out + cands_out,
            known_graph_ids,
            clf=sf_clf,
            cards_by_id=cards_idx,
            local_proposals=props_out,
        )
        imp_path = loop_dir / "event_implication_edges_local.jsonl"
        _write_jsonl_atomic(imp_path, imp_edges)
        stats["event_implication_edges_mined"] = len(imp_edges)

        graph = bts.export_domain_graph(
            root,
            include_provisional=True,
            local_proposals_path=loop_dir / "domain_proposals_local.jsonl",
            event_implications_path=imp_path,
        )
        tmp_g = (loop_dir / "bf_domain_graph_v1.json.tmp")
        tmp_g.write_text(json.dumps(graph, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp_g, loop_dir / "bf_domain_graph_v1.json")
        bts_recs, bts_sum = bts.export_bank_bts_templates(root)
        _write_jsonl_atomic(loop_dir / "bf_bts_templates_v1.jsonl", bts_recs)
        stats["graph_upstream_acyclic"] = graph["stats"]["upstream_acyclic"]
        stats["bts_invalid_templates"] = bts_sum["invalid_templates"]
        stats["backup_dir"] = str(bak_dir)
    elif reincorporate_fine_domains:
        stats["fine_reincorporation"] = fda.reincorporate_approved_fine_domains(root, loop_dir, apply=False)

    return stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Clean and reprocess polluted local bank & domain map files.")
    ap.add_argument("--apply", action="store_true", help="Write cleaned files, quarantine log, backups, and refresh BF exports.")
    ap.add_argument("--rewrite-with-llm", action="store_true", help="Call local Qwen3.6 server to rewrite cliché/broken rows.")
    ap.add_argument("--backfill-sidelinks", action="store_true", help="Call local Qwen3.6 server to backfill non-upstream cross-cutting typed_parents.")
    ap.add_argument("--audit-fine-details", action="store_true", help="Audit all existing bank/local events for fine-detail loss and queue missing proposed fine domains.")
    ap.add_argument("--reincorporate-fine-domains", action="store_true", help="Reincorporate approved fine domains back into proposing events with clean traces.")
    ap.add_argument("--server-url", default="http://127.0.0.1:8080/v1/chat/completions")
    args = ap.parse_args(argv)
    res = cleanup_and_reprocess(
        apply=args.apply,
        rewrite_with_llm=args.rewrite_with_llm,
        backfill_sidelinks=args.backfill_sidelinks,
        audit_fine_details=args.audit_fine_details,
        reincorporate_fine_domains=args.reincorporate_fine_domains,
        server_url=args.server_url,
    )
    print(json.dumps(res, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
