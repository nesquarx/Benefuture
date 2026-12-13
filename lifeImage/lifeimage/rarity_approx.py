"""LI.139: rarity approximated from sourced anchors, for events no table covers (amends LI.137).

A rarity is never a recalled number. The anchors are every sourced rate the project holds (bank entries with provenance, the computed candidate rates, the registry classes among them): each has an id, a
plain label, its whole-population `share_pure`, its population and its provenance. A runner (`event_rarity.py`, `prompts/candidate_event_rarity.v2.md`) is shown id, label and share only, picks one to three
anchors and states how the event relates to each (`subset`, `sibling`, `superset`), a multiplicative factor with a low and high band and a one-line reason, or answers `no_basis`. This module turns those
answers into the number: the point estimate is the geometric mean over anchors (and then over variants) of anchor share x factor; the interval comes from the stated bands and from the spread between anchors
and variants; the claim confidence P(true share within x2) (LI.124) comes from a log-normal error model (relation, band, spread, anchor independence) and is then mapped through a calibration fitted on
held-out sourced rates. Until a calibration exists the mapping is `UNCALIBRATED` and capped under the rarity gate, so no uncalibrated approximation can enter the bank.

The derivation is written for humans in one line (`notes_line`, the entry's existing notes field): anchors (id, label, share), relation, factor and band, each runner's reason, the combination, the interval and the
calibration version. `recompute_share` reads the share back from that line alone. The full answer records stay in the batch answers and the ingest outputs. The bank row gets only `rarity_tier`.

Gaming notes: the exploits are a number the runner supplies (guard: answers carry only anchor ids, relations, factors and a digit-free reason; the share is recomputed here), an anchor chosen for its share (guard: the
variant shows the anchors in another order, both variants must pick, the spread between them widens the interval and lowers the confidence), an approximation outranking a source (guard: `resolve`), an
overconfident claim (guard: the mapping is calibrated against held-out sourced rates and reported by `coverage_report`; its claim is the conservative lower bound of the observed coverage), and anchoring on an
earlier approximation (guard: only sourced rows are anchors)."""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

from .governed import governed
from .validate import ValidationError

ROOT = Path(__file__).resolve().parent.parent
BANK = ROOT / "data" / "library" / "event_types_v4_events.jsonl"
SOURCED = ROOT / "data" / "library" / "li130" / "candidate_rarity_sourced.jsonl"
LI139 = ROOT / "data" / "library" / "li139"
CALIBRATION = LI139 / "rarity_calibration.json"
CALIBRATION_X4 = LI139 / "rarity_calibration_x4.json"  # LI.141(b): the approximated tier's claim, P(within x4)
RELATIONS = ("subset", "sibling", "superset")
TIERS = ("sourced", "approximated")
UNCALIBRATED = {"version": "v0-uncalibrated", "calibrated": False, "n": 0, "bins": []}


def _bad(msg):
    raise ValidationError(f"rarity_approx: {msg}")


def _g(x):
    return float(f"{x:.6g}")


def _jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


# ---- anchors ----------------------------------------------------------------------------------------------------
def anchor_id(origin, ref):
    return "an." + hashlib.sha1(f"{origin}:{ref}".encode()).hexdigest()[:8]


