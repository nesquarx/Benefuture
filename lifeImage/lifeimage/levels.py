"""Levels (LI.36), the channel split (LI.37, LI.38) and the tone anchor (LI.39): evidence rows to per-domain red, green and
blue levels in [0, 1].

Each row imprints its own pattern on the circle: its memberships across related domains (colour stays in the row's
domains, a little bleeds to major upstream domains, none to neighbours; `projection.project` does the folding), with
luminosity = weight x decay. Imprints add per channel; a saturating tone map turns each domain's sum into a level,
level = 1 - exp(-sum / tone_k), so exposures compose as 1 - prod(1 - level) and a thousand small imprints approach but
never exceed one. `tone_k` is the governed value `levels.tone_k` (`lifeimage/governed.py`), derived so that a reference
life's typical touched domain is at level 0.5; the scale is absolute across people. A potential event (a claim or
prediction) imprints with the level it claims: its amount is the sum whose tone-mapped level is the claim, so red
compares with green like for like.

Channel split. Red is knowledge and potential: rows that take in (production `consumed`), tests of knowing, and
predictions (self-assessments, forecasts, claims of capability). Green is demonstrated skill: rows that produce, and
assessments of doing. Blue is impact: the outcome membership of rows that produce (a test measures skill, not what it
changed). Taking in counts `consumed_weight` as much as producing. Red without green reads as knowing or claiming
without doing.

Fine level (LI.51). A row may name a fine domain (a card of level `fine`) instead of its coarse field. The imprint lands on
the fine domain, a little bleeds to its upstream coarse fields (LI.30, by link weight), none to neighbours or overlap
links, and a coarse level aggregates its fine children: its summed luminosity is its own (direct imprints and the bleed it
received) plus each child's summed luminosity times the link weight, and the tone map is applied to that sum once
(re-saturated, so it never exceeds 1). A fine imprint thus reaches its coarse field whole, once: the child keeps
1 - bleed of it, the field gets the bleed plus what the child holds. The aggregate is one step (fine to coarse): a sector
is lit by what names coarse fields directly, not by their fine children.

Layers. `claimed` holds claimed potential only: the red of prediction rows, drawn as grain. Every other row, whatever its
tier, is `solid`. Tier shows only as saturation: each solid domain carries `saturation`, the imprint-weighted mean of
the tier saturations (measured, attested, claimed) of the rows that built it, so self-reported colour is pale and a
record is full. Tier never changes a level and never makes grain.

A row's `production` is `produced` or `consumed`; where the field is absent (extracted rows) the relation decides:
`impacted` is consumed, anything else produced. `test_kind` is `knowing` or `doing` on a test or assessment row.
"""
import hashlib
import math
from dataclasses import dataclass, replace
from datetime import date

from . import governed as gv
from .degradation import record_degradation
from .fine.cards import is_fine, upstream
from .projection import DEFAULT as PROJECTION
from .projection import project

CHANNELS = ("red", "green", "blue")
PRODUCTION = ("produced", "consumed")
TEST_KINDS = ("knowing", "doing")
AGENCIES = ("producer", "participant", "subject", "beneficiary", "affected")
ALL_RELS = frozenset({"form", "content", "outcome"})
KNOWLEDGE_RELS = ("form", "content")
LEARNING_DOMAINS = frozenset({
    "c.early_childhood_education",
    "c.school_education",
    "c.higher_education",
    "c.vocational_training",
    "c.self_directed_learning",
    "c.language_learning",
    "c.research_training",
})
TEACHING_DOMAINS = frozenset({"c.tutoring_teaching", "c.teaching_profession"})


