#!/usr/bin/env python3
"""The training bank, v5 (data/library/bank_v5/AUDIT.md). Batches go to Haiku runners (prompts/RUNNER.md).

lint <bank.jsonl> [--strict]                 faults code can see
write <name> <start> <count>                 writing batches of 25, leaves in a fixed shuffled order
label <name> <answers...>                    labelling batches from writing answers that pass
check <batch> <answers>                      one error per line, or ok
assemble <name>                              bank.jsonl from every checked labelling answer of <name>
"""
from __future__ import annotations

import collections
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lifeimage import bank_v5 as b  # noqa: E402


DIR = ROOT / "data/library/bank_v5"
BATCHES = DIR / "batches"
LEAF_SOURCE = ROOT / "data/library/li144/bank_events_enriched.jsonl"


def load_graph() -> b.Graph:
    return b.Graph(json.loads((ROOT / "data/library/local_loop/bf_domain_graph_v1.json").read_text(encoding="utf-8")))


def jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def leaf_order() -> list[str]:
    return sorted({r["domain_id"] for r in jsonl(LEAF_SOURCE)}, key=lambda x: hashlib.sha256(x.encode()).hexdigest())


def save_batches(name: str, kind: str, tasks: list[dict]) -> list[str]:
    BATCHES.mkdir(parents=True, exist_ok=True)
    header = {"kind": "header", "task_type": kind, "model": "haiku", "prompt_version": "v1", "prefix": (ROOT / f"prompts/{kind}.v1.md").read_text(encoding="utf-8")}
    out = []
    for i in range(0, len(tasks), 25):
        p = BATCHES / f"{name}.{kind}.{i // 25:03d}.jsonl"
        p.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in [header, *tasks[i : i + 25]]), encoding="utf-8")
        out.append(str(p.relative_to(ROOT)))
    return out


def task(kind: str, key: str, payload: dict, verdict: str) -> dict:
    h = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]
    return {"kind": "task", "task_id": f"{kind}:{key}", "task_type": kind, "prompt_version": "v1", "input_hash": h, "variant": 0, "k": 1, "input": payload, "allowed_verdicts": [verdict]}


def write_tasks(start: int, count: int) -> list[dict]:
    graph, order = load_graph(), leaf_order()
    out = []
    for i in range(start, start + count):
        leaf, k = order[i % len(order)], i // len(order)
        out.append(task("bank_write", f"{leaf}.{k}", {"leaf_id": leaf, "topic": graph.nodes[leaf]["label"], "spec": b.spec(leaf, k)}, "written"))
    return out


def check(batch: Path, answers: Path) -> list[str]:
    """Errors by task; an answer with none is usable."""
    graph = load_graph()
    tasks = {t["task_id"]: t for t in jsonl(batch) if t["kind"] == "task"}
    got = {}
    for n, line in enumerate(answers.read_text(encoding="utf-8").splitlines()):
        try:
            a = json.loads(line)
            got[a["task_id"]] = a
        except (ValueError, KeyError, TypeError):
            return [f"line {n + 1}: not a JSON answer"]
    errors = []
    for tid, t in tasks.items():
        a = got.get(tid)
        if a is None:
            errors.append(f"{tid}: missing")
        else:
            errors += [f"{tid}: {f}" for f in faults_of(t, a, graph)]
    return errors


def faults_of(t: dict, a: dict, graph: b.Graph) -> list[str]:
    if a.get("input_hash") != t["input_hash"] or a.get("verdict") not in t["allowed_verdicts"]:
        return ["header"]
    inp = t["input"]
    if t["task_type"] == "bank_write":
        s, f = str(a.get("statement") or ""), str(a.get("focus") or "")
        if not f or f not in s.split() and f not in s:
            return ["focus"]
        return b.lint_statement(s, inp["spec"], inp["topic"])
    offered = {c["id"] for c in inp["candidates"]}
    named = [d for x in a.get("acts") or [] for r in b.RELATIONS for d in (x.get("relations") or {}).get(r, [])]
    if any(d not in offered for d in named):
        return ["id_not_offered"]
    return sorted(set(b.lint_entry({"statement": inp["statement"], "life_stage": a.get("life_stage"), "acts": a.get("acts")}, graph)))


