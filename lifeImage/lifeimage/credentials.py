"""Credentials and scorecards bank (LI.102): schema, validator, loader, radius.

One record per standard instrument. Prevalence reuses the library v3 shape and validator (`library.validate_prevalence_v3`), and radius
reuses `depth.prevalence_radius` (LI.100); nothing here reimplements either.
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
KEYS = REQUIRED | {"implies_work", "prevalence_by_region", "note", "level"}  # optional: implies_work (LI.106), prevalence_by_region (LI.107)
REGIONS_FILE = Path(__file__).resolve().parents[1] / "data" / "library" / "credentials" / "regions.json"
PROVISIONAL_PREFIX = "equivalence:"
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
    return frozenset(ids)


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
        if not isinstance(d, dict) or not {"id", "channel"} <= set(d) <= {"id", "channel", "reason"} or not (isinstance(d["id"], str) and _DOMAIN.match(d["id"])):
            _bad("each domain is {id (dotted domain id), channel[, reason]}")
        if d["id"] not in known_domain_ids():
            _bad(f"domain id {d['id']!r} is in neither the coarse nor the fine vocabulary")
        if d["channel"] not in CHANNELS:
            _bad(f"domain channel is one of {list(CHANNELS)}")
        if "reason" in d and not _line(d["reason"], 300):
            _bad("domain reason is one non-empty line of at most 300 characters")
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
