#!/usr/bin/env python3
"""LI.144/bio50 staged 6-item bank fix runner using local Qwen3.6 (http://127.0.0.1:8080/v1).

Implements `claude-cloud`'s 6-item fix list + `life_stage` ruling (`reference_extractions_bio50.md`):
1. Agency vocabulary: drop `investigator` completely (re-judge research-with-output -> `producer`,
   attending/self-study -> `participant`) and emit `agency_ruled` (`producer|participant|subject|
   beneficiary|affected`) + `agency_confidence`.
2. Propositions: add `about_focus` (bool), `status` (`occurred|ongoing|planned|claimed|denied`),
   and `is_purpose` (bool) so purpose clauses ("to model sea-level rise") are never scored as acts.
3. Act before topic: `form` is what the person does; topic goes in `content`.
4. Sense check: flag leaf names sharing a word with the statement but not the sense.
5. Coarse primaries: map `c.*` primary events to an existing `f.*` leaf or propose a new leaf.
6. Chains + `life_stage`: fine->coarse chains per facet (`form|content|outcome|setting`) with
   strictly decreasing `weight` and calibrated `confidence`, plus `second_domain_relation` and
   `life_stage` (`childhood|adolescence|adulthood|elderhood|unspecified`).

Resumable with 60s `[PROGRESS]` heartbeats. Always staged (`10` canary -> `100` lead review -> `1,739`).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ENRICHED = ROOT / "data/library/li144/bank_events_enriched.jsonl"
DEFAULT_CANDIDATES = ROOT / "data/library/local_loop/candidate_events_local.jsonl"
DEFAULT_BIO50 = ROOT / "data/library/li144/reference_extractions_bio50.jsonl"
DEFAULT_LLM_URL = "http://127.0.0.1:8080/v1/chat/completions"

VALID_BANK_AGENCIES = frozenset({"producer", "participant", "consumer", "beneficiary", "victim", "perpetrator"})
VALID_RULED_AGENCIES = frozenset({"producer", "participant", "subject", "beneficiary", "affected"})
VALID_STATUSES = frozenset({"occurred", "ongoing", "planned", "claimed", "denied"})
VALID_FACETS = frozenset({"form", "content", "outcome", "setting"})
VALID_LIFE_STAGES = frozenset({"childhood", "adolescence", "adulthood", "elderhood", "unspecified"})

_MAIN_FIX_SYSTEM = (
    "You audit and repair a Life Image bank event to match the bio50 specification. Output ONLY valid JSON:\n"
    "{\n"
    '  "agency": "producer|participant|consumer|beneficiary|victim|perpetrator",\n'
    '  "agency_ruled": "producer|participant|subject|beneficiary|affected",\n'
    '  "agency_confidence": 0.9,\n'
    '  "agency_reason": "<short reason; research with an output is producer; attending/self-study is participant; NEVER output investigator>",\n'
    '  "life_stage": "childhood|adolescence|adulthood|elderhood|unspecified",\n'
    '  "life_stage_confidence": 0.85,\n'
    '  "sense_ok": true,\n'
    '  "sense_note": "<short check that primary domain matches the sense, not just a shared word>",\n'
    '  "proposed_leaf": null,\n'
    '  "proposed_leaf_confidence": 0.0,\n'
    '  "propositions": [\n'
    '    {"subject": "<actor>", "verb": "<verb>", "content": "<object/topic>", "span": "<verbatim clause>", '
    '"about_focus": true, "status": "occurred|ongoing|planned|claimed|denied", "is_purpose": false, '
    '"agency": "producer|participant|consumer|beneficiary|victim|perpetrator", "agency_confidence": 0.88}\n'
    "  ],\n"
    '  "facets": [\n'
    '    {"facet": "form|content|outcome|setting", "facet_confidence": 0.9, "chain": [\n'
    '      {"domain_id": "<f.* or c.*>", "level": "fine|coarse", "weight": 0.9, "confidence": 0.88}\n'
    "    ]}\n"
    "  ],\n"
    '  "second_domain": "<c.* id or null>",\n'
    '  "second_domain_relation": "form|content|outcome|setting|null",\n'
    '  "second_domain_confidence": 0.0\n'
    "}\n"
    "RULES:\n"
    "1. NEVER use 'investigator'. Research/analysis producing an output is 'producer'; attending/self-study is 'participant'.\n"
    "2. Mark purpose clauses ('to model X', 'in order to Y') with is_purpose=true.\n"
    "3. Put what the person DOES in facet='form' and the topic in facet='content'.\n"
    "4. Every chain MUST be ordered fine -> coarse with strictly decreasing weights in (0, 1].\n"
    "5. Use only canonical c.* IDs from the provided list or the existing event domain_id."
)

_AGENCY_CHECK_SYSTEM = (
    "You are an independent agency judge. Output ONLY valid JSON:\n"
    '{"agency": "producer|participant|consumer|beneficiary|victim|perpetrator", "confidence": 0.9, "reason": "<short>"}\n'
    "Rubric: producer=creates/builds/researches-with-output/publishes/teaches/performs work; "
    "participant=attends/learns/self-studies/trains/joins; consumer=buys/reads/watches/consults a service; "
    "beneficiary=receives treatment/device/grant/award; victim=harmed/injured; perpetrator=commits harm. "
    "NEVER output 'investigator'."
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def _clamp01(val: Any, default: float = 0.5) -> float:
    try:
        x = float(val)
    except (TypeError, ValueError):
        return default
    return round(max(0.0, min(1.0, x)), 4)


def _norm_bank_agency(val: Any, fallback: str = "participant") -> str:
    s = str(val or "").strip().lower()
    if s == "investigator":
        return "producer"
    return s if s in VALID_BANK_AGENCIES else fallback


def _norm_ruled_agency(val: Any, bank_ag: str) -> str:
    s = str(val or "").strip().lower()
    if s in VALID_RULED_AGENCIES:
        return s
    return {
        "producer": "producer",
        "participant": "participant",
        "consumer": "beneficiary",
        "beneficiary": "beneficiary",
        "victim": "affected",
        "perpetrator": "producer",
    }.get(bank_ag, "participant")


def _extract_json_obj(text: str) -> dict[str, Any]:
    s = (text or "").strip()
    # Strip thinking blocks if emitted.
    s = re.sub(r"<think>.*?</think>", "", s, flags=re.S).strip()
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z]*\s*", "", s)
        s = re.sub(r"\s*```$", "", s).strip()
    try:
        obj = json.loads(s)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    start = s.find("{")
    end = s.rfind("}")
    if start != -1 and end > start:
        return json.loads(s[start : end + 1])
    raise ValueError("No valid JSON object found in model output")


def make_local_llm_caller(
    url: str = DEFAULT_LLM_URL,
    model_id: str = "mlx-community/Qwen3.6-35B-A3B-4bit",
    timeout: int = 120,
) -> Callable[[str, str, float, int], dict[str, Any]]:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _call(sys_p: str, user_p: str, temp: float, max_tok: int) -> dict[str, Any]:
        payload = {
            "model": model_id,
            "messages": [
                {"role": "system", "content": sys_p},
                {"role": "user", "content": user_p},
            ],
            "temperature": float(temp),
            "max_tokens": int(max_tok),
            "chat_template_kwargs": {"enable_thinking": False},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = data["choices"][0]["message"]["content"]
        return _extract_json_obj(content)

    return _call


def load_coarse_catalog(root: Path = ROOT) -> tuple[dict[str, str], str]:
    known: dict[str, str] = {}
    for row in _read_jsonl(Path(root) / "data/coarse/seed_v3.jsonl"):
        did = str(row.get("id") or "").strip()
        if did.startswith("c."):
            known[did] = str(row.get("name") or did).strip()
    return known, ", ".join(sorted(known))


def select_staged_events(
    enriched_events: list[dict[str, Any]],
    *,
    limit: int = 100,
    bio50_path: Path = DEFAULT_BIO50,
    seed: str = "li144-fix-stage-v1",
) -> list[dict[str, Any]]:
    """Deterministically select events prioritizing `investigator` (40%), coarse-primary (25%), general (35%)."""
    bio50_stmts = {
        " ".join(str(r.get("sentence") or "").lower().split())
        for r in _read_jsonl(bio50_path)
    }

    def _h(ev: dict[str, Any]) -> str:
        return hashlib.sha256(f"{seed}|{ev.get('id')}".encode("utf-8")).hexdigest()

    inv, coarse, general = [], [], []
    for ev in enriched_events:
        ns = " ".join(str(ev.get("statement") or "").lower().split())
        if ns in bio50_stmts:
            continue
        if str(ev.get("agency") or "").lower() == "investigator":
            inv.append(ev)
        elif str(ev.get("domain_id") or "").startswith("c."):
            coarse.append(ev)
        else:
            general.append(ev)

    inv.sort(key=_h)
    coarse.sort(key=_h)
    general.sort(key=_h)

    n_inv = int(round(limit * 0.40))
    n_coarse = int(round(limit * 0.25))
    n_gen = max(0, limit - n_inv - n_coarse)

    picked = inv[:n_inv] + coarse[:n_coarse] + general[:n_gen]
    seen_ids = {str(e.get("id")) for e in picked}
    for pool in (inv[n_inv:], coarse[n_coarse:], general[n_gen:]):
        for e in pool:
            if len(picked) >= limit:
                break
            if str(e.get("id")) not in seen_ids:
                picked.append(e)
                seen_ids.add(str(e.get("id")))
    return picked[:limit]


def fix_single_event(
    event: dict[str, Any],
    *,
    coarse_known: dict[str, str],
    coarse_catalog: str,
    llm_call: Callable[[str, str, float, int], dict[str, Any]],
) -> dict[str, Any]:
    stmt = str(event.get("statement") or "")
    foc = str(event.get("focus") or "the person")
    did = str(event.get("domain_id") or "")
    dname = str(event.get("domain_name") or did)
    orig_ag = str(event.get("agency") or "participant").strip().lower()

    user_msg = (
        f"Event ID: {event.get('id')}\n"
        f"Current Domain: {did} ({dname})\n"
        f"Current Agency: {orig_ag}\n"
        f"Focus: {foc}\n"
        f"Statement: {stmt}\n"
        f"Allowed coarse c.* IDs: {coarse_catalog}"
    )
    main_obj = llm_call(_MAIN_FIX_SYSTEM, user_msg, 0.0, 820)
    check_msg = f"Focus: {foc}\nStatement: {stmt}\nDomain: {dname}\nClassify agency (no 'investigator')."
    check_obj = llm_call(_AGENCY_CHECK_SYSTEM, check_msg, 0.35, 180)

    fallback_ag = _norm_bank_agency(orig_ag, "participant")
    ag_main = _norm_bank_agency(main_obj.get("agency"), fallback_ag)
    ag_check = _norm_bank_agency(check_obj.get("agency"), ag_main)
    ag_agreed = ag_main == ag_check
    final_ag = ag_main if ag_agreed else fallback_ag
    ag_conf = _clamp01(main_obj.get("agency_confidence"), 0.85 if ag_agreed else 0.55)
    if not ag_agreed:
        ag_conf = round(min(ag_conf, 0.65), 4)
    ag_ruled = _norm_ruled_agency(main_obj.get("agency_ruled"), final_ag)

    life_stage = str(main_obj.get("life_stage") or "unspecified").strip().lower()
    if life_stage not in VALID_LIFE_STAGES:
        life_stage = "unspecified"
    life_stage_conf = _clamp01(main_obj.get("life_stage_confidence"), 0.6)

    clean_props: list[dict[str, Any]] = []
    for p in main_obj.get("propositions") or []:
        if not isinstance(p, dict) or not str(p.get("verb") or "").strip():
            continue
        st = str(p.get("status") or "occurred").strip().lower()
        if st not in VALID_STATUSES:
            st = "occurred"
        p_ag = _norm_bank_agency(p.get("agency"), final_ag)
        clean_props.append({
            "subject": str(p.get("subject") or foc).strip(),
            "verb": str(p.get("verb") or "").strip(),
            "content": str(p.get("content") or "").strip(),
            "span": str(p.get("span") or stmt).strip(),
            "about_focus": bool(p.get("about_focus", True)),
            "status": st,
            "is_purpose": bool(p.get("is_purpose", False)),
            "agency": p_ag,
            "agency_confidence": _clamp01(p.get("agency_confidence"), ag_conf),
        })
    if not clean_props:
        clean_props.append({
            "subject": foc,
            "verb": "performed",
            "content": dname,
            "span": stmt,
            "about_focus": True,
            "status": "occurred",
            "is_purpose": False,
            "agency": final_ag,
            "agency_confidence": ag_conf,
        })

    clean_facets: list[dict[str, Any]] = []
    for fc in main_obj.get("facets") or []:
        if not isinstance(fc, dict):
            continue
        fname = str(fc.get("facet") or "").strip().lower()
        if fname not in VALID_FACETS:
            continue
        chain_out: list[dict[str, Any]] = []
        prev_w = 1.01
        for node in fc.get("chain") or []:
            if not isinstance(node, dict):
                continue
            ndid = str(node.get("domain_id") or "").strip()
            if not ndid:
                continue
            w = _clamp01(node.get("weight"), max(0.05, prev_w - 0.25))
            if w <= 0.0:
                w = 0.05
            if w >= prev_w:
                w = round(max(0.05, prev_w - 0.05), 4)
            prev_w = w
            lvl = str(node.get("level") or ("fine" if ndid.startswith("f.") else "coarse")).strip().lower()
            if lvl not in ("fine", "coarse"):
                lvl = "fine" if ndid.startswith("f.") else "coarse"
            chain_out.append({
                "domain_id": ndid,
                "level": lvl,
                "weight": w,
                "confidence": round(max(0.01, min(0.99, _clamp01(node.get("confidence"), 0.75))), 4),
            })
        if chain_out:
            clean_facets.append({
                "facet": fname,
                "facet_confidence": _clamp01(fc.get("facet_confidence"), 0.8),
                "chain": chain_out,
            })

    sec_dom = main_obj.get("second_domain")
    if isinstance(sec_dom, str):
        sec_dom = sec_dom.strip()
        if sec_dom.lower() == "null" or sec_dom not in coarse_known or sec_dom == did:
            sec_dom = None
    else:
        sec_dom = None
    sec_rel = str(main_obj.get("second_domain_relation") or "").strip().lower()
    if sec_rel not in VALID_FACETS:
        sec_rel = "content" if sec_dom else None
    sec_conf = _clamp01(main_obj.get("second_domain_confidence"), 0.75) if sec_dom else 0.0

    prop_leaf = main_obj.get("proposed_leaf")
    if isinstance(prop_leaf, str) and prop_leaf.strip().lower() not in ("", "null", "none"):
        prop_leaf = prop_leaf.strip()
        prop_leaf_conf = _clamp01(main_obj.get("proposed_leaf_confidence"), 0.65)
    else:
        prop_leaf = None
        prop_leaf_conf = 0.0

    return {
        "id": event.get("id"),
        "domain_id": did,
        "domain_name": dname,
        "focus": foc,
        "statement": stmt,
        "agency_original": orig_ag,
        "agency_main": ag_main,
        "agency_check": ag_check,
        "agency_agreed": ag_agreed,
        "agency": final_ag,
        "agency_ruled": ag_ruled,
        "agency_confidence": ag_conf,
        "agency_reason": str(main_obj.get("agency_reason") or "").strip(),
        "life_stage": life_stage,
        "life_stage_confidence": life_stage_conf,
        "sense_ok": bool(main_obj.get("sense_ok", True)),
        "sense_note": str(main_obj.get("sense_note") or "").strip(),
        "proposed_leaf": prop_leaf,
        "proposed_leaf_confidence": prop_leaf_conf,
        "propositions": clean_props,
        "facets": clean_facets,
        "second_domain": sec_dom,
        "second_domain_relation": sec_rel,
        "second_domain_confidence": sec_conf,
        "fixed_at": _utc_now(),
    }


def run_staged_fix(
    *,
    limit: int = 10,
    out_path: Path,
    enriched_path: Path = DEFAULT_ENRICHED,
    llm_call: Callable[[str, str, float, int], dict[str, Any]] | None = None,
    progress_interval_s: float = 60.0,
) -> dict[str, Any]:
    coarse_known, coarse_catalog = load_coarse_catalog()
    events = _read_jsonl(enriched_path)
    selected = select_staged_events(events, limit=limit)
    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)

    done_ids: set[str] = {str(r.get("id")) for r in _read_jsonl(out_p)}
    todo = [e for e in selected if str(e.get("id")) not in done_ids]
    caller = llm_call or make_local_llm_caller()

    ok = fail = agreed = 0
    t_start = time.perf_counter()
    t_last = t_start
    with out_p.open("a", encoding="utf-8") as fh:
        for i, ev in enumerate(todo):
            try:
                rec = fix_single_event(ev, coarse_known=coarse_known, coarse_catalog=coarse_catalog, llm_call=caller)
                fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
                fh.flush()
                ok += 1
                if rec["agency_agreed"]:
                    agreed += 1
            except Exception as exc:
                fail += 1
                print(f"[WARN] fix {ev.get('id')}: {type(exc).__name__}: {exc}", flush=True)
            now = time.perf_counter()
            done = i + 1
            if done < len(todo) and (now - t_last) >= progress_interval_s:
                elapsed = now - t_start
                rate = done / max(elapsed, 1e-6)
                eta = (len(todo) - done) / max(rate, 1e-6)
                print(
                    f"[PROGRESS] bank-fix: {done}/{len(todo)} ({100.0 * done / len(todo):.1f}%) "
                    f"ok={ok} fail={fail} agreed={100.0 * agreed / max(1, ok):.1f}% "
                    f"elapsed={elapsed:.0f}s eta={eta:.0f}s",
                    flush=True,
                )
                t_last = now

    all_rows = _read_jsonl(out_p)
    tot_agreed = sum(1 for r in all_rows if r.get("agency_agreed"))
    summary = {
        "limit": limit,
        "already_done": len(done_ids),
        "attempted": len(todo),
        "ok": ok,
        "fail": fail,
        "total_rows": len(all_rows),
        "agency_agreed": tot_agreed,
        "agency_agreed_rate": round(tot_agreed / max(1, len(all_rows)), 4),
        "agency_counts": dict(Counter(r.get("agency") for r in all_rows)),
        "life_stage_counts": dict(Counter(r.get("life_stage") for r in all_rows)),
        "investigator_remaining": sum(1 for r in all_rows if r.get("agency") == "investigator"),
        "out_path": str(out_p),
    }
    print(json.dumps(summary, indent=2, sort_keys=True), flush=True)
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--enriched-path", type=Path, default=DEFAULT_ENRICHED)
    args = ap.parse_args(argv)
    run_staged_fix(limit=args.limit, out_path=args.out, enriched_path=args.enriched_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
