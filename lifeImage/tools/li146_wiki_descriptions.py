#!/usr/bin/env python3
"""Batched polite Wikipedia Action API runner & confirm-or-escalate LLM refiner for domain descriptions.

- `--all-domains`: batch-queries ALL `f.*` and `c.*` domains (40 titles/request, ~25s total).
- `--max-words N`: restricts to `f.*` nodes whose description has `<= N` words.
- `--refine-llm`: uses local `mlx-community/Qwen3-4B-4bit` to:
  1. confirm borderline Wikipedia hits (`confidence < 0.95`), and
  2. escalate misses (or rejected hits) to diagnose `miss_reason` (e.g. `too_fine_compound`,
     `constituent_activity_skill`) and author a clean plain-English definition plus any
     `related_cross_cutting_skill` (e.g. hiring -> conducting interviews).
"""
from __future__ import annotations

import argparse
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from tools import li146_graph_hygiene as gh

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_GRAPH = ROOT / "data/library/local_loop/bf_domain_graph_v1.json"
DEFAULT_OUT = ROOT / "data/library/li146/domain_wiki_descriptions.jsonl"
DEFAULT_REFINED_OUT = ROOT / "data/library/li146/domain_wiki_refined.jsonl"
_USER_AGENT = "BenefutureLifeImage/1.0 (domain-wiki-descriptions; open-research)"

_IPA_PAREN_RX = re.compile(r"\s*\((?:/[^)]+/|pronunciation[^)]*|listen[^)]*|from\s+[^)]{1,60}|lit\.[^)]{1,60}|[A-Za-zÀ-ÿ\s,;-]*IPA[^)]*)\)", re.I)
_SENT_SPLIT_RX = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")
_MEDIA_HOMONYM_RX = re.compile(
    r"\bis\s+(?:a|an)\s+(?:\d{4}\s+)?(?:[a-z]+\s+){0,2}(?:film|movie|song|single|album|ep|band|television series|tv series|novel|video game|fictional character|disambiguation)\b",
    re.I,
)
_ARTS_PARENT_RX = re.compile(r"\b(art|arts|music|film|cinema|media|literature|theatre|theater|game|gaming|entertainment|writing|fiction)\b", re.I)
_WORD_RX = re.compile(r"[a-z0-9]+")
_STOP = frozenset({"a", "an", "and", "or", "of", "the", "in", "on", "at", "to", "for", "with", "by", "from", "as", "is", "are"})

MISS_REASONS = (
    "too_fine_compound",
    "constituent_activity_skill",
    "non_field_or_survey_bucket",
    "obscure_or_jargon",
    "other",
)


def _tokens(text: str) -> set[str]:
    return {w for w in _WORD_RX.findall(text.lower()) if len(w) > 1 and w not in _STOP}


_WIKI_RESIDUE_RX = re.compile(r"\s*\(\s*[;,:\s]*\)|\s*/[ˈˌ][^/]*/|\s*\(listen\)", re.I)
_JOURNAL_EXTRACT_RX = re.compile(r"\b(?:peer-reviewed|scientific journal|academic journal)\b", re.I)


def clean_wiki_first_sentence(extract: str, *, max_chars: int = 260) -> str:
    """Clean a Wikipedia extract into 1-2 crisp plain-English definitional sentences."""
    s = re.sub(r"\s+", " ", str(extract or "")).strip()
    if not s:
        return ""
    s = _IPA_PAREN_RX.sub("", s)
    s = _WIKI_RESIDUE_RX.sub("", s)
    # Remove any leftover empty/whitespace parentheses created by stripping pronunciation.
    s = re.sub(r"\s*\(\s*[;,:\s]*\)", "", s)
    s = re.sub(r"\s+([,.;:])", r"\1", s)
    s = re.sub(r"\s+", " ", s).strip()
    parts = _SENT_SPLIT_RX.split(s)
    out = parts[0].strip() if parts else s
    if len(out.split()) < 7 and len(parts) > 1:
        cand = f"{out} {parts[1].strip()}"
        if len(cand) <= max_chars:
            out = cand
    if len(out) > max_chars:
        cut = out[:max_chars].rsplit(" ", 1)[0].rstrip(",;:")
        out = cut + "."
    elif out and not out.endswith((".", "!", "?")):
        out += "."
    return out


