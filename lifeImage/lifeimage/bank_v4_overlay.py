"""Non-destructive overlay loader and writer for canonical `bank_v4` events.

Keeps `data/library/event_types_v4_events.jsonl` immutable for baseline tests while
letting local depollution, cliché-name replacements, epistemic tags, fine-detail
audits, and approved fine-domain reincorporations apply seamlessly via
`data/library/local_loop/bank_v4_overrides_local.jsonl` and
`data/library/local_loop/bank_v4_fine_reincorporations_local.jsonl`.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BANK_V4_REL = Path("data/library/event_types_v4_events.jsonl")
DEFAULT_LOOP_DIR_REL = Path("data/library/local_loop")
OVERRIDES_FILENAME = "bank_v4_overrides_local.jsonl"
FINE_REINC_FILENAME = "bank_v4_fine_reincorporations_local.jsonl"


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def write_bank_v4_overrides(loop_dir: Path, overrides: list[dict[str, Any]]) -> Path:
    """Atomically write `bank_v4_overrides_local.jsonl` inside `loop_dir`."""
    loop_dir = Path(loop_dir)
    loop_dir.mkdir(parents=True, exist_ok=True)
    out_path = loop_dir / OVERRIDES_FILENAME
    tmp_path = out_path.with_name(f"{out_path.name}.tmp.{os.getpid()}")
    payload = "".join(
        json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n"
        for r in overrides
    )
    tmp_path.write_text(payload, encoding="utf-8")
    os.replace(tmp_path, out_path)
    return out_path


def load_bank_v4_overrides(loop_dir: Path) -> dict[str, dict[str, Any]]:
    """Load `bank_v4_overrides_local.jsonl` indexed by event `id`."""
    out: dict[str, dict[str, Any]] = {}
    for row in _read_jsonl(Path(loop_dir) / OVERRIDES_FILENAME):
        eid = str(row.get("id") or row.get("event_id") or "").strip()
        if eid:
            out[eid] = row
    return out


def _normalize_fine_links(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_did: dict[str, dict[str, Any]] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        did = str(item.get("domain") or item.get("id") or "").strip()
        if not did:
            continue
        w = max(1e-4, float(item.get("weight") or 0.55))
        c = min(0.985, max(0.05, float(item.get("confidence") or 0.80)))
        rel = str(item.get("rel") or "content")
        prev = by_did.get(did)
        if prev is None or w > prev["weight"]:
            by_did[did] = {"domain": did, "rel": rel, "weight": w, "confidence": round(c, 4)}
    ordered = sorted(by_did.values(), key=lambda x: (-x["weight"], x["domain"]))
    tot = sum(x["weight"] for x in ordered) or 1.0
    for rec in ordered:
        rec["weight"] = round(rec["weight"] / tot, 6)
    if ordered:
        diff = round(1.0 - sum(x["weight"] for x in ordered), 6)
        if abs(diff) > 0:
            ordered[0]["weight"] = round(ordered[0]["weight"] + diff, 6)
    return ordered


def load_bank_v4_effective(
    root: Path = ROOT,
    loop_dir: Path | None = None,
    *,
    apply_overrides: bool = True,
    include_quarantined: bool = False,
) -> list[dict[str, Any]]:
    """Load `event_types_v4_events.jsonl` with optional non-destructive local overlays merged."""
    root = Path(root)
    canonical_rows = _read_jsonl(root / BANK_V4_REL)
    if not apply_overrides:
        return canonical_rows

    ldir = Path(loop_dir) if loop_dir is not None else (root / DEFAULT_LOOP_DIR_REL)
    overrides_by_id = load_bank_v4_overrides(ldir)

    fine_reinc_by_id: dict[str, list[dict[str, Any]]] = {}
    for ov in _read_jsonl(ldir / FINE_REINC_FILENAME):
        eid = str(ov.get("event_id") or ov.get("id") or "").strip()
        if eid:
            fine_reinc_by_id.setdefault(eid, []).append(ov)

    if not overrides_by_id and not fine_reinc_by_id:
        return canonical_rows

    effective: list[dict[str, Any]] = []
    for ev in canonical_rows:
        merged = dict(ev)
        eid = str(ev.get("id") or "").strip()

        ov = overrides_by_id.get(eid)
        if ov is not None:
            if ov.get("quarantined") is True and not include_quarantined:
                continue
            for k, v in ov.items():
                if k in ("id", "bank_id", "task_id") and not v:
                    continue
                merged[k] = v

        reinc_entries = fine_reinc_by_id.get(eid) or []
        if reinc_entries:
            existing_doms = {
                str(d.get("id") or d.get("domain") or "")
                for d in (merged.get("domains") or [])
                if isinstance(d, dict)
            }
            fine_list = [dict(f) for f in (merged.get("fine_domains") or []) if isinstance(f, dict)]
            existing_fine = {
                str(f.get("domain") or f.get("id") or "")
                for f in fine_list
            }
            traces = [dict(t) for t in (merged.get("reincorporated_fine_domains") or []) if isinstance(t, dict)]
            seen_traces = {(t.get("domain_id"), t.get("proposal_key")) for t in traces}
            added_fine = False

            for r in reinc_entries:
                did = str(r.get("domain_id") or "").strip()
                if not did:
                    continue
                if did not in existing_doms and did not in existing_fine:
                    fine_list.append({
                        "domain": did,
                        "rel": str(r.get("rel") or "content"),
                        "weight": 0.55,
                        "confidence": 0.80,
                    })
                    existing_fine.add(did)
                    added_fine = True
                tr_key = (did, r.get("proposal_key"))
                if tr_key not in seen_traces:
                    seen_traces.add(tr_key)
                    traces.append({
                        "domain_id": did,
                        "from_proposal_label": r.get("from_proposal_label"),
                        "proposal_key": r.get("proposal_key"),
                        "resolution": r.get("resolution"),
                        "approved_via": r.get("approved_via"),
                    })
            if added_fine:
                merged["fine_domains"] = _normalize_fine_links(fine_list)
            elif fine_list and "fine_domains" not in merged:
                merged["fine_domains"] = _normalize_fine_links(fine_list)
            if traces:
                merged["reincorporated_fine_domains"] = traces

        effective.append(merged)

    return effective