@dataclass(frozen=True)
class Governed:
    """Governed constants of the levels (defaults; each is a threshold to be governed later)."""
    half_life_years: float = 15.0  # a row's luminosity halves every this many years
    tone_k: float = gv.governed("levels.tone_k")  # tone map level = 1 - exp(-sum / tone_k); derived (LI.39), a summed luminosity of tone_k gives 0.63
    saturation_measured: float = gv.governed("levels.saturation_measured")  # share of colour kept, by tier of the rows that built a slice
    saturation_attested: float = gv.governed("levels.saturation_attested")
    saturation_claimed: float = gv.governed("levels.saturation_claimed")
    consumed_weight: float = 0.5  # taking in imprints this fraction of what producing does
    max_claimed_level: float = 0.99  # a claim of 1 would need an infinite imprint
    projection: object = PROJECTION  # bleed to upstream domains


    def saturation(self, tier):
        return {"measured": self.saturation_measured, "attested": self.saturation_attested, "claimed": self.saturation_claimed}[tier]


DEFAULT = Governed()


def parse_time(s):
    y, m, d = (s.split("-") + ["1", "1"])[:3]
    return date(int(y), int(m), int(d))


def years_between(a, b):
    return (a - b).days / 365.25


def row_agency(row):
    """Canonical focus agency from top-level `agency`, `layers.agency`, or focus participant in `relational.participants`.

    Returns one of `AGENCIES`, or None for legacy rows with no agency metadata. Validates consistency and focus uniqueness.
    """
    direct = row.get("agency")
    layers = row.get("layers")
    layer_ag = layers.get("agency") if isinstance(layers, dict) else None
    for val in (direct, layer_ag):
        if val is not None and val not in AGENCIES:
            raise ValueError(f"unknown agency {val!r}; expected one of {AGENCIES}")
    if direct is not None and layer_ag is not None and direct != layer_ag:
        raise ValueError(f"conflicting row agency {direct!r} vs layers.agency {layer_ag!r}")
    top = direct if direct is not None else layer_ag

    rel = row.get("relational")
    parts = rel.get("participants") if isinstance(rel, dict) else None
    focus_ag = None
    if isinstance(parts, list):
        focus_parts = [p for p in parts if isinstance(p, dict) and p.get("focus") is True]
        if len(focus_parts) > 1:
            raise ValueError("at most one participant may have focus=True")
        if focus_parts:
            focus_ag = focus_parts[0].get("agency")
            if focus_ag is not None and focus_ag not in AGENCIES:
                raise ValueError(f"unknown focus participant agency {focus_ag!r}; expected one of {AGENCIES}")
    if top is not None and focus_ag is not None and top != focus_ag:
        raise ValueError(f"conflicting focus agency {top!r} vs relational focus participant {focus_ag!r}")
    return top if top is not None else focus_ag


def production(row):
    ag = row_agency(row)
    if ag is not None:
        return "produced" if ag == "producer" else "consumed"
    return row.get("production") or ("consumed" if row["relation"] == "impacted" else "produced")


def decay(age_years, governed=DEFAULT):
    return 0.5 ** (max(0.0, age_years) / governed.half_life_years)


def tone(s, governed=DEFAULT):
    return 1.0 - math.exp(-max(0.0, s) / governed.tone_k)


def claimed_amount(level, governed=DEFAULT):
    """The summed luminosity whose tone-mapped level is the claim."""
    return -governed.tone_k * math.log(1.0 - min(max(level, 0.0), governed.max_claimed_level))


def route(r, *, log=None):
    """[(layer, channel, rels, weight factor)] a live positive or prediction row imprints in, before decay."""
    if r["channel"] == "prediction":
        return [("claimed", "red", ("form", "content", "outcome"), 1.0)]
    consumed = production(r) == "consumed"
    kind = r.get("test_kind")
    if kind == "knowing":
        return [("solid", "red", KNOWLEDGE_RELS, 1.0)]
    if kind == "doing":
        return [("solid", "green", KNOWLEDGE_RELS, 1.0)]
    ag = row_agency(r)
    if ag is not None:
        if ag == "producer":
            if any(m["rel"] == "outcome" for m in r.get("memberships", [])):
                item = r.get("id") or (r.get("provenance") or {}).get("span") or "event"
                record_degradation(
                    item,
                    "agency_blue_impact",
                    "no blue impact (reach pending)",
                    "LI.99 reach not extracted yet; blue impact withheld until reach field exists",
                    log,
                )
            return [("solid", "green", KNOWLEDGE_RELS, 1.0)]
        return [("solid", "red", KNOWLEDGE_RELS, 1.0)]
    if consumed:
        return [("solid", "red", KNOWLEDGE_RELS, 1.0)]
    return [("solid", "green", KNOWLEDGE_RELS, 1.0), ("solid", "blue", ("outcome",), 1.0)]


