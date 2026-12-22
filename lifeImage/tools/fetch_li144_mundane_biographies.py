#!/usr/bin/env python3
"""Fetch contemporary, non-famous real-world biographies for LI.144 evaluation/training.

Three human-written sources (pure Python stdlib, no external packages required):
1. `bias_in_bios` (LabHC/bias_in_bios via Hugging Face datasets-server, MIT License):
   short contemporary web bios stratified across 28 ordinary professions.
2. `loc_ofp` (Library of Congress Occupational Folklife Project JSON API, 2010-present):
   contemporary oral-history interviews/transcripts of working people & trades.
3. `bls_career_outlook` (U.S. Bureau of Labor Statistics Career Outlook, Public Domain):
   Q&A career interviews ("Interview with a..." and "You're a what?").

Outputs:
- Manifest: `data/library/li144/mundane_biographies.jsonl`
- Per-doc cache: `data/library/li144/mundane_cache/<slug>.json`
"""
from __future__ import annotations

import argparse
import hashlib
import html
from html.parser import HTMLParser
import json
import os
import re
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import urllib.error
from urllib.parse import quote, urljoin
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage.render.playground import _default_https_opener

DEFAULT_LIST_PATH = ROOT / "data/library/li144/mundane_biographies.jsonl"
DEFAULT_CACHE_DIR = ROOT / "data/library/li144/mundane_cache"
USER_AGENT = "LifeImageLI144/1.0 (https://github.com/nesquarx/Benefuture; local-research-corpus)"

BIAS_IN_BIOS_PROFESSIONS: tuple[str, ...] = (
    "accountant",
    "architect",
    "attorney",
    "chiropractor",
    "comedian",
    "composer",
    "dentist",
    "dietitian",
    "dj",
    "filmmaker",
    "interior_designer",
    "journalist",
    "model",
    "nurse",
    "painter",
    "paralegal",
    "pastor",
    "personal_trainer",
    "photographer",
    "physician",
    "poet",
    "professor",
    "psychologist",
    "rapper",
    "software_engineer",
    "surgeon",
    "teacher",
    "yoga_teacher",
)

_OCCUPATION_MAP: dict[str, tuple[str, str, str]] = {
    "accountant": ("s.economy", "c.finance_accounting", "non_experimental_progress"),
    "architect": ("s.built", "c.architecture_urban_design", "non_experimental_progress"),
    "attorney": ("s.law", "c.law_practice", "non_experimental_progress"),
    "chiropractor": ("s.health", "c.medical_care", "everyday_life"),
    "comedian": ("s.arts", "c.performing_arts", "everyday_life"),
    "composer": ("s.arts", "c.music", "everyday_life"),
    "dentist": ("s.health", "c.medical_care", "non_experimental_progress"),
    "dietitian": ("s.health", "c.nutrition", "everyday_life"),
    "dj": ("s.arts", "c.music", "everyday_life"),
    "filmmaker": ("s.arts", "c.film_media", "everyday_life"),
    "interior_designer": ("s.built", "c.design", "everyday_life"),
    "journalist": ("s.media", "c.journalism", "non_experimental_progress"),
    "model": ("s.arts", "c.fashion", "everyday_life"),
    "nurse": ("s.health", "c.medical_care", "everyday_life"),
    "painter": ("s.arts", "c.visual_arts", "everyday_life"),
    "paralegal": ("s.law", "c.law_practice", "non_experimental_progress"),
    "pastor": ("s.culture", "c.religion_spirituality", "cultural_religious_belief"),
    "personal_trainer": ("s.health", "c.fitness", "everyday_life"),
    "photographer": ("s.arts", "c.visual_arts", "everyday_life"),
    "physician": ("s.health", "c.medical_care", "experimental_sciences"),
    "poet": ("s.arts", "c.literature", "everyday_life"),
    "professor": ("s.learning", "c.higher_education", "non_experimental_progress"),
    "psychologist": ("s.health", "c.mental_health", "experimental_sciences"),
    "rapper": ("s.arts", "c.music", "everyday_life"),
    "software_engineer": ("s.technology", "c.software_engineering", "non_experimental_progress"),
    "surgeon": ("s.health", "c.medical_care", "experimental_sciences"),
    "teacher": ("s.learning", "c.school_education", "non_experimental_progress"),
    "yoga_teacher": ("s.health", "c.fitness", "everyday_life"),
}

