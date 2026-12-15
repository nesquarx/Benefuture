#!/usr/bin/env python3
"""Build, check and ingest the `candidate_event_rarity.v2` batches (LI.139: rarity approximated from sourced anchors).

  --build-pilot                the calibration pilot: about 10 held-out sourced events (each with its own anchor and its table cell removed from the pool), both variants:
                               `candidate_event_rarity.v2.pilot10.jsonl` and `...pilot10v1.jsonl`; the truth goes to data/library/li139/pilot10_truth.json (never in a batch)
  --build-backtest N           N (30) more held-out bank events beyond the pilot, two parts per variant (`bt30.partN`, `bt30v1.partN`), unanswered, truth in data/library/li139/bt30_truth.json
  --build-cand7                the unsourced stage-7 candidate events (eligible, not sourced by code) in parts of about 25, both variants (`cand7.partN`, `cand7v1.partN`), written HELD: the pilot is this kind's
                               first stage (LI.97) and is reviewed before they are dispatched
  --check BATCH ANSWERS        validate answers (prints ok or one error per line)
  --ingest BATCH... --answers ANSWERS...   combine answers of both variants into approximations (data/library/li139/ output with --write), notes lines included
  --release                    mark the cand7 batches released after the pilot review

The batches are gitignored: `git add -f`. A runner never writes a rate, url or statistic; code computes the share (`lifeimage/rarity_approx.py`)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import candidate_rarity as cr  # noqa: E402
from lifeimage import event_rarity as er  # noqa: E402
from lifeimage import rarity_approx as ra  # noqa: E402
from lifeimage.governed import governed  # noqa: E402

BANK = ROOT / "data/library/event_types_v4_events.jsonl"
QUEUE = ROOT / "data/library/li130/promoted_event_queue.jsonl"
OUT = ROOT / "data/batches"
MANIFEST = OUT / "candidate_rarity_v2.manifest.json"
TRUTH = ra.LI139 / "pilot10_truth.json"
PART = 25


def _jsonl(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def parts_of(rows, size=PART):
    n = -(-len(rows) // size)
    q, r = divmod(len(rows), n) if n else (0, 0)
    out, i = [], 0
    for k in range(n):
        m = q + (1 if k < r else 0)
        out.append(rows[i:i + m])
        i += m
    return out


def _write(name, items, variant, out):
    p = out / name
    p.write_text("\n".join(er.build_batch(items, variant=variant)) + "\n", encoding="utf-8")
    return p.name


def _manifest(out):
    return json.loads((out / MANIFEST.name).read_text(encoding="utf-8")) if (out / MANIFEST.name).exists() else {}


def _save(man, out):
    (out / MANIFEST.name).write_text(json.dumps(man, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def build_pilot(n=10, out=OUT, truth_path=TRUTH):
    items, truth = ra.pilot_items(n)
    out.mkdir(parents=True, exist_ok=True)
    names = [_write("candidate_event_rarity.v2.pilot10.jsonl", items, 0, out), _write("candidate_event_rarity.v2.pilot10v1.jsonl", items, 1, out)]
    Path(truth_path).write_text(json.dumps(truth, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    man = _manifest(out)
    man["pilot"] = {"n": len(items), "events": sorted(truth), "batches": names, "held": False, "truth": str(Path(truth_path).relative_to(ROOT)),
                    "note": "calibration back-test: each event's own anchor and table cell removed from its anchors; first stage of the v2 kind (LI.97)"}
    _save(man, out)
    return man["pilot"]


def build_backtest(n=30, out=OUT, truth_path=ra.LI139 / "bt30_truth.json"):
    """The back-test: `n` more held-out bank events, in two parts of about n/2 events per variant (`bt30.partN`, `bt30v1.partN`), unanswered; truth in `data/library/li139/bt30_truth.json`."""
    items, truth = ra.backtest_items(n)
    out.mkdir(parents=True, exist_ok=True)
    names = []
    for v in (0, 1):
        for i, part in enumerate(parts_of(items, -(-len(items) // 2))):
            names.append(_write(f"candidate_event_rarity.v2.bt30{'v1' if v else ''}.part{i}.jsonl", part, v, out))
    Path(truth_path).write_text(json.dumps(truth, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    man = _manifest(out)
    man["bt30"] = {"n": len(items), "events": sorted(truth), "batches": names, "held": False, "truth": str(Path(truth_path).relative_to(ROOT)),
                   "note": "calibration back-test beyond the pilot: bank events not in the pilot, one per source, each with its own anchor and source's anchors removed; fit with tools/rarity_calibration.py over pilot and bt30 together"}
    _save(man, out)
    return man["bt30"]


def cand7_items(queue=QUEUE, bank=BANK, sourced=cr.SOURCED):
    """The eligible candidate events without a sourced rate (the sourced rows are those `candidate_rarity.stage7_ready`), each with its nearest anchors."""
    rows = er.eligible_rows(_jsonl(queue), _jsonl(bank))
    done = {r["id"] for r in _jsonl(sourced) if cr.stage7_ready(r)} if Path(sourced).exists() else set()
    pool = ra.build_pool()
    items = []
    for r in rows:
        if r["id"] in done:
            continue
        prop = r.get("domain_proposal") or {}
        doms = sorted(({prop["id"]} if prop.get("id") else set()) | set(prop.get("upstream") or {}))
        near = ra.nearest(r["statement"], doms, pool, k=governed("rarity.approx.anchors_max") - 2)
        items.append({"id": r["id"], "statement": r["statement"], "domains": doms, "anchors": [ra.runner_view(a) for a in near]})
    return items


def build_cand7(out=OUT):
    items = cand7_items()
    out.mkdir(parents=True, exist_ok=True)
    names = []
    for v in (0, 1):
        for i, part in enumerate(parts_of(items)):
            names.append(_write(f"candidate_event_rarity.v2.cand7{'v1' if v else ''}.part{i}.jsonl", part, v, out))
    man = _manifest(out)
    man["cand7"] = {"n": len(items), "events": [it["id"] for it in items], "batches": names, "held": True,
                    "hold_reason": "the pilot (pilot10, pilot10v1) is this kind's first stage (LI.97): review its answers and the calibration report before dispatching these"}
    _save(man, out)
    return man["cand7"]


def release(out=OUT):
    man = _manifest(out)
    man["cand7"]["held"] = False
    man["cand7"].pop("hold_reason", None)
    _save(man, out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build-pilot", action="store_true")
    ap.add_argument("--build-cand7", action="store_true")
    ap.add_argument("--build-backtest", type=int, metavar="N", help="N more held-out bank events (30), two parts per variant")
    ap.add_argument("--release", action="store_true")
    ap.add_argument("--check", nargs=2, type=Path, metavar=("BATCH", "ANSWERS"))
    ap.add_argument("--ingest", nargs="+", type=Path, metavar="BATCH")
    ap.add_argument("--answers", nargs="+", type=Path)
    ap.add_argument("--write", type=Path, default=None, help="with --ingest: write the approximations (jsonl) here")
    a = ap.parse_args(argv)
    if a.check:
        errs = er.check_answers(a.check[0].read_text(encoding="utf-8").splitlines(), a.check[1].read_text(encoding="utf-8").splitlines())
        print("\n".join(errs) or "ok")
        raise SystemExit(1 if errs else 0)
    if a.ingest:
        if not a.answers or len(a.answers) != len(a.ingest):
            sys.exit("--ingest BATCH... needs --answers ANSWERS..., one per batch, in the same order")
        tasks, answers = [], []
        for b, an in zip(a.ingest, a.answers):
            errs = er.check_answers(b.read_text(encoding="utf-8").splitlines(), an.read_text(encoding="utf-8").splitlines())
            if errs:
                sys.exit(f"{an}: " + "\n".join(errs))
            tasks += _jsonl(b)[1:]
            answers += _jsonl(an)
        results, summary = er.ingest(tasks, answers)
        if a.write:
            a.write.write_text("".join(json.dumps(dict(r, note=ra.notes_line(r)), ensure_ascii=False, sort_keys=True) + "\n" for r in results), encoding="utf-8")
        print(json.dumps(summary))
        return
    if a.build_pilot:
        print(json.dumps(build_pilot(), indent=1))
    if a.build_backtest:
        print(json.dumps({k: v for k, v in build_backtest(a.build_backtest).items() if k != "events"}, indent=1))
    if a.build_cand7:
        print(json.dumps({k: v for k, v in build_cand7().items() if k != "events"}, indent=1))
    if a.release:
        release()
    if not (a.build_pilot or a.build_cand7 or a.release or a.build_backtest):
        ap.print_help()


if __name__ == "__main__":
    main()