def part_shares(parts):
    """[share of the whole] for each part, in order: stated `part_share` values are kept (scaled down to sum 1 if they exceed
    it), the unstated parts split what remains equally. A whole keeps the residual 1 - sum of the shares as its own weight."""
    stated = [float(p["part_share"]) if p.get("part_share") is not None else None for p in parts]
    tot = math.fsum(x for x in stated if x is not None)
    scale = 1.0 / tot if tot > 1.0 else 1.0
    n_free = sum(1 for x in stated if x is None)
    each = max(0.0, 1.0 - tot * scale) / n_free if n_free else 0.0
    return [each if x is None else x * scale for x in stated]


def resolve_parts(rows):
    """Rows with each part's magnitude set by its whole (LI.136): an event and its decomposition weigh the same, never more.

    A row names its whole by `part_of` (the whole's `id`) and may state its `part_share`. Where the whole is present, its
    magnitude is split among its parts by their shares (else equally) and the whole keeps only the residual, so the whole and
    its parts count once. Where the whole is absent the parts weigh what they state (their magnitudes sum to the whole). Nested
    decompositions resolve top-down; rows in a `part_of` cycle keep their own magnitudes. The input rows are not changed."""
    ids = {}
    for i, r in enumerate(rows):
        if r.get("id") and not r.get("revoked"):
            ids.setdefault(r["id"], i)
    kids = {}
    for i, r in enumerate(rows):
        w = r.get("part_of")
        if w and w in ids and ids[w] != i and not r.get("revoked"):
            kids.setdefault(ids[w], []).append(i)
    if not kids:
        return rows
    is_part = {i for ks in kids.values() for i in ks}
    mag = {}
    stack = [i for i in kids if i not in is_part]
    for i in stack:
        mag[i] = float(rows[i]["magnitude"])
    while stack:
        w = stack.pop()
        ks = kids[w]
        shares = part_shares([rows[k] for k in ks])
        for k, sh in zip(ks, shares):
            mag[k] = mag[w] * sh
            if k in kids:
                stack.append(k)
        mag[w] = mag[w] * (1.0 - math.fsum(shares))
    out = list(rows)
    for i, m in mag.items():
        out[i] = {**rows[i], "magnitude": max(0.0, m)}
    return out


def imprints(rows, cards, governed=DEFAULT, asof=None, log=None):
    """[{layer, channel, row, amount, memberships}]: one per row and channel, amount = luminosity (weight x decay)."""
    rows = resolve_parts(rows)
    known = {c["id"] for c in cards}
    live = [r for r in rows if not r["revoked"] and r["channel"] in ("positive", "prediction")]
    for r in live:
        for m in r["memberships"]:
            if m["domain"] not in known:
                raise ValueError(f"unknown domain {m['domain']}")
    ref = parse_time(asof) if asof else max((parse_time(r["valid_time"]) for r in live), default=None)
    out = []
    for r in live:
        dim = decay(years_between(ref, parse_time(r["valid_time"])), governed)
        base = claimed_amount(r["magnitude"], governed) if r["channel"] == "prediction" else r["magnitude"]
        w_consumed = governed.consumed_weight if r["channel"] == "positive" and production(r) == "consumed" else 1.0
        form_doms = {m["domain"] for m in r["memberships"] if m["rel"] == "form"}
        learner_only = bool(form_doms & LEARNING_DOMAINS) and not bool(form_doms & TEACHING_DOMAINS)
        for layer, channel, rels, f in route(r, log=log):
            ms = [m for m in r["memberships"] if m["rel"] in rels]
            if channel == "blue" and learner_only:
                ms = [m for m in ms if m["domain"] not in TEACHING_DOMAINS]
            n = len({m["rel"] for m in ms})
            if ms:
                out.append({"layer": layer, "channel": channel, "row": r, "amount": base * dim * f * w_consumed,
                            "memberships": [{**m, "weight": m["weight"] / n} for m in ms]})
    return out


