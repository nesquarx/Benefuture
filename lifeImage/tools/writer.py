"""Statement writer stages and the agency check (LI.92, LI.96-97).

  python3 tools/writer.py build --stage w01       statement batch (data/batches/library/statement.v1.w01.jsonl) + truth (hidden agencies)
  python3 tools/writer.py ingest --stage w01      validated statements -> data/library/statements/w01.jsonl
  python3 tools/writer.py blind --stage w01       blind.v8 batch over those statements (one reading)
  python3 tools/writer.py check --stage w01       extractor's layers.agency of e1 vs the written perspective's agency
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
STAGES = {"w01": W01}


def types():
    return {json.loads(l)["name"]: json.loads(l) for l in LIB.read_text(encoding="utf-8").splitlines() if l.strip()}


def pairs(stage, seed=1):
    t = types()
    return [wr.compose(t[n], role, seed) for n, role in STAGES[stage]]


def main(argv):
    cmd, stage = argv[0], argv[argv.index("--stage") + 1]
    name = f"{wr.TASK}.v{wr.VERSION}.{stage}.jsonl"
    OUT.mkdir(parents=True, exist_ok=True)
    if cmd == "build":
        lines, truth = wr.build_batch(pairs(stage), stage)
        p = BATCHES / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8")
        shutil.copy(p, OUT / name)
        (OUT / f"{stage}.truth.json").write_text(json.dumps(truth, indent=1) + "\n")
        print(p, len(lines) - 1, "tasks")
    elif cmd == "ingest":
        b = (BATCHES / name).read_text(encoding="utf-8").splitlines()
        a = (BATCHES / name.replace(".jsonl", ".answers.jsonl")).read_text(encoding="utf-8").splitlines()
        err = validate_answers(b, a)
        if err:
            print(json.dumps(err[:10])); return 1
        tasks = {json.loads(l)["task_id"]: json.loads(l) for l in b[1:]}
        rows = [{"id": x["task_id"], "text": x["statement"], "input": tasks[x["task_id"]]["input"]} for x in map(json.loads, a)]
        (OUT / f"{stage}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        shutil.copy(BATCHES / name.replace(".jsonl", ".answers.jsonl"), OUT / name.replace(".jsonl", ".answers.jsonl"))
        print(len(rows), "statements")
    elif cmd == "blind":
        items = [{"id": r["id"], "text": r["text"]} for r in map(json.loads, (OUT / f"{stage}.jsonl").read_text(encoding="utf-8").splitlines())]
        bb = tp.build_blind_batches(items, variants=1, prompt_version=8)
        for (v, part), lines in bb.items():
            p = BATCHES / f"blind.v8.{stage}.var{v}.part{part}.jsonl"
            p.write_text("".join(l if isinstance(l, str) else json.dumps(l) for l in [x + ("" if str(x).endswith("\n") else "\n") for x in lines]), encoding="utf-8")
            shutil.copy(p, OUT / p.name)
            print(p)
    elif cmd == "check":
        truth = json.loads((OUT / f"{stage}.truth.json").read_text())
        b = (BATCHES / f"blind.v8.{stage}.var0.part0.jsonl").read_text(encoding="utf-8").splitlines()
        a = (BATCHES / f"blind.v8.{stage}.var0.part0.answers.jsonl").read_text(encoding="utf-8").splitlines()
        err = validate_answers(b, a)
        if err:
            print(json.dumps(err[:10])); return 1
        shutil.copy(BATCHES / f"blind.v8.{stage}.var0.part0.answers.jsonl", OUT / f"blind.v8.{stage}.var0.part0.answers.jsonl")
        item = {json.loads(l)["task_id"]: json.loads(l)["input"]["item"]["id"] for l in b[1:]}
        rows, agree = [], 0
        for x in map(json.loads, a):
            sid = item[x["task_id"]]
            got = x["events"][0]["layers"]["agency"]
            ok = got == truth[sid]
            agree += ok
            rows.append({"id": sid, "want": truth[sid], "got": got, "ok": ok, "form": [f["label"] for f in x["events"][0]["blind"]["form"][:3]],
                         "outcome": [f["label"] for f in (x["events"][0]["blind"]["outcome"] or [])[:2]]})
        rep = {"stage": stage, "n": len(rows), "agency_agreement": round(agree / len(rows), 3), "rows": rows}
        (OUT / f"{stage}.agency_check.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n")
        print(json.dumps({k: rep[k] for k in ("n", "agency_agreement")}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
