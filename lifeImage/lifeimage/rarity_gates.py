"""LI.141: rarity gates by tier and all-age normalisation (amends LI.124 and LI.139).

(a) A sourced rarity's confidence, P(true share within x2), is scored by rule from the source's fit, not by a hand-set conservative number: the exact class and population 0.9, another population or year 0.8,
a proxy 0.6 to 0.7 (`rarity.fit.*`). The category is read from what the reviewed plan (`data/library/sources/source_first_plan.json`) records for the spec's table (its fit text, kind, population); the gate
`bank.gate.rarity` stays 0.8. Where the category cannot be told (an event without a source-first spec, a fit text that differs from the plan's), the current score stands and a `rarity fit category` degraded entry says so.

(b) The approximated tier has its own gate, P(within x4) >= `bank.gate.rarity_approx` (`final_match.build_record`, `candidate_rarity.approx_ready`); its claim comes from `rarity_approx.combine`.

(c) A rate sourced for a group that is not the whole population becomes all-age rarity: group rate x group share + the approximated rate of the rest x the rest's share (`normalise_all_age`). The outside
part is an approximation (LI.139 machinery, `outside_for`) or a reasoned zero; until that approximation has run it is counted zero and a loud `outside-group rate` degraded entry says so, with the claim capped
where that zero can put the figure more than x2 off (`outside_zero_confidence`). The row stays `sourced` while the approximated part is under `rarity.allage.max_approx_share` of the all-age rate.

Gaming notes. The exploits are labelling a proxy as exact class (guard: the category is computed from the reviewed plan's fit text for the spec's table, never from a label on the event or spec, and a spec whose fit text
differs from the plan's falls back to the current score), a reasoned zero used to drop an outside part that exists (guard: the reason is required, shown in the notes, and the zero is a review item), a group share
chosen to inflate (guard: it is computed from the cached population cube, or the world partition quoted in the notes, never stated), and an outside approximation splitting a figure into small approximated parts (guard: the
share is of the whole all-age rate, per row)."""
from __future__ import annotations

import copy
import json
import math
import re
from functools import lru_cache
from pathlib import Path

from .governed import governed
from .validate import ValidationError

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "data" / "library" / "sources" / "source_first_plan.json"
SPECS = ROOT / "data" / "library" / "li130" / "source_first_specs.jsonl"
OUTSIDE = ROOT / "data" / "library" / "li141" / "outside_approx.json"
# LI.141(c): the one sourced age partition in the corpus (quoted verbatim from the bank entries' `age_source`), used for the adults 18+ share where no regional table is cached (the U.S. entries); loudly degraded,
# because its region is the world's, not the entry's. Not a threshold, so not in `governed`.
WORLD_PARTITION = ("UN World Population Prospects (2024 Revision) via World Bank WDI 2025 (https://population.un.org/wpp/; 6-stage world partition: early childhood 0-4 = 642,688,558; middle childhood 5-11 = 950,653,922; "
                   "adolescence 12-17 = 806,759,485; young adulthood 18-29 = 1,487,627,974; adulthood 30-64 = 3,473,090,938; older age 65+ = 854,604,020; sum = 8,215,424,897)")
PROXY = re.compile(r"not a count of persons|not persons|rarity of the act|once per language", re.I)
CATEGORIES = ("exact", "other", "proxy")


def _bad(msg):
    raise ValidationError(f"rarity_gates: {msg}")


# ---- (a) fit category and confidence -----------------------------------------------------------------------------
@lru_cache(maxsize=1)
def _plan_fits():
    plan = json.loads(PLAN.read_text(encoding="utf-8"))
    out = {}
    for t in plan["tables"]:
        out.setdefault(t["table"], {})[t["fit"]] = t
    return out