def bleed_mass(imps, cards):
    """{(layer, tier): {parent: {channel: S}}}: S = sum of event weight x membership x link weight over the imprints' direct
    domains that name the parent upstream (LI.136, one step, never to non-parents; the sum before the log)."""
    by = {c["id"]: c for c in cards}
    out = {}
    for imp in imps:
        tier = imp["row"]["tier"] if imp["layer"] == "solid" else "claimed"
        acc = out.setdefault((imp["layer"], tier), {})
        for m in imp["memberships"]:
            c = by.get(m["domain"])
            if c is None:
                continue
            for parent, w in upstream(c):
                row = acc.setdefault(parent, dict.fromkeys(CHANNELS, 0.0))
                row[imp["channel"]] += imp["amount"] * m["weight"] * w
    return out


def bleed_raw(s, governed=DEFAULT):
    """The summed luminosity whose tone-mapped level is the parent's faint bleed level, `render.parent_bleed_scale` x log(1 + S)
    (log-cumulative: doubling equal events adds a constant, never doubles; capped below the claim ceiling)."""
    scale = float(gv.governed("render.parent_bleed_scale"))
    level = min(governed.max_claimed_level, scale * math.log1p(max(0.0, s)))
    return claimed_amount(level, governed)


def _fold(imps, cards, governed):
    """{(layer, tier): {domain: {channel: summed luminosity}}} of the imprints' direct domains (before the tone map and before
    the parents' log bleed, `bleed_mass`)."""
    derived = {}
    for imp in imps:
        tier = imp["row"]["tier"] if imp["layer"] == "solid" else "claimed"
        derived.setdefault((imp["layer"], tier), []).append(
            {"entity": "x", "relation": "causal", "channel": imp["channel"], "sign": 1, "revoked": False,
             "magnitude": imp["amount"], "memberships": imp["memberships"]})
    out = {}
    direct_only = replace(governed.projection, bleed_fraction=0.0)
    for key, rs in sorted(derived.items()):
        sums = out.setdefault(key, {})
        for _entity, per_domain in sorted(project(rs, cards, direct_only, ALL_RELS).items()):
            for d, ch in per_domain.items():
                row = sums.setdefault(d, dict.fromkeys(CHANNELS, 0.0))
                for k in CHANNELS:
                    row[k] += max(0.0, ch.get(k, 0.0))
    return out


def raw_sums(rows, cards, governed=DEFAULT, asof=None, log=None):
    """{"solid": {domain: {channel: sum}}, "claimed": {...}, "tier_mass": {domain: {tier: mass}}}: summed luminosity before
    the tone map (the solid layer over all tiers; tier_mass is the solid sum over channels by tier)."""
    imps = imprints(rows, cards, governed, asof, log=log)
    folded = _fold(imps, cards, governed)
    out = {"solid": {}, "claimed": {}, "tier_mass": {}}
    for (layer, tier), sums in folded.items():
        for d, ch in sums.items():
            row = out[layer].setdefault(d, dict.fromkeys(CHANNELS, 0.0))
            for k in CHANNELS:
                row[k] += ch[k]
            if layer == "solid":
                tm = out["tier_mass"].setdefault(d, {})
                tm[tier] = tm.get(tier, 0.0) + math.fsum(ch.values())
    total = {}
    for (layer, _tier), per in bleed_mass(imps, cards).items():
        for d, ch in per.items():
            t = total.setdefault((layer, d), dict.fromkeys(CHANNELS, 0.0))
            for k in CHANNELS:
                t[k] += ch[k]
    for (layer, d), ch in total.items():
        row = out[layer].setdefault(d, dict.fromkeys(CHANNELS, 0.0))
        for k in CHANNELS:
            if ch[k] > 0.0:
                row[k] += bleed_raw(ch[k], governed)
    for (layer, tier), per in bleed_mass(imps, cards).items():
        if layer == "solid":
            for d, ch in per.items():
                tm = out["tier_mass"].setdefault(d, {})
                tm[tier] = tm.get(tier, 0.0) + math.fsum(ch.values())
    return out


