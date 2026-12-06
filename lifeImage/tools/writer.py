"""Statement writer stages and the agency check (LI.92, LI.96-97).

  python3 tools/writer.py build --stage w01       statement batch (data/batches/library/statement.v1.w01.jsonl) + truth (hidden agencies)
  python3 tools/writer.py ingest --stage w01      validated statements -> data/library/statements/w01.jsonl
  python3 tools/writer.py blind --stage w01       blind.v8 batch over those statements (one reading)
  python3 tools/writer.py check --stage w01       extractor's layers.agency of e1 vs the written perspective's agency
  stages w03 (writer-v3 pilot, 10), w04 (96), w05 (94 w02 pairs rewritten): the ~300-statement comparison set with w02
  --version 9 (blind and check): blind.v9 with each statement's focus (writer v3 answers, or <stage>.focus.json for earlier statements);
  check also scores against the reviewed role agencies (data/library/role_review.json, LI.98) where a type has been reviewed
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from lifeimage import two_pass as tp, writer as wr  # noqa: E402
from lifeimage.validate import validate_answers  # noqa: E402

LIB = ROOT / "data" / "library" / "event_types_v1.jsonl"
OUT = ROOT / "data" / "library" / "statements"
BATCHES = ROOT / "data" / "batches" / "library"

# w01: ten perspectives chosen to test the who-did-what bar (subject, producer, participant, beneficiary on the author's cases).
W01 = [("celebrating a birthday", "birthday person"), ("celebrating a birthday", "host"), ("preparing a family meal", "cook"),
       ("preparing a family meal", "family diner"), ("teaching a class of pupils", "pupil"), ("teaching a class of pupils", "teacher"),
       ("being bullied at school", "targeted pupil"), ("learning to code", "learner"), ("babysitting for neighbours", "babysitter"),
       ("being read a bedtime story", "child")]
STAGES = {"w01": W01, "w02": None, "w03": None, "w04": None, "w05": None}
STAGE_VERSION = {"w01": 1, "w02": 2, "w03": 3, "w04": 3, "w05": 3}
# The ~300-statement extractor comparison (LI.103 follow-up): w03 is the writer-v3 pilot (10 unused type-role pairs), w04 the other 96 unused
# pairs, w05 94 w02 pairs written afresh (seed 5: new fillers, persona and voice). Statements sharing a type and role are not independent,
# so the comparison reports a type-clustered standard error beside the plain one.
STAGE_SEED = {"w01": 1, "w02": 1, "w03": 3, "w04": 3, "w05": 5}


def unused():
    """Type-role pairs written in neither w01 nor w02, in a fixed order (by hash) so the pilot is not alphabetical."""
    import hashlib
    done = set(W01) | set(w02())
    rest = [(n, r["role"]) for n, et in sorted(types().items()) for r in et["roles"] if (n, r["role"]) not in done]
    return sorted(rest, key=lambda x: hashlib.sha256(f"u:{x[0]}:{x[1]}".encode()).hexdigest())


def rows_of(stage):
    if STAGES[stage] is not None:
        return STAGES[stage]
    return {"w02": w02, "w03": lambda: unused()[:10], "w04": lambda: unused()[10:], "w05": lambda: w02()[:94]}[stage]()


def w02(n=100, seed=2):
    """One perspective per library type, the role rotated by a hash so every agency appears; types from s01 and s02 not used in w01."""
    import hashlib
    used = {x for x, _ in W01}
    out = []
    for name, et in sorted(types().items()):
        if name in used:
            continue
        roles = [r["role"] for r in et["roles"]]
        out.append((name, roles[int(hashlib.sha256(f"{seed}:{name}".encode()).hexdigest(), 16) % len(roles)]))
    return out[:n]


def types():
    return {json.loads(l)["name"]: json.loads(l) for l in LIB.read_text(encoding="utf-8").splitlines() if l.strip()}


def pairs(stage):
    t = types()
    return [wr.compose(t[n], role, STAGE_SEED[stage]) for n, role in rows_of(stage)]


def judge_file(stage, version=1):
    """The judge readings scored against: v1 `<stage>.judge.json`, v2 (LI.104) `<stage>.judge.v2.json`."""
    return OUT / (f"{stage}.judge.json" if version == 1 else f"{stage}.judge.v{version}.json")


def main(argv):
    cmd, stage = argv[0], argv[argv.index("--stage") + 1]
    bv = int(argv[argv.index("--version") + 1]) if "--version" in argv else 8
    jv = int(argv[argv.index("--judge-version") + 1]) if "--judge-version" in argv else 1  # check: which judge reading to score against
    tag = f".{argv[argv.index('--tag') + 1]}" if "--tag" in argv else ""  # a replicate reading (fresh answers, same inputs)
    name = f"{wr.TASK}.v{STAGE_VERSION[stage]}.{stage}.jsonl"
    OUT.mkdir(parents=True, exist_ok=True)
    if cmd == "build":
        lines, truth = wr.build_batch(pairs(stage), stage, version=STAGE_VERSION[stage])
        BATCHES.mkdir(parents=True, exist_ok=True)
        for k in range(0, len(lines) - 1, 25):  # one tiny batch per Haiku runner (LI.97)
            part = name if len(lines) <= 26 else name.replace(".jsonl", f".part{k // 25}.jsonl")
            (BATCHES / part).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in [lines[0]] + lines[1 + k:26 + k]), encoding="utf-8")
            shutil.copy(BATCHES / part, OUT / part)
        (OUT / f"{stage}.truth.json").write_text(json.dumps(truth, indent=1) + "\n")
        print(name, len(lines) - 1, "tasks")
    elif cmd == "ingest":
        rows = []
        for bp in sorted(p for p in BATCHES.glob(name.replace(".jsonl", "*.jsonl")) if not p.name.endswith(".answers.jsonl")):
            ap = bp.with_name(bp.name.replace(".jsonl", ".answers.jsonl"))
            b, a = bp.read_text(encoding="utf-8").splitlines(), ap.read_text(encoding="utf-8").splitlines()
            err = validate_answers(b, a)
            if err:
                print(bp.name, json.dumps(err[:10])); return 1
            tasks = {json.loads(l)["task_id"]: json.loads(l) for l in b[1:]}
            rows += [{"id": x["task_id"], "text": x["statement"], "input": tasks[x["task_id"]]["input"], **({"focus": x["focus"]} if "focus" in x else {})}
                     for x in map(json.loads, a)]
            shutil.copy(ap, OUT / ap.name)
        (OUT / f"{stage}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        print(len(rows), "statements")
    elif cmd == "blind":
        fx = OUT / f"{stage}.focus.json"
        focus = json.loads(fx.read_text()) if bv >= 9 and fx.exists() else {}
        items = [{"id": r["id"], "text": r["text"], **({"focus": r.get("focus") or focus.get(r["id"])} if bv >= 9 and (r.get("focus") or focus.get(r["id"])) else {})}
                 for r in map(json.loads, (OUT / f"{stage}.jsonl").read_text(encoding="utf-8").splitlines())]
        bb = tp.build_blind_batches(items, variants=1, prompt_version=bv, max_tasks=25)
        for (v, part), lines in bb.items():
            p = BATCHES / f"blind.v{bv}.{stage}{tag}.var{v}.part{part}.jsonl"
            p.write_text("".join(l if isinstance(l, str) else json.dumps(l) for l in [x + ("" if str(x).endswith("\n") else "\n") for x in lines]), encoding="utf-8")
            shutil.copy(p, OUT / p.name)
            print(p)
    elif cmd == "check":
        truth = json.loads((OUT / f"{stage}.truth.json").read_text())
        b, a = [], []
        rr = ROOT / "data" / "library" / "role_review.json"
        reviewed = json.loads(rr.read_text()) if rr.exists() else {}
        jp = judge_file(stage, jv)
        judge = json.loads(jp.read_text()) if jp.exists() else {}
        stm = {r["id"]: r for r in map(json.loads, (OUT / f"{stage}.jsonl").read_text(encoding="utf-8").splitlines())}
        for bp in sorted(p for p in BATCHES.glob(f"blind.v{bv}.{stage}{tag}.var0.part*.jsonl") if not p.name.endswith(".answers.jsonl")):
            ap = bp.with_name(bp.name.replace(".jsonl", ".answers.jsonl"))
            bl, al = bp.read_text(encoding="utf-8").splitlines(), ap.read_text(encoding="utf-8").splitlines()
            err = validate_answers(bl, al)
            if err:
                print(bp.name, json.dumps(err[:10])); return 1
            shutil.copy(ap, OUT / ap.name)
            b += bl[1:]; a += al
        b = [None] + b
        item = {json.loads(l)["task_id"]: json.loads(l)["input"]["item"]["id"] for l in b[1:]}
        rows, agree, agree_rev, agree_j = [], 0, 0, 0
        for x in map(json.loads, a):
            sid = item[x["task_id"]]
            got = x["events"][0]["layers"]["agency"]
            inp = stm[sid]["input"]
            rev = reviewed.get(inp["event"]["name"], {}).get(inp["perspective"], {}).get("agency", truth[sid])
            ok = got == truth[sid]
            agree += ok
            agree_rev += got == rev
            jw = judge.get(sid, {}).get("agency")
            agree_j += got == jw
            gm = x["events"][0]["layers"].get("agency_mix")  # v11+ (LI.105): the weighted mix; `got` stays the heaviest agency
            rows.append({"id": sid, "want": truth[sid], "want_reviewed": rev, "got": got, **({"got_mix": gm, "weight_basis": x["events"][0]["layers"]["weight_basis"]} if gm else {}), "ok": ok, "ok_reviewed": got == rev, "want_judge": jw, "ok_judge": got == jw,
                         "form": [f["label"] for f in x["events"][0]["blind"]["form"][:3]],
                         "outcome": [f["label"] for f in (x["events"][0]["blind"]["outcome"] or [])[:2]]})
        rep = {"stage": stage, "blind_version": bv, "n": len(rows), "agency_agreement": round(agree / len(rows), 3),
               "agency_agreement_reviewed": round(agree_rev / len(rows), 3),
               "agency_agreement_judge": round(agree_j / len(rows), 3) if judge else None, "rows": rows}
        jt = "" if jv == 1 else f".j{jv}"  # scored against a v2 judge: its own file, the v1-scored report is kept
        (OUT / (f"{stage}.agency_check{tag}{jt}.json" if bv == 8 else f"{stage}.agency_check.v{bv}{tag}{jt}.json")).write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n")
        print(json.dumps({k: rep[k] for k in ("n", "agency_agreement", "agency_agreement_reviewed", "agency_agreement_judge")}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
