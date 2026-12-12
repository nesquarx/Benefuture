#!/usr/bin/env python3
"""Stage 7 of the final match from sourced candidate events (LI.137).

  python3 tools/build_stage7.py --source    applies data/library/sources/candidate_rarity_map.json to the manifest's candidate events, computing each share from the cached tables
                                            (lifeimage/candidate_rarity.py): writes data/library/li130/candidate_rarity_sourced.jsonl (all 103, sourced or not, with reasons) and
                                            data/library/li130/candidate_events_stage7.jsonl (only events with a computed rate and its snippet, locator, retrieval date, denominator)
  python3 tools/build_stage7.py --approximate BATCH... --answers ANSWERS...   (LI.139) combines `candidate_event_rarity.v2` answers (both variants) into approximated rows
                                            (data/library/li130/candidate_rarity_approximated.jsonl); `--source` then joins those whose claim confidence reaches `bank.gate.rarity`
                                            (never one below it, and a sourced rate always overrides), with the tier and the notes line carried into the bank row
  python3 tools/build_stage7.py --build     builds data/batches/library/final_match.v3.stage7.part{N}[.check].jsonl from those events joined with the blind.v12.cand7 answers
                                            (data/batches/blind.v12.cand7.partN.answers.jsonl); blocked, writing nothing, while an event has no blind answer
  python3 tools/build_stage7.py --report    counts: sourced, unsourced (by reason), blind answers present

An event with neither a sourced rate nor an approximation at the rarity gate never enters a batch (LI.137, LI.139). Batch files are gitignored: `git add -f`."""
import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lifeimage import candidate_rarity as cr  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", action="store_true")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--approximate", nargs="+", type=Path, metavar="BATCH")
    ap.add_argument("--answers", nargs="+", type=Path)
    a = ap.parse_args(argv)
    if a.approximate:
        from lifeimage import event_rarity as er
        if not a.answers or len(a.answers) != len(a.approximate):
            sys.exit("--approximate BATCH... needs --answers ANSWERS..., one per batch")
        tasks, answers = [], []
        for b, an in zip(a.approximate, a.answers):
            errs = er.check_answers(b.read_text(encoding="utf-8").splitlines(), an.read_text(encoding="utf-8").splitlines())
            if errs:
                sys.exit(f"{an}: " + "\n".join(errs))
            tasks += cr._jl(b)[1:]
            answers += cr._jl(an)
        results, summary = er.ingest(tasks, answers)
        rows = cr.write_approximated(results)
        print(json.dumps(summary), f"; {len(rows)} approximated rows -> {cr.APPROX.name}")
    if a.source:
        rows, events = cr.write_sourced()
        print(f"{len(events)} sourced of {len(rows)}; wrote {cr.SOURCED.name} and {cr.EVENTS7.name}")
    if a.build:
        r = cr.build_stage7()
        print(json.dumps(r, indent=1))
        if "blocked" in r:
            raise SystemExit(2)
    if a.report:
        rows = cr._jl(cr.SOURCED)
        print(len([r for r in rows if cr.stage7_ready(r)]), "sourced;", len(rows) - len([r for r in rows if cr.stage7_ready(r)]), "unsourced")
        if cr.APPROX.exists():
            ap_rows = cr._jl(cr.APPROX)
            print(len(ap_rows), "approximated;", len([r for r in ap_rows if cr.approx_ready(r)]), "at the rarity gate (join a stage)")
        print(collections.Counter(r["rarity_sourcing"]["verdict"] for r in rows))
        _, missing = cr.blind_for(cr._jl(cr.EVENTS7))
        print("sourced events without a blind answer:", len(missing))
    if not (a.source or a.build or a.report):
        ap.print_help()


if __name__ == "__main__":
    main()