def build_pool(bank_path=BANK, sourced_path=SOURCED):
    """Every sourced rate as an anchor, sorted by id: {id, label, share_pure, population, provenance, domains, source_name, origin}. Bank entries (registry classes among them) with an approximated tier are
    never anchors; candidate rows count only when their rate is computed with its provenance (`candidate_rarity.stage7_ready`)."""
    from . import candidate_rarity as cr
    out = {}
    for e in _jl(bank_path):
        pv, src = e["prevalence"], e["prevalence"]["source"]
        if e.get("rarity_tier", "sourced") != "sourced" or src["kind"] == "approximation":
            continue
        a = {"id": anchor_id("bank", e["bank_id"]), "label": " ".join(e["statement"].split()), "share_pure": e["rarity"]["share_pure"],
             "population": f"{pv['cohort']}; {src.get('region') or 'unstated region'}; {pv['basis'][:120]}",
             "provenance": {"source": src, "basis": pv["basis"], "confidence": pv["confidence"], "ref": e["id"]},
             "domains": sorted({d["id"] for d in e["domains"]}), "source_name": src["name"], "origin": "bank"}
        out[a["id"]] = a
    if Path(sourced_path).exists():
        for r in _jl(sourced_path):
            if not cr.stage7_ready(r):
                continue
            pv, rn = r["rarity_notes"]["prevalence"], r["rarity_notes"]
            prop = r.get("domain_proposal") or {}
            a = {"id": anchor_id("candidate", r["id"]), "label": " ".join(r["statement"].split()), "share_pure": pv["share_pure"],
                 "population": f"{pv['cohort']}; {pv['denominator']['population']}",
                 "provenance": {"source": pv["source"], "basis": pv["basis"], "confidence": pv["confidence"], "locator": rn["locator"], "retrieved_on": rn["retrieved_on"], "ref": r["id"]},
                 "domains": sorted(({prop["id"]} if prop.get("id") else set()) | set(prop.get("upstream") or {})), "source_name": pv["source"]["name"], "origin": "candidate"}
            out[a["id"]] = a
    return [out[k] for k in sorted(out)]


def runner_view(a):
    """What a runner sees of an anchor: id, label and share, never its population or provenance."""
    return {"id": a["id"], "label": a["label"], "share": a["share_pure"]}


def held_out_pool(pool, target):
    """The pool without the target's own anchor and anything sharing its table cell (the same source name, or the same share): the back-test never lets an anchor leak the answer."""
    return [a for a in pool if a["id"] != target["id"] and a["source_name"] != target["source_name"] and a["share_pure"] != target["share_pure"]]


_STOP = frozenset("the and for with from that this his her their she they him them was were has had have into onto over after before about for out off per each some one two its a an of to in on at by is as".split())


def _tokens(text):
    out = set()
    for w in re.findall(r"[a-z]+", text.lower()):
        if len(w) < 3 or w in _STOP:
            continue
        for suf in ("ing", "ed", "es", "s"):
            if w.endswith(suf) and len(w) - len(suf) >= 3:
                w = w[:-len(suf)]
                break
        out.add(w)
    return out


def nearest(statement, domains, pool, k=None, exclude=()):
    """The k nearest anchors, chosen by code: domain overlap (Jaccard of domain ids) first, then text similarity (Jaccard of content words), then id; deterministic."""
    k = governed("rarity.approx.anchors_max") - 2 if k is None else k
    dom, tok = set(domains), _tokens(statement)
    skip = set(exclude)
    scored = []
    for a in pool:
        if a["id"] in skip:
            continue
        ad = set(a["domains"])
        ov = len(dom & ad) / len(dom | ad) if dom | ad else 0.0
        at = _tokens(a["label"])
        tx = len(tok & at) / len(tok | at) if tok | at else 0.0
        scored.append((-round(ov, 6), -round(tx, 6), a["id"], a))
    scored.sort(key=lambda s: s[:3])
    return [s[3] for s in scored[:k]]


# ---- answers to a share -----------------------------------------------------------------------------------------
def _geomean(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs))


def _sd(xs):
    if len(xs) < 2:
        return None
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def load_calibration(path=CALIBRATION):
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else dict(UNCALIBRATED)


def apply_calibration(score, cal):
    """The claim confidence for a model score: uncalibrated, the score capped at `rarity.approx.uncalibrated_cap`; calibrated, the conservative observed coverage of the score's bin (never above `rarity.approx.max_confidence`)."""
    if not cal.get("calibrated"):
        return round(min(score, governed("rarity.approx.uncalibrated_cap")), 4)
    bins = sorted(cal["bins"], key=lambda b: b["score_lo"])
    val = bins[0]["claim"]
    for b in bins:
        if score >= b["score_lo"]:
            val = b["claim"]
    if score < bins[0]["score_lo"]:
        val = min(val, governed("rarity.approx.uncalibrated_cap"))  # below every fitted case: no evidence, so no claim beyond the cap
    return round(min(val, governed("rarity.approx.max_confidence")), 4)