def score_wiki_match(
    label: str,
    wiki_title: str,
    wiki_extract: str,
    *,
    old_desc: str = "",
    parents: tuple[str, ...] | list[str] = (),
) -> tuple[bool, float, str]:
    """Validate that a Wikipedia article matches the domain label and isn't a media homonym."""
    lbl_low = re.sub(r"\s+", " ", str(label or "")).strip().lower()
    tit_low = re.sub(r"\s+", " ", str(wiki_title or "")).strip().lower()
    tit_clean = re.sub(r"\s*\([^)]+\)\s*$", "", tit_low).strip()
    ext_str = str(wiki_extract or "").strip()

    parent_str = " ".join(str(p) for p in parents)
    if _MEDIA_HOMONYM_RX.search(ext_str) and not _ARTS_PARENT_RX.search(parent_str):
        return False, 0.0, "media_homonym"
    if _JOURNAL_EXTRACT_RX.search(ext_str) and "journal" not in lbl_low:
        return False, 0.0, "journal_homonym"

    if tit_low == lbl_low or tit_clean == lbl_low:
        return True, 0.95, "exact_title"

    old_low = str(old_desc or "").strip().lower()
    if old_low and len(old_low.split()) <= 3 and (tit_low == old_low or tit_clean == old_low):
        return True, 0.88, "old_desc_exact"

    lt = _tokens(label)
    tt = _tokens(tit_clean)
    if not lt or not tt:
        return False, 0.0, "empty_tokens"
    overlap = len(lt & tt) / min(len(lt), len(tt))
    if overlap >= 0.80:
        return True, 0.85, "high_overlap"
    if overlap >= 0.55 and len(lt & tt) >= 2:
        return True, 0.78, "partial_overlap"
    return False, 0.0, f"low_overlap({overlap:.2f})"


def _http_get_json(url: str, *, timeout_s: float = 12.0) -> tuple[Any | None, int | None]:
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT, "Accept": "application/json"})
    for wait_s in (2.0, 4.0, 8.0):
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                return json.loads(resp.read().decode("utf-8", errors="replace")), 200
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                time.sleep(wait_s)
                continue
            return None, exc.code
        except Exception:
            return None, None
    return None, 429


def fetch_wiki_batch(titles: list[str], *, timeout_s: float = 12.0) -> dict[str, dict[str, str]]:
    """Fetch Wikipedia intro extracts for up to ~40 titles in a single Action API request."""
    clean_titles = [str(t or "").strip() for t in titles if str(t or "").strip()]
    if not clean_titles:
        return {}
    qs = urllib.parse.urlencode({
        "action": "query",
        "prop": "extracts|pageprops|info",
        "inprop": "url",
        "exintro": "1",
        "explaintext": "1",
        "exsentences": "2",
        "redirects": "1",
        "format": "json",
        "titles": "|".join(clean_titles),
    })
    data, _ = _http_get_json(f"https://en.wikipedia.org/w/api.php?{qs}", timeout_s=timeout_s)
    if not isinstance(data, dict):
        return {}
    q = data.get("query") or {}
    pages = q.get("pages") or {}
    by_final: dict[str, dict[str, str]] = {}
    for page in pages.values():
        if not isinstance(page, dict) or page.get("missing") is not None:
            continue
        pprops = page.get("pageprops") or {}
        if "disambiguation" in pprops:
            continue
        title = str(page.get("title") or "").strip()
        extract = str(page.get("extract") or "").strip()
        if not title or not extract:
            continue
        by_final[title] = {
            "title": title,
            "extract": extract,
            "url": str(page.get("fullurl") or f"https://en.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"),
        }

    # Invert normalizations & redirects so every requested input title resolves cleanly.
    rev_map: dict[str, list[str]] = {}
    for grp in (q.get("normalized") or []) + (q.get("redirects") or []):
        frm = str(grp.get("from") or "").strip()
        to = str(grp.get("to") or "").strip()
        if frm and to:
            rev_map.setdefault(to, []).append(frm)

    out: dict[str, dict[str, str]] = {}
    for final_title, info in by_final.items():
        out[final_title] = info
        stack = [final_title]
        seen = {final_title}
        while stack:
            cur = stack.pop()
            for prev in rev_map.get(cur, []):
                if prev not in seen:
                    seen.add(prev)
                    out[prev] = info
                    stack.append(prev)
    return out


