"""Sample life and entity paths (LI.134): synthetic event lists rebuilt deterministically from the current bank and the promoted domains.

A path names the sectors it should concentrate in (its stated expected shape, written before any render), a life stage or history span, and
a depth schedule (radius rises from `depth_start` to `depth_end` over the span: a career deepens, early childhood stays near the centre).
`build_path` draws bank entries (`data/library/event_types_v4_events.jsonl`) by their share of mass in the path's sectors; a path the bank
cannot fill takes domain-anchored substitutes from the promoted fine domains in those sectors, each recorded loudly as `degraded`. Every
path is synthetic: no real person, no real minor. Rows follow the library row contract and feed `levels.event_points`.
"""
import hashlib
import json
import math
import random
import warnings
from datetime import date, timedelta
from pathlib import Path

from .render import basemap as bmod

ROOT = Path(__file__).resolve().parent.parent
BANK = ROOT / "data" / "library" / "event_types_v4_events.jsonl"
SEED = 134

# Depth is the path's stated schedule, and `build_path` draws each event inside the radial range of every domain it names (`World.range`), so the render
# (`levels.event_points` hosts an event only inside its domain's range) shows the schedule without lifting or pulling it.
# `sectors`: affinity of the path per sector. `expect`: the stated shape (checked by tests/test_shapes.py), written before rendering.
PATHS = {
    "scientist": {
        "kind": "person", "label": "Synthetic scientist, 30 years of research", "span_years": 30, "n": 24, "background": 0.2,
        "sectors": {"s.science": 1.0, "s.learning": 1.0}, "depth": (0.2, 0.85),
        "expect": {"target_share_min": 0.45, "radial_centroid_min": 0.45, "progression_min": 0.5},
        "pattern": "Image concentrates in science and learning (academia); radius deepens along the career."},
    "carer": {
        "kind": "person", "label": "Synthetic family carer", "span_years": 15, "n": 24, "background": 0.25,
        "sectors": {"s.family": 1.0, "s.self_care": 1.0, "s.home": 0.5}, "depth": (0.2, 0.55),
        "expect": {"target_share_min": 0.45, "radial_centroid_max": 0.65},
        "pattern": "Image concentrates in family and self-care (care); mid-radius, no frontier."},
    "early_childhood": {
        "kind": "person", "label": "Synthetic child aged 0 to 5", "span_years": 5, "n": 24, "background": 0.4,
        "sectors": {"s.family": 1.0, "s.learning": 0.5, "s.leisure": 0.5, "s.self_care": 0.5}, "depth": (0.03, 0.2),
        "cohorts": ("all",), "expect": {"radial_centroid_max": 0.30, "effective_sectors_min": 5.0},
        "pattern": "Image sits near the centre and spreads over many sectors (a little of everything, nothing deep)."},
    "shift_worker": {
        "kind": "person", "label": "Synthetic shift worker", "span_years": 20, "n": 24, "background": 0.25,
        "sectors": {"s.work": 1.0, "s.mobility": 1.0, "s.consumption": 0.5}, "depth": (0.15, 0.5),
        "expect": {"target_share_min": 0.45, "radial_centroid_max": 0.6},
        "pattern": "Image concentrates in work and mobility, mid-radius."},
    "retiree": {
        "kind": "person", "label": "Synthetic retiree", "span_years": 15, "n": 24, "background": 0.25,
        "sectors": {"s.leisure": 1.0, "s.self_care": 1.0, "s.social": 1.0, "s.family": 0.5}, "depth": (0.3, 0.6),
        "expect": {"target_share_min": 0.45},
        "pattern": "Image concentrates in leisure, self-care and social life."},
    "research_lab": {
        "kind": "entity", "label": "Synthetic research laboratory", "span_years": 25, "n": 24, "background": 0.1,
        "sectors": {"s.science": 1.0, "s.learning": 1.0, "s.technology": 1.0}, "depth": (0.2, 0.9),
        "expect": {"target_share_min": 0.45, "radial_centroid_min": 0.4, "progression_min": 0.5},
        "pattern": "Entity image in science, learning and technology, deepening with its history."},
    "primary_school": {
        "kind": "entity", "label": "Synthetic primary school", "span_years": 40, "n": 24, "background": 0.15,
        "sectors": {"s.learning": 1.0, "s.family": 0.5}, "depth": (0.1, 0.45),
        "expect": {"target_share_min": 0.4, "radial_centroid_max": 0.6},
        "pattern": "Entity image in learning (and family), staying at mid-radius: it teaches the basics."},
    "care_home": {
        "kind": "entity", "label": "Synthetic care home", "span_years": 20, "n": 24, "background": 0.15,
        "sectors": {"s.self_care": 1.0, "s.family": 1.0}, "depth": (0.2, 0.55),
        "expect": {"target_share_min": 0.45, "radial_centroid_max": 0.65},
        "pattern": "Entity image in self-care and family (care)."},
}


