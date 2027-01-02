#!/usr/bin/env python3
"""LI.146 Grow-Loop Quality Guard powered by local Qwen-35B (`Qwen3.6-35B-A3B-4bit`).

Every 100 new bank or domain-map additions, runs a two-stage open-ended validation:
1. Deterministic pre-check (`li146_bank_build.lint_bank_records` / `li146_graph_lint.lint`).
2. Open-ended local Qwen-35B review (`http://127.0.0.1:8080/v1/chat/completions`, bypassing proxies)
   checking for ANY kind of issue — semantic, structural, factual, taxonomic, focus, sense mismatch, etc.

Routing & escalation policy:
- `good`   -> appended to `--accepted-out` (when provided).
- `bad`    -> quarantined to `grow_guard_bad_{bank,map}.jsonl` for bulk cleanup after every
              `1000` bank additions / `200` map additions (`bulk_fix_due=True`).
- `severe` -> quarantined to `grow_guard_severe.jsonl` and triggers immediate **PAUSE**
              (`paused=True`, writes `grow_guard_pause.json`, exits `2`).
- Systemic spike (`>= 5` items of the same `bad` category, or `bad_rate >= 0.15` when `n >= 20`)
  also triggers immediate **PAUSE** for systemic fixing.
"""
from __future__ import annotations

import argparse
import collections
import dataclasses
import datetime as dt
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import li146_credential_attach as attach
from lifeimage import li146_sense
from lifeimage import li146_step1_parse as step1
from tools import li146_bank_build as bb
from tools import li146_graph_lint as gl

DEFAULT_LI146_DIR = ROOT / "data/library/li146"
DEFAULT_GRAPH_PATH = DEFAULT_LI146_DIR / "bf_domain_graph_v1_clean.json"
DEFAULT_LLM_BASE_URL = "http://127.0.0.1:8080/v1"
DEFAULT_LLM_MODEL = "mlx-community/Qwen3.6-35B-A3B-4bit"

guard_not_sealed_test = step1.guard_not_sealed_test

_THINK_RX = re.compile(r"<think>.*?</think>", re.S | re.I)

_BANK_SYSTEM_PROMPT = (
    "You are a calibrated quality auditor for the LI.146 life-activity training bank.\n"
    "Inspect ONLY the provided paragraph fields (id, focus, entity_kind, text, life_stage, acts, domain_labels, new_domains).\n"
    "Important calibration rules:\n"
    "- Default to verdict='good' for clean, reasonable labels — minor phrasing/granularity preferences are 'good'.\n"
    "- When entity_kind='organisation', `focus` is a team, company, institution, or organisation: evaluate organisational activities cleanly "
    "(do NOT flag as wrong_focus for not being a person; life_stage='unspecified' is expected).\n"
    "- Genuine first-person texts (focus='I') MAY mention third parties marked actor='other' with empty relations.\n"
    "- A biography paragraph whose acts are ALL actor='other' (e.g. describing a subject's book reviews, posthumous "
    "exhibition, successor, or later followers) IS valid negative training data; do NOT flag it as wrong_focus.\n"
    "- Eponyms, honours, awards, and namings may have weak outcome_text and empty relations with new_domains.\n"
    "- Credentials (degrees, diplomas, licences, certificates, test scores) are NOT domains (LI.146(e)): the field studied is the "
    "content, and the credential goes in `credential` {record, patch, scores, score_source}; flag a credential placed as a domain, "
    "or a degree/test/licence act without `credential`. A scored credential without a reported score is score_source='assumed_min_pass'.\n"
    "- Abbreviations are not words: 'ACT' (a test) is not the verb act; 'US' is not 'us'.\n"
    "- Normal domain slugs (e.g. f.drink_food_preparation) should be judged by their resolved `domain_labels`, NOT slug guessing.\n"
    "- Only mark verdict='bad' for a clear, concrete labelling error (wrong focus, boilerplate/citation, wrong domain/slot, "
    "clearly wrong actor/agency/status/life_stage, missed major act, or truncated text).\n"
    "- Reserve verdict='severe' strictly for blatant defects: non-biographical/fictional text, dev leakage, hallucinated "
    "unstated outcomes (e.g. inventing a degree), or completely wrong focus person.\n"
    "When a better domain or slot relation would help, include optional `suggested_relations` "
    "(list of {\"act_index\": int, \"slot\": \"form\"|\"content\"|\"outcome\"|\"setting\", \"domain_label\": str, \"note\": str}, or [] if none).\n"
    "Reply with ONE JSON object (no markdown):\n"
    '{"verdict":"good"|"bad"|"severe","category":"short_snake_case_tag","reason":"<=20 words","confidence":0.0-1.0,'
    '"suggested_relations":[]}'
)

