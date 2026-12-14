#!/usr/bin/env python3
"""Host-Terminal open-internet evaluation corpus fetcher (Python 3 stdlib only).

Fetches unseen real-world prose (Wikipedia biographies & accomplishments,
OpenAlex academic abstracts, and Wikinews articles) into a deduplicated pool:
  data/library/local_loop/open_internet_pool.jsonl

Intended to be run directly in macOS Terminal (where the general internet is
reachable outside the sandbox proxy):
  python3 tools/fetch_open_eval_corpus.py --count 300
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import secrets
import shutil
import ssl
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_POOL = ROOT / "data" / "library" / "local_loop" / "open_internet_pool.jsonl"
USER_AGENT = "LifeImage-OpenEvalFetch/1.0 (+mailto:lifeimage@benefuture.org)"

WIKI_CATEGORIES = (
    "Category:Indian_scientists",
    "Category:Japanese_athletes",
    "Category:Nigerian_writers",
    "Category:Brazilian_musicians",
    "Category:Chinese_engineers",
    "Category:Kenyan_runners",
    "Category:Indonesian_politicians",
    "Category:Egyptian_physicians",
    "Category:Mexican_architects",
    "Category:Vietnamese_actors",
    "Category:Living_people",
)

RESUME_VERB_RE = re.compile(
    r"\b(?:graduated|earned|appointed|served as|founded|directed|awarded|won|"
    r"published|led|completed|co-founded|elected)\b",
    re.IGNORECASE,
)

# Finite verb heuristic: common auxiliaries, modals, irregular biographical/event verbs,
# or regular past/3sg present endings on 4+ letter words.
FINITE_VERB_RE = re.compile(
    r"\b(?:"
    r"is|are|was|were|be|been|has|have|had|do|does|did|"
    r"can|could|will|would|shall|should|may|might|must|"
    r"became|become|began|begin|built|build|came|come|chose|chosen|"
    r"found|founded|gave|given|grew|held|keep|kept|knew|known|"
    r"led|lead|left|lost|made|make|met|paid|put|ran|run|read|rose|"
    r"said|saw|seen|sent|set|showed|shown|sold|spent|spoke|stood|"
    r"took|taken|taught|told|thought|won|wrote|written|"
    r"[a-z]{3,}ed|[a-z]{3,}(?:es|izes|ises|ates|ifies)"
    r")\b",
    re.IGNORECASE,
)

ABBREV_RE = re.compile(
    r"\b(Dr|Mr|Mrs|Ms|Prof|St|Jr|Sr|Rev|Gen|Col|Lt|Sgt|Capt|Sen|Rep|Gov|Pres|"
    r"vs|etc|al|No|Vol|Fig|Eq|ca|approx|U\.S|U\.K|U\.N|E\.U|e\.g|i\.e)\.",
    re.IGNORECASE,
)
INITIAL_RE = re.compile(r"\b([A-Z])\.")
CITATION_RE = re.compile(r"\[(?:\d+|citation needed|note \d+|[a-z])\]", re.IGNORECASE)
BOILERPLATE_RE = re.compile(
    r"(?:may refer to|this article is|stub|citation needed|all rights reserved|"
    r"cookie policy|privacy policy|terms of service|click here|subscribe to|"
    r"table of contents|see also|external links|further reading|\b(?:isbn|issn|doi)\s*:|"
    r"https?://|www\.)",
    re.IGNORECASE,
)


def _today_utc() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _norm_space(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def reconstruct_openalex_abstract(inv_idx: dict[str, list[int]] | None) -> str:
    """Reconstruct plain abstract prose from OpenAlex `abstract_inverted_index`."""
    if not inv_idx or not isinstance(inv_idx, dict):
        return ""
    max_pos = -1
    pairs: list[tuple[int, str]] = []
    for token, positions in inv_idx.items():
        if not isinstance(token, str) or not isinstance(positions, list):
            continue
        for pos in positions:
            if isinstance(pos, int) and pos >= 0:
                pairs.append((pos, token))
                if pos > max_pos:
                    max_pos = pos
    if not pairs or max_pos < 0:
        return ""
    words = [""] * (max_pos + 1)
    for pos, token in pairs:
        words[pos] = token
    return _norm_space(" ".join(w for w in words if w))


def extract_clean_sentences(text: str, *, min_len: int = 50, max_len: int = 260) -> list[str]:
    """Split plain prose into clean, standalone, bounded sentences."""
    if not text or not isinstance(text, str):
        return []
    cleaned = CITATION_RE.sub("", text)
    cleaned = re.sub(r"[\r\n\t]+", " ", cleaned)
    cleaned = _norm_space(cleaned)
    if not cleaned:
        return []

    dot_token = "<DOT>"
    protected = ABBREV_RE.sub(lambda m: m.group(0).replace(".", dot_token), cleaned)
    protected = INITIAL_RE.sub(lambda m: f"{m.group(1)}{dot_token}", protected)
    # Protect decimal numbers such as 3.14 or 99.5%
    protected = re.sub(r"(\d)\.(\d)", rf"\1{dot_token}\2", protected)

    raw_parts = re.split(r'(?<=[.!?])\s+(?=[A-Z0-9"“‘(\[])', protected)
    out: list[str] = []
    seen_norm: set[str] = set()
    for part in raw_parts:
        s = part.replace(dot_token, ".").strip()
        s = re.sub(r"^(?:[-*•\u2022]|\d+[.)])\s+", "", s).strip()
        if not (min_len <= len(s) <= max_len):
            continue
        if s[-1] not in ".!?":
            continue
        if not re.match(r'^["“‘(]?[A-Z]', s):
            continue
        if any(tok in s for tok in ("==", "{{", "}}", "[[", "]]", "|")):
            continue
        if BOILERPLATE_RE.search(s):
            continue
        alpha_words = re.findall(r"[A-Za-z]{2,}", s)
        if len(alpha_words) < 6:
            continue
        non_prose = sum(1 for ch in s if not (ch.isalpha() or ch in " .,;:'\"-()!?/"))
        if non_prose / len(s) > 0.40:
            continue
        if not FINITE_VERB_RE.search(s):
            continue
        key = s.lower()
        if key not in seen_norm:
            seen_norm.add(key)
            out.append(s)
    return out


def make_entry(
    text: str,
    *,
    genre: str,
    focus: str,
    source: str,
    source_title: str,
    source_url: str,
    retrieved: str,
) -> dict[str, Any]:
    """Build a canonical open-internet evaluation entry with deterministic content ID."""
    norm = _norm_space(text)
    digest = hashlib.sha256(norm.lower().encode("utf-8")).hexdigest()[:12]
    return {
        "id": f"oi.{digest}",
        "genre": genre,
        "text": norm,
        "focus": _norm_space(focus) or "the person",
        "source": source,
        "source_title": _norm_space(source_title),
        "source_url": source_url,
        "retrieved": retrieved,
    }


def _default_ssl_context() -> ssl.SSLContext:
    """Use macOS System Keychain via `truststore` when available, else stdlib default."""
    try:
        import truststore  # type: ignore[import-not-found]
        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except Exception:
        return ssl.create_default_context()


def _curl_get_bytes(url: str, *, timeout: float = 20.0) -> bytes:
    """Fetch HTTPS payload with `/usr/bin/curl` (uses macOS System Keychain roots cleanly)."""
    curl = shutil.which("curl")
    if not curl:
        raise OSError("curl not found")
    try:
        proc = subprocess.run(
            [
                curl,
                "-fsSL",
                "--max-time",
                str(max(1, int(timeout))),
                "-H",
                f"User-Agent: {USER_AGENT}",
                "-H",
                "Accept: application/json",
                url,
            ],
            capture_output=True,
            check=True,
        )
        return proc.stdout
    except subprocess.CalledProcessError as exc:
        msg = exc.stderr.decode("utf-8", "replace").strip() if exc.stderr else str(exc)
        raise urllib.error.URLError(msg) from exc


def _open_json(url: str, *, opener: Any = None, timeout: float = 20.0) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    if opener is not None:
        with opener(req, timeout=timeout) as resp:
            raw = resp.read()
    else:
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=_default_ssl_context()) as resp:
                raw = resp.read()
        except urllib.error.URLError as exc:
            if not isinstance(getattr(exc, "reason", None), ssl.SSLError):
                raise
            raw = _curl_get_bytes(url, timeout=timeout)
        except ssl.SSLError:
            raw = _curl_get_bytes(url, timeout=timeout)
    text = raw.decode("utf-8", errors="replace")
    return json.loads(text)


def _wiki_page_url(title: str) -> str:
    slug = urllib.parse.quote(title.replace(" ", "_"), safe=":/()_-")
    return f"https://en.wikipedia.org/wiki/{slug}"


def _wikinews_page_url(title: str) -> str:
    slug = urllib.parse.quote(title.replace(" ", "_"), safe=":/()_-")
    return f"https://en.wikinews.org/wiki/{slug}"


def fetch_wikipedia_bios(
    target_count: int,
    *,
    opener: Any = None,
    timeout: float = 20.0,
    errors: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Fetch standalone biography & accomplishment sentences from Wikipedia."""
    if target_count <= 0:
        return []
    retrieved = _today_utc()
    entries: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    resume_cap = max(1, int(round(target_count * 0.40)))
    resume_count = 0

    cats = list(WIKI_CATEGORIES)
    secrets.SystemRandom().shuffle(cats)
    max_rounds = max(6, (target_count // 6) + 4)

    for round_idx in range(max_rounds):
        if len(entries) >= target_count:
            break
        if round_idx % 2 == 0 and cats:
            cat = cats[(round_idx // 2) % len(cats)]
            url = (
                "https://en.wikipedia.org/w/api.php?"
                + urllib.parse.urlencode({
                    "action": "query",
                    "generator": "categorymembers",
                    "gcmtitle": cat,
                    "gcmtype": "page",
                    "gcmlimit": "25",
                    "prop": "extracts",
                    "exintro": "1",
                    "explaintext": "1",
                    "format": "json",
                })
            )
        else:
            url = (
                "https://en.wikipedia.org/w/api.php?"
                + urllib.parse.urlencode({
                    "action": "query",
                    "generator": "random",
                    "grnnamespace": "0",
                    "grnlimit": "20",
                    "prop": "extracts",
                    "exintro": "1",
                    "explaintext": "1",
                    "format": "json",
                })
            )
        try:
            payload = _open_json(url, opener=opener, timeout=timeout)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError, ValueError) as exc:
            if errors is not None:
                errors.append(f"wikipedia: {exc}")
            continue

        pages = ((payload or {}).get("query") or {}).get("pages") or {}
        if isinstance(pages, list):
            page_iter = pages
        elif isinstance(pages, dict):
            page_iter = list(pages.values())
        else:
            page_iter = []

        for page in page_iter:
            if len(entries) >= target_count:
                break
            title = _norm_space(str(page.get("title") or ""))
            extract = str(page.get("extract") or "")
            if not title or not extract or ":" in title:
                continue
            sents = extract_clean_sentences(extract)
            for sent in sents[:3]:
                if len(entries) >= target_count:
                    break
                is_res = bool(RESUME_VERB_RE.search(sent)) and resume_count < resume_cap
                genre = "resume" if is_res else "biography"
                row = make_entry(
                    sent,
                    genre=genre,
                    focus=title,
                    source="wikipedia",
                    source_title=title,
                    source_url=str(page.get("fullurl") or _wiki_page_url(title)),
                    retrieved=retrieved,
                )
                if row["id"] in seen_ids:
                    continue
                seen_ids.add(row["id"])
                entries.append(row)
                if genre == "resume":
                    resume_count += 1
    return entries[:target_count]


def fetch_openalex_academic(
    target_count: int,
    *,
    opener: Any = None,
    timeout: float = 20.0,
    errors: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Fetch academic/research method & outcome sentences from OpenAlex abstracts."""
    if target_count <= 0:
        return []
    retrieved = _today_utc()
    entries: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    max_pages = max(3, (target_count // 10) + 3)

    for _ in range(max_pages):
        if len(entries) >= target_count:
            break
        seed = secrets.randbelow(900000) + 100000
        url = (
            "https://api.openalex.org/works?"
            + urllib.parse.urlencode({
                "sample": "40",
                "per-page": "40",
                "seed": str(seed),
                "filter": "has_abstract:true",
                "mailto": "lifeimage@benefuture.org",
            })
        )
        try:
            payload = _open_json(url, opener=opener, timeout=timeout)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError, ValueError) as exc:
            if errors is not None:
                errors.append(f"openalex: {exc}")
            continue

        works = (payload or {}).get("results") or []
        for work in works:
            if len(entries) >= target_count:
                break
            title = _norm_space(str(work.get("title") or work.get("display_name") or ""))
            wid = str(work.get("id") or work.get("doi") or "")
            abs_text = reconstruct_openalex_abstract(work.get("abstract_inverted_index"))
            if not abs_text:
                abs_text = _norm_space(str(work.get("abstract") or ""))
            if not abs_text:
                continue
            sents = extract_clean_sentences(abs_text)
            for sent in sents[:2]:
                if len(entries) >= target_count:
                    break
                row = make_entry(
                    sent,
                    genre="prospectus",
                    focus="the researchers",
                    source="openalex",
                    source_title=title or wid,
                    source_url=wid or "https://api.openalex.org/works",
                    retrieved=retrieved,
                )
                if row["id"] in seen_ids:
                    continue
                seen_ids.add(row["id"])
                entries.append(row)
    return entries[:target_count]


def fetch_wikinews_open(
    target_count: int,
    *,
    opener: Any = None,
    timeout: float = 20.0,
    errors: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Fetch standalone real-world event sentences from Wikinews."""
    if target_count <= 0:
        return []
    retrieved = _today_utc()
    entries: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    max_rounds = max(4, (target_count // 8) + 3)

    for _ in range(max_rounds):
        if len(entries) >= target_count:
            break
        url = (
            "https://en.wikinews.org/w/api.php?"
            + urllib.parse.urlencode({
                "action": "query",
                "generator": "random",
                "grnnamespace": "0",
                "grnlimit": "20",
                "prop": "extracts",
                "exintro": "1",
                "explaintext": "1",
                "format": "json",
            })
        )
        try:
            payload = _open_json(url, opener=opener, timeout=timeout)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError, ValueError) as exc:
            if errors is not None:
                errors.append(f"wikinews: {exc}")
            continue

        pages = ((payload or {}).get("query") or {}).get("pages") or {}
        page_iter = pages if isinstance(pages, list) else list(pages.values()) if isinstance(pages, dict) else []
        for page in page_iter:
            if len(entries) >= target_count:
                break
            title = _norm_space(str(page.get("title") or ""))
            extract = str(page.get("extract") or "")
            if not title or not extract or ":" in title:
                continue
            sents = extract_clean_sentences(extract)
            for sent in sents[:2]:
                if len(entries) >= target_count:
                    break
                row = make_entry(
                    sent,
                    genre="open_internet",
                    focus="the participants",
                    source="wikinews",
                    source_title=title,
                    source_url=str(page.get("fullurl") or _wikinews_page_url(title)),
                    retrieved=retrieved,
                )
                if row["id"] in seen_ids:
                    continue
                seen_ids.add(row["id"])
                entries.append(row)
    return entries[:target_count]


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _compute_quotas(count: int, sources_arg: str) -> dict[str, int]:
    weights = {"wikipedia": 0.50, "openalex": 0.25, "wikinews": 0.25}
    if not sources_arg or sources_arg.strip().lower() == "all":
        selected = ["wikipedia", "openalex", "wikinews"]
    else:
        selected = [s.strip().lower() for s in sources_arg.split(",") if s.strip()]
        unknown = sorted(set(selected) - set(weights))
        if unknown:
            raise ValueError(f"unknown source(s): {unknown}; valid: {sorted(weights)}")
        # Preserve deterministic order and dedup
        selected = [s for s in ("wikipedia", "openalex", "wikinews") if s in selected]
    if not selected or count <= 0:
        return {}
    tot_w = sum(weights[s] for s in selected)
    quotas = {s: int(count * (weights[s] / tot_w)) for s in selected}
    rem = count - sum(quotas.values())
    for s in selected:
        if rem <= 0:
            break
        quotas[s] += 1
        rem -= 1
    return quotas


def fetch_corpus(
    *,
    out_path: Path = DEFAULT_POOL,
    count: int = 300,
    sources: str = "all",
    dry_run: bool = False,
    opener: Any = None,
    timeout: float = 20.0,
) -> dict[str, Any]:
    """Fetch open-internet evaluation sentences and append uniquely to `out_path`."""
    quotas = _compute_quotas(count, sources)
    if dry_run:
        return {
            "dry_run": True,
            "out_path": str(out_path),
            "target_count": count,
            "quotas": quotas,
        }

    out_path = Path(out_path)
    existing: list[dict[str, Any]] = []
    if out_path.exists():
        existing = [json.loads(l) for l in out_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    seen_ids = {str(r.get("id")) for r in existing if r.get("id")}

    errors: list[str] = []
    fetched: list[dict[str, Any]] = []
    if quotas.get("wikipedia", 0) > 0:
        fetched.extend(fetch_wikipedia_bios(quotas["wikipedia"], opener=opener, timeout=timeout, errors=errors))
    if quotas.get("openalex", 0) > 0:
        fetched.extend(fetch_openalex_academic(quotas["openalex"], opener=opener, timeout=timeout, errors=errors))
    if quotas.get("wikinews", 0) > 0:
        fetched.extend(fetch_wikinews_open(quotas["wikinews"], opener=opener, timeout=timeout, errors=errors))

    added: list[dict[str, Any]] = []
    for row in fetched:
        if row["id"] not in seen_ids:
            seen_ids.add(row["id"])
            existing.append(row)
            added.append(row)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("".join(_canonical_json(r) + "\n" for r in existing), encoding="utf-8")

    by_source: dict[str, int] = {}
    by_genre: dict[str, int] = {}
    for row in existing:
        src = str(row.get("source") or "unknown")
        gen = str(row.get("genre") or "unknown")
        by_source[src] = by_source.get(src, 0) + 1
        by_genre[gen] = by_genre.get(gen, 0) + 1

    return {
        "out_path": str(out_path),
        "existing_count": len(existing) - len(added),
        "added_count": len(added),
        "total_count": len(existing),
        "quotas": quotas,
        "by_source": by_source,
        "by_genre": by_genre,
        "errors": errors[:20],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Fetch unseen open-internet evaluation prose directly from host macOS Terminal.")
    ap.add_argument("--out", type=Path, default=DEFAULT_POOL, help="Destination JSONL pool path")
    ap.add_argument("--count", type=int, default=300, help="Target number of new open-internet sentences to fetch")
    ap.add_argument("--sources", default="all", help="Comma-separated sources (wikipedia,openalex,wikinews) or 'all'")
    ap.add_argument("--timeout", type=float, default=20.0)
    ap.add_argument("--dry-run", action="store_true", help="Print planned quotas without making HTTP requests")
    args = ap.parse_args(argv)

    summary = fetch_corpus(
        out_path=args.out,
        count=args.count,
        sources=args.sources,
        dry_run=args.dry_run,
        timeout=args.timeout,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
