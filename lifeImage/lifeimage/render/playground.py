"""Local interactive Life Image playground backend and single-page UI (LI.2, LI.52, LI.53).

Serves the zoomable, inspectable circular basemap (MVT tiles in PMTiles v3 over HTTP Range requests)
with live composition of overlay patches: synthetic personas, organisations, public figures, built-in
credentials/milestones, Wave-1 event catalogue statements, and custom evidence rows, in both single
overlay mode and A-vs-B comparison mode.
"""
from functools import partial
from html import escape
from html.parser import HTMLParser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler
import json
import math
import os
import re
import ssl
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse
import urllib.error
import urllib.request

from jsonschema import Draft202012Validator

from .. import bf_bts_export as bts
from .. import depth as dp
from .. import document_ingest as di
from .. import levels as lv
from .. import neurosymbolic_extract as nx
from ..packs import is_sector
from ..fine.cards import is_fine, upstream as card_upstream
from . import basemap as bmod
from . import image as im
from . import interactive as it
from . import tiles as T
from . import tileview as V
from . import shape


def diff_ab_pixel(rgb_a, rgb_b):
    """Compose A and B RGB (0..255) onto a #808080 neutral gray disc.

    A values are halved and added; B values are halved and their complement subtracted
    (subtracting the chroma complement plus the neutral floor) so pure B red renders as
    dark red (#800000) rather than cyan.
    """
    r_a, g_a, b_a = rgb_a
    r_b, g_b, b_b = rgb_b
    m_b = max(r_b, g_b, b_b)
    n_b = min(r_b, g_b, b_b)
    return (
        max(0, min(255, int(round(128.0 + r_a * 0.5 - ((m_b - r_b) + n_b) * 0.5)))),
        max(0, min(255, int(round(128.0 + g_a * 0.5 - ((m_b - g_b) + n_b) * 0.5)))),
        max(0, min(255, int(round(128.0 + b_a * 0.5 - ((m_b - b_b) + n_b) * 0.5)))),
    )


def radial_band_label(r):
    """Map normalized radius r in [0, 1] to its human-readable LI.100 calibration band label."""
    if isinstance(r, bool) or not isinstance(r, (int, float)) or not math.isfinite(float(r)) or not 0.0 <= float(r) <= 1.0:
        raise ValueError(f"radius must be a finite number in [0, 1], not {r!r}")
    v = float(r)
    if v < 0.025:
        return "centre (universal)"
    if v <= 0.075:
        return "baby (0-2)"
    if v <= 0.175:
        return "school child (3-12)"
    if v <= 0.275:
        return "teen (13-19)"
    if v <= 0.70:
        return "adult (100%-5%)"
    if v <= 0.75:
        return "adult rare (5%-1%)"
    return "exceptional (top 1% -> unique)"


def _row_agency_meta(row):
    """Return (agency_str_or_empty, blue_pending_bool) without failing on pre-LI7a levels modules."""
    if hasattr(lv, "row_agency"):
        ag = lv.row_agency(row)
    else:
        layers = row.get("layers")
        ag = row.get("agency") or (layers.get("agency") if isinstance(layers, dict) else None)
    blue_pending = bool(ag == "producer" and any(m.get("rel") == "outcome" for m in row.get("memberships", [])))
    return (ag or ""), blue_pending


def _card_overlap(card):
    return sorted(((l["id"], l["weight"]) for l in card.get("links", []) if l.get("rel") == "overlap"), key=lambda p: (-p[1], p[0]))

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE_SCHEMA = json.loads((ROOT / "schemas" / "evidence.schema.json").read_text(encoding="utf-8"))
_VALIDATOR = Draft202012Validator(EVIDENCE_SCHEMA)

BAND_MAGNITUDE = {
    "momentary": 0.08,
    "minutes": 0.14,
    "hours-day": 0.24,
    "weeks-months": 0.40,
    "years": 0.65,
    "lifetime-generations": 0.90,
}


_WIKI_TAIL_SECTION_RX = re.compile(
    r"\n==\s*(?:References|External links|See also|Further reading|Notes|Bibliography|Sources)\s*==.*$",
    re.S | re.I,
)
_WIKI_HEADING_RX = re.compile(r"^=+\s*(.*?)\s*=+$", re.M)
_WIKI_NUM_CITE_RX = re.compile(r"\[\d+\]")
_WIKI_CITE_RX = re.compile(r"\[(?:citation needed|note \d+|[a-z])\]", re.I)
_WIKI_SKIP_HEADINGS = frozenset({"references", "external links", "see also", "further reading", "notes", "bibliography", "sources"})


class _WikiParagraphParser(HTMLParser):
    """Extract clean paragraphs and headings from Wikipedia parse HTML while tagging `<sup class='reference'>` as `[CITED]`."""

    def __init__(self):
        super().__init__()
        self.blocks = []
        self._buf = []
        self._in_block = False
        self._skip_depth = 0
        self._sup_cite = False
        self._stop = False

    def handle_starttag(self, tag, attrs):
        if self._stop:
            return
        attr_map = dict(attrs)
        cls = str(attr_map.get("class") or "")
        if self._skip_depth > 0:
            self._skip_depth += 1
            return
        if tag in ("table", "style", "script", "noscript") or any(k in cls for k in ("infobox", "navbox", "reflist", "mw-editsection", "sidebar", "metadata")):
            self._skip_depth = 1
            return
        if tag == "sup" and "reference" in cls:
            self._sup_cite = True
            return
        if tag in ("p", "h2", "h3", "li") and not self._in_block:
            self._in_block = tag
            self._buf = []

    def handle_endtag(self, tag):
        if self._stop:
            return
        if self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if tag == "sup" and self._sup_cite:
            self._sup_cite = False
            if self._in_block:
                self._buf.append(" [CITED]")
            return
        if self._in_block == tag:
            txt = re.sub(r"\s+", " ", "".join(self._buf)).strip()
            txt = _WIKI_CITE_RX.sub("", txt).strip()
            txt = re.sub(r"([.!?])\s*\[CITED\]", r" [CITED]\1", txt)
            if tag in ("h2", "h3"):
                clean_h = txt.rstrip(":").strip()
                if clean_h.lower() in _WIKI_SKIP_HEADINGS:
                    self._stop = True
                elif clean_h:
                    self.blocks.append(f"{clean_h}:")
            elif txt and len(txt) > 20:
                self.blocks.append(txt)
            self._in_block = False
            self._buf = []

    def handle_data(self, data):
        if self._stop or self._skip_depth > 0 or self._sup_cite:
            return
        if self._in_block:
            self._buf.append(data)


def _clean_wikipedia_extract(text):
    cleaned = _WIKI_TAIL_SECTION_RX.sub("", str(text or ""))
    cleaned = _WIKI_HEADING_RX.sub(r"\1:", cleaned)
    cleaned = _WIKI_NUM_CITE_RX.sub(" [CITED]", cleaned)
    cleaned = _WIKI_CITE_RX.sub("", cleaned)
    cleaned = re.sub(r"([.!?])\s*\[CITED\]", r" [CITED]\1", cleaned)
    return re.sub(r"\n{3,}", "\n\n", cleaned).strip()


def _default_https_opener():
    cafile = (
        os.environ.get("SSL_CERT_FILE")
        or next(
            (str(p) for p in (Path.home() / ".config/certs/macos-keychain-ca.pem", Path("/etc/ssl/cert.pem")) if p.exists()),
            None,
        )
    )
    if cafile:
        ctx = ssl.create_default_context(cafile=cafile)
        return urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
    return urllib.request.build_opener()


def fetch_wikipedia_page(query, *, opener=None, timeout=20):
    """Fetch article text from Wikipedia Action API (`action=parse` preserving citations, or `query.pages` extract)."""
    lang, title = parse_wikipedia_target(query)
    api_url = (
        f"https://{lang}.wikipedia.org/w/api.php"
        f"?action=parse&prop=text&redirects=1&format=json&page={quote(title)}"
    )
    req = urllib.request.Request(api_url, headers={"User-Agent": "LifeImagePlayground/1.0"})
    op = opener or _default_https_opener()
    with op.open(req, timeout=int(timeout)) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "parse" in data:
        parse_obj = data["parse"] or {}
        html_str = ((parse_obj.get("text") or {}).get("*")) or ""
        parser = _WikiParagraphParser()
        parser.feed(html_str)
        extract = "\n\n".join(parser.blocks).strip()
        final_title = str(parse_obj.get("title") or title).strip()
    elif "error" in data:
        raise ValueError(f"Wikipedia page not found: {title!r} ({data['error'].get('info', 'missing')}).")
    else:
        pages = ((data.get("query") or {}).get("pages") or {})
        if not pages:
            raise ValueError(f"Wikipedia returned no page results for {title!r}.")
        page = next(iter(pages.values()))
        if int(page.get("pageid") or -1) < 0 or page.get("missing") is not None:
            raise ValueError(f"Wikipedia page not found: {title!r}.")
        extract = _clean_wikipedia_extract(page.get("extract") or "")
        final_title = str(page.get("title") or title).strip()
    if not extract:
        raise ValueError(f"Wikipedia page {final_title!r} has empty extract text.")
    return {
        "lang": lang,
        "title": final_title,
        "url": f"https://{lang}.wikipedia.org/wiki/{quote(final_title.replace(' ', '_'))}",
        "text": extract,
    }

_LEVELS_AGENCY_MAP = {
    "producer": "producer",
    "participant": "participant",
    "beneficiary": "beneficiary",
    "subject": "subject",
    "affected": "affected",
    "consumer": "beneficiary",
    "victim": "affected",
    "perpetrator": "affected",
    "investigator": "participant",
}


def parse_wikipedia_target(query):
    """Parse a Wikipedia URL or page title into `(lang, title)`."""
    raw = str(query or "").strip()
    if not raw:
        raise ValueError("Enter a Wikipedia URL or page name.")
    if raw.startswith(("http://", "https://")) or "wikipedia.org/" in raw:
        url = raw if raw.startswith(("http://", "https://")) else f"https://{raw}"
        u = urlparse(url)
        host = (u.netloc or "").lower()
        if not (host == "wikipedia.org" or host.endswith(".wikipedia.org")):
            raise ValueError(f"Unsupported URL host {host!r}; expected a wikipedia.org URL or page name.")
        parts = [p for p in host.split(".") if p not in ("www", "m", "mobile")]
        lang = parts[0] if len(parts) >= 3 and parts[0] not in ("wikipedia", "org") else "en"
        title = ""
        if u.path.startswith("/wiki/"):
            title = unquote(u.path[len("/wiki/"):]).split("#", 1)[0]
        else:
            qs = parse_qs(u.query)
            if qs.get("title"):
                title = unquote(qs["title"][0]).split("#", 1)[0]
        title = title.replace("_", " ").strip()
        if not title:
            raise ValueError("Could not extract a Wikipedia page title from URL.")
        return lang, title
    return "en", raw.replace("_", " ").strip()


def split_li146_paragraphs(text, *, max_words=180, max_paragraphs=25):
    """Split arbitrary prose/Wikipedia text into clean paragraph chunks for LI.146 extraction."""
    raw_paras = [p.strip() for p in re.split(r"\n\s*\n+", str(text or "").strip()) if p.strip()]
    if not raw_paras:
        raw_paras = [str(text or "").strip()] if str(text or "").strip() else []
    chunks = []
    for p in raw_paras:
        words = p.split()
        if len(words) < 6:
            continue
        if len(words) <= max_words:
            chunks.append(p)
        else:
            sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", p) if s.strip()]
            buf = []
            buf_w = 0
            for s in sents:
                sw = len(s.split())
                if buf and buf_w + sw > max_words:
                    chunks.append(" ".join(buf))
                    buf = [s]
                    buf_w = sw
                else:
                    buf.append(s)
                    buf_w += sw
            if buf:
                chunks.append(" ".join(buf))
        if len(chunks) >= max_paragraphs:
            break
    return chunks[:max_paragraphs]


def li146_acts_to_rows(rec, *, entity, entity_kind="person", source="wikipedia", valid_time="2026-01-01"):
    """Convert an LI.146 extracted paragraph record into playground-compatible evidence rows."""
    out = []
    kind = "organisation" if entity_kind == "organisation" else "person"
    for act in rec.get("acts") or []:
        if act.get("actor") != "focus":
            continue
        rels = act.get("relations") or {}
        dw = act.get("domain_weights") or {}
        dc = act.get("domain_confidences") or {}
        mems = []
        for rel in ("form", "content", "outcome"):
            for dom in rels.get(rel) or []:
                w = float(dw.get(dom, 0.8) or 0.8)
                if w > 0:
                    mems.append({"domain": dom, "rel": rel, "weight": round(w, 6)})
        if not mems:
            continue
        raw_ag = str(act.get("agency") or "participant").strip().lower()
        status = str(act.get("status") or "occurred").strip().lower()
        tier = "claimed" if status == "claimed" else "attested"
        act_conf = float(act.get("confidence") or 0.78)
        dom_confs = [float(dc[m["domain"]]) for m in mems if m["domain"] in dc]
        conf = round(max(0.05, min(0.99, (sum(dom_confs) / len(dom_confs)) if dom_confs else act_conf)), 4)
        span = str(act.get("span") or "").strip() or str(act.get("verb") or "")
        out.append({
            "entity": entity,
            "entity_kind": kind,
            "channel": "positive",
            "sign": 1,
            "relation": "causal",
            "revoked": False,
            "tier": tier,
            "production": "produced" if raw_ag == "producer" else "consumed",
            "confidence": conf,
            "magnitude": round(max(0.2, min(1.0, 0.35 + 0.55 * conf)), 4),
            "valid_time": valid_time,
            "record_time": "2026-12-30",
            "memberships": mems,
            "provenance": {"source": source, "span": span},
        })
    return out


def _compute_parse_pct(stage, done, total):
    """Map (stage, done, total) onto a strictly monotonic determinate percentage in [0, 100]."""
    d = max(0, int(done or 0))
    t = max(1, int(total or 1))
    frac = min(1.0, d / t)
    if stage == "starting":
        return 2
    if stage == "fetching":
        return 5 + round(7 * frac)
    if stage == "loading_model":
        return 14 + round(8 * frac)
    if stage == "splitting":
        return 23 + round(2 * frac)
    if stage == "extracting":
        return 25 + round(70 * frac)
    if stage == "normalizing":
        return 96
    if stage == "done":
        return 100
    return 0


def _bts_record_to_row(bts_rec, *, entity):
    """Convert a 4-layer BTS record into a playground-compatible evidence row."""
    dm = bts_rec.get("domain_memberships") or {}
    mems = []
    for rel, lst in dm.items():
        if rel not in ("form", "content", "outcome"):
            continue
        for item in lst:
            mems.append({
                "domain": item["domain_id"],
                "rel": rel,
                "weight": float(item["weight"]),
            })
    if not mems:
        return None
    parts = bts_rec.get("participants") or []
    raw_ag = parts[0].get("agency", "participant") if parts else "participant"
    ag = _LEVELS_AGENCY_MAP.get(raw_ag, "participant")
    rp = bts_rec.get("rarity_and_provenance") or {}
    links = bts_rec.get("event_links") or {}
    vt = links.get("valid_time")
    valid_time = vt.strip() if isinstance(vt, str) and re.match(r"^\d{4}(?:-\d{2}(?:-\d{2})?)?$", vt.strip()) else "2026-01-01"
    tier = rp.get("tier") if rp.get("tier") in ("measured", "attested", "claimed") else "attested"
    conf = float(rp.get("confidence") or 0.75)
    row = {
        "entity": entity,
        "entity_kind": "person",
        "channel": "positive",
        "sign": 1,
        "relation": "causal",
        "revoked": False,
        "tier": tier,
        "production": "produced" if ag == "producer" else "consumed",
        "confidence": conf,
        "magnitude": round(max(0.2, min(1.0, 0.35 + 0.55 * conf)), 4),
        "valid_time": valid_time,
        "record_time": "2026-12-16",
        "memberships": mems,
        "provenance": {
            "source": (rp.get("sources") or [{}])[0].get("name", "wikipedia"),
            "span": bts_rec.get("statement") or str(links.get("source_span") or bts_rec.get("id")),
        },
    }
    if rp.get("depth") is not None:
        row["depth"] = float(rp["depth"])
        row["depth_basis"] = rp.get("depth_basis") if rp.get("depth_basis") in ("stated", "derived", "default") else "derived"
    return row


def _make_row(entity, domain_or_list, channel_kind, tier, magnitude, valid_time, source, span, basemap_version, entity_kind="person"):
    """Build a schema-valid Life Image evidence row for a credential, event, or custom patch."""
    if isinstance(domain_or_list, str):
        domains = [domain_or_list]
    else:
        domains = list(dict.fromkeys(domain_or_list))
    w = round(1.0 / len(domains), 6)
    weights = [w] * (len(domains) - 1) + [round(1.0 - w * (len(domains) - 1), 6)]

    if channel_kind == "prediction":
        ch, prod, tk, rel_type = "prediction", "produced", None, "agent"
        mems = [{"domain": d, "rel": "form", "weight": wt} for d, wt in zip(domains, weights)]
    elif channel_kind == "knowledge":
        ch, prod, tk, rel_type = "positive", "consumed", "knowing", "impacted"
        mems = [{"domain": d, "rel": "content", "weight": wt} for d, wt in zip(domains, weights)]
    elif channel_kind == "learning":
        ch, prod, tk, rel_type = "positive", "consumed", "knowing", "impacted"
        mems = lv.learning_memberships(domains)
    elif channel_kind == "expertise":
        ch, prod, tk, rel_type = "positive", "produced", "doing", "expert"
        mems = [{"domain": d, "rel": "form", "weight": wt} for d, wt in zip(domains, weights)]
    elif channel_kind == "impact":
        ch, prod, tk, rel_type = "positive", "produced", None, "agent"
        mems = [{"domain": d, "rel": "outcome", "weight": wt} for d, wt in zip(domains, weights)]
    elif channel_kind == "skill_impact":
        ch, prod, tk, rel_type = "positive", "produced", None, "agent"
        mems = (
            [{"domain": d, "rel": "form", "weight": wt} for d, wt in zip(domains, weights)]
            + [{"domain": d, "rel": "outcome", "weight": wt} for d, wt in zip(domains, weights)]
        )
    else:
        raise ValueError(f"unknown channel preset {channel_kind!r}")

    conf = {"claimed": 0.35, "attested": 0.78, "measured": 0.95}[tier]
    row = {
        "entity": entity,
        "entity_kind": entity_kind,
        "relation": rel_type,
        "memberships": mems,
        "basemap_version": basemap_version,
        "channel": ch,
        "sign": 1,
        "magnitude": float(magnitude),
        "valid_time": valid_time,
        "record_time": valid_time,
        "tier": tier,
        "confidence": conf,
        "provenance": {"source": source, "span": span},
        "revoked": False,
        "production": prod,
    }
    if tk is not None:
        row["test_kind"] = tk
    return row