_MAP_SYSTEM_PROMPT = (
    "You are a calibrated quality auditor for the LI.146 domain taxonomy graph.\n"
    "Inspect the domain node (id, label, description, aliases, parents).\n"
    "Important calibration rules:\n"
    "- Default to verdict='good' for any clear, accurate plain-English field/activity/phenomenon definition, even if concise.\n"
    "- Judge the node by its `label` and `description`, NOT its legacy `id` slug (an old `_educator` or `_worker` slug with a clean field `label` is valid).\n"
    "- Geographic setting nodes (`f.region_*`) are valid if their description is accurate; every node needs an existing coarse parent.\n"
    "- A domain is something a person can gain understanding, skill or experience in, named as what a person does or undergoes. "
    "Mark 'bad' (category 'object_not_activity') a bare thing (a vehicle, a garment, a building, a substance) that should be reframed "
    "as the activity, and (category 'credential_not_domain') a degree, licence, test or status, which belongs in the credential bank.\n"
    "- Mark 'severe' (category 'sense_changed') a label or description whose sense differs from the node's original meaning "
    "(an occupation 'model' defined as scientific modelling; 'guest' defined as hosting), and 'bad' (category 'implausible_parent') "
    "a parent that a reader would not expect (phylogenetics under anthropology).\n"
    "- Mark 'bad' (category 'abbreviation_as_word') a bare abbreviation label that reads as a word (ACT, SAT): expand it and keep the "
    "abbreviation as an alias.\n"
    "- ATUS/time-use style compound activity labels (e.g. 'Organization & planning for non-household children') are valid.\n"
    "- Only mark verdict='bad' for a clear, concrete flaw: stub/label-echo description, truncated/cut-off sentence, "
    "stray/overbroad alias, minor scope drift, or questionable parent.\n"
    "- Reserve verdict='severe' strictly for blatant defects: Wikipedia homonym (TV show/film/book/journal/mythical creature), "
    "completely wrong/opposite sense definition, blatantly wrong parent (e.g. Assyriology under Earth science), "
    "or raw survey/dictionary boilerplate.\n"
    "Where needed and possible, also suggest:\n"
    "- `suggested_description`: improved 10-25 word plain-English field definition (or null if current is fine).\n"
    "- `suggested_parents`: list of better coarse parent labels when current parents are wrong/missing/incomplete (or []).\n"
    "- `suggested_relations`: list of related cross-cutting domain/skill labels when helpful (or []).\n"
    "Reply with ONE JSON object (no markdown):\n"
    '{"verdict":"good"|"bad"|"severe","category":"short_snake_case_tag","reason":"<=20 words","confidence":0.0-1.0,'
    '"suggested_description":null,"suggested_parents":[],"suggested_relations":[]}'
)


class LocalLLMUnavailableError(RuntimeError):
    """Raised when the shared local Qwen-35B endpoint cannot be reached or is unhealthy."""


@dataclasses.dataclass
class GrowGuardConfig:
    li146_dir: Path = DEFAULT_LI146_DIR
    check_every: int = 100
    bank_milestone: int = 1000
    map_milestone: int = 200
    systemic_category_threshold: int = 5
    bad_rate_threshold: float = 0.15
    min_n_for_rate_pause: int = 20
    llm_base_url: str = DEFAULT_LLM_BASE_URL
    llm_model: str = DEFAULT_LLM_MODEL
    timeout_s: float = 180.0

    @property
    def state_path(self) -> Path:
        return self.li146_dir / "grow_guard_state.json"

    @property
    def pause_path(self) -> Path:
        return self.li146_dir / "grow_guard_pause.json"

    @property
    def severe_path(self) -> Path:
        return self.li146_dir / "grow_guard_severe.jsonl"

    def bad_path(self, kind: str) -> Path:
        return self.li146_dir / f"grow_guard_bad_{kind}.jsonl"


def _utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def _make_direct_opener() -> urllib.request.OpenerDirector:
    """Bypass HTTP/HTTPS proxies for loopback calls to `127.0.0.1`."""
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def check_local_llm_health(base_url: str = DEFAULT_LLM_BASE_URL, timeout_s: float = 5.0) -> dict[str, Any]:
    """GET `<base_url>/models` directly without proxies; raise if unreachable."""
    url = f"{base_url.rstrip('/')}/models"
    req = urllib.request.Request(url, method="GET")
    opener = _make_direct_opener()
    try:
        with opener.open(req, timeout=timeout_s) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise LocalLLMUnavailableError(f"Local Qwen-35B endpoint unavailable at {url}: {exc}") from exc


def _parse_verdict_json(raw: str) -> dict[str, Any]:
    text = _THINK_RX.sub("", raw or "").strip()
    m = re.search(r"\{.*\}", text, re.S)
    if m:
        text = m.group(0)
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        return {
            "verdict": "bad",
            "category": "invalid_guard_json",
            "reason": f"Guard returned unparseable JSON: {text[:120]}",
            "confidence": 0.0,
            "suggested_description": None,
            "suggested_parents": [],
            "suggested_relations": [],
        }
    verdict = str(obj.get("verdict") or "bad").strip().lower()
    if verdict not in {"good", "bad", "severe"}:
        verdict = "bad"
    try:
        conf = max(0.0, min(1.0, float(obj.get("confidence", 0.5))))
    except (TypeError, ValueError):
        conf = 0.5
    s_desc = obj.get("suggested_description")
    s_desc = str(s_desc).strip() if isinstance(s_desc, str) and str(s_desc).strip() else None
    s_parents = [str(p).strip() for p in (obj.get("suggested_parents") or []) if str(p).strip()] if isinstance(obj.get("suggested_parents"), list) else []
    s_rels = obj.get("suggested_relations") if isinstance(obj.get("suggested_relations"), list) else []
    return {
        "verdict": verdict,
        "category": re.sub(r"[^a-z0-9_]+", "_", str(obj.get("category") or "other").lower()).strip("_") or "other",
        "reason": str(obj.get("reason") or "").strip(),
        "confidence": conf,
        "suggested_description": s_desc,
        "suggested_parents": s_parents,
        "suggested_relations": s_rels,
    }


