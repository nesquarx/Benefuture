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
from lifeimage import event_statement_lint as esl
from lifeimage import global_names as gn
from lifeimage import neurosymbolic_extract as nx
from lifeimage.fine.cards import upstream as fine_upstream
from lifeimage.render.basemap import load_cards, load_fine
from lifeimage.validate import norm_label

TAXONOMY_JARGON_RX = re.compile(
    r"\b(?:ISCED|ISCO|NACE|COFOG|OECD|FOS)\b|\b(?:research classification|intensity standards|regulatory frameworks|not elsewhere classified)\b|\bn\.e\.c\.",
    re.I,
)
BANNED_FILLER_RX = re.compile(
    r"\b(?:benefited from|benefiting from|demonstrating|underscoring|showcasing)\b",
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
}
ALWAYS_REPLACE_CLICHES = frozenset({"Amara", "Elena", "Liam", "Priya", "Mateo"})
NON_BUSINESS_NAME_RX = re.compile(
    r"\b(?:humanities|law|education|history|literature|language|philosophy|arts|sociology|political|medical|health)\b",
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
                    "NO overused names (Amara, Elena, Liam, Priya, Mateo, Kenji, David, Ravi)."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 220,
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
    pat = re.compile(rf"\b{re.escape(old_name)}\b")
    new_stmt = pat.sub(new_given, statement)
    new_foc = pat.sub(new_given, focus) if focus else new_given
    if new_foc not in new_stmt and new_given in new_stmt:
        new_foc = new_given
    return new_stmt, new_foc, popped["full_name"]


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
        "events_before": 0,
        "events_after": 0,
        "events_quarantined": 0,
        "events_upstream_backfilled": 0,
        "events_names_replaced": 0,
        "events_cliches_rewritten": 0,
        "sf_before": 0,
        "sf_after": 0,
        "sf_focus_or_text_fixed": 0,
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
    stripped_bus_sci_prop_ids: set[str] = set()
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
        up = dict(p.get("upstream") or {})
        if "c.business_science" in up and len(up) >= 2 and NON_BUSINESS_NAME_RX.search(nm):
            up.pop("c.business_science", None)
            tot = sum(up.values()) or 1.0
            p = dict(p)
            p["upstream"] = {k: round(v / tot, 6) for k, v in up.items()}
            stats["proposals_upstream_fixed"] += 1
            stripped_bus_sci_prop_ids.add(str(p.get("domain_id") or ""))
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

        if not ev.get("upstream"):
            resolved = _resolve_upstream(ev.get("domain_id"), coarse_ids, fine_by_id)
            if resolved:
                ev["upstream"] = resolved
                stats["events_upstream_backfilled"] += 1
        elif ev.get("domain_id") in stripped_bus_sci_prop_ids and "c.business_science" in ev["upstream"] and len(ev["upstream"]) >= 2:
            up = dict(ev["upstream"])
            up.pop("c.business_science", None)
            tot = sum(up.values()) or 1.0
            ev["upstream"] = {k: round(v / tot, 6) for k, v in up.items()}

        stmt = str(ev.get("statement") or "")
        foc = str(ev.get("focus") or "")

        # Rewrite cliché-filler rows with local Qwen
        if BANNED_FILLER_RX.search(stmt):
            rewritten = None
            if rewrite_with_llm:
                popped = gn.pop_names(1, state_path=name_state)[0]
                prompt = (
                    f"Target domain: {ev.get('domain_name') or ev.get('domain_id')}\n"
                    f"Suggested fresh person name (use verbatim as focus or use first-person 'I'): {popped['given']}\n"
                    f"Old cliché statement: {stmt}\n"
                    "Rewrite as a natural concrete human action without 'benefited from', 'demonstrating', 'underscoring', or 'showcasing'."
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
            else:
                stats["events_quarantined"] += 1
                quarantined.append({"quarantine_id": ev.get("id"), "quarantine_type": "candidate_event", "quarantine_reason": "cliche_filler_unrewritten", **ev})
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

    # 3. Drafted SF events cleanup + focus alignment + homicide perspective fix
    sf_in = _read_jsonl(loop_dir / "drafted_sf_events.jsonl")
    stats["sf_before"] = len(sf_in)
    sf_out: list[dict] = []
    for ev in sf_in:
        ev = dict(ev)
        stmt = str(ev.get("statement") or "")
        foc = str(ev.get("focus") or "")
        needs_homicide_fix = ev.get("id") == "gsf.wb_vc_ihr_psrc" and "shot" in stmt.lower() and stmt.strip().startswith("I ")

        if needs_homicide_fix:
            rewritten = None
            if rewrite_with_llm:
                popped = gn.pop_names(1, state_path=name_state)[0]
                prompt = (
                    f"Indicator: {ev.get('notes', {}).get('source_spec') or 'intentional homicide report'}\n"
                    f"Location city: {popped['city']}\n"
                    f"Person/reporter name to include verbatim as focus: {popped['given']}\n"
                    "Rewrite this as a realistic civic/news or witness report event (do NOT have a deceased homicide victim speaking in first-person past tense)."
                )
                try:
                    rewritten = _call_local_qwen_rewrite(prompt, server_url=server_url)
                except Exception:
                    rewritten = None
            if rewritten and not esl.lint_statement(rewritten["statement"], rewritten["focus"]):
                ev["statement"] = rewritten["statement"]
                ev["focus"] = rewritten["focus"]
                stats["sf_focus_or_text_fixed"] += 1
            elif apply:
                # Deterministic clean third-person witness/police report fallback if LLM unavailable
                popped = gn.pop_names(1, state_path=name_state)[0]
                ev["statement"] = (
                    f"Detective {popped['given']} documented a fatal shooting near the Nairobi central market in yesterday's municipal crime bulletin."
                )
                ev["focus"] = popped["given"]
                stats["sf_focus_or_text_fixed"] += 1
        elif esl.lint_statement(stmt, foc):
            # Align explicit verbatim subject focus where present
            if re.search(r"\bI\b", stmt) and foc == "the narrator":
                ev["focus"] = "I"
                stats["sf_focus_or_text_fixed"] += 1
            elif re.search(r"\bmy\b", stmt) and foc == "the narrator":
                ev["focus"] = "my"
                stats["sf_focus_or_text_fixed"] += 1
            elif m := re.search(r"\b(Little Leo|Little Arjun|little Jakub)\b", stmt):
                ev["focus"] = m.group(1)
                stats["sf_focus_or_text_fixed"] += 1
            elif rewrite_with_llm:
                popped = gn.pop_names(1, state_path=name_state)[0]
                prompt = (
                    f"Old statement (missing explicit subject/focus): {stmt}\n"
                    f"Add a clear grammatical subject ('I' or {popped['given']}) and set focus verbatim inside the statement."
                )
                try:
                    rewritten = _call_local_qwen_rewrite(prompt, server_url=server_url)
                except Exception:
                    rewritten = None
                if rewritten and not esl.lint_statement(rewritten["statement"], rewritten["focus"]):
                    ev["statement"] = rewritten["statement"]
                    ev["focus"] = rewritten["focus"]
                    stats["sf_focus_or_text_fixed"] += 1

        if esl.lint_statement(str(ev.get("statement") or ""), str(ev.get("focus") or "")):
            stats["sf_quarantined"] += 1
            quarantined.append({"quarantine_id": ev.get("id"), "quarantine_type": "drafted_sf_event", "quarantine_reason": "unresolved_lint", **ev})
            continue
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
        _write_jsonl_atomic(loop_dir / "quarantined_pollution_local.jsonl", existing_q + quarantined)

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
