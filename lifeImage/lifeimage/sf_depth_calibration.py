"""Calibration of runner-estimated depth (P.LI140.7, by the spirit of LI.139 and LI.141): the confidence of an estimated frequency or duration is computed by code from a back-test, never taken from the
runner's self-report (the rarity back-test showed runners underclaim: claims averaged 0.48 against 55% achieved; the sd1 pilot's 0.4 to 0.7 against a 0.7 gate is the same pattern).

The back-test is built from facts a source fixes, kept out of the runner's cards (a card is the same task a production event gets: statement, focus, known frequency):

  duration   Eurostat HETUS participation time (`tus_00age`, unit PTP_TIME: time spent on the activity on a diary day among those who did it; `tools/fetch_hetus.py --time`), the median of the countries'
             figures for the 2010 round, for each time-use class that is an event. Truth is the time of the participating day; its card gives the class's own known frequency (once a day), so the runner's
             duration is the length of that day's occurrence.
  frequency  the interval a class's own wording fixes EXACTLY (`sf_depth.code_depth` at the exact confidence: "every day", "every month", "from 5 to 9 books"), outside time use (an average-day diary share is no
             person's frequency). The card hides the interval (known frequency null).
  bounds     a class's stated lower bound ("at least once a week") is no truth: such cases are reported as a consistency check (the estimate must not sit far below the bound) and never enter a hit rate.
  bank       entries with sourced depth: the bank's depth came from the older estimate pipeline (basis `estimate`), so none enters; counts are reported.

A statement that itself states the figure (an interval word, a length) is excluded loudly: the runner would read it, not know it.

`evaluate` scores the main answer's figure on the back-test where the runner's own confidence is at least `source_depth.min_runner_confidence`; cases where the check variant disagrees beyond `source_depth.agree_factor`
stay in the hit rate (production drops them, so the claim is conservative) and are counted. `fit` turns the hits into a calibration (P(within x2) and P(within x4) with Wilson intervals, a constant-guess baseline, the range of truths the
claim covers). The calibration is applied by `sf_depth.enrich`: calibrated (enough cases, skill over a constant guess, the estimate inside the covered range) gives the figure tier `approximated` with confidence
P(within x4), gated by `bank.gate.depth_approx` (the LI.141 (b) gate by analogy); without it the runner's confidence is capped at `source_depth.uncalibrated_cap`, below every gate, loudly.

Gaming notes. A runner that always answers a typical figure (one hour, once a year): the constant-guess baseline is computed from the same truths, and a calibration without skill over it (P(within x2) not above the
baseline's) is void. A runner that reads the figure off the statement: leaking statements are excluded from the back-test and the production cards are not changed. A runner that is unusually cautious (no_basis)
on hard cases: abstentions are counted and reported beside coverage, and the claim covers answered cases only. A long-tail event estimated as a typical one (a lifetime-once accident as a daily activity): the claim
holds only inside the range of truths the back-test covered (with `source_depth.calibration.range_margin`), outside it the figure is held, loudly. Small n: no calibration under `source_depth.calibration.min_n`."""
from __future__ import annotations

import json
import math
import re
import statistics
from pathlib import Path

from . import sf_depth as sd
from . import source_first as sf
from .governed import governed

HETUS_TIME = sf.cr.SOURCES / "hetus_tus_00age_ptp_time.json"
TRUTH = sf.LI130 / "depth_backtest_truth.jsonl"
CALIBRATION = sf.LI130 / "depth_calibration.json"
# a statement that already says the interval or the length of the thing: a runner reading it knows nothing, so the case is not a back-test of estimation
FREQ_WORDS = re.compile(r"\b(every|each|daily|weekly|monthly|yearly|annual\w*|once|twice|per (day|week|month|year)|a (day|week|month|year)|times|often|regularly|always|usually|routine)\b", re.I)
DUR_WORDS = re.compile(r"\b\d+\s*(minutes?|mins?|hours?|hrs?|days?)\b|\b(all|whole) (day|morning|afternoon|evening|night)\b|\bhours?\b|\bminutes?\b", re.I)