_KEYWORD_OCCUPATION_MAP: list[tuple[tuple[str, ...], str, tuple[str, str, str]]] = [
    (("plumber", "plumbing", "pipefitter"), "plumber", ("s.built", "c.construction_trades", "everyday_life")),
    (("electrician", "electrical"), "electrician", ("s.built", "c.construction_trades", "everyday_life")),
    (("welder", "welding", "ironworker", "steelworker"), "ironworker", ("s.built", "c.construction_trades", "everyday_life")),
    (("carpenter", "carpentry", "woodwork"), "carpenter", ("s.built", "c.construction_trades", "everyday_life")),
    (("mechanic", "automotive", "technician"), "mechanic", ("s.built", "c.maintenance_repair", "everyday_life")),
    (("trucker", "truck driver", "long-haul", "freight"), "truck_driver", ("s.transport", "c.logistics_transport", "everyday_life")),
    (("bus driver", "transit", "subway", "railroad", "driver"), "transit_worker", ("s.transport", "c.logistics_transport", "everyday_life")),
    (("baker", "baking", "pastry"), "baker", ("s.home", "c.cooking", "everyday_life")),
    (("chef", "cook", "restaurant", "waiter", "waitress", "bartender"), "food_service", ("s.home", "c.cooking", "everyday_life")),
    (("grocery", "retail", "cashier", "shopkeeper"), "retail_worker", ("s.economy", "c.retail_commerce", "everyday_life")),
    (("barber", "hairdresser", "stylist", "cosmetolog"), "barber_stylist", ("s.care", "c.personal_care", "everyday_life")),
    (("funeral", "mortician", "embalmer"), "funeral_director", ("s.care", "c.personal_care", "everyday_life")),
    (("fisherman", "fishing", "lobsterman", "waterman", "oyster"), "fisherman", ("s.nature", "c.agriculture_food", "everyday_life")),
    (("farmer", "rancher", "agricultural", "dairy", "harvest"), "farmer", ("s.nature", "c.agriculture_food", "everyday_life")),
    (("miner", "mining", "coal"), "miner", ("s.industry", "c.manufacturing_industry", "everyday_life")),
    (("firefighter", "paramedic", "emt", "emergency"), "first_responder", ("s.safety", "c.emergency_services", "everyday_life")),
    (("postal", "mail carrier", "letter carrier"), "postal_worker", ("s.transport", "c.logistics_transport", "everyday_life")),
    (("librarian", "archivist"), "librarian", ("s.learning", "c.library_information", "non_experimental_progress")),
    (("social worker", "caseworker"), "social_worker", ("s.care", "c.social_work", "everyday_life")),
    (("veterinarian", "vet "), "veterinarian", ("s.health", "c.veterinary_care", "experimental_sciences")),
    (("dental", "hygienist"), "dental_hygienist", ("s.health", "c.medical_care", "everyday_life")),
    (("pharmacist", "pharmacy"), "pharmacist", ("s.health", "c.medical_care", "non_experimental_progress")),
    (("therapist", "counselor"), "therapist", ("s.health", "c.mental_health", "everyday_life")),
    (("nurse", "nursing", "midwife"), "nurse", ("s.health", "c.medical_care", "everyday_life")),
    (("clerk", "bookkeeper", "administrative"), "clerk", ("s.work", "c.everyday_work", "everyday_life")),
]

_DEFAULT_GV_REGIONS: tuple[str, ...] = (
    "vietnam",
    "cambodia",
    "laos",
    "thailand",
    "india",
    "china",
    "indonesia",
    "myanmar",
    "philippines",
    "bangladesh",
)
_DEFAULT_ORCID_COUNTRIES: tuple[str, ...] = (
    "VN", "KH", "LA", "TH", "IN", "CN", "ID", "PH", "MY", "JP", "KR"
)
_ORCID_ID_RX = re.compile(r"\b(\d{4}-\d{4}-\d{4}-\d{3}[\dX])\b", re.I)

_BLS_INDEX_URLS: tuple[str, ...] = (
    "https://www.bls.gov/careeroutlook/subject/interview.htm",
    "https://www.bls.gov/careeroutlook/subject/youre-a-what.htm",
)
_BLS_ARTICLE_RX = re.compile(r"/careeroutlook/\d{4}/(?:interview|youre-a-what)/[^\"'\s#?]+\.htm", re.I)
_BLS_BOILERPLATE_SUBSTRINGS = (
    "bureau of labor statistics",
    "last modified date",
    "recommend this page",
    "official website of the united states government",
    "career outlook is published by",
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_") or "bio"


def _deterministic_split(pin_id: str) -> str:
    bucket = int(hashlib.sha256(pin_id.encode("utf-8")).hexdigest()[:8], 16) % 10
    return "held_out" if bucket < 3 else "train"


def _map_occupation_to_domain(occupation: str) -> tuple[str, str, str]:
    norm = re.sub(r"[\s\-]+", "_", (occupation or "").strip().lower())
    if norm in _OCCUPATION_MAP:
        return _OCCUPATION_MAP[norm]
    raw = (occupation or "").lower()
    for kws, _occ, triple in _KEYWORD_OCCUPATION_MAP:
        if any(kw in raw for kw in kws):
            return triple
    return ("s.work", "c.everyday_work", "everyday_life")


def _infer_occupation(text: str, default: str = "worker") -> str:
    low = (text or "").lower()
    for kws, occ, _triple in _KEYWORD_OCCUPATION_MAP:
        if any(kw in low for kw in kws):
            return occ
    for occ in BIAS_IN_BIOS_PROFESSIONS:
        label = occ.replace("_", " ")
        if label in low:
            return occ
    return default


def _write_jsonl_atomic(path: Path, rows: list[dict[str, Any]]) -> None:
    tmp = path.with_name(f"{path.name}.tmp.{os.getpid()}")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
    os.replace(tmp, path)


_STREET = r"(?:St|Street|Ave|Avenue|Rd|Road|Blvd|Boulevard|Dr|Drive|Lane|Ln|Cir|Circle|Ct|Court|Hwy|Highway|Pkwy|Parkway|Way|Plaza)"
_CONTACT_MASKS = (
    (re.compile(r"(?:https?://|www\.)[^\s)\]]*[^\s)\].,;]"), "[website]"),
    (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), "[email]"),
    (re.compile(r"(?<![\w@/])@\w{3,}"), "[handle]"),
    # a US street address up to its state and ZIP code, or a numbered East Asian one up to its postcode
    (re.compile(r"\b\d{1,5} (?:[\w.]+ ){1,5}" + _STREET + r"\b[^\n]{0,60}?\b[A-Z]{2},? \d{5}(?:-\d{4})?\b"), "[address]"),
    (re.compile(r"\bNo\. ?\d+, ?(?:Sec|Lane|Ln|Alley)\b[^\n]{0,60}?\b\d{3,6}\b"), "[address]"),
    (re.compile(r"((?:[Tt]ele)?[Pp]hone|\b[Tt]el|\b[Ff]ax|\b[Mm]obile)(\.?:? ?)\+?\(?\d[\d ().-]{6,}\d"), r"\1\2[phone]"),
    (re.compile(r"(?<![\w-])(?:\+?1[ .-])?(?:\(\d{3}\) ?|\d{3}[.-])\d{3}[.-]\d{4}(?![\w-])"), "[phone]"),
    (re.compile(r"\+\d{1,3}[ -]?\d[\d ()-]{6,}\d"), "[phone]"),
)