def fit_category(spec):
    """(category, reason): `exact`, `other` or `proxy` from the plan's fit text, kind and population for the spec's table; (None, why) when the spec's fit text is not one the reviewed plan records for that table."""
    table = spec.get("table", "")
    base = table if table in _plan_fits() else next((t for t in _plan_fits() if table.startswith(t)), None) or (spec.get("dataset") if spec.get("dataset") in _plan_fits() else None)
    t = (_plan_fits().get(base) or {}).get(spec.get("fit"))
    if t is None:
        return None, f"the spec's fit text is not one the reviewed plan records for table {table!r}"
    if PROXY.search(t["fit"]):
        return "proxy", "the source counts a different unit than the event's persons"
    if t["kind"] in ("hetus_median", "sum_over_countries") or t["population"] != "total" or "historical" in t["fit"]:
        return "other", f"another population or year than the event's ({t['kind']}, {t['population']})"
    return "exact", "the table's class and population are the event's own"


def sourced_confidence(category):
    return governed(f"rarity.fit.{category}")


@lru_cache(maxsize=1)
def _specs():
    return {json.loads(l)["id"]: json.loads(l) for l in SPECS.read_text(encoding="utf-8").splitlines() if l.strip()} if SPECS.exists() else {}


# ---- (c) all-age normalisation -----------------------------------------------------------------------------------
def normalise_all_age(rate, group_share, outside_whole_share=None, reasoned_zero=None):
    """The all-age rarity of a rate sourced for a group of `group_share` of the population: {share_pure, group_part, outside_part, approx_share, tier, fallback, text}. `outside_whole_share` is the approximated
    whole-population share of the people outside the group who do it (rate outside x outside share, as the LI.139 anchors are whole-population shares); `reasoned_zero` a non-empty reason the event cannot occur outside
    the group; with neither, the outside is counted zero (`fallback` True) until the approximation runs."""
    if not 0 < group_share <= 1 or not 0 <= rate <= 1:
        _bad("the rate and the group share are fractions, the group share above 0")
    group_part = rate * group_share
    if reasoned_zero is not None and not str(reasoned_zero).strip():
        _bad("a reasoned zero carries its reason")
    fallback = outside_whole_share is None and reasoned_zero is None
    outside = 0.0 if outside_whole_share is None else float(outside_whole_share)
    total = group_part + outside
    approx_share = outside / total if total else 0.0
    tier = "approximated" if approx_share >= governed("rarity.allage.max_approx_share") else "sourced"
    if fallback:
        how = "the outside counted zero (its approximation has not run: LI.141 fallback)"
    elif reasoned_zero is not None:
        how = f"the outside a reasoned zero ({reasoned_zero})"
    else:
        how = f"the outside approximated at {outside:.4g} of the population ({approx_share:.0%} of the all-age rate)"
    text = f"all-age rarity {total:.6g} = group rate {rate:.6g} x group share {group_share:.4g} + {how}"
    return {"share_pure": total, "group_part": group_part, "outside_part": outside, "approx_share": approx_share, "tier": tier, "fallback": fallback, "text": text}


def outside_zero_confidence(conf, group_share):
    """The claim while the outside is counted zero: unchanged when the group holds at least `rarity.allage.outside_zero_min_group_share` of the population (zero outside then undershoots by under x2 even if the outside
    rate matched the group's), else scaled down by the group share over that minimum, which puts it under the rarity gate for a narrow group."""
    low = governed("rarity.allage.outside_zero_min_group_share")
    return conf if group_share >= low else round(conf * group_share / low, 4)


def outside_for(event_id, path=None):
    """The approximated outside part of an event, {share (whole-population), confidence, note}, from the pilot's ingest file when it holds one; else None (the fallback applies)."""
    p = Path(OUTSIDE if path is None else path)
    return (json.loads(p.read_text(encoding="utf-8")).get(event_id)) if p.exists() else None


_GROUP = re.compile(r"denominator:\s*([^)]*)", re.I)
_RANGE = re.compile(r"\b(\d{2})\s*-\s*(\d{2})\b")
_PLUS = re.compile(r"\b(\d{2})\+")
_WORLD = re.compile(r"(young adulthood|adulthood|older age) \d+[-+]?\d* = ([\d,]+)")


