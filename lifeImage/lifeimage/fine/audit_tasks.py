"""`fine_audit.v1` micro-tasks (LI.84): the borderline items of the fine audit put to runners, and the ingest of their verdicts.

Four questions, one prompt (`prompts/fine_audit.v1.md`), 25 tasks per batch file (`prompts/RUNNER.md`):

- `prune`: is this fine domain irrelevant to human life (historical, fictional, an honour or title, a record class)? verdicts `prune`, `keep`.
- `reparent`: which coarse field should this fine domain sit under? verdicts `reparent:<field id>` (the candidates), `keep_provisional`, `prune`.
- `merge`: do these two fine domains (or this fine domain and the coarse field it restates) name one thing? verdicts `merge_into:<id>` (either), `keep_separate`.
- `merge_coarse`: the same for two coarse fields from the 53 duplicate candidates of `weak_assoc.duplicate_candidates`.

Beside the borderline items the batches carry two samples that the runner cannot tell apart from them: a check sample of the mechanical outcomes (does the runner agree
with a prune, a resolved parent or an identical-name merge?) and a recall probe (domains the rules left alone: how many does the runner prune?). The manifest
(`fine_audit.v1.manifest.json`) records each task's role and proposal; the runner never sees it.

Gaming: a runner can answer `prune` everywhere to look decisive; the probe (rule-clean, Wikidata-only, no support) and the check sample measure the base rate of its pruning, and
`keep` is always allowed. A verdict can only name a candidate on the task's own list (`reparent:`, `merge_into:`).
"""
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from ..canonical import canonical_json, content_hash
from ..governed import governed
from .audit import card_sources, support_of, upstream_ids
from .audit_draft import CLASS_OF_PRUNE, mechanical_outcomes

ROOT = Path(__file__).resolve().parent.parent.parent
TASK = "fine_audit"
VERSION = 1
MAX_TASKS = 25
PROBE_SIZE = 50
KIND_ORDER = ("prune", "reparent", "merge", "merge_coarse")
MAX_CANDIDATES = 6


def _read_prefix(prompts_dir=None):
    return ((Path(prompts_dir) if prompts_dir else ROOT / "prompts") / f"{TASK}.v{VERSION}.md").read_text(encoding="utf-8")


def _hash_rank(tag, key):
    return hashlib.sha256(f"{tag}|{key}".encode()).hexdigest()


def _view(card, sup, coarse):
    out = {"id": card["id"], "label": card["label"], "description": card.get("description", "")[:240], "level": card.get("level", "fine"),
           "sources": sorted(card_sources(card)), "parents": [{"id": p, "label": coarse[p]["label"] if p in coarse else p} for p in upstream_ids(card)]}
    if card.get("level", "fine") == "fine":
        out["support"] = support_of(sup, card["id"])
        out["anchors"] = [{"source": a["source"], "label": a["label"]} for a in card.get("anchors", [])][:2]
    return out


def _field_view(cid, coarse, kids, by):
    c = coarse[cid]
    sibs = [by[k]["label"] for k in kids.get(cid, [])[:4] if k in by]
    return {"id": cid, "label": c["label"], "description": c.get("description", "")[:160], "level": "coarse", "example_children": sibs}


def _flag_view(flags, keep=lambda f: True):
    return [{"rule": f["rule"], "evidence": f["evidence"]} for f in flags if f["severity"] != "info" and keep(f)]


def _task(kind, key, inp, verdicts, role, proposal=None):
    h = content_hash(inp)
    return {"kind": "task", "task_id": f"{h[:16]}-v0", "task_type": TASK, "prompt_version": VERSION, "input_hash": h, "variant": 0, "k": 1, "input": inp, "allowed_verdicts": verdicts,
            "_meta": {"role": role, "question": kind, "key": key, "proposal": proposal}}


def _reparent_task(card, d, coarse, kids, by, sup, role, proposal=None):
    cands = [r["field"] for r in d.get("parent_candidates", [])]
    cands += [l["id"] for l in card["links"] if l["rel"] == "overlap" and l["id"].startswith("c.") and l["id"] not in cands]
    cands = [c for c in cands if c in coarse][:MAX_CANDIDATES]
    if proposal and proposal.split(":", 1)[1] not in cands:
        cands = [proposal.split(":", 1)[1]] + cands[:MAX_CANDIDATES - 1]
    ev = {r["field"]: r for r in d.get("parent_candidates", [])}
    cviews = []
    for c in sorted(cands):
        v = _field_view(c, coarse, kids, by)
        if c in ev:
            v["evidence"] = {"name": ev[c]["name"], "sibling": ev[c]["sibling"], "events_together": ev[c]["cooc"]}
        cviews.append(v)
    inp = {"question": "reparent", "domain": _view(card, sup, coarse), "flags": _flag_view(d["flags"], lambda f: f["rule"].startswith("parent.")), "candidates": cviews}
    verdicts = [f"reparent:{c}" for c in sorted(cands)] + ["keep_provisional", "prune"]
    return _task("reparent", card["id"], inp, verdicts, role, proposal)


