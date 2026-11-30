"""Life-level co-occurrence of coarse fields from the event generator (LI.60 placement clean-up; `data/events/gaps_wave1.md`, sizing).

A synthetic person touches a coarse field in a year when any event of that year names it in a membership (a fine domain counts for
its coarse parents). A pair of fields is co-touched in a person-year when both are touched; its support is the number of person-years
that touch both, counted once per person-year however many events do. Reported per pair: raw support, Dice (2 n_ab / (n_a + n_b)) and
lift (n_ab N / (n_a n_b), N = person-years touching any field), lift only from the governed minimum support (`cooccurrence.min_support`).
A generator-produced pair is a hypothesis about co-occurrence, not data; the event-level counts of `label_cooccurrence_v1.json` (fine
domains rolled up to coarse fields) are the independent signal, merged in `combine` with governed weights. No layout reads either yet.

Deterministic for a seed: the generator's streams are per (seed, region, mechanism); counts are integers; ratios use IEEE division in a
fixed order; every output is sorted. The runtime is the only non-deterministic field and is reported apart from the content.

    python3 -m lifeimage.cooccurrence [--people 10000] [--regions KEN IND DEU BRA USA CHN EGY] [--seed 1] [--out data/coarse/life_cooccurrence_v1.json]
"""
import argparse
import json
import random
import subprocess
import time
import warnings
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

from .governed import governed

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "coarse" / "life_cooccurrence_v1.json"
EVENT_PAIRS = ROOT / "data" / "refinement" / "label_cooccurrence_v1.json"
COVERAGE = ROOT / "data" / "events" / "coverage_v1.json"
REGIONS = ("KEN", "IND", "DEU", "BRA", "USA", "CHN", "EGY")   # the seven calibration countries (data/events/calibration/README.md)


# ---- the counts ----
class Counts:
    """Person-year counts: `n_py` person-years touching at least one field, `field[f]` those touching f, `pair[(a, b)]` (a < b) those touching both."""

    def __init__(self):
        self.n_py, self.n_people, self.n_events = 0, 0, 0
        self.field, self.pair = Counter(), Counter()
        self.cross = Counter()    # (a, b), a < b: person-years where the two fields are touched by different events (LI.78: no single event bundles them)
        self.before = Counter()   # (a, b) directed: person-years where an event touching a is strictly earlier than an event touching b (LI.79: ordered evidence)

    def add_person_year(self, fields, events=None):
        """One person-year's set of touched fields; each pair is counted once however many events touched it. `events`, when given, is the
        year's [(valid_time, fields)] in time order: it adds the cross-event count (pair touched by different events) and the directed count."""
        fs = sorted(fields)
        if not fs:
            return
        self.n_py += 1
        self.field.update(fs)
        self.pair.update(combinations(fs, 2))
        if events is not None:
            idx, first, last = {}, {}, {}
            for i, (t, efs) in enumerate(events):
                for f in efs:
                    idx.setdefault(f, set()).add(i)
                    first.setdefault(f, t)
                    last[f] = t
            for a, b in combinations(fs, 2):
                if not (len(idx[a]) == 1 and idx[a] == idx[b]):   # a and b live in different events unless each is touched by the one same event
                    self.cross[(a, b)] += 1
            for a in fs:
                for b in fs:
                    if a != b and first[a] < last[b]:
                        self.before[(a, b)] += 1

    def add_person(self, year_fields):
        """`year_fields`: {year: set of fields} (no event structure) or {year: [(valid_time, fields)]} (adds cross-event and directed counts)."""
        self.n_people += 1
        for v in year_fields.values():
            if isinstance(v, list):
                self.add_person_year(set().union(*(fs for _, fs in v)), v)
            else:
                self.add_person_year(v)

    def merge(self, other):
        self.n_py += other.n_py
        self.n_people += other.n_people
        self.n_events += other.n_events
        self.field.update(other.field)
        self.pair.update(other.pair)
        self.cross.update(other.cross)
        self.before.update(other.before)


