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


def _annual_kinds():
    from .eventgen import domains
    return frozenset(domains.ANNUAL) | {"voting", "religious_service"}


# ---- the counts ----
class Counts:
    """Person-year counts: `n_py` person-years touching at least one field, `field[f]` those touching f, `pair[(a, b)]` (a < b) those touching both."""

    def __init__(self):
        self.n_py, self.n_occ_py, self.n_people, self.n_events = 0, 0, 0, 0
        self.field, self.pair = Counter(), Counter()
        self.field_occ, self.pair_occ = Counter(), Counter()
        self.field_ann, self.field_non_ann = Counter(), Counter()
        self.cross = Counter()    # (a, b), a < b: person-years where the two fields are touched by different events (LI.78: no single event bundles them)
        self.cross_occ = Counter()
        self.before = Counter()   # (a, b) directed: person-years where an event touching a is strictly earlier than an event touching b (LI.79: ordered evidence)

    def add_person_year(self, fields, events=None):
        """One person-year's set of touched fields; each pair is counted once however many events touched it. `events`, when given, is the
        year's [(valid_time, fields)] or [(valid_time, fields, is_annual)] in time order: it adds cross-event, occasion-year, and directed counts."""
        fs = sorted(fields)
        if not fs:
            return
        self.n_py += 1
        self.field.update(fs)
        self.pair.update(combinations(fs, 2))
        if events is not None:
            idx, first, last = {}, {}, {}
            is_occ = False
            ann_fs, non_fs = set(), set()
            for i, ev in enumerate(events):
                t, efs = ev[0], ev[1]
                is_ann = bool(ev[2]) if len(ev) > 2 else False
                if is_ann:
                    is_occ = True
                    ann_fs.update(efs)
                else:
                    non_fs.update(efs)
                for f in efs:
                    idx.setdefault(f, set()).add(i)
                    first.setdefault(f, t)
                    last[f] = t
            self.field_ann.update(ann_fs)
            self.field_non_ann.update(non_fs)
            if is_occ:
                self.n_occ_py += 1
                self.field_occ.update(fs)
                self.pair_occ.update(combinations(fs, 2))
            for a, b in combinations(fs, 2):
                if not (len(idx[a]) == 1 and idx[a] == idx[b]):   # a and b live in different events unless each is touched by the one same event
                    self.cross[(a, b)] += 1
                    if is_occ:
                        self.cross_occ[(a, b)] += 1
            for a in fs:
                for b in fs:
                    if a != b and first[a] < last[b]:
                        self.before[(a, b)] += 1

    def add_person(self, year_fields):
        """`year_fields`: {year: set of fields} (no event structure) or {year: [(valid_time, fields[, is_annual])]}."""
        self.n_people += 1
        for v in year_fields.values():
            if isinstance(v, list):
                self.add_person_year(set().union(*(ev[1] for ev in v)), v)
            else:
                self.add_person_year(v)

    def merge(self, other):
        self.n_py += other.n_py
        self.n_occ_py += other.n_occ_py
        self.n_people += other.n_people
        self.n_events += other.n_events
        self.field.update(other.field)
        self.pair.update(other.pair)
        self.field_occ.update(other.field_occ)
        self.pair_occ.update(other.pair_occ)
        self.field_ann.update(other.field_ann)
        self.field_non_ann.update(other.field_non_ann)
        self.cross.update(other.cross)
        self.cross_occ.update(other.cross_occ)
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
    """{year: [(valid_time, fields, is_annual)]} in time order for one person's events: the event structure `Counts.add_person` needs for
    cross-event, occasion-year, and directed counts (events with no field are dropped)."""
    annual = _annual_kinds()
    out = defaultdict(list)
    for e in sorted(events, key=lambda e: str(e["valid_time"])):
        fs = frozenset(fields_of(e))
        if fs:
            out[event_year(e)].append((str(e["valid_time"]), fs, e.get("kind") in annual))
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


def collect(regions=REGIONS, people_per_region=10000, seed=1, fields_of=None, table=None, progress=None, return_people=False):
    """Counts over `people_per_region` synthetic people in each region (one world per region; its people are streamed, never all held)."""
    from .eventgen import calibration as cal, relational
    from .eventgen.world import World
    table = table or cal.load_table()
    fields_of = fields_of or make_fields_of()
    total = Counts()
    people_evs = [] if return_people else None
    for r in regions:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            w = World(table, (r,), people_per_region, seed, region_map=cal.load_regions())
            for p in w.people:
                w.relational_degraded = []
                evs = relational.person_events(w, p, True)
                total.n_events += len(evs)
                py = person_year_events(evs, fields_of)
                total.add_person(py)
                if return_people:
                    people_evs.append(py)
        if progress:
            progress(r, total)
    return (total, people_evs) if return_people else total


