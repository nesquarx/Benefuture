"""Event depth and per-domain depth profiles (LI.82).

`depth` in [0, 1] is the developmental or frontier depth of the activity an event supports: a child learning preschool science sits near
the centre (0), a researcher uncovering new facets at the rim (1). It is deterministic and reads only evidence already in the event; it is
never set by an agent without a basis. Every event carries `depth_basis`:

  stated   an explicit marker in the event: a developmental stage (preschool ... postdoctoral), an explicit child age, a credential or skill
           tier (novice, certified, senior, world-class), or a frontier marker (discovers a new, pioneers, breakthrough);
  derived  only indirect evidence: the catalogue's extreme flag, a stated routine, role seniority in a wave-1 answer, age as experience
           for work kinds; weaker, averaged;
  default  none: the governed default (`depth.default`), flagged in every output and never counted as support for a profile.

Combination (stated): a stage anchor, else the mean of the tier anchors, the mean of the two when both are present; a frontier marker
then sets the depth to the frontier anchor, except on a school-stage event (anchor below `depth.frontier_school_cap`), which it only lifts
by `depth.frontier_school_bump`. Competence basis (shown or implied) has no monotone link to depth and is not used. All anchors are
governed (`lifeimage/governed.py`, `depth.*`).

Profiles (`build_profiles`): for each domain with at least `depth.min_support` non-default events, the quantiles (5, 25, 50, 75, 95), a
proposed `[r_min, r_max]` (the 5th-95th percentile span padded by `depth.profile_pad`), and the shape that fits the radial width
profile: a diamond (triangular: widening to a mode and tapering to a point at both ends) or a dual bell (two Gaussians). Thinner domains
get none and are listed with their counts.
"""
import math
import re

from .degradation import record_degradation
from .governed import governed

DEPTH_BASES = ("stated", "derived", "default")
QUANTILES = (5, 25, 50, 75, 95)


def _a(name):
    return governed(f"depth.anchor.{name}")


# ---- markers (text) ----

_STAGES = [   # (anchor, regex); the highest matching stage wins
    ("birth", r"\b(born|birth|newborn\w*)\b"),
    ("preschool", r"\b(pre-?school\w*|kindergarten\w*|nursery|toddler\w*|infant\w*|baby|babies|playgroup)\b"),
    ("primary", r"\b(primary school\w*|elementary\w*|first[- ]grade\w*|second[- ]grade\w*|third[- ]grade\w*|grade [1-3]\b|reception class|"
                r"schoolchild\w*|schoolboy|schoolgirl|learns? to (read|write|count|spell|add|tie)\b)"),
    ("primary_end", r"\b(primary school (graduation|leaving)|finish(es)? primary|completes primary)\b"),
    ("secondary", r"\b(secondary school\w*|high[- ]school\w*|middle school\w*|junior high|lower secondary|upper secondary)"),
    ("secondary_end", r"\b(secondary school (graduation|leaving)|school[- ]leaving|matriculat\w*|graduates? (from )?high school|completes secondary)\b"),
    ("vocational", r"\b(vocational\w*|apprentice\w*|trainee\w*|on-the-job training)\b"),
    ("undergraduate", r"\b(undergraduate\w*|bachelor\w*|college student\w*|university student\w*|freshman|first-year (university|college)|sophomore)\b"),
    ("graduate", r"\b(master'?s (degree|student|thesis)|masters? (degree|student)|graduate student\w*|postgraduate\w*|mba|grad school)\b"),
    ("doctoral", r"\b(ph\.?d\.?\w*|doctoral\w*|doctorate\w*|thesis defen[cs]e)\b"),
    ("postdoctoral", r"\b(post-?doc\w*|postdoctoral\w*)\b"),
]
_TIERS = [
    ("novice", r"\b(novice\w*|beginner\w*|first lesson|intern|interns|learner\w*|rookie\w*|first day (at|of|on)|amateur)\b"),
    ("certified", r"\b(certificate\w*|certified|licen[cs]ed?|diploma\w*|qualified|journeyman|accredited)\b"),
    ("experienced", r"\b(experienced|veteran\w*|senior|seasoned|expert\w*|decades? of|years of experience)\b"),
    ("master", r"\b(master (craftsman|craftswoman|carpenter|chef|plumber|mason|\w*smith|builder|electrician)|grandmaster\w*|professor\w*|"
               r"principal (investigator|scientist|engineer)|consultant surgeon|lead (researcher|engineer|surgeon|scientist|designer))\b"),
    ("world_class", r"\b(world[- ]class|world record\w*|olympic\w*|gold medal\w*|nobel\w*|record-breaking|leading expert\w*|megastructure\w*|global award\w*|fields medal\w*|turing award\w*|pulitzer\w*|world champion\w*|unique achievement\w*)\b"),
]
_FRONTIER = (r"(discover(s|ed|ing)? (a |an |the |some )?(new|previously unknown|novel)|\bnew (method|technique|theory|species|drug|algorithm|material|proof|"
             r"compound|facet|facets|particle|law|treatment|finding)s?\b|first[- ]ever|first in the world|breakthrough\w*|pioneer\w*|\binvent\w*|\bnovel\b|"
             r"previously unknown|\bunpublished\b|\bfrontier\b|prov(es|ed|ing) (a |the )?(conjecture|theorem)|proof of (a |the )?(conjecture|theorem)|state[- ]of[- ]the[- ]art|uncover\w* (new|facets))")