def _wilson_lower(hits, n, z):
    if n == 0:
        return 0.0
    p = hits / n
    d = 1 + z * z / n
    return max(0.0, (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / d)


def wilson_interval(hits, n, z=None):
    """Two-sided Wilson interval (lower, upper) of a coverage hits/n at `rarity.approx.report_z`."""
    z = governed("rarity.approx.report_z") if z is None else z
    if n == 0:
        return 0.0, 1.0
    p, d = hits / n, 1 + z * z / n
    c, h = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - h) / d), min(1.0, (c + h) / d)


def within(ratio, tolerance=2.0):
    """True when estimate / truth is within a factor of `tolerance` either way."""
    return 1 / tolerance <= ratio <= tolerance


def fit_calibration(pairs, tolerance=None):
    """Calibration from held-out cases. By default `pairs` are [(model score, hit within x2 as 0/1)] and the claim is P(within x2). With `tolerance` (a factor, e.g. 4) `pairs` are [(model score, estimate / truth)]
    and the claim is P(within that factor), so a tier-specific claim can be computed if governance rules for one; no gate changes (the calibration records its `tolerance`, and only a claim at x2 is read against `bank.gate.rarity`).
    Pool-adjacent-violators (observed coverage rises with the score), each block's claim the one-sided Wilson lower bound of its
    coverage, made non-decreasing in the score. Fewer than `rarity.approx.min_calibration_n` cases leaves the mapping uncalibrated."""
    tol = 2 if tolerance is None else tolerance
    if tolerance is not None:
        pairs = [(sc, int(within(r, tolerance))) for sc, r in pairs]
    n = len(pairs)
    if n < governed("rarity.approx.min_calibration_n"):
        return dict(UNCALIBRATED, tolerance=tol, note=f"{n} held-out cases, fewer than rarity.approx.min_calibration_n")
    by_score = {}
    for s, h in pairs:
        n_h = by_score.setdefault(s, [0, 0])
        n_h[0] += 1
        n_h[1] += h
    blocks = [[s, c, h, s] for s, (c, h) in sorted(by_score.items())]  # [score_lo, n, hits, score_hi], equal scores pooled
    i = 0
    while i < len(blocks) - 1:
        a, b = blocks[i], blocks[i + 1]
        if a[2] / a[1] > b[2] / b[1]:
            blocks[i:i + 2] = [[a[0], a[1] + b[1], a[2] + b[2], b[3]]]
            i = max(i - 1, 0)
        else:
            i += 1
    min_n = governed("rarity.approx.min_bin_n")  # a thin top bin would otherwise drag every lower claim down through the monotone step (n=1 hit gives a Wilson lower bound of 0.38)
    j = len(blocks) - 1
    while j > 0:
        if blocks[j][1] < min_n:
            a, b = blocks[j - 1], blocks[j]
            blocks[j - 1:j + 1] = [[a[0], a[1] + b[1], a[2] + b[2], b[3]]]
        j -= 1
    z = governed("rarity.approx.wilson_z")
    bins = [{"score_lo": b[0], "score_hi": b[3], "n": b[1], "hits": b[2], "coverage": round(b[2] / b[1], 4), "claim": round(_wilson_lower(b[2], b[1], z), 4)} for b in blocks]
    for j in range(len(bins) - 2, -1, -1):
        bins[j]["claim"] = min(bins[j]["claim"], bins[j + 1]["claim"])
    return {"version": f"v1-n{n}", "calibrated": True, "n": n, "bins": bins, "wilson_z": z, "tolerance": tol}