def mask_contact_details(text: str) -> str:
    """Replace emails, phone numbers, street addresses, websites and handles: these are private people (author, 2026-12-22)."""
    for pattern, token in _CONTACT_MASKS:
        text = pattern.sub(token, text)
    return text


def _write_json_atomic(path: Path, obj: dict[str, Any]) -> None:
    if obj.get("paragraphs"):
        obj = {**obj, "paragraphs": [{**p, "text": mask_contact_details(p["text"])} for p in obj["paragraphs"]]}
    tmp = path.with_name(f"{path.name}.tmp.{os.getpid()}")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def http_get_bytes(
    url: str,
    *,
    opener: Any = None,
    timeout: int = 25,
    max_retries: int = 6,
    base_backoff_s: float = 10.0,
    sleep_fn: Any = time.sleep,
    extra_headers: dict[str, str] | None = None,
) -> bytes:
    """GET bytes with Retry-After and exponential backoff on HTTP 429/502/503 and timeouts."""
    headers = {"User-Agent": USER_AGENT}
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, headers=headers)
    op = opener or _default_https_opener()
    timeout_retries = 0
    for attempt in range(max_retries + 1):
        try:
            with op.open(req, timeout=int(timeout)) as resp:
                return resp.read()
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
                f"[RATE-LIMIT {err.code}] {url}: waiting {wait_s:.1f}s "
                f"(retry {attempt + 1}/{max_retries})...",
                flush=True,
            )
            sleep_fn(wait_s)
        except (TimeoutError, urllib.error.URLError) as err:
            is_timeout = isinstance(err, TimeoutError) or isinstance(getattr(err, "reason", None), TimeoutError) or "timed out" in str(err).lower()
            if not is_timeout or timeout_retries >= 2:
                raise
            timeout_retries += 1
            wait_s = min(60.0, base_backoff_s * timeout_retries)
            print(
                f"[TIMEOUT] {url}: waiting {wait_s:.1f}s "
                f"(timeout retry {timeout_retries}/2)...",
                flush=True,
            )
            sleep_fn(wait_s)
    raise RuntimeError(f"Failed to fetch {url!r} after {max_retries} retries")


def _clean_transcript_paragraphs(raw_text: str, *, min_chars: int = 80, max_paras: int = 30) -> list[str]:
    text = html.unescape(raw_text or "")
    # Strip VTT/SRT headers and timestamps
    text = re.sub(r"(?im)^WEBVTT.*$", "", text)
    text = re.sub(r"(?m)^\d{2}:\d{2}:\d{2}[.,]\d{3}\s*-->\s*\d{2}:\d{2}:\d{2}[.,]\d{3}.*$", "", text)
    # Strip XML/HTML tags if present
    text = re.sub(r"<[^>]+>", " ", text)
    chunks = re.split(r"\r?\n\s*\r?\n+|\r?\n(?=[A-Z][a-z]+:)", text)
    out: list[str] = []
    for chunk in chunks:
        cleaned = re.sub(r"\s+", " ", chunk).strip()
        if len(cleaned) < min_chars:
            continue
        out.append(cleaned)
        if len(out) >= max_paras:
            break
    if not out:
        collapsed = re.sub(r"\s+", " ", text).strip()
        if len(collapsed) >= min_chars:
            # Slice into ~600-char segments on sentence boundaries
            sents = re.split(r"(?<=[.!?])\s+", collapsed)
            buf = ""
            for s in sents:
                if len(buf) + len(s) + 1 > 650 and len(buf) >= min_chars:
                    out.append(buf.strip())
                    buf = s
                    if len(out) >= max_paras:
                        break
                else:
                    buf = f"{buf} {s}".strip()
            if buf and len(buf) >= min_chars and len(out) < max_paras:
                out.append(buf.strip())
    return out