def denominator_group(pv):
    """(group key, region key) of a prevalence stated over a subgroup denominator from its basis text ('16-74', '16+', '15+', '18+'), or None when none is stated. Reads only the denominator clause."""
    m = _GROUP.search(pv.get("basis") or "")
    if not m or pv.get("cohort") == "all":
        return None
    clause = m.group(1)
    r, p = _RANGE.search(clause), _PLUS.search(clause)
    key = f"{r.group(1)}-{r.group(2)}" if r else (f"{p.group(1)}+" if p else None)
    if key is None:
        return None
    region = (pv.get("source") or {}).get("region") or ""
    return key, ("eu" if region.startswith("EU") else "other")


@lru_cache(maxsize=256)
def _eu_share(key, year):
    from . import candidate_rarity as cr
    return cr.pop_share(key, year)


def group_share(key, region, pv):
    """(share of the population, text, degraded reason or None): EU-27 groups from the cached population cube (`candidate_rarity.pop_share`); an adults 18+ group elsewhere from the world partition the notes quote
    (`age_source`), degraded because its region is not the world's."""
    year = str((pv.get("source") or {}).get("year") or 2019)
    if region == "eu" and key in ("16-74", "16+", "15+"):
        s, text, _ = _eu_share(key, year)
        return s, text, None
    src = pv.get("age_source") or WORLD_PARTITION
    parts = {k: float(v.replace(",", "")) for k, v in _WORLD.findall(src)}
    tot = re.search(r"sum = ([\d,]+)", src)
    if key == "18+" and len(parts) == 3 and tot:
        s = sum(parts.values()) / float(tot.group(1).replace(",", ""))
        return s, f"world adults 18+ ({s:.4f} of the world population, UN WPP 2024 partition)", f"the {(pv.get('source') or {}).get('region')} adult share is taken from the world partition (no regional table cached)"
    return None, "", f"no population share for group {key!r} in region {region!r}"


# ---- applying the gates to a source ------------------------------------------------------------------------------
def _deg(mechanism, substitute, event_id, reason):
    return {"mechanism": mechanism, "substitute": substitute, "entries": 1, "reason": f"{event_id}: {reason}"}


def apply_source_gates(source):
    """(source', degraded): the event source with LI.141 applied to its notes' prevalence, idempotent. Source-first events take the confidence of their fit category and report the outside group as counted zero
    (or take its approximation when `outside_for` has one); an event stated over a subgroup denominator is normalised to all-age. Only `event` sources with a prevalence are touched."""
    if source.get("kind") != "event" or "gates_applied" in source or not isinstance(source["notes"].get("prevalence"), dict):
        return source, source.get("gate_degraded", [])
    out, deg = copy.deepcopy(source), []
    pv = out["notes"]["prevalence"]
    eid = out["id"]
    spec = _specs().get(eid)
    if spec is not None:
        cat, why = fit_category(spec)
        if cat is None:
            deg.append(_deg("rarity fit category", f"the current score {pv.get('confidence')}", eid, why))
        else:
            pv["confidence"] = sourced_confidence(cat)
            for c in (pv.get("context_rates") or {}).values():
                if isinstance(c, dict) and isinstance(c.get("subpopulation_rate"), dict):
                    c["subpopulation_rate"]["confidence"] = pv["confidence"]
            out["notes"]["fit_category"] = cat
    else:
        deg.append(_deg("rarity fit category", f"the current score {pv.get('confidence')}", eid, "no source-first spec records this event's fit, so its category cannot be told"))
    den = pv.get("denominator")
    converted = pv.get("cohort") == "all" and bool(pv.get("context_rates"))
    if converted and isinstance(den, dict) and den.get("share_of_population", 1) < 1 and spec is not None:
        gs = den["share_of_population"]
        rate = next((c["subpopulation_rate"]["share"] for c in pv["context_rates"].values() if isinstance(c, dict) and "subpopulation_rate" in c), None)
        if rate is not None:
            _outside(out, pv, eid, rate, gs, deg)
    elif pv.get("share_pure", pv.get("share_engaged")) == pv.get("share_engaged") and (g := denominator_group(pv)) is not None:  # a share_pure already set apart from share_engaged was converted by hand: left as stated
        gs, text, warn = group_share(g[0], g[1], pv)
        rate = pv.get("share_pure", pv.get("share_engaged"))
        if gs is None:
            deg.append(_deg("outside-group rate", "the subgroup rate stands as stated", eid, warn))
        else:
            if warn:
                deg.append(_deg("group share", "world partition", eid, warn))
            pv["share_engaged"] = pv.get("share_engaged", rate)
            pv["cohort"] = "all"
            pv["context_rates"] = {"demographics": {"subpopulation_rate": {"share": rate, "source": f"the sourced rate within {text}", "confidence": pv.get("confidence")}}}
            pv["denominator"] = {"population": text, "share_of_population": round(gs, 4), "source": (pv.get("source") or {}).get("name") or "the cited survey"}
            _outside(out, pv, eid, rate, gs, deg)
    out["gates_applied"] = True
    out["gate_degraded"] = deg
    return out, deg