def combine(tasks, answers, calibration=None, calibration_x4=None):
    """The approximation of one event from its validated answers (one per variant, `tasks` aligned): {event_id, share_pure, interval, model_score, confidence, calibration, picks, variants} or None when
    fewer than `rarity.approx.min_variants` variants picked anchors (a `no_basis` leaves the event unsourced)."""
    cal = load_calibration() if calibration is None else calibration
    cal4 = load_calibration(CALIBRATION_X4) if calibration_x4 is None else calibration_x4
    by_v, event = [], None
    for t, a in zip(tasks, answers):
        event = event or t["input"]["event_id"]
        if t["input"]["event_id"] != event:
            _bad("answers of different events")
        if a["verdict"] != "approximated":
            continue
        shares = {x["id"]: (x["share"], x["label"]) for x in t["input"]["anchors"]}
        by_v.append([dict(p, variant=t["variant"], share=shares[p["anchor"]][0], label=shares[p["anchor"]][1]) for p in a["picks"]])
    if len(by_v) < governed("rarity.approx.min_variants"):
        return None
    zb, sig = governed("rarity.approx.band_z"), {r: governed(f"rarity.approx.sigma.{r}") for r in RELATIONS}
    vals, lo_v, hi_v, var_est, var_pick = [], [], [], [], []
    for picks in by_v:
        v = [p["share"] * p["factor"] for p in picks]
        vals += [math.log(x) for x in v]
        var_est.append(_geomean(v))
        lo_v.append(_geomean([p["share"] * p["low"] for p in picks]))
        hi_v.append(_geomean([p["share"] * p["high"] for p in picks]))
        var_pick += [sig[p["relation"]] ** 2 + (math.log(p["high"] / p["low"]) / (2 * zb)) ** 2 for p in picks]
    point = _g(_geomean(var_est))
    if not 0 < point <= 1:
        _bad(f"the approximated share {point} is not in (0, 1]")
    spread = _sd(vals)
    spread = governed("rarity.approx.single_spread") if spread is None else spread
    half = max(math.log(point / min(lo_v)), math.log(max(hi_v) / point), governed("rarity.approx.interval_z") * spread)
    n_anchors = len({p["anchor"] for picks in by_v for p in picks})
    n_eff = 1 + governed("rarity.approx.anchor_independence") * (n_anchors - 1)
    sigma = math.sqrt(sum(var_pick) / len(var_pick) / n_eff + spread ** 2)
    score = round(math.erf(math.log(2) / (sigma * math.sqrt(2))), 4)
    score4 = round(math.erf(math.log(governed("rarity.approx.tolerance")) / (sigma * math.sqrt(2))), 4)
    return {"event_id": event, "method": "similarity", "model_score_x4": score4, "confidence_x4": apply_calibration(score4, cal4), "calibration_x4": cal4["version"], "share_pure": point, "interval": [_g(point * math.exp(-half)), _g(min(1.0, point * math.exp(half)))], "model_score": score, "sigma": round(sigma, 4),
            "confidence": apply_calibration(score, cal), "calibration": cal["version"], "variants": len(by_v),
            "picks": [{k: _g(p[k]) if k in ("share", "factor", "low", "high") else p[k] for k in ("variant", "anchor", "label", "share", "relation", "factor", "low", "high", "reason")} for picks in by_v for p in picks]}


# ---- the notes line -----------------------------------------------------------------------------------------------
_SEG = re.compile(r"\{(an\.\w+) \| (.*?) \| share ([0-9.eE+-]+) \| (subset|sibling|superset) \| x([0-9.eE+-]+) \[([0-9.eE+-]+)-([0-9.eE+-]+)\] \| v(\d+) \| (.*?)\}")


def _clean(text):
    return " ".join(re.sub(r"[|{}]", " ", text).split())


def notes_line(r):
    """The derivation in one human-readable line, for the entry's notes: share, anchors (id, label, share) with relation, factor and band and each runner's reason, the combination, the interval and the
    calibration version. `recompute_share` reads the share back from it."""
    segs = " ; ".join(f"{{{p['anchor']} | {_clean(p['label'])} | share {p['share']:.8g} | {p['relation']} | x{p['factor']:g} [{p['low']:g}-{p['high']:g}] | v{p['variant']} | {_clean(p['reason'])}}}" for p in r["picks"])
    return (f"Approximated rarity (LI.139), not sourced: share {r['share_pure']:.6g} = geometric mean over {r['variants']} variants of the geometric mean over anchors of anchor share x factor; anchors: {segs}; "
            f"interval {r['interval'][0]:.3g}-{r['interval'][1]:.3g}; P(within x2) {r['confidence']:.2f} from model score {r['model_score']:.2f} (calibration {r['calibration']})"
            + (f"; P(within x4) {r['confidence_x4']:.2f} from model score {r['model_score_x4']:.2f} (calibration {r['calibration_x4']})" if "confidence_x4" in r else ""))


