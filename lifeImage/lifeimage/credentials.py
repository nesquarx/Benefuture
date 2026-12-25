"""Credentials and scorecards bank (LI.102, extended by LI.146(e)): schema, validator, loader, radius, instances.

One record per standard instrument. Prevalence reuses the library v3 shape and validator (`library.validate_prevalence_v3`), and radius
reuses `depth.prevalence_radius` (LI.100); nothing here reimplements either.

LI.146(e): a credential is a statement about a position in domains, not a domain. A record is its template: `domains` (with optional
weights) is the shape, the radius is the depth, optional `sections` give the maximum intensity and minimum pass per scored part, and
optional `patches` add specialisations. An unreported score is taken at the minimum pass, so withholding a weak score gains nothing.
Any field domain patches any qualification: its share of graduates at that level comes from `field_shares.json`.
"""
import json
import re
import unicodedata
import warnings
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

from .governed import governed
from .library import COHORTS, SOURCE_KEYS, SOURCE_KINDS, _line, _num, estimate_confidence_cap, validate_prevalence_v3
from .validate import ValidationError

KINDS = ("qualification", "licence", "certification", "test_score", "ranking", "award", "scholarship")  # award, scholarship: LI.108
POPULATION_KINDS = ("award", "scholarship")  # their basis states the population (share of it, or a count over it)
SCORECARD_KINDS = ("test_score", "ranking")
CHANNELS =("knowing", "doing")  # LI.37: a test of knowing makes red solid; an assessment of doing is green
REQUIRED = {"id", "names", "issuer", "kind", "frame", "scale", "domains", "prevalence", "source", "confidence"}
KEYS = REQUIRED | {"implies_work", "prevalence_by_region", "note", "level",
                   "sections", "patches", "shape_provenance"}  # optional: implies_work (LI.106), prevalence_by_region (LI.107)
REGIONS_FILE = Path(__file__).resolve().parents[1] / "data" / "library" / "credentials" / "regions.json"
PROVISIONAL_PREFIX = "equivalence:"
BANK_FILE = Path(__file__).resolve().parents[1] / "data" / "library" / "credentials" / "credentials_v1.jsonl"
FIELD_FILE = BANK_FILE.parent / "field_shares.json"
GRAPH_FILE = BANK_FILE.parents[1] / "local_loop" / "bf_domain_graph_v1.json"
DOMAIN_KEYS = {"id", "channel", "reason", "weight", "proxy_for"}
SECTION_KEYS = {"name", "domains", "min", "max", "min_pass", "max_intensity", "provenance", "min_pass_provenance"}
PATCH_KEYS = {"aliases", "domains", "extends", "field_share", "provenance"}
WORK_KEYS = {"kind", "agency", "rarity", "note"}
NAME_KEYS = {"text", "language", "region"}
FRAME_LEVELS = {
    "ISCED-2011": tuple(str(i) for i in range(0, 9)),
    "EQF": tuple(str(i) for i in range(1, 9)),
    "CEFR": ("A1", "A2", "B1", "B2", "C1", "C2"),
    "ISCO-08": tuple(str(i) for i in range(0, 10)),  # major group
}
FRAMES = tuple(FRAME_LEVELS) + ("none",)
_DOMAIN = re.compile(r"^[csf]\.[a-z][a-z0-9_]+$")
_ID = re.compile(r"^cred\.[a-z0-9_.]+$")


def normalise_alias(text):
    """An alias compared case-, space- and punctuation-insensitively."""
    folded = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", folded.lower().replace("+", " plus ")).strip()


@lru_cache(maxsize=1)
def known_regions():
    """Region strings a prevalence_by_region entry may use (`data/library/credentials/regions.json`)."""
    return frozenset(json.loads(REGIONS_FILE.read_text(encoding="utf-8"))["regions"])


@lru_cache(maxsize=1)
def known_domain_ids():
    """Domain ids of both vocabularies: coarse (`data/coarse/seed_v3.jsonl`) and fine (`fine_v1.jsonl` plus the expanded draft)."""
    root = Path(__file__).resolve().parents[1] / "data"
    ids = set()
    for rel in ("coarse/seed_v3.jsonl", "fine/fine_v1.jsonl", "fine/fine_v2_expanded_draft.jsonl"):
        p = root / rel
        if p.exists():
            ids |= {json.loads(l)["id"] for l in p.read_text(encoding="utf-8").splitlines() if l.strip()}
    return frozenset(ids) | graph_domain_ids()