# ---- the measures ----
def pair_measures(counts, min_support=None, basis="any", condition_occasion=False):
    """[{a, b, support, dice, lift}] over every observed pair, sorted by pair; lift is None below `min_support`. `basis` "any" counts a pair
    touched in a person-year however (one event or several); "cross" only where different events touch the two fields (LI.78), so a
    bundle named by one event kind gives no support. When `condition_occasion` is True and occasion-year counts exist, pairs of
    annual-dominant fields are conditioned on occasion person-years so shared survey years do not inflate lift."""
    ms = governed("cooccurrence.min_support") if min_support is None else min_support
    ann_dom = ({f for f in counts.field_ann if counts.field_ann[f] > counts.field_non_ann[f]}
               if (condition_occasion and counts.n_occ_py > 0) else set())
    src = counts.cross if basis == "cross" else counts.pair
    occ_src = counts.cross_occ if basis == "cross" else counts.pair_occ
    out = []
    for (a, b), n in sorted(src.items()):
        na, nb = counts.field[a], counts.field[b]
        if a in ann_dom and b in ann_dom:
            no = occ_src.get((a, b), 0)
            nao, nbo = counts.field_occ[a], counts.field_occ[b]
            lift = (no * counts.n_occ_py) / (nao * nbo) if (no >= ms and nao > 0 and nbo > 0) else None
            dice = 2 * no / (nao + nbo) if (nao + nbo) > 0 else 0.0
            out.append({"a": a, "b": b, "support": no, "dice": dice, "lift": lift, "conditioned": True, "annual_pair": True})
        else:
            out.append({"a": a, "b": b, "support": n, "dice": 2 * n / (na + nb),
                        "lift": (n * counts.n_py) / (na * nb) if n >= ms else None,
                        "conditioned": False, "annual_pair": False})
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


def _percentile(sorted_vals, q):
    if not sorted_vals:
        return None
    idx = min(len(sorted_vals) - 1, int(q * (len(sorted_vals) - 1)))
    return sorted_vals[idx]


def shuffled_null_cross(person_events_list, n_shuffles=None, seed=1, min_support=3):
    """Cross-basis null model (LI.78): reassigns intact events across (person, year) slots while keeping annual events in occasion slots and
    non-annual events in non-occasion slots, preserving per-slot event counts and within-event bundles while breaking cross-event association.
    Reports p95, p99, and max null cross-event lift across support buckets and the lowest bucket floor where p99 <= 2.0."""
    reps = governed("cooccurrence.null_shuffles") if n_shuffles is None else int(n_shuffles)
    rng = random.Random(f"cooccurrence-cross-null:{seed}")
    slots_non, evs_non = [], []
    slots_ann, evs_ann = [], []
    base_pys = []
    for py_dict in person_events_list:
        for _y, lst in py_dict.items():
            idx = len(base_pys)
            base_pys.append([])
            for ev in lst:
                t, fs = ev[0], ev[1]
                is_ann = bool(ev[2]) if len(ev) > 2 else False
                if is_ann:
                    slots_ann.append(idx)
                    evs_ann.append((t, fs, True))
                else:
                    slots_non.append(idx)
                    evs_non.append((t, fs, False))
    buckets_spec = (("3-4", 3, 4), ("5-9", 5, 9), ("10-19", 10, 19), ("20+", 20, None))
    bucket_lifts = {k: [] for k, _, _ in buckets_spec}
    for _ in range(reps):
        if evs_non:
            rng.shuffle(evs_non)
        if evs_ann:
            rng.shuffle(evs_ann)
        per_py = [[] for _ in range(len(base_pys))]
        for slot, ev in zip(slots_non, evs_non):
            per_py[slot].append(ev)
        for slot, ev in zip(slots_ann, evs_ann):
            per_py[slot].append(ev)
        c = Counts()
        for lst in per_py:
            if lst:
                c.add_person_year(set().union(*(e[1] for e in lst)), lst)
        for m in pair_measures(c, min_support=min_support, basis="cross", condition_occasion=True):
            if m["lift"] is None:
                continue
            sup = m["support"]
            for name, lo, hi in buckets_spec:
                if sup >= lo and (hi is None or sup <= hi):
                    bucket_lifts[name].append(m["lift"])
                    break
    buckets = {}
    rec = None
    for name, lo, _hi in buckets_spec:
        vals = sorted(bucket_lifts[name])
        p99 = _percentile(vals, 0.99)
        buckets[name] = {
            "count": len(vals),
            "p95": _r(_percentile(vals, 0.95)),
            "p99": _r(p99),
            "max": _r(vals[-1]) if vals else None,
        }
        if rec is None and p99 is not None and p99 <= 2.0:
            rec = lo
    return {"shuffles": reps, "min_support_tested": min_support, "buckets": buckets, "recommended_min_support": rec}


