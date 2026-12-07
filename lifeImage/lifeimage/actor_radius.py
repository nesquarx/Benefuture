"""Radius of a library event for its statement actor (LI.110-LI.115): life stage and rarity together, soft, from the stated actor only.

The event type's cohort radius (`depth.library_event_radius`) is the pure default and is unchanged by the actor. The privileged radius
is read from `credentials.rarity_scores` on a record built from the type's own prevalence, with the actor's stated age (against the
type's typical age: the age_range midpoint) and stated context ({region, community, demographics, challenges}; never inferred) as the
privilege context. Nothing here reimplements the rarity rule, its caps or the radius formula.

Actor: {"age": years, "context": {...}} or None. An actor without a stated age falls back to the type cohort, recorded loudly.
From-birth acts (age_range starting within the baby ages, LI.103) carry no typical age, so age never moves them off the centre.
"""
from .degradation import record_degradation
from .governed import governed


# Sourced age profiles: the HETUS participation rate by age group (Eurostat tus_00age, 2010 round, median over the reporting countries) for the
# types `hetus_map.json` maps. The group rate relative to the Y20-74 rate scales the type's own share_engaged (the table is a per-day rate, the
# type's share is of the cohort, so only the age shape is borrowed). Group mid-ages are the group centres; "65 years or over" is read at 72.
_HETUS_GROUPS = (("Y15-20", 17.5), ("Y20-24", 22.0), ("Y25-44", 34.5), ("Y45-64", 54.5), ("Y_GE65", 72.0))
_HETUS_REF, _HETUS_REF_AGE = "Y20-74", 47.0
_HETUS = {}


def _hetus_rows():
    if not _HETUS:
        import json
        from .prevalence import MAP, SOURCES, hetus_share
        m = json.loads(MAP.read_text(encoding="utf-8"))
        raw = json.loads((SOURCES / m["raw"]).read_text(encoding="utf-8"))
        raw = raw if "data" in raw else {"data": raw}
        for r in m["rows"]:
            ref = hetus_share(raw, r["acl00"], _HETUS_REF, r["year"])[0]
            pts = [(a, hetus_share(raw, r["acl00"], g, r["year"])[0]) for g, a in _HETUS_GROUPS]
            _HETUS[r["type_id"]] = {"points": [(a / _HETUS_REF_AGE, v / ref) for a, v in pts if v > 0 and ref > 0], "name": m["name"]}
    return _HETUS


def age_profile(entry, p):
    """(typical_age, share_by_relative_age, kind) for a type with a from-here age (age_range starting above the baby ages), else None.

    kind "sourced": the HETUS age shape above (source named; the mapping's own confidence applies to the type's share). kind "degraded": a coarse
    profile from the type's own age_range [lo, hi], mid = (lo + hi) / 2: the share is p at and beyond the midpoint, p/2 at age lo and p/10 at
    age lo/2 (little participation well before the range opens), held flat beyond the ends. Never decreasing with age."""
    ar = entry.get("age_range")
    if not (isinstance(ar, (list, tuple)) and len(ar) == 2 and ar[0] > governed("depth.child_age_baby_max")):
        return None
    row = _hetus_rows().get(entry.get("task_id"))
    if row and len(row["points"]) >= 2:
        pts = [[a, min(1.0, p * r)] for a, r in row["points"]]
        return {"value": _HETUS_REF_AGE, "source": f"{row['name']}, by age group, scaled to the type's share"}, pts, "sourced"
    lo, mid = float(ar[0]), (ar[0] + ar[1]) / 2.0
    if not 0 < lo < mid:
        return {"value": max(mid, 0.5), "source": "event type age_range midpoint"}, None, "degraded"
    pts = [[lo / 2 / mid, p / 10], [lo / mid, p / 2], [1.0, p]]
    return {"value": mid, "source": "coarse profile from the type's age_range (degraded: no sourced age shape)"}, pts, "degraded"


def _record(entry, with_typical_age, log=None):
    pv = entry.get("prevalence") or {}
    pr = {k: pv[k] for k in ("share_engaged", "cohort", "confidence", "basis", "source", "context_rates") if k in pv}
    if with_typical_age and "share_engaged" in pr:
        prof = age_profile(entry, pr["share_engaged"])
        if prof:
            pr["typical_age"] = prof[0]
            if prof[1]:
                pr["share_by_relative_age"] = prof[1]
            if prof[2] == "degraded":
                record_degradation(entry.get("task_id", "library_event"), "library_event_radius.actor_age_profile", "coarse profile from age_range",
                                   "no sourced participation-by-age shape for this type", log)
    return {"id": entry.get("task_id", "library_event"), "prevalence": pr, "prevalence_by_region": entry.get("prevalence_by_region") or []}


def actor_radius(entry, actor, *, log=None):
    """{"pure", "privileged", "factors", "capped_up", "capped_down", "unsourced", "basis"} for `entry` done by `actor`.

    `pure` is always the type-cohort radius. basis is "actor" when a stated age or context produced a factor, else "type_cohort"
    (privileged == pure; an unstated age is recorded as a degradation).
    """
    from .credentials import rarity_scores
    item = entry.get("task_id", "library_event")
    actor = actor or {}
    age, ctx = actor.get("age"), dict(actor.get("context") or {})
    stated_age = age is not None
    if stated_age:
        ctx["age"] = age
    else:
        record_degradation(item, "library_event_radius.actor_age", "type cohort radius",
                           "the statement actor's age is unstated; the age is never inferred", log)
    rec = _record(entry, stated_age, log)
    if "share_engaged" not in rec["prevalence"] or "cohort" not in rec["prevalence"]:
        record_degradation(item, "library_event_radius.actor_prevalence", "type cohort radius",
                           "the type carries no v3 prevalence baseline to adjust", log)
        return {"pure": None, "privileged": None, "factors": [], "capped_up": False, "capped_down": False, "unsourced": [], "basis": "type_cohort", "p": None}
    s = rarity_scores(rec, ctx or None, log)
    return {"pure": s["pure"]["radius"], "privileged": s["privileged"]["radius"], "p": s["privileged"]["p"],
            **{k: s["privileged"][k] for k in ("factors", "capped_up", "capped_down", "unsourced")},
            "basis": "actor" if s["privileged"]["factors"] else "type_cohort"}