def _jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


# ---- the sourced truths ----
def hetus_minutes(path=HETUS_TIME):
    """{acl00: (median minutes per participating diary day, countries)}: age total, sex total, round 2010."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))["data"]
    ids, size = d["id"], d["size"]
    dim = {k: [c for c, _ in sorted(d["dimension"][k]["category"]["index"].items(), key=lambda kv: kv[1])] for k in ids}  # by position: the index object's key order is not the cube's
    strides, acc = [], 1
    for n in reversed(size):
        strides.insert(0, acc)
        acc *= n
    out = {}
    for code in dim["acl00"]:
        vals = []
        for g in dim["geo"]:
            pos = {"freq": dim["freq"].index("A"), "unit": dim["unit"].index("PTP_TIME"), "sex": dim["sex"].index("T"), "age": dim["age"].index("TOTAL"), "acl00": dim["acl00"].index(code),
                   "geo": dim["geo"].index(g), "time": dim["time"].index("2010")}
            v = d["value"].get(str(sum(pos[k] * strides[j] for j, k in enumerate(ids))))
            if v:
                h, m = v.split(":")
                vals.append(int(h) * 60 + int(m))
        if vals:
            out[code] = (statistics.median(vals), len(vals))
    return out


def _leak(statement, field):
    return bool((FREQ_WORDS if field == "frequency" else DUR_WORDS).search(statement or ""))


def truth_rows(specs=None, statements=None, hetus=None):
    """The back-test's truth rows, in id order: {id, field, kind (exact | bound), truth, source, excluded?}. `excluded` names why a case stays out (a leaking statement, no statement); counts are reported by `counts`."""
    specs = specs if specs is not None else sf.load_specs()
    statements = statements if statements is not None else sd._statement_index()
    hetus = hetus if hetus is not None else (hetus_minutes() if HETUS_TIME.exists() else {})
    exact_c = governed("source_first.depth.exact_confidence")
    rows = []
    for s in sorted(specs, key=lambda x: x["id"]):
        ev = statements.get(s["id"])
        cd = sd.code_depth(s)
        cases = []
        code = (s.get("class_key") or {}).get("acl00")
        if s["table"].startswith("hetus") and code in hetus:
            med, n = hetus[code]
            cases.append(("duration", "exact", {"value": med, "unit": "minute"}, f"Eurostat tus_00age PTP_TIME, acl00 {code}, 2010: median of {n} countries, minutes per participating diary day"))
        elif "frequency" in cd and not s["table"].startswith("hetus"):
            f = cd["frequency"]
            exact = f["confidence"] == exact_c
            cases.append(("frequency", "exact" if exact else "bound", {"per": f["per"], "typical": f["typical"]}, f"{s['table']}: {f['basis']}"))
        if "duration" in cd:
            cases.append(("duration", "bound", {"value": cd["duration"]["value"], "unit": cd["duration"]["unit"]}, f"{s['table']}: {cd['duration_basis']}"))
        for field, kind, truth, source in cases:
            r = {"id": s["id"], "field": field, "kind": kind, "truth": truth, "source": source}
            if ev is None:
                r["excluded"] = "no statement for the event"
            elif _leak(ev["statement"], field):
                r["excluded"] = f"the statement states the {field}"
            rows.append(r)
    return rows


def write_truth(rows=None, path=None):
    path = path or TRUTH
    rows = rows if rows is not None else truth_rows()
    Path(path).write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
    return rows


def counts(rows):
    """Counts by field and kind, usable and excluded, as the report prints them."""
    out = {}
    for r in rows:
        k = f"{r['field']}.{r['kind']}"
        c = out.setdefault(k, {"usable": 0, "excluded": 0})
        c["excluded" if r.get("excluded") else "usable"] += 1
    return out