class _LinkCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "a":
            for k, v in attrs:
                if k.lower() == "href" and v:
                    self.hrefs.append(v)


class _ArticleParagraphParser(HTMLParser):
    _SKIP_TAGS = frozenset(("script", "style", "nav", "header", "footer", "noscript"))

    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._in_p = False
        self._in_title = False
        self._in_h1 = False
        self._buf: list[str] = []
        self._title_buf: list[str] = []
        self._h1_buf: list[str] = []
        self.paragraphs: list[str] = []
        self.title: str = ""
        self.h1: str = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if t == "p":
            self._in_p = True
            self._buf = []
        elif t == "title":
            self._in_title = True
            self._title_buf = []
        elif t == "h1":
            self._in_h1 = True
            self._h1_buf = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self._SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if t == "p" and self._in_p:
            self._in_p = False
            txt = re.sub(r"\s+", " ", html.unescape("".join(self._buf))).strip()
            if txt:
                self.paragraphs.append(txt)
            self._buf = []
        elif t == "title" and self._in_title:
            self._in_title = False
            self.title = re.sub(r"\s+", " ", html.unescape("".join(self._title_buf))).strip()
        elif t == "h1" and self._in_h1:
            self._in_h1 = False
            self.h1 = re.sub(r"\s+", " ", html.unescape("".join(self._h1_buf))).strip()

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        if self._in_p:
            self._buf.append(data)
        if self._in_title:
            self._title_buf.append(data)
        if self._in_h1:
            self._h1_buf.append(data)


def fetch_bias_in_bios(
    *,
    per_occupation: int = 3,
    max_pages: int = 40,
    delay_s: float = 0.6,
    opener: Any = None,
    sleep_fn: Any = time.sleep,
) -> list[dict[str, Any]]:
    """Sample stratified contemporary web bios from LabHC/bias_in_bios via HF datasets-server."""
    if per_occupation <= 0:
        return []
    docs: list[dict[str, Any]] = []
    counts: Counter[str] = Counter()
    prof_names: list[str] = list(BIAS_IN_BIOS_PROFESSIONS)
    expected_total_profs = len(prof_names)

    for page in range(max_pages):
        offset = page * 100
        url = (
            "https://datasets-server.huggingface.co/rows"
            f"?dataset=LabHC/bias_in_bios&config=default&split=test&offset={offset}&length=100"
        )
        raw = http_get_bytes(url, opener=opener, sleep_fn=sleep_fn)
        payload = json.loads(raw.decode("utf-8"))

        if page == 0:
            for feat in payload.get("features") or []:
                if feat.get("name") == "profession":
                    names = ((feat.get("type") or {}).get("names")) or []
                    if names:
                        prof_names = [str(n) for n in names]
                        expected_total_profs = len(prof_names)
                    break

        rows = payload.get("rows") or []
        if not rows:
            break

        for item in rows:
            row_idx = int(item.get("row_idx", offset))
            row = item.get("row") or {}
            text = re.sub(r"\s+", " ", str(row.get("hard_text") or "")).strip()
            if len(text) < 120:
                continue
            prof_val = row.get("profession")
            if isinstance(prof_val, int) and 0 <= prof_val < len(prof_names):
                occ_label = prof_names[prof_val]
            else:
                occ_label = str(prof_val or "worker").strip()
            if counts[occ_label] >= per_occupation:
                continue

            idx_in_occ = counts[occ_label]
            counts[occ_label] += 1
            split = "held_out" if (idx_in_occ % 3 == 2) else "train"
            sector, coarse_domain, angle_group = _map_occupation_to_domain(occ_label)
            pin_id = f"test:{row_idx}"
            slug = f"bias_in_bios_test_{row_idx}"
            docs.append({
                "id": f"bias_in_bios:{pin_id}",
                "slug": slug,
                "source": "bias_in_bios",
                "source_license": "MIT",
                "title": f"{occ_label} (bias_in_bios #{row_idx})",
                "occupation": occ_label,
                "pin_id": pin_id,
                "url": (
                    "https://datasets-server.huggingface.co/rows"
                    f"?dataset=LabHC/bias_in_bios&config=default&split=test&offset={row_idx}&length=1"
                ),
                "sector": sector,
                "coarse_domain": coarse_domain,
                "angle_group": angle_group,
                "split": split,
                "fetched_at": _utc_now(),
                "paragraph_count": 1,
                "cited_paragraph_count": 0,
                "paragraphs": [{
                    "index": 0,
                    "section": "Bio",
                    "text": text,
                    "has_citation": False,
                    "tier": "claimed",
                }],
            })

        if len(counts) >= expected_total_profs and all(counts[p] >= per_occupation for p in prof_names):
            break
        if delay_s > 0:
            sleep_fn(delay_s)

    return docs


