#!/usr/bin/env python3
"""LI.146 Task 3: Domain graph hygiene — merge near-duplicates as aliases & generate definitional descriptions.

Non-destructive: reads `data/library/local_loop/bf_domain_graph_v1.json` and writes:
- `data/library/li146/domain_id_map.json` (old_id -> new_id map applied by `li146_score.compare`)
- `data/library/li146/bf_domain_graph_v1_clean.json` (local, gitignored cleaned graph with merged
  aliases, redirected deduplicated edges, zero self-loops, and optional LLM-authored definitions)

Rework per lead review: NO templated boilerplate filler ("is an activity, practice, or domain under ...").
Fragment descriptions are replaced with one plain-English definitional sentence describing what the
domain is and what a person does in it, authored by the local model from ONLY label, parents,
siblings, and existing aliases (never tuning paragraphs or their labels). Stray fragment aliases
(e.g. "santo domingo", "last decade", "academic pressure") are scrubbed from descriptions and aliases.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GRAPH_PATH = ROOT / "data/library/local_loop/bf_domain_graph_v1.json"
DEFAULT_OUT_GRAPH = ROOT / "data/library/li146/bf_domain_graph_v1_clean.json"
DEFAULT_OUT_MAP = ROOT / "data/library/li146/domain_id_map.json"
DEFAULT_OUT_PILOT = ROOT / "data/library/li146/domain_descriptions_sample50.jsonl"
DEFAULT_MODEL = "mlx-community/Qwen3-4B-4bit"

# Explicit near-duplicate merges named in LI.146 Task 3.
DEFAULT_MERGE_MAP: dict[str, str] = {
    "f.family_practice": "f.family_and_general_practice_medicine",
    "f.studying_dentistry": "f.dental_studies",
    "f.negotiation": "f.negotiating",
    "f.doctoral_degree_completion": "f.doctorate",
}

_BOILERPLATE_PHRASES = (
    "is an activity, practice, or domain under",
    "is a life activity, practice, or knowledge domain",
    "also known as:",
    "atus 2025 major activity category",
)

_METADATA_RX = re.compile(r"\batus\s+20\d{2}\s+major\s+activity\s+category\b", re.I)
_THINK_RX = re.compile(r"<think>.*?</think>", re.S | re.I)
_WORD_RX = re.compile(r"[a-z0-9]+")

_STOPWORDS = frozenset({
    "a", "an", "and", "or", "of", "the", "in", "on", "at", "to", "for", "with", "by", "from",
    "as", "is", "are", "be", "that", "this", "it", "its", "other", "general", "activity",
    "activities", "practice", "work", "study", "studies", "domain", "field", "branch", "type",
})

_CLAUSE_VERB_ENDINGS = frozenset({
    "functioned", "confirming", "confirmed", "ensuring", "completed", "started", "reported",
    "showing", "causing", "making", "using", "having", "being", "getting",
})


def _alias_text(a: Any) -> str:
    return str(a.get("text") if isinstance(a, dict) else a).strip()


def _content_stems(text: str) -> set[str]:
    out = set()
    for w in _WORD_RX.findall(text.lower()):
        if len(w) <= 2 or w in _STOPWORDS:
            continue
        out.add(w[:5])
    return out


def is_fragment_description(node: dict[str, Any], *, min_desc_words: int = 6) -> bool:
    """True if a fine domain (`f.*`) lacks a real plain-English definition."""
    nid = str(node.get("id") or "")
    if not nid.startswith("f."):
        return False
    desc = str(node.get("description") or "").strip()
    if not desc:
        return True
    label = str(node.get("label") or "").strip()
    if desc.lower() == label.lower():
        return True
    if _METADATA_RX.search(desc):
        return True
    if len(desc.split()) < min_desc_words:
        return True
    return False


def is_likely_stray_fragment(text: str, label: str) -> bool:
    """Conservative detector for clearly broken metadata/clause fragments stored as desc/alias.

    Does NOT drop aliases solely for lacking lexical overlap with `label`, because genuine
    synonyms (e.g. 'tasseography', 'face reading', 'health tech', 'CAM') often use different stems.
    """
    t = text.strip()
    if not t:
        return False
    words = t.split()
    if len(words) > 6:
        return False
    low = t.lower()
    if low == label.strip().lower():
        return False
    if _METADATA_RX.search(t):
        return True
    last_w = _WORD_RX.findall(low)[-1] if _WORD_RX.findall(low) else ""
    if last_w in _CLAUSE_VERB_ENDINGS:
        return True
    return False


def select_pilot_fragments(
    graph: dict[str, Any],
    *,
    n: int = 50,
    min_desc_words: int = 6,
    merge_map: dict[str, str] = DEFAULT_MERGE_MAP,
) -> list[dict[str, Any]]:
    """Deterministic evenly-spaced selection of `n` canonical fragment `f.*` nodes sorted by id."""
    frags = sorted(
        (
            node
            for node in (graph.get("nodes") or [])
            if isinstance(node, dict)
            and str(node.get("id") or "") not in merge_map
            and is_fragment_description(node, min_desc_words=min_desc_words)
        ),
        key=lambda x: str(x["id"]),
    )
    if n <= 0 or not frags:
        return []
    if len(frags) <= n:
        return frags
    idxs = [round(i * (len(frags) - 1) / (n - 1)) for i in range(n)]
    # Guarantee exact length `n` with unique indices if rounding ever collides
    seen: set[int] = set()
    chosen: list[dict[str, Any]] = []
    for idx in idxs:
        while idx in seen and idx + 1 < len(frags):
            idx += 1
        seen.add(idx)
        chosen.append(frags[idx])
    return chosen


def build_context(graph: dict[str, Any]) -> dict[str, dict[str, list[str]]]:
    """Build parent labels and up to 6 sibling labels per node from graph edges only."""
    nodes_by_id = {str(n["id"]): n for n in (graph.get("nodes") or []) if isinstance(n, dict) and n.get("id")}
    parents_of: dict[str, list[str]] = defaultdict(list)
    children_of: dict[str, list[str]] = defaultdict(list)
    for e in graph.get("edges") or []:
        if e.get("rel") != "upstream":
            continue
        src = str(e.get("source") or "")
        dst = str(e.get("target") or "")
        if src in nodes_by_id and dst in nodes_by_id and src != dst:
            if dst not in parents_of[src]:
                parents_of[src].append(dst)
            if src not in children_of[dst]:
                children_of[dst].append(src)

    ctx: dict[str, dict[str, list[str]]] = {}
    for nid in nodes_by_id:
        pids = parents_of.get(nid, [])
        p_labels = list(dict.fromkeys(str(nodes_by_id[p].get("label") or p).strip() for p in pids))[:4]
        sib_ids: list[str] = []
        for p in pids:
            for c in sorted(children_of.get(p, [])):
                if c != nid and c not in sib_ids:
                    sib_ids.append(c)
                if len(sib_ids) >= 6:
                    break
            if len(sib_ids) >= 6:
                break
        s_labels = [str(nodes_by_id[s].get("label") or s).strip() for s in sib_ids]
        ctx[nid] = {"parents": p_labels, "siblings": s_labels}
    return ctx


def validate_definition(
    definition: str,
    *,
    label: str,
    drop_aliases: list[str] | None = None,
    min_words: int = 7,
    max_words: int = 40,
) -> tuple[bool, list[str]]:
    """Validate that a domain description is a clean single-line plain-English definition."""
    reasons: list[str] = []
    d = str(definition or "").strip()
    if not d:
        return False, ["empty"]
    if "\n" in d or "\r" in d:
        reasons.append("multiline")
    words = d.split()
    if len(words) < min_words:
        reasons.append(f"too_short({len(words)})")
    if len(words) > max_words:
        reasons.append(f"too_long({len(words)})")
    low = d.lower()
    for bp in _BOILERPLATE_PHRASES:
        if bp in low:
            reasons.append(f"boilerplate({bp})")
    if low.rstrip(".") == label.strip().lower().rstrip("."):
        reasons.append("equals_label")
    for frag in drop_aliases or []:
        f = frag.strip().lower()
        if f and len(f) >= 4 and f in low:
            reasons.append(f"dropped_fragment({frag})")
    return (not reasons), reasons


def _extract_json_object(raw: str) -> dict[str, Any] | None:
    text = _THINK_RX.sub("", raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S).strip()
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else None
    except Exception:
        pass
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        obj = json.loads(m.group(0))
        return obj if isinstance(obj, dict) else None
    except Exception:
        return None


_SYSTEM_PROMPT = (
    "You write concise, plain-English dictionary definitions for life and work domains in a taxonomy. "
    "Use everyday words people actually use when describing their lives, studies, jobs, or experiences. "
    "Return strictly valid JSON with keys: definition (string), drop_aliases (array of strings), confidence (number 0.0-1.0).\n"
    "Rules:\n"
    "- `definition`: exactly ONE plain sentence (10-28 words) defining what the domain is and what a person does in it.\n"
    "- Do NOT use filler templates like 'is an activity, practice, or domain under ...' or 'Also known as: ...'.\n"
    "- Do NOT include stray parenthetical fragments, unrelated city names, timeframes, or raw transcript snippets.\n"
    "- `drop_aliases`: list any entries from `existing_aliases` (or `old_description` if it appears in aliases) that are NOT true synonyms "
    "of the domain—for example stray places ('santo domingo'), timeframes ('last decade'), unrelated nouns ('academic pressure'), "
    "or broken clause fragments ('laboratory report confirming'). Keep genuine synonyms.\n"
    "- `confidence`: 0.0-1.0 reflecting how clear and unambiguous the domain label and context are."
)


def _format_user_prompt(node: dict[str, Any], ctx: dict[str, list[str]], retry_reason: str | None = None) -> str:
    label = str(node.get("label") or node["id"]).strip()
    old_desc = str(node.get("description") or "").strip()
    aliases = list(dict.fromkeys(_alias_text(a) for a in (node.get("aliases") or []) if _alias_text(a)))
    payload = {
        "id": node["id"],
        "label": label,
        "parents": ctx.get("parents") or [],
        "siblings": ctx.get("siblings") or [],
        "old_description": old_desc,
        "existing_aliases": aliases,
    }
    msg = "Define this domain from its label, parents, siblings, and aliases:\n" + json.dumps(payload, ensure_ascii=False)
    if retry_reason:
        msg += f"\n\nYour previous draft failed validation ({retry_reason}). Write one clean 10-28 word definitional sentence with no boilerplate or stray fragments."
    return msg


def _apply_mlx_prompt(model: Any, tokenizer: Any, system: str, user: str, max_tokens: int = 220) -> str:
    from mlx_lm import generate

    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
    if hasattr(tokenizer, "apply_chat_template"):
        try:
            prompt = tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
                enable_thinking=False,
            )
        except TypeError:
            prompt = tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True,
            )
    else:
        prompt = f"{system}\n\n{user}\n"
    return generate(model, tokenizer, prompt=prompt, max_tokens=max_tokens, verbose=False)


def generate_definitions_mlx(
    nodes: list[dict[str, Any]],
    context: dict[str, dict[str, list[str]]],
    *,
    model_id: str = DEFAULT_MODEL,
    out_path: Path,
    resume: bool = True,
) -> list[dict[str, Any]]:
    """Generate definitional descriptions for `nodes` using local MLX model; resumable JSONL with 60s heartbeats."""
    from mlx_lm import load

    done_by_id: dict[str, dict[str, Any]] = {}
    if resume and out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("id") and row.get("valid"):
                done_by_id[str(row["id"])] = row

    pending = [n for n in nodes if str(n["id"]) not in done_by_id]
    if not pending:
        return [done_by_id[str(n["id"])] for n in nodes if str(n["id"]) in done_by_id]

    t0 = time.time()
    print(f"[LOAD] Loading {model_id} for {len(pending)} domain definitions ({len(done_by_id)} cached)...", flush=True)
    model, tokenizer = load(model_id)
    print(f"[LOAD] Ready in {time.time() - t0:.1f}s", flush=True)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    t_gen = time.time()
    t_hb = t_gen
    results: list[dict[str, Any]] = list(done_by_id.values())

    mode = "a" if (resume and out_path.exists() and done_by_id) else "w"
    with out_path.open(mode, encoding="utf-8") as fh:
        for idx, node in enumerate(pending, 1):
            nid = str(node["id"])
            label = str(node.get("label") or nid).strip()
            old_desc = str(node.get("description") or "").strip()
            aliases = list(dict.fromkeys(_alias_text(a) for a in (node.get("aliases") or []) if _alias_text(a)))
            ctx = context.get(nid) or {"parents": [], "siblings": []}

            auto_drops = [a for a in aliases if is_likely_stray_fragment(a, label)]
            if old_desc and is_likely_stray_fragment(old_desc, label):
                if old_desc not in auto_drops:
                    auto_drops.append(old_desc)

            retry_reason: str | None = None
            best_def = ""
            best_drops: list[str] = list(auto_drops)
            best_conf = 0.0
            valid = False
            reasons: list[str] = []

            for _attempt in range(2):
                raw = _apply_mlx_prompt(model, tokenizer, _SYSTEM_PROMPT, _format_user_prompt(node, ctx, retry_reason))
                parsed = _extract_json_object(raw)
                if not parsed:
                    retry_reason = "invalid_json"
                    reasons = ["invalid_json"]
                    continue
                cand_def = re.sub(r"\s+", " ", str(parsed.get("definition") or "")).strip()
                llm_drops = [str(x).strip() for x in (parsed.get("drop_aliases") or []) if str(x).strip()]
                merged_drops = list(dict.fromkeys(auto_drops + llm_drops))
                # Only keep drop_aliases that actually appear in existing aliases (case-insensitive)
                alias_low_map = {a.lower(): a for a in aliases}
                drop_for_check = merged_drops
                clean_drops = [alias_low_map[d.lower()] for d in merged_drops if d.lower() in alias_low_map]
                try:
                    conf = max(0.0, min(1.0, float(parsed.get("confidence", 0.75))))
                except Exception:
                    conf = 0.75
                ok, reasons = validate_definition(cand_def, label=label, drop_aliases=drop_for_check)
                best_def = cand_def
                best_drops = clean_drops
                best_conf = round(conf, 3)
                if ok:
                    valid = True
                    break
                retry_reason = ", ".join(reasons)

            drop_low = {d.lower() for d in best_drops}
            clean_aliases = [a for a in aliases if a.lower() not in drop_low]
            rec = {
                "id": nid,
                "label": label,
                "parents": ctx.get("parents") or [],
                "siblings": ctx.get("siblings") or [],
                "old_description": old_desc,
                "definition": best_def,
                "old_aliases": aliases,
                "drop_aliases": best_drops,
                "clean_aliases": clean_aliases,
                "confidence": best_conf,
                "valid": valid,
                "validation_issues": [] if valid else reasons,
                "model": model_id,
            }
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            done_by_id[nid] = rec
            results.append(rec)

            now = time.time()
            if (now - t_hb) >= 60.0 or idx == len(pending):
                elapsed = now - t_gen
                rate = idx / max(elapsed, 1e-6)
                eta = (len(pending) - idx) / max(rate, 1e-6)
                print(
                    f"[PROGRESS] definitions: {idx}/{len(pending)} ({100.0 * idx / len(pending):.1f}%) "
                    f"elapsed={elapsed:.0f}s eta={eta:.0f}s valid={sum(1 for r in results if r.get('valid'))}/{len(results)}",
                    flush=True,
                )
                t_hb = now

    return [done_by_id[str(n["id"])] for n in nodes if str(n["id"]) in done_by_id]


def load_overrides_jsonl(path: Path) -> dict[str, dict[str, Any]]:
    """Load validated definition overrides keyed by domain id."""
    overrides: dict[str, dict[str, Any]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        nid = str(row.get("id") or "").strip()
        if not nid:
            continue
        if row.get("valid", True) and row.get("definition"):
            overrides[nid] = {
                "definition": str(row["definition"]).strip(),
                "drop_aliases": list(row.get("drop_aliases") or []),
                "confidence": row.get("confidence"),
            }
    return overrides


def hygienize_graph(
    graph: dict[str, Any],
    *,
    merge_map: dict[str, str] = DEFAULT_MERGE_MAP,
    overrides: dict[str, dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], dict[str, str], dict[str, int]]:
    """Merge duplicate nodes as aliases, redirect edges, and apply definitional overrides (no boilerplate)."""
    raw_nodes = graph.get("nodes") or []
    raw_edges = graph.get("edges") or []
    present_ids = {str(n["id"]) for n in raw_nodes if isinstance(n, dict) and n.get("id")}

    active_map: dict[str, str] = {
        old: new for old, new in merge_map.items() if old in present_ids and new in present_ids and old != new
    }

    by_id: dict[str, dict[str, Any]] = {}
    for n in raw_nodes:
        nid = str(n["id"])
        if nid in active_map:
            continue
        by_id[nid] = {
            **n,
            "aliases": list(n.get("aliases") or []),
            "description": str(n.get("description") or "").strip(),
        }

    # Fold merged nodes' labels, aliases, and richer descriptions into canonical targets.
    for n in raw_nodes:
        old_id = str(n["id"])
        if old_id not in active_map:
            continue
        tgt = by_id[active_map[old_id]]
        existing_lower = {_alias_text(a).lower() for a in tgt["aliases"] if _alias_text(a)}
        existing_lower.add(str(tgt.get("label") or "").strip().lower())
        cand_aliases = [str(n.get("label") or "").strip()] + [_alias_text(a) for a in (n.get("aliases") or [])]
        for al in cand_aliases:
            if al and al.lower() not in existing_lower:
                tgt["aliases"].append(al)
                existing_lower.add(al.lower())
        old_desc = str(n.get("description") or "").strip()
        if len(old_desc) > len(tgt["description"]):
            tgt["description"] = old_desc

    # Redirect, deduplicate, and remove self-loops from edges.
    seen_edges: set[tuple[str, str, str]] = set()
    clean_edges: list[dict[str, Any]] = []
    for e in raw_edges:
        src = active_map.get(str(e.get("source") or ""), str(e.get("source") or ""))
        dst = active_map.get(str(e.get("target") or ""), str(e.get("target") or ""))
        rel = str(e.get("rel") or "upstream")
        if not src or not dst or src == dst:
            continue
        key = (src, dst, rel)
        if key in seen_edges:
            continue
        seen_edges.add(key)
        clean_edges.append({**e, "source": src, "target": dst, "rel": rel})

    # Apply explicit LLM-authored definitional overrides and scrub stray fragment aliases.
    defs_applied = 0
    aliases_dropped = 0
    for nid, ov in (overrides or {}).items():
        canon = active_map.get(nid, nid)
        if canon not in by_id:
            continue
        node = by_id[canon]
        new_def = str(ov.get("definition") or "").strip()
        if new_def:
            node["description"] = new_def
            defs_applied += 1
        drop_low = {str(d).strip().lower() for d in (ov.get("drop_aliases") or []) if str(d).strip()}
        if drop_low:
            kept = []
            for a in node["aliases"]:
                if _alias_text(a).lower() in drop_low:
                    aliases_dropped += 1
                else:
                    kept.append(a)
            node["aliases"] = kept

    clean_nodes = [by_id[k] for k in sorted(by_id)]
    clean_graph = {
        **graph,
        "nodes": clean_nodes,
        "edges": clean_edges,
    }
    stats = {
        "nodes_before": len(raw_nodes),
        "nodes_after": len(clean_nodes),
        "merged_nodes": len(active_map),
        "edges_before": len(raw_edges),
        "edges_after": len(clean_edges),
        "definitions_applied": defs_applied,
        "aliases_dropped": aliases_dropped,
    }
    return clean_graph, active_map, stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--graph", type=Path, default=DEFAULT_GRAPH_PATH)
    ap.add_argument("--out-graph", type=Path, default=DEFAULT_OUT_GRAPH)
    ap.add_argument("--out-map", type=Path, default=DEFAULT_OUT_MAP)
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--pilot-50", action="store_true", help="Generate 50 definitional descriptions chosen evenly across sorted fragments")
    ap.add_argument("--out-pilot", type=Path, default=DEFAULT_OUT_PILOT)
    ap.add_argument("--overrides", type=Path, default=None, help="JSONL file of validated definition overrides to apply")
    ap.add_argument("--no-resume", action="store_true")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args(argv)

    graph = json.loads(args.graph.read_text(encoding="utf-8"))

    if args.pilot_50:
        frags = select_pilot_fragments(graph, n=50)
        ctx = build_context(graph)
        rows = generate_definitions_mlx(
            frags,
            ctx,
            model_id=args.model,
            out_path=args.out_pilot,
            resume=not args.no_resume,
        )
        valid_n = sum(1 for r in rows if r.get("valid"))
        dropped_n = sum(len(r.get("drop_aliases") or []) for r in rows)
        print(json.dumps({
            "pilot_out": str(args.out_pilot),
            "total": len(rows),
            "valid": valid_n,
            "invalid": len(rows) - valid_n,
            "aliases_dropped": dropped_n,
        }, indent=2))
        return 0

    overrides = load_overrides_jsonl(args.overrides) if (args.overrides and args.overrides.exists()) else None
    clean, id_map, stats = hygienize_graph(graph, overrides=overrides)
    print(json.dumps({"stats": stats, "id_map": id_map}, indent=2, sort_keys=True))
    if args.apply:
        args.out_graph.parent.mkdir(parents=True, exist_ok=True)
        args.out_graph.write_text(json.dumps(clean, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        args.out_map.write_text(json.dumps(id_map, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