def bank_depth_sourced(bank=None):
    """(entries, with a sourced depth): bank entries whose provenance notes name a frequency or duration source; the older pipeline's depth is a stated estimate, so this is the honest count of truths the bank holds."""
    bank = bank if bank is not None else _jl(sf.BANK)
    named = re.compile(r"\b(time use|diary|minutes per|hours per|sessions? per)\b", re.I)
    got = [e["id"] for e in bank if named.search(e.get("provenance", {}).get("notes", ""))]
    return len(bank), got


def usable(rows, kind="exact"):
    return [r for r in rows if r["kind"] == kind and not r.get("excluded")]


# ---- the cards ----
def backtest_events(rows, statements=None):
    """[(event row, hide_frequency)] of the events with a usable case, once each, in id order: the card of an event with a frequency case hides the interval (known frequency null); an event with a duration case
    only keeps the production card (known frequency as its class fixes it)."""
    statements = statements if statements is not None else sd._statement_index()
    ids = sorted({r["id"] for r in rows if not r.get("excluded")})
    hide = {r["id"] for r in rows if not r.get("excluded") and r["field"] == "frequency"}
    return [(statements[i], i in hide) for i in ids]


# ---- scoring ----
_comparable = sd._comparable  # one definition of a figure's comparable unit: minutes, or occurrences per day


def _truth_value(truth, field):
    return _comparable(truth, field) if field == "frequency" else truth["value"] * sd.UNIT_MINUTES[truth["unit"]]


def _ratio(est, tru):
    return max(est, tru) / min(est, tru) if est > 0 and tru > 0 else math.inf


def wilson(k, n, z=1.96):
    """Wilson score interval (lo, hi) of k hits in n."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def evaluate(rows, answers):
    """Per case the runner's estimate (the main answer's figure) against its truth. `answers` is {event id: (main answer, check answer or None)} (`sf_depth.load_answers(role="backtest")`). Returns cases
    [{id, field, kind, truth, status, ...}] with status `scored` (a figure, runner confidence at `source_depth.min_runner_confidence`; `agreed` says whether the check variant gave the same figure within the agree
    factor), `abstained` (the main answer gave null) or `unsure` (runner confidence under the floor). Disagreeing cases stay in the hit rate: production admits only agreeing figures, so the claim computed over all
    scored cases is the conservative one (the agreed share and its own hit rate are reported beside it)."""
    floor, factor = governed("source_depth.min_runner_confidence"), governed("source_depth.agree_factor")
    out = []
    for r in rows:
        if r.get("excluded") or r["id"] not in answers:
            continue
        main, check = answers[r["id"]]
        f = main.get(r["field"]) if main and main["verdict"] == "estimated" else None
        g = check.get(r["field"]) if check and check["verdict"] == "estimated" else None
        c = {"id": r["id"], "field": r["field"], "kind": r["kind"], "truth": r["truth"]}
        if f is None:
            c["status"] = "abstained"
        elif min(f["confidence"], (g or f)["confidence"]) < floor:
            c["status"] = "unsure"
        else:
            est, tru = _comparable(f, r["field"]), _truth_value(r["truth"], r["field"])
            agreed = check is None or (g is not None and sd._agree(f, g, r["field"], factor))
            c.update(est=est, tru=tru, ratio=_ratio(est, tru) if r["kind"] == "exact" else None, status="scored", agreed=agreed)
            if r["kind"] == "bound":  # consistency only: not far below the stated lower bound
                c["consistent"] = est * factor >= tru
        out.append(c)
    return out


def fit(cases, field):
    """The calibration of one field from its scored exact cases: n, hits within x2 and x4 with Wilson intervals, the one-sided claim for x2, the constant-guess baseline (leave-one-out median of the other truths),
    the range of truths and the answered share. `calibrated` is true only with `source_depth.calibration.min_n` scored cases and P(within x2) above the baseline's (skill beyond a constant); `reason` says why not."""
    fc = [c for c in cases if c["field"] == field and c["kind"] == "exact"]
    sc = [c for c in fc if c["status"] == "scored"]
    n = len(sc)
    h2, h4 = sum(c["ratio"] <= 2 for c in sc), sum(c["ratio"] <= 4 for c in sc)
    zr, zc = governed("source_depth.calibration.report_z"), governed("source_depth.calibration.wilson_z")
    base2 = base4 = 0
    for i, c in enumerate(sc):
        others = [x["tru"] for j, x in enumerate(sc) if j != i]
        if others:
            guess = math.exp(statistics.median(math.log(t) for t in others))
            base2 += _ratio(guess, c["tru"]) <= 2
            base4 += _ratio(guess, c["tru"]) <= 4
    out = {"field": field, "cases": len(fc), "n": n, "answered": n / len(fc) if fc else 0.0, "abstained": sum(c["status"] == "abstained" for c in fc),
           "disagreed": sum(c["status"] == "scored" and not c["agreed"] for c in fc), "unsure": sum(c["status"] == "unsure" for c in fc),
           "agreed_n": sum(c["agreed"] for c in sc), "agreed_hits_x4": sum(c["agreed"] and c["ratio"] <= 4 for c in sc),
           "hits_x2": h2, "hits_x4": h4, "p_x2": h2 / n if n else None, "p_x4": h4 / n if n else None,
           "wilson_x2": [round(v, 4) for v in wilson(h2, n, zr)], "wilson_x4": [round(v, 4) for v in wilson(h4, n, zr)],
           "claim_x2": round(wilson(h2, n, zc)[0], 4) if n else None,
           "baseline_x2": base2 / n if n else None, "baseline_x4": base4 / n if n else None,
           "truth_min": min((c["tru"] for c in sc), default=None), "truth_max": max((c["tru"] for c in sc), default=None),
           "bounds_consistent": [sum(1 for c in cases if c["field"] == field and c["kind"] == "bound" and c["status"] == "scored" and c.get("consistent")),
                                 sum(1 for c in cases if c["field"] == field and c["kind"] == "bound" and c["status"] == "scored")]}
    mn = governed("source_depth.calibration.min_n")
    if n < mn:
        out.update(calibrated=False, reason=f"{n} scored cases, under source_depth.calibration.min_n {mn}")
    elif not out["p_x2"] > out["baseline_x2"]:
        out.update(calibrated=False, reason=f"no skill over a constant guess: P(within x2) {out['p_x2']:.2f} is not above the baseline's {out['baseline_x2']:.2f}")
    else:
        out.update(calibrated=True, reason="")
    return out