def _outside(out, pv, eid, rate, gs, deg):
    ap = outside_for(eid)
    n = normalise_all_age(rate, gs, outside_whole_share=ap["share"] if ap else None, reasoned_zero=None)
    pv["share_pure"] = round(n["share_pure"], 7)
    if pv.get("share_engaged") is None or out["kind"] == "event" and eid in _specs():
        pv["share_engaged"] = pv["share_pure"]
    if n["fallback"]:
        pv["confidence"] = outside_zero_confidence(pv["confidence"], gs)
        deg.append(_deg("outside-group rate", "the outside group counted zero", eid, f"{n['text']}; claim {pv['confidence']}"))
    elif n["tier"] == "approximated":  # the outside part is over the share: the row is `approximated`, which needs its own x4 claim from the approximation (not yet represented), so the row is held
        pv["confidence"] = min(pv["confidence"], governed("bank.gate.rarity_approx") - 0.01)
        deg.append(_deg("all-age approximated tier", "held under the gate", eid, f"{n['text']}; the approximated part is {n['approx_share']:.0%}, over rarity.allage.max_approx_share"))
    out["notes"]["note"] = " | ".join(x for x in (out["notes"].get("note"), n["text"]) if x)


# ---- the outside part, checked (LI.141c, lead review of the v3 pilot) ------------------------------------------------
@lru_cache(maxsize=1)
def _events():
    from . import final_match as fm
    return {e["id"]: e for e in fm.load_events(fm.EVENTS)}


def outside_group_of(event_id):
    """{key, group_share, outside_share, who} of an event stated over a subgroup denominator, or None. The outside group is everyone the group leaves out, so its share is the group's complement."""
    e = _events().get(event_id)
    pv = (e or {}).get("notes", {}).get("prevalence") or {}
    g = denominator_group(dict(pv, cohort="adulthood"))
    if g is None:
        return None
    gs, text, _ = group_share(g[0], g[1], pv)
    if gs is None:
        return None
    return {"key": g[0], "group_share": gs, "outside_share": 1.0 - gs, "who": OUTSIDE_WHO.get(g[0], "people outside the surveyed ages")}


OUTSIDE_WHO = {"16-74": "children under sixteen and people aged seventy-five and over", "16+": "children under sixteen", "15+": "children under fifteen", "18+": "children and teenagers under eighteen"}


def checked_outside_part(event_id, estimate, semantics="within"):
    """{accepted, whole_share, outside_share, reason, degraded}: the outside part's whole-population share from a runner's estimate, or a refusal. `semantics` `within`: the estimate is the rate within the outside group
    (a share of that group, at most 1) and code multiplies it by the group's share of the population; `whole`: the v3 pilot's wording, an estimate already stated over the whole population, which is refused when it exceeds the
    outside group's own share (people outside the group cannot be more of the population than the group is: the runners had restated the adults' rate). A refusal is a loud degraded entry and the outside stays counted zero."""
    g = outside_group_of(event_id)
    if g is None:
        d = _deg("outside-group rate", "the outside group counted zero", event_id, "no subgroup denominator is recorded for this event")
        return {"accepted": False, "whole_share": None, "outside_share": None, "reason": "no subgroup denominator", "degraded": d}
    out = g["outside_share"]
    whole = estimate * out if semantics == "within" else estimate
    limit = 1.0 if semantics == "within" else out
    if not 0 < estimate <= limit or whole > out:
        why = (f"the estimate {estimate:.4g} is above the outside group's share {out:.4g} of the population" if semantics == "whole" else f"a rate within the outside group is at most 1, got {estimate:.4g}")
        return {"accepted": False, "whole_share": None, "outside_share": out, "reason": why, "degraded": _deg("outside-group rate", "the outside group counted zero", event_id, f"refused: {why} (above the outside group's share)")}
    return {"accepted": True, "whole_share": whole, "outside_share": out, "reason": "", "degraded": None}


