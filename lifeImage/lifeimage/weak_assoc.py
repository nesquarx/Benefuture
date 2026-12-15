"""Scrutiny of weak life-level associations (LI.78): which generator event kinds produce a field pair, and why.

Every pair of the top of `life_cooccurrence_v1.json` is classified by the first cause that applies:
  chance            support below `chance_floor` person-years (cause iv: lift of two rare fields is large at support 3 by chance alone);
  within_event      the generator's own kinds explain the pair: at least `bundle_share` of the rarer field's kind rate comes from kinds naming both
                    (containment; the rate-weighted event Dice is reported beside it). Cause iii, the mechanism for every such pair;
                    split by why the event bundles them:
      near_duplicate   the two coarse fields look like duplicates (shared anchor code, or label or description words overlap; cause ii);
      hand_bundle      otherwise: a hand-set kind membership line puts the fields together (cause i);
  cross_event       the rest: the pair is also made by different events (a life-level signal, or a stage-of-life confounder; cause v).
Static: kinds and their fields are read from the catalogue; the person-year rate of each kind comes from a small world (`kind_rates`).
`duplicate_candidates` lists coarse field pairs that look like duplicates, for the author's review (nothing is merged here).

    python3 -m lifeimage.weak_assoc [--top 100]
"""
import argparse
import json
import re
from collections import Counter
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "data" / "coarse" / "life_cooccurrence_v1.json"
CARDS = ROOT / "data" / "coarse" / "seed_v3.jsonl"

REJECTED = (   # the pairs the author rejected as weak (LI.78)
    ("c.gambling", "c.sport_spectating"),
    ("c.arts_humanities_studies", "c.history_science"),
    ("c.home_energy_utilities", "c.public_safety_emergency"),
    ("c.construction_trades", "c.skilled_trades"),
    ("c.manufacturing", "c.skilled_trades"),
    ("c.occupational_safety", "c.skilled_trades"),
)
BUNDLE_SHARE = 0.8     # governed default (`weak_assoc.bundle_share`): rate share of the touching kinds that name both fields
CHANCE_FLOOR = 10      # support below which a pair is called chance (the shuffled-touches probe reaches lift 14 at support 3, 2.7 at 50)
ANCHOR_MAX_USE = 3     # an anchor shared by more fields than this is too broad to show two fields are duplicates
STOP = frozenset("and the of in at for or a an to on with other work working services service".split())


def kind_fields(region="KEN"):
    """({kind: sorted coarse fields it touches}, {kind: {relation: [domains]}}), memberships rolled up as the co-occurrence run does."""
    from . import cooccurrence as co
    from .eventgen import relational
    fo = co.make_fields_of()
    fields, lines = {}, {}
    for k in sorted(relational.SPECS):
        mems = relational.event_memberships(k, region)
        fields[k] = tuple(fo({"memberships": mems}))
        by = {}
        for m in mems:
            by.setdefault(m["rel"], []).append(m["domain"])
        lines[k] = by
    return fields, lines


def kind_rates(regions=None, people_per_region=1000, seed=1):
    """({kind: events per person-year}, {kind: events}, person_years) over a small world (all kinds incl. diary kinds); the rate is read against
    the person-years touching any field, so the weight of a kind is comparable across kinds."""
    import warnings
    from . import cooccurrence as co
    from .eventgen import calibration as cal, relational
    from .eventgen.world import World
    table, fo = cal.load_table(), co.make_fields_of()
    n_events, py = Counter(), 0
    for r in regions or co.REGIONS:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            w = World(table, (r,), people_per_region, seed, region_map=cal.load_regions())
            for p in w.people:
                w.relational_degraded = []
                evs = relational.person_events(w, p, True)
                years = set()
                for e in evs:
                    n_events[e["kind"]] += 1
                    if fo(e):
                        years.add(co.event_year(e))
                py += len(years)
    return {k: v / py for k, v in sorted(n_events.items())}, dict(sorted(n_events.items())), py


def trace_pair(a, b, fields, lines):
    """Kinds naming both fields, only a, only b, with the membership lines of the kinds naming both."""
    both = [k for k, fs in fields.items() if a in fs and b in fs]
    only_a = [k for k, fs in fields.items() if a in fs and b not in fs]
    only_b = [k for k, fs in fields.items() if b in fs and a not in fs]
    return {"a": a, "b": b, "both": both, "only_a": only_a, "only_b": only_b, "lines": {k: lines[k] for k in both}}


def event_dice(a, b, fields, rates):
    """Rate-weighted event Dice of a pair: 2 * rate(kinds naming both) / (rate(kinds naming a) + rate(kinds naming b)); 0 where neither is named."""
    ra = sum(rates.get(k, 0.0) for k, fs in fields.items() if a in fs)
    rb = sum(rates.get(k, 0.0) for k, fs in fields.items() if b in fs)
    rab = sum(rates.get(k, 0.0) for k, fs in fields.items() if a in fs and b in fs)
    return 2 * rab / (ra + rb) if ra + rb else 0.0