def calibration_id(rows):
    from .canonical import content_hash
    return content_hash([[r["id"], r["field"], r["kind"], r["truth"], bool(r.get("excluded"))] for r in rows])[:12]


def write_calibration(fits, rows, path=None):
    path = path or CALIBRATION
    doc = {"id": calibration_id(rows), "fields": {f["field"]: f for f in fits}}
    Path(path).write_text(json.dumps(doc, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    return doc


def load_calibration(path=None):
    p = Path(path or CALIBRATION)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def calibrated_claim(cal, field, est_value):
    """(claim, reason): the tier-`approximated` claim for an estimate of `field` (in its comparable unit): `{confidence (P within x4), confidence_x2, n, calibration}` when the field is calibrated and the estimate lies
    inside the range of truths the back-test covered (widened by `source_depth.calibration.range_margin`), else (None, why not)."""
    f = (cal or {}).get("fields", {}).get(field)
    if not f:
        return None, f"no calibration for {field}"
    if not f.get("calibrated"):
        return None, f"{field} calibration void: {f['reason']}"
    m = governed("source_depth.calibration.range_margin")
    if not f["truth_min"] / m <= est_value <= f["truth_max"] * m:
        return None, f"the {field} estimate lies outside the range the back-test covered ({f['truth_min']:.3g} to {f['truth_max']:.3g}, margin x{m:g})"
    return {"confidence": round(f["p_x4"], 4), "confidence_x2": f["claim_x2"], "n": f["n"], "calibration": cal["id"]}, ""
