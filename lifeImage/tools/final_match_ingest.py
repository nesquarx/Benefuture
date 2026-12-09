"""LI.122 ingest of a final-match stage: validates the answers beside the batches, builds v4 records, admits by the floor `bank.admit_confidence` (LI.121), logs proposals.

  python3 tools/final_match_ingest.py --stage stage1                 dry run: prints the stage report, writes nothing
  python3 tools/final_match_ingest.py --stage stage1 --write         writes:
      admitted entry-born records   -> data/library/event_types_v4_events.jsonl   (events: no frequency or duration, so never depth-complete)
      admitted full entries         -> data/library/event_types_v4.jsonl          (the second input set; replaced by id)
      below-floor fields / entries  -> data/library/bank_v4_candidates.jsonl      (replaced by id and field; reasons kept)
      new_domains, promotions       -> data/library/domain_proposals.jsonl        (a log; never the canonical domain files)
      the stage report              -> data/library/final_match_<stage>_report.json
Degraded substitutions are printed loudly, once per kind.
"""
import argparse
import json
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from final_match_report import stage_report  # noqa: E402
from lifeimage import bank_v4 as b  # noqa: E402
from lifeimage import final_match as fm  # noqa: E402


def _replace(path, rows, key, drop=()):
    old = b.load(path) if Path(path).exists() else []
    new = {key(r) for r in rows}
    Path(path).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in [r for r in old if key(r) not in new and key(r) not in drop] + rows), encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True)
    ap.add_argument("--source", choices=("events", "candidates"), default="events")
    ap.add_argument("--version", type=int, default=fm.VERSION)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    builder = fm.Builder(version=a.version)
    sources, mains, checks, res, rep = stage_report(a.stage, a.source, builder, a.version)
    for kind in dict.fromkeys(d["mechanism"] for d in res.degraded):
        warnings.warn(f"DEGRADED {kind}: " + "; ".join(d["reason"] for d in res.degraded if d["mechanism"] == kind)[:300])
    if a.write:
        fm_events = [e for e in res.admitted if "placeholders" not in e]
        full = [e for e in res.admitted if "placeholders" in e]
        held = {c["id"] for c in res.candidates if c["field"] == "entry" and c["reason"].startswith(("review hold: ", "denominator: ", "relations: "))}  # a held, denominator-gated or relationless entry an earlier ingest wrote leaves the bank
        if fm_events or (held and Path(fm.EVENTS_V4).exists()):
            _replace(fm.EVENTS_V4, fm_events, lambda r: r["task_id"], held)
        if full or held:
            _replace(b.V4, full, lambda r: r["task_id"], held)
        if res.candidates or res.admitted:
            _replace(b.CANDIDATES, res.candidates, lambda r: (r["id"], r["field"]), {(e["task_id"], "entry") for e in res.admitted})  # an admitted entry leaves its held-entry candidate row
        fm.append_proposals(fm.PROPOSALS, res.proposals, builder.cards)
        out = fm.ROOT / "data" / "library" / (f"final_match_{a.stage}_report.json" if a.version == 1 else f"final_match_v{a.version}_{a.stage}_report.json")
        out.write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(rep, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