def bank_info(path=BANK):
    raw = Path(path).read_bytes()
    return {"file": str(Path(path).relative_to(ROOT)) if str(path).startswith(str(ROOT)) else str(path),
            "sha256": hashlib.sha256(raw).hexdigest()[:16], "entries": sum(1 for l in raw.splitlines() if l.strip())}


def load_bank(path=BANK):
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


class World:
    """The basemap, its cards and a domain -> sector lookup, built once."""

    def __init__(self, bm=None, cards=None):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self.bm = bm or bmod.build_tessellation_v1(log=[])
            self.cards = cards or bmod.load_all_cards()
        self._sector = {}
        secs = sorted(((s.id, s.start, s.width) for s in self.bm.slices.values() if s.ring == "sector"), key=lambda t: t[1])
        for d, sl in {**self.bm.slices, **self.bm.fine}.items():
            a = sl.angle
            self._sector[d] = next((sid for sid, st, w in secs if (a - st) % 360.0 < w), None)

    def sector(self, domain):
        return self._sector.get(domain)

    def range(self, domain):
        """The radial range in which `levels.event_points` lets a domain host an event: its profile or slice range less the placement margin."""
        sl = self.bm.slices.get(domain) or self.bm.fine.get(domain)
        r0, r1 = (float(sl.profile["r_min"]), float(sl.profile["r_max"])) if sl.profile else (float(sl.r0), float(sl.r1))
        m = min(0.015, 0.15 * (r1 - r0))
        return r0 + m, max(r0 + m, r1 - m)

    def affinity(self, entry, sectors):
        """Share of an entry's domain weight lying in the path's sectors (weighted by the path's affinity per sector)."""
        tot = math.fsum(d["weight"] for d in entry["domains"]) or 1.0
        return math.fsum(d["weight"] * sectors.get(self.sector(d["id"]), 0.0) for d in entry["domains"]) / tot


def make_row(entity, doms, agency, when, depth, mag, source, span, bm_version, kind):
    """A positive row: doing domains are form and content, knowing domains content (weights normalised per relation)."""
    mems = []
    form = [(d, w) for d, ch, w in doms if ch == "doing"]
    cont = [(d, w) for d, ch, w in doms]
    for rel, items in (("form", form or cont), ("content", cont)):
        tot = math.fsum(w for _, w in items) or 1.0
        seen = set()
        for d, w in items:
            if d in seen:
                continue
            seen.add(d)
            mems.append({"domain": d, "rel": rel, "weight": round(w / tot, 4)})
    return {"basemap_version": bm_version, "channel": "positive", "confidence": 0.8, "entity": entity, "entity_kind": kind,
            "magnitude": round(mag, 4), "memberships": mems, "agency": agency, "production": "produced" if agency == "producer" else "consumed",
            "provenance": {"source": source, "span": span}, "record_time": when, "relation": "performed", "revoked": False, "sign": 1,
            "tier": "attested", "valid_time": when, "depth": round(depth, 4), "depth_basis": "path_schedule"}


def _item(e):
    return {"id": e["id"], "doms": [(d["id"], d["channel"], d["weight"]) for d in e["domains"]],
            "agency": (e["roles"][0]["agency"] if e.get("roles") else "participant"), "source": "bank"}