_ROUTINE = r"\b(every (morning|day|evening|night|weekday)|each (morning|day|weekday|evening)|daily|routine|as usual|as on most days|nightly|habitual\w*)\b"
_AGE = re.compile(r"\b(\d{1,2})[- ]years?[- ]old\b|\baged (\d{1,2})\b(?![-+])", re.I)
_ROLE_JUNIOR = r"\b(junior|assistant|trainee\w*|apprentice\w*|intern|novice\w*|student\w*|pupil\w*|learner\w*|beginner\w*)\b"
_ROLE_SENIOR = r"\b(senior|lead|chief|principal|head|director|master|expert\w*|professor\w*|veteran\w*|specialist\w*)\b"

_STAGE_RE = [(n, re.compile(rx, re.I)) for n, rx in _STAGES]
_TIER_RE = [(n, re.compile(rx, re.I)) for n, rx in _TIERS]
_FRONTIER_RE, _ROUTINE_RE = re.compile(_FRONTIER, re.I), re.compile(_ROUTINE, re.I)
_ROLE_JUNIOR_RE, _ROLE_SENIOR_RE = re.compile(_ROLE_JUNIOR, re.I), re.compile(_ROLE_SENIOR, re.I)


def _clip(x):
    return max(0.0, min(1.0, x))


def event_depth(text, *, extreme=None, role_text=""):
    """Depth of one event from its text (and, as derived evidence only, the extreme flag and a wave-1 answer's role text).

    Returns {"depth", "basis", "evidence": [(kind, name, anchor value)]}; the evidence list is empty exactly when the basis is default."""
    stated, evidence = {}, []
    stages = [(n, _a(n)) for n, rx in _STAGE_RE if rx.search(text)]
    m = _AGE.search(text)
    if m:
        age = int(m.group(1) or m.group(2))
        if age <= governed("depth.child_age_preschool_max"):
            stages.append(("age_preschool", _a("preschool")))
        elif age <= governed("depth.child_age_primary_max"):
            stages.append(("age_primary", _a("primary")))
        elif age <= governed("depth.child_age_secondary_max"):
            stages.append(("age_secondary", _a("secondary")))
    tiers = [(n, _a(n)) for n, rx in _TIER_RE if rx.search(text)]
    frontier = _FRONTIER_RE.search(text) is not None
    evidence += [("stage", n, v) for n, v in stages] + [("tier", n, v) for n, v in tiers] + ([("frontier", "frontier", _a("frontier"))] if frontier else [])
    stage = max(v for _, v in stages) if stages else None
    tier = sum(v for _, v in tiers) / len(tiers) if tiers else None
    base = stage if tier is None else tier if stage is None else (stage + tier) / 2
    if frontier:
        f = _a("frontier")
        if base is None:
            depth = f
        elif base < governed("depth.frontier_school_cap"):
            depth = base + governed("depth.frontier_school_bump")
        else:
            depth = max(base, f)
        return {"depth": round(_clip(depth), 4), "basis": "stated", "evidence": evidence}
    if base is not None:
        return {"depth": round(_clip(base), 4), "basis": "stated", "evidence": evidence}
    weak = []
    if _ROUTINE_RE.search(text):
        weak.append(("routine", "routine", _a("routine")))
    if extreme in ("trivial", "peak"):
        weak.append(("flag", extreme, _a(extreme)))
    if role_text:
        if _ROLE_SENIOR_RE.search(role_text):
            weak.append(("role", "senior", _a("role_senior")))
        elif _ROLE_JUNIOR_RE.search(role_text):
            weak.append(("role", "junior", _a("role_junior")))
    if weak:
        return {"depth": round(_clip(sum(v for _, _, v in weak) / len(weak)), 4), "basis": "derived", "evidence": weak}
    return {"depth": governed("depth.default"), "basis": "default", "evidence": []}


