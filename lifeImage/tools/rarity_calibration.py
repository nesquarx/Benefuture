#!/usr/bin/env python3
"""Calibration back-test of approximated rarity (LI.139): once the pilot's `candidate_event_rarity.v2` answers exist, report how often the estimate lands within x2 of the held-out sourced value, against the
confidence claimed, and fit the confidence mapping so the claim is honest.

  python3 tools/rarity_calibration.py --batches data/batches/candidate_event_rarity.v2.pilot10.jsonl data/batches/candidate_event_rarity.v2.pilot10v1.jsonl \\
        --answers data/batches/candidate_event_rarity.v2.pilot10.answers.jsonl data/batches/candidate_event_rarity.v2.pilot10v1.answers.jsonl \\
        [--truth data/library/li139/pilot10_truth.json] [--fit] [--out data/library/li139/rarity_calibration.json]

Several batch and answer files may be given (pilot and bt30 together). `--tolerance 4` fits P(within x4) instead of x2 (LI.141b: the approximated tier's claim; write it to `rarity_calibration_x4.json`, which `rarity_approx.combine` reads for `confidence_x4`).

Prints: events answered and abstained (`no_basis`), coverage of 'within x2' (n, hits, share), the mean claimed confidence, the gap (coverage minus claim: negative overclaims), the interval coverage, the
median absolute error in factors of two, and every event (estimate, truth, ratio, hit, score, claim). With `--fit` the mapping is fitted on the same cases (`rarity_approx.fit_calibration`: pooled-adjacent-
violators over the model score, each claim the one-sided Wilson lower bound of the bin's coverage) and written to `--out` only when there are at least `rarity.approx.min_calibration_n` cases; otherwise the
mapping stays UNCALIBRATED, capped under the rarity gate, and the report says so. The mapping is applied the next time `rarity_approx.combine` runs."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import event_rarity as er  # noqa: E402
from lifeimage import rarity_approx as ra  # noqa: E402
from lifeimage.governed import governed  # noqa: E402


def _jl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def report(batches, answers, truth, fit=False, out=ra.CALIBRATION, tolerance=None):
    tasks, ans = [], []
    for b, a in zip(batches, answers):
        errs = er.check_answers(Path(b).read_text(encoding="utf-8").splitlines(), Path(a).read_text(encoding="utf-8").splitlines())
        if errs:
            raise SystemExit(f"{a}: " + "\n".join(errs))
        tasks += _jl(b)[1:]
        ans += _jl(a)
    results, summary = er.ingest(tasks, ans, calibration=ra.UNCALIBRATED)
    recs = ra.backtest_records(results, truth)
    rep = ra.coverage_report(recs)
    rep["abstained"] = summary["no_basis"]
    rep["interval_coverage"] = sum(r["in_interval"] for r in recs) / len(recs) if recs else None
    if fit:
        cal = (ra.fit_calibration([(r["score_x4"] if tolerance == 4 else r["score"], r["point"] / r["truth"]) for r in recs], tolerance=tolerance) if tolerance
               else ra.fit_calibration([(r["score"], int(0.5 <= r["point"] / r["truth"] <= 2.0)) for r in recs]))
        rep["calibration"] = {k: v for k, v in cal.items() if k != "bins"} | {"bins": len(cal["bins"])}
        if cal["calibrated"]:
            Path(out).write_text(json.dumps(cal, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            rep["calibration"]["written"] = str(out)
        else:
            rep["calibration"]["written"] = None
            rep["calibration"]["note"] = (f"{len(recs)} cases is fewer than rarity.approx.min_calibration_n {governed('rarity.approx.min_calibration_n')}: the mapping stays {ra.UNCALIBRATED['version']}, capped at "
                                          f"{governed('rarity.approx.uncalibrated_cap')}, under the rarity gate {governed('bank.gate.rarity')}")
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--batches", nargs="+", type=Path, required=True)
    ap.add_argument("--answers", nargs="+", type=Path, required=True)
    ap.add_argument("--truth", nargs="+", type=Path, default=[ra.LI139 / "pilot10_truth.json"], help="truth files (pilot10_truth.json, bt30_truth.json), merged")
    ap.add_argument("--fit", action="store_true")
    ap.add_argument("--tolerance", type=float, default=None, help="fit the claim P(within this factor) instead of x2 (no gate changes; default x2)")
    ap.add_argument("--out", type=Path, default=ra.CALIBRATION)
    a = ap.parse_args(argv)
    if len(a.batches) != len(a.answers):
        sys.exit("one answers file per batch, in the same order")
    rep = report(a.batches, a.answers, {k: v for t in a.truth for k, v in json.loads(t.read_text(encoding="utf-8")).items()}, a.fit, a.out, a.tolerance)
    rows = rep.pop("rows")
    print(json.dumps(rep, indent=1, sort_keys=True, default=str))
    for r in rows:
        print(f"{r['id']}: estimate {r['point']:.5g} truth {r['truth']:.5g} ratio {r['ratio']} {'HIT' if r['hit'] else 'miss'} score {r['score']} claim {r['claimed']}")


if __name__ == "__main__":
    main()