def build_path(pid, world, bank, seed=SEED, asof=date(2026, 12, 1)):
    """{path, rows, degraded, asof}: the path's event list, deterministic in (seed, path id, bank).

    Slot by slot along the path's depth schedule: each slot's stated depth is drawn inside the radial range of every domain of the event
    placed there (`World.range`). A bank entry is eligible only if the depth lies inside all its domains' ranges; where none is, a promoted
    fine domain of the path's sectors (or, for background, any other) whose range covers the depth hosts a domain-anchored event, recorded as
    `degraded`. Nothing is clamped afterwards.
    """
    spec = PATHS[pid]
    rng = random.Random(f"{seed}:{pid}")
    n = spec["n"]
    n_bg = round(n * spec["background"])
    kinds = ["in"] * (n - n_bg) + ["bg"] * n_bg
    rng.shuffle(kinds)
    cohorts = spec.get("cohorts")
    bank = [e for e in bank if cohorts is None or e["prevalence"].get("cohort") in cohorts]
    aff = {e["id"]: world.affinity(e, spec["sectors"]) for e in bank}
    pools = {"in": [e for e in bank if aff[e["id"]] >= 0.5], "bg": [e for e in bank if aff[e["id"]] == 0.0]}
    fine_in = sorted(d for d in world.bm.fine if world.sector(d) in spec["sectors"])
    fine_bg = sorted(d for d in world.bm.fine if world.sector(d) not in spec["sectors"])
    field_in = sorted(d for d, sl in world.bm.slices.items() if sl.ring == "field" and world.sector(d) in spec["sectors"])
    field_bg = sorted(d for d, sl in world.bm.slices.items() if sl.ring == "field" and world.sector(d) not in spec["sectors"])
    span_days = int(spec["span_years"] * 365.25)
    start = asof - timedelta(days=span_days)
    d0, d1 = spec["depth"]
    entity = f"{spec['kind']}:syn-{pid}"
    degraded, rows, used = [], [], set()
    anchored = {"in": 0, "bg": 0}
    widened = {}
    for i, kind in enumerate(kinds):
        frac = (i + rng.random() * 0.8) / max(1, n)
        when = (start + timedelta(days=int(frac * span_days))).isoformat()
        depth = min(0.98, max(0.02, d0 + (d1 - d0) * frac + rng.uniform(-0.05, 0.05)))  # the schedule stays inside the disc the render can hold

        def covers(dom):
            lo, hi = world.range(dom)
            return lo - 1e-9 <= depth <= hi + 1e-9
        cand = [e for e in pools[kind] if e["id"] not in used and all(covers(d["id"]) for d in e["domains"])]
        if cand:
            e = rng.choices(cand, weights=[max(aff[x["id"]], 0.05) ** 2 for x in cand])[0]
            used.add(e["id"])
            item = _item(e)
        else:
            anchored[kind] += 1
            # fine domains of the path's sectors first, then their coarse fields, then (loudly) fine domains of any sector
            tiers = ((fine_in, field_in) if kind == "in" else (fine_bg, field_bg)) + (tuple(sorted(world.bm.fine)),)
            for tier, pool in zip(("fine", "field", "any"), tiers):
                fine = [d for d in pool if covers(d)]
                if fine:
                    break
            if tier != "fine":
                widened[tier] = widened.get(tier, 0) + 1
            f = rng.choices(fine, weights=[spec["sectors"].get(world.sector(d), 1.0) for d in fine])[0]
            par = world.bm.fine[f].parent if f in world.bm.fine else None
            doms = [(f, "doing", 0.7 if par else 1.0)] + ([(par, "doing", 0.3)] if par and covers(par) else [])
            item = {"id": f"anchor.{f}", "doms": doms, "agency": "participant", "source": "domain"}
        rows.append(make_row(entity, item["doms"], item["agency"], when, depth, 0.5 + 0.3 * rng.random(), f"sample_path:{pid}",
                             item["id"], world.bm.version, "entity" if spec["kind"] == "entity" else "person"))
    for kind, k in anchored.items():
        if k:
            degraded.append({"path": pid, "mechanism": "bank_events", "substitute": "domain-anchored events",
                             "reason": f"{k} of {kinds.count(kind)} {kind}-path slots had no bank entry whose domains all host the scheduled depth"})
    for tier, k in widened.items():
        degraded.append({"path": pid, "mechanism": "anchor_domain", "substitute": f"{tier}-level anchor",
                         "reason": f"{k} anchored events found no promoted fine domain of the path's sectors whose range hosts the scheduled depth"})
    rows.sort(key=lambda r: r["valid_time"])
    return {"path": pid, "rows": rows, "degraded": degraded, "asof": asof.isoformat()}