def touched_domains(rows, cards, governed=DEFAULT, asof=None):
    """Domains a solid imprint names directly (not by upstream bleed)."""
    return {m["domain"] for imp in imprints(rows, cards, governed, asof) if imp["layer"] == "solid" for m in imp["memberships"]}


def touched_coarse(rows, cards, governed=DEFAULT, asof=None):
    """The coarse domains a solid imprint names directly, and the main upstream field (heaviest link, never a sector) of each
    fine domain it names: what the anchor of LI.39 and the characterisation count as touched. A fine domain's lighter
    parents are lit by the aggregate but not touched (the leak of a two-parent domain is not a field the life visited)."""
    by = {c["id"]: c for c in cards}
    out = set()
    for d in touched_domains(rows, cards, governed, asof):
        if d in by and is_fine(by[d]):
            ups = [p for p, _w in upstream(by[d]) if not p.startswith("s.")]
            out.update(ups[:1])
        else:
            out.add(d)
    return out


def touched_with_parents(rows, cards, governed=DEFAULT, asof=None):
    """Touched domains for the image: those named directly (fine ones too) and the coarse fields they make touched."""
    return touched_domains(rows, cards, governed, asof) | touched_coarse(rows, cards, governed, asof)


def channel_levels(rows, cards, governed=DEFAULT, asof=None, log=None):
    """{"solid": {domain: {red, green, blue, saturation}}, "claimed": {domain: {red, green, blue}}}: per-domain levels in
    [0, 1] and the solid layer's saturation (imprint-weighted mean of the tier saturations)."""
    raw = raw_sums(rows, cards, governed, asof, log=log)
    out = {"solid": {}, "claimed": {}}
    for layer in out:
        for d, row in raw[layer].items():
            out[layer][d] = {k: tone(row[k], governed) for k in CHANNELS}
    for d, tm in raw["tier_mass"].items():
        total = math.fsum(tm.values())
        out["solid"][d]["saturation"] = math.fsum(governed.saturation(t) * m for t, m in tm.items()) / total if total > 0 else 1.0
    return out


def _radial_kernel(depth_val, bins, sigma):
    d = min(1.0, max(0.0, float(depth_val)))
    ws = [math.exp(-0.5 * (((k + 0.5) / bins - d) / sigma) ** 2) for k in range(bins)]
    tot = math.fsum(ws) or 1.0
    return [w / tot for w in ws]


