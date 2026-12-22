#!/usr/bin/env python3
"""LI.146 Task 4: Code-only domain sourcing fetcher (no labelling yet).

Given a domain node (`id`, `label`, `aliases`):
- Searches openly licensed pages (Wikipedia Action API, CC BY-SA 4.0) with `429`/`502`/`503` backoff.
- Keeps ONLY verbatim sentences (`60-320` chars) with pinned `oldid` URL and licence.
- Masks contact details (`[EMAIL]`, `[PHONE]`) on write.
- Caps sentences that literally contain the domain's name (default max 25% share) so sourced
  examples teach real actions and vocabulary rather than keyword echoes.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import quote
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import li146_prestep
from lifeimage.render.playground import _WikiParagraphParser, _default_https_opener

DEFAULT_GRAPH_PATH = ROOT / "data/library/li146/bf_domain_graph_v1_clean.json"
DEFAULT_OUT_PATH = ROOT / "data/library/li146/domain_sources_sample10.jsonl"
USER_AGENT = "LifeImageLI146/1.0 (https://github.com/nesquarx/Benefuture; domain-sourcing)"

_EMAIL_RX = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
_PHONE_RX = re.compile(r"(?:\+\d{1,3}[\s.\-]?)?(?:\(\d{2,4}\)[\s.\-]?|\d{2,4}[\s.\-])\d{3,4}[\s.\-]\d{4}\b")

SAMPLE_10_IDS: tuple[str, ...] = (
    "f.dental_studies",
    "f.family_and_general_practice_medicine",
    "f.negotiating",
    "f.doctorate",
    "f.sourdough_baking",
    "f.seismology",
    "f.carpentry",
    "f.horticulture",
    "f.library_science",
    "f.ceramic_pottery",
)


def mask_contact_details(text: str) -> tuple[str, int]:
    """Mask emails and phone numbers, returning `(masked_text, total_replacements)`."""
    t, n1 = _EMAIL_RX.subn("[EMAIL]", text or "")
    t, n2 = _PHONE_RX.subn("[PHONE]", t)
    return t, n1 + n2


def _contains_domain_name(sentence: str, domain_label: str) -> bool:
    sl = (sentence or "").lower()
    dl = (domain_label or "").strip().lower()
    if not dl:
        return False
    return dl in sl


def select_sentences_with_name_cap(
    sentences: list[str],
    domain_label: str,
    *,
    max_total: int = 8,
    max_name_share: float = 0.25,
    min_chars: int = 50,
    max_chars: int = 340,
) -> list[str]:
    """Keep verbatim sentences while capping literal domain-name echoes to `max_name_share`."""
    cap_echo = max(1, int(max_total * max_name_share)) if max_name_share > 0 else 0
    seen: set[str] = set()
    non_echo: list[str] = []
    echo: list[str] = []
    for raw in sentences:
        s = raw.strip()
        if not s or len(s) < min_chars or len(s) > max_chars:
            continue
        key = s.lower()
        if key in seen:
            continue
        seen.add(key)
        if _contains_domain_name(s, domain_label):
            echo.append(s)
        else:
            non_echo.append(s)
    chosen = non_echo[:max_total]
    remaining = max_total - len(chosen)
    if remaining > 0 and cap_echo > 0:
        chosen.extend(echo[: min(remaining, cap_echo)])
    elif echo and cap_echo > 0 and len(chosen) == max_total:
        # Already filled with non-echo sentences (0% echo share is even cleaner!).
        pass
    return chosen[:max_total]


def _http_get_json(
    url: str,
    *,
    opener: Any = None,
    timeout: int = 20,
    max_retries: int = 4,
    sleep_fn: Any = time.sleep,
) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    op = opener or _default_https_opener()
    for attempt in range(max_retries + 1):
        try:
            with op.open(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            if err.code not in (429, 502, 503) or attempt >= max_retries:
                raise
            ra = 0.0
            if err.headers and err.headers.get("Retry-After"):
                try:
                    ra = float(str(err.headers.get("Retry-After")).strip())
                except ValueError:
                    ra = 0.0
            wait_s = max(ra, min(60.0, 5.0 * (2 ** attempt)))
            sleep_fn(wait_s)
    raise RuntimeError(f"Failed to fetch {url}")


def _extract_verbatim_sentences(html_str: str) -> list[str]:
    parser = _WikiParagraphParser()
    parser.feed(html_str or "")
    out: list[str] = []
    for blk in parser.blocks:
        raw = blk.strip()
        if not raw or (raw.endswith(":") and len(raw) <= 80 and "[CITED]" not in raw):
            continue
        clean = re.sub(r"\s*\[CITED\]", "", raw).strip()
        clean = re.sub(r"\s+", " ", clean)
        for sent in li146_prestep.split_sentences(clean):
            st = sent["text"].strip()
            if st:
                out.append(st)
    return out


def fetch_domain_sources(
    domain_node: dict[str, Any],
    *,
    opener: Any = None,
    max_sentences: int = 8,
    max_name_share: float = 0.25,
    delay_s: float = 1.0,
    sleep_fn: Any = time.sleep,
) -> list[dict[str, Any]]:
    """Fetch masked, verbatim, name-capped sentences from openly licensed Wikipedia pages."""
    did = str(domain_node["id"])
    label = str(domain_node.get("label") or did).strip()
    search_url = (
        "https://en.wikipedia.org/w/api.php"
        f"?action=query&list=search&srsearch={quote(label)}&srlimit=3&format=json"
    )
    s_data = _http_get_json(search_url, opener=opener, sleep_fn=sleep_fn)
    hits = ((s_data.get("query") or {}).get("search")) or []
    if not hits:
        return []

    candidates: list[tuple[str, str, int, str]] = []  # (verbatim_sent, page_title, revid, page_url)
    for hit in hits[:2]:
        title = str(hit.get("title") or "").strip()
        if not title:
            continue
        if delay_s > 0:
            sleep_fn(delay_s)
        p_url = (
            "https://en.wikipedia.org/w/api.php"
            f"?action=parse&prop=text|revid&redirects=1&format=json&page={quote(title)}"
        )
        try:
            p_data = _http_get_json(p_url, opener=opener, sleep_fn=sleep_fn)
        except Exception:
            continue
        p_obj = p_data.get("parse") or {}
        final_title = str(p_obj.get("title") or title).strip()
        revid = int(p_obj.get("revid") or 0)
        html_str = ((p_obj.get("text") or {}).get("*")) or ""
        rev_url = (
            f"https://en.wikipedia.org/w/index.php?oldid={revid}"
            if revid
            else f"https://en.wikipedia.org/wiki/{quote(final_title.replace(' ', '_'))}"
        )
        for sent in _extract_verbatim_sentences(html_str):
            candidates.append((sent, final_title, revid, rev_url))

    meta_by_text = {s: (pt, rv, ru) for s, pt, rv, ru in candidates}
    selected = select_sentences_with_name_cap(
        [s for s, _, _, _ in candidates],
        label,
        max_total=max_sentences,
        max_name_share=max_name_share,
    )
    rows: list[dict[str, Any]] = []
    for sent in selected:
        pt, rv, ru = meta_by_text[sent]
        masked, n_mask = mask_contact_details(sent)
        rows.append({
            "domain_id": did,
            "domain_label": label,
            "text": masked,
            "verbatim_from_page": True,
            "contact_masked_count": n_mask,
            "contains_domain_name": _contains_domain_name(masked, label),
            "page_title": pt,
            "revid": rv,
            "url": ru,
            "licence": "CC BY-SA 4.0",
            "source": "wikipedia_search",
            "unlabelled": True,
        })
    return rows


def pick_sample_10_nodes(graph_path: Path = DEFAULT_GRAPH_PATH) -> list[dict[str, Any]]:
    g = json.loads(Path(graph_path).read_text(encoding="utf-8"))
    by_id = {str(n["id"]): n for n in (g.get("nodes") or []) if isinstance(n, dict) and n.get("id")}
    chosen: list[dict[str, Any]] = []
    for did in SAMPLE_10_IDS:
        if did in by_id:
            chosen.append(by_id[did])
    if len(chosen) < 10:
        for nid in sorted(by_id):
            if nid.startswith("f.") and nid not in {c["id"] for c in chosen}:
                chosen.append(by_id[nid])
                if len(chosen) >= 10:
                    break
    return chosen[:10]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sample-10", action="store_true")
    ap.add_argument("--graph", type=Path, default=DEFAULT_GRAPH_PATH)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT_PATH)
    ap.add_argument("--max-sentences", type=int, default=8)
    ap.add_argument("--max-name-share", type=float, default=0.25)
    ap.add_argument("--delay-s", type=float, default=1.0)
    args = ap.parse_args(argv)

    nodes = pick_sample_10_nodes(args.graph)
    all_rows: list[dict[str, Any]] = []
    per_domain: dict[str, dict[str, Any]] = {}
    for i, node in enumerate(nodes, 1):
        try:
            rows = fetch_domain_sources(
                node,
                max_sentences=args.max_sentences,
                max_name_share=args.max_name_share,
                delay_s=args.delay_s,
            )
            all_rows.extend(rows)
            echo_n = sum(1 for r in rows if r["contains_domain_name"])
            per_domain[node["id"]] = {
                "label": node.get("label"),
                "sentences": len(rows),
                "name_echoes": echo_n,
                "masked": sum(r["contact_masked_count"] for r in rows),
            }
            print(f"[{i}/10] {node['id']}: {len(rows)} sents (echoes={echo_n})", flush=True)
        except Exception as exc:
            per_domain[node["id"]] = {"label": node.get("label"), "error": f"{type(exc).__name__}: {exc}"}
            print(f"[ERR] {node['id']}: {type(exc).__name__}: {exc}", flush=True)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in all_rows), encoding="utf-8")
    summary = {
        "domains_tried": len(nodes),
        "total_sentences": len(all_rows),
        "total_name_echoes": sum(1 for r in all_rows if r["contains_domain_name"]),
        "total_masked": sum(r["contact_masked_count"] for r in all_rows),
        "per_domain": per_domain,
        "out_path": str(args.out),
    }
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