def _credential_presets(by, version):
    """Curated sample credential and milestone patches over real basemap domain IDs."""
    specs = [
        {
            "id": "cred:phd-molbio",
            "label": "PhD in Molecular Biology (attested)",
            "summary": "6-year doctorate: research training, molecular biology, published findings",
            "rows": [
                _make_row("patch:phd-molbio", ["f.biology_molecular", "c.research_training"], "skill_impact", "attested", 0.85, "2024-06-01", "credential:phd", "Defended doctoral dissertation in molecular biology", version),
                _make_row("patch:phd-molbio", ["f.biology_cell"], "knowledge", "measured", 0.65, "2023-05-01", "credential:phd", "Passed doctoral qualifying examinations in cell biology", version),
            ],
        },
        {
            "id": "cred:clinical-md",
            "label": "Licensed Physician & Clinical Care (measured)",
            "summary": "Measured clinical practice, medicine science, patient outcomes",
            "rows": [
                _make_row("patch:clinical-md", ["c.medicine_science", "c.healthcare_work"], "skill_impact", "measured", 0.92, "2025-09-01", "credential:md", "Attested hospital clinical rotation and patient care outcomes", version),
            ],
        },
        {
            "id": "cred:claimed-ai-guru",
            "label": "Self-Claimed AI Breakthroughs (claimed prediction)",
            "summary": "High claimed potential with zero attested skill — showcases red grain",
            "rows": [
                _make_row("patch:claimed-ai-guru", ["c.ai_ml", "c.software_development"], "prediction", "claimed", 0.95, "2026-10-01", "credential:self-claim", "Claims ability to build frontier AI systems from scratch", version),
            ],
        },
        {
            "id": "cred:oss-maintainer",
            "label": "Open-Source Systems Maintainer (measured)",
            "summary": "Sustained software engineering output and community adoption impact",
            "rows": [
                _make_row("patch:oss-maintainer", ["c.software_development", "f.software"], "skill_impact", "measured", 0.80, "2026-08-01", "credential:oss", "Maintained core open-source library across 40 releases", version),
            ],
        },
        {
            "id": "cred:caregiver-10yr",
            "label": "10-Year Family Caregiver (attested)",
            "summary": "Parenting and eldercare outputs across household domains",
            "rows": [
                _make_row("patch:caregiver-10yr", ["c.parenting_young_children", "c.eldercare"], "skill_impact", "attested", 0.85, "2025-01-01", "credential:care", "Ten years of primary family childcare and eldercare", version),
            ],
        },
        {
            "id": "cred:master-craft",
            "label": "Master Building & Skilled Trades (attested)",
            "summary": "Building construction, skilled trades, and home repair",
            "rows": [
                _make_row("patch:master-craft", ["c.skilled_trades", "f.building_construction"], "skill_impact", "attested", 0.88, "2025-04-01", "credential:trade", "Completed master trades certification and 12 structural builds", version),
            ],
        },
        {
            "id": "cred:athletics-peak",
            "label": "Competitive Athletics Medalist (measured)",
            "summary": "Measured peak performance and training in athletics",
            "rows": [
                _make_row("patch:athletics-peak", ["c.sport_participation", "f.athletics_competitor"], "skill_impact", "measured", 0.95, "2024-08-01", "credential:sport", "National podium finish in track and field athletics", version),
            ],
        },
        {
            "id": "cred:civic-volunteer",
            "label": "Civic Organiser & Community Volunteer (attested)",
            "summary": "Grassroots volunteering, mutual aid, and civic participation",
            "rows": [
                _make_row("patch:civic-volunteer", ["c.volunteering", "f.civic_obligation_participation"], "skill_impact", "attested", 0.72, "2026-03-01", "credential:civic", "Organised neighbourhood mutual-aid food drives for 4 years", version),
            ],
        },
        {
            "id": "cred:finance-overclaim",
            "label": "Self-Assessed Finance & Trading Forecast (claimed)",
            "summary": "Knowledge consumed + over-claimed financial prediction (red + grain)",
            "rows": [
                _make_row("patch:finance-overclaim", ["c.finance_accounting", "c.personal_finance"], "knowledge", "claimed", 0.45, "2026-06-01", "credential:fin", "Read finance textbooks and market newsletters", version),
                _make_row("patch:finance-overclaim", ["c.finance_accounting"], "prediction", "claimed", 0.85, "2026-09-01", "credential:fin", "Forecasts outperforming benchmark equity portfolios", version),
            ],
        },
        {
            "id": "cred:learn-physics",
            "label": "Learning Physics (Learning + Physics)",
            "summary": "Studying physics leaves red imprints in both Learning (form) and Physics (content)",
            "rows": [
                {
                    "entity": "patch:learn-physics",
                    "entity_kind": "person",
                    "relation": "impacted",
                    "memberships": [
                        {"domain": "c.self_directed_learning", "rel": "form", "weight": 1.0},
                        {"domain": "c.physics", "rel": "content", "weight": 1.0},
                    ],
                    "basemap_version": version,
                    "channel": "positive",
                    "sign": 1,
                    "magnitude": 0.62,
                    "valid_time": "2026-09-15",
                    "record_time": "2026-09-15",
                    "tier": "attested",
                    "confidence": 0.82,
                    "provenance": {
                        "source": "credential:study",
                        "span": "Completed self-directed coursework and problem sets in classical and modern physics",
                    },
                    "revoked": False,
                    "production": "consumed",
                    "test_kind": "knowing",
                },
            ],
        },
        {
            "id": "cred:preschool-science",
            "label": "Preschool Science Explorer (core depth)",
            "summary": "Early childhood curiosity in Learning + Physics — sits near disc centre (LI.82, LI.83)",
            "rows": [
                {
                    "entity": "patch:preschool-science",
                    "entity_kind": "person",
                    "relation": "impacted",
                    "memberships": [
                        {"domain": "c.self_directed_learning", "rel": "form", "weight": 1.0},
                        {"domain": "c.physics", "rel": "content", "weight": 1.0},
                    ],
                    "basemap_version": version,
                    "channel": "positive",
                    "sign": 1,
                    "magnitude": 0.72,
                    "valid_time": "2026-09-01",
                    "record_time": "2026-09-01",
                    "tier": "attested",
                    "confidence": 0.85,
                    "provenance": {
                        "source": "credential:early-learning",
                        "span": "Preschool child exploring magnets and falling objects in science play",
                    },
                    "revoked": False,
                    "production": "consumed",
                    "test_kind": "knowing",
                    "depth": 0.08,
                    "depth_basis": "stated",
                },
            ],
        },
        {
            "id": "cred:frontier-physics",
            "label": "Frontier Physics Discovery (outer rim)",
            "summary": "Published novel physics breakthrough — sits near outer rim (LI.82)",
            "rows": [
                {
                    "entity": "patch:frontier-physics",
                    "entity_kind": "person",
                    "relation": "agent",
                    "memberships": [
                        {"domain": "c.physics", "rel": "form", "weight": 1.0},
                        {"domain": "c.physics", "rel": "outcome", "weight": 1.0},
                    ],
                    "basemap_version": version,
                    "channel": "positive",
                    "sign": 1,
                    "magnitude": 0.90,
                    "valid_time": "2026-10-01",
                    "record_time": "2026-10-01",
                    "tier": "measured",
                    "confidence": 0.95,
                    "provenance": {
                        "source": "credential:frontier",
                        "span": "Discovered new topological phase transition in experimental condensed-matter physics",
                    },
                    "revoked": False,
                    "production": "produced",
                    "test_kind": "doing",
                    "depth": 0.95,
                    "depth_basis": "stated",
                },
            ],
        },
    ]
    valid = []
    for s in specs:
        for r in s["rows"]:
            for m in r["memberships"]:
                if m["domain"] not in by:
                    raise ValueError(f"preset {s['id']} references missing domain {m['domain']}")
        valid.append(s)
    return valid


