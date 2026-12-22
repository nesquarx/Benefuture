#!/usr/bin/env python3
"""Clean and enrich the 2,000-entry Life Image bank for LI.144 extractor training.

Stages (all idempotent and crash-safe/resumable):
1. `--repair`: Deterministically map unknown domain IDs to canonical graph/seed IDs
   and drop exact duplicate statements (preserving distinct secondary domains on
   the surviving row). Writes `data/library/li144/bank_cleanup_report.json`.
2. `--enrich-events`: Resumable local Qwen3.6 pass producing per-event:
   - Step-1 proposition splits: `[{"subject", "verb", "content", "agency", "span"}]`
   - Dual-pass agency re-judging (`agency_main` @ temp=0.0, `agency_check` @ temp=0.35)
   - Validated `second_domain` when an event genuinely spans two domains
   Writes `data/library/li144/bank_events_enriched.jsonl`.
3. `--generate-hard-negatives`: Resumable local Qwen3.6 pass producing 2 hard
   negatives per leaf domain:
   - `trivial_word_sense` (Failure 3: leaf keyword in unrelated domain/sense)
   - `wrong_subject` (Failure 1: same event told about a second person)
   Writes `data/library/li144/leaf_hard_negatives.jsonl`.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import canonical as can
from lifeimage.render.basemap import load_cards, load_fine

DEFAULT_SERVER_URL = "http://127.0.0.1:8080/v1/chat/completions"
DEFAULT_MODEL_ID = "mlx-community/Qwen3.6-35B-A3B-4bit"

VALID_AGENCIES = ("producer", "participant", "investigator", "consumer", "beneficiary", "victim", "perpetrator")

UNKNOWN_DOMAIN_MAP: dict[str, tuple[str, str]] = {
    "f.hospital_services": ("c.medical_care", "Medical care"),
    "f.sociology_research": ("c.sociology", "Sociology"),
    "f.police_services": ("c.policing_enforcement", "Policing & enforcement"),
    "f.computer_and_information_sciences_resear": ("c.computer_science", "Computer science"),
}

_THINK_RE = re.compile(r"<think>.*?</think>", re.S | re.I)
_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.S | re.I)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_jsonl_atomic(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.tmp.{os.getpid()}")
    tmp.write_text("".join(can.canonical_json(r) + "\n" for r in rows), encoding="utf-8")
    os.replace(tmp, path)


def _append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(can.canonical_json(row) + "\n")
        fh.flush()


def load_known_domains(root: Path = ROOT, loop_dir: Path | None = None) -> dict[str, str]:
    """Return `{domain_id: label}` across seed_v3, fine_v1, graph, and agreed local proposals."""
    ld = Path(loop_dir) if loop_dir is not None else (Path(root) / "data/library/local_loop")
    known: dict[str, str] = {}
    for c in load_cards(Path(root) / "data/coarse/seed_v3.jsonl"):
        known[str(c["id"])] = str(c.get("label") or c["id"])
    for f in load_fine(Path(root) / "data/fine/fine_v1.jsonl"):
        known[str(f["id"])] = str(f.get("label") or f["id"])
    graph_p = ld / "bf_domain_graph_v1.json"
    if graph_p.exists():
        graph = json.loads(graph_p.read_text(encoding="utf-8"))
        for n in graph.get("nodes") or []:
            nid = str(n.get("id") or "")
            if nid:
                known.setdefault(nid, str(n.get("label") or n.get("name") or nid))
    for p in _read_jsonl(ld / "domain_proposals_local.jsonl"):
        did = str(p.get("domain_id") or "")
        if did:
            known.setdefault(did, str(p.get("name") or did))
    return known


def _norm_stmt(s: str) -> str:
    return " ".join((s or "").lower().split())


def repair_bank_deterministic(
    *,
    root: Path = ROOT,
    loop_dir: Path | None = None,
    out_dir: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Map unknown domain IDs and drop exact duplicate statements in `candidate_events_local.jsonl`."""
    root = Path(root)
    ld = Path(loop_dir) if loop_dir is not None else (root / "data/library/local_loop")
    od = Path(out_dir) if out_dir is not None else (root / "data/library/li144")
    cands_path = ld / "candidate_events_local.jsonl"
    known = load_known_domains(root, ld)
    rows_in = _read_jsonl(cands_path)

    before_count = len(rows_in)
    before_unknown = sum(1 for r in rows_in if str(r.get("domain_id") or "") not in known)
    before_agency = dict(Counter(r.get("agency") for r in rows_in))

    mapped_unknown: list[dict[str, str]] = []
    dropped_dups: list[dict[str, str]] = []
    seen_stmt_idx: dict[str, int] = {}
    rows_out: list[dict[str, Any]] = []

    for r in rows_in:
        row = dict(r)
        did = str(row.get("domain_id") or "")
        if did not in known:
            if did in UNKNOWN_DOMAIN_MAP:
                new_did, new_name = UNKNOWN_DOMAIN_MAP[did]
            else:
                ups = row.get("upstream") or {}
                c_ups = [k for k in ups if str(k).startswith("c.") and k in known]
                if not c_ups:
                    raise ValueError(f"Cannot deterministically map unknown domain {did!r} on {row.get('id')}")
                new_did = max(c_ups, key=lambda k: float(ups.get(k) or 0.0))
                new_name = known[new_did]
            row["domain_id_original"] = did
            row["domain_id"] = new_did
            row["domain_name"] = new_name
            mapped_unknown.append({"event_id": str(row.get("id")), "from": did, "to": new_did})
            did = new_did

        key = _norm_stmt(str(row.get("statement") or ""))
        if key in seen_stmt_idx:
            keep = rows_out[seen_stmt_idx[key]]
            keep_did = str(keep.get("domain_id") or "")
            if did and did != keep_did:
                sec = list(keep.get("secondary_domains") or [])
                if did not in sec:
                    sec.append(did)
                    keep["secondary_domains"] = sec
            dropped_dups.append({
                "dropped_id": str(row.get("id")),
                "kept_id": str(keep.get("id")),
                "dropped_domain": did,
                "kept_domain": keep_did,
            })
            continue
        seen_stmt_idx[key] = len(rows_out)
        rows_out.append(row)

    after_unknown = sum(1 for r in rows_out if str(r.get("domain_id") or "") not in known)
    after_dups = len(rows_out) - len({_norm_stmt(str(r.get("statement") or "")) for r in rows_out})
    secondary_added = sum(1 for r in rows_out if r.get("secondary_domains"))

    if not dry_run:
        _write_jsonl_atomic(cands_path, rows_out)
        st_path = ld / "state.json"
        if st_path.exists():
            st = json.loads(st_path.read_text(encoding="utf-8"))
            st["candidate_events_count"] = len(rows_out)
            tmp_st = st_path.with_name(f"state.json.tmp.{os.getpid()}")
            tmp_st.write_text(json.dumps(st, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            os.replace(tmp_st, st_path)

    report = {
        "updated_at": _utc_now(),
        "dry_run": dry_run,
        "before_count": before_count,
        "after_count": len(rows_out),
        "before_unknown_domain_events": before_unknown,
        "after_unknown_domain_events": after_unknown,
        "mapped_unknown_count": len(mapped_unknown),
        "mapped_unknown_summary": dict(Counter(f"{m['from']} -> {m['to']}" for m in mapped_unknown)),
        "dropped_duplicates_count": len(dropped_dups),
        "after_duplicate_statements": after_dups,
        "survivors_with_secondary_domains_from_dups": secondary_added,
        "before_agency_counts": before_agency,
        "after_agency_counts": dict(Counter(r.get("agency") for r in rows_out)),
        "unique_leaf_domains": len({str(r.get("domain_id") or "") for r in rows_out}),
    }
    if not dry_run:
        od.mkdir(parents=True, exist_ok=True)
        (od / "bank_cleanup_report.json").write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return report


def extract_json_object(raw: str) -> dict[str, Any]:
    text = _THINK_RE.sub("", str(raw or "")).strip()
    m = _FENCE_RE.search(text)
    if m:
        text = m.group(1).strip()
    start = text.find("{")
    if start < 0:
        raise ValueError("No JSON object found in model output")
    depth = 0
    in_str = False
    esc = False
    for idx in range(start, len(text)):
        ch = text[idx]
        if esc:
            esc = False
            continue
        if ch == "\\" and in_str:
            esc = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if in_str:
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return json.loads(text[start : idx + 1])
    raise ValueError("Unterminated JSON object in model output")


def make_http_llm_caller(
    server_url: str = DEFAULT_SERVER_URL,
    model_id: str = DEFAULT_MODEL_ID,
    timeout: int = 120,
) -> Callable[[str, str, float, int], dict[str, Any]]:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _call(system_prompt: str, user_prompt: str, temperature: float, max_tokens: int = 512) -> dict[str, Any]:
        payload = json.dumps({
            "model": model_id,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": float(temperature),
            "max_tokens": int(max_tokens),
            "chat_template_kwargs": {"enable_thinking": False},
        }).encode("utf-8")
        req = urllib.request.Request(
            server_url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = str((((data.get("choices") or [{}])[0].get("message") or {}).get("content")) or "")
        return extract_json_object(content)

    return _call


_EVENT_ENRICH_SYSTEM = (
    "You audit Life Image training events. Return ONLY one strict JSON object matching:\n"
    "{\n"
    '  "propositions": [{"subject": "<actor>", "verb": "<verb phrase>", "content": "<object/topic>", '
    '"agency": "producer|participant|investigator|consumer|beneficiary|victim|perpetrator", "span": "<verbatim clause>"}],\n'
    '  "agency": "producer|participant|investigator|consumer|beneficiary|victim|perpetrator",\n'
    '  "agency_reason": "<brief 1-clause reason>",\n'
    '  "second_domain": "<c.* id from allowed coarse list or null>",\n'
    '  "second_domain_reason": "<brief reason or null>"\n'
    "}\n"
    "Agency rubric:\n"
    "- producer: creates, writes, builds, designs, publishes, teaches, repairs, administers, or produces an artifact/service.\n"
    "- investigator: analyzes, measures, audits, researches, surveys, or tests without claiming final production.\n"
    "- participant: attends, learns, trains, practices, joins a workshop/meeting, plays, or collaborates.\n"
    "- consumer: buys, reads, watches, eats, uses, or consults a service (e.g. client meeting a financial adviser = consumer).\n"
    "- beneficiary: receives a medical device/treatment, grant, award, scholarship, or benefit (e.g. receiving a bionic hand = beneficiary).\n"
    "- victim: harmed, injured, displaced, or subjected to an adverse event.\n"
    "- perpetrator: commits harm, fraud, or violence.\n"
    "Split every distinct action verb into its own proposition. Only set `second_domain` if the event genuinely spans a second distinct coarse domain."
)

_AGENCY_CHECK_SYSTEM = (
    "You are an independent agency auditor. Output ONLY valid JSON:\n"
    '{"agency": "producer|participant|investigator|consumer|beneficiary|victim|perpetrator", "reason": "<short reason>"}\n'
    "Rubric: producer=creates/builds/publishes/teaches/performs work; investigator=analyzes/measures/surveys/researches; "
    "participant=attends/learns/trains/practices/joins; consumer=buys/reads/watches/consults a service; "
    "beneficiary=receives treatment/device/grant/award; victim=harmed/injured; perpetrator=commits harm."
)

_HARD_NEG_SYSTEM = (
    "You generate 2 hard negative training examples for a Life Image domain category. Output ONLY valid JSON:\n"
    "{\n"
    '  "trivial_word_sense": {\n'
    '    "statement": "<single natural sentence using one concrete word or root stem from the target domain name — or, if the domain name is a single specialist term with no everyday homonym, one concrete non-name word from the positive example sentence — in a DIFFERENT unrelated everyday domain>",\n'
    '    "focus": "<actor name verbatim inside statement>",\n'
    '    "shared_word": "<the EXACT word or root stem used in the statement above>",\n'
    '    "true_coarse_hint": "<c.* id from allowed coarse list — MUST NOT equal the excluded domain>"\n'
    "  },\n"
    '  "wrong_subject": {\n'
    '    "statement": "<single natural sentence where target_subject is mentioned only in passing while another named person actually performs the domain action>",\n'
    '    "target_subject": "<person who did NOT perform the action>",\n'
    '    "actual_actor": "<person who DID perform the action>",\n'
    '    "should_discard_for_target": true\n'
    "  }\n"
    "}\n"
    "RULES: `shared_word` MUST be a real content word (or root stem) from the target domain name, "
    "or a concrete non-name word from the positive example when the domain name is a single specialist term with no everyday homonym. "
    "Use realistic, diverse names (never Aris, Thorne, Elena, Marcus, Liam, Maya, Vance). "
    "Never repeat the same person name for both target_subject and actual_actor."
)

_COMMON_STOPWORDS = frozenset({
    "about", "after", "again", "against", "along", "among", "around", "because", "before",
    "behind", "below", "between", "both", "could", "during", "each", "either", "every",
    "from", "have", "having", "into", "just", "local", "many", "more", "most", "much",
    "near", "next", "only", "other", "over", "same", "some", "such", "than", "that",
    "their", "them", "then", "there", "these", "they", "this", "those", "through",
    "under", "until", "very", "were", "what", "when", "where", "which", "while", "with",
    "within", "without", "would", "your",
})


def _is_valid_shared_word(shared_w: str, domain_name: str, sample_statement: str) -> bool:
    sw_l = (shared_w or "").strip().lower()
    if not sw_l:
        return False
    dn_l = (domain_name or "").lower()
    st_l = (sample_statement or "").lower()
    if sw_l in ("leaf", "leaflet", "leaflets") and "leaf" not in dn_l and "leaf" not in st_l:
        return False
    if sw_l in dn_l:
        return True
    sw_toks = [t for t in re.findall(r"[a-z]+", sw_l) if len(t) >= 4]
    if any(t in dn_l for t in sw_toks):
        return True
    dn_toks = [t for t in re.findall(r"[a-z]+", dn_l) if len(t) >= 4]
    if any(t[:4] == dt[:4] for t in sw_toks for dt in dn_toks):
        return True
    if len(sw_l) >= 4 and sw_l not in _COMMON_STOPWORDS and sw_l in st_l:
        return True
    return False


def _validate_agency(val: Any, fallback: str = "participant") -> str:
    s = str(val or "").strip().lower()
    return s if s in VALID_AGENCIES else fallback


def enrich_single_event(
    event: dict[str, Any],
    *,
    known_ids: dict[str, str],
    coarse_catalog: str,
    llm_call: Callable[[str, str, float, int], dict[str, Any]],
) -> dict[str, Any]:
    stmt = str(event.get("statement") or "")
    foc = str(event.get("focus") or "the person")
    did = str(event.get("domain_id") or "")
    dname = str(event.get("domain_name") or known_ids.get(did, did))
    orig_ag = _validate_agency(event.get("agency"), "participant")
    up_keys = set((event.get("upstream") or {}).keys())

    user_msg = (
        f"Event ID: {event.get('id')}\n"
        f"Primary Domain: {did} ({dname})\n"
        f"Existing coarse upstream: {sorted(up_keys)}\n"
        f"Subject focus: {foc}\n"
        f"Statement: {stmt}\n"
        f"Allowed coarse IDs for second_domain (pick null if single-domain): {coarse_catalog}"
    )
    main_obj = llm_call(_EVENT_ENRICH_SYSTEM, user_msg, 0.0, 720)
    check_msg = f"Subject focus: {foc}\nStatement: {stmt}\nDomain: {dname}\nClassify the subject's agency."
    check_obj = llm_call(_AGENCY_CHECK_SYSTEM, check_msg, 0.35, 180)

    ag_main = _validate_agency(main_obj.get("agency"), orig_ag)
    ag_check = _validate_agency(check_obj.get("agency"), ag_main)
    ag_agreed = ag_main == ag_check
    final_ag = ag_main if ag_agreed else orig_ag

    raw_props = main_obj.get("propositions") or []
    clean_props: list[dict[str, str]] = []
    for p in raw_props:
        if not isinstance(p, dict):
            continue
        verb = str(p.get("verb") or "").strip()
        subj = str(p.get("subject") or foc).strip()
        content = str(p.get("content") or "").strip()
        if not verb:
            continue
        clean_props.append({
            "subject": subj,
            "verb": verb,
            "content": content,
            "agency": _validate_agency(p.get("agency"), final_ag),
            "span": str(p.get("span") or stmt).strip(),
        })
    if not clean_props:
        clean_props.append({
            "subject": foc,
            "verb": "performed",
            "content": dname,
            "agency": final_ag,
            "span": stmt,
        })

    sec_dom = main_obj.get("second_domain")
    if isinstance(sec_dom, str):
        sec_dom = sec_dom.strip()
        if not sec_dom or sec_dom.lower() == "null" or sec_dom not in known_ids or sec_dom == did or not sec_dom.startswith("c."):
            sec_dom = None
    else:
        sec_dom = None

    return {
        "id": event.get("id"),
        "domain_id": did,
        "domain_name": dname,
        "statement": stmt,
        "focus": foc,
        "agency_original": orig_ag,
        "agency_main": ag_main,
        "agency_check": ag_check,
        "agency_agreed": ag_agreed,
        "agency": final_ag,
        "agency_changed": final_ag != orig_ag,
        "agency_reason": str(main_obj.get("agency_reason") or "").strip(),
        "propositions": clean_props,
        "second_domain": sec_dom,
        "second_domain_reason": str(main_obj.get("second_domain_reason") or "").strip() if sec_dom else None,
        "enriched_at": _utc_now(),
    }


def generate_leaf_hard_negative(
    domain_id: str,
    domain_name: str,
    sample_statement: str,
    *,
    known_ids: dict[str, str],
    coarse_catalog: str,
    llm_call: Callable[[str, str, float, int], dict[str, Any]],
) -> dict[str, Any]:
    user_msg = (
        f"Target domain: {domain_id} ({domain_name})\n"
        f"Positive example: {sample_statement}\n"
        f"Allowed coarse IDs for true_coarse_hint (must differ from {domain_id}): {coarse_catalog}\n"
        f"Pick one concrete word (or root stem) from '{domain_name}' — or, if '{domain_name}' is a single specialist term "
        f"with no everyday homonym, pick a concrete non-name word from the positive example — and generate "
        f"1 trivial_word_sense negative and 1 wrong_subject negative."
    )
    obj = llm_call(_HARD_NEG_SYSTEM, user_msg, 0.2, 420)
    tws = obj.get("trivial_word_sense") or {}
    ws = obj.get("wrong_subject") or {}
    hint = str(tws.get("true_coarse_hint") or "").strip()
    if hint not in known_ids or not hint.startswith("c.") or hint == domain_id:
        hint = ""
    shared_w = str(tws.get("shared_word") or "").strip()
    tws_stmt = str(tws.get("statement") or "").strip()
    shared_valid = _is_valid_shared_word(shared_w, domain_name, sample_statement)
    if not shared_valid:
        raise ValueError(f"trivial_word_sense shared_word {shared_w!r} not in domain_name {domain_name!r} or statement")
    return {
        "domain_id": domain_id,
        "domain_name": domain_name,
        "negatives": [
            {
                "hard_negative_type": "trivial_word_sense",
                "excluded_domain": domain_id,
                "statement": tws_stmt,
                "focus": str(tws.get("focus") or "").strip(),
                "shared_word": shared_w,
                "true_coarse_hint": hint or None,
            },
            {
                "hard_negative_type": "wrong_subject",
                "excluded_domain": domain_id,
                "statement": str(ws.get("statement") or "").strip(),
                "target_subject": str(ws.get("target_subject") or "").strip(),
                "actual_actor": str(ws.get("actual_actor") or "").strip(),
                "should_discard_for_target": True,
            },
        ],
        "generated_at": _utc_now(),
    }


def _coarse_catalog(root: Path = ROOT) -> str:
    cards = [c for c in load_cards(Path(root) / "data/coarse/seed_v3.jsonl") if str(c["id"]).startswith("c.")]
    return ", ".join(c["id"] for c in sorted(cards, key=lambda x: x["id"]))


def run_enrich_events(
    *,
    root: Path = ROOT,
    loop_dir: Path | None = None,
    out_dir: Path | None = None,
    llm_call: Callable[[str, str, float, int], dict[str, Any]] | None = None,
    limit: int = 0,
    server_url: str = DEFAULT_SERVER_URL,
) -> dict[str, Any]:
    root = Path(root)
    ld = Path(loop_dir) if loop_dir is not None else (root / "data/library/local_loop")
    od = Path(out_dir) if out_dir is not None else (root / "data/library/li144")
    out_path = od / "bank_events_enriched.jsonl"
    known = load_known_domains(root, ld)
    catalog = _coarse_catalog(root)
    caller = llm_call or make_http_llm_caller(server_url=server_url)

    events = _read_jsonl(ld / "candidate_events_local.jsonl")
    done_ids = {str(r.get("id")) for r in _read_jsonl(out_path)}
    todo = [e for e in events if str(e.get("id")) not in done_ids]
    if limit > 0:
        todo = todo[:limit]

    ok = 0
    failed = 0
    agreed = 0
    changed = 0
    with_second = 0
    t0 = time.monotonic()
    for idx, ev in enumerate(todo, 1):
        try:
            rec = enrich_single_event(ev, known_ids=known, coarse_catalog=catalog, llm_call=caller)
            _append_jsonl(out_path, rec)
            ok += 1
            if rec["agency_agreed"]:
                agreed += 1
            if rec["agency_changed"]:
                changed += 1
            if rec["second_domain"]:
                with_second += 1
        except Exception as exc:
            failed += 1
            print(f"[enrich-events] WARN {ev.get('id')}: {type(exc).__name__}: {exc}", flush=True)
        if idx % 25 == 0 or idx == len(todo):
            dt = time.monotonic() - t0
            print(
                f"[enrich-events] {idx}/{len(todo)} ok={ok} fail={failed} agreed={agreed} changed={changed} sec_dom={with_second} ({dt:.1f}s)",
                flush=True,
            )

    return {
        "total_events": len(events),
        "already_done": len(done_ids),
        "attempted": len(todo),
        "ok": ok,
        "failed": failed,
        "agency_agreed": agreed,
        "agency_changed": changed,
        "with_second_domain": with_second,
        "out_path": str(out_path),
    }


def run_hard_negatives(
    *,
    root: Path = ROOT,
    loop_dir: Path | None = None,
    out_dir: Path | None = None,
    llm_call: Callable[[str, str, float, int], dict[str, Any]] | None = None,
    limit: int = 0,
    server_url: str = DEFAULT_SERVER_URL,
) -> dict[str, Any]:
    root = Path(root)
    ld = Path(loop_dir) if loop_dir is not None else (root / "data/library/local_loop")
    od = Path(out_dir) if out_dir is not None else (root / "data/library/li144")
    out_path = od / "leaf_hard_negatives.jsonl"
    known = load_known_domains(root, ld)
    catalog = _coarse_catalog(root)
    caller = llm_call or make_http_llm_caller(server_url=server_url)

    events = _read_jsonl(ld / "candidate_events_local.jsonl")
    by_leaf: dict[str, dict[str, str]] = {}
    for ev in events:
        did = str(ev.get("domain_id") or "")
        if did and did not in by_leaf:
            by_leaf[did] = {
                "domain_name": str(ev.get("domain_name") or known.get(did, did)),
                "statement": str(ev.get("statement") or ""),
            }

    done_leaves = {str(r.get("domain_id")) for r in _read_jsonl(out_path)}
    todo = [(did, meta) for did, meta in sorted(by_leaf.items()) if did not in done_leaves]
    if limit > 0:
        todo = todo[:limit]

    ok = 0
    failed = 0
    t0 = time.monotonic()
    for idx, (did, meta) in enumerate(todo, 1):
        try:
            rec = generate_leaf_hard_negative(
                did,
                meta["domain_name"],
                meta["statement"],
                known_ids=known,
                coarse_catalog=catalog,
                llm_call=caller,
            )
            _append_jsonl(out_path, rec)
            ok += 1
        except Exception as exc:
            failed += 1
            print(f"[hard-negatives] WARN {did}: {type(exc).__name__}: {exc}", flush=True)
        if idx % 20 == 0 or idx == len(todo):
            dt = time.monotonic() - t0
            print(f"[hard-negatives] {idx}/{len(todo)} ok={ok} fail={failed} ({dt:.1f}s)", flush=True)

    return {
        "total_leaves": len(by_leaf),
        "already_done": len(done_leaves),
        "attempted": len(todo),
        "ok": ok,
        "failed": failed,
        "out_path": str(out_path),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repair", action="store_true", help="Run deterministic unknown-domain & duplicate cleanup")
    ap.add_argument("--dry-run", action="store_true", help="Report deterministic repair counts without writing")
    ap.add_argument("--enrich-events", action="store_true", help="Run resumable Qwen3.6 event enrichment")
    ap.add_argument("--generate-hard-negatives", action="store_true", help="Run resumable per-leaf hard negative generation")
    ap.add_argument("--enrich-all", action="store_true", help="Run repair + enrich-events + generate-hard-negatives")
    ap.add_argument("--limit", type=int, default=0, help="Optional cap per LLM stage for canary runs")
    ap.add_argument("--server-url", default=DEFAULT_SERVER_URL)
    args = ap.parse_args(argv)

    summary: dict[str, Any] = {}
    if args.repair or args.enrich_all:
        summary["repair"] = repair_bank_deterministic(dry_run=args.dry_run)
    if args.enrich_events or args.enrich_all:
        summary["enrich_events"] = run_enrich_events(limit=args.limit, server_url=args.server_url)
    if args.generate_hard_negatives or args.enrich_all:
        summary["hard_negatives"] = run_hard_negatives(limit=args.limit, server_url=args.server_url)
    if not summary:
        ap.print_help()
        return 1
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