def check_depth(depth, basis, evidence=None):
    """Validate a depth field pair; raises ValueError. A default must equal the governed default and a stated or derived depth needs
    evidence when the caller has it (`evidence` not None)."""
    if isinstance(depth, bool) or not isinstance(depth, (int, float)) or not 0.0 <= depth <= 1.0:
        raise ValueError(f"depth must be a number in [0, 1], not {depth!r}")
    if basis not in DEPTH_BASES:
        raise ValueError(f"depth_basis must be one of {DEPTH_BASES}, not {basis!r}")
    if basis == "default" and depth != governed("depth.default"):
        raise ValueError(f"a default depth equals depth.default ({governed('depth.default')}), not {depth}")
    if basis != "default" and evidence is not None and not evidence:
        raise ValueError(f"basis {basis!r} needs evidence")
    return depth


def check_fields(obj):
    """Validate the optional depth fields of an event or row: both or neither."""
    has = ("depth" in obj, "depth_basis" in obj)
    if has == (False, False):
        return obj
    if not all(has):
        raise ValueError("depth and depth_basis come together")
    check_depth(obj["depth"], obj["depth_basis"])
    return obj


# ---- generator kinds (eventgen rows) ----

_KIND_STAGE = {"preschool": "preschool", "school_start": "primary", "primary_complete": "primary_end", "secondary_start": "secondary",
               "secondary_complete": "secondary_end", "tertiary_start": "undergraduate", "tertiary_complete": "bachelor_end",
               "vocational_training_start": "vocational"}
_WORK_KINDS = frozenset(("industry_work_start", "service_work_start", "farm_work_start", "self_employment_start", "job_change", "reemployment",
                         "retirement"))
MIN_WORKING_AGE_NAME = "eventgen.min_working_age"


def kind_depth(key, age):
    """(depth, basis) of a generated event of kind `key` at person age `age`: education kinds by their stated stage, work kinds by age as
    experience (derived), a child's age as a stage (stated); everything else the default."""
    if key in _KIND_STAGE:
        return _a(_KIND_STAGE[key]), "stated"
    if key in _WORK_KINDS:
        lo = governed(MIN_WORKING_AGE_NAME)
        return round(_clip(governed("depth.work_base") + governed("depth.work_slope_per_year") * max(0.0, age - lo)), 4), "derived"
    if age <= governed("depth.child_age_preschool_max"):
        return _a("preschool"), "stated"
    return governed("depth.default"), "default"


# ---- profiles ----

def quantile(xs, q):
    """Linear-interpolation quantile (q in [0, 100]) of a sorted list."""
    if not xs:
        raise ValueError("no values")
    pos = (len(xs) - 1) * q / 100.0
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def _tri_loglik(xs, a, b, m):
    eps = 1e-3
    ll = 0.0
    for x in xs:
        if x < m:
            d = 2 * (x - a) / ((b - a) * (m - a)) if m > a else 0.0
        else:
            d = 2 * (b - x) / ((b - a) * (b - m)) if b > m else 0.0
        ll += math.log(max(d, eps))
    return ll


