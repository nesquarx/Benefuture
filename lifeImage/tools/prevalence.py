"""Prevalence baselines for library v3 (LI.101).

  python3 tools/prevalence.py real                   writes the HETUS-covered types (kind survey) into data/library/event_types_v3.jsonl
  python3 tools/prevalence.py build --stage pr01     writes data/batches/library/prevalence.v1.pr01.jsonl (10 types, +copy under data/library/inputs/)
  python3 tools/prevalence.py build --stage pr02     the rest, in batches of at most 25 (.part0, .part1, ...)
  python3 tools/prevalence.py ingest --stage pr01    validates the answers beside each batch and merges them into event_types_v3.jsonl (v1 stays untouched)
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from lifeimage import prevalence as pv  # noqa: E402

BATCHES = ROOT / "data" / "batches" / "library"
INPUTS = ROOT / "data" / "library" / "inputs"
V1 = ROOT / "data" / "library" / "event_types_v1.jsonl"
V3 = ROOT / "data" / "library" / "event_types_v3.jsonl"


def v1_types():
    return [json.loads(l) for l in V1.read_text(encoding="utf-8").splitlines() if l.strip()]


def write_real():
    from lifeimage import library as lb
    recs = pv.real_records(v1_types())
    have = {json.loads(l)["task_id"]: json.loads(l) for l in V3.read_text(encoding="utf-8").splitlines() if l.strip()} if V3.exists() else {}
    for r in recs:
        lb.validate_event_type_v3(r)
        have[r["task_id"]] = r  # real data always wins
    order = {t["task_id"]: i for i, t in enumerate(v1_types())}
    V3.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in sorted(have.values(), key=lambda r: order[r["task_id"]])), encoding="utf-8")
    print(len(recs), "real-data types ->", V3)


def main(argv):
    cmd = argv[0]
    if cmd == "real":
        write_real()
        return 0
    stage = argv[argv.index("--stage") + 1]
    name = f"{pv.TASK}.v{pv.VERSION}.{stage}.jsonl"
    if cmd == "build":
        types = pv.stage_types(v1_types())[stage]
        lines = pv.build_batch(types, stage)
        INPUTS.mkdir(parents=True, exist_ok=True)
        size = pv.BATCH_SIZE  # one tiny batch per Haiku runner (LI.97)
        for k in range(0, len(types), size):
            part = name if len(types) <= size else name.replace(".jsonl", f".part{k // size}.jsonl")
            chunk = [lines[0]] + lines[1 + k:1 + k + size]
            p = pv.write_lines(chunk, BATCHES / part)
            shutil.copy(p, INPUTS / part)
            print(p)
        print(len(types), "tasks")
    elif cmd == "ingest":
        parts = sorted(p for p in BATCHES.glob(name.replace(".jsonl", "*.jsonl")) if not p.name.endswith(".answers.jsonl"))
        tot, errs = 0, []
        for b in parts:
            a = b.with_name(b.name.replace(".jsonl", ".answers.jsonl"))
            if not a.exists():
                errs.append(f"{a.name} missing")
                continue
            added, errors = pv.ingest(b, a, V3, v1_types())
            tot += added
            errs += [f"{b.name}: {e}" for e in errors]
        print(json.dumps({"added": tot, "errors": errs[:10]}))
        return 1 if errs else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
