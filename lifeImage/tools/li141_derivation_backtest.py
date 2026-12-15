#!/usr/bin/env python3
"""LI.142 derivation back-test batch (no runner is run here; LI.97: 30 tasks, 15 per part, and a check variant of each part).

An event qualifies when its rate is sourced directly (a registry rate card, which is the held-out truth) AND the figures on its derivation card could compose without it: the card is built with the event's own source
held out (`rarity_cards.derivation_cards`), and `li141_pilots._composable` judges its structure, two kinds:
  cross_table_composition          a total of the event's own family (shared content words) next to a rate to compose with it;
  subgroup_rate_times_population   a rate measured on a subgroup next to the population group figure that converts it.
Part 0 holds 15 events of the first kind, part 1 15 of the second (evenly spaced by id from those that qualify, never chosen by the truth). The truth (the held-out share) is stored apart from the batches
in data/library/li141/dbt30_truth.json; the tasks carry no truth. Scoring: a derived answer's code-evaluated share against the truth, within x4 (`rarity.approx.tolerance`), fits `rarity_calibration_derive.json`.

  python3 tools/li141_derivation_backtest.py --freeze     writes the frozen items, the truth and the report
  python3 tools/li141_derivation_backtest.py --tracked    builds the four batches into data/batches/library/ (never from a test)
  python3 tools/li141_derivation_backtest.py --out DIR    builds them into DIR"""
import argparse
import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from lifeimage import event_rarity as er  # noqa: E402
from lifeimage import rarity_cards as rc  # noqa: E402
from lifeimage.governed import governed  # noqa: E402
import li141_pilots as pl  # noqa: E402

TRACKED = ROOT / "data" / "batches" / "library"
LI = ROOT / "data" / "library" / "li141"
FROZEN, TRUTH, REPORT = LI / "dbt30_items.json", LI / "dbt30_truth.json", LI / "derivation_backtest_report.json"
KINDS = {"a total of the event's own family and a rate to compose with it": "cross_table_composition", "a subgroup rate and the population group that converts it": "subgroup_rate_times_population"}
PER_PART = 15


def _spaced(rows, n):
    if len(rows) <= n:
        return rows
    return [rows[(i * len(rows)) // n] for i in range(n)]


def _reachable(cards, truth, tol):
    """Whether some product or quotient of at most three offered figures lies within `tol` of the truth (x1.25 here: x4 was met by all 30, so it separated nothing): an information column of the report (the selection never uses it)."""
    vals = [c["share"] for c in cards]
    tests = [vals[i] for i in range(len(vals))]
    for a, b in itertools.permutations(vals, 2):
        tests += [a * b, a / b]
    for a, b, c in itertools.permutations(vals, 3):
        tests += [a * b * c, a * b / c, a / (b * c)]
    return any(t > 0 and max(t / truth, truth / t) <= tol for t in tests)


def freeze():
    pool = {k: [] for k in KINDS.values()}
    n_all = 0
    for a in sorted(rc.rate_cards(), key=lambda c: c["id"]):
        n_all += 1
        it = {"id": a["id"], "statement": a["label"], "domains": a["domains"], "hold_out": a["source_name"], "hold_out_share": a["whole_share"]}
        cards = rc.derivation_cards(it)
        j = pl._composable(it["statement"], cards)
        if not j["composable"]:
            continue
        kind = KINDS["a total of the event's own family and a rate to compose with it" if j["totals_of_the_family"] and j["figures"]["rate"] else "a subgroup rate and the population group that converts it"]
        pool[kind].append((it, cards, j, a))
    items, truth, by_kind = [], {}, {}
    for kind, part in zip(("cross_table_composition", "subgroup_rate_times_population"), (0, 1)):
        rows = _spaced(pool[kind], PER_PART)
        by_kind[kind] = {"qualifying": len(pool[kind]), "batched": len(rows), "part": part}
        for it, cards, j, a in rows:
            assert all(c["id"] != a["id"] for c in cards), "the truth card must be held out"
            items.append({"id": it["id"], "statement": it["statement"], "domains": it["domains"], "anchors": cards, "target": {"kind": "share_of_population"}, "part": part})
            truth[it["id"]] = {"share": a["whole_share"], "truth_card": a["id"], "source": a["source_name"], "composition": kind, "offered_ok": [c["id"] for c in cards],
                               "reachable_within_x1_25": _reachable(cards, a["whole_share"], 1.25)}
    LI.mkdir(parents=True, exist_ok=True)
    FROZEN.write_text(json.dumps(items, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    TRUTH.write_text(json.dumps(truth, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    rep = {"rate_events": n_all, "composable_events": sum(v["qualifying"] for v in by_kind.values()), "batched": len(items), "by_kind": by_kind,
           "reachable_within_x1_25_among_batched": sum(t["reachable_within_x1_25"] for t in truth.values()),
           "note": "Structure only (see the module doc); `reachable_within_x1_25` is information, not a selection rule. Truth lives in dbt30_truth.json, outside the batches."}
    REPORT.write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return rep


def build(out=None, tracked=False, check_only=False):
    """The four batch files {name: text} from the frozen items; written to `out` (or the tracked folder), or with `check_only` compared with the tracked files (True when identical)."""
    items = json.loads(FROZEN.read_text(encoding="utf-8"))
    files = {}
    for part in (0, 1):
        rows = [{k: v for k, v in i.items() if k != "part"} for i in items if i["part"] == part]
        for v in (0, 1):
            files[f"candidate_event_rarity.v{pl.VERSION}.dbt30.part{part}{'v1' if v else ''}.jsonl"] = "\n".join(er.build_batch(rows, variant=v, prompt_version=pl.VERSION)) + "\n"
    if check_only:
        return all((TRACKED / n).exists() and (TRACKED / n).read_text(encoding="utf-8") == t for n, t in files.items())
    if out is None and not tracked:
        raise SystemExit("give --out DIR or --tracked (never from a test)")
    dest = TRACKED if out is None else Path(out)
    dest.mkdir(parents=True, exist_ok=True)
    for n, t in files.items():
        (dest / n).write_text(t, encoding="utf-8")
    return sorted(files)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--tracked", action="store_true")
    a = ap.parse_args()
    print(json.dumps(freeze(), indent=1) if a.freeze else "\n".join(build(a.out, a.tracked)))