def _gmm(xs):
    """Two-component Gaussian mixture by a fixed number of EM steps from the 25th/75th percentiles (deterministic)."""
    floor, s = governed("depth.bell_sd_floor"), sorted(xs)
    mu = [quantile(s, 25), quantile(s, 75)]
    if mu[1] - mu[0] < 1e-9:
        mu = [s[0], s[-1]]
    sd, w = [max(floor, (s[-1] - s[0]) / 4)] * 2, [0.5, 0.5]
    n = len(xs)

    def pdf(x, k):
        return w[k] * math.exp(-0.5 * ((x - mu[k]) / sd[k]) ** 2) / (sd[k] * math.sqrt(2 * math.pi))
    for _ in range(80):
        r = []
        for x in xs:
            p = [pdf(x, 0), pdf(x, 1)]
            t = (p[0] + p[1]) or 1e-300
            r.append((p[0] / t, p[1] / t))
        for k in (0, 1):
            nk = sum(ri[k] for ri in r) or 1e-9
            w[k] = nk / n
            mu[k] = sum(ri[k] * x for ri, x in zip(r, xs)) / nk
            sd[k] = max(floor, math.sqrt(sum(ri[k] * (x - mu[k]) ** 2 for ri, x in zip(r, xs)) / nk))
    ll = sum(math.log(max(pdf(x, 0) + pdf(x, 1), 1e-300)) for x in xs)
    order = sorted((0, 1), key=lambda k: mu[k])
    return {"mu": [mu[k] for k in order], "sd": [sd[k] for k in order], "w": [w[k] for k in order]}, ll


def fit_shape(depths):
    """Fit the radial width profile of a domain: "diamond" (triangular on the sample's range, mode by grid search) or "dual_bell"
    (two Gaussians, chosen only if BIC beats the diamond by `depth.bic_margin`, each weight >= `depth.bell_min_weight` and the centres
    >= `depth.bell_min_sep_sd` pooled standard deviations apart). Returns {"shape", "params", "bic": {...}}."""
    xs = sorted(depths)
    n = len(xs)
    span = xs[-1] - xs[0]
    delta = 0.02 * span + 1e-3
    a, b = max(-delta, xs[0] - delta), min(1.0 + delta, xs[-1] + delta)   # triangle support: the sample's own range, a hair wider
    if b - a < governed("depth.min_width"):
        mid = (a + b) / 2
        a, b = mid - governed("depth.min_width") / 2, mid + governed("depth.min_width") / 2
    best_m, best_ll = None, -math.inf
    for i in range(1, 20):
        m = a + (b - a) * i / 20
        ll = _tri_loglik(xs, a, b, m)
        if ll > best_ll:
            best_m, best_ll = m, ll
    bic_tri = -2 * best_ll + 3 * math.log(n)
    tri = {"shape": "diamond", "params": {"a": round(a, 4), "mode": round(best_m, 4), "b": round(b, 4)}}
    gm, gll = _gmm(xs)
    bic_gm = -2 * gll + 5 * math.log(n)
    pooled = math.sqrt((gm["sd"][0] ** 2 + gm["sd"][1] ** 2) / 2)
    ok = (min(gm["w"]) >= governed("depth.bell_min_weight") and (gm["mu"][1] - gm["mu"][0]) >= governed("depth.bell_min_sep_sd") * pooled
          and bic_gm + governed("depth.bic_margin") <= bic_tri)
    bic = {"diamond": round(bic_tri, 2), "dual_bell": round(bic_gm, 2)}
    if ok:
        return {"shape": "dual_bell", "params": {"mu": [round(v, 4) for v in gm["mu"]], "sd": [round(v, 4) for v in gm["sd"]],
                                                 "w": [round(v, 4) for v in gm["w"]]}, "bic": bic}
    return {**tri, "bic": bic}


