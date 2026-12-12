#!/usr/bin/env python3
"""Stage 7 of the final match from sourced candidate events (LI.137).

  python3 tools/build_stage7.py --source    applies data/library/sources/candidate_rarity_map.json to the manifest's candidate events, computing each share from the cached tables
                                            (lifeimage/candidate_rarity.py): writes data/library/li130/candidate_rarity_sourced.jsonl (all 103, sourced or not, with reasons) and
                                            data/library/li130/candidate_events_stage7.jsonl (only events with a computed rate and its snippet, locator, retrieval date, denominator)
  python3 tools/build_stage7.py --build     builds data/batches/library/final_match.v3.stage7.part{N}[.check].jsonl from those events joined with the blind.v12.cand7 answers
                                            (data/batches/blind.v12.cand7.partN.answers.jsonl); blocked, writing nothing, while an event has no blind answer
  python3 tools/build_stage7.py --report    counts: sourced, unsourced (by reason), blind answers present

An event without a sourced rate never enters a batch. The Haiku `candidate_event_rarity` kind is not dispatched (LI.137). Batch files are gitignored: `git add -f`."""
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
    a = ap.parse_args(argv)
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
        print(collections.Counter(r["rarity_sourcing"]["verdict"] for r in rows))
        _, missing = cr.blind_for(cr._jl(cr.EVENTS7))
        print("sourced events without a blind answer:", len(missing))
    if not (a.source or a.build or a.report):
        ap.print_help()


if __name__ == "__main__":
    main()
