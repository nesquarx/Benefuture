#!/usr/bin/env python3
"""LI.146 placement judge: runners judge domain placements in the training bank (prompts/placement_judge.v1.md, RUNNER.md).

The labeller chose domains from the extractor's own shortlist, so an embedding check cannot catch a wrong sense; an
independent judge reads the domain's description.

build <picks.jsonl> --name <name>    batches of 25 and a manifest; a pick is {row_id, act_index, slot, domain}
check <batch> <answers>              one error per line, or ok
apply <manifest> [--apply]           replace or remove in place, logged; without --apply only reports
"""
from __future__ import annotations

import argparse
import hashlib
import re
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lifeimage import li146_extractor as ext  # noqa: E402
from lifeimage import li146_step1_parse as step1  # noqa: E402
from lifeimage.canonical import content_hash  # noqa: E402
from lifeimage.validate import validate_answers  # noqa: E402

KIND, VERSION, MODEL, PART = "placement_judge", 2, "haiku", 25  # v2: near-synonyms kept; a broader fit replaces rather than removes
MAX_ALTERNATIVES = 15
SHORTLIST_FIRST = 9  # alternatives taken from the top of the shortlist before the placed domain's family
BATCHES = ROOT / "data/batches"
BANK_DIR = ROOT / "data/library/li146"
LOG = BANK_DIR / "placement_judge_log.jsonl"
QUEUE = BANK_DIR / "relabel_queue.jsonl"


def jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]


def bank_files() -> list[Path]:
    """The training bank, as li146_train_lora reads it."""
    return [BANK_DIR / "neon_bank_li146_v1.jsonl", *sorted(BANK_DIR.glob("samples_*.jsonl"))]


def credential_ids() -> set[str]:
    """Credentials are not domains (LI.146(e)), so they are never offered."""
    return {str(r["id"]) for r in jsonl(BANK_DIR / "credential_node_map.jsonl")}


LEXICAL_FIRST = 4  # domains whose label shares a word stem with the span: the embedder can miss the plain word (activist -> activism)


def _stems(text: str) -> set[str]:
    return {w[:5] for w in re.findall(r"[a-z]{3,}", text.lower())} - {"the", "and", "with", "for", "from", "that", "this", "which"}


def _lexical(graph: dict[str, Any], span: str) -> list[str]:
    want = _stems(span)
    scored = []
    for n in graph["nodes"]:
        words = _stems(str(n.get("label") or ""))
        hit = len(words & want)
        if hit:
            scored.append((-hit / len(words), str(n["id"])))
    return [d for _, d in sorted(scored)]


def alternatives(graph: dict[str, Any], shortlister: Any, span: str, verb: str, placed: str, *, seed: str,
                 credential_nodes: set[str]) -> list[str]:
    """Up to 15 ids from the span's shortlist and the placed domain's children and siblings, shuffled by `seed`."""
    nodes = {str(n["id"]) for n in graph["nodes"]}
    up = [(str(e["source"]), str(e["target"])) for e in graph["edges"] if e.get("rel") == "upstream"]
    parents = {t for s, t in up if s == placed}
    family = {s for s, t in up if t == placed or t in parents}
    ranked = [c["id"] for c in shortlister.shortlist(span, verb, top_k=len(nodes))]
    rank = {d: i for i, d in enumerate(ranked)}

    def usable(d: str) -> bool:
        region = d.startswith("f.region_") and not placed.startswith("f.region_")
        return d in nodes and d != placed and d not in credential_nodes and not region

    short = [d for d in ranked if usable(d)]
    near = sorted((d for d in family if usable(d)), key=lambda d: (rank.get(d, len(rank)), d))
    lexical = [d for d in _lexical(graph, span) if usable(d)][:LEXICAL_FIRST]
    picked = list(dict.fromkeys(short[:SHORTLIST_FIRST] + lexical + near + short[SHORTLIST_FIRST:]))[:MAX_ALTERNATIVES]
    return sorted(picked, key=lambda d: hashlib.sha256(f"{seed}:{d}".encode()).hexdigest())


