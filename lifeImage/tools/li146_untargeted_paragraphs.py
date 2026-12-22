#!/usr/bin/env python3
"""LI.146 Task 5: Fetch untargeted real-world paragraphs (cached, contact-masked, unlabelled).

Kept strictly separate from Task 4 (`domain_sources_sample10.jsonl`) and never touches
`paragraphs_test.jsonl`. Focuses on:
- `first_person` narratives
- `everyday_event` routines
- `setback` (losses, closures, injuries, failures)
- `unfulfilled_plan` (planned/tried/hoped/cancelled/postponed)

Sources (openly licensed, pure Python stdlib):
- Global Voices (`CC-BY 3.0`, WP-JSON API)
- Library of Congress Occupational Folklife Project (`Public Domain`, `fo=json`)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import fetch_li144_mundane_biographies as flm
from tools import li146_domain_sourcing as ds

DEFAULT_OUT_PATH = ROOT / "data/library/li146/untargeted_paragraphs.jsonl"
DEFAULT_GV_QUERIES: tuple[str, ...] = (
    "daily life",
    "cancelled",
    "postponed",
    "setback",
    "planned to",
    "my morning",
    "lost my job",
    "everyday",
)

_TAG_PATTERNS: dict[str, re.Pattern[str]] = {
    "first_person": re.compile(r"\b(I|I'm|I've|I'd|me|my|myself|we|our)\b"),
    "everyday_event": re.compile(
        r"\b(morning|evening|shift|bus|train|grocery|groceries|cook|cooking|dinner|breakfast|"
        r"market|errands|commute|walk|laundry|rent|shop|bakery|clinic|school|homework|family|kids)\b",
        re.I,
    ),
    "setback": re.compile(
        r"\b(lost|closed|closure|injured|injury|failed|failure|bankrupt|fired|laid off|"
        r"setback|damaged|flood|storm|illness|hospitalized|rejected|forced to)\b",
        re.I,
    ),
    "unfulfilled_plan": re.compile(
        r"\b(planned to|hoped to|intended to|wanted to|supposed to|cancelled|canceled|"
        r"postponed|delayed|never happened|called off|abandoned|unable to)\b",
        re.I,
    ),
}


def tag_paragraph(text: str) -> list[str]:
    tags: list[str] = []
    for name, rx in _TAG_PATTERNS.items():
        if rx.search(text or ""):
            tags.append(name)
    return tags or ["general"]


def _doc_id(source: str, url: str, text: str) -> str:
    h = hashlib.sha256(f"{source}|{url}|{text[:120]}".encode("utf-8")).hexdigest()[:12]
    return f"untgt.{source}.{h}"


def fetch_untargeted_paragraphs(
    *,
    gv_queries: tuple[str, ...] = DEFAULT_GV_QUERIES,
    target_gv: int = 32,
    target_loc: int = 16,
    opener: Any = None,
    delay_s: float = 0.6,
    sleep_fn: Any = time.sleep,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen_texts: set[str] = set()

    def _add(source: str, licence: str, url: str, raw_text: str, query_tag: str) -> bool:
        clean = re.sub(r"\s+", " ", (raw_text or "")).strip()
        if len(clean) < 120 or len(clean) > 1000:
            return False
        masked, n_mask = ds.mask_contact_details(clean)
        key = masked.lower()[:160]
        if key in seen_texts:
            return False
        seen_texts.add(key)
        rows.append({
            "id": _doc_id(source, url, masked),
            "source": source,
            "licence": licence,
            "url": url,
            "query": query_tag,
            "text": masked,
            "tags": tag_paragraph(masked),
            "masked_count": n_mask,
            "unlabelled": True,
        })
        return True

    # Source 1: Global Voices (CC-BY 3.0)
    gv_kept = 0
    for q in gv_queries:
        if gv_kept >= target_gv:
            break
        url = (
            "https://globalvoices.org/wp-json/wp/v2/posts"
            f"?search={quote(q)}&per_page=10&_fields=id,link,content"
        )
        try:
            raw = flm.http_get_bytes(url, opener=opener, sleep_fn=sleep_fn)
            posts = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            print(f"[WARN] gv {q!r}: {type(exc).__name__}: {exc}", flush=True)
            continue
        if not isinstance(posts, list):
            continue
        for post in posts:
            if gv_kept >= target_gv:
                break
            link = str(post.get("link") or "").strip()
            html_str = ((post.get("content") or {}).get("rendered")) or ""
            parser = flm._ArticleParagraphParser()
            parser.feed(html_str)
            # Prefer paragraphs matching first_person/setback/unfulfilled_plan/everyday_event.
            ranked_paras = sorted(
                (p for p in parser.paragraphs if 120 <= len(p) <= 950),
                key=lambda p: -len(tag_paragraph(p)),
            )
            for p in ranked_paras[:2]:
                if _add("global_voices", "CC-BY 3.0 (Global Voices)", link, p, q):
                    gv_kept += 1
                    break
        if delay_s > 0:
            sleep_fn(delay_s)

    # Source 2: LoC Occupational Folklife Project (Public Domain)
    if target_loc > 0:
        try:
            loc_docs = flm.fetch_loc_ofp(target_count=target_loc, max_pages=3, delay_s=delay_s, opener=opener, sleep_fn=sleep_fn)
        except Exception as exc:
            print(f"[WARN] loc_ofp: {type(exc).__name__}: {exc}", flush=True)
            loc_docs = []
        loc_kept = 0
        for doc in loc_docs:
            if loc_kept >= target_loc:
                break
            link = str(doc.get("url") or "")
            paras = [str(p.get("text") or "") for p in (doc.get("paragraphs") or [])]
            paras.sort(key=lambda p: -len(tag_paragraph(p)))
            for p in paras:
                if _add("loc_ofp", "Public Domain / Library of Congress", link, p, "oral_history"):
                    loc_kept += 1
                    break

    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT_PATH)
    ap.add_argument("--target-gv", type=int, default=32)
    ap.add_argument("--target-loc", type=int, default=16)
    ap.add_argument("--delay-s", type=float, default=0.6)
    args = ap.parse_args(argv)

    rows = fetch_untargeted_paragraphs(target_gv=args.target_gv, target_loc=args.target_loc, delay_s=args.delay_s)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")

    by_source = dict(Counter(r["source"] for r in rows))
    by_tag = dict(Counter(t for r in rows for t in r["tags"]))
    print(json.dumps({
        "total_paragraphs": len(rows),
        "by_source": by_source,
        "by_tag": by_tag,
        "total_masked": sum(r["masked_count"] for r in rows),
        "out_path": str(args.out),
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