def radial_channel_levels(rows, cards, governed=DEFAULT, asof=None, bins=None, profiles=None, log=None):
    """Project events into radial depth bands across [0, 1] per domain (LI.82, LI.87): preschool/novice near core, frontier near rim.

    Returns {"bins": B, "solid": {domain: [[r, g, b, sat], ...]}, "claimed": {domain: [cl, ...]}}.
    """
    from . import depth as dp

    n_bins = int(gv.governed("tessellation.radial_bins") if bins is None else bins)
    sigma = float(gv.governed("tessellation.kernel_sigma"))
    imps = imprints(rows, cards, governed, asof, log=log)
    buckets = {}
    for imp in imps:
        r = imp["row"]
        if r.get("depth") is not None:
            d_val = float(r["depth"])
        else:
            txt = r.get("reason") or r.get("provenance", {}).get("span", "")
            d_val = float(
                dp.composite_event_depth(
                    txt,
                    counts=r.get("counts"),
                    extractor_guess=r.get("extractor_depth"),
                    memberships=r.get("memberships"),
                    cards=cards,
                    profiles=profiles,
                )["depth"]
            )
        q_depth = round(min(1.0, max(0.0, d_val)) * 50.0) / 50.0
        buckets.setdefault(q_depth, []).append(imp)

    solid_sums = {}
    claimed_sums = {}
    tier_mass = {}
    for q_depth, bucket in sorted(buckets.items()):
        weights = _radial_kernel(q_depth, n_bins, sigma)
        folded = _fold(bucket, cards, governed)
        for (layer, tier), sums in folded.items():
            for d, ch in sums.items():
                if layer == "solid":
                    arr = solid_sums.setdefault(d, [[0.0, 0.0, 0.0] for _ in range(n_bins)])
                    tm_arr = tier_mass.setdefault(d, [{} for _ in range(n_bins)])
                    m_base = math.fsum(ch[k] for k in CHANNELS)
                    for b in range(n_bins):
                        wb = weights[b]
                        for ki, k in enumerate(CHANNELS):
                            arr[b][ki] += wb * ch[k]
                        tm_arr[b][tier] = tm_arr[b].get(tier, 0.0) + wb * m_base
                else:
                    arr = claimed_sums.setdefault(d, [0.0 for _ in range(n_bins)])
                    c_val = ch["red"]
                    for b in range(n_bins):
                        arr[b] += weights[b] * c_val

    out_solid = {}
    for d, arr in sorted(solid_sums.items()):
        tm_arr = tier_mass.get(d, [{} for _ in range(n_bins)])
        row_bins = []
        for b in range(n_bins):
            vals = [round(tone(arr[b][ki], governed), 4) for ki in range(3)]
            tot = math.fsum(tm_arr[b].values())
            sat = math.fsum(governed.saturation(t) * m for t, m in tm_arr[b].items()) / tot if tot > 0 else 1.0
            row_bins.append([vals[0], vals[1], vals[2], round(sat, 4)])
        out_solid[d] = row_bins

    out_claimed = {
        d: [round(tone(arr[b], governed), 4) for b in range(n_bins)]
        for d, arr in sorted(claimed_sums.items())
    }
    return {"bins": n_bins, "solid": out_solid, "claimed": out_claimed}


def _circular_mean_deg(angles):
    if not angles:
        return None
    sx = math.fsum(math.cos(math.radians(a)) for a in angles)
    sy = math.fsum(math.sin(math.radians(a)) for a in angles)
    if sx == 0.0 and sy == 0.0:
        return angles[0] % 360.0
    return math.degrees(math.atan2(sy, sx)) % 360.0