def _find_loc_transcript_url(item_data: dict[str, Any]) -> str | None:
    """Return the first plain-text, XML, or VTT transcript URL (skipping PDFs)."""
    for res in item_data.get("resources") or []:
        if not isinstance(res, dict):
            continue
        for key in ("fulltext_file", "caption"):
            cand = res.get(key)
            if isinstance(cand, str) and cand.lower().endswith((".txt", ".xml", ".vtt")):
                return cand
        for file_group in res.get("files") or []:
            entries = file_group if isinstance(file_group, list) else [file_group]
            for fobj in entries:
                if not isinstance(fobj, dict):
                    continue
                furl = str(fobj.get("url") or "")
                low = furl.lower()
                if low.endswith((".txt", ".xml", ".vtt")) and not low.endswith(".pdf"):
                    return furl
    return None


def _as_text_list(val: Any) -> list[str]:
    if isinstance(val, str):
        return [val]
    if isinstance(val, list):
        return [str(v) for v in val if isinstance(v, str)]
    return []


def fetch_loc_ofp(
    *,
    target_count: int = 36,
    max_pages: int = 5,
    delay_s: float = 1.2,
    opener: Any = None,
    sleep_fn: Any = time.sleep,
) -> list[dict[str, Any]]:
    """Fetch contemporary worker oral histories from Library of Congress Occupational Folklife Project."""
    if target_count <= 0:
        return []
    docs: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for page in range(1, max_pages + 1):
        if len(docs) >= target_count:
            break
        search_url = f"https://www.loc.gov/collections/occupational-folklife-project/?fo=json&c=50&sp={page}"
        raw = http_get_bytes(search_url, opener=opener, sleep_fn=sleep_fn)
        payload = json.loads(raw.decode("utf-8"))
        results = payload.get("results") or []
        if not results:
            break

        for res_item in results:
            if len(docs) >= target_count:
                break
            item_url = str(res_item.get("url") or res_item.get("id") or "").strip()
            if not item_url or not item_url.startswith("http"):
                continue
            if item_url in seen_ids:
                continue
            seen_ids.add(item_url)

            if delay_s > 0:
                sleep_fn(delay_s)
            sep = "&" if "?" in item_url else "?"
            try:
                item_raw = http_get_bytes(f"{item_url}{sep}fo=json", opener=opener, sleep_fn=sleep_fn)
                item_payload = json.loads(item_raw.decode("utf-8"))
            except Exception as exc:
                print(f"[WARN] loc_ofp item {item_url}: {type(exc).__name__}: {exc}", flush=True)
                continue

            item_meta = item_payload.get("item") if isinstance(item_payload.get("item"), dict) else res_item
            title = str(item_meta.get("title") or res_item.get("title") or "LoC OFP Interview").strip()
            para_texts: list[str] = []

            turl = _find_loc_transcript_url(item_payload)
            if turl:
                try:
                    t_raw = http_get_bytes(turl, opener=opener, sleep_fn=sleep_fn)
                    para_texts = _clean_transcript_paragraphs(t_raw.decode("utf-8", errors="replace"))
                except Exception as exc:
                    print(f"[WARN] loc_ofp transcript {turl}: {type(exc).__name__}: {exc}", flush=True)

            if not para_texts:
                desc_parts = _as_text_list(item_meta.get("description")) + _as_text_list(item_meta.get("notes"))
                combined = "\n\n".join(p.strip() for p in desc_parts if p.strip())
                if len(combined) >= 160:
                    para_texts = _clean_transcript_paragraphs(combined, min_chars=80, max_paras=30)

            if not para_texts:
                continue

            subj_blob = " ".join(
                [title]
                + _as_text_list(item_meta.get("subject"))
                + _as_text_list(item_meta.get("description"))[:2]
            )
            occ = _infer_occupation(subj_blob, default="worker")
            sector, coarse_domain, angle_group = _map_occupation_to_domain(occ)
            pin_id = str(item_meta.get("id") or item_url).strip()
            slug = f"loc_ofp_{hashlib.sha256(pin_id.encode('utf-8')).hexdigest()[:12]}"
            docs.append({
                "id": f"loc_ofp:{slug}",
                "slug": slug,
                "source": "loc_ofp",
                "source_license": "Public Domain / Library of Congress",
                "title": title,
                "occupation": occ,
                "pin_id": pin_id,
                "url": item_url,
                "sector": sector,
                "coarse_domain": coarse_domain,
                "angle_group": angle_group,
                "split": _deterministic_split(pin_id),
                "fetched_at": _utc_now(),
                "paragraph_count": len(para_texts),
                "cited_paragraph_count": 0,
                "paragraphs": [
                    {
                        "index": i,
                        "section": "Interview",
                        "text": t,
                        "has_citation": False,
                        "tier": "claimed",
                    }
                    for i, t in enumerate(para_texts)
                ],
            })

    return docs