def event_year(e):
    """The calendar year of an event's valid time (the person-year it falls in)."""
    return str(e["valid_time"])[:4]


def person_year_fields(events, fields_of):
    """{year: set of coarse fields} for one person's events; `fields_of(event)` gives the coarse fields an event touches."""
    out = defaultdict(set)
    for e in events:
        out[event_year(e)].update(fields_of(e))
    return out


def person_year_events(events, fields_of):
    """{year: [(valid_time, fields)]} in time order for one person's events: the event structure `Counts.add_person` needs for the cross-event
    and directed counts (events with no field are dropped)."""
    out = defaultdict(list)
    for e in sorted(events, key=lambda e: str(e["valid_time"])):
        fs = frozenset(fields_of(e))
        if fs:
            out[event_year(e)].append((str(e["valid_time"]), fs))
    return out


def make_fields_of(fields=None):
    """`event -> sorted coarse fields it touches` (memberships rolled up through the fine cards), cached by the events' domain set; only `fields` are kept."""
    from .eventgen import coverage as cv
    resolve = cv._resolver()
    keep = frozenset(fields if fields is not None else cv.coarse_fields())
    cache = {}

    def fields_of(e):
        key = tuple(sorted(m["domain"] for m in e["memberships"]))
        if key not in cache:
            cache[key] = tuple(sorted({f for d in key for f in resolve(d)} & keep))
        return cache[key]
    return fields_of


def collect(regions=REGIONS, people_per_region=10000, seed=1, fields_of=None, table=None, progress=None):
    """Counts over `people_per_region` synthetic people in each region (one world per region; its people are streamed, never all held)."""
    from .eventgen import calibration as cal, relational
    from .eventgen.world import World
    table = table or cal.load_table()
    fields_of = fields_of or make_fields_of()
    total = Counts()
    for r in regions:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            w = World(table, (r,), people_per_region, seed, region_map=cal.load_regions())
            for p in w.people:
                w.relational_degraded = []
                evs = relational.person_events(w, p, True)
                total.n_events += len(evs)
                total.add_person(person_year_events(evs, fields_of))
        if progress:
            progress(r, total)
    return total


# ---- the measures ----
def pair_measures(counts, min_support=None, basis="any"):
    """[{a, b, support, dice, lift}] over every observed pair, sorted by pair; lift is None below `min_support`. `basis` "any" counts a pair
    touched in a person-year however (one event or several); "cross" only where different events touch the two fields (LI.78), so a
    bundle named by one event kind gives no support. The fields' own counts stay those of every touch."""
    ms = governed("cooccurrence.min_support") if min_support is None else min_support
    out = []
    for (a, b), n in sorted((counts.cross if basis == "cross" else counts.pair).items()):
        na, nb = counts.field[a], counts.field[b]
        out.append({"a": a, "b": b, "support": n, "dice": 2 * n / (na + nb), "lift": (n * counts.n_py) / (na * nb) if n >= ms else None})
    return out


def top_lift(measures, k=30, min_support=None):
    """The k pairs of strongest lift among those with lift defined (ties by support, then names)."""
    rows = [m for m in measures if m["lift"] is not None and (min_support is None or m["support"] >= min_support)]
    return sorted(rows, key=lambda m: (-m["lift"], -m["support"], m["a"], m["b"]))[:k]


def coverage_summary(counts, fields, min_support=None):
    """Share of all field pairs observed at support >= 1, >= min_support and >= 10, and the fields that touch any pair."""
    ms = governed("cooccurrence.min_support") if min_support is None else min_support
    possible = len(fields) * (len(fields) - 1) // 2
    n1, nms, n10 = len(counts.pair), sum(1 for v in counts.pair.values() if v >= ms), sum(1 for v in counts.pair.values() if v >= 10)
    in_pairs = sorted({f for p in counts.pair for f in p})
    return {"pairs_possible": possible, "pairs_ge1": n1, "share_ge1": n1 / possible, "pairs_ge_min_support": nms, "share_ge_min_support": nms / possible,
            "pairs_ge10": n10, "share_ge10": n10 / possible, "fields_reached": sorted(f for f in fields if counts.field[f] > 0), "fields_in_pairs": in_pairs}