class PlaygroundState:
    """In-memory state for the Life Image local playground: basemap pyramids, entities, events, and composition."""

    def __init__(self, root=ROOT):
        self.root = Path(root)
        self.ctx = it.context(self.root)
        self.cards = self.ctx["cards"]
        self.by = self.ctx["by"]
        self.ents = self.ctx["ents"]
        self.asof = self.ctx["asof"]
        self.default_layout = bmod.TESSELLATION_V2_LAYOUT
        self.bm_default = bmod.build_tessellation_v2(self.root)
        self._bms = {bmod.DEFAULT_LAYOUT: self.ctx["bm"], self.default_layout: self.bm_default}
        self._pmtiles = {}
        self._children = {}
        for c in self.cards:
            for pid, w in card_upstream(c):
                self._children.setdefault(pid, []).append((c["id"], c["label"], round(w, 4)))
        for pid in self._children:
            self._children[pid].sort(key=lambda t: (t[1].lower(), t[0]))

        self._events = []
        self._events_by_id = {}
        for fname in ("catalogue_v1.jsonl", "catalogue_v1_heldout.jsonl"):
            p = self.root / "data" / "events" / fname
            if p.exists():
                for line in p.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        ev = json.loads(line)
                        self._events.append(ev)
                        self._events_by_id[ev["id"]] = ev

        self._presets = _credential_presets(self.by, self.bm_default.version)
        self._presets_by_id = {p["id"]: p for p in self._presets}
        self._meta_list = im.load_entities(self.root)
        self._syn_events = it._events(self.root)
        self._depth_profiles = bmod.load_depth_profiles(self.root)
        self._public_traces = {}
        self._clf = None
        self._clf_mtime = None
        self._local_prop_up = None
        self._local_prop_mtime = None
        self._li146_bundle = None
        self._li146_lock = threading.Lock()
        self._jobs = {}
        self._jobs_lock = threading.Lock()

    def _resolve_li146_adapters(self):
        """Resolve best local LI.146 Step 1 and Step 3 LoRA adapter directories if present."""
        base = self.root / "data" / "library" / "li146" / "lora_adapters"
        s1_pref = [
            ("li146_v5_step1_only", "0000150_adapters.safetensors"),
            ("li146_v4c_curated_blend", "0000300_adapters.safetensors"),
            ("li146_v3", "0000200_adapters.safetensors"),
        ]
        s3_pref = [
            ("li146_v5_step3_only", "0000100_adapters.safetensors"),
            ("li146_v5_step3_only", "0000200_adapters.safetensors"),
            ("li146_v4a_shuffled_7k", "0000150_adapters.safetensors"),
            ("li146_v4b_gold_neon", "0000300_adapters.safetensors"),
        ]
        def _pick(prefs):
            for folder, ckpt in prefs:
                p = base / folder
                if (p / ckpt).exists() and (p / "adapter_config.json").exists():
                    return p, ckpt
                if (p / "adapters.safetensors").exists() and (p / "adapter_config.json").exists():
                    return p, "adapters.safetensors"
            return None, None
        return _pick(s1_pref), _pick(s3_pref)

    def li146_engine(self):
        """Lazy-load the updated LI.146 dual-adapter MLX extractor + GraniteShortlister once."""
        with self._li146_lock:
            if self._li146_bundle is not None:
                return self._li146_bundle
            import tempfile
            from lifeimage import li146_extractor as ext
            from lifeimage import li146_step1_parse as step1

            graph_path = ext.DEFAULT_GRAPH_PATH if ext.DEFAULT_GRAPH_PATH.exists() else ext.DEFAULT_FALLBACK_GRAPH
            graph = step1.load_domain_graph(graph_path)
            shortlister = ext.GraniteShortlister(graph)
            reranker = None
            try:
                reranker = ext.CrossEncoderReranker("BAAI/bge-reranker-v2-m3")
            except Exception:
                reranker = None
            id_map = json.loads(ext.DEFAULT_ID_MAP_PATH.read_text(encoding="utf-8")) if ext.DEFAULT_ID_MAP_PATH.exists() else None
            (s1_dir, s1_ckpt), (s3_dir, s3_ckpt) = self._resolve_li146_adapters()

            def _materialize(adir, ckpt):
                if adir is None:
                    return None
                if ckpt == "adapters.safetensors":
                    return adir
                tmp = Path(tempfile.mkdtemp(prefix=f"pg_li146_{adir.name}_"))
                (tmp / "adapters.safetensors").symlink_to((adir / ckpt).resolve())
                (tmp / "adapter_config.json").symlink_to((adir / "adapter_config.json").resolve())
                return tmp

            s1_path = _materialize(s1_dir, s1_ckpt)
            s3_path = _materialize(s3_dir, s3_ckpt)
            engine = ext.SharedMLXEngine(
                model_name=ext.DEFAULT_MODEL,
                adapter_path=s1_path,
                step3_adapter_path=s3_path,
            )
            label = f"li146:{s1_dir.name}/{s1_ckpt}" if s1_dir else "li146:base"
            if s3_dir:
                label += f"+{s3_dir.name}/{s3_ckpt}"
            if reranker is not None:
                label += "+bge"
            self._li146_bundle = {
                "graph": graph,
                "shortlister": shortlister,
                "reranker": reranker,
                "engine": engine,
                "id_map": id_map,
                "label": label,
            }
            return self._li146_bundle

    def latest_classifier(self):
        """Return a cached NeurosymbolicClassifier backed by the latest local_loop model or full bank."""
        model_path = self.root / "data" / "library" / "local_loop" / "extractor_model.joblib"
        if model_path.exists():
            mt = model_path.stat().st_mtime
            if self._clf is None or self._clf_mtime != mt:
                self._clf = nx.NeurosymbolicClassifier.load(model_path)
                self._clf_mtime = mt
            return self._clf
        if self._clf is None:
            self._clf = nx.NeurosymbolicClassifier(self.root).fit()
            self._clf_mtime = None
        return self._clf

    def _local_proposal_upstreams(self):
        """Map local proposed domain_ids to their coarse upstream weights for basemap rendering."""
        prop_path = self.root / "data" / "library" / "local_loop" / "domain_proposals_local.jsonl"
        if not prop_path.exists():
            return {}
        mt = prop_path.stat().st_mtime
        if self._local_prop_up is None or self._local_prop_mtime != mt:
            mapping = {}
            for line in prop_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                did = row.get("domain_id")
                up = row.get("upstream")
                if did and isinstance(up, dict) and up:
                    mapping[did] = {k: float(v) for k, v in up.items() if k in self.by and float(v) > 0}
            self._local_prop_up = mapping
            self._local_prop_mtime = mt
        return self._local_prop_up

    def _normalize_extracted_row(self, row, rec, basemap_version):
        """Map any non-basemap local domain IDs in memberships onto their basemap upstream domains."""
        local_up = self._local_proposal_upstreams()
        rec_up = rec.get("upstream") if isinstance(rec.get("upstream"), dict) else {}
        merged = {}
        for m in row.get("memberships") or []:
            dom = m.get("domain")
            rel = m.get("rel", "form")
            w = float(m.get("weight") or 0.0)
            if not dom or w <= 0:
                continue
            if dom in self.by:
                merged[(dom, rel)] = merged.get((dom, rel), 0.0) + w
                continue
            ups = local_up.get(dom) or {k: float(v) for k, v in rec_up.items() if k in self.by and float(v) > 0}
            if ups:
                tot = sum(ups.values()) or 1.0
                for pid, pw in ups.items():
                    merged[(pid, rel)] = merged.get((pid, rel), 0.0) + w * (pw / tot)
        if not merged:
            return None
        mems = [{"domain": d, "rel": r, "weight": round(min(1.0, wt), 6)} for (d, r), wt in sorted(merged.items())]
        out = dict(row)
        out["basemap_version"] = basemap_version
        out["memberships"] = mems
        self.validate_row(out)
        return out

    def _ingest_text_to_result(
        self,
        *,
        text,
        subject,
        doc_type="biography",
        entity_kind="person",
        use_llm=False,
        extractor="auto",
        li146_runner=None,
        url=None,
        lang="en",
        require_citations_for_attested=False,
        on_progress=None,
    ):
        ent_kind = "organisation" if entity_kind == "organisation" else "person"
        chosen_ext = str(extractor or "auto").strip().lower()
        if chosen_ext not in ("li146", "classifier", "auto"):
            chosen_ext = "auto"

        if chosen_ext == "li146" or (chosen_ext == "auto" and li146_runner is not None):
            if on_progress is not None:
                on_progress("splitting", 0, 1, "Splitting text into paragraphs...")
            chunks = split_li146_paragraphs(text)
            total = max(1, len(chunks))
            slug = re.sub(r"[^a-z0-9]+", "_", subject.lower()).strip("_") or "subject"
            src_name = "wikipedia" if url else "pasted_text"
            ver = self.bm_default.version
            valid_rows = []
            extracted_count = 0
            splitter_label = "li146_paragraphs"

            if li146_runner is None:
                if on_progress is not None:
                    on_progress("loading_model", 0, 1, "Loading LI.146 dual-adapter MLX extractor...")
                bundle = self.li146_engine()
                from lifeimage import li146_extractor as ext
                splitter_label = bundle["label"]
                def _run_one(para_row):
                    rec, _ = ext.extract_paragraph(
                        para_row,
                        graph=bundle["graph"],
                        shortlister=bundle["shortlister"],
                        step1_backend=bundle["engine"].step1_backend,
                        step3_backend=bundle["engine"].step3_backend,
                        id_map=bundle["id_map"],
                        use_prestep=True,
                        reranker=bundle.get("reranker"),
                        top_k=15,
                    )
                    return rec
            else:
                splitter_label = "li146_custom"
                _run_one = li146_runner

            for idx, chunk in enumerate(chunks, 1):
                if on_progress is not None:
                    on_progress("extracting", idx - 1, total, f"Extracting paragraph {idx}/{total} ({subject})...")
                para_row = {
                    "id": f"pg.{slug}.p{idx}",
                    "focus": subject,
                    "entity_kind": ent_kind,
                    "text": chunk,
                }
                try:
                    rec = _run_one(para_row)
                except (json.JSONDecodeError, ValueError):
                    continue
                extracted_count += len(rec.get("acts") or [])
                for raw_row in li146_acts_to_rows(rec, entity=slug, entity_kind=ent_kind, source=src_name):
                    normed = self._normalize_extracted_row(raw_row, rec, ver)
                    if normed is not None:
                        normed["entity_kind"] = ent_kind
                        valid_rows.append(normed)
                if on_progress is not None:
                    on_progress("extracting", idx, total, f"Extracted paragraph {idx}/{total} ({len(valid_rows)} events)")

            if on_progress is not None:
                on_progress("normalizing", 1, 1, "Mapping extracted events onto basemap...")
            return {
                "title": subject,
                "url": url,
                "lang": lang,
                "subject": subject,
                "entity_kind": ent_kind,
                "extractor": "li146",
                "text_chars": len(text),
                "splitter": splitter_label,
                "filter_stats": {"paragraphs": len(chunks)},
                "kept_count": len(chunks),
                "rejected_count": 0,
                "extracted_count": extracted_count,
                "bts_count": len(valid_rows),
                "proposed_domains_count": 0,
                "basemap_version": ver,
                "rows": valid_rows,
                "events_preview": [
                    {
                        "statement": (r.get("provenance") or {}).get("span", ""),
                        "domains": [m["domain"] for m in r.get("memberships", [])],
                        "production": r.get("production", ""),
                        "tier": r.get("tier", ""),
                    }
                    for r in valid_rows[:12]
                ],
            }

        backend = None
        if use_llm:
            from tools import local_runner as lr
            backend = lr.OpenAiCompatBackend("http://127.0.0.1:8080/v1")

        if on_progress is not None:
            on_progress("loading_model", 0, 1, "Loading latest bank classifier...")
        clf = self.latest_classifier()
        doc_res = di.ingest_document_to_lifeimage(
            text,
            subject=subject,
            doc_type=doc_type,
            splitter="auto",
            classifier=clf,
            backend=backend,
            use_llm=use_llm,
            cards=self.cards,
            bm=self.bm_default,
            out_dir=None,
            on_progress=on_progress,
            require_citations_for_attested=require_citations_for_attested,
        )
        if on_progress is not None:
            on_progress("normalizing", 0, 1, "Mapping extracted events onto basemap...")
        ver = self.bm_default.version
        valid_rows = []
        for rec in doc_res["extracted"]:
            if rec.get("band") == "abstain":
                continue
            b_rec = bts.event_to_bts_record(rec)
            ev_row = _bts_record_to_row(b_rec, entity=doc_res["slug"])
            if ev_row is None:
                continue
            ev_row["entity_kind"] = ent_kind
            normed = self._normalize_extracted_row(ev_row, rec, ver)
            if normed is not None:
                normed["entity_kind"] = ev_row["entity_kind"]
                valid_rows.append(normed)
        return {
            "title": subject,
            "url": url,
            "lang": lang,
            "subject": subject,
            "entity_kind": ent_kind,
            "extractor": "classifier",
            "text_chars": len(text),
            "splitter": doc_res["splitter"],
            "filter_stats": doc_res["filter_stats"],
            "kept_count": len(doc_res["kept"]),
            "rejected_count": len(doc_res["rejected"]),
            "extracted_count": len(doc_res["extracted"]),
            "bts_count": len(valid_rows),
            "proposed_domains_count": doc_res["proposed_domains_count"],
            "basemap_version": ver,
            "rows": valid_rows,
            "events_preview": [
                {
                    "statement": (r.get("provenance") or {}).get("span", ""),
                    "domains": [m["domain"] for m in r.get("memberships", [])],
                    "production": r.get("production", ""),
                    "tier": r.get("tier", ""),
                }
                for r in valid_rows[:12]
            ],
        }

    def parse_wikipedia(self, payload, *, fetcher=None, on_progress=None, li146_runner=None):
        """Fetch a Wikipedia URL or page title, split + extract with latest bank, and return basemap rows."""
        if not isinstance(payload, dict):
            raise ValueError("payload must be a JSON object")
        query = str(payload.get("query") or "").strip()
        if not query:
            raise ValueError("Enter a Wikipedia URL or page name.")
        doc_type = str(payload.get("doc_type") or "biography").strip()
        if doc_type not in ("biography", "resume", "prospectus"):
            doc_type = "biography"
        use_llm = bool(payload.get("use_llm", False))
        extractor = str(payload.get("extractor") or "auto").strip().lower()

        if on_progress is not None:
            on_progress("fetching", 0, 1, f"Fetching Wikipedia page {query!r}...")
        page = fetcher(query) if fetcher is not None else fetch_wikipedia_page(query)
        if on_progress is not None:
            on_progress("fetching", 1, 1, f"Fetched {page['title']!r} ({len(page['text'])} chars).")
        return self._ingest_text_to_result(
            text=page["text"],
            subject=page["title"],
            doc_type=doc_type,
            use_llm=use_llm,
            extractor=extractor,
            li146_runner=li146_runner,
            url=page["url"],
            lang=page["lang"],
            require_citations_for_attested=True,
            on_progress=on_progress,
        )

    def parse_text(self, payload, *, on_progress=None, li146_runner=None):
        """Split + extract arbitrary pasted text for a given subject using latest bank & basemap."""
        if not isinstance(payload, dict):
            raise ValueError("payload must be a JSON object")
        subject = str(payload.get("subject") or "").strip()
        text = str(payload.get("text") or "").strip()
        if not subject:
            raise ValueError("Enter a subject name.")
        if not text:
            raise ValueError("Paste text to parse.")
        doc_type = str(payload.get("doc_type") or "biography").strip()
        if doc_type not in ("biography", "resume", "prospectus"):
            doc_type = "biography"
        use_llm = bool(payload.get("use_llm", False))
        extractor = str(payload.get("extractor") or "auto").strip().lower()
        entity_kind = "organisation" if str(payload.get("entity_kind") or "person").strip().lower() == "organisation" else "person"
        return self._ingest_text_to_result(
            text=text,
            subject=subject,
            doc_type=doc_type,
            entity_kind=entity_kind,
            use_llm=use_llm,
            extractor=extractor,
            li146_runner=li146_runner,
            url=None,
            lang="en",
            require_citations_for_attested=False,
            on_progress=on_progress,
        )

    def parse_text_multi_subject(self, payload, *, on_progress=None, li146_runner=None):
        """Parse pasted text for multiple comma-separated subjects (or auto-detected PERSON/ORG spans) and return per-subject results."""
        if not isinstance(payload, dict):
            raise ValueError("payload must be a JSON object")
        text = str(payload.get("text") or "").strip()
        if not text:
            raise ValueError("Paste text to parse.")
        raw_subjects = payload.get("subjects")
        subjects: list[str] = []
        if isinstance(raw_subjects, str):
            subjects = [s.strip() for s in raw_subjects.split(",") if s.strip()]
        elif isinstance(raw_subjects, list):
            subjects = [str(s).strip() for s in raw_subjects if str(s).strip()]
        if not subjects:
            subject_hint = str(payload.get("subject") or "").strip()
            if subject_hint and "," in subject_hint:
                subjects = [s.strip() for s in subject_hint.split(",") if s.strip()]
            elif subject_hint:
                subjects = [subject_hint]
            else:
                from lifeimage import li146_prestep as prestep
                seen: set[str] = set()
                for sp in prestep.extract_person_org_spans(text, ""):
                    nm = str(sp.get("text") or "").strip()
                    if nm and nm.lower() not in seen:
                        seen.add(nm.lower())
                        subjects.append(nm)
                subjects = subjects[:6]
        if not subjects:
            raise ValueError("Enter one or more comma-separated subject names.")
        doc_type = str(payload.get("doc_type") or "biography").strip()
        if doc_type not in ("biography", "resume", "prospectus"):
            doc_type = "biography"
        entity_kind = "organisation" if str(payload.get("entity_kind") or "person").strip().lower() == "organisation" else "person"
        use_llm = bool(payload.get("use_llm", False))
        extractor = str(payload.get("extractor") or "auto").strip().lower()

        by_subject = {}
        n_subj = len(subjects)
        for idx, subj in enumerate(subjects):
            def _sub_prog(stage, done, total, msg, _idx=idx, _subj=subj):
                if on_progress is None:
                    return
                if stage == "extracting":
                    frac = (_idx + (done / max(1, total))) / n_subj
                    on_progress("extracting", round(frac * 100), 100, f"[{_subj}] {msg}")
                else:
                    on_progress(stage, done, total, msg)

            if on_progress is not None:
                on_progress("extracting", round((idx / n_subj) * 100), 100, f"Extracting for {subj} ({idx+1}/{n_subj})...")
            by_subject[subj] = self._ingest_text_to_result(
                text=text,
                subject=subj,
                doc_type=doc_type,
                entity_kind=entity_kind,
                use_llm=use_llm,
                extractor=extractor,
                li146_runner=li146_runner,
                url=None,
                lang="en",
                require_citations_for_attested=False,
                on_progress=_sub_prog,
            )
        active = subjects[0]
        base = dict(by_subject[active])
        base["subjects"] = subjects
        base["active_subject"] = active
        base["by_subject"] = by_subject
        return base

    def start_parse_job(self, kind, payload, *, fetcher=None, li146_runner=None):
        """Start an async parse job (`wikipedia`, `text`, or `multi_subject`) with strictly monotonic determinate `pct`."""
        if kind not in ("wikipedia", "text", "multi_subject"):
            raise ValueError(f"unknown parse job kind {kind!r}")
        job_id = uuid.uuid4().hex[:12]
        t0 = time.monotonic()
        with self._jobs_lock:
            self._jobs[job_id] = {
                "job_id": job_id,
                "kind": kind,
                "state": "running",
                "stage": "starting",
                "done": 0,
                "total": 1,
                "pct": 2,
                "message": "Starting...",
                "started_at": t0,
                "elapsed_s": 0.0,
                "result": None,
                "error": None,
            }

        def _prog(stage, done, total, msg):
            with self._jobs_lock:
                j = self._jobs.get(job_id)
                if j:
                    j["stage"] = stage
                    j["done"] = int(done)
                    j["total"] = max(1, int(total))
                    new_pct = _compute_parse_pct(stage, done, total)
                    j["pct"] = max(int(j.get("pct") or 0), min(99, new_pct))
                    j["message"] = str(msg)
                    j["elapsed_s"] = round(time.monotonic() - t0, 1)

        def _worker():
            try:
                if kind == "wikipedia":
                    res = self.parse_wikipedia(payload, fetcher=fetcher, on_progress=_prog, li146_runner=li146_runner)
                elif kind == "multi_subject":
                    res = self.parse_text_multi_subject(payload, on_progress=_prog, li146_runner=li146_runner)
                else:
                    res = self.parse_text(payload, on_progress=_prog, li146_runner=li146_runner)
                with self._jobs_lock:
                    j = self._jobs[job_id]
                    j["state"] = "done"
                    j["stage"] = "done"
                    j["done"] = j["total"]
                    j["pct"] = 100
                    j["message"] = f"Done ({res['bts_count']} events)."
                    j["elapsed_s"] = round(time.monotonic() - t0, 1)
                    j["result"] = res
            except Exception as exc:
                with self._jobs_lock:
                    j = self._jobs[job_id]
                    j["state"] = "error"
                    j["stage"] = "error"
                    j["elapsed_s"] = round(time.monotonic() - t0, 1)
                    j["error"] = str(exc)

        threading.Thread(target=_worker, daemon=True).start()
        return {"job_id": job_id, "state": "running", "stage": "starting", "pct": 2}

    def get_parse_job(self, job_id):
        with self._jobs_lock:
            j = self._jobs.get(job_id)
            if j is None:
                raise KeyError(f"unknown parse job {job_id!r}")
            out = dict(j)
            if out["state"] == "running":
                out["elapsed_s"] = round(time.monotonic() - out["started_at"], 1)
            out.pop("started_at", None)
            return out

    def basemap(self, layout=None):
        layout = layout or self.default_layout
        if layout not in bmod.LAYOUTS:
            raise KeyError(f"unknown layout {layout!r}")
        if layout not in self._bms:
            self._bms[layout] = bmod.build_v0(self.root, layout=layout)
        return self._bms[layout]

    def pmtiles_bytes(self, layout=None):
        layout = layout or self.default_layout
        if layout not in bmod.LAYOUTS:
            raise KeyError(f"unknown layout {layout!r}")
        if layout not in self._pmtiles:
            bm = self.basemap(layout)
            pre = self.root / "data" / "tiles" / "basemap.pmtiles"
            if pre.exists():
                data = pre.read_bytes()
                if T.PMTiles(data).metadata.get("basemap") == bm.version:
                    self._pmtiles[layout] = data
                    return data
            pyr = T.build_pyramid(bm)
            self._pmtiles[layout] = T.pmtiles_bytes(pyr)
        return self._pmtiles[layout]

    def validate_row(self, row):
        if not isinstance(row, dict):
            raise ValueError("evidence row must be a JSON object")
        errs = sorted(_VALIDATOR.iter_errors(row), key=lambda e: list(e.path))
        if errs:
            raise ValueError(f"invalid evidence row: {errs[0].message}")
        for m in row["memberships"]:
            if m["domain"] not in self.by:
                raise ValueError(f"unknown domain id {m['domain']!r}")
        return row

    def _trace_for(self, patch):
        if isinstance(patch, dict) and patch.get("type") == "public":
            eid = patch.get("id")
            if eid not in self._public_traces:
                self._public_traces[eid] = bmod.read_jsonl(self.root / f"data/public/{eid}.trace.jsonl")
            return self._public_traces[eid]
        return None

    def _with_reasons(self, rows, trace=None):
        """Return shallow copies of evidence rows with guaranteed human-readable plaintext `reason` lines."""
        out = []
        for i, r in enumerate(rows):
            reason = r.get("reason")
            if not reason:
                tr = trace[i] if trace and i < len(trace) else None
                span = str(r.get("provenance", {}).get("span") or "").strip()
                if tr is None and span and not span.startswith("ev:") and not re.fullmatch(r"L\d+", span):
                    reason = span
                else:
                    reason = it.row_reason(r, self.by, self._syn_events, tr)
            out.append({**r, "reason": reason})
        return out

    def resolve_patch(self, patch, basemap_version=None):
        """Resolve a patch spec dict into `(rows, patch_label, asof_date)`."""
        if not isinstance(patch, dict):
            raise ValueError("patch must be an object")
        ptype = patch.get("type")
        ver = basemap_version or self.bm_default.version

        if ptype == "all_humanity":
            return [], patch.get("label") or "All Humanity (composite)", None

        if ptype in ("person", "org", "public"):
            eid = patch.get("id")
            if eid not in self.ents:
                raise ValueError(f"unknown entity {eid!r}")
            ent = self.ents[eid]
            meta = next((m for m in self._meta_list if m["id"] == eid), None)
            label = patch.get("label") or (meta["label"] if meta else eid)
            return ent["rows"], label, self.asof.get(eid)

        if ptype == "credential":
            cid = patch.get("id")
            if cid not in self._presets_by_id:
                raise ValueError(f"unknown credential preset {cid!r}")
            preset = self._presets_by_id[cid]
            return preset["rows"], patch.get("label") or preset["label"], "2026-11-24"

        if ptype == "event":
            ev_id = patch.get("id")
            if ev_id not in self._events_by_id:
                raise ValueError(f"unknown catalogue event {ev_id!r}")
            ev = self._events_by_id[ev_id]
            ch = patch.get("channel") or ("impact" if ev.get("harm") else "expertise")
            tier = patch.get("tier") or "attested"
            mag = float(patch.get("magnitude") if patch.get("magnitude") is not None else BAND_MAGNITUDE.get(ev["scale_band"], 0.3))
            date = patch.get("date") or "2026-10-01"
            row = _make_row(f"event:{ev_id}", ev["field_hints"], ch, tier, mag, date, f"catalogue:{ev_id}", ev["text"], ver)
            self.validate_row(row)
            label = patch.get("label") or f"Event {ev_id}: {ev['text'][:48]}"
            return [row], label, "2026-11-24"

        if ptype == "custom":
            dom = patch.get("domain")
            if not dom or dom not in self.by:
                raise ValueError(f"unknown domain id {dom!r}")
            ch = patch.get("channel") or "expertise"
            tier = patch.get("tier") or "claimed"
            mag = float(patch.get("magnitude") if patch.get("magnitude") is not None else 0.45)
            date = patch.get("date") or "2026-11-01"
            label = (patch.get("label") or f"Custom {dom}").strip()
            row = _make_row("custom:playground", [dom], ch, tier, mag, date, "playground:custom", label, ver)
            self.validate_row(row)
            return [row], label, "2026-11-24"

        if ptype == "rows":
            raw_rows = patch.get("rows")
            if not isinstance(raw_rows, list) or not raw_rows:
                raise ValueError("rows patch requires a non-empty list of evidence rows")
            checked = [self.validate_row(r) for r in raw_rows]
            return checked, patch.get("label") or f"JSON patch ({len(checked)} rows)", patch.get("asof")

        raise ValueError(f"unknown patch type {ptype!r}")

    def _analyse_patches(self, patches, basemap_version):
        analyses = []
        patch_labels = []
        total_rows = 0
        for p in patches:
            rows, label, asof = self.resolve_patch(p, basemap_version)
            total_rows += len(rows)
            member = {"id": label, "name": label, "kind": p.get("type", "patch"), "asof": asof, "rows": self._with_reasons(rows, self._trace_for(p))}
            analyses.append(it.analyse(self.ctx, member))
            patch_labels.append(label)
        return analyses, patch_labels, total_rows

    def _attach_disclosure(self, lf, disclosure, analyses=None, levels=None):
        out = dict(lf)
        out["disclosure"] = disclosure
        if disclosure == "none":
            return out
        out["labels"] = {i: self.by[i]["label"] for i in sorted(self.by)}
        out["parents"] = {
            i: [l["id"] for l in sorted((l for l in self.by[i]["links"] if l["rel"] == "upstream"), key=lambda l: (-l["weight"], l["id"]))]
            for i in sorted(self.by)
        }
        if disclosure == "full" and analyses:
            contrib = it.contributions(analyses, levels)
            ev_rows = {}
            for mi, a in enumerate(analyses):
                pname = a["member"]["name"]
                for ri, _one in a["singles"]:
                    r = a["member"]["rows"][ri]
                    direct = {m["domain"] for m in r["memberships"]}
                    reason = r.get("reason") or it.row_reason(r, self.by, self._syn_events)
                    mems = [
                        {
                            "id": m["domain"],
                            "l": self.by[m["domain"]]["label"],
                            "r": m["rel"],
                            "w": round(float(m["weight"]), 4),
                        }
                        for m in r["memberships"]
                        if m["domain"] in self.by
                    ]
                    if r.get("depth") is not None:
                        d_val = float(r["depth"])
                        d_basis = r.get("depth_basis", "stated")
                    else:
                        comp = dp.composite_event_depth(
                            str(reason or r["provenance"].get("span", "")),
                            counts=r.get("counts"),
                            extractor_guess=r.get("extractor_depth"),
                            memberships=r["memberships"],
                            cards=self.cards,
                            profiles=self._depth_profiles,
                        )
                        d_val = float(comp["depth"])
                        d_basis = comp["basis"]
                    ag_val, blue_pend = _row_agency_meta(r)
                    for d, v in contrib[(mi, ri)].items():
                        if is_sector(self.by[d]):
                            continue
                        item = {
                            "t": reason,
                            "k": r["tier"],
                            "d": r["valid_time"],
                            "rt": r.get("record_time", r["valid_time"]),
                            "c": it._channels(r),
                            "ch": r["channel"],
                            "prod": lv.production(r),
                            "agency": ag_val,
                            "blue_pending": blue_pend,
                            "tk": r.get("test_kind") or "",
                            "rel": r["relation"],
                            "mag": round(float(r["magnitude"]), 4),
                            "conf": round(float(r["confidence"]), 3),
                            "depth": round(d_val, 4),
                            "depth_basis": d_basis,
                            "radial_band": radial_band_label(d_val),
                            "src": r["provenance"].get("source", ""),
                            "span": r["provenance"].get("span", ""),
                            "m": mems,
                            "v": {k: round(x, 4) for k, x in sorted(v.items())},
                            "patch": pname,
                        }
                        if d not in direct:
                            item["b"] = 1
                        ev_rows.setdefault(d, []).append(item)
            for d, lst in ev_rows.items():
                lst.sort(key=lambda x: (-sum(x["v"].values()), x["d"], x["t"]))
                ev_rows[d] = lst[:40]
            out["rows"] = dict(sorted(ev_rows.items()))
        return out

    def compose(self, payload):
        """Compose overlay patches (single mode) or A-vs-B comparison views on the chosen layout and disclosure."""
        if not isinstance(payload, dict):
            raise ValueError("request body must be a JSON object")
        layout = payload.get("layout") or self.default_layout
        bm = self.basemap(layout)
        mode = payload.get("mode") or "overlay"
        if mode not in ("overlay", "compare"):
            raise ValueError(f"unknown mode {mode!r}")
        disclosure = payload.get("disclosure") or "full"
        if disclosure not in V.DISCLOSURES:
            raise ValueError(f"unknown disclosure {disclosure!r}")

        patches_a = payload.get("patches") or []
        analyses_a, labels_a, count_a = self._analyse_patches(patches_a, bm.version)

        if mode == "overlay":
            all_h = any(p.get("type") == "all_humanity" for p in patches_a)
            ev_data = {"events": [], "points": [], "hit_px": int(lv.gv.governed("tessellation.point_hit_px"))}
            if all_h:
                levels = {"solid": {i: {"red": 1.0, "green": 1.0, "blue": 1.0, "saturation": 1.0} for i in self.by}, "claimed": {}}
                nb = int(lv.gv.governed("tessellation.radial_bins"))
                radial = {"bins": nb, "solid": {i: [[1.0, 1.0, 1.0, 1.0] for _ in range(nb)] for i in self.by}, "claimed": {}}
            elif analyses_a:
                levels = it.levels_from_raw(it.sum_raw([a["raw"] for a in analyses_a]))
                all_rows_a = [r for a in analyses_a for r in a["member"]["rows"]]
                annotated_rows = [{**r, "_patch": a["member"]["name"]} for a in analyses_a for r in a["member"]["rows"]]
                radial = lv.radial_channel_levels(all_rows_a, self.cards, profiles=self._depth_profiles)
                ev_data = lv.event_points(annotated_rows, self.cards, bm, profiles=self._depth_profiles)
                for ev in ev_data["events"]:
                    ev["radial_band"] = radial_band_label(ev["depth"])
                    ev["agency"] = ev.get("agency", "")
                    ev["blue_pending"] = bool(ev.get("blue_pending", False))
            else:
                levels = {"solid": {}, "claimed": {}}
                radial = {"bins": int(lv.gv.governed("tessellation.radial_bins")), "solid": {}, "claimed": {}}
            title = " + ".join(labels_a) if labels_a else "Bare basemap (no patches)"
            lf = T.check_levels_ids(self._attach_disclosure(T.levels_file(levels, bm.version, title), disclosure, analyses_a, levels), set(self.by))
            lf["radial"] = radial
            lf["all_humanity"] = bool(all_h)
            lf["points"] = ev_data["points"]
            lf["hit_px"] = ev_data["hit_px"]
            lf["events"] = ev_data["events"] if disclosure == "full" else []
            totals = {k: round(v, 3) for k, v in T.luminosity_totals(lf).items()}
            return {
                "mode": "overlay",
                "layout": layout,
                "basemap": bm.version,
                "disclosure": disclosure,
                "levels": lf,
                "stats": {
                    "lit_domains": len(lf["ids"]),
                    "total_rows": count_a,
                    "patch_count": len(patches_a),
                    "patch_labels": labels_a,
                    "luminosity": totals,
                },
            }

        patches_b = payload.get("compare_b") or []
        analyses_b, labels_b, count_b = self._analyse_patches(patches_b, bm.version)
        lv_a = it.levels_from_raw(it.sum_raw([a["raw"] for a in analyses_a])) if analyses_a else {"solid": {}, "claimed": {}}
        lv_b = it.levels_from_raw(it.sum_raw([a["raw"] for a in analyses_b])) if analyses_b else {"solid": {}, "claimed": {}}
        cmp_sets = it.compare_levels(lv_a, lv_b)
        title_a = " + ".join(labels_a) if labels_a else "Set A (empty)"
        title_b = " + ".join(labels_b) if labels_b else "Set B (empty)"
        def _enrich_view(lf, analyses):
            nb = int(lv.gv.governed("tessellation.radial_bins"))
            if analyses:
                all_rows = [r for a in analyses for r in a["member"]["rows"]]
                ann_rows = [{**r, "_patch": a["member"]["name"]} for a in analyses for r in a["member"]["rows"]]
                rad = lv.radial_channel_levels(all_rows, self.cards, profiles=self._depth_profiles)
                ev_d = lv.event_points(ann_rows, self.cards, bm, profiles=self._depth_profiles)
                for ev in ev_d["events"]:
                    ev["radial_band"] = radial_band_label(ev["depth"])
                    ev["agency"] = ev.get("agency", "")
                    ev["blue_pending"] = bool(ev.get("blue_pending", False))
            else:
                rad = {"bins": nb, "solid": {}, "claimed": {}}
                ev_d = {"events": [], "points": [], "hit_px": int(lv.gv.governed("tessellation.point_hit_px"))}
            lf["radial"] = rad
            lf["points"] = ev_d["points"]
            lf["hit_px"] = ev_d["hit_px"]
            lf["events"] = ev_d["events"] if disclosure == "full" else []
            return lf

        view_a = _enrich_view(self._attach_disclosure(T.levels_file(lv_a, bm.version, title_a), disclosure, analyses_a, lv_a), analyses_a)
        view_b = _enrich_view(self._attach_disclosure(T.levels_file(lv_b, bm.version, title_b), disclosure, analyses_b, lv_b), analyses_b)
        views = {
            "a": view_a,
            "b": view_b,
            "overlap": self._attach_disclosure(T.levels_file(cmp_sets["overlap"], bm.version, "Overlap"), "summary" if disclosure == "full" else disclosure),
            "a_only": self._attach_disclosure(T.levels_file(cmp_sets["a_only"], bm.version, f"Only {title_a}"), "summary" if disclosure == "full" else disclosure),
            "b_only": self._attach_disclosure(T.levels_file(cmp_sets["b_only"], bm.version, f"Only {title_b}"), "summary" if disclosure == "full" else disclosure),
        }
        return {
            "mode": "compare",
            "layout": layout,
            "basemap": bm.version,
            "disclosure": disclosure,
            "views": views,
            "stats": {
                "lit_a": len(views["a"]["ids"]),
                "lit_b": len(views["b"]["ids"]),
                "lit_overlap": len(views["overlap"]["ids"]),
                "total_rows": count_a + count_b,
                "labels_a": labels_a,
                "labels_b": labels_b,
            },
        }

    def domain_detail(self, domain_id, layout=None):
        if domain_id not in self.by:
            raise KeyError(f"unknown domain {domain_id!r}")
        card = self.by[domain_id]
        bm = self.basemap(layout)
        sl = bm.slices.get(domain_id) or bm.fine.get(domain_id)
        ring = "sector" if is_sector(card) else ("fine" if is_fine(card) else "field")
        parents = [{"id": pid, "label": self.by[pid]["label"], "weight": round(w, 4)} for pid, w in card_upstream(card) if pid in self.by]
        children = [{"id": cid, "label": lab, "weight": w} for cid, lab, w in self._children.get(domain_id, [])]
        overlaps = [{"id": oid, "label": self.by[oid]["label"], "weight": round(w, 4)} for oid, w in _card_overlap(card) if oid in self.by]
        return {
            "id": domain_id,
            "label": card["label"],
            "ring": ring,
            "description": card.get("description", ""),
            "aliases": card.get("aliases", []),
            "axes": card.get("axes"),
            "radius": card.get("radius"),
            "anchors": card.get("anchors", {}),
            "parents": parents,
            "children": children,
            "overlaps": overlaps[:15],
            "profile": sl.profile if sl else None,
            "slice": {
                "start": round(sl.start, 4),
                "width": round(sl.width, 4),
                "r0": round(sl.r0, 4),
                "r1": round(sl.r1, 4),
                "pressure": round(sl.pressure, 6),
                "axes_angle": round(sl.axes_angle, 3),
                "source": sl.source,
            } if sl else None,
        }

    def search_events(self, q="", sector="", band="", harm=None, limit=40):
        ql = (q or "").strip().lower()
        out = []
        for ev in self._events:
            if sector and ev["sector_hint"] != sector:
                continue
            if band and ev["scale_band"] != band:
                continue
            if harm is not None and bool(ev["harm"]) != bool(harm):
                continue
            if ql and ql not in ev["text"].lower() and not any(ql in f.lower() for f in ev["field_hints"]):
                continue
            out.append({
                "id": ev["id"],
                "text": ev["text"],
                "scale_band": ev["scale_band"],
                "span_band": ev["span_band"],
                "sector_hint": ev["sector_hint"],
                "field_hints": ev["field_hints"],
                "harm": ev["harm"],
                "source": ev["source"],
            })
            if len(out) >= limit:
                break
        return {"total_corpus": len(self._events), "count": len(out), "events": out}

    def catalog(self):
        personas = [
            {
                "id": m["id"],
                "label": m["label"],
                "archetype": m["archetype"],
                "calibration": m["calibration"],
                "rows": len(m["rows"]),
            }
            for m in self._meta_list if m["kind"] == "person"
        ]
        orgs = [
            {
                "id": m["id"],
                "label": m["label"],
                "archetype": m["archetype"],
                "calibration": m["calibration"],
                "rows": len(m["rows"]),
            }
            for m in self._meta_list if m["kind"] == "organisation"
        ]
        public = [
            {
                "id": m["id"],
                "label": m["label"],
                "archetype": m["archetype"],
                "rows": len(m["rows"]),
            }
            for m in self._meta_list if m["kind"] == "public"
        ]
        credentials = [
            {"id": p["id"], "label": p["label"], "summary": p["summary"], "rows": len(p["rows"])}
            for p in self._presets
        ]
        sectors = sorted(
            [{"id": c["id"], "label": c["label"]} for c in self.cards if is_sector(c)],
            key=lambda x: x["label"],
        )
        domains = sorted(
            [{"id": c["id"], "label": c["label"], "ring": "sector" if is_sector(c) else ("fine" if is_fine(c) else "field")} for c in self.cards],
            key=lambda x: (x["ring"], x["label"].lower()),
        )
        return {
            "layouts": ["tessellation_v2", "harmonious_v2", "tessellation_v1", "seriation_v1", "axes_v1", "seriation_v0", "axes_v0"],
            "default_layout": self.default_layout,
            "basemap_version": self.bm_default.version,
            "blur_sigma": round(shape.blur_sigma(shape.granularity(self.bm_default)), 6),
            "granularity": shape.granularity(self.bm_default),
            "personas": personas,
            "orgs": orgs,
            "public": public,
            "credentials": credentials,
            "sectors": sectors,
            "domains": domains,
            "event_count": len(self._events),
        }