def _time_years(t):
    if isinstance(t, (int, float)):
        return float(t)
    s = str(t)
    y = int(s[:4])
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        return y + (int(s[5:7]) - 1) / 12.0 + (int(s[8:10]) - 1) / 365.25
    return float(y)


def directed_lift(person_events_list, window_years=None, min_support=None):
    """LI.79 Step 1: windowed directed temporal lift over dated person events.
    `person_events_list` holds per-person event sequences `[(time, fields)]` or `{year: [(time, fields, ...)]}`.
    For ordered pairs `(a, b)` with `a != b` where an event touching `a` precedes a distinct event touching `b` within `(0, window_years]`,
    reports `support` (active person-years of `a` followed by `b` in `(0, w]`), `directed_lift = P(b within w after a | a) / P(b in w | no a)`,
    and `asymmetry = n_ab / (n_ab + n_ba)`. Sorted by directed_lift descending."""
    w = governed("cooccurrence.directed_window_years") if window_years is None else float(window_years)
    ms = governed("cooccurrence.min_support") if min_support is None else int(min_support)
    total_py = 0
    n_a_py = Counter()
    total_b_win = Counter()
    n_ab_win = Counter()

    for person in person_events_list:
        if isinstance(person, dict):
            raw = [(ev[0], ev[1]) for lst in person.values() for ev in lst]
        else:
            raw = [(ev[0], ev[1]) for ev in person]
        evs = sorted(((_time_years(t), frozenset(fs)) for t, fs in raw if fs), key=lambda x: x[0])
        if not evs:
            continue
        by_y = defaultdict(list)
        for idx, (t, fs) in enumerate(evs):
            by_y[int(t)].append((idx, t, fs))
        n = len(evs)
        for y in sorted(by_y):
            y_evs = by_y[y]
            total_py += 1
            a_fields = set().union(*(fs for _, _, fs in y_evs))
            n_a_py.update(a_fields)
            t_ref = y_evs[0][1]
            # Fields touched anywhere in (t_ref, t_ref + w] for baseline window rate
            b_any = set()
            j = y_evs[0][0] + 1
            while j < n and evs[j][0] - t_ref <= w:
                if evs[j][0] > t_ref:
                    b_any.update(evs[j][1])
                j += 1
            total_b_win.update(b_any)
            # Per field `a` touched in year y, find earliest event time of `a` in y and scan (t_a, t_a + w]
            first_t = {}
            for _, t, fs in y_evs:
                for f in fs:
                    if f not in first_t:
                        first_t[f] = t
            start_idx = y_evs[0][0]
            seen_pairs = set()
            for a, ta in first_t.items():
                k = start_idx
                while k < n and evs[k][0] - ta <= w:
                    tk, fsk = evs[k]
                    if tk > ta:
                        for b in fsk:
                            if b != a:
                                seen_pairs.add((a, b))
                    k += 1
            n_ab_win.update(seen_pairs)

    if total_py == 0:
        return []
    out = []
    for (a, b), nab in n_ab_win.items():
        if nab < ms:
            continue
        na = n_a_py[a]
        no_a_py = total_py - na
        p_after = nab / na
        no_a_b = max(0, total_b_win[b] - nab)
        if no_a_b > 0 and no_a_py > 0:
            p_base = no_a_b / no_a_py
        else:
            p_base = max(1, n_a_py[b]) / total_py
        nba = n_ab_win.get((b, a), 0)
        asym = nab / (nab + nba)
        out.append({
            "a": a, "b": b, "support": nab, "reverse_support": nba,
            "p_after": round(p_after, 6), "p_base": round(p_base, 6),
            "directed_lift": round(p_after / p_base, 6), "asymmetry": round(asym, 6),
        })
    return sorted(out, key=lambda r: (-r["directed_lift"], -r["support"], r["a"], r["b"]))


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
    counts, people_evs = collect(
        regions, people_per_region, seed, fields_of,
        progress=(lambda r, c: print(f"  {r}: {c.n_people} people, {c.n_py} person-years, {len(c.pair)} pairs, {time.time() - t0:.0f} s", flush=True)) if verbose else None,
        return_people=True,
    )
    seconds = time.time() - t0
    life = pair_measures(counts)
    cross_uncond = pair_measures(counts, basis="cross", condition_occasion=False)
    cross_cond = pair_measures(counts, basis="cross", condition_occasion=True)
    cr = {(m["a"], m["b"]): m for m in cross_cond}
    null_cross = shuffled_null_cross(people_evs, seed=seed)
    directed = directed_lift(people_evs)
    ev = rollup_event_pairs(event_path, fields)
    comb = combine(life, ev)
    cov = coverage_summary(counts, fields)
    ms = governed("cooccurrence.min_support")
    top_cond = top_lift(cross_cond, 30)
    top_uncond = top_lift(cross_uncond, 30)
    rep = {
        "version": 1,
        "parameters": {"unit": "person-year (year of the event's valid time)", "min_support": ms, "weight_life": governed("cooccurrence.weight_life"), "weight_event": governed("cooccurrence.weight_event"),
                       "event_min_count": governed("cooccurrence.event_min_count"), "directed_window_years": governed("cooccurrence.directed_window_years"),
                       "null_shuffles": governed("cooccurrence.null_shuffles"), "people_per_region": people_per_region, "regions": list(regions),
                       "lift": "support * N / (n_a * n_b), N = person-years touching any field (occasion person-years for annual-dominant pairs); null below min_support",
                       "top_lift_basis": "cross-event support conditioned on occasion years for annual-dominant fields (LI.78); `top_lift_unconditioned` keeps raw cross-event lift; `top_lift_any` counts every touch; `top_directed` reports LI.79 windowed directed lift",
                       "dice": "2 * support / (n_a + n_b)"},
        "commit": _commit(), "seeds": [seed],
        "sample": {"people": counts.n_people, "events": counts.n_events, "person_years": counts.n_py, "occasion_person_years": counts.n_occ_py},
        "fields_covered": cov["fields_reached"], "n_fields_covered": len(cov["fields_reached"]),
        "coverage": {k: (_r(v) if isinstance(v, float) else v) for k, v in cov.items() if k not in ("fields_reached", "fields_in_pairs")},
        "field_person_years": {f: counts.field[f] for f in fields if counts.field[f] > 0},
        "pairs": [dict({"a": m["a"], "b": m["b"], "support": m["support"], "dice": _r(m["dice"]), "lift": _r(m["lift"])},
                       cross_support=cr[(m["a"], m["b"])]["support"] if (m["a"], m["b"]) in cr else 0, cross_lift=_r(cr[(m["a"], m["b"])]["lift"]) if (m["a"], m["b"]) in cr else None,
                       before_ab=counts.before[(m["a"], m["b"])], before_ba=counts.before[(m["b"], m["a"])]) for m in life],
        "top_lift": [{"a": m["a"], "b": m["b"], "support": m["support"], "dice": _r(m["dice"]), "lift": _r(m["lift"]), "annual_pair": m.get("annual_pair", False)} for m in top_cond],
        "top_lift_unconditioned": [{"a": m["a"], "b": m["b"], "support": m["support"], "dice": _r(m["dice"]), "lift": _r(m["lift"])} for m in top_uncond],
        "top_lift_any": [{"a": m["a"], "b": m["b"], "support": m["support"], "dice": _r(m["dice"]), "lift": _r(m["lift"])} for m in top_lift(life, 30)],
        "occasion_conditioning": {"annual_pairs_unconditioned_top30": sum(1 for m in top_uncond if (m["a"], m["b"]) in cr and cr[(m["a"], m["b"])].get("annual_pair")),
                                  "annual_pairs_conditioned_top30": sum(1 for m in top_cond if m.get("annual_pair"))},
        "shuffled_null_cross": null_cross,
        "top_directed": directed[:40],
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