# ---- counterexamples (probe) ----
def shuffle_touches(person_years, seed=1):
    """Null model: the multiset of (person-year, field) touches reassigned at random among person-years, keeping every field's frequency
    and every person-year's size (so only the association between fields is destroyed). `person_years` is a list of field sets."""
    rng = random.Random(f"cooccurrence-shuffle:{seed}")
    pool = [f for fs in person_years for f in sorted(fs)]
    rng.shuffle(pool)
    out, i = [], 0
    for fs in person_years:
        k = len(fs)
        chosen = set(pool[i:i + k])
        i += k
        out.append(chosen)   # a duplicate draw leaves the person-year one field smaller: a negligible loss of size, the frequencies stay
    return out


def counts_of(person_years):
    c = Counts()
    for fs in person_years:
        c.add_person_year(fs)
    return c


# ---- event-level signal and the combined view ----
def rollup_event_pairs(path=EVENT_PAIRS, fields=None, min_count=None):
    """Event-level coarse co-occurrence from label_cooccurrence_v1 `domain_pairs`, fine domains rolled up to coarse fields. A domain pair's
    events are split evenly over the field pairs it maps to (so the total is conserved; a pair of domains under the same single field adds
    nothing). Returns {'pair': {(a, b): events}, 'field': {f: co-occurrence mass}, 'events'}; pairs below `min_count` events are dropped."""
    from .eventgen import coverage as cv
    mc = governed("cooccurrence.event_min_count") if min_count is None else min_count
    resolve = cv._resolver()
    keep = frozenset(fields if fields is not None else cv.coarse_fields())
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    pair, field = Counter(), Counter()
    for x, y, n in d["domain_pairs"]:
        if n < mc:
            continue
        px, py = [f for f in resolve(x) if f in keep], [f for f in resolve(y) if f in keep]
        combos = sorted({tuple(sorted((a, b))) for a in px for b in py if a != b})
        for c in combos:
            pair[c] += n / len(combos)
            field[c[0]] += n / len(combos)   # a field's mass is the pair mass it takes part in, so a pair never exceeds either field and Dice stays in [0, 1]
            field[c[1]] += n / len(combos)
    return {"pair": pair, "field": field, "events": d["events"]}


def combine(life, event, w_life=None, w_event=None):
    """Combined similarity per pair: w_life * Dice_life + w_event * Dice_event (zero where a source has no pair), over the union of pairs,
    sorted by pair. `life` is the list from `pair_measures`; `event` the result of `rollup_event_pairs`. The weights are governed
    (`cooccurrence.weight_life`, `cooccurrence.weight_event`) and are not normalised: each Dice is already in [0, 1]."""
    wl = governed("cooccurrence.weight_life") if w_life is None else w_life
    we = governed("cooccurrence.weight_event") if w_event is None else w_event
    L = {(m["a"], m["b"]): m for m in life}
    out = []
    for k in sorted(set(L) | set(event["pair"])):
        dl = L[k]["dice"] if k in L else 0.0
        n = event["pair"].get(k, 0.0)
        de = 2 * n / (event["field"][k[0]] + event["field"][k[1]]) if n else 0.0
        out.append({"a": k[0], "b": k[1], "life_support": L[k]["support"] if k in L else 0, "life_dice": dl, "event_count": round(n, 6), "event_dice": de, "combined": wl * dl + we * de})
    return out


# ---- the report ----
def _commit():
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except Exception:  # not a checkout: leave the commit unrecorded
        return None


def _r(x):
    return None if x is None else round(x, 6)


