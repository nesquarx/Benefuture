"""LI.127 Haiku batches: S1 statement rewrite and S7 blind v12 rerun.

  python3 tools/li127.py build                      writes data/batches/statement_rewrite.v1.s1.part{0,1}.jsonl and data/batches/blind.v12.s7rerun.part{0,1,2}.jsonl
  python3 tools/li127.py ingest-s1 [--answers F ...]  validates the answers (default data/answers/statement_rewrite.v1.s1.part*.jsonl), writes
                                                    data/library/li119/events_r1_r7_2026-12-12.jsonl (statements changed, the old one in provenance.previous_statement)
                                                    and points final_match.EVENTS at it; prints the changed, rejected and missing ids
  python3 tools/li127.py ingest-s7 [--answers F ...]  merges the rerun answers (default data/answers/blind.v12.s7rerun.part*.jsonl) into
                                                    data/library/li119/blind_v12_r1_r7_2026-12-12_answers.jsonl and points final_match.BLIND_ANSWERS at it
  python3 tools/li127.py build-s1-blind              writes data/batches/blind.v12.s1rewrite.part{0,1}.jsonl (the 36 S1-rewritten events on their new text, 25 + 11, model haiku)
  python3 tools/li127.py ingest-s1-blind [--answers F ...]  replaces those events' blind answers by the rerun's (default data/batches/blind.v12.s1rewrite.part*.answers.jsonl), writes
                                                    data/library/li119/blind_v12_r1_r7_2026-12-13_answers.jsonl and points final_match.BLIND_ANSWERS at it; an event whose answer is
                                                    invalid or missing loses its old answer too and is printed as flagged (rerun it)
  python3 tools/li127.py build-stage6               refuses while an S1-rewritten event holds a pre-rewrite blind answer; else writes data/batches/library/final_match.v2.stage6.part{N}[.check].jsonl
                                                    and its manifest for the changed events (S1 rewrite, stock restated, review hold, S7 rerun), printing the count per reason
  python3 tools/li127.py build-stage6r              rebuilds the tasks of `data/library/li119/stage6_rerun_ids.json` (stage 6 events whose input was wrong when matched) as stage6r on the corrected inputs:
                                                    data/batches/library/final_match.v2.stage6r.part0[.check].jsonl and its manifest (force-add: `git add -f`). Until stage6r has answers the rebuild holds those events.
Answers for a batch `X.jsonl` are written by the runner to `data/answers/X.jsonl` (see prompts/RUNNER.md)."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lifeimage import blind_rerun as br  # noqa: E402
from lifeimage import final_match as fm  # noqa: E402
from lifeimage import stage6  # noqa: E402
from lifeimage import statement_rewrite as sr  # noqa: E402

ROOT = sr.ROOT
BATCHES = ROOT / "data" / "batches"
ANSWERS = ROOT / "data" / "answers"
FM_SOURCE = ROOT / "lifeimage" / "final_match.py"
STAGE_DIR = fm.STAGE_DIR
STAGE_VERSION = 2


def build_stage6(stage="stage6"):
    """Refuses (SystemExit) while an S1-rewritten event holds a pre-rewrite blind answer; else builds the stage's batches through build_final_match_batches."""
    events = fm.load_events()
    stale = br.stale_s1_blind_ids(events)
    if stale:
        sys.exit(f"refusing to build {stage}: {len(stale)} S1-rewritten event(s) still hold a pre-rewrite blind answer or none ({', '.join(stale[:5])}{', ...' if len(stale) > 5 else ''}). "
                 "Run build-s1-blind, the blind rerun, then ingest-s1-blind (and rerun any flagged event) first.")
    by = stage6.changed_set(events)
    ids = stage6.stage_ids(events)
    for reason in stage6.REASONS:
        print(f"{reason}: {len(by[reason])}")
    print(f"overlapping events (named by several reasons): {len(stage6.overlaps(by))}")
    print(f"unique: {len(ids)}")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_final_match_batches as bfmb
    bfmb.main(["--stage", stage, "--version", str(STAGE_VERSION), "--n", str(len(ids)), "--only", *ids, "--out", str(STAGE_DIR)])


def build_stage6r(stage="stage6r"):
    """Builds the rerun stage over the ids of `stage6_rerun_ids.json` (one batch while they number about 25 to 40)."""
    ids = list(json.loads(fm.RERUN_IDS.read_text(encoding="utf-8")))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_final_match_batches as bfmb
    bfmb.main(["--stage", stage, "--version", str(STAGE_VERSION), "--n", str(len(ids)), "--only", *ids, "--out", str(STAGE_DIR)])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "ingest-s1", "ingest-s7", "build-s1-blind", "ingest-s1-blind", "build-stage6", "build-stage6r"])
    ap.add_argument("--answers", nargs="*", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "build":
        for p in sr.write_batches(sr.build_batches(sr.read_jsonl(sr.QUEUE), sr.read_jsonl(sr.EVENTS_SRC)), BATCHES):
            print(p.relative_to(ROOT), len(p.read_text().splitlines()) - 1)
        for p in br.write_batches(br.build_batches(fm.load_events(sr.EVENTS_SRC), br.rerun_ids()), BATCHES):
            print(p.relative_to(ROOT), len(p.read_text().splitlines()) - 1)
    elif a.cmd == "ingest-s1":
        res = sr.ingest(sorted(BATCHES.glob("statement_rewrite.v1.s1.part*.jsonl")), a.answers or sorted(ANSWERS.glob("statement_rewrite.v1.s1.part*.jsonl")))
        sr.point_constant(FM_SOURCE, "EVENTS", sr.EVENTS_OUT.name)
        print(json.dumps({k: (len(v) if k == "changed" else v) for k, v in res.items()}, indent=1))
    elif a.cmd == "build-s1-blind":
        for p in br.write_s1_batches(br.build_s1_batches(fm.load_events()), BATCHES):
            print(p.relative_to(ROOT) if p.is_relative_to(ROOT) else p, len(p.read_text().splitlines()) - 1)
    elif a.cmd == "ingest-s1-blind":
        events = fm.load_events()
        res = br.ingest_s1(sorted(BATCHES.glob("blind.v12.s1rewrite.part*.jsonl")) if not a.answers else sorted(p for p in BATCHES.glob("blind.v12.s1rewrite.part*.jsonl") if ".answers" not in p.name),
                           a.answers or sorted(BATCHES.glob("blind.v12.s1rewrite.part*.answers.jsonl")), events)
        sr.point_constant(FM_SOURCE, "BLIND_ANSWERS", br.ANSWERS_S1.name)
        print(json.dumps({k: (len(v) if k == "replaced" else v) for k, v in res.items()}, indent=1))
    elif a.cmd == "build-stage6":
        build_stage6()
    elif a.cmd == "build-stage6r":
        build_stage6r()
    else:
        res = br.ingest(sorted(BATCHES.glob("blind.v12.s7rerun.part*.jsonl")), a.answers or sorted(ANSWERS.glob("blind.v12.s7rerun.part*.jsonl")))
        sr.point_constant(FM_SOURCE, "BLIND_ANSWERS", br.ANSWERS_NEW.name)
        print(json.dumps({k: (len(v) if isinstance(v, list) and k == "replaced" else v) for k, v in res.items()}, indent=1))


if __name__ == "__main__":
    main()