def build_profiles(items, min_support=None):
    """Per-domain depth profiles from `items`, an iterable of (domain ids, depth, basis).

    Default-basis items are counted (`n_default`) but never enter quantiles, the span or the shape, and never count as support.
    Returns {"min_support", "domains": {id: profile}, "no_profile": [{"domain", "n", "n_default", "reason"}]} with sorted keys."""
    min_support = governed("depth.min_support") if min_support is None else min_support
    vals, ndef = {}, {}
    for doms, depth, basis in items:
        for d in doms:
            vals.setdefault(d, [])
            ndef.setdefault(d, 0)
            if basis == "default":
                ndef[d] += 1
            else:
                vals[d].append(depth)
    out, none = {}, []
    for d in sorted(vals):
        xs = sorted(vals[d])
        if len(xs) < min_support:
            none.append({"domain": d, "n": len(xs), "n_default": ndef[d],
                         "reason": f"{len(xs)} non-default events < minimum support {min_support}"})
            continue
        q = {str(k): round(quantile(xs, k), 4) for k in QUANTILES}
        fit = fit_shape(xs)
        spread = quantile(xs, 95) - quantile(xs, 5)
        pad = governed("depth.profile_pad") * spread
        r_min, r_max = max(0.0, quantile(xs, 5) - pad), min(1.0, quantile(xs, 95) + pad)
        if r_max - r_min < governed("depth.min_width"):
            mid = (r_min + r_max) / 2
            r_min, r_max = max(0.0, mid - governed("depth.min_width") / 2), min(1.0, mid + governed("depth.min_width") / 2)
        out[d] = {"n": len(xs), "n_default": ndef[d], "quantiles": q, "r_min": round(min(r_min, quantile(xs, 50)), 4),
                  "r_max": round(max(r_max, quantile(xs, 50)), 4), "shape": fit["shape"], "shape_params": fit["params"], "bic": fit["bic"]}
        out[d]["params"] = out[d].pop("shape_params")
    return {"min_support": min_support, "domains": out, "no_profile": none}


# ---- composite event positioning (LI.87) ----

def _validate_positive_count(val, label):
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val) or val < 1:
        raise ValueError(f"{label} count must be a finite number >= 1, not {val!r}")
    return float(val)


def _validate_entity_count(entity_count):
    if entity_count is None or entity_count == "unknown":
        return None
    if isinstance(entity_count, str):
        if entity_count in ("first", "routine", "nth"):
            return entity_count
        raise ValueError(f"unknown entity count token {entity_count!r}")
    return _validate_positive_count(entity_count, "entity")


def _personal_outlier_lift(entity_count=None, entity_percentile=None, population_median_entity=None, unique_contribution=False):
    """Upper-tail personal repetition or unique-contribution lift in [0, 1] (LI.87).

    Ordinary personal repetition adds 0 lift; only an extreme upper-tail outlier (doing it far more than
    typical practitioners or high population percentile) or making something uniquely contributive lifts toward the rim.
    """
    if not isinstance(unique_contribution, bool):
        raise ValueError(f"unique_contribution must be bool, not {unique_contribution!r}")
    ent = _validate_entity_count(entity_count)
    p_lift = 0.0
    if entity_percentile is not None:
        if (
            isinstance(entity_percentile, bool)
            or not isinstance(entity_percentile, (int, float))
            or not math.isfinite(entity_percentile)
            or not 0.0 <= float(entity_percentile) <= 1.0
        ):
            raise ValueError(f"entity_percentile must be in [0, 1], not {entity_percentile!r}")
        floor = governed("depth.composite.entity_outlier_percentile_floor")
        if float(entity_percentile) > floor:
            p_lift = _clip((float(entity_percentile) - floor) / (1.0 - floor))

    r_lift = 0.0
    if population_median_entity is not None:
        med = _validate_positive_count(population_median_entity, "population_median_entity")
        if isinstance(ent, float) and ent > med:
            r_lift = _clip(math.log10(ent / med) / governed("depth.composite.entity_outlier_log10_scale"))

    if unique_contribution:
        return 1.0
    return max(p_lift, r_lift)