def build_confirm_prompt(label: str, parents: tuple[str, ...] | list[str], wiki_title: str, wiki_extract: str) -> str:
    payload = {
        "domain_label": label,
        "parents": list(parents),
        "wiki_title": wiki_title,
        "wiki_extract": str(wiki_extract or "")[:360],
    }
    return (
        "Confirm whether this Wikipedia article accurately defines the life/work domain.\n"
        'Return strictly JSON: {"confirmed": true|false, "reason": "short phrase"}\n'
        + json.dumps(payload, ensure_ascii=False)
    )


def build_miss_escalation_prompt(label: str, parents: tuple[str, ...] | list[str], old_desc: str) -> str:
    payload = {
        "domain_label": label,
        "parents": list(parents),
        "old_description": old_desc,
    }
    return (
        "No matching Wikipedia article was found for this domain. Diagnose why and write ONE plain-English definition (10-28 words).\n"
        "Allowed `miss_reason` values: " + ", ".join(MISS_REASONS) + ".\n"
        "Note: constituent activities of a domain (e.g. 'conducting interviews' inside 'hiring/HR') may be separate cross-cutting skills; "
        "if so, name one in `related_cross_cutting_skill`.\n"
        'Return strictly JSON: {"miss_reason": "...", "definition": "...", "related_cross_cutting_skill": "... or null", "confidence": 0.0-1.0}\n'
        + json.dumps(payload, ensure_ascii=False)
    )


def _lookup_in_batch_map(query: str, batch_map: dict[str, dict[str, str]]) -> dict[str, str] | None:
    if query in batch_map:
        return batch_map[query]
    ql = query.lower()
    for k, v in batch_map.items():
        if k.lower() == ql:
            return v
    return None