def _parse_range(header, size):
    if not header or not header.startswith("bytes="):
        return None
    spec = header[6:].split(",", 1)[0].strip()
    if "-" not in spec:
        return None
    a, b = spec.split("-", 1)
    if a == "":
        n = int(b)
        start = max(0, size - n)
        end = size - 1
    else:
        start = int(a)
        end = int(b) if b else size - 1
    if start < 0 or end < start or start >= size:
        return "invalid"
    return start, min(end, size - 1)


def make_handler(state):
    """Build a ThreadingHTTPServer-compatible request handler bound to `state`."""

    class PlaygroundHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def _send_bytes(self, status, ctype, data, extra_headers=None):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def _send_json(self, status, obj):
            self._send_bytes(status, "application/json; charset=utf-8", json.dumps(obj, separators=(",", ":")).encode("utf-8"))

        def do_HEAD(self):
            self.do_GET()

        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path

            if path == "/" or path == "/index.html":
                self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", render_html().encode("utf-8"))
                return

            m_tile = re.fullmatch(r"/api/basemap/([A-Za-z0-9_.-]+)\.pmtiles", path)
            if m_tile:
                layout = m_tile.group(1)
                try:
                    data = state.pmtiles_bytes(layout)
                except KeyError:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": f"unknown layout {layout!r}"})
                    return
                size = len(data)
                rng = _parse_range(self.headers.get("Range"), size)
                if rng == "invalid":
                    self._send_bytes(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE, "text/plain", b"", {"Content-Range": f"bytes */{size}"})
                    return
                if rng is None:
                    self._send_bytes(HTTPStatus.OK, "application/octet-stream", data, {"Accept-Ranges": "bytes"})
                    return
                start, end = rng
                chunk = data[start:end + 1]
                self._send_bytes(
                    HTTPStatus.PARTIAL_CONTENT,
                    "application/octet-stream",
                    chunk,
                    {"Accept-Ranges": "bytes", "Content-Range": f"bytes {start}-{end}/{size}"},
                )
                return

            if path == "/api/catalog":
                self._send_json(HTTPStatus.OK, state.catalog())
                return

            if path == "/api/events":
                qs = parse_qs(parsed.query)
                q = qs.get("q", [""])[0]
                sec = qs.get("sector", [""])[0]
                band = qs.get("band", [""])[0]
                harm_raw = qs.get("harm", [""])[0]
                harm = True if harm_raw == "1" else (False if harm_raw == "0" else None)
                limit = max(1, min(100, int(qs.get("limit", ["40"])[0])))
                self._send_json(HTTPStatus.OK, state.search_events(q=q, sector=sec, band=band, harm=harm, limit=limit))
                return

            if path.startswith("/api/parse_status/"):
                job_id = unquote(path[len("/api/parse_status/"):])
                try:
                    self._send_json(HTTPStatus.OK, state.get_parse_job(job_id))
                except KeyError as exc:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
                return

            if path.startswith("/api/domain/"):
                did = unquote(path[len("/api/domain/"):])
                qs = parse_qs(parsed.query)
                layout = qs.get("layout", [state.default_layout])[0]
                try:
                    self._send_json(HTTPStatus.OK, state.domain_detail(did, layout=layout))
                except KeyError as exc:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"unknown route {path}"})

        def do_POST(self):
            parsed = urlparse(self.path)
            if parsed.path not in ("/api/compose", "/api/wikipedia", "/api/parse_text", "/api/parse_multi_subject", "/api/parse_start"):
                self._send_json(HTTPStatus.NOT_FOUND, {"error": f"unknown route {parsed.path}"})
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length) if length > 0 else b"{}"
                payload = json.loads(body.decode("utf-8"))
                if parsed.path == "/api/wikipedia":
                    res = state.parse_wikipedia(payload)
                elif parsed.path == "/api/parse_text":
                    res = state.parse_text(payload)
                elif parsed.path == "/api/parse_multi_subject":
                    res = state.parse_text_multi_subject(payload)
                elif parsed.path == "/api/parse_start":
                    kind = str(payload.get("kind") or "")
                    res = state.start_parse_job(kind, payload)
                else:
                    res = state.compose(payload)
                self._send_json(HTTPStatus.OK, res)
            except urllib.error.URLError as exc:
                self._send_json(HTTPStatus.BAD_GATEWAY, {"error": f"Wikipedia fetch failed: {exc.reason}"})
            except (ValueError, KeyError, json.JSONDecodeError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

    return PlaygroundHandler


_PLAYGROUND_CSS = """
:root {
  color-scheme: dark;
  --bg: #08090d;
  --panel: #11131b;
  --panel-alt: #171a25;
  --fg: #e8ecf4;
  --mut: #94a0b8;
  --line: #272c3d;
  --accent: #60a5fa;
  --red: #f55;
  --green: #4d4;
  --blue: #58f;
}
* { box-sizing: border-box; }
html, body {
  margin: 0;
  padding: 0;
  block-size: 100dvh;
  background: var(--bg);
  color: var(--fg);
  font: 13.5px/1.45 system-ui, -apple-system, sans-serif;
}
body.shell {
  display: grid;
  grid-template-columns: minmax(275px, 315px) minmax(0, 1fr) minmax(285px, 335px);
  grid-template-rows: auto minmax(0, 1fr);
  grid-template-areas:
    "header   header    header"
    "composer stage     inspector";
  overflow: clip;
}
header.topbar {
  grid-area: header;
  display: flex;
  align-items: safe center;
  flex-wrap: wrap;
  gap: .55rem .85rem;
  padding-block: .5rem;
  padding-inline: .9rem;
  background: var(--panel);
  border-block-end: 1px solid var(--line);
}
header.topbar h1 { font-size: 1rem; margin: 0; white-space: nowrap; }
.group { display: flex; align-items: center; gap: .45rem; flex-wrap: wrap; }
.search-wrap { position: relative; min-inline-size: 0; }
input, select, textarea, button {
  font: inherit;
  color: var(--fg);
  background: var(--bg);
  border: 1px solid var(--line);
  border-radius: 5px;
  padding: .28rem .5rem;
}
button { cursor: pointer; background: var(--panel-alt); }
button:hover { border-color: var(--accent); }
button.primary { background: #1e3a5f; border-color: #3b82f6; }
#search { inline-size: 15.5rem; max-inline-size: 55vw; }
#results {
  position: absolute;
  inset-block-start: 100%;
  inset-inline-start: 0;
  z-index: 20;
  inline-size: 100%;
  min-inline-size: 18rem;
  max-block-size: 17rem;
  overflow-y: auto;
  list-style: none;
  margin: .2rem 0 0;
  padding: 0;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 5px;
}
#results li { padding: .35rem .6rem; cursor: pointer; }
#results li:hover, #results li.on { background: #23283a; }
aside {
  min-inline-size: 0;
  min-block-size: 0;
  background: var(--panel);
  overflow-y: auto;
  scrollbar-gutter: stable;
  overscroll-behavior: contain;
  padding: .7rem .85rem;
}
aside.composer { grid-area: composer; border-inline-end: 1px solid var(--line); }
aside.inspector { grid-area: inspector; border-inline-start: 1px solid var(--line); }
aside h2 { font-size: .9rem; margin: 0 0 .5rem; color: var(--fg); }
aside h3 { font-size: .82rem; margin: .75rem 0 .35rem; color: var(--mut); text-transform: uppercase; letter-spacing: .04em; }
main.stage {
  grid-area: stage;
  position: relative;
  min-inline-size: 0;
  min-block-size: 0;
  background: #333;
}
canvas#c {
  display: block;
  inline-size: 100%;
  block-size: 100%;
  touch-action: none;
  cursor: grab;
}
.hud-bottom {
  position: absolute;
  inset-inline-start: .6rem;
  inset-block-end: .6rem;
  background: #08090dcc;
  border: 1px solid var(--line);
  padding: .2rem .55rem;
  border-radius: 5px;
  font-size: .75rem;
  color: var(--mut);
  pointer-events: none;
}
.hud-top {
  position: absolute;
  inset-inline-start: .6rem;
  inset-block-start: .6rem;
  display: flex;
  flex-wrap: wrap;
  gap: .35rem;
  z-index: 4;
}
.pill {
  display: inline-flex;
  align-items: center;
  gap: .35rem;
  padding: .18rem .5rem;
  background: var(--panel-alt);
  border: 1px solid var(--line);
  border-radius: 999px;
  font-size: .78rem;
}
.pill button { padding: 0 .25rem; border: 0; background: transparent; color: var(--mut); }
.pill button:hover { color: #fff; }
.pill-bar { display: flex; flex-wrap: wrap; gap: .35rem; margin-block: .4rem; }
details.drawer {
  border-block-start: 1px solid var(--line);
  padding-block: .45rem;
}
details.drawer summary {
  cursor: pointer;
  font-weight: 600;
  padding-block: .2rem;
  user-select: none;
}
.list-scroll {
  max-block-size: 14rem;
  overflow-y: auto;
  scrollbar-gutter: stable;
  overscroll-behavior: contain;
  margin-block-start: .35rem;
  display: grid;
  gap: .28rem;
}
.item-btn {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: .4rem;
  text-align: start;
  inline-size: 100%;
  padding: .3rem .45rem;
  background: var(--bg);
  font-size: .8rem;
}
.item-btn.active { border-color: var(--accent); background: #152238; }
.mut { color: var(--mut); font-size: .76rem; }
.bar-row { display: grid; grid-template-columns: 4.5rem 1fr 3rem; align-items: center; gap: .45rem; margin-block: .22rem; }
.bar-track { block-size: .5rem; background: #1d2130; border-radius: 99px; overflow: clip; }
.bar-fill { block-size: 100%; inline-size: var(--pct, 0%); background: var(--bar-col, var(--accent)); }
.sw { display: inline-block; inline-size: .75rem; block-size: .75rem; border-radius: 2px; vertical-align: -1px; margin-inline-end: .3rem; }
.row-card { border-block-start: 1px solid var(--line); padding-block: .22rem; font-size: .8rem; }
details.row-card > summary {
  list-style: none;
  cursor: pointer;
  padding: .25rem .2rem;
  border-radius: 4px;
  display: grid;
  grid-template-columns: auto 1fr;
  gap: .15rem .45rem;
  align-items: baseline;
}
details.row-card > summary:hover, details.row-card[open] > summary { background: #191d2b; }
details.row-card > summary::before {
  content: "▾";
  display: inline-block;
  color: var(--mut);
  rotate: -90deg;
  grid-row: 1 / span 3;
}
details.row-card[open] > summary::before { rotate: 0deg; }
@media (prefers-reduced-motion: no-preference) {
  details.row-card > summary::before { transition: rotate .16s ease-out; }
}
details.row-card .sum-meta { display: flex; flex-wrap: wrap; align-items: center; gap: .25rem; }
details.row-card .sum-text { font-weight: 600; color: var(--fg); }
details.row-card .sum-sub { color: var(--mut); font-size: .75rem; }
.row-detail {
  margin: .3rem 0 .25rem .95rem;
  padding: .4rem .5rem;
  background: #0c0e15;
  border: 1px solid var(--line);
  border-radius: 5px;
  display: grid;
  gap: .25rem;
  font-size: .75rem;
}
.row-kv { display: grid; grid-template-columns: 5.5rem 1fr; gap: .35rem; align-items: baseline; }
.row-kv > dt { color: var(--mut); margin: 0; }
.row-kv > dd { margin: 0; word-break: break-word; }
.tag { display: inline-block; padding: .05rem .35rem; background: #1d2334; border-radius: 4px; font-size: .72rem; color: #b8c7e0; margin-inline-end: .25rem; }
.field-grid { display: grid; gap: .38rem; margin-block-start: .4rem; }
.field-grid label { display: grid; gap: .15rem; font-size: .78rem; color: var(--mut); }
[popover] {
  background: var(--panel);
  color: var(--fg);
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: .8rem 1rem;
  max-inline-size: 24rem;
}
dialog#json-dialog {
  background: var(--panel);
  color: var(--fg);
  border: 1px solid var(--line);
  border-radius: 8px;
  inline-size: min(44rem, 94vw);
  padding: 1rem;
}
dialog#json-dialog::backdrop { background: #000a; }
textarea#json-text { inline-size: 100%; min-block-size: 13rem; font-family: ui-monospace, monospace; font-size: .78rem; }
.err { color: #f87171; font-size: .8rem; margin-block: .3rem; }
@media (max-width: 960px) {
  body.shell {
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: auto minmax(46dvh, 1fr) auto auto;
    grid-template-areas:
      "header"
      "stage"
      "composer"
      "inspector";
    overflow: auto;
  }
  aside { max-block-size: 38dvh; border-inline: 0; border-block-start: 1px solid var(--line); }
}
"""

_PLAYGROUND_JS = r"""
(function () {
  'use strict';
  const cv = document.getElementById('c');
  const ctx = cv.getContext('2d');
  const posEl = document.getElementById('pos');
  const infoEl = document.getElementById('info');
  const statsEl = document.getElementById('compose-stats');
  const activeEl = document.getElementById('active-patches');
  const cmpEl = document.getElementById('compare-bar');
  const errEl = document.getElementById('compose-err');
  const TILE = 256;
  const LAYERS = ['sector', 'aggregate', 'field', 'fine'];
  function diffPixel(rA, gA, bA, rB, gB, bB) {
    const mB = Math.max(rB, gB, bB);
    const nB = Math.min(rB, gB, bB);
    return [
      Math.max(0, Math.min(255, Math.round(128 + rA * 0.5 - ((mB - rB) + nB) * 0.5))),
      Math.max(0, Math.min(255, Math.round(128 + gA * 0.5 - ((mB - gB) + nB) * 0.5))),
      Math.max(0, Math.min(255, Math.round(128 + bA * 0.5 - ((mB - bB) + nB) * 0.5))),
    ];
  }
  const pg = window.__pg = { ready: false, idle: false, errors: [], selected: null, hover: null, selectedEvent: null, hoverEvent: null, litDomains: 0, eventPoints: 0, diffPixel };
  window.addEventListener('error', e => pg.errors.push(String(e.message)));
  window.addEventListener('unhandledrejection', e => pg.errors.push(String(e.reason)));

  let CAT = null;
  let LAYOUT = 'tessellation_v2';
  let SHAPE_MODE = 'points';
  let MODE = 'overlay';
  let CMP_VIEW = 'a';
  let DISCLOSURE = 'full';
  let GRID_ON = false;
  let BLUR_PX = 3;
  let BLUR_AUTO = true;  // LI.134: the default follows the governed rule (sigma in unit-disc units x pixels per unit); a manual move of the slider overrides it
  let BLUR_SIGMA = 0;
  let RINGS = { 0: true, 1: true, 2: true };
  let CH = { r: true, g: true, b: true, grain: true };
  let PATCHES = [];
  let COMPARE_B = [];
  let COMPOSED = null;
  let LV = null;
  let IDS = {};
  let META = null;
  let EXT = 1.0;
  let MAXZ = 6;
  let IDX = {};
  let ORD = null;
  let pm = null;
  const pmCache = new Map();
  const tiles = new Map();
  let W = 1, H = 1, DPR = 1;
  const cam = { wpx: 512, cx: 0.5, cy: 0.5 };
  let SEL = null, HOV = null, SEL_EV = null, HOV_EV = null, LAST_STACK = [], pending = 0, anim = false, drawQ = false;

  const rad = d => d * Math.PI / 180;
  const fitW = () => Math.min(W, H) * 0.92;
  const wmin = () => Math.min(W, H) * 0.45;
  const wmax = () => TILE * Math.pow(2, MAXZ + 3);
  const clampCam = () => {
    cam.wpx = Math.min(wmax(), Math.max(wmin(), cam.wpx));
    cam.cx = Math.min(1, Math.max(0, cam.cx));
    cam.cy = Math.min(1, Math.max(0, cam.cy));
  };
  const zoomOf = () => Math.log(cam.wpx / TILE) / Math.LN2;
  const origin = () => [cam.cx * cam.wpx - W / 2, cam.cy * cam.wpx - H / 2];
  const tileZ = () => Math.max(0, Math.min(MAXZ, Math.ceil(zoomOf() - 1e-9)));

  function viewTiles(z, ox, oy, w, h) {
    const n = Math.pow(2, z);
    const x0 = Math.max(0, Math.floor(ox / TILE)), x1 = Math.min(n - 1, Math.floor((ox + w - 1e-9) / TILE));
    const y0 = Math.max(0, Math.floor(oy / TILE)), y1 = Math.min(n - 1, Math.floor((oy + h - 1e-9) / TILE));
    const o = [];
    for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) o.push([x, y]);
    return o;
  }

  async function gunzip(buf) {
    const ds = new DecompressionStream('gzip');
    const r = new Response(new Blob([buf]).stream().pipeThrough(ds));
    return new Uint8Array(await r.arrayBuffer());
  }

  function tileId(z, x, y) {
    let acc = (Math.pow(4, z) - 1) / 3;
    for (let a = z - 1; a >= 0; a--) {
      const s = Math.pow(2, a), rx = (x & s) ? s : 0, ry = (y & s) ? s : 0;
      acc += ((3 * rx) ^ ry) * s;
      if (ry === 0) {
        if (rx !== 0) { x = s - 1 - x; y = s - 1 - y; }
        const t = x; x = y; y = t;
      }
    }
    return acc;
  }
  function readVar(b, o) {
    let n = 0, m = 1, c;
    do { c = b[o.i++]; n += (c & 127) * m; m *= 128; } while (c & 128);
    return n;
  }
  function parseDir(b) {
    const o = { i: 0 }, n = readVar(b, o), e = [];
    let last = 0;
    for (let i = 0; i < n; i++) { last += readVar(b, o); e.push({ id: last }); }
    for (let i = 0; i < n; i++) e[i].run = readVar(b, o);
    for (let i = 0; i < n; i++) e[i].len = readVar(b, o);
    for (let i = 0; i < n; i++) { const v = readVar(b, o); e[i].off = (v === 0 && i > 0) ? e[i - 1].off + e[i - 1].len : v - 1; }
    return e;
  }
  function PM(src) { this.src = src; this.dirs = new Map(); this.h = null; }
  PM.prototype.init = async function () {
    const b = await this.src(0, 16384);
    const d = new DataView(b.buffer, b.byteOffset, b.byteLength);
    const q = k => Number(d.getBigUint64(8 + 8 * k, true));
    this.h = { ro: q(0), rl: q(1), mo: q(2), ml: q(3), lo: q(4), ll: q(5), dofs: q(6), dl: q(7) };
    this.root = parseDir(await gunzip(b.subarray(this.h.ro, this.h.ro + this.h.rl)));
    return this;
  };
  PM.prototype.find = async function (z, x, y) {
    const id = tileId(z, x, y);
    let ents = this.root;
    for (let depth = 0; depth < 4; depth++) {
      let lo = 0, hi = ents.length - 1, hit = -1;
      while (lo <= hi) { const m = (lo + hi) >> 1; if (ents[m].id <= id) { hit = m; lo = m + 1; } else hi = m - 1; }
      if (hit < 0) return null;
      const e = ents[hit];
      if (e.run > 0) return id < e.id + e.run ? e : null;
      const key = e.off;
      if (!this.dirs.has(key)) this.dirs.set(key, parseDir(await gunzip(await this.src(this.h.lo + e.off, e.len))));
      ents = this.dirs.get(key);
    }
    return null;
  };
  PM.prototype.tile = async function (z, x, y) {
    const e = await this.find(z, x, y);
    if (!e) return null;
    return gunzip(await this.src(this.h.dofs + e.off, e.len));
  };
  PM.prototype.metadata = async function () {
    return JSON.parse(new TextDecoder().decode(await gunzip(await this.src(this.h.mo, this.h.ml))));
  };

  function decodeMVT(b) {
    const out = {}; let i = 0;
    const vr = () => { let n = 0, m = 1, c; do { c = b[i++]; n += (c & 127) * m; m *= 128; } while (c & 128); return n; };
    const layers = [];
    while (i < b.length) {
      const key = vr(), num = key >> 3, wt = key & 7;
      if (wt === 2) { const ln = vr(); if (num === 3) layers.push([i, i + ln]); i += ln; }
      else if (wt === 0) vr();
      else throw new Error('wire');
    }
    layers.forEach(r => {
      let name = '', j = r[0];
      const keys = [], vals = [], feats = [];
      const v2 = () => { let n = 0, m = 1, c; do { c = b[j++]; n += (c & 127) * m; m *= 128; } while (c & 128); return n; };
      while (j < r[1]) {
        const k = v2(), nn = k >> 3, w = k & 7;
        if (w === 2) {
          const l = v2(), s = j; j += l;
          if (nn === 1) name = new TextDecoder().decode(b.subarray(s, s + l));
          else if (nn === 3) keys.push(new TextDecoder().decode(b.subarray(s, s + l)));
          else if (nn === 4) {
            let p = s + 1, l2 = 0, m2 = 1, c2;
            do { c2 = b[p++]; l2 += (c2 & 127) * m2; m2 *= 128; } while (c2 & 128);
            vals.push(new TextDecoder().decode(b.subarray(p, p + l2)));
          } else if (nn === 2) feats.push([s, s + l]);
        } else if (w === 0) v2();
        else throw new Error('wire');
      }
      out[name] = feats.map(f => {
        let p = f[0]; const tags = [], geom = [];
        const v3 = () => { let n = 0, m = 1, c; do { c = b[p++]; n += (c & 127) * m; m *= 128; } while (c & 128); return n; };
        while (p < f[1]) {
          const k = v3(), n3 = k >> 3, w3 = k & 7;
          if (w3 === 2) {
            const l = v3(), e = p + l;
            if (n3 === 2) while (p < e) tags.push(v3());
            else if (n3 === 4) while (p < e) geom.push(v3());
            else p = e;
          } else v3();
        }
        const props = {};
        for (let t = 0; t < tags.length; t += 2) props[keys[tags[t]]] = vals[tags[t + 1]];
        const rings = []; let cur = null, x = 0, y = 0, g = 0;
        while (g < geom.length) {
          const cmd = geom[g] & 7, cnt = geom[g] >> 3; g++;
          if (cmd === 7) { rings.push(cur); cur = null; continue; }
          for (let c = 0; c < cnt; c++) {
            const dx = geom[g], dy = geom[g + 1]; g += 2;
            x += (dx >>> 1) ^ -(dx & 1); y += (dy >>> 1) ^ -(dy & 1);
            if (cmd === 1) cur = [];
            cur.push(x, y);
          }
        }
        return { tags: props, rings: rings };
      });
    });
    return out;
  }

  async function loadLayout(layout) {
    LAYOUT = layout;
    tiles.clear();
    ORD = null;
    if (pmCache.has(layout)) {
      const cached = pmCache.get(layout);
      pm = cached.pm; META = cached.meta;
    } else {
      const url = '/api/basemap/' + encodeURIComponent(layout) + '.pmtiles';
      let whole = null;
      const src = async (o, l) => {
        if (whole) return whole.subarray(o, o + l);
        const r = await fetch(url, { headers: { Range: 'bytes=' + o + '-' + (o + l - 1) } });
        const buf = new Uint8Array(await r.arrayBuffer());
        if (r.status === 200) { whole = buf; return buf.subarray(o, o + l); }
        return buf;
      };
      pm = await new PM(src).init();
      META = await pm.metadata();
      pmCache.set(layout, { pm, meta: META });
    }
    EXT = META.extent; MAXZ = META.maxzoom; IDX = META.index || {};
    schedule();
  }

  function getTile(z, x, y) {
    const k = z + '/' + x + '/' + y;
    let t = tiles.get(k);
    if (t) return t;
    t = { state: 0, data: null };
    tiles.set(k, t);
    pending++; pg.idle = false;
    pm.tile(z, x, y).then(
      b => { t.data = b ? decodeMVT(b) : null; t.state = 1; pending--; schedule(); },
      e => { t.state = 2; pending--; if (e) pg.errors.push(String(e)); schedule(); }
    );
    return t;
  }

  const clamp01 = x => Math.min(1, Math.max(0, x));
  function rgbv(v) {
    let c = [CH.r ? v[0] : 0, CH.g ? v[1] : 0, CH.b ? v[2] : 0];
    const t = v[3];
    if (t !== 1) { const g = (c[0] + c[1] + c[2]) / 3; c = c.map(x => g + t * (x - g)); }
    return c.map(x => Math.round(255 * clamp01(x)));
  }
  const colour = v => 'rgb(' + rgbv(v) + ')';
  const lin = c => { c /= 255; return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); };
  const enc = x => { x = clamp01(x); return Math.round(255 * (x <= 0.0031308 ? 12.92 * x : 1.055 * Math.pow(x, 1 / 2.4) - 0.055)); };
  const lit = v => v && ((CH.r && v[0]) || (CH.g && v[1]) || (CH.b && v[2]));
  function members(f) {
    if (!f._m) {
      if (!ORD) ORD = Object.keys(IDX).sort();
      f._m = f.tags.m.split(',').map(i => ORD[+i]);
      f._a = f.tags.a.split(',').map(x => x / 10000);
    }
    return f;
  }
  function fcol(f, L) {
    if (L !== 'aggregate') {
      const v = IDS[f.tags.id];
      return [lit(v) ? colour(v) : null, (v && CH.r && CH.grain) ? v[4] : 0];
    }
    members(f);
    const acc = [0, 0, 0];
    let cl = 0, any = false;
    for (let i = 0; i < f._m.length; i++) {
      const v = IDS[f._m[i]];
      if (!v) continue;
      if (CH.r && CH.grain) cl += f._a[i] * v[4];
      if (!lit(v)) continue;
      any = true;
      const c = rgbv(v);
      for (let j = 0; j < 3; j++) acc[j] += f._a[i] * lin(c[j]);
    }
    return [any ? 'rgb(' + acc.map(enc) + ')' : null, cl];
  }

  const sx = (zt, x, px) => (x + px / 4096) / Math.pow(2, zt) * cam.wpx - origin()[0];
  const sy = (zt, y, py) => (y + py / 4096) / Math.pow(2, zt) * cam.wpx - origin()[1];
  function pathOf(c, zt, x, y, rings) {
    c.beginPath();
    rings.forEach(r => {
      for (let i = 0; i < r.length; i += 2) {
        const X = sx(zt, x, r[i]), Y = sy(zt, y, r[i + 1]);
        if (i) c.lineTo(X, Y); else c.moveTo(X, Y);
      }
      c.closePath();
    });
  }

  let cl = null, gl = null, gc = null, clA = null, clB = null, clAB = null, clBB = null, clDiff = null;
  const GRID_STYLE = {
    0: ['rgba(148,163,184,0.34)', 1.15],
    1: ['rgba(148,163,184,0.18)', 0.75],
    2: ['rgba(148,163,184,0.12)', 0.55],
  };

  function profileFactor(r, prof) {
    if (!prof || SHAPE_MODE !== 'profile') return 1.0;
    const sh = prof.shape, ps = prof.params || {};
    if (sh === 'diamond') {
      const a = ps.a, m = ps.mode, b = ps.b;
      if (r <= a || r >= b) return 0.0;
      if (r < m) return m > a ? Math.max(0, Math.min(1, (r - a) / (m - a))) : 1.0;
      return b > m ? Math.max(0, Math.min(1, (b - r) / (b - m))) : 1.0;
    }
    if (sh === 'dual_bell') {
      const r0 = prof.r_min || 0, r1 = prof.r_max || 1, sp = Math.max(1e-9, r1 - r0);
      if (r <= r0 || r >= r1) return 0.0;
      const mu = ps.mu, sd = ps.sd, w = ps.w;
      const gmm = x => w[0] * Math.exp(-0.5 * Math.pow((x - mu[0]) / sd[0], 2)) / sd[0] + w[1] * Math.exp(-0.5 * Math.pow((x - mu[1]) / sd[1], 2)) / sd[1];
      let pk = prof._pk;
      if (!pk) {
        pk = 1e-9;
        for (let i = 0; i <= 40; i++) pk = Math.max(pk, gmm(r0 + sp * i / 40));
        prof._pk = pk;
      }
      const u = (r - r0) / sp, tap = Math.min(1, u / 0.06, (1 - u) / 0.06);
      return Math.min(1, gmm(r) / pk) * tap;
    }
    return 1.0;
  }

  function sliceBandPath(c, s, r0, r1) {
    const o = origin(), ppu = cam.wpx / (2 * EXT);
    const cx = 0.5 * cam.wpx - o[0], cy = 0.5 * cam.wpx - o[1];
    const R0 = r0 * ppu, R1 = r1 * ppu;
    c.beginPath();
    if (s[1] >= 359.999) {
      c.arc(cx, cy, R1, 0, Math.PI * 2, false);
      if (R0 > 0) { c.moveTo(cx + R0, cy); c.arc(cx, cy, R0, 0, Math.PI * 2, true); }
    } else {
      const a0 = -rad(s[0]), a1 = -rad(s[0] + s[1]);
      c.arc(cx, cy, R1, a0, a1, true);
      if (R0 > 0) c.arc(cx, cy, R0, a1, a0, false);
      else c.lineTo(cx, cy);
      c.closePath();
    }
  }

  function profilePath(c, s, prof, r0, r1) {
    if (!prof || SHAPE_MODE !== 'profile') { sliceBandPath(c, s, r0, r1); return; }
    const o = origin(), ppu = cam.wpx / (2 * EXT);
    const cx = 0.5 * cam.wpx - o[0], cy = 0.5 * cam.wpx - o[1];
    const mid = s[0] + s[1] / 2, hw = s[1] / 2, N = 16;
    const ptsR = [], ptsL = [];
    for (let i = 0; i <= N; i++) {
      const r = r0 + (r1 - r0) * i / N, R = r * ppu;
      const f = profileFactor(r, prof);
      const ar = -rad(mid + hw * f), al = -rad(mid - hw * f);
      ptsR.push([cx + R * Math.cos(ar), cy + R * Math.sin(ar)]);
      ptsL.push([cx + R * Math.cos(al), cy + R * Math.sin(al)]);
    }
    c.beginPath();
    ptsR.forEach((p, idx) => idx ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1]));
    for (let i = ptsL.length - 1; i >= 0; i--) c.lineTo(ptsL[i][0], ptsL[i][1]);
    c.closePath();
  }

  function slicePath(c, s, id) {
    const prof = META && META.profiles && id && META.profiles[id];
    if (prof && SHAPE_MODE === 'profile') profilePath(c, s, prof, prof.r_min, prof.r_max);
    else sliceBandPath(c, s, s[2], s[3]);
  }

  function drawGrid() {
    if (!GRID_ON) return;
    const o = origin(), ppu = cam.wpx / (2 * EXT);
    const cx = 0.5 * cam.wpx - o[0], cy = 0.5 * cam.wpx - o[1];
    for (let ring = 0; ring <= 2; ring++) {
      if (!RINGS[ring]) continue;
      const gs = GRID_STYLE[ring];
      ctx.strokeStyle = gs[0]; ctx.lineWidth = gs[1];
      for (const id in IDX) {
        const s = IDX[id];
        if (s[4] !== ring) continue;
        const R1 = s[3] * ppu, R0 = s[2] * ppu;
        if (cx + R1 < -4 || cy + R1 < -4 || cx - R1 > W + 4 || cy - R1 > H + 4) continue;
        const arcPx = (R0 + R1) * 0.5 * rad(s[1]);
        if (ring > 0 && Math.min(arcPx, R1 - R0) < 1.5) continue;
        slicePath(ctx, s, id);
        ctx.stroke();
      }
    }
  }

  function renderLayerToCanvas(lvObj, idsMap, targetCanvas, claimedOut) {
    const z = tileZ(), k = TILE * Math.pow(2, z) / cam.wpx, o = origin();
    const need = viewTiles(z, o[0] * k, o[1] * k, W * k, H * k);
    if (targetCanvas.width !== cv.width || targetCanvas.height !== cv.height) {
      targetCanvas.width = cv.width;
      targetCanvas.height = cv.height;
    }
    const sg = targetCanvas.getContext('2d');
    sg.setTransform(1, 0, 0, 1, 0, 0);
    sg.clearRect(0, 0, targetCanvas.width, targetCanvas.height);
    sg.setTransform(DPR, 0, 0, DPR, 0, 0);

    if (META && META.overlapping) {
      sg.globalCompositeOperation = 'lighter';
      const ptsMode = SHAPE_MODE === 'points' && lvObj && Array.isArray(lvObj.points) && !lvObj.all_humanity;
      if (ptsMode) {
        const oPt = origin(), ppuPt = cam.wpx / (2 * EXT);
        const cxPt = 0.5 * cam.wpx - oPt[0], cyPt = 0.5 * cam.wpx - oPt[1];
        lvObj.points.forEach(p => {
          const sl = IDX[p.id];
          if (!sl || !RINGS[sl[4]]) return;
          const v = [p.rgb[0], p.rgb[1], p.rgb[2], p.sat];
          const clv = (CH.r && CH.grain) ? p.cl : 0;
          const px = cxPt + p.x * ppuPt, py = cyPt - p.y * ppuPt;
          const rPx = Math.max(p.bleed ? 8 : 5, p.rad * ppuPt);
          if (px + rPx < -4 || py + rPx < -4 || px - rPx > W + 4 || py - rPx > H + 4) return;
          if (lit(v)) {
            const c = rgbv(v);
            const a0 = p.bleed ? 0.36 : 0.90;
            const grad = sg.createRadialGradient(px, py, 0, px, py, rPx);
            grad.addColorStop(0, 'rgba(' + c[0] + ',' + c[1] + ',' + c[2] + ',' + a0 + ')');
            grad.addColorStop(0.45, 'rgba(' + c[0] + ',' + c[1] + ',' + c[2] + ',' + (a0 * 0.42).toFixed(3) + ')');
            grad.addColorStop(1, 'rgba(' + c[0] + ',' + c[1] + ',' + c[2] + ',0)');
            sg.fillStyle = grad;
            sg.beginPath();
            sg.arc(px, py, rPx, 0, Math.PI * 2);
            sg.fill();
          }
          if (claimedOut && clv > 0) claimedOut.push({ pt: true, px, py, rPx, cl: clv });
        });
      } else {
        const radMap = lvObj && lvObj.radial && lvObj.radial.solid;
        const nBins = (lvObj && lvObj.radial && lvObj.radial.bins) || 10;
        for (let ring = 0; ring <= 2; ring++) {
          if (!RINGS[ring]) continue;
          for (const id in IDX) {
            const v = idsMap[id];
            if (!v) continue;
            const s = IDX[id];
            if (s[4] !== ring) continue;
            const prof = (META.profiles && META.profiles[id]) || null;
            const rbins = radMap && radMap[id];
            if (rbins && SHAPE_MODE === 'profile') {
              const d0 = prof ? prof.r_min : s[2], d1 = prof ? prof.r_max : s[3];
              for (let b = 0; b < nBins; b++) {
                const bv = rbins[b];
                if (!lit(bv)) continue;
                const br0 = Math.max(d0, b / nBins), br1 = Math.min(d1, (b + 1) / nBins);
                if (br1 <= br0 + 1e-4) continue;
                sg.fillStyle = colour(bv);
                profilePath(sg, s, prof, br0, br1);
                sg.fill();
              }
            } else if (lit(v)) {
              sg.fillStyle = colour(v);
              slicePath(sg, s, id);
              sg.fill();
            }
            if (claimedOut && CH.r && CH.grain && v[4] > 0) claimedOut.push([s, id, v[4]]);
          }
        }
      }
      sg.globalCompositeOperation = 'source-over';
    } else {
      need.forEach(t => {
        let T0 = getTile(z, t[0], t[1]), zt = z, x = t[0], y = t[1];
        while (T0.state !== 1 && zt > 0) { zt--; x >>= 1; y >>= 1; T0 = tiles.get(zt + '/' + x + '/' + y) || { state: 0 }; }
        if (T0.state !== 1 || !T0.data) return;
        const tx0 = sx(zt, x, 0), ty0 = sy(zt, y, 0), tw0 = Math.pow(2, -zt) * cam.wpx;
        sg.save();
        sg.beginPath(); sg.rect(tx0, ty0, tw0, tw0); sg.clip();
        LAYERS.forEach(L => {
          (T0.data[L] || []).forEach(f => {
            const fc = fcol(f, L);
            if (fc[0]) {
              sg.fillStyle = fc[0]; sg.strokeStyle = fc[0]; sg.lineWidth = 0.4;
              pathOf(sg, zt, x, y, f.rings); sg.fill(); sg.stroke();
            }
            if (claimedOut && fc[1]) claimedOut.push([f, zt, x, y, fc[1]]);
          });
        });
        sg.restore();
      });
    }
  }

  function _blurInto(src, dst) {
    if (dst.width !== src.width || dst.height !== src.height) { dst.width = src.width; dst.height = src.height; }
    const g = dst.getContext('2d');
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, dst.width, dst.height);
    if (BLUR_PX > 0) g.filter = 'blur(' + (BLUR_PX * DPR) + 'px)';
    g.drawImage(src, 0, 0);
    g.filter = 'none';
  }

  function drawVector() {
    const o = origin();
    const claimed = [];
    const oC = origin(), ppuC = cam.wpx / (2 * EXT), rdC = discRadius() * ppuC;
    if (BLUR_AUTO && BLUR_SIGMA > 0) {
      BLUR_PX = Math.min(12, Math.max(0, Math.round(BLUR_SIGMA * ppuC)));
      document.getElementById('blur-px').value = BLUR_PX;
      document.getElementById('blur-val').textContent = BLUR_PX + 'px';
    }

    if (MODE === 'compare' && CMP_VIEW === 'diff' && COMPOSED && COMPOSED.views && COMPOSED.views.a && COMPOSED.views.b) {
      if (!clA) { clA = document.createElement('canvas'); clB = document.createElement('canvas'); clAB = document.createElement('canvas'); clBB = document.createElement('canvas'); clDiff = document.createElement('canvas'); }
      const vA = COMPOSED.views.a, vB = COMPOSED.views.b;
      renderLayerToCanvas(vA, vA.ids || {}, clA, null);
      renderLayerToCanvas(vB, vB.ids || {}, clB, null);
      _blurInto(clA, clAB);
      _blurInto(clB, clBB);
      if (clDiff.width !== cv.width || clDiff.height !== cv.height) { clDiff.width = cv.width; clDiff.height = cv.height; }
      const wPx = cv.width, hPx = cv.height;
      const dA = clAB.getContext('2d').getImageData(0, 0, wPx, hPx).data;
      const dB = clBB.getContext('2d').getImageData(0, 0, wPx, hPx).data;
      const dOutImg = clDiff.getContext('2d').createImageData(wPx, hPx);
      const dOut = dOutImg.data;
      for (let i = 0; i < dOut.length; i += 4) {
        const px = diffPixel(dA[i], dA[i + 1], dA[i + 2], dB[i], dB[i + 1], dB[i + 2]);
        dOut[i] = px[0];
        dOut[i + 1] = px[1];
        dOut[i + 2] = px[2];
        dOut[i + 3] = 255;
      }
      clDiff.getContext('2d').putImageData(dOutImg, 0, 0);
      ctx.save();
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.beginPath();
      ctx.arc((0.5 * cam.wpx - oC[0]) * DPR, (0.5 * cam.wpx - oC[1]) * DPR, rdC * DPR, 0, Math.PI * 2);
      ctx.clip();
      ctx.drawImage(clDiff, 0, 0);
      ctx.restore();
    } else {
      if (!cl) cl = document.createElement('canvas');
      renderLayerToCanvas(LV, IDS, cl, claimed);
      ctx.save();
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.beginPath();
      ctx.arc((0.5 * cam.wpx - oC[0]) * DPR, (0.5 * cam.wpx - oC[1]) * DPR, rdC * DPR, 0, Math.PI * 2);
      ctx.clip();
      if (BLUR_PX > 0) ctx.filter = 'blur(' + (BLUR_PX * DPR) + 'px)';
      ctx.drawImage(cl, 0, 0);
      ctx.filter = 'none';
      ctx.restore();
    }

    if (claimed.length) {
      if (!gl) { gl = document.createElement('canvas'); gc = document.createElement('canvas'); }
      gl.width = cv.width; gl.height = cv.height;
      const g = gl.getContext('2d');
      g.setTransform(DPR, 0, 0, DPR, 0, 0);
      if (META && META.overlapping) {
        g.globalCompositeOperation = 'lighter';
        claimed.forEach(c => {
          if (c.pt) {
            const grad = g.createRadialGradient(c.px, c.py, 0, c.px, c.py, c.rPx);
            const a = Math.min(1, c.cl);
            grad.addColorStop(0, 'rgba(255,0,0,' + a + ')');
            grad.addColorStop(1, 'rgba(255,0,0,0)');
            g.fillStyle = grad;
            g.beginPath(); g.arc(c.px, c.py, c.rPx, 0, Math.PI * 2); g.fill();
          } else {
            g.fillStyle = 'rgb(' + Math.round(255 * c[2]) + ',0,0)';
            slicePath(g, c[0], c[1]);
            g.fill();
          }
        });
        g.globalCompositeOperation = 'source-over';
      } else {
        claimed.forEach(c => {
          const tx0 = sx(c[1], c[2], 0), ty0 = sy(c[1], c[2], 0), tw0 = Math.pow(2, -c[1]) * cam.wpx;
          g.save(); g.beginPath(); g.rect(tx0, ty0, tw0, tw0); g.clip();
          g.fillStyle = 'rgb(' + Math.round(255 * c[4]) + ',0,0)';
          pathOf(g, c[1], c[2], c[3], c[0].rings); g.fill();
          g.restore();
        });
      }
      const ppu = cam.wpx / (2 * EXT), P = Math.max(2, Math.round(0.014 * ppu)), D = Math.max(1, Math.round(P * 0.006 / 0.014));
      gc.width = P; gc.height = P;
      const q = gc.getContext('2d'); q.fillStyle = '#fff'; q.fillRect(0, 0, D, D);
      const m = document.createElement('canvas'); m.width = cv.width; m.height = cv.height;
      const mc = m.getContext('2d'); mc.setTransform(DPR, 0, 0, DPR, 0, 0);
      mc.fillStyle = mc.createPattern(gc, 'repeat');
      mc.translate(-(o[0] % P), -(o[1] % P));
      mc.fillRect(o[0] % P, o[1] % P, W + P, H + P);
      g.setTransform(1, 0, 0, 1, 0, 0);
      g.globalCompositeOperation = 'destination-in';
      g.drawImage(m, 0, 0);
      g.globalCompositeOperation = 'source-over';
      ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0);
      const oG = origin(), ppuG = cam.wpx / (2 * EXT), rdG = discRadius() * ppuG;
      ctx.beginPath();
      ctx.arc((0.5 * cam.wpx - oG[0]) * DPR, (0.5 * cam.wpx - oG[1]) * DPR, rdG * DPR, 0, Math.PI * 2);
      ctx.clip();
      ctx.globalCompositeOperation = 'screen'; ctx.drawImage(gl, 0, 0); ctx.restore();
    }

    drawGrid();

    [HOV, SEL].forEach((id, n) => {
      if (!id || !IDX[id]) return;
      ctx.strokeStyle = n ? '#ffd84a' : '#ffffff';
      ctx.lineWidth = n ? 2.4 : 1.5;
      slicePath(ctx, IDX[id], id);
      ctx.stroke();
    });

    if (LV && Array.isArray(LV.points)) {
      const ppuH = cam.wpx / (2 * EXT);
      const cxH = 0.5 * cam.wpx - o[0], cyH = 0.5 * cam.wpx - o[1];
      [HOV_EV, SEL_EV].forEach((ei, n) => {
        if (ei === null || ei === undefined) return;
        const pts = LV.points.filter(p => !p.bleed && p.ei === ei);
        if (!pts.length) return;
        const seen = new Set();
        ctx.save();
        ctx.setLineDash([4, 4]);
        ctx.strokeStyle = n ? 'rgba(255,216,74,0.48)' : 'rgba(255,255,255,0.34)';
        ctx.lineWidth = 1.2;
        pts.forEach(p => {
          if (seen.has(p.id) || !IDX[p.id] || !RINGS[IDX[p.id][4]]) return;
          seen.add(p.id);
          slicePath(ctx, IDX[p.id], p.id);
          ctx.stroke();
        });
        ctx.restore();
        pts.forEach(p => {
          if (!IDX[p.id] || !RINGS[IDX[p.id][4]]) return;
          const px = cxH + p.x * ppuH, py = cyH - p.y * ppuH;
          const rr = Math.max(6, Math.min(18, p.rad * ppuH * 0.55));
          ctx.strokeStyle = n ? '#ffd84a' : '#ffffff';
          ctx.lineWidth = n ? 2.4 : 1.8;
          ctx.beginPath();
          ctx.arc(px, py, rr, 0, Math.PI * 2);
          ctx.stroke();
        });
      });
    }
    drawLabels();
  }

  function sector(id) {
    const s = IDX[id];
    if (!s) return null;
    const a = rad(s[0] + s[1] / 2), r = (s[2] + s[3]) / 2;
    return { wx: 0.5 + r * Math.cos(a) / (2 * EXT), wy: 0.5 - r * Math.sin(a) / (2 * EXT), s: s, ang: s[0] + s[1] / 2 };
  }

  const tw = {};
  function drawLabels() {
    const ppu = cam.wpx / (2 * EXT), o = origin(), fs = 11, cand = [];
    ctx.font = fs + 'px system-ui,sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    const labs = LV && LV.labels;
    if (labs) {
      for (const id in IDX) {
        const s = IDX[id], lab = labs[id];
        if (!lab || !RINGS[s[4]]) continue;
        const arc = (s[2] + s[3]) / 2 * rad(s[1]) * ppu, dep = (s[3] - s[2]) * ppu;
        if (arc < fs + 2) continue;
        const c = sector(id), X = c.wx * cam.wpx - o[0], Y = c.wy * cam.wpx - o[1];
        if (X < -50 || Y < -50 || X > W + 50 || Y > H + 50) continue;
        const w = tw[lab] || (tw[lab] = ctx.measureText(lab).width);
        if (dep < w + 6) continue;
        let a = -rad(c.ang);
        if (Math.cos(a) < 0) a += Math.PI;
        const bw = w + 4, bh = fs + 2;
        const hx = (Math.abs(Math.cos(a)) * bw + Math.abs(Math.sin(a)) * bh) / 2;
        const hy = (Math.abs(Math.sin(a)) * bw + Math.abs(Math.cos(a)) * bh) / 2;
        cand.push({ id, lab, w, X, Y, a, area: arc * dep, box: [X - hx, Y - hy, X + hx, Y + hy] });
      }
    }
    cand.sort((p, q) => q.area - p.area || (p.id < q.id ? -1 : 1));
    const kept = [];
    cand.forEach(c => {
      const b = c.box;
      for (let i = 0; i < kept.length; i++) {
        const k = kept[i].box;
        if (!(b[2] <= k[0] || k[2] <= b[0] || b[3] <= k[1] || k[3] <= b[1])) return;
      }
      kept.push(c);
    });
    kept.forEach(c => {
      ctx.save();
      ctx.translate(c.X, c.Y);
      ctx.rotate(c.a);
      ctx.fillStyle = '#000a';
      ctx.fillRect(-c.w / 2 - 2, -fs / 2 - 1, c.w + 4, fs + 2);
      ctx.fillStyle = '#fff';
      ctx.fillText(c.lab, 0, 0);
      ctx.restore();
    });
  }

  function discRadius() {
    if (META && META.overlapping) return 1.0;
    let m = 1.0;
    for (const id in IDX) { if (IDX[id][3] > m) m = IDX[id][3]; }
    return m;
  }

  function drawCompass() {
    if (!META) return;
    const o = origin(), ppu = cam.wpx / (2 * EXT);
    const cx = 0.5 * cam.wpx - o[0], cy = 0.5 * cam.wpx - o[1];
    const rim = (discRadius() + 0.04) * ppu;
    const v1 = LAYOUT.endsWith('_v1') || LAYOUT.endsWith('_v2') || LAYOUT.startsWith('tessellation_v');
    const poles = v1
      ? [
          ['N · Personal', 0, -1, 'center', 'bottom', 0, -8],
          ['S · Public / Global', 0, 1, 'center', 'top', 0, 8],
          ['E · Abstract', 1, 0, 'left', 'middle', 10, 0],
          ['W · Tangible', -1, 0, 'right', 'middle', -10, 0],
        ]
      : [
          ['N · Global', 0, -1, 'center', 'bottom', 0, -8],
          ['S · Personal', 0, 1, 'center', 'top', 0, 8],
          ['E · Tangible', 1, 0, 'left', 'middle', 10, 0],
          ['W · Abstract', -1, 0, 'right', 'middle', -10, 0],
        ];
    ctx.save();
    ctx.font = '600 11.5px system-ui,sans-serif';
    ctx.fillStyle = '#e2e8f0';
    poles.forEach(([txt, dx, dy, align, base, ox, oy]) => {
      const px = cx + dx * rim + ox, py = cy + dy * rim + oy;
      if (px < 10 || py < 10 || px > W - 10 || py > H - 10) return;
      ctx.textAlign = align;
      ctx.textBaseline = base;
      ctx.fillText(txt, px, py);
    });
    ctx.restore();
  }

  function draw() {
    drawQ = false;
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    ctx.globalCompositeOperation = 'source-over';
    ctx.fillStyle = '#333';
    ctx.fillRect(0, 0, W, H);
    if (pm) {
      const o = origin(), ppu = cam.wpx / (2 * EXT);
      const cx = 0.5 * cam.wpx - o[0], cy = 0.5 * cam.wpx - o[1];
      ctx.beginPath();
      ctx.arc(cx, cy, discRadius() * ppu, 0, Math.PI * 2);
      ctx.fillStyle = (MODE === 'compare' && CMP_VIEW === 'diff') ? '#808080' : '#000';
      ctx.fill();
      drawVector();
      drawCompass();
    }
    const z = zoomOf(), e = (cam.cx - 0.5) * 2 * EXT, f = -(cam.cy - 0.5) * 2 * EXT;
    const r = Math.hypot(e, f), ang = (Math.atan2(f, e) * 180 / Math.PI + 360) % 360;
    posEl.textContent = 'zoom ' + z.toFixed(2) + ' (' + (cam.wpx / fitW()).toFixed(1) + 'x) · r ' + r.toFixed(3) + ' · ' + ang.toFixed(1) + '° · ' + LAYOUT;
    if (!pending && !anim) pg.idle = true;
  }
  function schedule() { if (drawQ) return; drawQ = true; requestAnimationFrame(draw); }

  function sliceContainsPolar(id, s, r, ang) {
    const prof = (META && META.profiles && META.profiles[id]) || null;
    if (prof && SHAPE_MODE === 'profile') {
      if (r < prof.r_min || r > prof.r_max) return false;
      if (s[1] >= 359.999) return true;
      const f = profileFactor(r, prof);
      if (f <= 0) return false;
      const mid = (s[0] + s[1] / 2) % 360;
      const da = Math.abs((ang - mid + 540) % 360 - 180);
      return da <= (s[1] / 2) * f;
    }
    if (r < s[2] || r > s[3]) return false;
    if (s[1] >= 359.999) return true;
    const da = ((ang - s[0]) % 360 + 360) % 360;
    return da <= s[1];
  }

  function hitOverlapping(px, py) {
    const o = origin(), ppu = cam.wpx / (2 * EXT);
    const cx = 0.5 * cam.wpx - o[0], cy = 0.5 * cam.wpx - o[1];
    const dx = px - cx, dy = -(py - cy);
    const r = Math.hypot(dx, dy) / ppu;
    if (r > discRadius()) return null;
    const ang = (Math.atan2(dy, dx) * 180 / Math.PI + 360) % 360;
    const byRing = { 2: [], 1: [], 0: [] };
    for (const id in IDX) {
      const s = IDX[id];
      if (!RINGS[s[4]]) continue;
      if (!sliceContainsPolar(id, s, r, ang)) continue;
      const arcPx = r * rad(s[1]) * ppu;
      const isLit = IDS[id] ? 1 : 0;
      byRing[s[4]].push({ id, ring: s[4], isLit, arcPx });
    }
    [2, 1, 0].forEach(k => byRing[k].sort((a, b) => (b.isLit - a.isLit) || (a.arcPx - b.arcPx) || (a.id < b.id ? -1 : 1)));
    const p2 = byRing[2][0] || null;
    const p1 = byRing[1][0] || null;
    const p0 = byRing[0][0] || null;
    const stack = [p2, p1, p0].filter(Boolean).map(x => x.id);
    if (!stack.length) return null;
    let primary = null;
    if (p2 && (p2.isLit || p2.arcPx >= 3.0)) primary = p2;
    else if (p1 && (p1.isLit || p1.arcPx >= 2.0)) primary = p1;
    else if (p0 && p0.isLit) primary = p0;
    else primary = p1 || p0 || p2;
    return { id: primary.id, agg: 0, stack };
  }

  function hitEvent(px, py) {
    if (!LV || !Array.isArray(LV.points) || !LV.points.length) return null;
    const o = origin(), ppu = cam.wpx / (2 * EXT);
    const cx = 0.5 * cam.wpx - o[0], cy = 0.5 * cam.wpx - o[1];
    const maxD = Number(LV.hit_px || 22);
    const findClosest = wantBleed => {
      let best = null, bestD = Infinity;
      for (let i = 0; i < LV.points.length; i++) {
        const p = LV.points[i];
        if (Boolean(p.bleed) !== wantBleed) continue;
        const sl = IDX[p.id];
        if (!sl || !RINGS[sl[4]]) continue;
        const qx = cx + p.x * ppu, qy = cy - p.y * ppu;
        const effR = Math.max(maxD, Math.max(wantBleed ? 8 : 5, p.rad * ppu));
        const d = Math.hypot(px - qx, py - qy);
        if (d <= effR && d < bestD) { bestD = d; best = p; }
      }
      return best ? { kind: 'event', ei: best.ei, id: best.id, pt: best, dist: bestD, agg: 0 } : null;
    };
    return findClosest(false) || findClosest(true);
  }

  function hit(px, py) {
    if (!pm) return null;
    if (META && META.overlapping) {
      if (SHAPE_MODE === 'points' && !LV?.all_humanity && LV && Array.isArray(LV.points) && LV.points.length) {
        const evHit = hitEvent(px, py);
        if (evHit) return evHit;
      }
      return hitOverlapping(px, py);
    }
    const z = tileZ(), k = TILE * Math.pow(2, z) / cam.wpx, o = origin();
    const wx = (o[0] + px) * k, wy = (o[1] + py) * k, x = Math.floor(wx / TILE), y = Math.floor(wy / TILE);
    const T0 = tiles.get(z + '/' + x + '/' + y);
    if (!T0 || !T0.data) return null;
    const qx = (wx / TILE - x) * 4096, qy = (wy / TILE - y) * 4096;
    const order = ['fine', 'field', 'aggregate', 'sector'];
    for (let l = 0; l < order.length; l++) {
      const fs = T0.data[order[l]] || [];
      for (let i = 0; i < fs.length; i++) {
        const f = fs[i];
        for (let r = 0; r < f.rings.length; r++) {
          const g = f.rings[r];
          let ins = false;
          const n = g.length / 2;
          for (let a = 0, b = n - 1; a < n; b = a++) {
            const x1 = g[2 * a], y1 = g[2 * a + 1], x2 = g[2 * b], y2 = g[2 * b + 1];
            if ((y1 > qy) !== (y2 > qy) && qx < (x2 - x1) * (qy - y1) / (y2 - y1) + x1) ins = !ins;
          }
          if (ins) return order[l] === 'aggregate' ? { id: members(f)._m[0], agg: f._m.length } : { id: f.tags.id, agg: 0 };
        }
      }
    }
    return null;
  }

  function flyTo(id, andSelect) {
    const c = sector(id);
    if (!c) return;
    const s = c.s;
    const ppuNeed = Math.max(300 / Math.max(s[3] - s[2], (s[2] + s[3]) / 2 * rad(s[1])), 22 / ((s[2] + s[3]) / 2 * rad(s[1])));
    const target = Math.min(wmax(), Math.max(cam.wpx, ppuNeed * 2 * EXT));
    const from = { w: cam.wpx, x: cam.cx, y: cam.cy }, t0 = performance.now(), dur = 420;
    anim = true; pg.idle = false;
    function step(t) {
      const u = Math.min(1, (t - t0) / dur), e = u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2;
      cam.wpx = Math.exp(Math.log(from.w) + (Math.log(target) - Math.log(from.w)) * e);
      cam.cx = from.x + (c.wx - from.x) * e;
      cam.cy = from.y + (c.wy - from.y) * e;
      if (u < 1) requestAnimationFrame(step);
      else { anim = false; if (andSelect) select(id); schedule(); }
      draw();
    }
    requestAnimationFrame(step);
  }

  function esc(s) { return String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])); }
  function domainName(id) { return (LV && LV.labels && LV.labels[id]) || id; }

  async function select(id) {
    if (!LAST_STACK.includes(id)) LAST_STACK = [];
    SEL_EV = null;
    pg.selectedEvent = null;
    SEL = id;
    pg.selected = id;
    schedule();
    await renderInspector(id);
  }

  function radialBandLabel(r) {
    const v = Number(r);
    if (!Number.isFinite(v) || v < 0.025) return 'centre (universal)';
    if (v <= 0.075) return 'baby (0-2)';
    if (v <= 0.175) return 'school child (3-12)';
    if (v <= 0.275) return 'teen (13-19)';
    if (v <= 0.70) return 'adult (100%-5%)';
    if (v <= 0.75) return 'adult rare (5%-1%)';
    return 'exceptional (top 1% -> unique)';
  }

  function renderEventInspector(ei) {
    const ev = LV && Array.isArray(LV.events) ? LV.events[ei] : null;
    if (!ev) {
      renderInspector(SEL);
      return;
    }
    const pts = (LV.points || []).filter(p => p.ei === ei);
    const directPts = pts.filter(p => !p.bleed);
    const bleedPts = pts.filter(p => p.bleed);
    let h = '<h3>Closest Event</h3>';
    h += '<p><strong>' + esc(ev.t) + '</strong></p>';
    h += '<p><span class="tag">' + esc(ev.patch || 'event') + '</span> <span class="tag">' + esc(ev.k) + '</span> <span class="mut">' + esc(ev.d) + '</span></p>';
    h += '<h3>Channels &amp; Position</h3>';
    const cv = ev.rgb || [0, 0, 0];
    [['Red (knowledge)', 'var(--red)', cv[0] || 0], ['Green (skill)', 'var(--green)', cv[1] || 0], ['Blue (impact)', 'var(--blue)', cv[2] || 0], ['Grain (claimed)', '#fb923c', ev.cl || 0]].forEach(b => {
      h += '<div class="bar-row"><span>' + b[0].split(' ')[0] + '</span><div class="bar-track"><div class="bar-fill" style="--pct:' + (b[2] * 100).toFixed(1) + '%;--bar-col:' + b[1] + '"></div></div><b>' + b[2].toFixed(3) + '</b></div>';
    });
    const bandTxt = ev.radial_band || radialBandLabel(ev.depth);
    const agTxt = ev.agency ? esc(ev.agency) : 'legacy (' + esc(ev.prod || 'produced') + ')';
    h += '<p class="mut">Depth: <strong>' + Number(ev.depth).toFixed(3) + '</strong> (' + esc(ev.depth_basis || 'derived') + ' · ' + esc(bandTxt) + ') · mag ' + Number(ev.mag).toFixed(2) + ' · conf ' + Number(ev.conf).toFixed(2) + '</p>';
    h += '<p class="mut">Agency: <strong>' + agTxt + '</strong>' + (ev.blue_pending ? ' · <span class="tag">Blue impact: reach pending (LI.99)</span>' : '') + '</p>';
    h += '<p class="mut">Channel: ' + esc(ev.ch || '') + (ev.prod ? ' / ' + esc(ev.prod) : '') + (ev.tk ? ' (' + esc(ev.tk) + ')' : '') + ' · rel <code>' + esc(ev.rel || '—') + '</code></p>';
    if (ev.src || ev.span) h += '<p class="mut">Source: ' + esc(ev.src || '—') + (ev.span ? ' <code>' + esc(ev.span) + '</code>' : '') + '</p>';
    if (ev.m && ev.m.length) {
      h += '<h3>Member Domains (' + ev.m.length + ')</h3><p>' + ev.m.map(m => '<a href="#" data-go="' + esc(m.id) + '">' + esc(m.l) + '</a> <span class="mut">[' + esc(m.r) + ' ' + m.w + ']</span>').join(', ') + '</p>';
    }
    if (directPts.length) {
      h += '<h3>Point Set (' + directPts.length + ' direct, ' + bleedPts.length + ' bleed)</h3>';
      h += directPts.map(p => '<p class="mut"><a href="#" data-go="' + esc(p.id) + '">' + esc(domainName(p.id)) + '</a> · r=' + p.r.toFixed(3) + ' · ' + p.a.toFixed(1) + '°</p>').join('');
    }
    infoEl.innerHTML = h;
    infoEl.querySelectorAll('[data-go]').forEach(a => a.addEventListener('click', e => {
      e.preventDefault();
      flyTo(a.getAttribute('data-go'), true);
    }));
  }

  async function renderInspector(id) {
    if (!id) {
      infoEl.innerHTML = '<p class="mut">Click any ring or slice on the basemap (or search above) to inspect domain metadata, parent/child links, channel levels, and evidence rows.</p>';
      return;
    }
    let detail = null;
    try {
      const res = await fetch('/api/domain/' + encodeURIComponent(id) + '?layout=' + encodeURIComponent(LAYOUT));
      if (res.ok) detail = await res.json();
    } catch (e) { pg.errors.push(String(e)); }

    const v = IDS[id];
    const title = (detail && detail.label) || domainName(id);
    let h = '';
    if (LAST_STACK.length > 1) {
      h += '<h3>At this point</h3><p>' + LAST_STACK.map(sid => sid === id ? '<strong>' + esc(domainName(sid)) + '</strong>' : '<a href="#" data-select="' + esc(sid) + '">' + esc(domainName(sid)) + '</a>').join(' · ') + '</p>';
    }
    h += '<h3>Domain</h3><p><strong>' + esc(title) + '</strong></p>';
    h += '<p><code>' + esc(id) + '</code>' + (detail ? ' · <span class="tag">' + esc(detail.ring) + '</span>' : '') + '</p>';
    if (detail && detail.description) h += '<p class="mut">' + esc(detail.description) + '</p>';
    if (detail && detail.aliases && detail.aliases.length) {
      h += '<p class="mut">Aliases: ' + esc(detail.aliases.slice(0, 6).join(', ')) + '</p>';
    }

    h += '<h3>Channel Levels</h3>';
    if (v) {
      [['Red (knowledge)', 'var(--red)', v[0]], ['Green (skill)', 'var(--green)', v[1]], ['Blue (impact)', 'var(--blue)', v[2]], ['Grain (claimed)', '#fb923c', v[4]]].forEach(b => {
        h += '<div class="bar-row"><span>' + b[0].split(' ')[0] + '</span><div class="bar-track"><div class="bar-fill" style="--pct:' + (b[2] * 100).toFixed(1) + '%;--bar-col:' + b[1] + '"></div></div><b>' + b[2].toFixed(3) + '</b></div>';
      });
      h += '<p class="mut">Saturation: ' + v[3].toFixed(2) + '</p>';
    } else {
      h += '<p class="mut">Unlit under current patches (0.000 across R/G/B).</p>';
    }

    if (detail && detail.parents && detail.parents.length) {
      h += '<h3>Parents</h3><p>' + detail.parents.map(p => '<a href="#" data-go="' + esc(p.id) + '">' + esc(p.label) + '</a> <span class="mut">(' + p.weight + ')</span>').join(', ') + '</p>';
    }
    if (detail && detail.children && detail.children.length) {
      h += '<h3>Children (' + detail.children.length + ')</h3><p>' + detail.children.slice(0, 30).map(c => '<a href="#" data-go="' + esc(c.id) + '">' + esc(c.label) + '</a>').join(', ') + (detail.children.length > 30 ? ' <span class="mut">…</span>' : '') + '</p>';
    }
    if (detail && detail.slice) {
      h += '<h3>Geometry</h3><p class="mut">Angle ' + detail.slice.start.toFixed(1) + '° + ' + detail.slice.width.toFixed(2) + '° · r [' + detail.slice.r0.toFixed(3) + ', ' + detail.slice.r1.toFixed(3) + '] · src ' + esc(detail.slice.source) + '</p>';
    }
    if (detail && detail.profile) {
      const p = detail.profile;
      h += '<p class="mut">Profile: <strong>' + esc(p.shape) + '</strong> · r [' + p.r_min.toFixed(3) + ', ' + p.r_max.toFixed(3) + '] · n=' + esc(p.n) + '</p>';
    }

    const rows = LV && LV.rows && LV.rows[id];
    if (rows && rows.length) {
      h += '<h3>Evidence Rows (' + rows.length + ')</h3>';
      rows.slice(0, 20).forEach(r => {
        const contribTxt = Object.entries(r.v || {}).map(([k, val]) => k + ': ' + Number(val).toFixed(3)).join(' · ') || 'none';
        const memHtml = (r.m || []).map(m => '<a href="#" data-go="' + esc(m.id) + '">' + esc(m.l) + '</a> <span class="mut">[' + esc(m.r) + ' ' + m.w + ']</span>').join(', ') || 'none';
        const modeTxt = (r.ch || '') + (r.prod ? ' / ' + r.prod : '') + (r.tk ? ' (' + r.tk + ')' : '');
        const rBand = r.radial_band || (r.depth != null ? radialBandLabel(r.depth) : '');
        const rAg = r.agency ? esc(r.agency) : 'legacy (' + esc(r.prod || 'produced') + ')';
        h += '<details class="row-card"><summary>';
        h += '<span class="sum-meta"><span class="tag">' + esc(r.patch || 'row') + '</span><span class="tag">' + esc(r.k) + '</span><span class="mut">' + esc(r.d) + '</span></span>';
        h += '<span class="sum-text">' + esc(r.t) + '</span>';
        h += '<span class="sum-sub">' + esc(r.c) + (r.b ? ' · carried up' : '') + '</span>';
        h += '</summary><div class="row-detail"><dl class="row-kv">';
        h += '<dt>Source</dt><dd>' + esc(r.src || '—') + (r.span ? ' <code>' + esc(r.span) + '</code>' : '') + '</dd>';
        if (r.depth != null) h += '<dt>Depth</dt><dd>' + Number(r.depth).toFixed(3) + ' (' + esc(r.depth_basis || 'derived') + ' · ' + esc(rBand) + ')</dd>';
        h += '<dt>Agency</dt><dd>' + rAg + (r.blue_pending ? ' · <span class="tag">reach pending (LI.99)</span>' : '') + '</dd>';
        h += '<dt>Channel</dt><dd>' + esc(modeTxt) + ' · rel <code>' + esc(r.rel || '—') + '</code></dd>';
        h += '<dt>Weighting</dt><dd>mag ' + (r.mag != null ? Number(r.mag).toFixed(2) : '—') + ' · conf ' + (r.conf != null ? Number(r.conf).toFixed(2) : '—') + (r.rt ? ' · rec ' + esc(r.rt) : '') + '</dd>';
        h += '<dt>Imprint here</dt><dd>' + esc(contribTxt) + (r.b ? ' (bled up)' : '') + '</dd>';
        h += '<dt>Domains</dt><dd>' + memHtml + '</dd>';
        h += '</dl></div></details>';
      });
    }
    infoEl.innerHTML = h;
    infoEl.querySelectorAll('[data-select]').forEach(a => a.addEventListener('click', e => {
      e.preventDefault();
      select(a.getAttribute('data-select'));
    }));
    infoEl.querySelectorAll('[data-go]').forEach(a => a.addEventListener('click', e => {
      e.preventDefault();
      flyTo(a.getAttribute('data-go'), true);
    }));
  }

  function activeList() { return (MODE === 'compare' && document.getElementById('cmp-target').value === 'b') ? COMPARE_B : PATCHES; }
  function setActiveList(next) {
    if (MODE === 'compare' && document.getElementById('cmp-target').value === 'b') COMPARE_B = next;
    else PATCHES = next;
  }

  function patchKey(p) { return p.type + ':' + (p.id || p.domain || p.label || Math.random()); }

  function togglePatch(patch) {
    const lst = activeList().slice();
    const k = patchKey(patch);
    const i = lst.findIndex(x => patchKey(x) === k);
    if (i >= 0) lst.splice(i, 1);
    else lst.push(patch);
    setActiveList(lst);
    recompose();
  }

  function renderPatchPills() {
    const renderGroup = (lst, targetName) => lst.map((p, idx) => {
      const label = esc(p.label || p.id || p.domain || 'patch');
      return '<span class="pill">' + (MODE === 'compare' ? '<span class="tag">' + targetName + '</span>' : '') + label + '<button type="button" aria-label="Remove ' + label + '" data-rm="' + targetName + ':' + idx + '">&times;</button></span>';
    }).join('');
    activeEl.innerHTML = (PATCHES.length || COMPARE_B.length)
      ? renderGroup(PATCHES, 'A') + (MODE === 'compare' ? renderGroup(COMPARE_B, 'B') : '')
      : '<span class="mut">None active (showing bare basemap).</span>';
    activeEl.querySelectorAll('[data-rm]').forEach(btn => btn.addEventListener('click', () => {
      const [grp, idx] = btn.getAttribute('data-rm').split(':');
      if (grp === 'A') PATCHES.splice(+idx, 1);
      else COMPARE_B.splice(+idx, 1);
      recompose();
    }));
    document.querySelectorAll('[data-patch-key]').forEach(el => {
      const k = el.getAttribute('data-patch-key');
      const on = PATCHES.some(p => patchKey(p) === k) || (MODE === 'compare' && COMPARE_B.some(p => patchKey(p) === k));
      el.classList.toggle('active', on);
    });
  }

  function applyComposedView() {
    if (!COMPOSED) return;
    const flipBadge = document.getElementById('cmp-flip-badge');
    if (COMPOSED.mode === 'compare') {
      LV = (CMP_VIEW === 'diff') ? COMPOSED.views.a : COMPOSED.views[CMP_VIEW];
      cmpEl.style.display = 'flex';
      document.querySelectorAll('[data-cmp]').forEach(b => b.classList.toggle('active', b.getAttribute('data-cmp') === CMP_VIEW));
      if (flipBadge) {
        const s = COMPOSED.stats;
        const la = (s.labels_a || []).join(' + ') || 'A';
        const lb = (s.labels_b || []).join(' + ') || 'B';
        flipBadge.textContent = CMP_VIEW === 'b' ? ('Showing B: ' + lb) : (CMP_VIEW === 'a' ? ('Showing A: ' + la) : (CMP_VIEW === 'diff' ? 'Diff (#808080): lighter=A, darker=B' : ''));
      }
    } else {
      LV = COMPOSED.levels;
      cmpEl.style.display = 'none';
      if (flipBadge) flipBadge.textContent = '';
    }
    IDS = (LV && LV.ids) || {};
    pg.litDomains = Object.keys(IDS).length;
    pg.eventPoints = (LV && Array.isArray(LV.points)) ? LV.points.length : 0;
    if (COMPOSED.mode === 'overlay') {
      const s = COMPOSED.stats;
      statsEl.textContent = s.lit_domains + ' lit domains · ' + s.total_rows + ' rows · ' + pg.eventPoints + ' pts · L(R/G/B/Gr) ' + s.luminosity.red + '/' + s.luminosity.green + '/' + s.luminosity.blue + '/' + s.luminosity.claimed;
    } else {
      const s = COMPOSED.stats;
      statsEl.textContent = CMP_VIEW === 'diff'
        ? ('Diff (#808080): A=' + s.lit_a + ' (lighter +A/2) · B=' + s.lit_b + ' (darker −B comp/2) · Overlap=' + s.lit_overlap)
        : ('Compare: A=' + s.lit_a + ' · B=' + s.lit_b + ' · Overlap=' + s.lit_overlap + ' (' + CMP_VIEW + ')');
    }
    renderPatchPills();
    if (SEL_EV !== null && !(COMPOSED.mode === 'overlay' && LV && Array.isArray(LV.events) && SEL_EV < LV.events.length)) {
      SEL_EV = null; HOV_EV = null; pg.selectedEvent = null; pg.hoverEvent = null;
    }
    schedule();
    if (SEL_EV !== null) renderEventInspector(SEL_EV);
    else if (SEL) renderInspector(SEL);
    else renderInspector(null);
  }

  async function recompose() {
    errEl.textContent = '';
    try {
      const res = await fetch('/api/compose', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ layout: LAYOUT, mode: MODE, disclosure: DISCLOSURE, patches: PATCHES, compare_b: COMPARE_B }),
      });
      const data = await res.json();
      if (!res.ok) { errEl.textContent = data.error || 'Compose failed'; return; }
      COMPOSED = data;
      applyComposedView();
    } catch (e) { errEl.textContent = String(e); }
  }

  function populateLists() {
    const mkBtn = (p, sub) => {
      const k = patchKey(p);
      return '<button type="button" class="item-btn" data-patch-key="' + esc(k) + '" data-patch="' + esc(JSON.stringify(p)) + '"><span>' + esc(p.label) + '</span><span class="mut">' + esc(sub) + '</span></button>';
    };
    const renderPersonas = () => {
      const arch = document.getElementById('filter-arch').value;
      const cal = document.getElementById('filter-cal').value;
      const box = document.getElementById('list-personas');
      box.innerHTML = CAT.personas.filter(p => (!arch || p.archetype === arch) && (!cal || p.calibration === cal))
        .map(p => mkBtn({ type: 'person', id: p.id, label: p.id + ' (' + p.archetype + ')' }, p.calibration + ' · ' + p.rows + 'r')).join('');
      wireButtons(box);
    };
    const archs = [...new Set(CAT.personas.map(p => p.archetype))].sort();
    const archSel = document.getElementById('filter-arch');
    archs.forEach(a => { const o = document.createElement('option'); o.value = a; o.textContent = a; archSel.appendChild(o); });
    archSel.addEventListener('change', renderPersonas);
    document.getElementById('filter-cal').addEventListener('change', renderPersonas);
    renderPersonas();

    const pubBox = document.getElementById('list-public');
    pubBox.innerHTML = CAT.public.map(p => mkBtn({ type: 'public', id: p.id, label: p.label }, p.archetype + ' · ' + p.rows + 'r')).join('');
    wireButtons(pubBox);

    const orgBox = document.getElementById('list-orgs');
    orgBox.innerHTML = CAT.orgs.map(o => mkBtn({ type: 'org', id: o.id, label: o.label }, o.archetype + ' · ' + o.rows + 'r')).join('');
    wireButtons(orgBox);

    const credBox = document.getElementById('list-creds');
    credBox.innerHTML = CAT.credentials.map(c => mkBtn({ type: 'credential', id: c.id, label: c.label }, c.rows + 'r')).join('');
    wireButtons(credBox);

    const secSel = document.getElementById('ev-sector');
    CAT.sectors.forEach(s => { const o = document.createElement('option'); o.value = s.id; o.textContent = s.label; secSel.appendChild(o); });
    const dl = document.getElementById('domain-list');
    dl.innerHTML = CAT.domains.map(d => '<option value="' + esc(d.id) + '">' + esc(d.label + ' [' + d.ring + ']') + '</option>').join('');
    loadEvents();
  }

  function wireButtons(root) {
    root.querySelectorAll('[data-patch]').forEach(btn => btn.addEventListener('click', () => {
      togglePatch(JSON.parse(btn.getAttribute('data-patch')));
    }));
  }

  async function loadEvents() {
    const q = document.getElementById('ev-q').value;
    const sector = document.getElementById('ev-sector').value;
    const band = document.getElementById('ev-band').value;
    const res = await fetch('/api/events?q=' + encodeURIComponent(q) + '&sector=' + encodeURIComponent(sector) + '&band=' + encodeURIComponent(band) + '&limit=30');
    const data = await res.json();
    const box = document.getElementById('list-events');
    box.innerHTML = data.events.map(ev => {
      const ch = document.getElementById('ev-ch').value;
      const tier = document.getElementById('ev-tier').value;
      const p = { type: 'event', id: ev.id, label: ev.id + ': ' + ev.text.slice(0, 34), channel: ch, tier: tier };
      return '<button type="button" class="item-btn" data-patch-key="' + esc(patchKey(p)) + '" data-patch="' + esc(JSON.stringify(p)) + '"><span>' + esc(ev.text) + '</span><span class="mut">' + esc(ev.scale_band) + '</span></button>';
    }).join('') || '<span class="mut">No matching events.</span>';
    wireButtons(box);
  }

  function matches(q) {
    q = q.trim().toLowerCase();
    if (!q || !CAT) return [];
    const out = [];
    for (const d of CAT.domains) {
      const lab = d.label.toLowerCase(), i = d.id.toLowerCase();
      let sc = -1;
      if (i === q || lab === q) sc = 0;
      else if (lab.indexOf(q) === 0 || i.indexOf(q) === 0) sc = 1;
      else if (lab.indexOf(q) >= 0 || i.indexOf(q) >= 0) sc = 2;
      if (sc >= 0) out.push([sc, d.label, d.id]);
    }
    out.sort((a, b) => a[0] - b[0] || a[1].localeCompare(b[1]));
    return out.slice(0, 10).map(x => ({ id: x[2], label: x[1] }));
  }

  function resize() {
    const r = cv.getBoundingClientRect();
    DPR = window.devicePixelRatio || 1;
    W = Math.max(1, r.width); H = Math.max(1, r.height);
    cv.width = Math.round(W * DPR); cv.height = Math.round(H * DPR);
    schedule();
  }

  let drag = null;
  const ptrs = {};
  cv.addEventListener('pointerdown', e => {
    cv.setPointerCapture(e.pointerId);
    ptrs[e.pointerId] = [e.offsetX, e.offsetY];
    drag = { x: e.offsetX, y: e.offsetY, moved: false, cx: cam.cx, cy: cam.cy, d: null };
    cv.style.cursor = 'grabbing';
  });
  function zoomAt(px, py, f) {
    const o = origin(), wx = (o[0] + px) / cam.wpx, wy = (o[1] + py) / cam.wpx;
    cam.wpx *= f; clampCam();
    cam.cx = wx - (px - W / 2) / cam.wpx;
    cam.cy = wy - (py - H / 2) / cam.wpx;
    clampCam(); pg.idle = false; schedule();
  }
  cv.addEventListener('pointermove', e => {
    const n = Object.keys(ptrs).length;
    if (n >= 2) {
      ptrs[e.pointerId] = [e.offsetX, e.offsetY];
      const p = Object.values(ptrs), d = Math.hypot(p[0][0] - p[1][0], p[0][1] - p[1][1]);
      if (drag && drag.d) zoomAt((p[0][0] + p[1][0]) / 2, (p[0][1] + p[1][1]) / 2, d / drag.d);
      if (drag) { drag.d = d; drag.moved = true; }
      return;
    }
    if (drag && ptrs[e.pointerId]) {
      const dx = e.offsetX - drag.x, dy = e.offsetY - drag.y;
      if (Math.abs(dx) + Math.abs(dy) > 5) drag.moved = true;
      if (drag.moved) { cam.cx = drag.cx - dx / cam.wpx; cam.cy = drag.cy - dy / cam.wpx; clampCam(); pg.idle = false; schedule(); }
      return;
    }
    const h = hit(e.offsetX, e.offsetY);
    const id = (h && !h.agg && h.kind !== 'event') ? h.id : null;
    const hei = (h && h.kind === 'event') ? h.ei : null;
    cv.style.cursor = h ? 'pointer' : 'grab';
    if (id !== HOV || hei !== HOV_EV) {
      HOV = id; HOV_EV = hei;
      pg.hover = id; pg.hoverEvent = hei;
      schedule();
    }
  });
  cv.addEventListener('pointerup', e => {
    delete ptrs[e.pointerId];
    cv.style.cursor = 'grab';
    if (drag && !drag.moved) {
      const h = hit(e.offsetX, e.offsetY);
      if (h && h.agg) { LAST_STACK = []; SEL_EV = null; pg.selectedEvent = null; flyTo(h.id, true); }
      else if (h && h.kind === 'event') {
        LAST_STACK = []; SEL = null; pg.selected = null;
        SEL_EV = h.ei; pg.selectedEvent = h.ei;
        schedule();
        renderEventInspector(h.ei);
      } else if (h) { LAST_STACK = h.stack || []; select(h.id); }
      else { LAST_STACK = []; SEL = null; SEL_EV = null; pg.selected = null; pg.selectedEvent = null; renderInspector(null); schedule(); }
    }
    if (!Object.keys(ptrs).length) drag = null;
  });
  cv.addEventListener('pointerleave', () => {
    if (HOV || HOV_EV !== null) { HOV = null; HOV_EV = null; pg.hover = null; pg.hoverEvent = null; schedule(); }
  });
  cv.addEventListener('wheel', e => { e.preventDefault(); zoomAt(e.offsetX, e.offsetY, Math.exp(-e.deltaY * (e.deltaMode ? 0.05 : 0.0015))); }, { passive: false });
  cv.addEventListener('dblclick', e => zoomAt(e.offsetX, e.offsetY, 2));
  window.addEventListener('resize', resize);

  // Toolbar & sidebar controls
  const sb = document.getElementById('search'), rl = document.getElementById('results');
  sb.addEventListener('input', () => {
    const m = matches(sb.value);
    rl.innerHTML = m.map((x, i) => '<li data-id="' + esc(x.id) + '"' + (i === 0 ? ' class="on"' : '') + '>' + esc(x.label) + ' <span class="mut">(' + esc(x.id) + ')</span></li>').join('');
    rl.style.display = m.length ? 'block' : 'none';
    rl.querySelectorAll('li').forEach(li => li.addEventListener('click', () => {
      rl.style.display = 'none'; sb.value = li.textContent.split(' (')[0]; flyTo(li.getAttribute('data-id'), true);
    }));
  });
  sb.addEventListener('keydown', e => {
    if (e.key === 'Enter') { const m = matches(sb.value); if (m.length) { rl.style.display = 'none'; flyTo(m[0].id, true); } }
    else if (e.key === 'Escape') rl.style.display = 'none';
  });

  document.getElementById('layout-sel').addEventListener('change', async e => { await loadLayout(e.target.value); recompose(); });
  document.getElementById('shape-sel').addEventListener('change', e => { SHAPE_MODE = e.target.value; schedule(); });
  document.getElementById('mode-sel').addEventListener('change', e => {
    MODE = e.target.value;
    document.getElementById('cmp-target-wrap').style.display = MODE === 'compare' ? 'inline-flex' : 'none';
    recompose();
  });
  document.getElementById('disc-sel').addEventListener('change', e => { DISCLOSURE = e.target.value; recompose(); });
  document.getElementById('ch-grid').addEventListener('change', e => { GRID_ON = e.target.checked; schedule(); });
  document.getElementById('blur-px').addEventListener('input', e => {
    BLUR_PX = Number(e.target.value) || 0;
    BLUR_AUTO = false;
    document.getElementById('blur-val').textContent = BLUR_PX + 'px';
    schedule();
  });
  [['ch-sec', 0], ['ch-fld', 1], ['ch-fin', 2]].forEach(([id, r]) => {
    document.getElementById(id).addEventListener('change', e => { RINGS[r] = e.target.checked; schedule(); });
  });
  [['ch-red', 'r'], ['ch-green', 'g'], ['ch-blue', 'b'], ['ch-grain', 'grain']].forEach(([id, k]) => {
    document.getElementById(id).addEventListener('change', e => { CH[k] = e.target.checked; schedule(); });
  });
  document.getElementById('reset-view').addEventListener('click', () => { cam.wpx = fitW(); cam.cx = cam.cy = 0.5; schedule(); });
  document.getElementById('clear-patches').addEventListener('click', () => { PATCHES = []; COMPARE_B = []; recompose(); });

  document.querySelectorAll('[data-preset]').forEach(btn => btn.addEventListener('click', () => {
    const p = btn.getAttribute('data-preset');
    if (p === 'bare') { MODE = 'overlay'; document.getElementById('mode-sel').value = 'overlay'; PATCHES = []; COMPARE_B = []; }
    else if (p === 'all-humanity') {
      MODE = 'overlay'; document.getElementById('mode-sel').value = 'overlay';
      PATCHES = [{ type: 'all_humanity', label: 'All Humanity (composite)' }]; COMPARE_B = [];
    } else if (p === 'preschool-frontier') {
      MODE = 'overlay'; document.getElementById('mode-sel').value = 'overlay';
      PATCHES = [{ type: 'credential', id: 'cred:preschool-science', label: 'Preschool Science (core)' }, { type: 'credential', id: 'cred:frontier-physics', label: 'Frontier Physics (rim)' }]; COMPARE_B = [];
    } else if (p === 'researcher') {
      MODE = 'overlay'; document.getElementById('mode-sel').value = 'overlay';
      PATCHES = [{ type: 'person', id: 'p023', label: 'p023 (researcher)' }, { type: 'credential', id: 'cred:phd-molbio', label: 'PhD in Molecular Biology (attested)' }, { type: 'credential', id: 'cred:claimed-ai-guru', label: 'Self-Claimed AI Breakthroughs (claimed prediction)' }];
    } else if (p === 'team') {
      MODE = 'overlay'; document.getElementById('mode-sel').value = 'overlay';
      PATCHES = ['p023', 'p019', 'p033', 'p008'].map(id => ({ type: 'person', id, label: id }));
    } else if (p === 'compare-public') {
      MODE = 'compare'; document.getElementById('mode-sel').value = 'compare'; CMP_VIEW = 'a';
      PATCHES = [{ type: 'public', id: 'marie-curie', label: 'Marie Curie' }];
      COMPARE_B = [{ type: 'public', id: 'srinivasa-ramanujan', label: 'Srinivasa Ramanujan' }];
    }
    document.getElementById('cmp-target-wrap').style.display = MODE === 'compare' ? 'inline-flex' : 'none';
    recompose();
  }));

  document.querySelectorAll('[data-cmp]').forEach(btn => btn.addEventListener('click', () => {
    CMP_VIEW = btn.getAttribute('data-cmp');
    applyComposedView();
  }));
  function flipCompareAB() {
    if (MODE !== 'compare') return;
    CMP_VIEW = (CMP_VIEW === 'a') ? 'b' : 'a';
    applyComposedView();
  }
  const cmpFlipBtn = document.getElementById('cmp-flip');
  if (cmpFlipBtn) cmpFlipBtn.addEventListener('click', flipCompareAB);
  window.addEventListener('keydown', e => {
    if (e.key === 'f' || e.key === 'F') {
      const tag = (document.activeElement && document.activeElement.tagName || '').toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select') return;
      if (MODE === 'compare') flipCompareAB();
    }
  });

  ['ev-q', 'ev-sector', 'ev-band', 'ev-ch', 'ev-tier'].forEach(id => {
    document.getElementById(id).addEventListener(id === 'ev-q' ? 'input' : 'change', loadEvents);
  });

  document.getElementById('add-custom').addEventListener('click', () => {
    const dom = document.getElementById('cust-domain').value.trim();
    const ch = document.getElementById('cust-ch').value;
    const tier = document.getElementById('cust-tier').value;
    const mag = parseFloat(document.getElementById('cust-mag').value) || 0.45;
    const label = document.getElementById('cust-label').value.trim() || ('Custom ' + dom);
    if (!dom) { errEl.textContent = 'Enter a domain id first.'; return; }
    const lst = activeList().slice();
    lst.push({ type: 'custom', domain: dom, channel: ch, tier: tier, magnitude: mag, label: label });
    setActiveList(lst);
    recompose();
  });

  async function runParseJob(kind, payload, { prefixLabel, statusEl, btn }) {
    const progWrap = document.getElementById('parse-prog-wrap');
    const progBar = document.getElementById('parse-progress');
    const progText = document.getElementById('parse-progress-text');
    errEl.textContent = '';
    btn.disabled = true;
    progWrap.style.display = 'grid';
    progBar.max = 100;
    progBar.value = 2;
    progText.textContent = '2% · [starting · 0.0s] Starting...';
    statusEl.textContent = 'Running...';
    try {
      const startRes = await fetch('/api/parse_start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ kind: kind, ...payload }),
      });
      const startData = await startRes.json();
      if (!startRes.ok) throw new Error(startData.error || ('HTTP ' + startRes.status));
      const jobId = startData.job_id;
      let data = null;
      while (true) {
        await new Promise(r => setTimeout(r, 350));
        const stRes = await fetch('/api/parse_status/' + encodeURIComponent(jobId));
        const st = await stRes.json();
        if (!stRes.ok) throw new Error(st.error || ('HTTP ' + stRes.status));
        const pct = Math.max(0, Math.min(100, Number(st.pct != null ? st.pct : (st.state === 'done' ? 100 : 0))));
        progBar.max = 100;
        progBar.value = pct;
        progText.textContent = pct + '% · [' + (st.stage || 'working') + ' · ' + (st.elapsed_s || 0).toFixed(1) + 's] ' + (st.message || '');
        if (st.state === 'done') { data = st.result; break; }
        if (st.state === 'error') { throw new Error(st.error || 'Parse failed'); }
      }
      if (!data.rows || !data.rows.length) {
        statusEl.textContent = 'Parsed "' + data.title + '" (' + data.kept_count + ' kept / ' + data.rejected_count + ' filtered), but 0 mappable events were extracted.';
        return data;
      }
      const lst = activeList().slice();
      const labelName = (data.active_subject || data.title);
      lst.push({ type: 'rows', label: prefixLabel + labelName, rows: data.rows });
      setActiveList(lst);
      await recompose();
      const titleHtml = data.url
        ? '<a href="' + esc(data.url) + '" target="_blank" rel="noopener">' + esc(data.title) + '</a>'
        : esc(labelName);
      statusEl.innerHTML = 'Rendered ' + titleHtml + ': '
        + esc(data.bts_count) + ' events (' + esc(data.kept_count) + ' kept / ' + esc(data.rejected_count)
        + ' filtered, extractor: ' + esc(data.splitter) + ', basemap: ' + esc(data.basemap_version) + ').';
      return data;
    } catch (e) {
      statusEl.textContent = '';
      progText.textContent = 'Failed: ' + e.message;
      errEl.textContent = 'Parser error: ' + e.message;
      return null;
    } finally {
      btn.disabled = false;
    }
  }

  function runWikipediaParser() {
    const query = (document.getElementById('wiki-query').value || '').trim();
    if (!query) { errEl.textContent = 'Enter a Wikipedia URL or page name.'; return; }
    return runParseJob(
      'wikipedia',
      {
        query: query,
        doc_type: document.getElementById('wiki-type').value,
        extractor: document.getElementById('wiki-extractor').value || 'li146',
        use_llm: !!document.getElementById('wiki-llm').checked,
      },
      {
        prefixLabel: 'Wiki: ',
        statusEl: document.getElementById('wiki-status'),
        btn: document.getElementById('wiki-run'),
      },
    );
  }
  document.getElementById('wiki-run').addEventListener('click', runWikipediaParser);
  document.getElementById('wiki-query').addEventListener('keydown', e => {
    if (e.key === 'Enter') { e.preventDefault(); runWikipediaParser(); }
  });

  function renderMultiSubjectPills(data) {
    const bar = document.getElementById('text-subject-pills');
    if (!bar) return;
    bar.innerHTML = '';
    if (!data || !data.by_subject || !data.subjects || data.subjects.length < 2) {
      bar.style.display = 'none';
      return;
    }
    bar.style.display = 'flex';
    data.subjects.forEach(subj => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = (subj === data.active_subject) ? 'primary' : '';
      const subRes = data.by_subject[subj] || {};
      b.textContent = subj + ' (' + (subRes.bts_count || 0) + ')';
      b.addEventListener('click', async () => {
        const chosen = data.by_subject[subj];
        if (!chosen || !chosen.rows) return;
        data.active_subject = subj;
        const lst = activeList().filter(it => !String(it.label || '').startsWith('Text: '));
        lst.push({ type: 'rows', label: 'Text: ' + subj, rows: chosen.rows });
        setActiveList(lst);
        await recompose();
        renderMultiSubjectPills(data);
        document.getElementById('text-status').textContent = 'Switched to ' + subj + ': ' + (chosen.bts_count || 0) + ' events.';
      });
      bar.appendChild(b);
    });
  }

  async function runOpenTextParser() {
    const rawSubject = (document.getElementById('text-subject').value || '').trim();
    const text = (document.getElementById('text-body').value || '').trim();
    const entityKind = document.getElementById('text-entity-kind').value || 'person';
    if (!rawSubject) { errEl.textContent = 'Enter one or more comma-separated subject names.'; return; }
    if (!text) { errEl.textContent = 'Paste text to parse.'; return; }
    const subjects = rawSubject.split(',').map(s => s.trim()).filter(Boolean);
    const extractor = document.getElementById('text-extractor').value || 'li146';
    if (subjects.length > 1) {
      const data = await runParseJob(
        'multi_subject',
        {
          subjects: subjects,
          text: text,
          doc_type: document.getElementById('text-type').value,
          entity_kind: entityKind,
          extractor: extractor,
          use_llm: !!document.getElementById('text-llm').checked,
        },
        {
          prefixLabel: 'Text: ',
          statusEl: document.getElementById('text-status'),
          btn: document.getElementById('text-run'),
        },
      );
      if (data) renderMultiSubjectPills(data);
      return;
    }
    renderMultiSubjectPills(null);
    return runParseJob(
      'text',
      {
        subject: subjects[0],
        text: text,
        doc_type: document.getElementById('text-type').value,
        entity_kind: entityKind,
        extractor: extractor,
        use_llm: !!document.getElementById('text-llm').checked,
      },
      {
        prefixLabel: 'Text: ',
        statusEl: document.getElementById('text-status'),
        btn: document.getElementById('text-run'),
      },
    );
  }
  document.getElementById('text-run').addEventListener('click', runOpenTextParser);

  const dlg = document.getElementById('json-dialog');
  document.getElementById('open-json').addEventListener('click', () => {
    document.getElementById('json-text').value = JSON.stringify({ layout: LAYOUT, mode: MODE, patches: PATCHES, compare_b: COMPARE_B }, null, 2);
    dlg.showModal();
  });
  document.getElementById('apply-json').addEventListener('click', () => {
    try {
      const parsed = JSON.parse(document.getElementById('json-text').value);
      if (Array.isArray(parsed)) {
        const lst = activeList().slice();
        lst.push({ type: 'rows', label: 'Imported JSON (' + parsed.length + 'r)', rows: parsed });
        setActiveList(lst);
      } else {
        if (parsed.patches) PATCHES = parsed.patches;
        if (parsed.compare_b) COMPARE_B = parsed.compare_b;
        if (parsed.mode) { MODE = parsed.mode; document.getElementById('mode-sel').value = MODE; }
      }
      dlg.close();
      recompose();
    } catch (e) { errEl.textContent = 'JSON error: ' + e.message; }
  });

  (async function init() {
    try {
      resize();
      const res = await fetch('/api/catalog');
      CAT = await res.json();
      BLUR_SIGMA = Number(CAT.blur_sigma) || 0;
      populateLists();
      await loadLayout(CAT.default_layout);
      cam.wpx = fitW(); cam.cx = cam.cy = 0.5;
      await recompose();
      await renderInspector(null);
      pg.ready = true;
      setInterval(() => { if (!pending && !anim && !drawQ) pg.idle = true; }, 120);
    } catch (e) {
      pg.errors.push(String(e));
      pg.ready = true; pg.idle = true;
    }
  })();
})();
"""


def render_html():
    """Render the self-contained HTML shell for the Life Image local playground."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Life Image Playground</title>
  <style>{_PLAYGROUND_CSS}</style>
</head>
<body class="shell">
  <header class="topbar">
    <h1>Life Image Playground</h1>
    <div class="group">
      <search class="search-wrap">
        <input id="search" type="search" placeholder="Search domain name or id" aria-label="Search domain" autocomplete="off">
        <ul id="results" style="display:none"></ul>
      </search>
      <label>Layout
        <select id="layout-sel">
          <option value="tessellation_v2" selected>tessellation_v2 (harmonious v2)</option>
          <option value="harmonious_v2">harmonious_v2 (LI.80+)</option>
          <option value="tessellation_v1">tessellation_v1 (LI.81/82)</option>
          <option value="seriation_v1">seriation_v1 (LI.80)</option>
          <option value="axes_v1">axes_v1 (LI.80)</option>
          <option value="seriation_v0">seriation_v0</option>
          <option value="axes_v0">axes_v0</option>
        </select>
      </label>
      <label>Shape
        <select id="shape-sel">
          <option value="points" selected>Event Points (LI.89 fuzzy dots)</option>
          <option value="profile">Profile (diamond / dual-bell wedges)</option>
          <option value="tessellation">Tessellation (full wedges)</option>
        </select>
      </label>
      <label>Mode
        <select id="mode-sel">
          <option value="overlay">Overlay (sum)</option>
          <option value="compare">Compare (A vs B)</option>
        </select>
      </label>
      <span id="cmp-target-wrap" class="group" style="display:none">
        <label>Add to
          <select id="cmp-target">
            <option value="a">Set A</option>
            <option value="b">Set B</option>
          </select>
        </label>
      </span>
      <label>Disclosure
        <select id="disc-sel">
          <option value="full">full</option>
          <option value="summary">summary</option>
          <option value="none">none</option>
        </select>
      </label>
    </div>
    <div class="group">
      <label><input type="checkbox" id="ch-grid"> All Borders</label>
      <label><input type="checkbox" id="ch-sec" checked> Sec</label>
      <label><input type="checkbox" id="ch-fld" checked> Fld</label>
      <label><input type="checkbox" id="ch-fin" checked> Sub</label>
      <label>Soft Blur <input type="range" id="blur-px" min="0" max="12" step="1" value="3" style="inline-size:4.5rem" aria-label="Soft edge blur radius"><span id="blur-val" class="mut">3px</span></label>
      <label><input type="checkbox" id="ch-red" checked> R</label>
      <label><input type="checkbox" id="ch-green" checked> G</label>
      <label><input type="checkbox" id="ch-blue" checked> B</label>
      <label><input type="checkbox" id="ch-grain" checked> Grain</label>
      <button type="button" id="reset-view">Reset View</button>
      <button type="button" popovertarget="legend-pop">Legend</button>
      <button type="button" id="open-json">JSON Patch</button>
    </div>
  </header>

  <aside class="composer" aria-label="Patch composer">
    <h2>Overlay Patches</h2>
    <div class="pill-bar">
      <button type="button" data-preset="bare">Bare Basemap</button>
      <button type="button" data-preset="all-humanity">All Humanity (white)</button>
      <button type="button" data-preset="preschool-frontier">Preschool vs Frontier</button>
      <button type="button" data-preset="researcher">p023 + PhD + Claim</button>
      <button type="button" data-preset="team">4-Person Team</button>
      <button type="button" data-preset="compare-public">Curie vs Ramanujan</button>
    </div>
    <div id="compose-stats" class="mut">Loading basemap...</div>
    <div id="compose-err" class="err" role="alert"></div>
    <h3>Active Patches <button type="button" id="clear-patches">Clear</button></h3>
    <div id="active-patches" class="pill-bar"></div>

    <div id="parse-prog-wrap" class="field-grid" style="display:none; margin-block:.4rem">
      <progress id="parse-progress" max="100" value="0" style="inline-size:100%"></progress>
      <div id="parse-progress-text" class="mut"></div>
    </div>

    <details class="drawer" open>
      <summary>Wikipedia Parser (Split + Extract)</summary>
      <div class="field-grid">
        <label>Wikipedia URL or Page Name
          <input id="wiki-query" type="text" placeholder="e.g. Marie Curie or https://en.wikipedia.org/wiki/Ada_Lovelace">
        </label>
        <div class="group">
          <select id="wiki-type" aria-label="Document type">
            <option value="biography" selected>Biography</option>
            <option value="resume">Resume / CV</option>
            <option value="prospectus">Article / Prospectus</option>
          </select>
          <select id="wiki-extractor" aria-label="Extractor">
            <option value="li146" selected>LI.146 LoRA v5 (MLX)</option>
            <option value="classifier">Legacy Classifier (fast)</option>
          </select>
          <button type="button" class="primary" id="wiki-run">Parse &amp; Render</button>
        </div>
        <label style="display:flex;align-items:center;gap:.35rem;flex-direction:row">
          <input type="checkbox" id="wiki-llm"> Escalate ambiguous lines to local Qwen (127.0.0.1:8080)
        </label>
        <div id="wiki-status" class="mut"></div>
      </div>
    </details>

    <details class="drawer" open>
      <summary>Open Text Parser (Paste + Subject)</summary>
      <div class="field-grid">
        <label>Subject Name(s) (comma-separated for multi-subject)
          <input id="text-subject" type="text" placeholder="e.g. Marie Curie, Pierre Curie or Doctors Without Borders">
        </label>
        <label>Text to Split &amp; Extract
          <textarea id="text-body" rows="4" placeholder="Paste biography, resume, prospectus, team, or org text..."></textarea>
        </label>
        <div class="group">
          <select id="text-type" aria-label="Open text document type">
            <option value="biography" selected>Biography</option>
            <option value="resume">Resume / CV</option>
            <option value="prospectus">Article / Prospectus</option>
          </select>
          <select id="text-entity-kind" aria-label="Entity kind">
            <option value="person" selected>Person</option>
            <option value="organisation">Org / Team</option>
          </select>
          <select id="text-extractor" aria-label="Open text extractor">
            <option value="li146" selected>LI.146 LoRA v5 (MLX)</option>
            <option value="classifier">Legacy Classifier (fast)</option>
          </select>
          <button type="button" class="primary" id="text-run">Parse Text &amp; Render</button>
        </div>
        <div id="text-subject-pills" style="display:none;flex-wrap:wrap;gap:.3rem"></div>
        <label style="display:flex;align-items:center;gap:.35rem;flex-direction:row">
          <input type="checkbox" id="text-llm"> Escalate ambiguous lines to local Qwen (127.0.0.1:8080)
        </label>
        <div id="text-status" class="mut"></div>
      </div>
    </details>

    <details class="drawer" open>
      <summary>Credentials &amp; Milestones (12)</summary>
      <div id="list-creds" class="list-scroll"></div>
    </details>
    <details class="drawer">
      <summary>People — Synthetic (40)</summary>
      <div class="group" style="margin-top:.35rem">
        <select id="filter-arch"><option value="">All archetypes</option></select>
        <select id="filter-cal"><option value="">All calibrations</option><option value="over">over</option><option value="well">well</option><option value="under">under</option></select>
      </div>
      <div id="list-personas" class="list-scroll"></div>
    </details>
    <details class="drawer">
      <summary>Public Figures (10)</summary>
      <div id="list-public" class="list-scroll"></div>
    </details>
    <details class="drawer">
      <summary>Organisations (6)</summary>
      <div id="list-orgs" class="list-scroll"></div>
    </details>
    <details class="drawer">
      <summary>Catalogue Events (2,007)</summary>
      <search class="field-grid">
        <input id="ev-q" type="search" placeholder="Filter events by text or domain" aria-label="Filter catalogue events">
        <select id="ev-sector"><option value="">All sectors</option></select>
        <select id="ev-band"><option value="">All scale bands</option><option value="momentary">momentary</option><option value="minutes">minutes</option><option value="hours-day">hours-day</option><option value="weeks-months">weeks-months</option><option value="years">years</option><option value="lifetime-generations">lifetime-generations</option></select>
        <div class="group">
          <select id="ev-ch"><option value="expertise">Green (expertise)</option><option value="knowledge">Red (knowledge)</option><option value="learning">Red (learning — LI.83)</option><option value="impact">Blue (impact)</option><option value="skill_impact">Green+Blue</option><option value="prediction">Red grain (claim)</option></select>
          <select id="ev-tier"><option value="attested">attested</option><option value="measured">measured</option><option value="claimed">claimed</option></select>
        </div>
      </search>
      <div id="list-events" class="list-scroll"></div>
    </details>
    <details class="drawer">
      <summary>Custom Patch Builder</summary>
      <div class="field-grid">
        <label>Domain ID <input id="cust-domain" list="domain-list" placeholder="e.g. c.physics or f.biology_molecular"></label>
        <datalist id="domain-list"></datalist>
        <label>Label <input id="cust-label" type="text" placeholder="Short description"></label>
        <div class="group">
          <select id="cust-ch"><option value="expertise">Green (skill)</option><option value="knowledge">Red (knowledge)</option><option value="learning">Red (learning — LI.83)</option><option value="impact">Blue (impact)</option><option value="skill_impact">Green+Blue</option><option value="prediction">Red grain (claimed)</option></select>
          <select id="cust-tier"><option value="claimed">claimed</option><option value="attested">attested</option><option value="measured">measured</option></select>
          <input id="cust-mag" type="number" min="0.01" max="5" step="0.05" value="0.50" style="inline-size:4.5rem" aria-label="Magnitude">
        </div>
        <button type="button" class="primary" id="add-custom">Add Custom Patch</button>
      </div>
    </details>
  </aside>

  <main class="stage">
    <div id="compare-bar" class="hud-top" style="display:none">
      <button type="button" data-cmp="a">A</button>
      <button type="button" data-cmp="b">B</button>
      <button type="button" id="cmp-flip" title="Flip between A and B (shortcut: F)">Flip A &#8596; B</button>
      <button type="button" data-cmp="diff">Diff (A&#8722;B)</button>
      <button type="button" data-cmp="overlap">Overlap</button>
      <button type="button" data-cmp="a_only">Only A</button>
      <button type="button" data-cmp="b_only">Only B</button>
      <span id="cmp-flip-badge" class="mut" style="font-size:.75rem;margin-left:.35rem;white-space:nowrap"></span>
    </div>
    <canvas id="c" role="img" aria-label="Zoomable Life Image circular basemap"></canvas>
    <div id="pos" class="hud-bottom">Loading basemap...</div>
  </main>

  <aside class="inspector" aria-label="Domain inspector">
    <h2>Domain Inspector</h2>
    <div id="info"></div>
  </aside>

  <div id="legend-pop" popover="auto">
    <h2>Life Image Channels</h2>
    <p><span class="sw" style="background:var(--red)"></span><strong>Red:</strong> knowledge taken in (solid) &amp; claimed potential (grain)</p>
    <p><span class="sw" style="background:var(--green)"></span><strong>Green:</strong> demonstrated skill (doing / producing)</p>
    <p><span class="sw" style="background:var(--blue)"></span><strong>Blue:</strong> observed impact on outcomes</p>
    <p class="mut">Axes (LI.80): North = personal, South = public/global, East = abstract, West = tangible. Rings from centre outward: 16 sectors, 247 coarse fields, 1,634 fine domains. Saturation reflects tier (measured &gt; attested &gt; claimed). Drag to pan, scroll to zoom, click any slice to inspect.</p>
    <p class="mut"><strong>Compare Diff (#808080):</strong> A values are halved and added; B values are halved and their complement subtracted so B-only red appears dark red (#800000) rather than cyan. Use <strong>Flip A ↔ B</strong> (or press <code>F</code>) to toggle directly between A and B.</p>
  </div>

  <dialog id="json-dialog" closedby="any">
    <form method="dialog">
      <h2>JSON Patch Import / Export</h2>
      <p class="mut">Paste either a playground state object (<code>{{"patches": [...]}}</code>) or a raw JSON array of schema-valid evidence rows.</p>
      <textarea id="json-text" aria-label="JSON patch payload"></textarea>
      <div class="group" style="margin-top:.6rem; justify-content:flex-end">
        <button type="button" class="primary" id="apply-json">Apply Patch</button>
        <button value="close">Close</button>
      </div>
    </form>
  </dialog>

  <script>{_PLAYGROUND_JS}</script>
</body>
</html>"""