def calibrated_prevalence_depth(population_share=None, regularity_per_year=None):
    """LI.90 calibrated radial depth in [0, 1] from population prevalence and yearly regularity.

    - p = 1.0, daily (f = 365/yr)  -> 0.0 (centre)
    - p = 0.5, daily (f = 365/yr)  -> 0.5 (halfway)
    - p = 1.0, half-log irreg      -> 0.5 (halfway)
    - p -> 0 or f = 1/lifespan     -> ~1.0 (outer edge)
    Returns None when neither signal is given.
    """
    if population_share is None and regularity_per_year is None:
        return None
    d_prev = 0.0
    if population_share is not None:
        if (
            isinstance(population_share, bool)
            or not isinstance(population_share, (int, float))
            or not math.isfinite(population_share)
            or not 0.0 < float(population_share) <= 1.0
        ):
            raise ValueError(f"population_share must be in (0, 1], not {population_share!r}")
        u = max(0.0, -math.log10(float(population_share)))
        d_prev = u / (u + math.log10(2.0))
    d_irreg = 0.0
    if regularity_per_year is not None:
        if (
            isinstance(regularity_per_year, bool)
            or not isinstance(regularity_per_year, (int, float))
            or not math.isfinite(regularity_per_year)
            or float(regularity_per_year) <= 0.0
        ):
            raise ValueError(f"regularity_per_year must be finite > 0, not {regularity_per_year!r}")
        f_max = governed("depth.calibration.daily_freq")
        f_min = 1.0 / governed("depth.calibration.lifetime_span_years")
        ratio = max(1.0, f_max / float(regularity_per_year))
        d_irreg = _clip(math.log10(ratio) / math.log10(f_max / f_min))
    return round(_clip(1.0 - (1.0 - d_prev) * (1.0 - d_irreg)), 4)


def repetition_depth(
    world_count=None,
    entity_count=None,
    *,
    entity_percentile=None,
    population_median_entity=None,
    unique_contribution=False,
    population_share=None,
    regularity_per_year=None,
):
    """Map LI.76/LI.87/LI.90 aggregated rarity/prevalence & asymmetric personal outlier repetition onto [0, 1], or None."""
    world_d = calibrated_prevalence_depth(population_share=population_share, regularity_per_year=regularity_per_year)
    if world_d is None and world_count is not None:
        w = _validate_positive_count(world_count, "world")
        world_d = _clip(1.0 - math.log10(w) / governed("depth.composite.world_log10_scale"))

    ent = _validate_entity_count(entity_count)
    outlier_lift = _personal_outlier_lift(
        ent,
        entity_percentile=entity_percentile,
        population_median_entity=population_median_entity,
        unique_contribution=unique_contribution,
    )

    if world_d is not None:
        frontier = _a("frontier")
        base = max(world_d, world_d + (frontier - world_d) * outlier_lift) if outlier_lift > 0 else world_d
        return round(_clip(base), 4)

    if outlier_lift > 0:
        return round(_clip(outlier_lift * _a("frontier")), 4)
    if ent == "first" or (isinstance(ent, float) and ent == 1.0):
        return _a("novice")
    if ent == "routine":
        return _a("routine")
    if ent == "nth" or (isinstance(ent, float) and ent > 1.0):
        return governed("depth.composite.entity_nth")
    return None


def _domain_position_with_source(memberships, cards=None, profiles=None):
    """(weight-averaged radial depth in [0, 1], source) across an event's domains, or (None, None)."""
    if not memberships:
        return None, None
    cards_by = {c["id"]: c for c in cards} if isinstance(cards, (list, tuple)) else (cards or {})
    prof_map = profiles.get("domains", profiles) if isinstance(profiles, dict) else {}

    num = 0.0
    den = 0.0
    prof_w = 0.0
    fb_w = 0.0
    for item in memberships:
        if isinstance(item, dict):
            dom, w = item.get("domain"), float(item.get("weight", 1.0))
        else:
            dom, w = item[0], float(item[1])
        if not dom or w <= 0:
            continue
        p_rec = prof_map.get(dom)
        if isinstance(p_rec, dict) and isinstance(p_rec.get("quantiles"), dict) and "50" in p_rec["quantiles"]:
            pos = _clip(float(p_rec["quantiles"]["50"]))
            prof_w += w
        else:
            card = cards_by.get(dom)
            comp = card.get("radius", {}).get("composite") if isinstance(card, dict) else None
            if comp is None:
                continue
            pos = _clip(float(comp))
            fb_w += w
        num += w * pos
        den += w

    if den <= 0:
        return None, None
    src = "profile" if prof_w >= fb_w else "radius_composite"
    return _clip(num / den), src


def domain_position_depth(memberships, cards=None, profiles=None):
    """Membership-weighted baseline radial depth in [0, 1] from domain profiles / basemap radii, or None."""
    val, _src = _domain_position_with_source(memberships, cards=cards, profiles=profiles)
    return round(val, 4) if val is not None else None