# ---- the outside part, ingested (LI.141c, v4 pilots) -------------------------------------------------------------------
def _variant_rate(a, t):
    """One variant's rate within the outside group: the geometric mean of its picks' anchor share x factor (the anchors are rates within their own measured population), or None for a verdict without picks."""
    if a["verdict"] != "approximated":
        return None
    shares = {x["id"]: x["share"] for x in t["input"]["anchors"]}
    v = [shares[p["anchor"]] * p["factor"] for p in a["picks"]]
    return math.exp(sum(math.log(x) for x in v) / len(v))


def ingest_outside(tasks, answers):
    """(accepted, held) for the outside-group batches: {event_id: {share, confidence, note, within_rate, variants}} and a list of {event, reason, degraded}. The answers (matched by task id) are validated; an event is
    accepted when every variant approximates, each estimate passes `checked_outside_part` (a rate within the group, code multiplies by the group's share), and the variants agree within
    `rarity.allage.outside_agree_factor`; anything else is held loudly and the outside stays counted zero. The accepted figure is `approximated` for the outside part (the 0.2 share rule decides the row's tier)."""
    from . import event_rarity as er
    from . import rarity_approx as ra
    by_task = {t["task_id"]: t for t in tasks}
    groups = {}
    for a in answers:
        t = by_task.get(a.get("task_id"))
        if t is None:
            _bad(f"answer for unknown task {a.get('task_id')!r}")
        er.validate_answer(a, t)
        groups.setdefault(t["input"]["event_id"], []).append((t, a))
    factor = governed("rarity.allage.outside_agree_factor")
    acc, held = {}, []
    for key in sorted(groups):
        eid = key[:-len(".outside")] if key.endswith(".outside") else key
        g = sorted(groups[key], key=lambda x: x[0]["variant"])

        def hold(reason, eid=eid):
            held.append({"event": eid, "reason": reason, "degraded": _deg("outside-group rate", "the outside group counted zero", eid, reason)})
        rates = [_variant_rate(a, t) for t, a in g]
        if len(g) < governed("rarity.approx.min_variants") or any(r is None for r in rates):
            hold("a variant gave no basis for the outside group's rate" if any(r is None for r in rates) else "fewer variants than the minimum")
            continue
        checks = [checked_outside_part(eid, r, "within") for r in rates]
        if not all(c["accepted"] for c in checks):
            hold("refused: " + "; ".join(c["reason"] for c in checks if not c["accepted"]))
            continue
        ratio = max(rates) / min(rates)
        if ratio > factor:
            hold(f"the variants disagree by x{ratio:.2f}, over x{factor:g} ({rates[0]:.3g} and {rates[1]:.3g} within the outside group)")
            continue
        point = math.exp(sum(math.log(r) for r in rates) / len(rates))
        c = checked_outside_part(eid, point, "within")
        comb = ra.combine([t for t, _ in g], [a for _, a in g], ra.UNCALIBRATED)
        acc[eid] = {"share": round(c["whole_share"], 7), "within_rate": round(point, 6), "outside_share": round(c["outside_share"], 4), "variants": len(g), "agree_ratio": round(ratio, 3),
                    "confidence": comb["confidence"] if comb else None, "tier": "approximated",
                    "note": f"outside part approximated (v4 pilot): rate {point:.3g} within {outside_group_of(eid)['who']} x their {c['outside_share']:.4g} share of the population, two variants within x{ratio:.2f}"}
    return acc, held