def _prune_task(card, d, coarse, kids, by, sup, role, proposal=None):
    """The card and its neighbours only: the rule evidence stays out of the input, so a runner is not anchored by the flag (and a probe looks like any other task)."""
    ups = [p for p in upstream_ids(card) if p in coarse][:2]
    sibs = [by[k]["label"] for p in ups for k in kids.get(p, []) if k != card["id"] and k in by][:6]
    inp = {"question": "prune", "domain": _view(card, sup, coarse), "sibling_labels": sibs}
    return _task("prune", card["id"], inp, ["prune", "keep"], role, proposal)


def build_tasks(cards, coarse, audit, sup, check_share=None):
    """[task dict with `_meta`] in batch order: borderline items, then the check sample of the mechanical outcomes, then the recall probe."""
    share = governed("fineaudit.check_share") if check_share is None else check_share
    by = {c["id"]: c for c in cards}
    dom = audit["domains"]
    kids = audit["granularity"]["children"]
    pruned, merged, reparent, _ = mechanical_outcomes(audit)
    tasks = []
    for c in cards:
        d = dom[c["id"]]
        if d["verdict"] != "review":
            continue
        if any(f["severity"] == "review" and f["class"] in CLASS_OF_PRUNE for f in d["flags"]):
            tasks.append(_prune_task(c, d, coarse, kids, by, sup, "borderline"))
        if any(f["rule"].startswith("parent.") for f in d["flags"]) and d["resolution"] is None:
            tasks.append(_reparent_task(c, d, coarse, kids, by, sup, "borderline"))
    for r in audit["duplicates"]["fine_pairs"]:
        if r["identical"] or r["keep"] in pruned or r["absorb"] in pruned:
            continue
        a, b = by[r["keep"]], by[r["absorb"]]
        inp = {"question": "merge", "a": _view(a, sup, coarse), "b": _view(b, sup, coarse), "evidence": {"label_word_jaccard": r["jaccard"], "shared_field": r["field"]}}
        tasks.append(_task("merge", f"{a['id']}|{b['id']}", inp, [f"merge_into:{a['id']}", f"merge_into:{b['id']}", "keep_separate"], "borderline"))
    for r in audit["duplicates"]["restates_coarse"]:
        if r["fine"] in pruned:
            continue
        f = by[r["fine"]]
        inp = {"question": "merge", "a": _view(f, sup, coarse), "b": _field_view(r["field"], coarse, kids, by), "evidence": {"label_word_jaccard": r["jaccard"], "note": "b is a coarse field"}}
        tasks.append(_task("merge", f"{f['id']}|{r['field']}", inp, [f"merge_into:{r['field']}", "keep_separate"], "borderline"))
    for r in audit["coarse_merge_proposals"]:
        a, b = r["a"], r["b"]
        ev = {k: r[k] for k in ("shared_anchors", "label_jaccard", "description_jaccard")}
        inp = {"question": "merge_coarse", "a": _field_view(a, coarse, kids, by), "b": _field_view(b, coarse, kids, by), "evidence": ev}
        tasks.append(_task("merge_coarse", f"{a}|{b}", inp, [f"merge_into:{a}", f"merge_into:{b}", "keep_separate"], "borderline"))
    # check sample of the mechanical outcomes (at least one per kind)
    def draw(items, tag):
        items = sorted(items, key=lambda x: _hash_rank(tag, x))
        return items[:max(1, round(len(items) * share))] if items else []
    for i in draw(sorted(pruned), "prune"):
        tasks.append(_prune_task(by[i], dom[i], coarse, kids, by, sup, "check", "prune"))
    for i in draw(sorted(reparent), "reparent"):
        tasks.append(_reparent_task(by[i], dom[i], coarse, kids, by, sup, "check", f"reparent:{reparent[i]['field']}"))
    for i in draw(sorted(merged), "merge"):
        k = merged[i]
        inp = {"question": "merge", "a": _view(by[k], sup, coarse), "b": _view(by[i], sup, coarse), "evidence": {"label_word_jaccard": 1.0}}
        tasks.append(_task("merge", f"{k}|{i}", inp, [f"merge_into:{k}", f"merge_into:{i}", "keep_separate"], "check", f"merge_into:{k}"))
    # recall probe: rule-clean, Wikidata-only, no support (the weakest provenance the rules leave alone)
    clean = [c["id"] for c in cards if dom[c["id"]]["verdict"] == "keep" and card_sources(c) <= {"wikidata"} and dom[c["id"]]["support"] == 0]
    for i in sorted(clean, key=lambda x: _hash_rank("probe", x))[:PROBE_SIZE]:
        tasks.append(_prune_task(by[i], dom[i], coarse, kids, by, sup, "probe", None))
    seen, out = set(), []
    for t in tasks:  # one task per input (a domain that is borderline and in the check sample twice is asked once)
        if t["task_id"] not in seen:
            seen.add(t["task_id"])
            out.append(t)
    rank = {k: n for n, k in enumerate(KIND_ORDER)}
    role_rank = {"borderline": 0, "check": 1, "probe": 2}
    return sorted(out, key=lambda t: (role_rank[t["_meta"]["role"]], rank[t["_meta"]["question"]], t["_meta"]["key"]))


