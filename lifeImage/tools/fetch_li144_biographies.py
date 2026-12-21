#!/usr/bin/env python3
"""Fetch and cache pinned-revision Wikipedia biographies for LI.144 extractor evaluation/training.

- Reads `data/library/li144/wikipedia_biographies.jsonl`
- If a row has no `revid` yet, fetches latest `action=parse&prop=text|revid&redirects=1`
  and pins both `pageid` and `revid` back into `wikipedia_biographies.jsonl`.
- If a row already has a `revid`, fetches that exact `oldid=<revid>` for reproducibility.
- Preserves inline `<sup class="reference">` citations as `has_citation: true` -> `tier: "attested"`
  (uncited paragraphs -> `tier: "claimed"`).
- Caches per-person paragraphs under `data/library/li144/wiki_cache/<slug>.json`.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import urllib.error
from urllib.parse import quote
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage.render.playground import _WikiParagraphParser, _default_https_opener

DEFAULT_LIST_PATH = ROOT / "data/library/li144/wikipedia_biographies.jsonl"
DEFAULT_CACHE_DIR = ROOT / "data/library/li144/wiki_cache"


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def slugify_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_") or "bio"


def parse_wiki_paragraphs(html_str: str, *, min_chars: int = 60) -> list[dict[str, Any]]:
    """Parse Wikipedia HTML into clean paragraph records preserving citation flags."""
    parser = _WikiParagraphParser()
    parser.feed(html_str or "")
    out: list[dict[str, Any]] = []
    current_section = "Lead"
    for blk in parser.blocks:
        raw = blk.strip()
        if not raw:
            continue
        if raw.endswith(":") and len(raw) <= 80 and "[CITED]" not in raw:
            current_section = raw[:-1].strip() or current_section
            continue
        has_cite = "[CITED]" in raw
        clean = re.sub(r"\s*\[CITED\]", "", raw).strip()
        clean = re.sub(r"\s+", " ", clean)
        if len(clean) < min_chars:
            continue
        out.append({
            "index": len(out),
            "section": current_section,
            "text": clean,
            "has_citation": has_cite,
            "tier": "attested" if has_cite else "claimed",
        })
    return out


def fetch_pinned_biography(
    entry: dict[str, Any],
    *,
    opener: Any = None,
    timeout: int = 25,
    max_retries: int = 6,
    base_backoff_s: float = 10.0,
    sleep_fn: Any = time.sleep,
) -> dict[str, Any]:
    """Fetch one Wikipedia biography (by pinned `revid` if set, else latest and pin it)."""
    lang = str(entry.get("lang") or "en")
    title = str(entry["title"]).strip()
    revid = entry.get("revid")
    if revid is not None:
        api_url = (
            f"https://{lang}.wikipedia.org/w/api.php"
            f"?action=parse&prop=text|revid&format=json&oldid={int(revid)}"
        )
    else:
        api_url = (
            f"https://{lang}.wikipedia.org/w/api.php"
            f"?action=parse&prop=text|revid&redirects=1&format=json&page={quote(title)}"
        )
    req = urllib.request.Request(
        api_url,
        headers={
            "User-Agent": "LifeImageLI144/1.0 (https://github.com/nesquarx/Benefuture; local-research-corpus)"
        },
    )
    op = opener or _default_https_opener()
    data: dict[str, Any] | None = None
    for attempt in range(max_retries + 1):
        try:
            with op.open(req, timeout=int(timeout)) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as err:
            if err.code not in (429, 502, 503) or attempt >= max_retries:
                raise
            retry_after_s = 0.0
            if err.headers:
                ra = err.headers.get("Retry-After")
                if ra:
                    try:
                        retry_after_s = float(str(ra).strip())
                    except ValueError:
                        retry_after_s = 0.0
            wait_s = max(retry_after_s, min(120.0, base_backoff_s * (2 ** attempt)))
            print(
                f"[RATE-LIMIT {err.code}] {title}: waiting {wait_s:.1f}s "
                f"(retry {attempt + 1}/{max_retries})...",
                flush=True,
            )
            sleep_fn(wait_s)
    if data is None:
        raise RuntimeError(f"Failed to fetch {title!r} after retries")
    if "error" in data:
        raise ValueError(f"Wikipedia API error for {title!r}: {data['error'].get('info', data['error'])}")
    parse_obj = data.get("parse") or {}
    final_title = str(parse_obj.get("title") or title).strip()
    final_pageid = int(parse_obj.get("pageid")) if parse_obj.get("pageid") is not None else entry.get("pageid")
    final_revid = int(parse_obj.get("revid")) if parse_obj.get("revid") is not None else revid
    html_str = ((parse_obj.get("text") or {}).get("*")) or ""
    paragraphs = parse_wiki_paragraphs(html_str)
    if not paragraphs:
        raise ValueError(f"No usable prose paragraphs extracted for {final_title!r}")
    return {
        "title": final_title,
        "slug": slugify_title(entry["title"]),
        "lang": lang,
        "pageid": final_pageid,
        "revid": final_revid,
        "url": f"https://{lang}.wikipedia.org/wiki/{quote(final_title.replace(' ', '_'))}",
        "revision_url": (
            f"https://{lang}.wikipedia.org/w/index.php?oldid={final_revid}"
            if final_revid is not None
            else f"https://{lang}.wikipedia.org/wiki/{quote(final_title.replace(' ', '_'))}"
        ),
        "sector": entry.get("sector"),
        "coarse_domain": entry.get("coarse_domain"),
        "angle_group": entry.get("angle_group"),
        "split": entry.get("split"),
        "fetched_at": _utc_now(),
        "paragraph_count": len(paragraphs),
        "cited_paragraph_count": sum(1 for p in paragraphs if p["has_citation"]),
        "paragraphs": paragraphs,
    }


def _write_jsonl_atomic(path: Path, rows: list[dict[str, Any]]) -> None:
    tmp = path.with_name(f"{path.name}.tmp.{os.getpid()}")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
    os.replace(tmp, path)


def fetch_all(
    *,
    list_path: Path = DEFAULT_LIST_PATH,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    opener: Any = None,
    limit: int = 0,
    delay_s: float = 1.2,
    force: bool = False,
) -> dict[str, Any]:
    list_path = Path(list_path)
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(l) for l in list_path.read_text(encoding="utf-8").splitlines() if l.strip()]

    fetched = 0
    cached = 0
    errors: list[dict[str, str]] = []
    attempted = 0
    for row in rows:
        slug = slugify_title(row["title"])
        cache_p = cache_dir / f"{slug}.json"
        if cache_p.exists() and not force and row.get("revid") is not None:
            cached += 1
            continue
        if limit > 0 and attempted >= limit:
            continue
        attempted += 1
        try:
            doc = fetch_pinned_biography(row, opener=opener)
            tmp_c = cache_p.with_name(f"{cache_p.name}.tmp.{os.getpid()}")
            tmp_c.write_text(json.dumps(doc, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
            os.replace(tmp_c, cache_p)
            row["pageid"] = doc["pageid"]
            row["revid"] = doc["revid"]
            row["url"] = doc["url"]
            row["paragraph_count"] = doc["paragraph_count"]
            row["cited_paragraph_count"] = doc["cited_paragraph_count"]
            fetched += 1
            print(
                f"[{fetched}] pinned {row['title']} pageid={doc['pageid']} revid={doc['revid']} "
                f"paras={doc['paragraph_count']} cited={doc['cited_paragraph_count']}",
                flush=True,
            )
            if fetched % 10 == 0:
                _write_jsonl_atomic(list_path, rows)
        except Exception as exc:
            errors.append({"title": row["title"], "error": f"{type(exc).__name__}: {exc}"})
            print(f"[ERR] {row['title']}: {type(exc).__name__}: {exc}", flush=True)
        if delay_s > 0:
            time.sleep(delay_s)

    _write_jsonl_atomic(list_path, rows)
    return {
        "total_listed": len(rows),
        "cached_skipped": cached,
        "attempted": attempted,
        "fetched_and_pinned": fetched,
        "errors": errors,
        "cache_dir": str(cache_dir),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--list-path", type=Path, default=DEFAULT_LIST_PATH)
    ap.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--delay-s", type=float, default=1.2)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    res = fetch_all(
        list_path=args.list_path,
        cache_dir=args.cache_dir,
        limit=args.limit,
        delay_s=args.delay_s,
        force=args.force,
    )
    print(json.dumps(res, indent=2, sort_keys=True))
    return 0 if not res["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
