"""LI.98 review stages, staged 10 then the rest (LI.97), one batch of at most 25 per Haiku runner.

  python3 tools/review.py build --stage rr01     role_review over 10 library types (the first w02 agency disagreements)
  python3 tools/review.py build --stage rr02     role_review over the remaining types
  python3 tools/review.py ingest --stage rr01    -> data/library/role_review.json ({type: {role: {agency, reason, old}}}, merged across stages)
  python3 tools/review.py build --stage aj.w03.r1 [--version 2] judge reading 1 over w03 (aj.<set>.r<k>: reading k over a writer-v3 set)
  python3 tools/review.py build --stage fx01     focus over the first 10 w02 statements; fx02 the other 90
  python3 tools/review.py ingest --stage fx01    -> data/library/statements/w02.focus.json ({statement id: focus or null}, merged)
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from lifeimage import review as rv  # noqa: E402
from lifeimage.validate import validate_answers  # noqa: E402

LIB = ROOT / "data" / "library" / "event_types_v1.jsonl"
STM = ROOT / "data" / "library" / "statements"
BATCHES = ROOT / "data" / "batches" / "library"
ROLES = ROOT / "data" / "library" / "role_review.json"
FOCUS = STM / "w02.focus.json"


def types():
    return [json.loads(l) for l in LIB.read_text(encoding="utf-8").splitlines()]


def w02():
    return [json.loads(l) for l in (STM / "w02.jsonl").read_text(encoding="utf-8").splitlines()]


def rr_types(stage):
    chk = json.loads((STM / "w02.agency_check.json").read_text())
    rows = {r["id"]: r for r in w02()}
    first = []
    for r in chk["rows"]:
        n = rows[r["id"]]["input"]["event"]["name"]
        if not r["ok"] and n not in first:
            first.append(n)
    first = first[:10]
    ts = types()
    return [t for t in ts if t["name"] in first] if stage == "rr01" else [t for t in ts if t["name"] not in first]


def _write(lines, name):
    BATCHES.mkdir(parents=True, exist_ok=True)
    out = []
    for k in range(0, len(lines) - 1, 25):
        part = name if len(lines) <= 26 else name.replace(".jsonl", f".part{k // 25}.jsonl")
        (BATCHES / part).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in [lines[0]] + lines[1 + k:26 + k]), encoding="utf-8")
        out.append(part)
    return out


def _answers(name):
    got = []
    for bp in sorted(p for p in BATCHES.glob(name.replace(".jsonl", "*.jsonl")) if not p.name.endswith(".answers.jsonl")):
        b = bp.read_text(encoding="utf-8").splitlines()
        a = bp.with_name(bp.name.replace(".jsonl", ".answers.jsonl")).read_text(encoding="utf-8").splitlines()
        err = validate_answers(b, a)
        if err:
            raise SystemExit(f"{bp.name}: {json.dumps(err[:10])}")
        tasks = {json.loads(l)["task_id"]: json.loads(l) for l in b[1:]}
        got += [(tasks[x["task_id"]], x) for x in map(json.loads, a)]
    return got


def main(argv):
    cmd, stage = argv[0], argv[argv.index("--stage") + 1]
    rr = stage.startswith("rr")
    if stage.startswith("aj."):
        ver = int(argv[argv.index("--version") + 1]) if "--version" in argv else 1  # judge prompt version (default v1 keeps the old files)
        return judge_set(cmd, stage, ver)
    if stage.startswith("aj"):
        return judge(cmd, stage)
    name = f"{rv.ROLE_TASK if rr else rv.FOCUS_TASK}.v1.{stage}.jsonl"
    if cmd == "build":
        if rr:
            lines = rv.build_role_batch(rr_types(stage), stage)
        else:
            rows = w02()
            lines = rv.build_focus_batch(rows[:10] if stage == "fx01" else rows[10:], stage)
        for p in _write(lines, name):
            print(p)
        print(len(lines) - 1, "tasks")
    elif cmd == "ingest":
        if rr:
            old = {t["name"]: {r["role"]: r["agency"] for r in t["roles"]} for t in types()}
            rec = json.loads(ROLES.read_text()) if ROLES.exists() else {}
            for t, a in _answers(name):
                n = t["input"]["event"]["name"]
                rec[n] = {x["role"]: {"agency": x["agency"], "reason": x["reason"], "old": old[n][x["role"]]} for x in a["agencies"]}
            ROLES.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            ch = sum(v["agency"] != v["old"] for d in rec.values() for v in d.values())
            print(len(rec), "types,", sum(len(d) for d in rec.values()), "roles,", ch, "changed")
        else:
            rec = json.loads(FOCUS.read_text()) if FOCUS.exists() else {}
            for t, a in _answers(name):
                rec[t["input"]["statement"]["id"]] = a.get("focus")
            FOCUS.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            print(len(rec), "statements,", sum(v == rv.NARRATOR for v in rec.values()), "narrator,", sum(v is None for v in rec.values()), "absent")
    return 0


JUDGE = STM / "w02.judge.json"
JUDGE_REP = STM / "w02.judge.rep2.json"  # aj03: a second full reading of all 100, for the judge's own run-to-run agreement


def judge_paths(stage, version=1):
    """(batch file name, result path) of an `aj.<set>.r<k>` stage; v1 keeps its original paths, v2 (LI.104) writes `<set>.judge.v2[.rep<k>].json`."""
    _, w, rk = stage.split(".")
    tag = "" if version == 1 else f".v{version}"
    out = STM / (f"{w}.judge{tag}.json" if rk == "r1" else f"{w}.judge{tag}.rep{rk[1:]}.json")
    return f"{rv.JUDGE_TASK}.v{version}.{stage}.jsonl", out


def judge_set(cmd, stage, version=1):
    """aj.<w>.r<k>: reading k of the judge (prompt `version`) over statement set <w> (w03-w05, writer v3, whose answers carry `focus`) -> <w>.judge[.v<version>][.rep<k>].json."""
    name, out = judge_paths(stage, version)
    w = stage.split(".")[1]
    if cmd == "build":
        rows = [json.loads(l) for l in (STM / f"{w}.jsonl").read_text(encoding="utf-8").splitlines()]
        lines = rv.build_judge_batch(rows, {r["id"]: r.get("focus") for r in rows}, stage, version=version)
        for p in _write(lines, name):
            print(p)
        print(len(lines) - 1, "tasks")
    else:
        rec = json.loads(out.read_text()) if out.exists() else {}
        for t, a in _answers(name):
            rec[t["input"]["statement"]["id"]] = {"agency": a["agency"], "reason": a["reason"], **{k: a[k] for k in ("agency_mix", "weight_basis") if k in a}}
        out.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(len(rec), "judged")
    return 0


def judge(cmd, stage):
    """aj01: 10 w02 statements (7 v9 disagreements on the reviewed labels, 3 agreements as a control); aj02: the other 90."""
    name = f"{rv.JUDGE_TASK}.v1.{stage}.jsonl"
    rows = w02()
    if cmd == "build":
        chk = {r["id"]: r for r in json.loads((STM / "w02.agency_check.v9.json").read_text())["rows"]}
        miss = [r for r in rows if not chk[r["id"]]["ok_reviewed"]][:7]
        hit = [r for r in rows if chk[r["id"]]["ok_reviewed"]][:3]
        pilot = {r["id"] for r in miss + hit}
        pick = rows if stage == "aj03" else [r for r in rows if r["id"] in pilot] if stage == "aj01" else [r for r in rows if r["id"] not in pilot]
        lines = rv.build_judge_batch(pick, json.loads(FOCUS.read_text()), stage, version=1)
        for p in _write(lines, name):
            print(p)
        print(len(lines) - 1, "tasks")
    else:
        out = JUDGE_REP if stage == "aj03" else JUDGE
        rec = json.loads(out.read_text()) if out.exists() else {}
        for t, a in _answers(name):
            rec[t["input"]["statement"]["id"]] = {"agency": a["agency"], "reason": a["reason"]}
        out.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(len(rec), "judged")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