def passing(batch: Path, answers: Path) -> list[tuple[dict, dict]]:
    bad = {e.split(": ")[0] for e in check(batch, answers)}
    got = {a["task_id"]: a for a in jsonl(answers)}
    return [(t, got[t["task_id"]]) for t in jsonl(batch) if t["kind"] == "task" and t["task_id"] in got and t["task_id"] not in bad]


def label_tasks(pairs: list[tuple[dict, dict]]) -> list[dict]:
    shortlist = b.Shortlist(load_graph())
    out = []
    for t, a in pairs:
        leaf = t["input"]["leaf_id"]
        key = t["task_id"].split(":", 1)[1]
        out.append(task("bank_label", key, {"statement": a["statement"], "focus": a["focus"], "candidates": shortlist.candidates(a["statement"], leaf)}, "labelled"))
    return out


def answers_of(batch: Path) -> Path:
    return batch.with_name(batch.name.replace(".jsonl", ".answers.jsonl"))


def assemble(name: str) -> int:
    graph, rows = load_graph(), []
    for batch in sorted(BATCHES.glob(f"{name}.bank_label.???.jsonl")):
        if not answers_of(batch).exists():
            continue
        for t, a in passing(batch, answers_of(batch)):
            key = t["task_id"].split(":", 1)[1]
            acts = [{**x, "chains": {r: [b.chain(d, graph) for d in x["relations"].get(r, [])] for r in b.RELATIONS}} for x in a["acts"]]
            rows.append({"id": f"v5.{key}", "statement": t["input"]["statement"], "focus": t["input"]["focus"], "leaf_id": key.rsplit(".", 1)[0], "life_stage": a["life_stage"], "acts": acts})
    path = DIR / "bank.jsonl"
    have = {r["id"]: r for r in (jsonl(path) if path.exists() else [])}
    have.update({r["id"]: r for r in rows})
    path.write_text("".join(json.dumps(have[k], ensure_ascii=False) + "\n" for k in sorted(have)), encoding="utf-8")
    return len(have)


def report(path: Path) -> dict:
    graph = load_graph()
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    for r in rows:
        did = r.get("leaf_id") or r.get("domain_id")
        r.setdefault("leaf_label", (graph.nodes.get(did) or {}).get("label"))
    rep = b.lint_bank(rows)
    faults: collections.Counter = collections.Counter()
    if rows and "acts" in rows[0]:
        for r in rows:
            faults.update(set(b.lint_entry(r, graph)))
    rep["entry_faults"] = dict(faults)
    return rep


def main(argv: list[str]) -> int:
    cmd = argv[0]
    if cmd == "write":
        print("\n".join(save_batches(argv[1], "bank_write", write_tasks(int(argv[2]), int(argv[3])))))
        return 0
    if cmd == "label":
        pairs = [p for a in argv[2:] for p in passing(Path(a.replace(".answers.jsonl", ".jsonl")), Path(a))]
        print("\n".join(save_batches(argv[1], "bank_label", label_tasks(pairs))))
        return 0
    if cmd == "check":
        errors = check(Path(argv[1]), Path(argv[2]))
        print("\n".join(errors) or "ok")
        return 1 if errors else 0
    if cmd == "assemble":
        print(assemble(argv[1]))
        return 0
    rep = report(Path(argv[1]))
    bad = bool(rep["duplicates"] or rep["openings_over_limit"] or rep["entry_faults"])
    print(json.dumps({**rep, "duplicates": len(rep["duplicates"]), "leaf_named": len(rep["leaf_named"])}, indent=1, sort_keys=True))
    return 1 if bad and "--strict" in argv else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