@lru_cache(maxsize=1)
def _graph():
    return json.loads(GRAPH_FILE.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def graph_domain_ids():
    """Domain ids of the cleaned graph (LI.146): the committed base graph less the ids hygiene merges away."""
    merged = set(json.loads((BANK_FILE.parents[1] / "li146" / "domain_id_map.json").read_text(encoding="utf-8")))
    return frozenset(n["id"] for n in _graph()["nodes"]) - merged


@lru_cache(maxsize=1)
def field_table():
    """Graduates by ISCED-F broad field and ISCED level, with the graph domain to field map (`field_shares.json`)."""
    return json.loads(FIELD_FILE.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _graph_upstream():
    """domain id -> its upstream targets in the graph, strongest first."""
    up = {}
    for e in sorted(_graph()["edges"], key=lambda e: (-e.get("weight", 0), e["target"])):
        if e["rel"] == "upstream":
            up.setdefault(e["source"], []).append(e["target"])
    return up


def field_of(domain_id):
    """The ISCED-F broad field of a graph domain: its own mapping, else its strongest mapped upstream parent's; None if neither."""
    fields = field_table()["domain_field"]
    return fields.get(domain_id) or next((fields[t] for t in _graph_upstream().get(domain_id, []) if t in fields), None)


@lru_cache(maxsize=1)
def _domain_labels():
    ids = graph_domain_ids()
    return {n["label"].casefold(): n["id"] for n in _graph()["nodes"] if n["id"] in ids}


def field_domain(patch):
    """The graph domain a field patch names: a domain id, a field word (`aliases`) or a domain's label; None if none."""
    word = patch.strip().casefold()
    if word in graph_domain_ids():
        return word
    return field_table()["aliases"].get(word) or _domain_labels().get(word)


def _host_keys(url):
    """Strings a note may use to cite a URL: its host, the host without 'www.', the last two labels, and the second-level label."""
    host = (urlparse(url).netloc or "").lower().split(":")[0]
    if not host:
        return set()
    labels = host.split(".")
    keys = {host, host[4:] if host.startswith("www.") else host, ".".join(labels[-2:])}
    if len(labels) >= 2 and len(labels[-2]) > 3:
        keys.add(labels[-2])
    return keys


def note_citation_warnings(note, urls):
    """Warnings (never errors) when `note` names no source: none of the URLs' hosts (or their domain names) appear in it. Notes cite inline (LI.109)."""
    keys = set().union(*[_host_keys(u) for u in urls if isinstance(u, str)]) if any(isinstance(u, str) for u in urls) else set()
    if not keys:
        return []
    low = note.lower()
    if any(k in low for k in keys):
        return []
    return [f"note names no source; expected one of {sorted(keys)[:4]}"]


def is_provisional(pv):
    """A prevalence that is an estimate or an equivalence-derived figure: it may be replaced; a sourced one never is."""
    return pv["source"]["kind"] == "estimate" or str(pv["basis"]).startswith(PROVISIONAL_PREFIX)


def _bad(msg):
    raise ValidationError(f"credential: {msg}")


def _validate_source(src, conf):
    if not isinstance(src, dict) or set(src) != SOURCE_KEYS or src["kind"] not in SOURCE_KINDS:
        _bad(f"source is {{kind, name, url, year, region}} with kind one of {list(SOURCE_KINDS)}")
    if src["kind"] == "estimate":
        if src["name"] is not None or src["url"] is not None:
            _bad("an estimate source names and links nothing (never invent a citation)")
        if conf > estimate_confidence_cap():
            _bad(f"an estimate's confidence is at most {estimate_confidence_cap()}")
    elif src["kind"] == "approximation":
        if src["name"] is not None or src["url"] is not None:
            _bad("an approximation names no source and links none (its anchors are in the entry's notes)")
    elif not (_line(src["name"], 200) and _line(src["url"], 500) and src["url"].startswith(("http://", "https://"))):
        _bad(f"a {src['kind']} source needs a name and an http(s) url")
    if not (src["year"] is None or (isinstance(src["year"], int) and not isinstance(src["year"], bool) and 1800 <= src["year"] <= 2100)):
        _bad("source year is a whole year or null")
    if not (src["region"] is None or _line(src["region"], 100)):
        _bad("source region is one line or null")


PREVALENCE_EXTRAS = ("band", "share_global", "age_source", "share_global_by_stage", "share_pure", "context_rates", "typical_age", "share_by_relative_age", "share_by_birth_cohort", "share_by_prior_experience", "regional_input_share")  # LI.102 band; LI.109 global share and age source; LI.110 class share by actor stage; LI.111 pure share and sourced context rates
CONTEXT_RATE_KEYS = ("community", "demographics", "challenges")  # context keys served by prevalence.context_rates; stage and region have their own sources
CONTEXT_KEYS = ("stage", "age", "region", "birth_year", "prior_experience_years") + CONTEXT_RATE_KEYS  # LI.117: birth_year and prior_experience_years are read from sourced point rates only  # LI.113: age (years) against prevalence.typical_age gives the stage factor by relative advance


def _validate_prevalence_checked(pv):
    base = {k: v for k, v in pv.items() if k not in PREVALENCE_EXTRAS}
    validate_prevalence_v3(base)
    sg = pv.get("share_global")
    if "share_global" in pv:
        if not (_num(sg, 0, 1) and sg > 0):
            _bad("prevalence.share_global is a number in (0, 1]")
        if sg > base["share_engaged"]:
            _bad("prevalence.share_global (share of the world) cannot exceed the cohort share_engaged")
        if not _line(pv.get("age_source"), 600):
            _bad("prevalence.age_source (the population-by-age source, e.g. the UN WPP edition) is required with share_global")
    if "share_global_by_stage" in pv:
        gs = pv["share_global_by_stage"]
        if not isinstance(gs, dict) or not gs:
            _bad("prevalence.share_global_by_stage is a non-empty {stage: share}")
        for st, v in gs.items():
            if st not in COHORTS:
                _bad(f"prevalence.share_global_by_stage stage {st!r} is not one of {list(COHORTS)}")
            if not (_num(v, 0, 1) and v > 0):
                _bad(f"prevalence.share_global_by_stage[{st!r}] is a number in (0, 1]")
        if not _line(pv.get("age_source"), 600):
            _bad("prevalence.age_source (the population-by-age source) is required with share_global_by_stage")
    if "share_pure" in pv and not (_num(pv["share_pure"], 0, 1) and pv["share_pure"] > 0):
        _bad("prevalence.share_pure (the class's share of the known population) is a number in (0, 1]")
    if "context_rates" in pv:
        cr = pv["context_rates"]
        if not isinstance(cr, dict) or not cr:
            _bad("prevalence.context_rates is a non-empty {key: {label: {share, source, confidence}}}")
        for key, labels in cr.items():
            if key not in CONTEXT_RATE_KEYS:
                _bad(f"prevalence.context_rates key {key!r} is not one of {list(CONTEXT_RATE_KEYS)}")
            if not isinstance(labels, dict) or not labels:
                _bad(f"prevalence.context_rates[{key!r}] is a non-empty {{label: entry}}")
            for label, e in labels.items():
                if not _line(label, 80):
                    _bad(f"prevalence.context_rates[{key!r}] label {label!r} is a short line")
                if not isinstance(e, dict) or set(e) != {"share", "source", "confidence"}:
                    _bad(f"prevalence.context_rates[{key!r}][{label!r}] is exactly {{share, source, confidence}}")
                if not (_num(e["share"], 0, 1) and e["share"] > 0):
                    _bad(f"prevalence.context_rates[{key!r}][{label!r}].share is a number in (0, 1]")
                if not _line(e["source"], 200):
                    _bad(f"prevalence.context_rates[{key!r}][{label!r}].source names the source")
                if not _num(e["confidence"], 0, 1):
                    _bad(f"prevalence.context_rates[{key!r}][{label!r}].confidence is a number in [0, 1]")
    if "regional_input_share" in pv and not (_num(pv["regional_input_share"], 0, 1) and pv["regional_input_share"] > 0):
        _bad("prevalence.regional_input_share (the regional figure the class share was weighted from, LI.110) is a number in (0, 1]")
    if "typical_age" in pv:
        ta = pv["typical_age"]
        if not isinstance(ta, dict) or set(ta) != {"value", "source"} or not (_num(ta["value"], 0, 150) and ta["value"] > 0) or not _line(ta["source"], 200):
            _bad("prevalence.typical_age is {value, source}: the median age of attainment in years (in (0, 150]) and its source")
    if "share_by_relative_age" in pv:
        sra = pv["share_by_relative_age"]
        if "typical_age" not in pv:
            _bad("prevalence.share_by_relative_age needs prevalence.typical_age (the age it is relative to)")
        ok = isinstance(sra, list) and len(sra) >= 2 and all(isinstance(t, (list, tuple)) and len(t) == 2 and _num(t[0], 0, 100) and t[0] > 0
                                                           and _num(t[1], 0, 1) and t[1] > 0 for t in sra)
        if not ok or any(sra[i][0] >= sra[i + 1][0] for i in range(len(sra) - 1)):
            _bad("prevalence.share_by_relative_age is a list of at least two [relative age a > 0, share in (0, 1]] points with a strictly increasing")
    for k, lo in (("share_by_birth_cohort", 1000), ("share_by_prior_experience", 0)):
        if k in pv:
            sp = pv[k]
            pts = sp.get("points") if isinstance(sp, dict) else None
            if not (isinstance(sp, dict) and set(sp) == {"source", "points"} and _line(sp["source"], 200) and isinstance(pts, list) and len(pts) >= 2
                    and all(isinstance(t, (list, tuple)) and len(t) == 2 and _num(t[0], lo, 3000) and _num(t[1], 0, 1) and t[1] > 0 for t in pts)
                    and all(pts[i][0] < pts[i + 1][0] for i in range(len(pts) - 1))):
                _bad(f"prevalence.{k} is {{source, points}}: at least two [{'birth year' if lo else 'years of prior experience'}, share in (0, 1]] points, strictly increasing")
    if "age_source" in pv and "share_global" not in pv and "share_global_by_stage" not in pv:
        _bad("prevalence.age_source belongs with share_global or share_global_by_stage")
    pv = base
    if pv["source"]["kind"] != "estimate" and not pv["source"]["region"]:
        _bad("a sourced prevalence states its population's region (prevalence.source.region)")
    if str(pv["basis"]).startswith(PROVISIONAL_PREFIX) and pv["confidence"] > estimate_confidence_cap():
        _bad(f"an equivalence-derived prevalence's confidence is at most {estimate_confidence_cap()} (equivalence is an estimate)")


def _validate_domain(d):
    if not isinstance(d, dict) or not {"id", "channel"} <= set(d) <= DOMAIN_KEYS or not (isinstance(d["id"], str) and _DOMAIN.match(d["id"])):
        _bad("each domain is {id (dotted domain id), channel[, reason, weight, proxy_for]}")
    if d["id"] not in known_domain_ids():
        _bad(f"domain id {d['id']!r} is in neither the coarse nor the fine vocabulary")
    if d["channel"] not in CHANNELS:
        _bad(f"domain channel is one of {list(CHANNELS)}")
    if "reason" in d and not _line(d["reason"], 300):
        _bad("domain reason is one non-empty line of at most 300 characters")
    if "proxy_for" in d and not _line(d["proxy_for"], 120):
        _bad("domain proxy_for names the missing domain this one stands in for")
    if "weight" in d and not (_num(d["weight"], 0, 1) and d["weight"] > 0):
        _bad("domain weight is a number in (0, 1]")


def _validate_provenance(p, what):
    """A template number is sourced (an https URL) or marked assumed, with a note saying what was read or reasoned."""
    if not (isinstance(p, dict) and _line(p.get("note"), 600) and (p.get("assumed") is True or str(p.get("url", "")).startswith("https://"))):
        _bad(f"{what} needs {{url, note}} or {{assumed: true, note}}")


def _validate_shape(rec):
    """The LI.146(e) fields: domain weights, scored sections and patches."""
    if "sections" not in rec and "patches" not in rec and not any("weight" in d for d in rec["domains"]):
        return
    _validate_provenance(rec.get("shape_provenance"), "shape_provenance (weights and maximum intensities)")
    if "sections" in rec:
        secs, own, used = rec["sections"], {d["id"] for d in rec["domains"]}, set()
        if not isinstance(secs, list) or not secs:
            _bad("sections is a non-empty list")
        for x in secs:
            if not isinstance(x, dict) or set(x) != SECTION_KEYS or not _line(x["name"], 80) or x["name"] == "total":
                _bad(f"each section is exactly {sorted(SECTION_KEYS)}")
            if not (all(_num(x[k], 0, 1e9) for k in ("min", "max", "min_pass")) and x["min"] <= x["min_pass"] <= x["max"] and x["max"] > 0):
                _bad("a section has 0 <= min <= min_pass <= max")
            if not (_num(x["max_intensity"], 0, 1) and x["max_intensity"] > 0):
                _bad("max_intensity is a number in (0, 1]")
            if not x["domains"] or not set(x["domains"]) <= own & graph_domain_ids():
                _bad("section domains name the record's own domains, in the cleaned graph")
            used |= set(x["domains"])
            _validate_provenance(x["provenance"], "section scale")
            _validate_provenance(x["min_pass_provenance"], "min_pass")
        if len({x["name"] for x in secs}) != len(secs) or used != own:
            _bad("section names are unique and every domain of a sectioned record belongs to a section")
    patches = rec.get("patches", {})
    for key, p in patches.items():
        if not isinstance(p, dict) or not {"aliases", "domains", "provenance"} <= set(p) <= PATCH_KEYS or not p["domains"]:
            _bad(f"patch {key!r} is {{aliases, domains, provenance[, extends, field_share]}}")
        for d in p["domains"]:
            _validate_domain(d)
            if d["id"] not in graph_domain_ids():
                _bad(f"patch domain {d['id']!r} is not in the cleaned graph (propose it, never invent it)")
        _validate_provenance(p["provenance"], f"patch {key!r}")
        if "field_share" in p:
            fs = p["field_share"]
            if not (isinstance(fs, dict) and set(fs) == {"share", "provenance"} and _num(fs["share"], 0, 1) and fs["share"] > 0):
                _bad(f"patch {key!r} field_share is {{share in (0, 1], provenance}}")
            _validate_provenance(fs["provenance"], f"patch {key!r} field_share")
        seen, cur = set(), key
        while cur is not None:
            if cur in seen or cur not in patches:
                _bad(f"patch {key!r} extends a missing patch or itself")
            seen.add(cur)
            cur = patches[cur].get("extends")


def validate_credential(rec):
    """Raise ValidationError unless `rec` is a well-formed credential record; return it."""
    if not isinstance(rec, dict) or not REQUIRED <= set(rec) <= KEYS:
        _bad(f"keys must be {sorted(REQUIRED)} plus optionally implies_work")
    if not (isinstance(rec["id"], str) and _ID.match(rec["id"])):
        _bad("id is 'cred.' followed by lowercase letters, digits, dots and underscores")
    names = rec["names"]
    if not isinstance(names, list) or not names:
        _bad("names is a non-empty list of {text, language, region}")
    for n in names:
        if not isinstance(n, dict) or set(n) != NAME_KEYS or not _line(n["text"], 120) or not normalise_alias(n["text"]) \
                or not (isinstance(n["language"], str) and re.fullmatch(r"[a-z]{2,3}", n["language"])) \
                or not (n["region"] is None or _line(n["region"], 100)):
            _bad("each name is {text, language (ISO 639 code), region (or null)}")
    if len({normalise_alias(n["text"]) for n in names}) != len(names):
        _bad("alias repeated inside a record")
    if not _line(rec["issuer"], 200):
        _bad("issuer is one non-empty line")
    if rec["kind"] not in KINDS:
        _bad(f"kind is one of {list(KINDS)}")
    fr = rec["frame"]
    if not isinstance(fr, dict) or set(fr) != {"name", "level"} or fr["name"] not in FRAMES:
        _bad(f"frame is {{name, level}} with name one of {list(FRAMES)}")
    if fr["name"] == "none":
        if fr["level"] is not None:
            _bad("frame 'none' has level null")
    elif fr["level"] not in FRAME_LEVELS[fr["name"]]:
        _bad(f"frame level {fr['level']!r} is not a level of {fr['name']} ({list(FRAME_LEVELS[fr['name']])})")
    sc = rec["scale"]
    if sc is not None:
        if not isinstance(sc, dict) or set(sc) != {"min", "max", "bands"} or not _num(sc["min"], -1e9, 1e9) or not _num(sc["max"], -1e9, 1e9) \
                or not sc["min"] < sc["max"] or not isinstance(sc["bands"], list):
            _bad("scale is {min, max, bands} with min < max")
        for b in sc["bands"]:
            if not isinstance(b, dict) or not {"label", "min", "max"} <= set(b) <= {"label", "min", "max", "share"} or not _line(b["label"], 80) or not _num(b["min"], -1e9, 1e9) \
                    or not _num(b["max"], -1e9, 1e9) or b["min"] > b["max"] or b["min"] < sc["min"] or b["max"] > sc["max"]:
                _bad("scale bands are {label, min, max[, share]} within the scale")
            if "share" in b and not (_num(b["share"], 0, 1) and b["share"] > 0):
                _bad("a band share (of the cohort at or above the band's lower bound) is a number in (0, 1]")
    ds = rec["domains"]
    if not isinstance(ds, list) or not ds:
        _bad("domains is a non-empty list of {id, channel}")
    for d in ds:
        _validate_domain(d)
    _validate_shape(rec)
    if "note" in rec and not (isinstance(rec["note"], str) and rec["note"].strip() and len(rec["note"]) <= 600):
        _bad("note is a non-empty string of at most 600 characters")
    if "level" in rec and not (isinstance(rec["level"], int) and not isinstance(rec["level"], bool) and 1 <= rec["level"] <= 3):
        _bad("level is 1 (national system stage), 2 (graded or tiered credential) or 3 (award or scholarship)")
    if rec["kind"] in POPULATION_KINDS and "population:" not in str(rec["prevalence"].get("basis", "")):
        _bad("an award or scholarship states its population in the prevalence basis ('population: ...')")
    if "implies_work" in rec:
        iw = rec["implies_work"]
        if not isinstance(iw, list) or not iw:
            _bad("implies_work is a non-empty list of {kind, agency, rarity, note}")
        for w in iw:
            if not isinstance(w, dict) or set(w) != WORK_KEYS or not _line(w["kind"], 60) or not _line(w["note"], 200):
                _bad("implies_work entries are {kind, agency, rarity, note}")
            if w["agency"] != "producer":
                _bad("implies_work agency is producer (the holder produced the work)")
            if w["rarity"] != "per_work":
                _bad("implies_work rarity is 'per_work', never a share copied from the credential")
    if not _num(rec["confidence"], 0, 1):
        _bad("confidence is a number in [0, 1]")
    _validate_source(rec["source"], rec["confidence"])
    pv = rec["prevalence"]
    if not isinstance(pv, dict):
        _bad("prevalence is an object")
    band = pv.get("band")
    scorecard = rec["kind"] in SCORECARD_KINDS
    if scorecard:
        labels = {b["label"]: b for b in (sc or {}).get("bands", [])}
        if band not in labels:
            _bad("a test_score or ranking prevalence names its band (prevalence.band, one of scale.bands labels)")
        if "share" in labels[band] and labels[band]["share"] != pv.get("share_engaged"):
            _bad("band share must equal prevalence.share_engaged")
    elif "band" in pv:
        _bad("prevalence.band belongs to test_score and ranking records only")
    _validate_prevalence_checked(pv)
    if "prevalence_by_region" in rec:
        pr = rec["prevalence_by_region"]
        if not isinstance(pr, list) or not pr:
            _bad("prevalence_by_region is a non-empty list of {region, library v3 prevalence}")
        seen = set()
        for e in pr:
            if not isinstance(e, dict) or "region" not in e:
                _bad("each prevalence_by_region entry is a prevalence plus its region")
            if e["region"] not in known_regions():
                _bad(f"prevalence_by_region region {e['region']!r} is not in regions.json")
            if e["region"] in seen:
                _bad(f"prevalence_by_region repeats region {e['region']!r}")
            seen.add(e["region"])
            _validate_prevalence_checked({k: v for k, v in e.items() if k != "region"})
    if "note" in rec:
        urls = [rec["source"].get("url"), rec["prevalence"]["source"].get("url")] + [e["source"].get("url") for e in rec.get("prevalence_by_region", [])]
        for w in note_citation_warnings(rec["note"], urls):
            warnings.warn(f"{rec['id']}: {w}", RuntimeWarning, stacklevel=2)
    return rec


def validate_bank(records):
    """Every record valid, ids unique, and no alias (after normalisation) shared by two records."""
    ids, aliases = {}, {}
    for r in records:
        validate_credential(r)
        if r["id"] in ids:
            _bad(f"duplicate id {r['id']}")
        ids[r["id"]] = True
        for n in r["names"]:
            k = normalise_alias(n["text"])
            if aliases.setdefault(k, r["id"]) != r["id"]:
                _bad(f"duplicate alias {n['text']!r} in {aliases[k]} and {r['id']}")
    return records


def load_bank(path):
    """Read a credentials JSONL file and validate it as a bank."""
    with open(path, encoding="utf-8") as f:
        recs = [json.loads(l) for l in f if l.strip()]
    return validate_bank(recs)


def _pure_share(rec, log):
    """The pure share p and the stage its radius is read at: `prevalence.share_pure`, else (loudly) the record's own `share_engaged`."""
    from .degradation import record_degradation
    pv = rec["prevalence"]
    stage = pv["cohort"] if pv["cohort"] in COHORTS else "all"
    if "share_pure" in pv:
        return pv["share_pure"], stage
    record_degradation(rec["id"], "credential_radius", "record.prevalence.share_engaged",
                       "no prevalence.share_pure; used the record's share_engaged at its cohort", log)
    return pv["share_engaged"], stage


def _context_rate(rec, key, value):
    """(share, source, confidence) of context `key` = `value` from the record's own sourced rates, or None when it has none."""
    pv = rec["prevalence"]
    if key == "stage":
        share = (pv.get("share_global_by_stage") or {}).get(value)
        return None if share is None else (share, pv.get("age_source"), pv["confidence"])
    if key == "region":
        for e in rec.get("prevalence_by_region") or []:
            if e["region"] == value:
                return e["share_engaged"], e["source"]["name"] or e["source"]["url"] or e["basis"], e["confidence"]
        return None
    e = ((pv.get("context_rates") or {}).get(key) or {}).get(value)
    return None if e is None else (e["share"], e["source"], e["confidence"])


def _log_interp(pts, x):
    """log10 of the share at `x`, interpolated linearly in x between [x, share] points, held flat beyond the ends."""
    import math
    if x <= pts[0][0]:
        return math.log10(pts[0][1])
    if x >= pts[-1][0]:
        return math.log10(pts[-1][1])
    i = next(i for i in range(len(pts) - 1) if pts[i][0] <= x <= pts[i + 1][0])
    t = (x - pts[i][0]) / (pts[i + 1][0] - pts[i][0])
    return math.log10(pts[i][1]) + t * (math.log10(pts[i + 1][1]) - math.log10(pts[i][1]))


def _point_rate(rec, key, x, p):
    """(raw log10 shift, source, confidence) of context `key` (birth_year, prior_experience_years) = x from its sourced points, else None (LI.117)."""
    import math
    sp = rec["prevalence"].get({"birth_year": "share_by_birth_cohort", "prior_experience_years": "share_by_prior_experience"}[key])
    if sp is None or isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x):
        return None
    return _log_interp(sp["points"], x) - math.log10(p), sp["source"], rec["prevalence"]["confidence"]


def _age_rate(rec, age, p, stage=None):
    """(raw log10 shift, source, confidence) of the age context at actor `age` (years), or None when the record has no data for it (LI.115).

    Age is one more privilege context rate: the attainment share at the actor's relative age a = age / `typical_age`, from
    `share_by_relative_age` (log10 share interpolated linearly in a, held flat beyond the ends), else the share at the actor's explicit life
    `stage` from `share_global_by_stage`. Raw shift = log10(share / p), as for any other context rate. No typical age and no stage rate: None
    (unsourced; the factor is skipped, privileged == pure for it). The discount for age being a noisy marker is applied by the caller.
    """
    import math
    pv = rec["prevalence"]
    ta, pts = pv.get("typical_age"), pv.get("share_by_relative_age")
    if isinstance(age, bool) or not isinstance(age, (int, float)) or not math.isfinite(age) or age <= 0:
        return None
    if ta is not None and pts:
        ls = _log_interp(pts, age / ta["value"])
        return ls - math.log10(p), ta["source"], pv["confidence"]
    sr = _context_rate(rec, "stage", stage) if isinstance(stage, str) else None
    return None if sr is None else (math.log10(sr[0] / p), sr[1], sr[2])


def _validate_age_reliability(table):
    """Raise ValueError unless `table` gives every life stage of the table a reliability in [0, 1] (LI.118)."""
    want = ("early childhood", "middle childhood", "adolescence", "young adulthood", "adulthood", "older age")
    if not isinstance(table, dict) or set(table) != set(want):
        raise ValueError(f"age_marker_reliability needs exactly the stages {list(want)}")
    for k, v in table.items():
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0.0 <= v <= 1.0:
            raise ValueError(f"age_marker_reliability[{k!r}] must be a number in [0, 1], got {v!r}")


def _age_reliability(age, stage, log=None):
    """The age marker's reliability (LI.118): the governed table value for the actor's stated `stage`, else the stage containing `age`
    (`rarity.privilege.age_stage_upper`; infancy reads early childhood), else, with neither, the adulthood value, recorded loudly in `log`."""
    from .degradation import record_degradation
    table = governed("rarity.privilege.age_marker_reliability")
    _validate_age_reliability(table)
    if isinstance(stage, str):
        st = "early childhood" if stage == "infancy" else stage
        if st in table:
            return table[st]
    if isinstance(age, (int, float)) and not isinstance(age, bool) and age > 0:
        for st, hi in governed("rarity.privilege.age_stage_upper").items():
            if age <= hi:
                return table["early childhood" if st == "infancy" else st]
        return table["older age"]
    record_degradation("age_marker_reliability", "age_marker_reliability", "adulthood", "no stated stage and no usable age", log)
    return table["adulthood"]


def rarity_scores(rec, context=None, log=None):
    """{"pure": {p, radius}, "privileged": {p, radius, factors, capped_up, capped_down, unsourced}} (LI.111, softening LI.110).

    Pure: the equivalence class's share of the known population (`prevalence.share_pure`; absent, the record's `share_engaged`, loudly), radius by
    `depth.prevalence_radius`; never regional, never contextual.

    Privileged: pure p moved by soft factors read from an explicit `context` ({stage, region, community, demographics, challenges}; a value is a
    label or a list of labels; never inferred). A factor's rate is sourced (`share_global_by_stage[stage]` with `age_source`, the matching
    `prevalence_by_region` entry, or `prevalence.context_rates`); its log10 shift is `softness * log10(rate / pure p)` (negative when the context
    is rarer). The total is capped asymmetrically (LI.112): p may fall (the score rise) by at most a factor of `rarity.privilege.max_rarity_factor_up` when
    measured access is lower (`capped_up`), and rise by at most a factor of `max_rarity_factor_down` when it is higher (`capped_down`), so underprivileged talent is
    highlighted while identity cannot significantly disprivilege a legitimate outcome. p stays at most 1. A context value with
    no sourced rate is skipped and listed in `unsourced` as "key:label" (a key outside the five as just the key). `age` is a context rate read at the actor's relative age or life stage (LI.115), its raw shift discounted by `rarity.privilege.age_marker_reliability` for the actor's life stage (LI.118: the stated stage, else the stage of the stated age, else adulthood, loudly). No context: privileged == pure.
    """
    import math
    from .depth import prevalence_radius
    p, stage = _pure_share(rec, log)
    pure = {"p": p, "radius": prevalence_radius(stage, p)}
    soft = governed("rarity.privilege.softness")
    up, down = math.log10(governed("rarity.privilege.max_rarity_factor_up")), math.log10(governed("rarity.privilege.max_rarity_factor_down"))
    factors, unsourced = [], []
    ctx = context or {}
    for key, val in ctx.items():
        if key not in CONTEXT_KEYS:
            unsourced.append(key)
            continue
        if key == "stage" and "age" in ctx:
            continue  # the age factor serves the stage; counting both would double it
        for label in (val if isinstance(val, (list, tuple)) else [val]):
            if key == "age":
                ar = _age_rate(rec, label, p, ctx.get("stage") if isinstance(ctx.get("stage"), str) else None)
                stated = ctx.get("stage") if isinstance(ctx.get("stage"), str) else None
                rate = None if ar is None else (None, ar[1], ar[2], ar[0] * _age_reliability(label, stated, log))
            elif key in ("birth_year", "prior_experience_years"):
                pr = _point_rate(rec, key, label, p)
                rate = None if pr is None else (None, pr[1], pr[2], pr[0])
            else:
                rate = _context_rate(rec, key, label)
                rate = None if rate is None else (*rate, math.log10(rate[0] / p))
            if rate is None:
                unsourced.append(f"{key}:{label}")
                continue
            factors.append({"name": f"{key}:{label}", "source": rate[1], "confidence": rate[2], "log_shift": soft * rate[3]})
    total = sum(f["log_shift"] for f in factors)
    capped_up, capped_down = total < -up, total > down
    total = max(-up, min(down, total))
    pp = min(1.0, p * 10 ** total)
    return {"pure": pure, "privileged": {"p": pp, "radius": prevalence_radius(stage, pp), "factors": factors, "capped_up": capped_up, "capped_down": capped_down, "unsourced": unsourced}}


def credential_radius(rec, log=None):
    """The pure LI.100 radius of a record (float): `rarity_scores(rec)["pure"]["radius"]`."""
    return rarity_scores(rec, None, log)["pure"]["radius"]


@lru_cache(maxsize=1)
def _upstream_map():
    """domain id -> its strongest upstream link id, over the coarse and fine vocabularies."""
    root = Path(__file__).resolve().parents[1] / "data"
    up = {}
    for rel in ("coarse/seed_v3.jsonl", "fine/fine_v1.jsonl", "fine/fine_v2_expanded_draft.jsonl"):
        p = root / rel
        if not p.exists():
            continue
        for l in p.read_text(encoding="utf-8").splitlines():
            if not l.strip():
                continue
            r = json.loads(l)
            ups = [k for k in (r.get("links") or []) if k.get("rel") == "upstream"]
            if ups:
                up.setdefault(r["id"], max(ups, key=lambda k: k.get("weight", 0))["id"])
            else:
                up.setdefault(r["id"], None)
    for d, targets in _graph_upstream().items():
        up.setdefault(d, targets[0])
    return up


def coarse_field(domain_id):
    """The coarse field (an `s.` domain) of a domain: itself for `s.`, else follow the strongest upstream link until an `s.` is reached; None if unknown."""
    up, cur = _upstream_map(), domain_id
    for _ in range(6):
        if cur is None or cur not in up:
            return None
        if cur.startswith("s."):
            return cur
        cur = up[cur]
    return cur if cur and cur.startswith("s.") else None


def field_balance(records, limit=0.25):
    """{counts, share, flagged, unknown}: records by the coarse field of their first domain; `flagged` lists fields above `limit` (default 25%)."""
    counts, unknown = {}, 0
    for r in records:
        f = coarse_field(r["domains"][0]["id"])
        if f is None:
            unknown += 1
        else:
            counts[f] = counts.get(f, 0) + 1
    n = len(records) or 1
    share = {f: c / n for f, c in counts.items()}
    return {"counts": dict(sorted(counts.items(), key=lambda kv: -kv[1])), "share": share, "flagged": sorted(f for f, s in share.items() if s > limit), "unknown": unknown}


# ---- LI.146(e): a credential instance ----

@lru_cache(maxsize=1)
def _shipped():
    return {r["id"]: r for r in load_bank(BANK_FILE)}


def _patch_key(rec, patch):
    wanted = patch.strip().lower()
    for key, p in rec.get("patches", {}).items():
        if wanted == key or wanted in (a.lower() for a in p["aliases"]):
            return key
    return None


def _check_score(value, lo, hi, what):
    import math
    if not (_num(value, lo, hi) and not isinstance(value, bool) and math.isfinite(value)):
        raise ValidationError(f"credential score: {what} must be a number in [{lo}, {hi}], got {value!r}")


def _sections(rec, log):
    """The scored parts of a record: its `sections`, else for a test_score one part over the whole scale at the scale floor (loudly)."""
    if "sections" in rec:
        return rec["sections"]
    sc = rec.get("scale")
    if rec["kind"] != "test_score" or sc is None:
        return []  # rankings order the other way (1 is best) and are not pro-rated
    return [{"name": "total", "domains": [d["id"] for d in rec["domains"]], "min": sc["min"], "max": sc["max"], "min_pass": sc["min"],
             "max_intensity": 1.0}]


def _patch_entries(rec, patch, key, p, stage, events):
    """[(domain, depth)] of a patch and those it extends: each domain at its own rarity at this level (LI.146(e)).

    A patch's `field_share` is its share of the patch it extends (of the level, for a root), so a domain's share is the level's times
    the shares down to the patch that names it. A missing share keeps the parent's depth; a missing or assumed one is recorded."""
    from .degradation import record_degradation
    from .depth import prevalence_radius
    if key is None:
        record_degradation(rec["id"], "credential_field_share", "no content domains", f"no sourced field share for {patch!r}", events)
        return []
    chain = []
    while key is not None:
        chain.append(key)
        key = rec["patches"][key].get("extends")
    out = []
    for k in reversed(chain):
        fs = rec["patches"][k].get("field_share")
        if fs is None:
            record_degradation(rec["id"], "credential_field_share", "parent depth", f"no field share for {k!r}", events)
        else:
            p *= fs["share"]
            if fs["provenance"].get("assumed"):
                record_degradation(rec["id"], "credential_assumed_share", f"assumed share {fs['share']}", f"no sourced field share for {k!r}", events)
        depth = prevalence_radius(stage, p)
        out += [(d, depth) for d in rec["patches"][k]["domains"]]
    return out


def _field_entry(rec, domain, patch, p, stage, events):
    """[(domain entry, depth)] of a field patch: the level's share of adults x the field's share of graduates at that level."""
    from .degradation import record_degradation
    from .depth import prevalence_radius
    table, fr = field_table(), rec["frame"]
    code = table["record_level"].get(rec["id"]) or (table["level_of_frame"].get(fr["level"]) if fr["name"] == "ISCED-2011" else None)
    field = field_of(domain)
    share = table["percent"][code].get(field, 0) / 100 if code and field else 0
    if share <= 0:
        record_degradation(rec["id"], "credential_field_share", "level depth", f"no sourced field share for {patch!r}", events)
        share = 1.0
    elif code == "ISCED11_35" and rec["id"] not in table["vocational_records"]:
        record_degradation(rec["id"], "credential_field_share", "upper secondary vocational distribution",
                           "no field distribution for general upper secondary programmes", events)
    return [({"id": domain}, prevalence_radius(stage, p * share))]


def instantiate(record, patch=None, scores=None, issuer=None, *, log=None):
    """A credential instance painting two things (LI.146(e)): the achievement and the knowledge shown, each at its own depth.

    `achievement` is {level, depth, domains}: the credential at its level's rarity (`credential_radius`). `domains` lists
    {domain, intensity, depth}: each content domain at its own rarity at that level. A qualification's record domains are the
    achievement point and its content comes from patches; any other record's domains are its content.

    `record` is a bank id or a record; `patch` a patch key or alias; `scores` {section: score} or {"total": score} against `scale`.
    Intensity is max_intensity x weight x the score's position in its range, (score - min) / (max - min) (1 when unscored). An unreported section takes its `min_pass`.
    `score_source` is "reported" only when every section was, else "assumed_min_pass", and None for unscored credentials.
    On a qualification any other patch naming a field domain adds that domain at level share x field share (`field_shares.json`).
    A patch that names neither degrades loudly to no added content.
    """
    from .degradation import record_degradation
    rec = validate_credential(record) if isinstance(record, dict) else _shipped()[record]
    events = [] if log is None else log
    start = len(events)
    sections, scores = _sections(rec, events), dict(scores or {})
    weights = {d["id"]: d.get("weight", 1.0) for d in rec["domains"]}
    intensities, sources = {}, {}
    if not sections:
        if scores:
            raise ValidationError(f"credential score: {rec['id']} is not scored")
        intensities = dict(weights)
    else:
        total = None
        if "total" in scores:
            if len(scores) > 1:
                raise ValidationError("credential score: give section scores or a total, not both")
            total = scores.pop("total")
            _check_score(total, rec["scale"]["min"], rec["scale"]["max"], "total")
        unknown = set(scores) - {x["name"] for x in sections}
        if unknown:
            raise ValidationError(f"credential score: unknown section(s) {sorted(unknown)}")
        for x in sections:
            name = x["name"]
            if total is not None:
                fraction, sources[name] = (total - rec["scale"]["min"]) / (rec["scale"]["max"] - rec["scale"]["min"]), "reported"
            elif scores.get(name) is not None:
                _check_score(scores[name], x["min"], x["max"], name)
                fraction, sources[name] = (scores[name] - x["min"]) / (x["max"] - x["min"]), "reported"
            else:
                fraction, sources[name] = (x["min_pass"] - x["min"]) / (x["max"] - x["min"]), "assumed_min_pass"
                substitute = ("section min_pass", "score not reported") if "sections" in rec else ("scale minimum", "no sections with a min_pass")
                record_degradation(rec["id"], "credential_min_pass", *substitute, events)
            for d in x["domains"]:
                intensities[d] = max(intensities.get(d, 0.0), x["max_intensity"] * weights[d] * fraction)
    level_depth = credential_radius(rec, events)
    point = rec["kind"] == "qualification"
    content = {} if point else {d: (v, level_depth) for d, v in intensities.items()}
    key = None
    if patch is not None:
        key = _patch_key(rec, patch)
        domain = field_domain(patch) if key is None and point else None
        if key is None and domain is None:
            record_degradation(rec["id"], "credential_patch", "record domains", f"no patch {patch!r}", events)
        p, stage = _pure_share(rec, events)
        if domain:
            entries, key = _field_entry(rec, domain, patch, p, stage, events), domain
        else:
            entries = _patch_entries(rec, patch, key, p, stage, events)
        for d, depth in entries:
            v, old = content.get(d["id"], (0.0, 0.0))
            content[d["id"]] = (max(v, d.get("weight", 1.0)), max(old, depth))
    source = None if not sources else "reported" if set(sources.values()) == {"reported"} else "assumed_min_pass"
    achievement = {"level": dict(rec["frame"]), "depth": level_depth,
                   "domains": [{"domain": d, "intensity": v} for d, v in intensities.items()] if point else []}
    return {"credential": rec["id"], "patch": key, "issuer": issuer or rec["issuer"], "achievement": achievement,
            "domains": [{"domain": d, "intensity": v, "depth": depth} for d, (v, depth) in content.items()],
            "score_source": source, "section_score_source": sources, "strength": "strong",
            "degraded": [{k: r[k] for k in ("mechanism", "substitute", "reason")} for r in events[start:] if r["mechanism"] != "credential_radius"]}