def containment(a, b, fields, rates):
    """Share of the rarer field's kind rate that comes from kinds naming both (overlap coefficient): 1 when the rarer field exists only inside
    bundles with the other, however common the other is elsewhere."""
    ra = sum(rates.get(k, 0.0) for k, fs in fields.items() if a in fs)
    rb = sum(rates.get(k, 0.0) for k, fs in fields.items() if b in fs)
    rab = sum(rates.get(k, 0.0) for k, fs in fields.items() if a in fs and b in fs)
    return rab / min(ra, rb) if min(ra, rb) else 0.0


# ---- near-duplicate fields ----
def _words(text):
    return {w for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP and len(w) > 2}


def load_cards(path=CARDS):
    return {c["id"]: c for c in (json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()) if c["id"].startswith("c.")}


def anchor_use(cards):
    """{(source, code): number of coarse fields carrying it}: a broad anchor (a whole ISIC section, an OpenAlex field) is shared by many fields."""
    return Counter((x["source"], x["code"]) for c in cards.values() for x in c["anchors"])


_USE = {}


def similarity(ca, cb, use=None, max_use=ANCHOR_MAX_USE):
    """Evidence that two coarse fields are near-duplicates: specific shared anchor codes (carried by at most `max_use` fields), Jaccard of label
    words, Jaccard of description words."""
    if use is None:
        if not _USE:
            _USE.update(anchor_use(load_cards()))
        use = _USE
    anchors = {a for a in {(x["source"], x["code"]) for x in ca["anchors"]} & {(x["source"], x["code"]) for x in cb["anchors"]} if use[a] <= max_use}
    la, lb = _words(ca["label"]), _words(cb["label"])
    da, db = _words(ca["description"]), _words(cb["description"])
    j = lambda x, y: len(x & y) / len(x | y) if x | y else 0.0
    return {"shared_anchors": sorted(f"{s}:{c}" for s, c in anchors), "label_jaccard": round(j(la, lb), 3), "description_jaccard": round(j(da, db), 3)}


def is_near_duplicate(sim):
    """A shared anchor code, or label words overlapping by a third, or description words overlapping by a third."""
    return bool(sim["shared_anchors"]) or sim["label_jaccard"] >= 0.34 or sim["description_jaccard"] >= 0.34


def duplicate_candidates(cards=None, fields=None, rates=None, min_event_dice=0.0):
    """[{a, b, evidence..., event_dice}] over coarse field pairs that look like duplicates, strongest first; for the author's review, never merged."""
    cards = cards or load_cards()
    out = []
    for a, b in combinations(sorted(cards), 2):
        s = similarity(cards[a], cards[b])
        if is_near_duplicate(s):
            row = {"a": a, "b": b, **s}
            if fields is not None:
                row["event_dice"] = round(event_dice(a, b, fields, rates or {}), 3)
            out.append(row)
    return sorted(out, key=lambda r: (-len(r["shared_anchors"]), -r["description_jaccard"], -r["label_jaccard"], r["a"], r["b"]))


# ---- classification ----
def cause_of(a, b, support, fields, rates, cards, chance_floor=CHANCE_FLOOR, bundle_share=BUNDLE_SHARE):
    """The cause class of one pair (see the module doc): chance | near_duplicate | hand_bundle | cross_event."""
    if support < chance_floor:
        return "chance"
    if containment(a, b, fields, rates) >= bundle_share:
        return "near_duplicate" if is_near_duplicate(similarity(cards[a], cards[b])) else "hand_bundle"
    return "cross_event"


def classify_pairs(rows, fields, rates, cards):
    return [dict(r, cause=cause_of(r["a"], r["b"], r["support"], fields, rates, cards), containment=round(containment(r["a"], r["b"], fields, rates), 3), event_dice=round(event_dice(r["a"], r["b"], fields, rates), 3)) for r in rows]


def shares(classified):
    c = Counter(r["cause"] for r in classified)
    n = len(classified)
    return {k: (v, round(v / n, 3)) for k, v in sorted(c.items())}


def ranked(report):
    """The report's pairs with a lift, strongest first (ties by support, then names): the order `top_lift` uses."""
    pairs = [p for p in report["pairs"] if p["lift"] is not None]
    return sorted(pairs, key=lambda m: (-m["lift"], -m["support"], m["a"], m["b"]))


def rank_of(rows, a, b):
    """1-based rank of the pair (a, b) in `rows`, or None where it is absent."""
    k = tuple(sorted((a, b)))
    for i, r in enumerate(rows, 1):
        if (r["a"], r["b"]) == k:
            return i
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=100)
    ap.add_argument("--people", type=int, default=1000)
    a = ap.parse_args()
    fields, lines = kind_fields()
    rates, n_ev, py = kind_rates(people_per_region=a.people)
    cards = load_cards()
    rep = json.loads(REPORT.read_text(encoding="utf-8"))
    rows = ranked(rep)
    for x, y in REJECTED:
        t = trace_pair(x, y, fields, lines)
        print(x, y, "rank", rank_of(rows, x, y), "both:", {k: round(1000 * rates.get(k, 0), 2) for k in t["both"]}, "only a:", t["only_a"], "only b:", t["only_b"],
              "event_dice", round(event_dice(x, y, fields, rates), 3), similarity(cards[x], cards[y]))
    for n in (30, 100):
        print(n, shares(classify_pairs(rows[:n], fields, rates, cards)))


if __name__ == "__main__":
    main()