def run_wiki_descriptions(
    *,
    graph_path: Path = DEFAULT_GRAPH,
    out_path: Path = DEFAULT_OUT,
    all_domains: bool = False,
    max_words: int = 3,
    batch_size: int = 40,
    delay_s: float = 0.25,
    limit: int | None = None,
) -> dict[str, Any]:
    raw_graph = json.loads(graph_path.read_text(encoding="utf-8"))
    existing_ov: dict[str, dict[str, Any]] = {}
    for ov_path in gh.DEFAULT_OVERRIDE_FILES:
        if ov_path != out_path and ov_path.exists():
            existing_ov.update(gh.load_overrides_jsonl(ov_path))
    clean_graph, _, _ = gh.hygienize_graph(raw_graph, overrides=existing_ov or None)
    ctx = gh.build_context(clean_graph)

    if all_domains:
        targets = sorted(
            (n for n in (clean_graph.get("nodes") or []) if str(n.get("id") or "").startswith(("f.", "c."))),
            key=lambda x: str(x["id"]),
        )
    else:
        targets = sorted(
            (
                n for n in (clean_graph.get("nodes") or [])
                if str(n.get("id") or "").startswith("f.")
                and len(str(n.get("description") or "").split()) <= max_words
            ),
            key=lambda x: str(x["id"]),
        )
    if limit is not None:
        targets = targets[:limit]

    t0 = time.time()
    # Pass 1: unique labels in batches of 40
    labels_u = list(dict.fromkeys(str(n.get("label") or n["id"]).strip() for n in targets))
    print(f"[WIKI] Targets={len(targets)} (all_domains={all_domains}) | Pass 1 unique labels={len(labels_u)}", flush=True)
    wiki_map: dict[str, dict[str, str]] = {}
    t_hb = t0
    for i in range(0, len(labels_u), batch_size):
        chunk = labels_u[i : i + batch_size]
        wiki_map.update(fetch_wiki_batch(chunk))
        done = min(len(labels_u), i + batch_size)
        if (time.time() - t_hb) >= 60.0 or done == len(labels_u):
            print(f"[PROGRESS] wiki pass 1: {done}/{len(labels_u)} ({100*done/len(labels_u):.1f}%) matched_titles={len(wiki_map)} elapsed={time.time()-t0:.0f}s", flush=True)
            t_hb = time.time()
        if delay_s > 0:
            time.sleep(delay_s)

    # Pass 2: for misses with a distinct 1-3 word old_description, batch-query those synonyms.
    pass2_queries: list[str] = []
    seen_p2: set[str] = set()
    for n in targets:
        lbl = str(n.get("label") or n["id"]).strip()
        od = str(n.get("description") or "").strip()
        if _lookup_in_batch_map(lbl, wiki_map) is None and od and od.lower() != lbl.lower() and 1 <= len(od.split()) <= 3:
            if od not in seen_p2:
                seen_p2.add(od)
                pass2_queries.append(od)
    if pass2_queries:
        print(f"[WIKI] Pass 2 synonym queries={len(pass2_queries)}", flush=True)
        for i in range(0, len(pass2_queries), batch_size):
            wiki_map.update(fetch_wiki_batch(pass2_queries[i : i + batch_size]))
            if delay_s > 0:
                time.sleep(delay_s)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    hits = 0
    misses = 0
    short_hits = 0
    short_total = 0
    with out_path.open("w", encoding="utf-8") as fh:
        for n in targets:
            nid = str(n["id"])
            label = str(n.get("label") or nid).strip()
            old_desc = str(n.get("description") or "").strip()
            level = str(n.get("level") or ("coarse" if nid.startswith("c.") else "fine"))
            parents = (ctx.get(nid) or {}).get("parents") or []
            is_short_f = nid.startswith("f.") and len(old_desc.split()) <= 3
            if is_short_f:
                short_total += 1

            hit_info = None
            for q in (label, old_desc if (old_desc and 1 <= len(old_desc.split()) <= 3) else ""):
                if not q:
                    continue
                cand = _lookup_in_batch_map(q, wiki_map)
                if not cand:
                    continue
                ok, conf, reason = score_wiki_match(label, cand["title"], cand["extract"], old_desc=old_desc, parents=parents)
                if not ok:
                    continue
                defn = clean_wiki_first_sentence(cand["extract"])
                if len(defn.split()) < 6:
                    continue
                hit_info = {
                    "definition": defn,
                    "wiki_title": cand["title"],
                    "wiki_url": cand["url"],
                    "confidence": round(conf, 3),
                    "match_reason": reason,
                    "status": "hit",
                    "source": "wikipedia",
                    "valid": True,
                }
                break

            if hit_info:
                rec = {"id": nid, "label": label, "level": level, "old_description": old_desc, **hit_info}
                hits += 1
                if is_short_f:
                    short_hits += 1
            else:
                rec = {
                    "id": nid,
                    "label": label,
                    "level": level,
                    "old_description": old_desc,
                    "definition": "",
                    "wiki_title": None,
                    "wiki_url": None,
                    "confidence": 0.0,
                    "match_reason": "no_match",
                    "status": "miss",
                    "source": "wikipedia",
                    "valid": False,
                }
                misses += 1
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    return {
        "out": str(out_path),
        "all_domains": all_domains,
        "total": len(targets),
        "hits": hits,
        "misses": misses,
        "hit_rate": round(hits / max(1, len(targets)), 3),
        "short_f_total": short_total,
        "short_f_hits": short_hits,
        "elapsed_s": round(time.time() - t0, 1),
    }