def recompute_share(line):
    """The share the notes line derives from its own anchors, factors and variants (geometric mean per variant, then over variants)."""
    segs = _SEG.findall(line)
    if not segs:
        _bad("the notes line carries no anchor segments")
    by_v = {}
    for _, _, share, _, factor, _, _, v, _ in segs:
        by_v.setdefault(int(v), []).append(float(share) * float(factor))
    return _geomean([_geomean(x) for x in by_v.values()])


def line_anchor_ids(line):
    return sorted({s[0] for s in _SEG.findall(line)})


# ---- precedence and the prevalence block ------------------------------------------------------------------------
def resolve(a, b):
    """Of two rarity rows for one event, the one that stands: a sourced row always overrides an approximated one (whenever either arrives); within a tier the higher confidence stands."""
    if a is None or b is None:
        return a if b is None else b
    ta, tb = a.get("rarity_tier", "sourced"), b.get("rarity_tier", "sourced")
    if ta != tb:
        return a if ta == "sourced" else b
    rank = {"derivation": 0, "similarity": 1}  # LI.142: direct source > derivation > similarity estimate
    ma, mb = rank.get(a.get("method", "similarity"), 1), rank.get(b.get("method", "similarity"), 1)
    if ma != mb:
        return a if ma < mb else b
    return a if (a.get("confidence") or 0) >= (b.get("confidence") or 0) else b


def to_prevalence(r):
    """The library v3 prevalence block of an approximation (source kind `approximation`, naming nothing), with its whole-population denominator (anchors are whole-population shares)."""
    return {"share_engaged": r["share_pure"], "share_pure": r["share_pure"], "cohort": "all", "confidence": r.get("confidence_x4", r["confidence"]),
            "basis": f"approximated from {len({p['anchor'] for p in r['picks']})} sourced anchors (LI.139; confidence is P(within x4), LI.141); interval {r['interval'][0]:.3g}-{r['interval'][1]:.3g}; derivation in the notes",
            "source": {"kind": "approximation", "name": None, "url": None, "year": None, "region": "whole known population (the anchors' own regions are in the notes)"},
            "denominator": {"population": "whole known population (the anchors are whole-population shares)", "share_of_population": 1.0, "source": "sourced anchors, LI.139"}}


# ---- the back-test ----------------------------------------------------------------------------------------------
def pilot_items(n=10, n_candidates=3):
    """(items, truth): `n` held-out sourced events for the calibration pilot. Each item is the runner task's content (id, statement, domains and the nearest anchors from the pool minus the event's own anchor and its
    table cell); `truth` {event id: {anchor, share, source}} stays out of every batch. Chosen by code: the sourced candidates and the bank entries spread over the share range, one per source name."""
    pool = build_pool()
    picked, seen = [], set()
    for origin, take in (("candidate", n_candidates), ("bank", n - n_candidates)):
        cand = sorted((a for a in pool if a["origin"] == origin), key=lambda a: (a["share_pure"], a["id"]))
        step = len(cand) / take
        for i in range(take):
            j = int(i * step + step / 2)
            while cand[j % len(cand)]["source_name"] in seen:
                j += 1
            a = cand[j % len(cand)]
            seen.add(a["source_name"])
            picked.append(a)
    items, truth = [], {}
    for a in picked:
        rest = held_out_pool(pool, a)
        near = nearest(a["label"], a["domains"], rest, k=governed("rarity.approx.anchors_max") - 2)
        eid = a["provenance"]["ref"]
        items.append({"id": eid, "statement": a["label"], "domains": a["domains"], "anchors": [runner_view(x) for x in near]})
        truth[eid] = {"anchor": a["id"], "share": a["share_pure"], "source": a["source_name"]}
    return items, truth