def build_report(regions=REGIONS, people_per_region=10000, seed=1, event_path=EVENT_PAIRS, verbose=False):
    from .eventgen import coverage as cv
    fields = cv.coarse_fields()
    fields_of = make_fields_of(fields)
    t0 = time.time()
    counts = collect(regions, people_per_region, seed, fields_of,
                     progress=(lambda r, c: print(f"  {r}: {c.n_people} people, {c.n_py} person-years, {len(c.pair)} pairs, {time.time() - t0:.0f} s", flush=True)) if verbose else None)
    seconds = time.time() - t0
    life = pair_measures(counts)
    cross = pair_measures(counts, basis="cross")
    cr = {(m["a"], m["b"]): m for m in cross}
    ev = rollup_event_pairs(event_path, fields)
    comb = combine(life, ev)
    cov = coverage_summary(counts, fields)
    ms = governed("cooccurrence.min_support")
    rep = {
        "version": 1,
        "parameters": {"unit": "person-year (year of the event's valid time)", "min_support": ms, "weight_life": governed("cooccurrence.weight_life"), "weight_event": governed("cooccurrence.weight_event"),
                       "event_min_count": governed("cooccurrence.event_min_count"), "people_per_region": people_per_region, "regions": list(regions),
                       "lift": "support * N / (n_a * n_b), N = person-years touching any field; null below min_support", "top_lift_basis": "cross-event support (different events touch the two fields; LI.78); `top_lift_any` counts every touch; `pairs` carry support (any touch), cross_support, cross_lift and the directed before_ab/before_ba (an event touching a strictly earlier than one touching b, LI.79; evidence only)", "dice": "2 * support / (n_a + n_b)"},
        "commit": _commit(), "seeds": [seed],
        "sample": {"people": counts.n_people, "events": counts.n_events, "person_years": counts.n_py},
        "fields_covered": cov["fields_reached"], "n_fields_covered": len(cov["fields_reached"]),
        "coverage": {k: (_r(v) if isinstance(v, float) else v) for k, v in cov.items() if k not in ("fields_reached", "fields_in_pairs")},
        "field_person_years": {f: counts.field[f] for f in fields if counts.field[f] > 0},
        "pairs": [dict({"a": m["a"], "b": m["b"], "support": m["support"], "dice": _r(m["dice"]), "lift": _r(m["lift"])},
                       cross_support=cr[(m["a"], m["b"])]["support"] if (m["a"], m["b"]) in cr else 0, cross_lift=_r(cr[(m["a"], m["b"])]["lift"]) if (m["a"], m["b"]) in cr else None,
                       before_ab=counts.before[(m["a"], m["b"])], before_ba=counts.before[(m["b"], m["a"])]) for m in life],
        "top_lift": [{"a": m["a"], "b": m["b"], "support": m["support"], "dice": _r(m["dice"]), "lift": _r(m["lift"])} for m in top_lift(cross, 30)],
        "top_lift_any": [{"a": m["a"], "b": m["b"], "support": m["support"], "dice": _r(m["dice"]), "lift": _r(m["lift"])} for m in top_lift(life, 30)],
        "event_level": {"source": "data/refinement/label_cooccurrence_v1.json domain_pairs rolled up to coarse fields", "events": ev["events"], "pairs": len(ev["pair"])},
        "combined": [{k: (_r(v) if isinstance(v, float) else v) for k, v in m.items()} for m in comb],
        "runtime_seconds": round(seconds, 1),
    }
    return rep


def content(rep):
    """The deterministic part of a report (everything but the runtime)."""
    return {k: v for k, v in rep.items() if k != "runtime_seconds"}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--people", type=int, default=10000, help="people per region")
    ap.add_argument("--regions", nargs="+", default=list(REGIONS))
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    rep = build_report(a.regions, a.people, a.seed, verbose=True)
    Path(a.out).write_text(json.dumps(rep, sort_keys=True, indent=1) + "\n", encoding="utf-8")
    c = rep["coverage"]
    print(f"{rep['sample']['people']} people, {rep['sample']['person_years']} person-years, {rep['n_fields_covered']} fields; pairs support>=1 {c['share_ge1']:.1%}, "
          f">={rep['parameters']['min_support']} {c['share_ge_min_support']:.1%}, >=10 {c['share_ge10']:.1%}; {rep['runtime_seconds']} s")