def fetch_bls_career_outlook(
    *,
    target_count: int = 24,
    delay_s: float = 1.2,
    opener: Any = None,
    sleep_fn: Any = time.sleep,
) -> list[dict[str, Any]]:
    """Fetch public-domain Q&A worker biographies from U.S. BLS Career Outlook."""
    if target_count <= 0:
        return []
    article_urls: list[str] = []
    seen_urls: set[str] = set()

    for idx_url in _BLS_INDEX_URLS:
        try:
            raw = http_get_bytes(idx_url, opener=opener, sleep_fn=sleep_fn)
        except Exception as exc:
            print(f"[WARN] bls index {idx_url}: {type(exc).__name__}: {exc}", flush=True)
            continue
        lc = _LinkCollector()
        lc.feed(raw.decode("utf-8", errors="replace"))
        for href in lc.hrefs:
            abs_url = urljoin(idx_url, href)
            if _BLS_ARTICLE_RX.search(abs_url) and abs_url not in seen_urls:
                seen_urls.add(abs_url)
                article_urls.append(abs_url)
        if delay_s > 0:
            sleep_fn(delay_s)

    docs: list[dict[str, Any]] = []
    for art_url in article_urls:
        if len(docs) >= target_count:
            break
        if delay_s > 0:
            sleep_fn(delay_s)
        try:
            raw = http_get_bytes(art_url, opener=opener, sleep_fn=sleep_fn)
        except Exception as exc:
            print(f"[WARN] bls article {art_url}: {type(exc).__name__}: {exc}", flush=True)
            continue

        parser = _ArticleParagraphParser()
        parser.feed(raw.decode("utf-8", errors="replace"))
        paras: list[str] = []
        for p in parser.paragraphs:
            if len(p) < 80:
                continue
            low = p.lower()
            if any(b in low for b in _BLS_BOILERPLATE_SUBSTRINGS):
                continue
            paras.append(p)
        if not paras:
            continue

        title = (parser.h1 or parser.title or art_url.rsplit("/", 1)[-1]).strip()
        occ = _infer_occupation(f"{title} {' '.join(paras[:2])}", default="worker")
        sector, coarse_domain, angle_group = _map_occupation_to_domain(occ)
        pin_id = art_url
        slug = f"bls_{_slugify(art_url.split('/careeroutlook/')[-1].replace('.htm', ''))}"
        docs.append({
            "id": f"bls_career_outlook:{slug}",
            "slug": slug,
            "source": "bls_career_outlook",
            "source_license": "Public Domain (U.S. BLS)",
            "title": title,
            "occupation": occ,
            "pin_id": pin_id,
            "url": art_url,
            "sector": sector,
            "coarse_domain": coarse_domain,
            "angle_group": angle_group,
            "split": _deterministic_split(pin_id),
            "fetched_at": _utc_now(),
            "paragraph_count": len(paras),
            "cited_paragraph_count": 0,
            "paragraphs": [
                {
                    "index": i,
                    "section": "Interview",
                    "text": t,
                    "has_citation": False,
                    "tier": "claimed",
                }
                for i, t in enumerate(paras)
            ],
        })

    return docs


def fetch_global_voices(
    *,
    regions: tuple[str, ...] = _DEFAULT_GV_REGIONS,
    per_region: int = 4,
    delay_s: float = 0.6,
    opener: Any = None,
    sleep_fn: Any = time.sleep,
) -> list[dict[str, Any]]:
    """Fetch CC-BY citizen-reported stories across Indochina, South/East/SE Asia from Global Voices."""
    if per_region <= 0:
        return []
    docs: list[dict[str, Any]] = []
    seen_ids: set[int] = set()

    for region in regions:
        url = (
            "https://globalvoices.org/wp-json/wp/v2/posts"
            f"?search={quote(region)}&per_page=10&_fields=id,link,title,content,date,excerpt"
        )
        try:
            raw = http_get_bytes(url, opener=opener, sleep_fn=sleep_fn)
            posts = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            print(f"[WARN] global_voices {region}: {type(exc).__name__}: {exc}", flush=True)
            continue

        if not isinstance(posts, list):
            continue
        kept = 0
        for post in posts:
            if kept >= per_region:
                break
            if not isinstance(post, dict):
                continue
            post_id = int(post.get("id", 0))
            if not post_id or post_id in seen_ids:
                continue
            content_html = ((post.get("content") or {}).get("rendered")) or ""
            parser = _ArticleParagraphParser()
            parser.feed(content_html)
            paras = [p for p in parser.paragraphs if len(p) >= 80][:25]
            if len(paras) < 2:
                continue

            seen_ids.add(post_id)
            raw_title = ((post.get("title") or {}).get("rendered")) or f"Global Voices {region} #{post_id}"
            title = re.sub(r"<[^>]+>", "", html.unescape(raw_title)).strip()
            link = str(post.get("link") or f"https://globalvoices.org/?p={post_id}").strip()
            occ = _infer_occupation(f"{title} {' '.join(paras[:3])}", default="worker")
            sector, coarse_domain, angle_group = _map_occupation_to_domain(occ)
            pin_id = f"gv:{post_id}"
            slug = f"gv_{post_id}"
            docs.append({
                "id": f"global_voices:{pin_id}",
                "slug": slug,
                "source": "global_voices",
                "source_license": "CC-BY 3.0 (Global Voices)",
                "region": region,
                "title": title,
                "occupation": occ,
                "pin_id": pin_id,
                "url": link,
                "sector": sector,
                "coarse_domain": coarse_domain,
                "angle_group": angle_group,
                "split": _deterministic_split(pin_id),
                "fetched_at": _utc_now(),
                "paragraph_count": len(paras),
                "cited_paragraph_count": 0,
                "paragraphs": [
                    {
                        "index": i,
                        "section": "Story",
                        "text": t,
                        "has_citation": False,
                        "tier": "claimed",
                    }
                    for i, t in enumerate(paras)
                ],
            })
            kept += 1
        if delay_s > 0:
            sleep_fn(delay_s)

    return docs


