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

from lifeimage import bf_bts_export as bts
from lifeimage import canonical as can
from lifeimage import epistemic_placement as ep
from lifeimage import event_statement_lint as esl
from lifeimage import global_names as gn
from lifeimage import neurosymbolic_extract as nx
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
    r"Brewer|Brewmaster|Printmaker|Gemologist|Auditor|Attendant|Inspector|Driver|Pilot|Farmer|Worker)$"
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


def _fix_role_opening(statement: str, focus: str) -> tuple[str, str, bool]:
    """Repair colon-prefixed headlinese and bare singular role openings cleanly."""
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
    if re.match(r"^The\s+[A-Z][a-z]+\s+[a-z]+\b", s) and foc and foc in s and foc.lower() in s.lower():
        m_cap = re.match(r"^(The)\s+([A-Z][a-z]+)\s+([a-z]+)\b(.*)$", s)
        if m_cap and f"{m_cap.group(2)} {m_cap.group(3)}".lower() == foc.lower():
            new_role = f"{m_cap.group(2).lower()} {m_cap.group(3)}"
            s = f"{m_cap.group(1)} {new_role}{m_cap.group(4)}"
            foc = new_role
            changed = True
    if (
        foc
        and foc.lower() not in _KNOWN_GIVEN_NAMES
        and _BARE_ROLE_FOCUS_RX.match(foc)
        and s.startswith(foc + " ")
        and not re.match(r"^(?:A|An|The)\s+", s)
    ):
        art = "An" if foc[0].lower() in "aeiou" else "A"
        s = f"{art} {s}"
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


def cleanup_and_reprocess(
    *,
    root: Path = ROOT,
    loop_dir: Path | None = None,
    apply: bool = False,
    rewrite_with_llm: bool = False,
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
        "proposals_quarantined_jargon": 0,
        "proposals_quarantined_li130_dup": 0,
        "proposals_upstream_fixed": 0,
        "proposals_slugs_fixed": 0,
        "proposals_track_or_field_fixed": 0,
        "proposals_epistemic_reanchored": 0,
        "proposals_epistemic_counts": {},
        "events_before": 0,
        "events_after": 0,
        "events_quarantined": 0,
        "events_upstream_backfilled": 0,
        "events_names_replaced": 0,
        "events_cliches_rewritten": 0,
        "events_role_openings_fixed": 0,
        "events_agency_fixed": 0,
        "events_track_fixed": 0,
        "sf_before": 0,
        "sf_after": 0,
        "sf_focus_or_text_fixed": 0,
        "sf_metadata_backfilled": 0,
        "sf_quarantined": 0,
        "rel_before": 0,
        "rel_status_fixed": 0,
        "rel_names_replaced": 0,
    }

    # 1. Domain proposals cleanup
    props_in = _read_jsonl(loop_dir / "domain_proposals_local.jsonl")
    stats["proposals_before"] = len(props_in)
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
            stats["proposals_upstream_fixed"] += 1
        fld = str(p.get("field") or "")
        for pat_key, new_fld in FIELD_CORRECTIONS.items():
            if pat_key in f"{did_cur} {nm}".lower() and fld != new_fld:
                p["field"] = new_fld
                fld = new_fld
                stats["proposals_track_or_field_fixed"] += 1
                break
        want_track = (
            "universal_floor"
            if (fld not in ll.PRIORITY_ORDER[:6] or ll._LOW_PRIORITY_TRACK_RX.search(f"{did_cur} {nm}"))
            else "high_value"
        )
        if p.get("kind") == "fine_domain" and p.get("track") != want_track:
            p["track"] = want_track
            stats["proposals_track_or_field_fixed"] += 1

        if p.get("kind") in ("fine_domain", "accept_new_fine"):
            ep_res = ep.enforce_epistemic_placement(
                did_cur,
                nm,
                dict(p.get("upstream") or {}),
                note=str(p.get("source_candidate_label") or ""),
                typed_parents=p.get("typed_parents") or [],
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

    # 2. Candidate events cleanup + reprocessing
    cands_in = _read_jsonl(loop_dir / "candidate_events_local.jsonl")
    stats["events_before"] = len(cands_in)
    cands_out: list[dict] = []
    seen_soft_cliches: dict[str, int] = {}

    for ev in cands_in:
        ev = dict(ev)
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

        if ev.get("track") != "negative_utility" and (
            prop_track_by_did.get(did_ev) == "universal_floor"
            or ll._LOW_PRIORITY_TRACK_RX.search(f"{did_ev} {dname_ev}")
        ):
            if ev.get("track") != "universal_floor":
                ev["track"] = "universal_floor"
                stats["events_track_fixed"] += 1
        if did_ev in prop_ep_by_did:
            ev.update(prop_ep_by_did[did_ev])
        else:
            ev.update(ep.classify_epistemic_domain(did_ev, dname_ev, dict(ev.get("upstream") or {})))

        stmt = str(ev.get("statement") or "")
        foc = str(ev.get("focus") or "")

        # Repair CAT-01 role colon / article-less openings before lint check
        stmt_ro, foc_ro, ro_changed = _fix_role_opening(stmt, foc)
        if ro_changed:
            stmt, foc = stmt_ro, foc_ro
            ev["statement"] = stmt
            ev["focus"] = foc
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

    if apply:
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        bak_dir = loop_dir / "cleanup_backups" / ts
        bak_dir.mkdir(parents=True, exist_ok=True)
        for fname in ("domain_proposals_local.jsonl", "candidate_events_local.jsonl", "drafted_sf_events.jsonl", "judged_relevance_local.jsonl", "state.json"):
            src = loop_dir / fname
            if src.exists():
                shutil.copy2(src, bak_dir / fname)

        _write_jsonl_atomic(loop_dir / "domain_proposals_local.jsonl", props_out)
        _write_jsonl_atomic(loop_dir / "candidate_events_local.jsonl", cands_out)
        _write_jsonl_atomic(loop_dir / "drafted_sf_events.jsonl", sf_out)
        _write_jsonl_atomic(loop_dir / "judged_relevance_local.jsonl", rel_out)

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

        # Refresh BF Domain Graph + BTS exports
        graph = bts.export_domain_graph(
            root,
            include_provisional=True,
            local_proposals_path=loop_dir / "domain_proposals_local.jsonl",
        )
        tmp_g = (loop_dir / "bf_domain_graph_v1.json.tmp")
        tmp_g.write_text(json.dumps(graph, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp_g, loop_dir / "bf_domain_graph_v1.json")
        bts_recs, bts_sum = bts.export_bank_bts_templates(root)
        _write_jsonl_atomic(loop_dir / "bf_bts_templates_v1.jsonl", bts_recs)
        stats["graph_upstream_acyclic"] = graph["stats"]["upstream_acyclic"]
        stats["bts_invalid_templates"] = bts_sum["invalid_templates"]
        stats["backup_dir"] = str(bak_dir)

    return stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Clean and reprocess polluted local bank & domain map files.")
    ap.add_argument("--apply", action="store_true", help="Write cleaned files, quarantine log, backups, and refresh BF exports.")
    ap.add_argument("--rewrite-with-llm", action="store_true", help="Call local Qwen3.6 server to rewrite cliché/broken rows.")
    ap.add_argument("--server-url", default="http://127.0.0.1:8080/v1/chat/completions")
    args = ap.parse_args(argv)
    res = cleanup_and_reprocess(apply=args.apply, rewrite_with_llm=args.rewrite_with_llm, server_url=args.server_url)
    print(json.dumps(res, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
