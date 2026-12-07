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


def _record(entry, with_typical_age):
    pv = entry.get("prevalence") or {}
    ar = entry.get("age_range")
    pr = {k: pv[k] for k in ("share_engaged", "cohort", "confidence", "basis", "source", "context_rates") if k in pv}
    if with_typical_age and isinstance(ar, (list, tuple)) and len(ar) == 2 and ar[0] > governed("depth.child_age_baby_max"):
        pr["typical_age"] = {"value": (ar[0] + ar[1]) / 2.0, "source": "event type age_range midpoint"}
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
    rec = _record(entry, stated_age)
    if "share_engaged" not in rec["prevalence"] or "cohort" not in rec["prevalence"]:
        record_degradation(item, "library_event_radius.actor_prevalence", "type cohort radius",
                           "the type carries no v3 prevalence baseline to adjust", log)
        return {"pure": None, "privileged": None, "factors": [], "capped_up": False, "capped_down": False, "unsourced": [], "basis": "type_cohort"}
    s = rarity_scores(rec, ctx or None, log)
    return {"pure": s["pure"]["radius"], "privileged": s["privileged"]["radius"],
            **{k: s["privileged"][k] for k in ("factors", "capped_up", "capped_down", "unsourced")},
            "basis": "actor" if s["privileged"]["factors"] else "type_cohort"}
