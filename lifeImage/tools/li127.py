"""LI.127 Haiku batches: S1 statement rewrite and S7 blind v12 rerun.

  python3 tools/li127.py build                      writes data/batches/statement_rewrite.v1.s1.part{0,1}.jsonl and data/batches/blind.v12.s7rerun.part{0,1,2}.jsonl
  python3 tools/li127.py ingest-s1 [--answers F ...]  validates the answers (default data/answers/statement_rewrite.v1.s1.part*.jsonl), writes
                                                    data/library/li119/events_r1_r7_2026-12-12.jsonl (statements changed, the old one in provenance.previous_statement)
                                                    and points final_match.EVENTS at it; prints the changed, rejected and missing ids
  python3 tools/li127.py ingest-s7 [--answers F ...]  merges the rerun answers (default data/answers/blind.v12.s7rerun.part*.jsonl) into
                                                    data/library/li119/blind_v12_r1_r7_2026-12-12_answers.jsonl and points final_match.BLIND_ANSWERS at it
Answers for a batch `X.jsonl` are written by the runner to `data/answers/X.jsonl` (see prompts/RUNNER.md)."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lifeimage import blind_rerun as br  # noqa: E402
from lifeimage import final_match as fm  # noqa: E402
from lifeimage import statement_rewrite as sr  # noqa: E402

ROOT = sr.ROOT
BATCHES = ROOT / "data" / "batches"
ANSWERS = ROOT / "data" / "answers"
FM_SOURCE = ROOT / "lifeimage" / "final_match.py"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "ingest-s1", "ingest-s7"])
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
    else:
        res = br.ingest(sorted(BATCHES.glob("blind.v12.s7rerun.part*.jsonl")), a.answers or sorted(ANSWERS.glob("blind.v12.s7rerun.part*.jsonl")))
        sr.point_constant(FM_SOURCE, "BLIND_ANSWERS", br.ANSWERS_NEW.name)
        print(json.dumps({k: (len(v) if isinstance(v, list) and k == "replaced" else v) for k, v in res.items()}, indent=1))


if __name__ == "__main__":
    main()