def fetch_orcid_global(
    *,
    countries: tuple[str, ...] = _DEFAULT_ORCID_COUNTRIES,
    per_country: int = 4,
    delay_s: float = 0.35,
    opener: Any = None,
    sleep_fn: Any = time.sleep,
) -> list[dict[str, Any]]:
    """Fetch CC0 self-written public biographies via OpenAlex country filter + ORCID Public API."""
    if per_country <= 0:
        return []
    docs: list[dict[str, Any]] = []
    seen_orcids: set[str] = set()

    for cc in countries:
        oa_url = (
            "https://api.openalex.org/authors"
            f"?filter=last_known_institutions.country_code:{quote(cc)},has_orcid:true&per-page=30"
        )
        try:
            raw = http_get_bytes(oa_url, opener=opener, sleep_fn=sleep_fn)
            payload = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            print(f"[WARN] openalex {cc}: {type(exc).__name__}: {exc}", flush=True)
            continue

        authors = payload.get("results") or []
        kept = 0
        for author in authors:
            if kept >= per_country:
                break
            if not isinstance(author, dict):
                continue
            orcid_url = str(author.get("orcid") or "")
            m = _ORCID_ID_RX.search(orcid_url)
            if not m:
                continue
            orcid_id = m.group(1)
            if orcid_id in seen_orcids:
                continue
            seen_orcids.add(orcid_id)

            if delay_s > 0:
                sleep_fn(delay_s)
            person_url = f"https://pub.orcid.org/v3.0/{orcid_id}/person"
            try:
                p_raw = http_get_bytes(
                    person_url,
                    opener=opener,
                    sleep_fn=sleep_fn,
                    extra_headers={"Accept": "application/json"},
                )
                person = json.loads(p_raw.decode("utf-8"))
            except Exception as exc:
                print(f"[WARN] orcid {orcid_id}: {type(exc).__name__}: {exc}", flush=True)
                continue

            bio_text = str(((person.get("biography") or {}).get("content")) or "").strip()
            if len(bio_text) < 120:
                continue
            paras = _clean_transcript_paragraphs(bio_text, min_chars=80, max_paras=15)
            if not paras:
                continue

            name_obj = person.get("name") or {}
            given = str(((name_obj.get("given-names") or {}).get("value")) or "").strip()
            family = str(((name_obj.get("family-name") or {}).get("value")) or "").strip()
            display_name = " ".join(x for x in (given, family) if x) or str(author.get("display_name") or orcid_id).strip()
            kw_list = [
                str(k.get("content") or "").strip()
                for k in (((person.get("keywords") or {}).get("keyword")) or [])
                if isinstance(k, dict) and k.get("content")
            ]
            occ = _infer_occupation(f"{bio_text} {' '.join(kw_list)}", default="researcher")
            sector, coarse_domain, angle_group = _map_occupation_to_domain(occ)
            pin_id = f"orcid:{orcid_id}"
            slug = f"orcid_{orcid_id.replace('-', '_')}"
            docs.append({
                "id": f"orcid_global:{pin_id}",
                "slug": slug,
                "source": "orcid_global",
                "source_license": "CC0 1.0 Public Domain (ORCID)",
                "region": cc,
                "title": f"{display_name} ({cc})",
                "occupation": occ,
                "pin_id": pin_id,
                "url": f"https://orcid.org/{orcid_id}",
                "sector": sector,
                "coarse_domain": coarse_domain,
                "angle_group": angle_group,
                "split": _deterministic_split(pin_id),
                "fetched_at": _utc_now(),
                "paragraph_count": len(paras),
                "cited_paragraph_count": 0,
                "paragraphs": [
                    {
                        "index": i,
                        "section": "Biography",
                        "text": t,
                        "has_citation": False,
                        "tier": "claimed",
                    }
                    for i, t in enumerate(paras)
                ],
            })
            kept += 1

    return docs