def build_batches(tasks, model=None, prompts_dir=None, max_tasks=MAX_TASKS):
    """({part: [header, task lines...]}, manifest {task_id: meta}). The runner-facing lines hold no role; the roles live in the manifest. Tasks are shuffled across parts by hash so
    that no batch is all probes or all checks."""
    if model is None:
        from ..membership import MODEL as model
    header = json.dumps({"kind": "header", "task_type": TASK, "model": model, "prompt_version": VERSION, "prefix": _read_prefix(prompts_dir)}, sort_keys=True, ensure_ascii=False)
    order = sorted(tasks, key=lambda t: _hash_rank("order", t["task_id"]))
    manifest = {t["task_id"]: t["_meta"] for t in order}
    lines = [canonical_json({k: v for k, v in t.items() if k != "_meta"}) for t in order]
    return {p // max_tasks: [header] + lines[p:p + max_tasks] for p in range(0, len(lines), max_tasks)}, manifest


def write_batches(parts, manifest, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for p, lines in sorted(parts.items()):
        path = out / f"{TASK}.v{VERSION}.part{p}.jsonl"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        paths.append(path)
    mp = out / f"{TASK}.v{VERSION}.manifest.json"
    mp.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return paths, mp


# ---- ingest ----
def read_answers(batch_dir, answers_dir=None):
    """({task_id: verdict}, errors, missing batch files) over the batches in `batch_dir` that have an `.answers.jsonl` beside them (or in `answers_dir`). Invalid answer files are reported, not read."""
    from ..validate import validate_answers
    verdicts, errors, missing = {}, [], []
    for b in sorted(Path(batch_dir).glob(f"{TASK}.v{VERSION}.part*.jsonl")):
        if b.name.endswith(".answers.jsonl"):
            continue
        a = Path(answers_dir or batch_dir) / b.name.replace(".jsonl", ".answers.jsonl")
        if not a.exists():
            missing.append(b.name)
            continue
        bl, al = b.read_text(encoding="utf-8").splitlines(), a.read_text(encoding="utf-8").splitlines()
        errs = validate_answers(bl, al)
        if errs:
            errors.append(f"{a.name}: " + "; ".join(errs[:3]))
            continue
        for line in al:
            r = json.loads(line)
            verdicts[r["task_id"]] = r["verdict"]
    return verdicts, errors, missing


def decisions_from(verdicts, manifest):
    """({(kind, key): verdict} of the borderline tasks, measures of the check sample and the probe). `kind` for apply_audit is prune, reparent or merge (merge_coarse is reported, not applied: coarse fields are not in the fine draft)."""
    decisions, check, probe, coarse_merges = {}, Counter(), Counter(), {}
    for tid, v in sorted(verdicts.items()):
        m = manifest.get(tid)
        if m is None:
            continue
        if m["role"] == "borderline":
            if m["question"] == "merge_coarse":
                coarse_merges[m["key"]] = v
            else:
                decisions[(m["question"], m["key"])] = v
        elif m["role"] == "check":
            check[f"{m['question']}:{'agree' if v == m['proposal'] else 'disagree'}"] += 1
        elif m["role"] == "probe":
            probe[v] += 1
    return decisions, dict(sorted(check.items())), dict(sorted(probe.items())), coarse_merges
