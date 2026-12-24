"""LI.146(e): a credential is a statement about a position in domains, not a domain.

A template (`data/library/li146/credential_templates.jsonl`) fixes the shape (domain ids and weights from the common curriculum or
test sections), the depth (rarity distance from the centre, LI.100 `depth.prevalence_radius`) and the maximum intensity per section;
a patch adds the specialisation. A scored credential is pro-rated against each section's maximum score; an unreported score is taken
at the section's minimum pass score, so withholding a weak score gains nothing.
"""
import json
import math
from functools import lru_cache
from pathlib import Path

from .degradation import record_degradation
from .depth import prevalence_radius
from .validate import ValidationError

DATA = Path(__file__).resolve().parents[1] / "data"
TEMPLATES = DATA / "library" / "li146" / "credential_templates.jsonl"
GRAPH = DATA / "library" / "local_loop" / "bf_domain_graph_v1.json"
ID_MAP = DATA / "library" / "li146" / "domain_id_map.json"
SCORING = ("scored", "threshold", "completion")
KINDS = ("test", "degree", "licence")


def _bad(msg):
    raise ValidationError(f"credential template: {msg}")


def _number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _fraction(x, what):
    if not (_number(x) and 0 < x <= 1):
        _bad(f"{what} is a number in (0, 1]")


def _provenance(p, what):
    """Every number is sourced (a URL) or marked assumed, with a note saying what was read or reasoned."""
    ok = isinstance(p, dict) and str(p.get("note") or "").strip() and (p.get("assumed") is True or str(p.get("url", "")).startswith("https://"))
    if not ok:
        _bad(f"{what} needs {{url, note}} or {{assumed: true, note}}")


@lru_cache(maxsize=1)
def domain_ids():
    """Domain ids of the cleaned graph: the committed base graph less the ids hygiene merges away."""
    nodes = json.loads(GRAPH.read_text(encoding="utf-8"))["nodes"]
    merged = set(json.loads(ID_MAP.read_text(encoding="utf-8")))
    return frozenset(n["id"] for n in nodes) - merged


def _domains(domains, what):
    if not domains:
        _bad(f"{what} names no domain")
    for d in domains:
        if d.get("id") not in domain_ids():
            _bad(f"{what}: {d.get('id')!r} is not a domain of the cleaned graph (propose it, never invent it)")
        _fraction(d.get("weight"), f"{what} weight")


def validate_template(t):
    """Raise ValidationError unless `t` is a well-formed template; return it."""
    if t.get("kind") not in KINDS or t.get("scoring") not in SCORING:
        _bad(f"kind is one of {KINDS} and scoring one of {SCORING}")
    if t.get("strength") not in ("strong", "weak"):
        _bad("strength is strong or weak")
    _fraction(t["depth"].get("p"), "depth.p")
    _provenance(t["depth"].get("provenance"), "depth.p")
    _provenance(t.get("weights_provenance"), "weights")
    if not t.get("sections"):
        _bad("no sections")
    for s in t["sections"]:
        _fraction(s.get("max_intensity"), "max_intensity")
        _domains(s.get("domains"), s["name"])
        if (t["scoring"] == "scored") != ("score" in s):
            _bad("exactly the scored templates have a score on every section")
        if "score" in s:
            sc = s["score"]
            if not (all(_number(sc.get(k)) for k in ("min", "max", "min_pass")) and 0 <= sc["min"] <= sc["min_pass"] <= sc["max"] and sc["max"] > 0):
                _bad("score is {min, max, min_pass} with 0 <= min <= min_pass <= max")
            _provenance(sc.get("scale_provenance"), "score scale")
            _provenance(sc.get("min_pass_provenance"), "min_pass")
    for name, p in t.get("patches", {}).items():
        _domains(p.get("domains"), f"patch {name}")
        _provenance(p.get("provenance"), f"patch {name}")
    return t


@lru_cache(maxsize=1)
def load_templates():
    """{template id: validated template}."""
    out = {}
    for line in TEMPLATES.read_text(encoding="utf-8").splitlines():
        if line.strip():
            t = validate_template(json.loads(line))
            if t["id"] in out:
                _bad(f"duplicate id {t['id']}")
            out[t["id"]] = t
    return out


def _patch_key(template, patch):
    wanted = patch.strip().lower()
    for key, p in template.get("patches", {}).items():
        if wanted == key or wanted in (a.lower() for a in p.get("aliases", [])):
            return key
    return None


def _check_score(value, lo, hi, what):
    if not (_number(value) and lo <= value <= hi):
        raise ValidationError(f"credential score: {what} must be a number in [{lo}, {hi}], got {value!r}")


def _section_fractions(t, scores):
    """Per section: (fraction of the maximum, 'reported' | 'assumed_min_pass' | None)."""
    sections = t["sections"]
    scores = dict(scores or {})
    if t["scoring"] != "scored":
        if scores:
            raise ValidationError(f"credential score: {t['id']} is not scored")
        return {s["name"]: (1.0, None) for s in sections}
    if "total" in scores:
        total = t.get("total")
        if total is None or len(scores) > 1:
            raise ValidationError(f"credential score: {t['id']} takes either section scores or a total it declares")
        _check_score(scores["total"], total["min"], total["max"], "total")
        return {s["name"]: (scores["total"] / total["max"], "reported") for s in sections}
    unknown = set(scores) - {s["name"] for s in sections}
    if unknown:
        raise ValidationError(f"credential score: unknown section(s) {sorted(unknown)}")
    out = {}
    for s in sections:
        sc, name = s["score"], s["name"]
        if scores.get(name) is None:
            out[name] = (sc["min_pass"] / sc["max"], "assumed_min_pass")
        else:
            _check_score(scores[name], sc["min"], sc["max"], name)
            out[name] = (scores[name] / sc["max"], "reported")
    return out


def instantiate(template, patch=None, scores=None, issuer=None, *, log=None):
    """A credential instance: per-domain intensities in [0, 1], depth, score_source and strength.

    `template` is an id or a template dict; `patch` a patch key or alias; `scores` {section: score} or {"total": score}.
    A patch the template lacks degrades loudly to the core. `score_source` is None for unscored credentials.
    """
    t = validate_template(template) if isinstance(template, dict) else load_templates()[template]
    fractions = _section_fractions(t, scores)
    degraded = [] if log is None else log
    start = len(degraded)
    parts = [(s["max_intensity"] * fractions[s["name"]][0], s["domains"]) for s in t["sections"]]
    key = None
    if patch is not None:
        key = _patch_key(t, patch)
        if key is None:
            record_degradation(t["id"], "credential_patch", "template core", f"no patch {patch!r}", degraded)
        else:
            parts.append((1.0, t["patches"][key]["domains"]))
    intensities = {}
    for level, domains in parts:
        for d in domains:
            intensities[d["id"]] = max(intensities.get(d["id"], 0.0), level * d["weight"])
    sources = {name: src for name, (_, src) in fractions.items()}
    if t["scoring"] != "scored":
        source = None
    else:  # "reported" only if every section was
        source = "reported" if set(sources.values()) == {"reported"} else "assumed_min_pass"
    return {"template": t["id"], "patch": key, "issuer": issuer, "intensities": intensities,
            "depth": prevalence_radius(t["stage"], t["depth"]["p"], log=degraded), "score_source": source,
            "section_score_source": sources, "strength": t["strength"],
            "degraded": [{k: r[k] for k in ("mechanism", "substitute", "reason")} for r in degraded[start:]]}
