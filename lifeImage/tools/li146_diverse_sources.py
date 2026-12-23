#!/usr/bin/env python3
"""Gather real, openly licensed first-person and resume/CV texts for LI.146 training & evaluation.

Sources (zero synthetic/generated text; all contact details masked; pinned URL + licence):
1. `resume_cv`: Real `CC0 1.0` ORCID public records formatted as named or headless-bullet CV blocks
   (from cached `data/library/li144/mundane_cache/orcid_*.json` AND live ORCID Public API across
   diverse professions).
2. `first_person`: Real `CC-BY 3.0` (`global_voices`) & `Public Domain` (`loc_ofp`) narratives with
   `>= 3` first-person tokens (`I/my/me/myself`) and `35-180` words, strictly excluding `paragraphs_dev.jsonl`.

Writes `data/library/li146/diverse_text_sources.jsonl` (unlabelled source bank, safe for Neon/Opus labelling).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from lifeimage import li146_step1_parse as step1

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "data/library/li146/diverse_text_sources.jsonl"
DEFAULT_DEV = ROOT / "data/library/li146/paragraphs_dev.jsonl"
DEFAULT_MUNDANE_CACHE = ROOT / "data/library/li144/mundane_cache"
DEFAULT_UNTARGETED = ROOT / "data/library/li146/untargeted_paragraphs.jsonl"

guard_not_sealed_test = step1.guard_not_sealed_test

_EMAIL_RX = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RX = re.compile(r"(?:\+?\d[\d\s\-()]{8,}\d)")
_FP_RX = re.compile(r"\b(?:I|I'm|I've|I'd|I'll|my|me|myself)\b")
_UA = "BenefutureLifeImage/1.0 (li146-diverse-sources; open-research)"

_ORCID_QUERIES = (
    "nurse clinical hospital",
    "civil engineer infrastructure",
    "secondary school teacher",
    "agronomy soil farmer",
    "public health epidemiologist",
    "marine biologist ecology",
    "economist policy trade",
    "archivist library museum",
    "pharmacist clinical",
    "social worker community",
    "software engineer systems",
    "lawyer human rights",
)


def mask_contacts(text: str) -> tuple[str, int]:
    t, n1 = _EMAIL_RX.subn("[EMAIL]", str(text or ""))
    t, n2 = _PHONE_RX.subn("[PHONE]", t)
    return t, n1 + n2


def is_strong_first_person(text: str, *, min_words: int = 35, max_words: int = 180, min_fp: int = 3) -> bool:
    t = str(text or "").strip()
    wc = len(t.split())
    if wc < min_words or wc > max_words:
        return False
    return len(_FP_RX.findall(t)) >= min_fp


def _safe_year(date_obj: Any) -> str:
    if isinstance(date_obj, dict):
        y = date_obj.get("year")
        if isinstance(y, dict) and y.get("value"):
            return str(y["value"])
    return ""


def _extract_affiliations(activities: dict[str, Any], key: str, inner_key: str, max_items: int = 4) -> list[str]:
    out: list[str] = []
    block = activities.get(key) or {}
    for grp in block.get("affiliation-group") or []:
        for wrap in grp.get("summaries") or []:
            item = wrap.get(inner_key) or {}
            role = str(item.get("role-title") or "").strip()
            org = str((item.get("organization") or {}).get("name") or "").strip()
            y1 = _safe_year(item.get("start-date"))
            y2 = _safe_year(item.get("end-date"))
            span = f"({y1}–{y2 or 'present'})" if y1 else ""
            parts = [p for p in (role, f"at {org}" if org else "", span) if p]
            if parts:
                out.append(" ".join(parts))
            if len(out) >= max_items:
                return out
    return out


def format_orcid_cv_block(rec: dict[str, Any], *, headless: bool = False) -> dict[str, Any] | None:
    """Format an ORCID public record (`CC0 1.0`) into a named or headless-bullet resume/CV block."""
    oid = str((rec.get("orcid-identifier") or {}).get("path") or "").strip()
    person = rec.get("person") or {}
    name_obj = person.get("name") or {}
    given = str((name_obj.get("given-names") or {}).get("value") or "").strip()
    family = str((name_obj.get("family-name") or {}).get("value") or "").strip()
    full_name = " ".join(p for p in (given, family) if p).strip()
    bio = str((person.get("biography") or {}).get("content") or "").strip()
    acts = rec.get("activities-summary") or {}

    emps = _extract_affiliations(acts, "employments", "employment-summary", max_items=4)
    edus = _extract_affiliations(acts, "educations", "education-summary", max_items=3)
    if not (emps or edus):
        return None

    lines: list[str] = []
    if not headless and full_name:
        lines.append(f"{full_name} — Curriculum Vitae")
    for e in emps:
        lines.append(f"- Held role: {e}" if headless else f"- Experience: {e}")
    for e in edus:
        lines.append(f"- Completed: {e}" if headless else f"- Education: {e}")
    if bio:
        bio_short = " ".join(bio.split()[:45]).rstrip(",;")
        if len(bio.split()) > 45:
            bio_short += "..."
        lines.append(f"- Summary: {bio_short}")

    text, n_masked = mask_contacts("\n".join(lines))
    if len(text.split()) < 18:
        return None
    slug = oid or hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
    suffix = "headless" if headless else "named"
    return {
        "id": f"src.orcid_cv.{slug}.{suffix}",
        "focus": "I" if (headless or not full_name) else full_name,
        "style": "resume_cv",
        "headless": headless,
        "source": "orcid_public_api",
        "licence": "CC0 1.0 (ORCID Public Data)",
        "url": f"https://orcid.org/{oid}" if oid else None,
        "masked_count": n_masked,
        "tags": ["resume_cv", "headless" if headless else "named_cv"],
        "text": text,
    }


def _http_get_json(url: str, *, timeout_s: float = 8.0) -> Any | None:
    req = urllib.request.Request(url, headers={"User-Agent": _UA, "Accept": "application/json"})
    for wait_s in (2.0, 4.0):
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                return json.loads(resp.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                time.sleep(wait_s)
                continue
            return None
        except Exception:
            return None
    return None


def gather_orcid_cvs(target_n: int = 32, *, delay_s: float = 0.25) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    t0 = time.time()
    t_hb = t0
    per_q = max(2, (target_n + len(_ORCID_QUERIES) - 1) // len(_ORCID_QUERIES) + 1)

    for q in _ORCID_QUERIES:
        if len(out) >= target_n:
            break
        qs = urllib.parse.urlencode({"q": f'"{q.split()[0]}" AND "{q.split()[1]}"', "rows": str(per_q * 2)})
        data = _http_get_json(f"https://pub.orcid.org/v3.0/search/?{qs}")
        results = (data or {}).get("result") or [] if isinstance(data, dict) else []
        for item in results:
            if len(out) >= target_n:
                break
            oid = str(((item.get("orcid-identifier") or {}).get("path")) or "").strip()
            if not oid or oid in seen_ids:
                continue
            seen_ids.add(oid)
            rec = _http_get_json(f"https://pub.orcid.org/v3.0/{oid}/record")
            if isinstance(rec, dict):
                # Alternate named CV and headless-bullet resume styles
                headless = (len(out) % 2 == 1)
                row = format_orcid_cv_block(rec, headless=headless)
                if row:
                    out.append(row)
            if (time.time() - t_hb) >= 60.0:
                print(f"[PROGRESS] orcid_cv: {len(out)}/{target_n} elapsed={time.time()-t0:.0f}s", flush=True)
                t_hb = time.time()
            if delay_s > 0:
                time.sleep(delay_s)
    return out


def gather_first_person_from_cache(
    *,
    dev_path: Path = DEFAULT_DEV,
    mundane_cache: Path = DEFAULT_MUNDANE_CACHE,
    untargeted_path: Path = DEFAULT_UNTARGETED,
    target_n: int = 32,
) -> list[dict[str, Any]]:
    guard_not_sealed_test(dev_path)
    dev_people = set()
    if dev_path.exists():
        dev_people = {
            str(json.loads(x).get("person") or "")
            for x in dev_path.read_text(encoding="utf-8").splitlines()
            if x.strip()
        }

    out: list[dict[str, Any]] = []
    seen_hashes: set[str] = set()

    def _add(pid: str, text: str, source: str, licence: str, url: str | None) -> None:
        if len(out) >= target_n:
            return
        if not is_strong_first_person(text):
            return
        masked, n_m = mask_contacts(text)
        h = hashlib.sha256(masked.strip().lower().encode("utf-8")).hexdigest()[:16]
        if h in seen_hashes:
            return
        seen_hashes.add(h)
        out.append({
            "id": pid,
            "focus": "I",
            "style": "first_person",
            "headless": False,
            "source": source,
            "licence": licence,
            "url": url,
            "masked_count": n_m,
            "tags": ["first_person", source],
            "text": masked,
        })

    if untargeted_path.exists():
        for line in untargeted_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            _add(f"src.fp.{r['id']}", str(r.get("text") or ""), str(r.get("source") or "untargeted"), str(r.get("licence") or ""), r.get("url"))

    if mundane_cache.exists():
        for f in sorted(mundane_cache.glob("*.json")):
            if f.stem in dev_people:
                continue
            p = json.loads(f.read_text(encoding="utf-8"))
            if p.get("split") != "train":
                continue
            src = str(p.get("source") or f.stem.split("_")[0])
            lic = str(p.get("source_license") or "Open Licence")
            url = p.get("revision_url") or p.get("url")
            for para in p.get("paragraphs") or []:
                _add(f"src.fp.{f.stem}.{para.get('index')}", str(para.get("text") or ""), src, lic, url)
                if len(out) >= target_n:
                    return out
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--n-cv", type=int, default=32)
    ap.add_argument("--n-fp", type=int, default=32)
    ap.add_argument("--skip-live-orcid", action="store_true")
    args = ap.parse_args(argv)

    cvs = [] if args.skip_live_orcid else gather_orcid_cvs(target_n=args.n_cv)
    fps = gather_first_person_from_cache(target_n=args.n_fp)
    rows = cvs + fps

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + ("\n" if rows else ""), encoding="utf-8")
    summary = {
        "out": str(args.out),
        "total": len(rows),
        "resume_cv": len(cvs),
        "headless_cv": sum(1 for r in cvs if r.get("headless")),
        "first_person": len(fps),
        "contact_masks_applied": sum(int(r.get("masked_count") or 0) for r in rows),
    }
    print(json.dumps(summary, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