def event_points(rows, cards, bm, governed=DEFAULT, asof=None, profiles=None, log=None):
    """Map live evidence rows to positioned fuzzy-dot point sets `(r, theta)` inside member domains (LI.89).

    Returns {"events": [...], "points": [...], "hit_px": int}. Each direct point carries `bleed=0` and subtle
    parent-domain bleed points carry `bleed=1` with attenuated intensity (`tessellation.bleed_weight`).
    """
    from . import depth as dp
    from .render import tiles as T

    by = {c["id"]: c for c in cards}
    known = set(by)
    live = [r for r in resolve_parts(rows) if not r.get("revoked") and r.get("channel") in ("positive", "prediction")]
    for r in live:
        for m in r["memberships"]:
            if m["domain"] not in known:
                raise ValueError(f"unknown domain {m['domain']}")

    base_rad = float(gv.governed("tessellation.point_radius"))
    bleed_rad = float(gv.governed("tessellation.bleed_point_radius"))
    bleed_w = float(gv.governed("tessellation.bleed_weight"))
    hit_px = int(gv.governed("tessellation.point_hit_px"))

    events_out = []
    points_out = []
    for r in live:
        if r.get("depth") is not None:
            d_val = float(r["depth"])
            d_basis = r.get("depth_basis", "stated")
        else:
            txt = r.get("reason") or r.get("provenance", {}).get("span", "")
            comp = dp.composite_event_depth(
                txt,
                counts=r.get("counts"),
                extractor_guess=r.get("extractor_depth"),
                memberships=r["memberships"],
                cards=cards,
                profiles=profiles,
            )
            d_val = float(comp["depth"])
            d_basis = comp["basis"]

        ag = row_agency(r)
        row_imps = imprints([r], cards, governed, asof, log=log)
        direct_solid = {}
        direct_claimed = {}
        for imp in row_imps:
            for m in imp["memberships"]:
                dom = m["domain"]
                amt = max(0.0, imp["amount"] * m["weight"])
                if imp["layer"] == "solid":
                    row_rgb = direct_solid.setdefault(dom, [0.0, 0.0, 0.0])
                    row_rgb[CHANNELS.index(imp["channel"])] += amt
                else:
                    direct_claimed[dom] = direct_claimed.get(dom, 0.0) + amt

        direct_doms = []
        seen_doms = set()
        for m in r["memberships"]:
            d = m["domain"]
            if d not in seen_doms and (d in bm.slices or d in bm.fine):
                seen_doms.add(d)
                direct_doms.append(d)
        if not direct_doms:
            continue

        ei = len(events_out)
        sat = round(governed.saturation(r["tier"]), 4)
        mag = float(r["magnitude"])
        scale_r = base_rad * (0.75 + 0.5 * min(1.0, mag))

        sl_angles = {d: ((bm.slices.get(d) or bm.fine.get(d)).start + (bm.slices.get(d) or bm.fine.get(d)).width / 2.0) % 360.0 for d in direct_doms}
        span_txt = str(r.get("provenance", {}).get("span") or "")
        reason_txt = str(r.get("reason") or span_txt or r.get("relation") or "event")

        mems_meta = [
            {
                "id": m["domain"],
                "l": by[m["domain"]]["label"] if m["domain"] in by else m["domain"],
                "r": m["rel"],
                "w": round(float(m["weight"]), 4),
            }
            for m in r["memberships"]
            if m["domain"] in by
        ]

        ev_rgb_max = [0.0, 0.0, 0.0]
        ev_cl_max = 0.0
        for d in direct_doms:
            sl = bm.slices.get(d) or bm.fine.get(d)
            raw_rgb = direct_solid.get(d, [0.0, 0.0, 0.0])
            rgb = [round(tone(raw_rgb[k], governed), 4) for k in range(3)]
            cl = round(tone(direct_claimed.get(d, 0.0), governed), 4)
            if not any(rgb) and cl <= 0.0:
                continue
            for k in range(3):
                if rgb[k] > ev_rgb_max[k]:
                    ev_rgb_max[k] = rgb[k]
            if cl > ev_cl_max:
                ev_cl_max = cl

            r0, r1 = (float(sl.profile["r_min"]), float(sl.profile["r_max"])) if sl.profile else (float(sl.r0), float(sl.r1))
            r_span = max(0.0, r1 - r0)
            margin = min(0.015, 0.15 * r_span)
            lo_r = r0 + margin
            hi_r = max(lo_r, r1 - margin)

            digest = hashlib.sha256(f"{ei}:{r.get('valid_time', '')}:{span_txt}:{d}".encode("utf-8")).digest()
            u_ang = (int.from_bytes(digest[:4], "big") / 0xFFFFFFFF) * 2.0 - 1.0
            u_rad = (int.from_bytes(digest[4:8], "big") / 0xFFFFFFFF) * 2.0 - 1.0

            rad_pos = min(hi_r, max(lo_r, d_val + u_rad * min(0.02, 0.15 * r_span)))
            mid = sl_angles[d]
            wf = T.profile_width_factor(rad_pos, sl.profile) if sl.profile else 1.0
            hw = (sl.width / 2.0) * wf
            if hw <= 1e-6:
                hw = sl.width / 2.0

            other_angs = [sl_angles[od] for od in direct_doms if od != d]
            co_mid = _circular_mean_deg(other_angs) if other_angs else mid
            diff = ((co_mid - mid + 540.0) % 360.0) - 180.0
            pull = 0.35 * hw * math.tanh(diff / 45.0)
            offset = max(-0.85 * hw, min(0.85 * hw, pull + 0.40 * hw * u_ang))
            ang_deg = (mid + offset) % 360.0
            rad_rad = math.radians(ang_deg)
            x = rad_pos * math.cos(rad_rad)
            y = rad_pos * math.sin(rad_rad)

            points_out.append({
                "ei": ei,
                "id": d,
                "x": round(x, 5),
                "y": round(y, 5),
                "r": round(rad_pos, 4),
                "a": round(ang_deg, 2),
                "rgb": rgb,
                "sat": sat,
                "cl": cl,
                "rad": round(scale_r, 4),
                "bleed": 0,
            })

            if d in by:
                for pid, pw in upstream(by[d]):
                    psl = bm.slices.get(pid) or bm.fine.get(pid)
                    if psl is None:
                        continue
                    prad = min(0.98, max(0.02, rad_pos))
                    pmid = (psl.start + psl.width / 2.0) % 360.0
                    pdiff = ((pmid - ang_deg + 540.0) % 360.0) - 180.0
                    pang = (ang_deg + 0.15 * pdiff) % 360.0
                    prad_rad = math.radians(pang)
                    att = bleed_w * float(pw)
                    b_rgb = [round(c * att, 4) for c in rgb]
                    b_cl = round(cl * att, 4)
                    if not any(b_rgb) and b_cl <= 0.0:
                        continue
                    points_out.append({
                        "ei": ei,
                        "id": pid,
                        "from": d,
                        "x": round(prad * math.cos(prad_rad), 5),
                        "y": round(prad * math.sin(prad_rad), 5),
                        "r": round(prad, 4),
                        "a": round(pang, 2),
                        "rgb": b_rgb,
                        "sat": sat,
                        "cl": b_cl,
                        "rad": round(bleed_rad, 4),
                        "bleed": 1,
                    })

        if not any(ev_rgb_max) and ev_cl_max <= 0.0:
            continue
        events_out.append({
            "ei": ei,
            "t": reason_txt,
            "d": r.get("valid_time", ""),
            "rt": r.get("record_time", r.get("valid_time", "")),
            "k": r.get("tier", ""),
            "ch": r.get("channel", ""),
            "prod": production(r),
            "agency": ag or "",
            "blue_pending": bool(ag == "producer" and any(m["rel"] == "outcome" for m in r["memberships"])),
            "tk": r.get("test_kind") or "",
            "rel": r.get("relation", ""),
            "mag": round(mag, 4),
            "conf": round(float(r.get("confidence", 0.0)), 3),
            "depth": round(d_val, 4),
            "depth_basis": d_basis,
            "src": str(r.get("provenance", {}).get("source", "")),
            "span": span_txt,
            "patch": str(r.get("_patch") or ""),
            "rgb": [round(x, 4) for x in ev_rgb_max],
            "cl": round(ev_cl_max, 4),
            "m": mems_meta,
        })

    return {"events": events_out, "points": points_out, "hit_px": hit_px}


def learning_memberships(subjects, learning_domain="c.self_directed_learning"):
    """Build LI.83 dual-domain memberships for learning about subject(s): `form` on Learning, `content` on subject(s)."""
    if not isinstance(learning_domain, str) or not learning_domain.strip():
        raise ValueError("learning_domain must be a non-empty string")
    if isinstance(subjects, str):
        raw = [subjects]
    else:
        if isinstance(subjects, (bytes, dict)):
            raise ValueError("subjects must be a domain id string or sequence of domain ids")
        raw = list(subjects)
    cleaned = []
    for d in raw:
        if not isinstance(d, str) or not d.strip():
            raise ValueError(f"invalid subject domain id {d!r}")
        if d not in cleaned:
            cleaned.append(d)
    if not cleaned:
        raise ValueError("learning_memberships requires at least one subject domain")
    w = round(1.0 / len(cleaned), 6)
    weights = [w] * (len(cleaned) - 1) + [round(1.0 - w * (len(cleaned) - 1), 6)]
    return [{"domain": learning_domain, "rel": "form", "weight": 1.0}] + [
        {"domain": d, "rel": "content", "weight": wt} for d, wt in zip(cleaned, weights)
    ]