def backtest_items(n=30):
    """(items, truth): `n` more held-out bank events for the calibration back-test (LI.139), not the pilot's: one per source name where possible and spread over the share range (the bank anchors by share, a
    quantile midpoint each, the nearest unused source taken). Each item is as in `pilot_items` (the nearest anchors from the pool minus the event's own anchor and every anchor of its source); truth stays out of every batch."""
    pool = build_pool()
    used = pilot_items(10)[1]
    skip_anchor = {t["anchor"] for t in used.values()}
    skip_src = {t["source"] for t in used.values()}
    cand = sorted((a for a in pool if a["origin"] == "bank" and a["id"] not in skip_anchor and a["source_name"] not in skip_src), key=lambda a: (a["share_pure"], a["id"]))
    step = len(cand) / n
    picked, seen = [], set()
    for i in range(n):
        j = int(i * step + step / 2)
        order = sorted(range(len(cand)), key=lambda c: (abs(c - j), c))
        a = next((cand[c] for c in order if cand[c]["source_name"] not in seen), None) or next(cand[c] for c in order if cand[c]["id"] not in {x["id"] for x in picked})
        picked.append(a)
        seen.add(a["source_name"])
    items, truth = [], {}
    for a in picked:
        near = nearest(a["label"], a["domains"], held_out_pool(pool, a), k=governed("rarity.approx.anchors_max") - 2)
        eid = a["provenance"]["ref"]
        items.append({"id": eid, "statement": a["label"], "domains": a["domains"], "anchors": [runner_view(x) for x in near]})
        truth[eid] = {"anchor": a["id"], "share": a["share_pure"], "source": a["source_name"]}
    return items, truth


def coverage_report(records):
    """Coverage of 'within x2' against the claimed confidence: records {id, point, truth, score, claimed}. `gap` is observed coverage minus mean claim (negative: overclaiming). Also the signed median log2 error
    (bias: negative means the estimates run low), the median absolute one, and the coverage at x2, x3 and x4 each with its Wilson interval (`rarity.approx.report_z`)."""
    rows = []
    for r in records:
        ratio = r["point"] / r["truth"]
        rows.append(dict(r, ratio=round(ratio, 4), hit=within(ratio, 2.0)))
    n = len(rows)
    hits = sum(r["hit"] for r in rows)
    mean_claimed = sum(r["claimed"] for r in rows) / n if n else None
    logs = sorted(math.log2(r["ratio"]) for r in rows)
    cov = {}
    for t in (2, 3, 4):
        h = sum(within(r["ratio"], t) for r in rows)
        lo, hi = wilson_interval(h, n)
        cov[str(t)] = {"hits": h, "n": n, "coverage": h / n if n else None, "lower": lo, "upper": hi}
    return {"n": n, "within_x2": hits, "coverage": hits / n if n else None, "mean_claimed": mean_claimed, "gap": (hits / n - mean_claimed) if n else None,
            "median_abs_log2_error": sorted(abs(x) for x in logs)[n // 2] if n else None, "median_signed_log2_error": (logs[n // 2] if n % 2 else (logs[n // 2 - 1] + logs[n // 2]) / 2) if n else None,
            "coverage_by_tolerance": cov, "rows": rows}


def backtest_records(results, truth, calibration=None):
    """Records for `coverage_report` from `combine` results and the held-out truth {event id: {share, ...}}. `claimed` is the confidence the results carry; `score` the model score the mapping is fitted on."""
    return [{"id": r["event_id"], "point": r["share_pure"], "truth": truth[r["event_id"]]["share"], "score": r["model_score"], "score_x4": r.get("model_score_x4", r["model_score"]), "claimed": r["confidence"], "interval": r["interval"],
             "in_interval": r["interval"][0] <= truth[r["event_id"]]["share"] <= r["interval"][1]} for r in results if r["event_id"] in truth]
