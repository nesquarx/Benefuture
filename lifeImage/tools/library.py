"""Event-type library stages (LI.96-97): tiny Haiku runs, about 10 types, then 100 more, then 500 more.

  python3 tools/library.py build --stage s01        writes data/batches/library/event_type.v1.s01.jsonl (+ copy under data/library/inputs/)
  python3 tools/library.py ingest --stage s01       validates the answers beside the batch and appends drafted types to data/library/event_types_v1.jsonl
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from lifeimage import library as lb  # noqa: E402

BATCHES = ROOT / "data" / "batches" / "library"
INPUTS = ROOT / "data" / "library" / "inputs"
LIB = ROOT / "data" / "library" / "event_types_v1.jsonl"

# Stage s01: ten anchors weighted to childhood and adolescence (LI.93), plus the two cases the author named (a birthday, cooking) and a teaching case.
S01 = [
    ("infancy, motor development", "WHO Multicentre Growth Reference Study motor milestones", "walking alone"),
    ("early childhood, play with other children", "developmental play stages (estimate)", "pretend play with friends"),
    ("middle childhood, primary school", "ISCED level 1 curriculum", "learning to read"),
    ("middle childhood, organised sport", "youth sport participation (estimate)", "playing in a children's football team"),
    ("adolescence, secondary school assessment", "ISCED level 3 completion", "sitting a school-leaving exam"),
    ("adolescence, first work", "youth labour-force surveys (estimate)", "first part-time job"),
    ("adolescence to young adulthood, personal transport", "driver licensing (estimate)", "learning to drive"),
    ("family life, celebrations", "time-use: socialising and celebrations (estimate)", "a birthday celebration"),
    ("household, daily meals", "ATUS lexicon 020201 food and drink preparation", "preparing a family meal"),
    ("adulthood, education work", "O*NET work activity: training and teaching others", "teaching a class of pupils"),
]
STAGES = {"s01": S01}


def anchors(stage):
    return [{"area": a, "anchor": {"source": s, "label": l}, "known": []} for a, s, l in STAGES[stage]]


def main(argv):
    cmd, stage = argv[0], argv[argv.index("--stage") + 1]
    name = f"{lb.TASK}.v{lb.VERSION}.{stage}.jsonl"
    if cmd == "build":
        p = lb.write_batch(lb.build_batch(anchors(stage), stage), BATCHES / name)
        INPUTS.mkdir(parents=True, exist_ok=True)
        shutil.copy(p, INPUTS / name)
        print(p, len(STAGES[stage]), "tasks")
    elif cmd == "ingest":
        b = BATCHES / name
        a = b.with_name(name.replace(".jsonl", ".answers.jsonl"))
        added, skipped, errors = lb.ingest(b, a, LIB)
        print(json.dumps({"added": added, "skipped": skipped, "errors": errors[:10]}))
        return 1 if errors else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