def _manifest_row(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": doc["id"],
        "slug": doc["slug"],
        "source": doc["source"],
        "source_license": doc.get("source_license"),
        "region": doc.get("region"),
        "title": doc["title"],
        "occupation": doc.get("occupation"),
        "pin_id": doc.get("pin_id"),
        "url": doc.get("url"),
        "sector": doc.get("sector"),
        "coarse_domain": doc.get("coarse_domain"),
        "angle_group": doc.get("angle_group"),
        "split": doc.get("split"),
        "paragraph_count": doc.get("paragraph_count", len(doc.get("paragraphs") or [])),
        "cited_paragraph_count": doc.get("cited_paragraph_count", 0),
    }


def fetch_all_mundane(
    *,
    list_path: Path = DEFAULT_LIST_PATH,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    sources: tuple[str, ...] = ("bias_in_bios", "loc_ofp", "global_voices", "orcid_global"),
    bias_per_occ: int = 3,
    loc_count: int = 36,
    bls_count: int = 24,
    gv_per_region: int = 4,
    orcid_per_country: int = 4,
    delay_s: float = 1.2,
    opener: Any = None,
    sleep_fn: Any = time.sleep,
    force: bool = False,
) -> dict[str, Any]:
    """Fetch configured contemporary mundane biography sources and write manifest + cache."""
    list_path = Path(list_path)
    cache_dir = Path(cache_dir)
    list_path.parent.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)

    existing: dict[str, dict[str, Any]] = {}
    if list_path.exists() and not force:
        for line in list_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            key = str(row.get("slug") or row.get("id") or "")
            if key:
                existing[key] = row

    errors: list[dict[str, str]] = []
    fetched_new = 0

    source_fns: dict[str, Any] = {
        "bias_in_bios": lambda: fetch_bias_in_bios(
            per_occupation=bias_per_occ,
            delay_s=min(delay_s, 0.6),
            opener=opener,
            sleep_fn=sleep_fn,
        ),
        "loc_ofp": lambda: fetch_loc_ofp(
            target_count=loc_count,
            delay_s=delay_s,
            opener=opener,
            sleep_fn=sleep_fn,
        ),
        "bls_career_outlook": lambda: fetch_bls_career_outlook(
            target_count=bls_count,
            delay_s=delay_s,
            opener=opener,
            sleep_fn=sleep_fn,
        ),
        "global_voices": lambda: fetch_global_voices(
            per_region=gv_per_region,
            delay_s=min(delay_s, 0.6),
            opener=opener,
            sleep_fn=sleep_fn,
        ),
        "orcid_global": lambda: fetch_orcid_global(
            per_country=orcid_per_country,
            delay_s=min(delay_s, 0.35),
            opener=opener,
            sleep_fn=sleep_fn,
        ),
    }

    for src in sources:
        fn = source_fns.get(src)
        if fn is None:
            errors.append({"source": src, "error": f"Unknown source: {src!r}"})
            continue
        try:
            docs = fn()
            for doc in docs:
                cache_p = cache_dir / f"{doc['slug']}.json"
                _write_json_atomic(cache_p, doc)
                existing[doc["slug"]] = _manifest_row(doc)
                fetched_new += 1
            print(f"[OK] {src}: fetched {len(docs)} documents", flush=True)
        except Exception as exc:
            errors.append({"source": src, "error": f"{type(exc).__name__}: {exc}"})
            print(f"[ERR] {src}: {type(exc).__name__}: {exc}", flush=True)

    rows = sorted(existing.values(), key=lambda r: (str(r.get("source") or ""), str(r.get("slug") or "")))
    _write_jsonl_atomic(list_path, rows)

    by_source = dict(Counter(str(r.get("source") or "unknown") for r in rows))
    by_split = dict(Counter(str(r.get("split") or "unknown") for r in rows))
    return {
        "total_listed": len(rows),
        "fetched_this_run": fetched_new,
        "by_source": by_source,
        "by_split": by_split,
        "errors": errors,
        "list_path": str(list_path),
        "cache_dir": str(cache_dir),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--sources",
        default="bias_in_bios,loc_ofp,global_voices,orcid_global",
        help="Comma-separated list of sources to fetch.",
    )
    ap.add_argument("--bias-per-occ", type=int, default=3)
    ap.add_argument("--loc-count", type=int, default=36)
    ap.add_argument("--bls-count", type=int, default=24)
    ap.add_argument("--gv-per-region", type=int, default=4)
    ap.add_argument("--orcid-per-country", type=int, default=4)
    ap.add_argument("--delay-s", type=float, default=1.2)
    ap.add_argument("--list-path", type=Path, default=DEFAULT_LIST_PATH)
    ap.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)
    srcs = tuple(s.strip() for s in args.sources.split(",") if s.strip())
    res = fetch_all_mundane(
        list_path=args.list_path,
        cache_dir=args.cache_dir,
        sources=srcs,
        bias_per_occ=args.bias_per_occ,
        loc_count=args.loc_count,
        bls_count=args.bls_count,
        gv_per_region=args.gv_per_region,
        orcid_per_country=args.orcid_per_country,
        delay_s=args.delay_s,
        force=args.force,
    )
    print(json.dumps(res, indent=2, sort_keys=True))
    return 0 if not res["errors"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