def call_local_qwen35b(
    system_prompt: str,
    user_prompt: str,
    *,
    base_url: str = DEFAULT_LLM_BASE_URL,
    model: str = DEFAULT_LLM_MODEL,
    timeout_s: float = 180.0,
) -> dict[str, Any]:
    """Call local `Qwen3.6-35B-A3B-4bit` OpenAI-compatible chat completions endpoint without proxies."""
    url = f"{base_url.rstrip('/')}/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.0,
        "max_tokens": 384,
        "chat_template_kwargs": {"enable_thinking": False},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    opener = _make_direct_opener()
    try:
        with opener.open(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise LocalLLMUnavailableError(f"Local Qwen-35B chat call failed at {url}: {exc}") from exc
    content = str(((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "")
    return _parse_verdict_json(content)


def load_state(cfg: GrowGuardConfig) -> dict[str, Any]:
    if cfg.state_path.exists():
        return json.loads(cfg.state_path.read_text(encoding="utf-8"))
    return {
        "paused": False,
        "pause_reason": None,
        "bank_checked_total": 0,
        "bank_good_total": 0,
        "bank_bad_total": 0,
        "bank_severe_total": 0,
        "bank_last_milestone": 0,
        "bank_bulk_fix_due": False,
        "map_checked_total": 0,
        "map_good_total": 0,
        "map_bad_total": 0,
        "map_severe_total": 0,
        "map_last_milestone": 0,
        "map_bulk_fix_due": False,
        "updated_at": _utc_now(),
    }


def save_state(cfg: GrowGuardConfig, state: dict[str, Any]) -> None:
    cfg.li146_dir.mkdir(parents=True, exist_ok=True)
    state["updated_at"] = _utc_now()
    cfg.state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def _append_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def _precheck_bank_item(
    item: dict[str, Any],
    valid_ids: set[str],
    dev_ids: set[str],
    dev_texts: set[str],
    sense: Any | None = None,
) -> dict[str, Any] | None:
    pid = str(item.get("id") or "")
    t80 = str(item.get("text") or "").strip()[:80]
    if pid in dev_ids or (t80 and t80 in dev_texts):
        return {
            "verdict": "severe",
            "category": "dev_overlap",
            "reason": "Paragraph overlaps paragraphs_dev.jsonl",
            "confidence": 1.0,
        }
    rep = bb.lint_bank_records([item], valid_ids, sense=sense)
    for key in ("invalid_domain_ids", "non_verbatim_spans", "contact_leaks", "empty_text", "other_acts_with_relations",
                "credential_unknown_record"):
        if rep.get(key, 0) > 0:
            return {
                "verdict": "severe",
                "category": key,
                "reason": f"Deterministic bank pre-check failed: {key}={rep[key]}",
                "confidence": 1.0,
            }
    for key in (
        "zero_act_para",
        "boilerplate_text",
        "bad_focus",
        "dup_act_in_para",
        "focus_empty_rels_without_no_leaf_fits",
        "missing_act_confidence",
        "non_verb_token",
        "ongoing_conferred_degree",
        "dup_domain_across_slots",
        "outcome_text_without_outcome",
        "life_stage_mismatch",
        "wiki_citation_needed",
        "duplicated_focus_surname",
        "credential_as_content",
        "credential_missing",
        "credential_bad_score_source",
        "bibliography_act",
        "graduate_as_producer",
        *bb.FAULT_KEYS,
        "sense_suspect",
    ):
        if (rep.get(key) or 0) > 0:
            return {
                "verdict": "bad",
                "category": key,
                "reason": f"Deterministic bank pre-check flagged: {key}={rep[key]}",
                "confidence": 0.98,
            }
    return None


_ABBR = re.compile(r"[A-Z0-9&.+-]{2,8}s?")


def _norm_name(t: Any) -> str:
    """Names compare case-insensitively, except abbreviations, which keep their case (ACT is not act)."""
    t = str((t.get("text") if isinstance(t, dict) else t) or "").strip()
    return t if _ABBR.fullmatch(t) else t.lower()


_GRAPHS: dict[str, Any] = {}


def _load_graph(li146_dir: Path) -> dict[str, Any] | None:
    """The cleaned map in the guard's own directory, if built there (the whole-map checks need it)."""
    path = Path(li146_dir) / DEFAULT_GRAPH_PATH.name
    key = f"{path}:{path.stat().st_mtime if path.exists() else 0}"
    if key not in _GRAPHS:
        _GRAPHS[key] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    return _GRAPHS[key]


def _verdict(verdict: str, category: str, reason: str) -> dict[str, Any]:
    return {"verdict": verdict, "category": category, "reason": reason, "confidence": 1.0 if verdict == "severe" else 0.98}


def _graph_checks(item: dict[str, Any], graph: dict[str, Any]) -> dict[str, Any] | None:
    """Checks a new domain against the whole map: parents exist, and no name or description repeats another node's."""
    nid = str(item.get("id") or "")
    others = [n for n in graph.get("nodes") or [] if n.get("id") != nid]
    coarse = {}
    for n in others:
        if str(n.get("id", "")).startswith(("c.", "s.")):
            coarse[str(n["id"])] = n["id"]
            coarse[_norm_name(n.get("label"))] = n["id"]
    parents = list(item.get("parents") or [])
    if not parents:
        return _verdict("bad", "no_parent", "A new domain needs at least one existing coarse parent")
    unknown = [p for p in parents if str(p) not in coarse and _norm_name(p) not in coarse]
    if unknown:
        return _verdict("bad", "unknown_parent", f"Parent not in the map: {unknown[0]}")
    taken = {}
    for n in others:
        for t in [n.get("label")] + list(n.get("aliases") or []):
            if _norm_name(t):
                taken[_norm_name(t)] = n["id"]
    for t in [item.get("label")] + list(item.get("aliases") or []):
        if _norm_name(t) in taken:
            return _verdict("bad", "duplicate_label", f"'{t}' already names {taken[_norm_name(t)]}: add it as an alias there")
    desc = " ".join(str(item.get("description") or "").lower().split())
    for n in others:
        if desc and desc == " ".join(str(n.get("description") or "").lower().split()):
            return _verdict("bad", "duplicate_description", f"Same description as {n['id']}: merge or distinguish")
    return None


def _precheck_map_item(item: dict[str, Any], graph: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Deterministic map pre-check. Faults found in the lead's spot checks (2026-12-23/24) are stopped here."""
    nid = str(item.get("id") or "")
    if not nid.startswith("f."):
        return None
    label = str(item.get("label") or "")
    _, cred_bank, cred_caps_rx = bb._credential_context()
    if bb._CRED_WORD_RX.search(label) or (cred_caps_rx and cred_caps_rx.fullmatch(label.strip())):
        return _verdict("bad", "credential_not_domain", "A credential is a template in the credential bank (LI.146(e)), not a domain")
    found = _precheck_map_item_local(item)
    if found and found["verdict"] == "severe":
        return found
    if graph is not None:
        g = _graph_checks(item, graph)
        if g:
            return g
    return found


def _precheck_map_item_local(item: dict[str, Any]) -> dict[str, Any] | None:
    nid = str(item.get("id") or "")
    if not nid.startswith("f."):
        return None
    parents = list(item.get("parents") or [])
    p_ids = [
        "c.higher_education" if str(p).strip().lower() == "higher education" else f"c._parent_{idx}"
        for idx, p in enumerate(parents)
    ]
    nodes = [
        {"id": p_ids[idx], "label": str(p), "level": "coarse", "description": "", "aliases": []}
        for idx, p in enumerate(parents)
    ]
    nodes.append(
        {
            "id": nid,
            "label": item.get("label") or "",
            "level": "fine",
            "description": item.get("description") or "",
            "aliases": item.get("aliases") or [],
        }
    )
    edges = [
        {"source": nid, "target": p_ids[idx], "rel": "upstream", "weight": 1.0 / max(1, len(parents))}
        for idx in range(len(parents))
    ]
    if not parents:
        # Let parentless nodes be judged on content, not auto-failed if queued.
        edges = [{"source": nid, "target": "c._placeholder", "rel": "upstream", "weight": 1.0}]
        nodes.append({"id": "c._placeholder", "label": "", "level": "coarse", "description": "", "aliases": []})
    rep = gl.lint({"nodes": nodes, "edges": edges})
    counts = rep.get("counts") or {}
    for key in ("wiki_homonym", "journal", "metadata", "ontology_jargon", "etym_pron_artifact", "higher_ed_contradiction"):
        if counts.get(key, 0) > 0:
            return {
                "verdict": "severe",
                "category": key,
                "reason": f"Deterministic map pre-check failed: {key}",
                "confidence": 1.0,
            }
    for key in (
        "taxonomy_header",
        "abbreviation_label",
        "person_noun_label",
        "classification_text",
        "survey_label_jargon",
        "dangling_cutoff",
        "cut_off",
        "repeats_label",
        "parent_label_echo",
        "fragment",
        "short",
        "junk_alias",
        "wiki_residue",
        "self_dup_alias",
        "survey_desc_or_alias_jargon",
        "unclosed_paren_desc",
    ):
        if counts.get(key, 0) > 0:
            return {
                "verdict": "bad",
                "category": key,
                "reason": f"Deterministic map pre-check flagged: {key}",
                "confidence": 0.98,
            }
    return None


LLMCallable = Callable[[str, str], dict[str, Any]]


def _with_credentials(item: dict[str, Any]) -> dict[str, Any]:
    """A copy of a grown row with each act's credential attached, as the extractor does, whatever wrote the row."""
    item = json.loads(json.dumps(item))
    for act in item.get("acts") or []:
        if bb.is_graduate_as_producer(act):
            act["agency"] = "beneficiary"
        attach.attach_credential(act, item.get("entity_kind"))
    return item


def _format_bank_item_for_llm(item: dict[str, Any], labels_by_id: dict[str, str]) -> dict[str, Any]:
    """Strip pipeline provenance metadata and resolve domain IDs to human labels for Qwen-35B review."""
    used_ids: list[str] = []
    for a in item.get("acts") or []:
        rels = a.get("relations") or {}
        for rk in ("form", "content", "outcome", "setting"):
            for d in rels.get(rk) or []:
                if d not in used_ids:
                    used_ids.append(str(d))
    return {
        "id": item.get("id"),
        "focus": item.get("focus"),
        "entity_kind": item.get("entity_kind") or "person",
        "life_stage": item.get("life_stage"),
        "text": item.get("text"),
        "acts": item.get("acts") or [],
        "domain_labels": {d: labels_by_id.get(d, d) for d in used_ids},
        "new_domains": item.get("new_domains") or [],
    }


def process_batch(
    kind: str,
    items: list[dict[str, Any]],
    *,
    cfg: GrowGuardConfig = GrowGuardConfig(),
    valid_ids: set[str] | None = None,
    labels_by_id: dict[str, str] | None = None,
    dev_ids: set[str] | None = None,
    dev_texts: set[str] | None = None,
    accepted_out: Path | None = None,
    llm_fn: LLMCallable | None = None,
    dry_run: bool = False,
    sense: Any | None = None,
) -> dict[str, Any]:
    """Run two-stage grow-loop guard over a batch of bank or map additions."""
    if kind not in {"bank", "map"}:
        raise ValueError(f"Unsupported guard kind: {kind!r}")
    state = load_state(cfg)
    if state.get("paused"):
        return {
            "status": "PAUSED",
            "reason": state.get("pause_reason") or "Grow guard is paused pending systemic fix; run --resume after fixing.",
            "checked": 0,
            "good": 0,
            "bad": 0,
            "severe": 0,
        }

    v_ids = valid_ids if valid_ids is not None else set()
    l_map = labels_by_id if labels_by_id is not None else {}
    d_ids = dev_ids if dev_ids is not None else set()
    d_texts = dev_texts if dev_texts is not None else set()
    sys_prompt = _BANK_SYSTEM_PROMPT if kind == "bank" else _MAP_SYSTEM_PROMPT
    call_llm = llm_fn or (
        lambda s, u: call_local_qwen35b(s, u, base_url=cfg.llm_base_url, model=cfg.llm_model, timeout_s=cfg.timeout_s)
    )

    good_items: list[dict[str, Any]] = []
    bad_rows: list[dict[str, Any]] = []
    severe_rows: list[dict[str, Any]] = []
    cat_counts: collections.Counter[str] = collections.Counter()

    t_start = time.time()
    t_hb = t_start
    for idx, item in enumerate(items, 1):
        if kind == "bank":
            item = _with_credentials(item)
        pre = _precheck_bank_item(item, v_ids, d_ids, d_texts, sense=sense) if kind == "bank" else _precheck_map_item(item, _load_graph(cfg.li146_dir))
        if pre is not None:
            result = pre
            source = "deterministic_precheck"
        elif dry_run:
            result = {"verdict": "good", "category": "dry_run_skip", "reason": "dry-run skipped LLM call", "confidence": 1.0}
            source = "dry_run"
        else:
            llm_payload = _format_bank_item_for_llm(item, l_map) if kind == "bank" else item
            result = call_llm(sys_prompt, json.dumps(llm_payload, ensure_ascii=False))
            source = cfg.llm_model

        record = {
            "id": str(item.get("id") or ""),
            "kind": kind,
            "verdict": result["verdict"],
            "category": result["category"],
            "reason": result["reason"],
            "confidence": result["confidence"],
            "source": source,
            "timestamp": _utc_now(),
            "item": item,
        }
        if result["verdict"] == "good":
            good_items.append(item)
        elif result["verdict"] == "severe":
            severe_rows.append(record)
            cat_counts[result["category"]] += 1
        else:
            bad_rows.append(record)
            cat_counts[result["category"]] += 1

        now = time.time()
        if (now - t_hb) >= 60.0 or idx == len(items):
            print(
                f"[PROGRESS] grow_guard({kind}): {idx}/{len(items)} ({100.0 * idx / max(1, len(items)):.1f}%) "
                f"good={len(good_items)} bad={len(bad_rows)} severe={len(severe_rows)} elapsed={now - t_start:.0f}s",
                flush=True,
            )
            t_hb = now

    if not dry_run:
        if accepted_out is not None and good_items:
            _append_jsonl(accepted_out, good_items)
        _append_jsonl(cfg.bad_path(kind), bad_rows)
        _append_jsonl(cfg.severe_path, severe_rows)

    checked = len(items)
    bad_rate = (len(bad_rows) + len(severe_rows)) / max(1, checked)
    top_cat, top_cnt = cat_counts.most_common(1)[0] if cat_counts else (None, 0)

    pause_reasons: list[str] = []
    if severe_rows:
        pause_reasons.append(f"severe_count={len(severe_rows)} (categories: {dict(cat_counts)})")
    if top_cat and top_cnt >= cfg.systemic_category_threshold:
        pause_reasons.append(f"systemic_category={top_cat} count={top_cnt}>={cfg.systemic_category_threshold}")
    if checked >= cfg.min_n_for_rate_pause and bad_rate >= cfg.bad_rate_threshold:
        pause_reasons.append(f"bad_rate={bad_rate:.3f}>={cfg.bad_rate_threshold:.2f}")

    # Update cumulative state & bulk-cleanup milestones
    prefix = f"{kind}_"
    state[prefix + "checked_total"] = int(state.get(prefix + "checked_total", 0)) + checked
    state[prefix + "good_total"] = int(state.get(prefix + "good_total", 0)) + len(good_items)
    state[prefix + "bad_total"] = int(state.get(prefix + "bad_total", 0)) + len(bad_rows)
    state[prefix + "severe_total"] = int(state.get(prefix + "severe_total", 0)) + len(severe_rows)

    milestone = cfg.bank_milestone if kind == "bank" else cfg.map_milestone
    prev_m = int(state.get(prefix + "last_milestone", 0))
    cur_total = int(state[prefix + "checked_total"])
    bulk_fix_due = False
    if (cur_total // milestone) > (prev_m // milestone) and int(state[prefix + "bad_total"]) > 0:
        bulk_fix_due = True
        state[prefix + "bulk_fix_due"] = True
        state[prefix + "last_milestone"] = cur_total

    paused = bool(pause_reasons)
    status = "PAUSE_FOR_SYSTEMIC_FIX" if paused else ("BULK_FIX_DUE" if bulk_fix_due else "OK")
    report = {
        "status": status,
        "kind": kind,
        "checked": checked,
        "good": len(good_items),
        "bad": len(bad_rows),
        "severe": len(severe_rows),
        "bad_rate": round(bad_rate, 4),
        "categories": dict(cat_counts),
        "pause_reasons": pause_reasons,
        "bulk_fix_due": bulk_fix_due,
        "milestone": milestone,
        "cumulative_checked": cur_total,
        "timestamp": _utc_now(),
    }

    if not dry_run:
        if paused:
            state["paused"] = True
            state["pause_reason"] = "; ".join(pause_reasons)
            cfg.pause_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        save_state(cfg, state)
    return report


def _count_jsonl(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())


def build_guard_summary(cfg: GrowGuardConfig = GrowGuardConfig()) -> dict[str, Any]:
    state = load_state(cfg)
    return {
        "paused": bool(state.get("paused")),
        "pause_reason": state.get("pause_reason"),
        "bank_checked_total": int(state.get("bank_checked_total", 0)),
        "bank_bad_queued": _count_jsonl(cfg.bad_path("bank")),
        "bank_bulk_fix_due": bool(state.get("bank_bulk_fix_due")),
        "map_checked_total": int(state.get("map_checked_total", 0)),
        "map_bad_queued": _count_jsonl(cfg.bad_path("map")),
        "map_bulk_fix_due": bool(state.get("map_bulk_fix_due")),
        "severe_queued": _count_jsonl(cfg.severe_path),
    }


_PREVENTION_HINTS: dict[str, str] = {
    "wrong_domain_slot": "Check slot routing (e.g. f.region_* -> setting, activity -> form, topic/field -> content, award/degree -> credential).",
    "credential_as_domain": "Add missing degree/licence abbreviations to li146_credential_attach.py and strip credential nodes before domain placement.",
    "wrong_focus": "Skip/fix rows where focus='unnamed subject' despite an explicit named person in text, or where focus is mismatched.",
    "dup_domain_across_slots": "Deduplicate domains across form > content > setting (and outcome ∩ setting) in verify_step3_selection().",
    "dup_act_in_para": "Deduplicate (span, verb, actor) keys inside verify_and_normalize_parse().",
    "zero_act_para": "Raise Step 1 max_tokens or filter non-biographical header/stub paragraphs.",
    "wrong_verb_extraction": "Require alphabetic action verbs (reject nominalizations like 'experimentation' or role nouns).",
    "wrong_actor": "Mark acts performed by third parties/events about the focus as actor='other' with empty relations.",
}


def summarize_guard_failures(results: list[dict[str, Any]], *, max_examples: int = 3) -> dict[str, Any]:
    """Summarize guard verdicts into ranked failure categories with concrete prevention hints."""
    good = bad = severe = 0
    cat_counts: collections.Counter[str] = collections.Counter()
    examples: dict[str, list[dict[str, str]]] = {}
    for r in results:
        v = str(r.get("verdict") or "")
        if v == "good":
            good += 1
            continue
        if v == "severe":
            severe += 1
        else:
            bad += 1
        cat = str(r.get("category") or "unknown")
        cat_counts[cat] += 1
        ex_list = examples.setdefault(cat, [])
        if len(ex_list) < max_examples:
            ex_list.append({
                "id": str(r.get("id") or ""),
                "verdict": v,
                "reason": str(r.get("reason") or "")[:200],
            })
    top_issues = [
        {
            "category": cat,
            "count": cnt,
            "hint": _PREVENTION_HINTS.get(cat, "Inspect examples and add a targeted lint or post-processing guard if recurring."),
            "examples": examples.get(cat, []),
        }
        for cat, cnt in cat_counts.most_common()
    ]
    total = good + bad + severe
    return {
        "total": total,
        "good": good,
        "bad": bad,
        "severe": severe,
        "pass_rate": round(good / max(1, total), 4),
        "top_issues": top_issues,
    }


def eval_all_resumable(
    kind: str,
    items: list[dict[str, Any]],
    out_all: Path,
    *,
    cfg: GrowGuardConfig = GrowGuardConfig(),
    valid_ids: set[str] | None = None,
    labels_by_id: dict[str, str] | None = None,
    dev_ids: set[str] | None = None,
    dev_texts: set[str] | None = None,
    llm_fn: LLMCallable | None = None,
    dry_run: bool = False,
    sense: Any | None = None,
) -> dict[str, Any]:
    """Resumably evaluate every item in a corpus, flushing each JSONL row immediately with suggestions."""
    if kind not in {"bank", "map"}:
        raise ValueError(f"Unsupported guard kind: {kind!r}")
    v_ids = valid_ids if valid_ids is not None else set()
    l_map = labels_by_id if labels_by_id is not None else {}
    d_ids = dev_ids if dev_ids is not None else set()
    d_texts = dev_texts if dev_texts is not None else set()
    sys_prompt = _BANK_SYSTEM_PROMPT if kind == "bank" else _MAP_SYSTEM_PROMPT
    call_llm = llm_fn or (
        lambda s, u: call_local_qwen35b(s, u, base_url=cfg.llm_base_url, model=cfg.llm_model, timeout_s=cfg.timeout_s)
    )

    done_ids: set[str] = set()
    good = bad = severe = with_sugg = 0
    cat_counts: collections.Counter[str] = collections.Counter()
    out_all.parent.mkdir(parents=True, exist_ok=True)
    if out_all.exists():
        for line in out_all.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            done_ids.add(str(r.get("id") or ""))
            v = r.get("verdict")
            if v == "good":
                good += 1
            elif v == "severe":
                severe += 1
                cat_counts[str(r.get("category") or "other")] += 1
            else:
                bad += 1
                cat_counts[str(r.get("category") or "other")] += 1
            if r.get("suggested_description") or r.get("suggested_parents") or r.get("suggested_relations"):
                with_sugg += 1

    pending = [it for it in items if str(it.get("id") or "") not in done_ids]
    t_start = time.time()
    t_hb = t_start
    newly_done = 0
    with out_all.open("a", encoding="utf-8") as fh:
        for idx, item in enumerate(pending, 1):
            pre = _precheck_bank_item(item, v_ids, d_ids, d_texts, sense=sense) if kind == "bank" else _precheck_map_item(item, _load_graph(cfg.li146_dir))
            if pre is not None:
                result = {
                    **pre,
                    "suggested_description": None,
                    "suggested_parents": [],
                    "suggested_relations": [],
                }
                source = "deterministic_precheck"
            elif dry_run:
                result = {
                    "verdict": "good",
                    "category": "dry_run_skip",
                    "reason": "dry-run skipped LLM call",
                    "confidence": 1.0,
                    "suggested_description": None,
                    "suggested_parents": [],
                    "suggested_relations": [],
                }
                source = "dry_run"
            else:
                llm_payload = _format_bank_item_for_llm(item, l_map) if kind == "bank" else item
                result = call_llm(sys_prompt, json.dumps(llm_payload, ensure_ascii=False))
                source = cfg.llm_model

            row = {
                "id": str(item.get("id") or ""),
                "kind": kind,
                "verdict": result["verdict"],
                "category": result["category"],
                "reason": result["reason"],
                "confidence": result["confidence"],
                "suggested_description": result.get("suggested_description"),
                "suggested_parents": result.get("suggested_parents") or [],
                "suggested_relations": result.get("suggested_relations") or [],
                "source": source,
                "timestamp": _utc_now(),
            }
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()
            newly_done += 1
            if row["verdict"] == "good":
                good += 1
            elif row["verdict"] == "severe":
                severe += 1
                cat_counts[row["category"]] += 1
            else:
                bad += 1
                cat_counts[row["category"]] += 1
            if row["suggested_description"] or row["suggested_parents"] or row["suggested_relations"]:
                with_sugg += 1

            now = time.time()
            if (now - t_hb) >= 60.0 or idx == len(pending):
                elapsed = now - t_start
                rate = idx / max(elapsed, 1e-6)
                eta = (len(pending) - idx) / max(rate, 1e-6)
                print(
                    f"[PROGRESS] eval_all({kind}): {len(done_ids) + idx}/{len(items)} "
                    f"({100.0 * (len(done_ids) + idx) / max(1, len(items)):.1f}%) "
                    f"good={good} bad={bad} severe={severe} sugg={with_sugg} "
                    f"s/item={elapsed / idx:.2f} elapsed={elapsed:.0f}s eta={eta:.0f}s",
                    flush=True,
                )
                t_hb = now

    all_rows = [json.loads(l) for l in out_all.read_text(encoding="utf-8").splitlines() if l.strip()] if out_all.exists() else []
    digest = summarize_guard_failures(all_rows)
    digest_path = out_all.with_name(out_all.name + ".digest.json")
    digest_path.write_text(json.dumps(digest, indent=2) + "\n", encoding="utf-8")

    return {
        "status": "EVAL_ALL_COMPLETE",
        "kind": kind,
        "total": len(items),
        "resumed_from": len(done_ids),
        "newly_evaluated": newly_done,
        "good": good,
        "bad": bad,
        "severe": severe,
        "with_suggestions": with_sugg,
        "categories": dict(cat_counts.most_common()),
        "out_all": str(out_all),
        "digest_path": str(digest_path),
        "top_hints": [
            {"category": x["category"], "count": x["count"], "hint": x["hint"]}
            for x in digest["top_issues"][:5]
        ],
        "timestamp": _utc_now(),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--li146-dir", type=Path, default=DEFAULT_LI146_DIR)
    ap.add_argument("--graph", type=Path, default=DEFAULT_GRAPH_PATH)
    ap.add_argument("--kind", choices=["bank", "map"], default=None)
    ap.add_argument("--input", type=Path, default=None)
    ap.add_argument("--accepted-out", type=Path, default=None)
    ap.add_argument("--eval-all", action="store_true", help="Evaluate all items resumably without pausing")
    ap.add_argument("--out-all", type=Path, default=None, help="Output JSONL for --eval-all")
    ap.add_argument("--digest", type=Path, default=None, help="Print guard-to-rule digest for an existing results JSONL")
    ap.add_argument("--check-dev", type=Path, default=None)
    ap.add_argument("--check-every", type=int, default=100)
    ap.add_argument("--bank-milestone", type=int, default=1000)
    ap.add_argument("--map-milestone", type=int, default=200)
    ap.add_argument("--llm-url", default=DEFAULT_LLM_BASE_URL)
    ap.add_argument("--llm-model", default=DEFAULT_LLM_MODEL)
    ap.add_argument("--timeout-s", type=float, default=180.0)
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    cfg = GrowGuardConfig(
        li146_dir=args.li146_dir,
        check_every=args.check_every,
        bank_milestone=args.bank_milestone,
        map_milestone=args.map_milestone,
        llm_base_url=args.llm_url,
        llm_model=args.llm_model,
        timeout_s=args.timeout_s,
    )

    if args.status:
        print(json.dumps(build_guard_summary(cfg), indent=2), flush=True)
        return 0

    if args.resume:
        state = load_state(cfg)
        state["paused"] = False
        state["pause_reason"] = None
        save_state(cfg, state)
        if cfg.pause_path.exists():
            cfg.pause_path.unlink()
        print(json.dumps({"status": "RESUMED", **build_guard_summary(cfg)}, indent=2), flush=True)
        return 0

    if args.digest is not None:
        rows = [json.loads(l) for l in args.digest.read_text(encoding="utf-8").splitlines() if l.strip()]
        print(json.dumps(summarize_guard_failures(rows), indent=2), flush=True)
        return 0

    if not args.kind or not args.input:
        ap.error("--kind and --input are required unless --status or --resume is passed")

    guard_not_sealed_test(args.input)
    if args.check_dev is not None:
        guard_not_sealed_test(args.check_dev)

    if not args.dry_run:
        try:
            check_local_llm_health(cfg.llm_base_url)
        except LocalLLMUnavailableError as exc:
            print(json.dumps({"status": "PAUSE_LLM_UNAVAILABLE", "error": str(exc)}, indent=2), flush=True)
            return 2

    items = [json.loads(l) for l in args.input.read_text(encoding="utf-8").splitlines() if l.strip()]
    valid_ids: set[str] = set()
    labels_by_id: dict[str, str] = {}
    sense = None
    if args.kind == "bank" and args.graph.exists():
        g = step1.load_domain_graph(args.graph)
        sense = li146_sense.try_scorer(g)
        for n in g.get("nodes") or []:
            if isinstance(n, dict) and n.get("id"):
                nid = str(n["id"])
                valid_ids.add(nid)
                labels_by_id[nid] = str(n.get("label") or nid)

    dev_ids: set[str] = set()
    dev_texts: set[str] = set()
    if args.check_dev is not None and args.check_dev.exists():
        for line in args.check_dev.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("id"):
                dev_ids.add(str(r["id"]))
            t80 = str(r.get("text") or "").strip()[:80]
            if t80:
                dev_texts.add(t80)

    if args.eval_all:
        if not args.out_all:
            ap.error("--out-all is required when --eval-all is passed")
        guard_not_sealed_test(args.out_all)
        report = eval_all_resumable(
            args.kind,
            items,
            args.out_all,
            cfg=cfg,
            valid_ids=valid_ids,
            labels_by_id=labels_by_id,
            dev_ids=dev_ids,
            dev_texts=dev_texts,
            dry_run=args.dry_run,
            sense=sense,
        )
        print(json.dumps(report, indent=2), flush=True)
        return 0

    report = process_batch(
        args.kind,
        items,
        cfg=cfg,
        valid_ids=valid_ids,
        labels_by_id=labels_by_id,
        dev_ids=dev_ids,
        dev_texts=dev_texts,
        accepted_out=args.accepted_out,
        dry_run=args.dry_run,
        sense=sense,
    )
    print(json.dumps(report, indent=2), flush=True)
    return 2 if report["status"] == "PAUSE_FOR_SYSTEMIC_FIX" else 0


if __name__ == "__main__":
    raise SystemExit(main())