def _placed_in(row: dict[str, Any], pick: dict[str, Any]) -> dict[str, Any] | None:
    acts = row.get("acts") or []
    i = int(pick["act_index"])
    if not 0 <= i < len(acts) or pick["domain"] not in ((acts[i].get("relations") or {}).get(pick["slot"]) or []):
        return None
    return acts[i]


def _card(node: dict[str, Any]) -> dict[str, str]:
    return {"id": str(node["id"]), "label": str(node.get("label") or node["id"]), "description": str(node.get("description") or "")}


def _text_hash(row: dict[str, Any]) -> str:
    return hashlib.sha256(str(row.get("text") or "").encode()).hexdigest()[:16]


def build(picks: list[dict[str, Any]], files: list[Path], graph: dict[str, Any], shortlister: Any, out_dir: Path, name: str,
          *, credential_nodes: set[str], variant: int = 0) -> Path:
    """Writes the batches and the manifest that says where each task's placement sits; returns the manifest path."""
    rows: dict[str, list[tuple[Path, dict[str, Any]]]] = {}
    for f in files:
        step1.guard_not_sealed_test(f)
        for row in jsonl(f):
            rows.setdefault(str(row.get("id")), []).append((Path(f), row))
    nodes = {str(n["id"]): n for n in graph["nodes"]}
    tasks, places = [], {}
    for pick in picks:
        where = f"{pick['row_id']} act {pick['act_index']} {pick['slot']} {pick['domain']}"
        found = [(f, r, a) for f, r in rows.get(pick["row_id"], []) if (a := _placed_in(r, pick)) is not None]
        if not found or pick["domain"] not in nodes:
            raise ValueError(f"no such placement in the bank or domain in the graph: {where}")
        file, row, act = found[0]
        seed = f"{where}:{_text_hash(row)}" + (f":v{variant}" if variant else "")  # a variant reorders the alternatives
        offered = alternatives(graph, shortlister, str(act.get("span") or ""), str(act.get("verb") or ""), pick["domain"],
                               seed=seed, credential_nodes=credential_nodes)
        payload = {"paragraph": row.get("text"), "focus": row.get("focus"),
                   "act": {k: act.get(k) for k in ("span", "verb", "agency", "status")}, "slot": pick["slot"],
                   "placed": _card(nodes[pick["domain"]]), "alternatives": [_card(nodes[d]) for d in offered]}
        h = content_hash(payload)
        tid = f"{KIND}:{h[:16]}"
        if tid in places:
            raise ValueError(f"placement picked twice: {where}")
        places[tid] = {"file": str(file), "row_id": pick["row_id"], "act_index": int(pick["act_index"]), "slot": pick["slot"],
                       "domain": pick["domain"], "span": act.get("span"), "text_hash": _text_hash(row)}
        tasks.append({"kind": "task", "task_id": tid, "task_type": KIND, "prompt_version": VERSION, "input_hash": h[:16],
                      "variant": 0, "k": 1, "input": payload,
                      "allowed_verdicts": ["keep", "remove", *[f"replace:{d}" for d in offered]]})
    header = {"kind": "header", "task_type": KIND, "model": MODEL, "prompt_version": VERSION,
              "prefix": (ROOT / f"prompts/{KIND}.v{VERSION}.md").read_text(encoding="utf-8")}
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    names = []
    for i in range(0, len(tasks), PART):
        names.append(f"{KIND}.v{VERSION}.{name}.part{i // PART}.jsonl")
        (out_dir / names[-1]).write_text(
            "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in [header, *tasks[i:i + PART]]), encoding="utf-8")
    manifest = out_dir / f"{KIND}.v{VERSION}.{name}.manifest.json"
    manifest.write_text(json.dumps({"batches": names, "tasks": places}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return manifest


def check(batch: Path, answers: Path) -> list[str]:
    read = lambda p: [x for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()]
    return validate_answers(read(batch), read(answers))


def _good_answers(batch: Path, answers: Path) -> tuple[dict[str, dict[str, Any]], int]:
    """The answers that pass on their own, by task id, and the number of tasks answered badly."""
    lines = [x for x in batch.read_text(encoding="utf-8").splitlines() if x.strip()]
    tasks = {json.loads(x)["task_id"]: x for x in lines[1:]}
    good: dict[str, dict[str, Any]] = {}
    bad: set[str] = set()
    for line in answers.read_text(encoding="utf-8").splitlines():
        try:
            a = json.loads(line)
            tid = a["task_id"]
        except (ValueError, KeyError, TypeError):
            continue
        if tid not in tasks or tid in good or validate_answers([lines[0], tasks[tid]], [line]):
            bad.add(tid)
        else:
            good[tid] = a
    for tid in bad:
        good.pop(tid, None)
    return good, len(bad & set(tasks))


def _edit(act: dict[str, Any], slot: str, old: str, new: str | None) -> None:
    rels = act["relations"]
    held = {d for v in rels.values() for d in v or []}
    if new is None or new in held:
        rels[slot] = [d for d in rels[slot] if d != old]
    else:
        rels[slot] = [new if d == old else d for d in rels[slot]]
    gone = not any(old in (v or []) for v in rels.values())
    for key in ("domain_weights", "domain_confidences"):
        scores = act.get(key)
        if gone and isinstance(scores, dict) and old in scores:
            value = scores.pop(old)
            if new is not None:
                scores.setdefault(new, value)
    if "no_leaf_fits" in act:  # judged on the form, or on the content when there is no form (LABELLING.md)
        act["no_leaf_fits"] = not any(d.startswith("f.") for d in rels.get("form") or rels.get("content") or [])


def apply(manifest: Path, *, write: bool, log: Path = LOG, answers_dir: Path | None = None) -> dict[str, int]:
    """Applies the passing answers of a manifest's batches; with `write` False only counts what would change."""
    manifest = Path(manifest)
    meta = json.loads(manifest.read_text(encoding="utf-8"))
    counts: Counter[str] = Counter()
    todo: dict[str, list[tuple[str, dict[str, Any], dict[str, Any]]]] = {}
    for name in meta["batches"]:
        batch = manifest.parent / name
        answers = Path(answers_dir or manifest.parent) / name.replace(".jsonl", ".answers.jsonl")
        if not answers.exists():
            counts["unanswered"] += len(jsonl(batch)) - 1
            continue
        good, bad = _good_answers(batch, answers)
        counts["invalid"] += bad
        counts["unanswered"] += len(jsonl(batch)) - 1 - len(good) - bad
        for tid, a in good.items():
            todo.setdefault(meta["tasks"][tid]["file"], []).append((tid, meta["tasks"][tid], a))
    entries = []
    for file, items in sorted(todo.items()):
        path = ROOT / file  # an absolute path stays itself
        step1.guard_not_sealed_test(path)
        lines = path.read_text(encoding="utf-8").split("\n")
        rows = {n: json.loads(x) for n, x in enumerate(lines) if x.strip()}
        changed: set[int] = set()
        for tid, place, a in items:
            verdict = a["verdict"]
            new = verdict.partition(":")[2] or None
            result = {"keep": "kept", "remove": "removed"}.get(verdict, "replaced")
            if verdict != "keep":
                hits = [(n, act) for n, r in rows.items()
                        if r.get("id") == place["row_id"] and _text_hash(r) == place["text_hash"]
                        and (act := _placed_in(r, place)) is not None and act.get("span") == place["span"]]
                for n, act in hits:
                    _edit(act, place["slot"], place["domain"], new)
                    changed.add(n)
                if not hits:
                    result = "stale"
            counts[result] += 1
            entries.append({"manifest": manifest.name, "task_id": tid, "file": path.name,
                            **{k: place[k] for k in ("row_id", "act_index", "slot", "domain")},
                            "replacement": new, "result": result, "reason": a["reason"]})
        if write and changed:
            for n in changed:
                lines[n] = json.dumps(rows[n], ensure_ascii=False)
            path.write_text("\n".join(lines), encoding="utf-8")
    if write and entries:
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8") as fh:
            fh.write("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries))
    return {k: counts[k] for k in ("kept", "replaced", "removed", "stale", "invalid", "unanswered")}


def _answers_by_place(manifest: Path) -> dict[tuple, dict[str, Any]]:
    meta = json.loads(Path(manifest).read_text(encoding="utf-8"))
    out = {}
    for name in meta["batches"]:
        batch = Path(manifest).parent / name
        answers_path = batch.with_name(name.replace(".jsonl", ".answers.jsonl"))
        good, _ = _good_answers(batch, answers_path) if answers_path.exists() else ({}, 0)
        for tid, a in good.items():
            place = meta["tasks"][tid]
            out[tuple(place[k] for k in ("row_id", "act_index", "slot", "domain"))] = (batch, a)
    return out


def agree(manifest_a: Path, manifest_b: Path, out_dir: Path) -> dict[str, int]:
    """Answers for run A's batches in which a verdict stands only where run B, on the same placement, gave the same verdict.
    Disagreements become keep (no change) and are written to the relabel queue for judgment."""
    a, b = _answers_by_place(manifest_a), _answers_by_place(manifest_b)
    out_dir.mkdir(parents=True, exist_ok=True)
    per_batch: dict[Path, list[dict[str, Any]]] = {}
    counts: Counter[str] = Counter()
    queue = []
    for place, (batch, ans) in a.items():
        other = b.get(place, (None, None))[1]
        ans = dict(ans)
        if other is None or other["verdict"] != ans["verdict"]:
            counts["disagreed" if other else "unpaired"] += 1
            if other:
                queue.append({"row_id": place[0], "act_index": place[1], "category": "placement_disputed", "span": "",
                              "reason": f"{place[2]} {place[3]}: judges gave {ans['verdict']} and {other['verdict'] if other else 'none'}"})
            ans["verdict"], ans["reason"] = "keep", "Held back because the two runs disagreed on this placement"
        else:
            counts["agreed_" + ans["verdict"].split(":")[0]] += 1
        per_batch.setdefault(batch, []).append(ans)
    for batch, rows in per_batch.items():
        (out_dir / batch.name.replace(".jsonl", ".answers.jsonl")).write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    if queue:
        with QUEUE.open("a", encoding="utf-8") as fh:
            fh.write("".join(json.dumps(q, ensure_ascii=False) + "\n" for q in queue))
    counts["queued"] = len(queue)
    return dict(counts)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("picks", type=Path)
    b.add_argument("--name", required=True)
    b.add_argument("--out", type=Path, default=BATCHES)
    b.add_argument("--graph", type=Path, default=None)
    c = sub.add_parser("check")
    c.add_argument("batch", type=Path)
    c.add_argument("answers", type=Path)
    b.add_argument("--variant", type=int, default=0, help="another order of the alternatives, for an independent second run")
    g = sub.add_parser("agree", help="answers where two runs of the same placements give the same verdict; the rest kept, queued")
    g.add_argument("manifest_a", type=Path)
    g.add_argument("manifest_b", type=Path)
    g.add_argument("out_dir", type=Path)
    p = sub.add_parser("apply")
    p.add_argument("manifest", type=Path)
    p.add_argument("--answers-dir", type=Path)
    p.add_argument("--log", type=Path, default=LOG)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="write the bank and the log")
    mode.add_argument("--dry-run", action="store_true", help="report only (default)")
    args = ap.parse_args(argv)
    if args.cmd == "check":
        errors = check(args.batch, args.answers)
        print("\n".join(errors) or "ok")
        return 1 if errors else 0
    if args.cmd == "agree":
        print(json.dumps(agree(args.manifest_a, args.manifest_b, args.out_dir)))
        return 0
    if args.cmd == "apply":
        print(json.dumps({"written": args.apply, **apply(args.manifest, write=args.apply, log=args.log, answers_dir=args.answers_dir)}))
        return 0
    graph_path = args.graph or (ext.DEFAULT_GRAPH_PATH if ext.DEFAULT_GRAPH_PATH.exists() else ext.DEFAULT_FALLBACK_GRAPH)
    graph = step1.load_domain_graph(graph_path)
    manifest = build(jsonl(args.picks), bank_files(), graph, ext.GraniteShortlister(graph), args.out, args.name,
                     credential_nodes=credential_ids())
    # paths in a committed manifest are relative to lifeImage/
    meta = json.loads(manifest.read_text(encoding="utf-8"))
    for place in meta["tasks"].values():
        place["file"] = str(Path(place["file"]).resolve().relative_to(ROOT))
    manifest.write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("\n".join(str(manifest.parent / n) for n in meta["batches"]))
    print(manifest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