def run_llm_refine(
    *,
    wiki_path: Path = DEFAULT_OUT,
    graph_path: Path = DEFAULT_GRAPH,
    out_path: Path = DEFAULT_REFINED_OUT,
    model_id: str = gh.DEFAULT_MODEL,
    max_items: int | None = None,
) -> dict[str, Any]:
    """Confirm borderline Wikipedia hits & escalate short/missing domains with local MLX model."""
    from mlx_lm import load

    raw_graph = json.loads(graph_path.read_text(encoding="utf-8"))
    ctx = gh.build_context(raw_graph)
    wiki_rows = [json.loads(x) for x in wiki_path.read_text(encoding="utf-8").splitlines() if x.strip()]

    work: list[tuple[str, dict[str, Any]]] = []
    for r in wiki_rows:
        if r.get("status") == "hit" and float(r.get("confidence", 0.0)) < 0.95:
            work.append(("confirm", r))
        elif r.get("status") == "miss" and r.get("level") == "fine" and len(str(r.get("old_description") or "").split()) <= 5:
            work.append(("escalate", r))
    if max_items is not None:
        work = work[:max_items]

    if not work:
        return {"out": str(out_path), "processed": 0}

    t0 = time.time()
    print(f"[LOAD] Loading {model_id} for {len(work)} confirm/escalate items...", flush=True)
    model, tokenizer = load(model_id)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    t_hb = t0
    confirmed = rejected = escalated = 0

    with out_path.open("w", encoding="utf-8") as fh:
        for idx, (mode, r) in enumerate(work, 1):
            nid = str(r["id"])
            parents = (ctx.get(nid) or {}).get("parents") or []
            if mode == "confirm":
                raw = gh._apply_mlx_prompt(model, tokenizer, "Confirm Wikipedia domain match accuracy.", build_confirm_prompt(r["label"], parents, r["wiki_title"], r["definition"]), max_tokens=100)
                parsed = gh._extract_json_object(raw) or {}
                ok_c = bool(parsed.get("confirmed", False))
                rec = {**r, "llm_confirmed": ok_c, "llm_reason": str(parsed.get("reason") or ""), "valid": ok_c}
                if ok_c:
                    confirmed += 1
                else:
                    rejected += 1
            else:
                raw = gh._apply_mlx_prompt(model, tokenizer, "Diagnose missing domain definition and author one plain-English definition.", build_miss_escalation_prompt(r["label"], parents, r.get("old_description") or ""), max_tokens=200)
                parsed = gh._extract_json_object(raw) or {}
                mr = str(parsed.get("miss_reason") or "other")
                if mr not in MISS_REASONS:
                    mr = "other"
                defn = re.sub(r"\s+", " ", str(parsed.get("definition") or "")).strip()
                ok_d, issues = gh.validate_definition(defn, label=r["label"])
                rec = {
                    **r,
                    "miss_reason": mr,
                    "definition": defn,
                    "related_cross_cutting_skill": parsed.get("related_cross_cutting_skill"),
                    "confidence": round(float(parsed.get("confidence", 0.75) or 0.75), 3),
                    "valid": ok_d,
                    "validation_issues": [] if ok_d else issues,
                    "source": "llm_escalated",
                }
                escalated += 1
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fh.flush()
            if (time.time() - t_hb) >= 60.0 or idx == len(work):
                print(f"[PROGRESS] wiki-refine: {idx}/{len(work)} ({100*idx/len(work):.1f}%) confirmed={confirmed} rejected={rejected} escalated={escalated}", flush=True)
                t_hb = time.time()

    return {"out": str(out_path), "processed": len(work), "confirmed": confirmed, "rejected": rejected, "escalated": escalated}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--graph", type=Path, default=DEFAULT_GRAPH)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--all-domains", action="store_true", help="Query ALL f.* and c.* domains in batches of 40")
    ap.add_argument("--max-words", type=int, default=3)
    ap.add_argument("--batch-size", type=int, default=40)
    ap.add_argument("--delay", type=float, default=0.25)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--refine-llm", action="store_true", help="Run local LLM confirm-hit & escalate-miss stage")
    ap.add_argument("--refined-out", type=Path, default=DEFAULT_REFINED_OUT)
    ap.add_argument("--model", default=gh.DEFAULT_MODEL)
    ap.add_argument("--max-items", type=int, default=None)
    args = ap.parse_args(argv)

    if args.refine_llm:
        rep = run_llm_refine(
            wiki_path=args.out,
            graph_path=args.graph,
            out_path=args.refined_out,
            model_id=args.model,
            max_items=args.max_items,
        )
    else:
        rep = run_wiki_descriptions(
            graph_path=args.graph,
            out_path=args.out,
            all_domains=args.all_domains,
            max_words=args.max_words,
            batch_size=args.batch_size,
            delay_s=args.delay,
            limit=args.limit,
        )
    print(json.dumps(rep, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
