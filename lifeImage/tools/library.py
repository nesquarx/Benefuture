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
# Stage s02 (prompt v2): 100 anchors. Childhood and adolescence first (LI.93), written by the lead as areas to cover (never how); daily life from the
# ATUS and ICATUS pools, work from O*NET intermediate work activities, both sampled deterministically; older age, health and civic life by hand.
KIDS = [
    ("infancy, feeding and care", "first solid foods"), ("infancy, motor development", "crawling"), ("infancy, language", "first words"),
    ("infancy, sleep", "settling a baby to sleep"), ("infancy, health", "infant vaccination visit"), ("infancy, family", "bathing a baby"),
    ("early childhood, toilet training", "learning to use the toilet"), ("early childhood, early education", "starting preschool"),
    ("early childhood, play", "building with blocks"), ("early childhood, play", "drawing and colouring"), ("early childhood, language", "being read a bedtime story"),
    ("early childhood, outdoor play", "playing at a playground"), ("early childhood, music", "singing nursery rhymes"), ("early childhood, self-care", "learning to dress oneself"),
    ("early childhood, family", "a sibling is born"), ("early childhood, motor skills", "learning to ride a tricycle or balance bike"),
    ("middle childhood, school", "doing homework"), ("middle childhood, school", "learning multiplication tables"), ("middle childhood, school", "a school science project"),
    ("middle childhood, school", "a school sports day"), ("middle childhood, school", "a school play or performance"), ("middle childhood, music", "learning a musical instrument"),
    ("middle childhood, sport", "learning to swim"), ("middle childhood, play", "playing tag and chasing games"), ("middle childhood, play", "playing video games with friends"),
    ("middle childhood, hobbies", "collecting cards or stickers"), ("middle childhood, household", "doing household chores"), ("middle childhood, social", "a sleepover at a friend's home"),
    ("middle childhood, religion and culture", "religious or cultural instruction for children"), ("middle childhood, outdoors", "a scouting or youth club activity"),
    ("middle childhood, health", "losing a milk tooth"), ("middle childhood, conflict", "a playground fight"),
    ("adolescence, school", "choosing school subjects"), ("adolescence, school", "a class presentation"), ("adolescence, school", "being bullied at school"),
    ("adolescence, social", "a first romantic relationship"), ("adolescence, social", "hanging out with friends after school"), ("adolescence, online life", "posting on social media"),
    ("adolescence, sport", "a competitive school sports match"), ("adolescence, arts", "playing in a youth band"), ("adolescence, body and health", "going through puberty"),
    ("adolescence, rites of passage", "a coming-of-age ceremony"), ("adolescence, work", "babysitting for neighbours"), ("adolescence, civic", "volunteering in the community"),
    ("adolescence, risk", "trying alcohol for the first time"), ("adolescence, family", "an argument with parents"), ("adolescence, learning", "learning a second language"),
    ("adolescence, money", "saving pocket money"), ("adolescence, school", "a school trip"), ("adolescence, digital skills", "learning to code"),
]
LATER = [
    ("older age, work", "retiring from work"), ("older age, family", "caring for grandchildren"), ("older age, health", "managing a chronic illness"),
    ("older age, social", "attending a seniors' club"), ("adulthood, civic", "signing a petition"), ("adulthood, health", "a hospital stay"),
    ("adulthood, family", "a wedding"), ("adulthood, loss", "a funeral of a family member"), ("adulthood, housing", "moving house"),
    ("adulthood, civic", "serving on a community committee"),
]


def _pool(path, field, n, seed, keep=lambda r: True):
    import hashlib
    rows = [json.loads(l) for l in (ROOT / path).read_text(encoding="utf-8").splitlines() if l.strip()]
    labels = sorted({r[field] for r in rows if r.get(field) and keep(r) and "n.e.c" not in r[field].lower() and "not elsewhere" not in r[field].lower()})
    return sorted(labels, key=lambda x: hashlib.sha256(f"{seed}:{x}".encode()).hexdigest())[:n]


def s02():
    out = [(a, "lead-written area list (LI.93 childhood and adolescence)", l) for a, l in KIDS]
    out += [("adult daily life, time use", "ATUS 2025 third-tier activity", l) for l in _pool("data/fine/sources/atus.jsonl", "label", 15, "s02", lambda r: r.get("depth") == 3)]
    out += [("adult daily life, time use", "ICATUS 2016 activity", l) for l in _pool("data/fine/sources/icatus.jsonl", "label", 10, "s02", lambda r: len(str(r.get("code", ""))) == 3)]
    out += [("adulthood, work", "O*NET intermediate work activity", l) for l in _pool("data/fine/sources/onet_dwa.jsonl", "iwa_name", 15, "s02")]
    out += [(a, "lead-written area list (later life, health, civic)", l) for a, l in LATER]
    return out


STAGES = {"s01": S01, "s02": None}
STAGE_VERSION = {"s01": 1, "s02": 2}


def _known():
    if not LIB.exists():
        return []
    return sorted({json.loads(l)["name"] for l in LIB.read_text(encoding="utf-8").splitlines() if l.strip()})


def anchors(stage):
    rows = STAGES[stage] if STAGES[stage] is not None else s02()
    known = [] if stage == "s01" else _known()
    return [{"area": a, "anchor": {"source": s, "label": l}, "known": known} for a, s, l in rows]


def main(argv):
    cmd, stage = argv[0], argv[argv.index("--stage") + 1]
    v = STAGE_VERSION[stage]
    name = f"{lb.TASK}.v{v}.{stage}.jsonl"
    if cmd == "build":
        an = anchors(stage)
        lines = lb.build_batch(an, stage, version=v)
        INPUTS.mkdir(parents=True, exist_ok=True)
        size = 25  # one tiny batch per Haiku runner (LI.97)
        for k in range(0, len(an), size):
            part = name if len(an) <= size else name.replace(".jsonl", f".part{k // size}.jsonl")
            p = lb.write_batch([lines[0]] + lines[1 + k:1 + k + size], BATCHES / part)
            shutil.copy(p, INPUTS / part)
            print(p)
        print(len(an), "tasks")
    elif cmd == "ingest":
        parts = sorted(p for p in BATCHES.glob(name.replace(".jsonl", "*.jsonl")) if not p.name.endswith(".answers.jsonl"))
        tot = {"added": 0, "skipped": 0, "errors": []}
        for b in parts:
            a = b.with_name(b.name.replace(".jsonl", ".answers.jsonl"))
            if not a.exists():
                tot["errors"].append(f"{a.name} missing")
                continue
            added, skipped, errors = lb.ingest(b, a, LIB)
            tot["added"] += added; tot["skipped"] += skipped; tot["errors"] += [f"{b.name}: {e}" for e in errors]
        print(json.dumps({**tot, "errors": tot["errors"][:10]}))
        return 1 if tot["errors"] else 0
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