def composite_event_depth(
    text="",
    *,
    counts=None,
    extractor_guess=None,
    memberships=None,
    cards=None,
    profiles=None,
    extreme=None,
    role_text="",
    log=None,
    item="event",
):
    """Joint radial depth estimation (LI.87): combines extractor guess/cues, repetition counts, and domain positioning."""
    signals = {}
    weights = {}
    evidence = []
    ext_basis = None

    if extractor_guess is not None:
        if (
            isinstance(extractor_guess, bool)
            or not isinstance(extractor_guess, (int, float))
            or not math.isfinite(extractor_guess)
            or not 0.0 <= float(extractor_guess) <= 1.0
        ):
            raise ValueError(f"extractor_guess must be in [0, 1], not {extractor_guess!r}")
        ext_val = float(extractor_guess)
        ext_basis = "derived"
        signals["extractor"] = ext_val
        weights["extractor"] = governed("depth.composite.weight_extractor")
        evidence.append(("extractor", "guess", round(ext_val, 4)))
        if text:
            txt_res = event_depth(text, extreme=extreme, role_text=role_text)
            if txt_res["basis"] != "default":
                evidence.extend(txt_res["evidence"])
    elif text:
        txt_res = event_depth(text, extreme=extreme, role_text=role_text)
        if txt_res["basis"] != "default":
            signals["extractor"] = float(txt_res["depth"])
            ext_basis = txt_res["basis"]
            weights["extractor"] = (
                governed("depth.composite.weight_stated")
                if ext_basis == "stated"
                else governed("depth.composite.weight_extractor")
            )
            evidence.extend(txt_res["evidence"])

    if memberships:
        dom_val, dom_src = _domain_position_with_source(memberships, cards=cards, profiles=profiles)
        if dom_val is not None:
            signals["domains"] = dom_val
            weights["domains"] = (
                governed("depth.composite.weight_domains")
                if dom_src == "profile"
                else governed("depth.composite.weight_domains_fallback")
            )
            evidence.append(("domains", dom_src, round(dom_val, 4)))

    outlier_lift = 0.0
    if counts is not None:
        if not isinstance(counts, dict):
            raise ValueError("counts must be a dict or None")
        unique_contrib = bool(counts.get("unique_contribution", False)) if isinstance(counts.get("unique_contribution", False), bool) else counts.get("unique_contribution")
        outlier_lift = _personal_outlier_lift(
            counts.get("entity"),
            entity_percentile=counts.get("entity_percentile"),
            population_median_entity=counts.get("population_median_entity"),
            unique_contribution=unique_contrib,
        )
        rep_val = repetition_depth(
            counts.get("world"),
            counts.get("entity"),
            entity_percentile=counts.get("entity_percentile"),
            population_median_entity=counts.get("population_median_entity"),
            unique_contribution=unique_contrib,
            population_share=counts.get("population_share"),
            regularity_per_year=counts.get("regularity_per_year"),
        )
        if rep_val is not None:
            signals["repetition"] = rep_val
            weights["repetition"] = governed("depth.composite.weight_repetition")
            evidence.append(("repetition", "counts", round(rep_val, 4)))
            if outlier_lift > 0:
                evidence.append(("repetition", "personal_outlier", round(outlier_lift, 4)))

    missing = [k for k in ("extractor", "domains", "repetition") if k not in signals]
    if log is not None and missing:
        record_degradation(
            item,
            "composite_event_depth",
            "available signals" if signals else "depth.default",
            f"missing signals: {', '.join(missing)}",
            log,
        )

    if not signals:
        return {
            "depth": governed("depth.default"),
            "basis": "default",
            "signals": {},
            "missing": missing,
            "evidence": [],
        }

    tot_w = math.fsum(weights[k] for k in signals)
    val = math.fsum(weights[k] * signals[k] for k in signals) / tot_w
    if outlier_lift > 0:
        val = max(val, outlier_lift * _a("frontier"))
    basis = "stated" if ext_basis == "stated" else "derived"
    return {
        "depth": round(_clip(val), 4),
        "basis": basis,
        "signals": {k: round(v, 4) for k, v in signals.items()},
        "missing": missing,
        "evidence": evidence,
    }
