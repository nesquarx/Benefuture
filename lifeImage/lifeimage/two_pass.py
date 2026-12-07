"""LI.70: two-pass extraction.

Pass 1, blind (`prompts/blind.v1.md`): a runner reads an event, of any detail, and suggests its categories in its own words for each
relation (form, content, outcome, setting) with a fit and a gloss, plus the relational extraction of LI.65. It never sees the domain
set: no domain id appears in the prefix or the input (`validate.validate_blind_answer` rejects any in the answer).

Pass 2, map (`prompts/map.v1.md`): a runner with the domain pack (coarse and fine, aliases, short descriptions) and the pass-1 answer
allocates every blind label to a domain id (exact or synonym, with a match confidence), builds the memberships by the v4 stopping
rule (floor 5) from the matched domains only, and reviews every label that matched nothing: `new_domain_candidate` or `noise`.
Pass 2 reads only validated pass-1 answers, and its input hash includes the pass-1 answer hash. Variant v of pass 2 reads variant v of
pass 1, so the two chains stay independent; the variants of pass 2 differ in pack order, those of pass 1 in the order the relations are
read (the prefix is otherwise one stable text, for cache hits; every variable part is in the task lines).

Pass 2 `map.v2` (LI.70 refined by `data/gold/two_pass_diagnosis.md`, the hybrid): the memberships are built by the v4 rule from the event text over
the whole pack, the blind labels being hints; a label may match several domains (a fine domain and its coarse parent: one `match` entry each), and
a listed domain no label of its relation matched is named in `unlabelled_add`. Synonym logging and the review of unmatched labels stay. `map.v1`
(one label, one domain, memberships from matched domains only) stays reproducible (`MAP_VERSION`, the default; `LATEST_MAP_VERSION` is v2).

The ingest merges the 2 variants (agreement as confidence, escalation on disagreement) into a memberships table, aggregates the synonyms
(blind label to domain, with counts and match confidence) into `data/refinement/synonyms_v1.jsonl` (feeds domain aliases), and writes the
candidate new domains to the refinement log with source `blind_unmatched` (LI.68, LI.69). Candidates and noise never enter memberships.
No model is run here.
"""
import json
import re
from collections import defaultdict
from pathlib import Path

from .canonical import canonical_json, content_hash
from .governed import governed, membership_fit_floor
from .membership import DEFAULT_OUT, MODEL
from .membership_wide import (REFINEMENT_DIR as _MW_REFINEMENT_DIR, calibration_items, calibration_report, merge_item,  # noqa: F401
                              merged_calibration_report, answers_by_item, snippet_items)
from .packs import domain_pack, pack_entries  # noqa: F401
from .refinement import RELS, append_candidates, blind_unmatched_record, log_candidates, read_log, text_hash
from .tasks import DEFAULT_PROMPTS
from .validate import (BLIND_RELS, BLIND_RELS_V4, BLIND_UNKNOWN, ValidationError, blind_refs, domain_ids_in, norm_label, validate_answers,  # noqa: F401
                       validate_blind_answer, validate_map_answer)

ROOT = Path(__file__).resolve().parent.parent
BLIND_TASK, MAP_TASK = "blind", "map"
BLIND_VERSION = MAP_VERSION = 1  # the defaults keep the first versions reproducible
LATEST_BLIND_VERSION = 12  # v12, LI.114: chairing, invigilating and refereeing are producing, a solo performance at an event is producer of it, a purchase is an exchange (participant, a small governed producer weight); v11, LI.104: agency is read at the scale of the event the statement records (a contribution inside a larger production is participation); v10 -- v10, LI.99: any made thing is production (reach is impact), subject cues, taking part is not the fallback; v9, v9, LI.98: the item's `focus` (whose record it is), per-participant agency with one focus participant; v8: v8, LI.92-94: v7 plus `layers.agency` (producer, participant, subject, beneficiary), the common-sense who-did-what rule and chains that reach fields of skill or impact (`prompts/blind.v8.md`); v7: wave-1 freeze: v5 (content, enforced minimum lengths) plus v6's `quantities` block and per-label `basis_hint` (`prompts/blind.v7.md`); v6, LI.75-76: v5 plus a `basis_hint` per competence label, content as what the event engages, exchanges or consumes, list minimums as guidance, a `quantities` block per event (`prompts/blind.v6.md`); v5, LI.74: v4 plus per-event `mode`, declared role/purpose/sub-skill layers (`prompts/blind.v5.md`); v4 (minimum lengths, competence), LI.73: v3's events with minimum list lengths, the actor's own outcomes, a zero-weight `unknown` (`prompts/blind.v4.md`); v1 (fit), v2 (weights, one event), v3 stay reproducible
LATEST_MAP_VERSION = 2  # the hybrid pass 2 (`prompts/map.v2.md`): memberships from the event text, labels as hints
VARIANTS = 2
MAX_TASKS = 50
PILOT_SNIPPETS = 50
REFINEMENT_DIR = _MW_REFINEMENT_DIR
SYNONYMS = ROOT / "data" / "refinement" / "synonyms_v1.jsonl"
TABLE = ROOT / "data" / "events" / "two_pass_memberships_v1.jsonl"
ESCALATIONS = ROOT / "data" / "answers" / "escalations.two_pass.jsonl"
REPORT = ROOT / "data" / "gold" / "two_pass_report.json"


def _versioned(path, version):
    if version == 1:
        return path
    name = path.name
    return path.with_name(name.replace("_v1.", f"_v{version}.") if "_v1." in name else f"{path.stem}.v{version}{path.suffix}")


def table_path(version=MAP_VERSION):
    """The memberships table of a pass-2 prompt version (the v1 table keeps its path)."""
    return _versioned(TABLE, version)


def escalation_path(version=MAP_VERSION):
    return _versioned(ESCALATIONS, version)


def report_path(version=MAP_VERSION):
    return REPORT if version == 1 else REPORT.with_name(f"two_pass_report_v{version}.json")
COARSE_CARDS = ROOT / "data" / "coarse" / "seed_v3.jsonl"
FINE_CARDS = ROOT / "data" / "fine" / "fine_v1.jsonl"
READING_ORDER = {0: ("form", "content", "outcome", "setting"), 1: ("setting", "outcome", "content", "form")}


def _header(task_type, prompt_version, prefix, model):
    return json.dumps({"kind": "header", "task_type": task_type, "model": model, "prompt_version": prompt_version, "prefix": prefix},
                      sort_keys=True, ensure_ascii=False)


def _instructions(task_type, prompt_version, prompts_dir):
    return (Path(prompts_dir) / f"{task_type}.v{prompt_version}.md").read_text(encoding="utf-8").rstrip("\n")


def _parts(lines, max_tasks):
    return {p // max_tasks: lines[p:p + max_tasks] for p in range(0, len(lines), max_tasks)}


def _write(name, task_type, prompt_version, batches, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for (v, p), lines in sorted(batches.items()):
        path = out / f"{task_type}.v{prompt_version}.{name}.var{v}.part{p}.jsonl"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        paths.append(path)
    return paths


# ---- pass 1 ----
PROFILE = ROOT / "data" / "gold" / "profile_statements_v0.jsonl"


def _profile_rows(path=PROFILE):
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def profile_items(path=PROFILE):
    """LI.74: the eight invented profile-like statements (a role, a credential, a plan, a self-assessment; two each) as pilot items. The gold mode is not in the item."""
    return [{"id": r["id"], "text": r["text"]} for r in _profile_rows(path)]


def profile_gold(path=PROFILE):
    """{profile item id: the intended mode}, the gold the `blind.v5` report scores the agents' `mode` against (never part of a task)."""
    return {r["id"]: r["mode"] for r in _profile_rows(path)}


WAVE1_CATALOGUE = ROOT / "data" / "events" / "catalogue_v1.jsonl"


def wave1_items(path=WAVE1_CATALOGUE):
    """The wave-1 development catalogue (`data/events/catalogue_v1.jsonl`, WAVES.md) as pilot items {id, text}: the catalogue id (`w1-<hash>`) and the statement. The held-out
    10% (`catalogue_v1_heldout.jsonl`) is never an item here. Sorted by id, as every batch is."""
    rows = [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
    return sorted(({"id": r["id"], "text": r["text"]} for r in rows), key=lambda i: i["id"])


def pilot_items(prompt_version=None):
    """The pilot item sets: the 32 membership calibration controls and 50 calibration event snippets. From `blind.v5` the controls also hold the eight
    profile statements; the fresh author-categorised items (`label_match.HELD_OUT_FRESH`, LI.75) form their own set `fresh`, so the controls batch stays as the
    runners have it."""
    controls = calibration_items()
    if prompt_version is not None and prompt_version >= 5:
        from .label_match import fresh_items
        controls = controls + profile_items()
    sets = {"controls": controls, "snippets": snippet_items(PILOT_SNIPPETS)}
    if prompt_version is not None and prompt_version >= 5:
        from .label_match import fresh_items
        if fresh_items():
            sets["fresh"] = fresh_items()
    if prompt_version is not None and prompt_version >= 7 and WAVE1_CATALOGUE.exists():
        sets["wave1"] = wave1_items()
    return sets


def blind_prefix(variant, prompt_version=BLIND_VERSION, prompts_dir=DEFAULT_PROMPTS):
    order = ", ".join(READING_ORDER[variant % len(READING_ORDER)])
    keys = "Each event's blind object keeps its four keys." if prompt_version >= 3 else "The answer object keeps its four keys."
    return (f"{_instructions(BLIND_TASK, prompt_version, prompts_dir)}\n\n## Reading order\n\nIn this reading, think through the relations "
            f"in this order: {order}. {keys}\n")


def blind_input(item):
    """The task input; from blind.v9 (LI.98) an item may carry `focus`, whose record the statement is (the narrator or a named person)."""
    it = {"id": item["id"], "text": item["text"]}
    if item.get("focus"):
        it["focus"] = item["focus"]
    return {"item": it}


def build_blind_batches(items, *, variants=VARIANTS, max_tasks=MAX_TASKS, prompt_version=BLIND_VERSION, model=MODEL, prompts_dir=DEFAULT_PROMPTS):
    """{(variant, part): [header, task lines...]}: the header of variant v holds the instructions and the reading order of v (no domain id,
    the same in every part), each part at most `max_tasks` tasks sorted by item id."""
    batches = {}
    for v in range(variants):
        header = _header(BLIND_TASK, prompt_version, blind_prefix(v, prompt_version, prompts_dir), model)
        lines = []
        for it in sorted(items, key=lambda i: i["id"]):
            inp = blind_input(it)
            h = content_hash(inp)
            lines.append(canonical_json({"kind": "task", "task_id": f"{h[:16]}-v{v}", "task_type": BLIND_TASK, "prompt_version": prompt_version,
                                         "input_hash": h, "variant": v, "k": variants, "input": inp, "allowed_verdicts": ["blind"]}))
        for p, chunk in _parts(lines, max_tasks).items():
            batches[(v, p)] = [header] + chunk
    return batches


def write_blind_batches(name, batches, out_dir=DEFAULT_OUT, prompt_version=BLIND_VERSION):
    return _write(name, BLIND_TASK, prompt_version, batches, out_dir)


def pilot_blind_batches(out_dir=DEFAULT_OUT, prompt_version=BLIND_VERSION, sets=None):
    """Write the pass-1 pilot batches (controls, snippets, or the named `sets`; 2 variants; at most 50 per file) of a prompt version; returns the paths."""
    paths = []
    for name, items in pilot_items(prompt_version).items():
        if sets is None or name in sets:
            paths += write_blind_batches(name, build_blind_batches(items, prompt_version=prompt_version), out_dir, prompt_version)
    return paths


# ---- pass 2 ----
def load_domain_cards(coarse=COARSE_CARDS, fine=FINE_CARDS):
    return [json.loads(l) for p in (coarse, fine) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def blind_view(answer):
    """What the mapper sees of a pass-1 answer: the labels per relation with refs `<relation>.<index>`."""
    return {rel: None if answer["blind"][rel] is None else
            [{"ref": f"{rel}.{i}", "label": e["label"], **({"fit": e["fit"]} if "fit" in e else {"weight": e["weight"]}), "gloss": e["gloss"]}
             for i, e in enumerate(answer["blind"][rel])]
            for rel in BLIND_RELS}


def pass1_hash(answer):
    """The hash of what pass 1 produced (its categories and relational extraction), carried in every pass-2 input."""
    return content_hash({"blind": answer["blind"], "relational": answer["relational"]})


def map_prefix(cards, variant, prompt_version=MAP_VERSION, prompts_dir=DEFAULT_PROMPTS):
    return f"{_instructions(MAP_TASK, prompt_version, prompts_dir)}\n\nThe domain pack follows.\n{domain_pack(cards, variant)}"


def build_map_batches(blind_pairs, cards, *, variants=VARIANTS, max_tasks=MAX_TASKS, prompt_version=MAP_VERSION, model=MODEL,
                      prompts_dir=DEFAULT_PROMPTS):
    """{(variant, part): [header, task lines...]} of pass 2 over validated pass-1 answers (`blind_pairs`: (batch, answers) paths; raises
    ValueError on an invalid answer). Variant v reads the pass-1 variant v. The input holds the item, the blind labels, the pass-1 input and
    answer hashes and the pack hash, so a changed pass-1 answer is a different task."""
    got = answers_by_item(blind_pairs)
    phash = content_hash({"pack": domain_pack(cards, 0)})[:16]
    batches = {}
    for v in range(variants):
        header = _header(MAP_TASK, prompt_version, map_prefix(cards, v, prompt_version, prompts_dir), model)
        lines = []
        for key in sorted(got):
            if v not in got[key]:
                raise ValueError(f"{key}: no pass-1 answer from variant {v}")
            text, ans = got[key][v]
            inp = {"item": {"id": key, "text": text}, "blind": blind_view(ans),
                   "pass1": {"input_hash": ans["input_hash"], "answer_hash": pass1_hash(ans)}, "pack": phash}
            h = content_hash(inp)
            lines.append(canonical_json({"kind": "task", "task_id": f"{h[:16]}-v{v}", "task_type": MAP_TASK, "prompt_version": prompt_version,
                                         "input_hash": h, "variant": v, "k": variants, "input": inp, "allowed_verdicts": ["map"]}))
        for p, chunk in _parts(lines, max_tasks).items():
            batches[(v, p)] = [header] + chunk
    return batches


def write_map_batches(name, batches, out_dir=DEFAULT_OUT, prompt_version=MAP_VERSION):
    return _write(name, MAP_TASK, prompt_version, batches, out_dir)


def pilot_map_batches(version=LATEST_MAP_VERSION, out_dir=DEFAULT_OUT, blind_dir=DEFAULT_OUT, cards=None):
    """Write the pass-2 pilot batches (`map.v<version>.{controls,snippets}`, 2 variants, at most 50 per file) from the validated pass-1 answers in
    `blind_dir`; returns the paths. Raises ValueError when a pass-1 answers file is missing."""
    cards = load_domain_cards() if cards is None else cards
    paths = []
    for name in pilot_items():
        pairs = []
        for v in range(VARIANTS):
            bp = Path(blind_dir) / f"{BLIND_TASK}.v{BLIND_VERSION}.{name}.var{v}.part0.jsonl"
            ap = bp.with_name(bp.name.replace(".jsonl", ".answers.jsonl"))
            if not ap.exists():
                raise ValueError(f"pass-1 answers missing: {ap.name}")
            pairs.append((bp, ap))
        paths += write_map_batches(name, build_map_batches(pairs, cards, prompt_version=version), out_dir, version)
    return paths


# ---- merging ----
def merge_blind(key, variant_answers):
    """Merge the variants' pass-1 answers of one item: per relation the labels (normalised, with the mean fit over the variants that gave
    them and the share of variants behind each), the Jaccard agreement of the label sets as confidence, and an escalation only when a
    relation applies in some variants and not in others (label wording differs between runs without disagreement; the domain-level
    disagreement is escalated by the pass-2 merge)."""
    k = len(variant_answers)
    labels, confidence, reasons = {}, {}, []
    for rel in BLIND_RELS:
        per = [a["blind"][rel] for _, a in sorted(variant_answers.items())]
        given = [p for p in per if p]
        if not given:
            labels[rel] = None
            continue
        if len(given) < k:
            reasons.append(f"{rel}: applies in {len(given)} of {k} variants")
        by = defaultdict(list)
        names = {}
        for p in given:
            for e in p:
                n = norm_label(e["label"])
                by[n].append(e["fit"])
                names.setdefault(n, e["label"])
        sets = [{norm_label(e["label"]) for e in p} for p in given]
        union = set().union(*sets)
        jac = len(set.intersection(*sets)) / len(union) if len(given) == k else 0.0
        order = sorted(by, key=lambda n: (-sum(by[n]) / len(by[n]), n))
        labels[rel] = [{"label": names[n], "fit": sum(by[n]) / len(by[n]), "variants": len(by[n])} for n in order]
        confidence[rel] = {"agreement": jac, "labels": {n: len(by[n]) / k for n in order}}
    return {"key": key, "variants": k, "labels": labels, "confidence": confidence, "escalate": bool(reasons), "escalate_reasons": reasons}


# ---- the ledgers: synonyms and candidates ----
def _read_map(pairs):
    """[(task, answer)] over validated (batch, answers) path pairs of pass 2."""
    out = []
    for bp, ap in pairs:
        b = Path(bp).read_text(encoding="utf-8").splitlines()
        a = Path(ap).read_text(encoding="utf-8").splitlines()
        errs = validate_answers(b, a)
        if errs:
            raise ValueError(f"{ap}: {len(errs)} validation errors, first: {errs[0]}")
        tasks = {json.loads(l)["task_id"]: json.loads(l) for l in b[1:]}
        out += [(tasks[json.loads(l)["task_id"]], json.loads(l)) for l in a]
    return out


def synonym_cells(task, answer):
    """{cell: observation} of every matched label of one pass-2 answer. A cell is item, variant, pass-1 answer hash and ref, so reading
    the same answers again changes nothing."""
    item, v, ah = task["input"]["item"]["id"], task["variant"], task["input"]["pass1"]["answer_hash"][:8]
    refs = blind_refs(task)
    out = {}
    for e in answer["labels"]:
        if e["action"] == "match":
            rel, blind = refs[e["ref"]]
            cell = f"{item}|v{v}|{ah}|{e['ref']}" + (f"|{e['domain']}" if answer["prompt_version"] >= 2 else "")  # v2: a label may match several domains
            out[cell] = {"label": norm_label(blind["label"]), "domain": e["domain"], "relation": rel,
                                                  "kind": e["kind"], "match": e["match"], "item": item}
    return out


def update_synonyms(cells, path):
    """Merge observation cells into the synonym log at path: one record per (label, domain) with count, distinct items, kinds, relations
    and mean match confidence, plus its cells (which make a re-read idempotent). Rewritten sorted by label and domain; returns the records."""
    merged = {}
    for r in read_log(path):
        merged.update(r["cells"])
    merged.update(cells)
    groups = defaultdict(dict)
    for c, o in merged.items():
        groups[(o["label"], o["domain"])][c] = o
    recs = []
    for (label, domain), cs in sorted(groups.items()):
        kinds, rels = defaultdict(int), defaultdict(int)
        for o in cs.values():
            kinds[o["kind"]] += 1
            rels[o["relation"]] += 1
        recs.append({"label": label, "domain": domain, "count": len(cs), "items": len({o["item"] for o in cs.values()}),
                     "kinds": dict(sorted(kinds.items())), "relations": dict(sorted(rels.items())),
                     "match_mean": round(sum(o["match"] for o in cs.values()) / len(cs), 4), "cells": dict(sorted(cs.items()))})
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in recs), encoding="utf-8")
    return recs


def blind_candidates(task, answer):
    """Refinement records (source `blind_unmatched`) of the new-domain candidates of one pass-2 answer."""
    refs = blind_refs(task)
    item = task["input"]["item"]
    return [blind_unmatched_record(item["id"], item["text"], task["variant"], answer["prompt_version"], *refs[e["ref"]], e)
            for e in answer["labels"] if e["action"] == "new_domain_candidate"]


def unlabelled_adds(variant_answers):
    """{relation: {domain: share of the variants naming it an `unlabelled_add`}} of one item's pass-2 answers (empty before `map.v2`)."""
    k = len(variant_answers)
    out = {}
    for _, a in sorted(variant_answers.items()):
        for e in a.get("unlabelled_add", []):
            out.setdefault(e["relation"], {}).setdefault(e["domain"], 0)
            out[e["relation"]][e["domain"]] += 1 / k
    return {r: dict(sorted(d.items())) for r, d in sorted(out.items())}


# ---- the ingest ----
def ingest_two_pass(blind_pairs, map_pairs, out_path=TABLE, *, synonyms_path=SYNONYMS, escalation_path=ESCALATIONS, refinement_dir=None,
                    variants=VARIANTS, merge=None):
    """Merge pass 1 and pass 2 answers (path pairs of batch and answers files; every variant of every item) into the table at out_path
    (one row per item: the merged memberships with agreement as confidence, the merged blind labels, the pass-1 relational extraction per
    variant), write the escalations (one record per escalated item), update the synonym log and log the new-domain candidates to the
    refinement log (never into the table). `merge` names the variant merge rule (`membership_wide.MERGE_RULES`, default the support-weighted union). A pass-2 answer built on another pass-1 answer than the one read is refused. Returns the rows."""
    blind = answers_by_item(blind_pairs)
    got = defaultdict(dict)
    cells, cands = {}, []
    for task, ans in _read_map(map_pairs):
        key, v = task["input"]["item"]["id"], task["variant"]
        if key not in blind or v not in blind[key]:
            raise ValueError(f"{key}: pass-2 variant {v} has no pass-1 answer")
        if task["input"]["pass1"]["answer_hash"] != pass1_hash(blind[key][v][1]):
            raise ValueError(f"{key}: pass-2 variant {v} was built on a different pass-1 answer than the one read")
        got[key][v] = (task, ans)
        cells.update(synonym_cells(task, ans))
        cands += blind_candidates(task, ans)
    rows, esc = [], []
    for key in sorted(got):
        per = got[key]
        if len(per) != variants:
            raise ValueError(f"{key}: pass-2 answers from variants {sorted(per)}, expected {variants}")
        text = blind[key][min(per)][0]
        row = merge_item(key, text, {v: a for v, (_, a) in per.items()}, rule=merge)
        mb = merge_blind(key, {v: blind[key][v][1] for v in per})
        row["blind"] = {"labels": mb["labels"], "confidence": mb["confidence"]}
        row["relational"] = {str(v): blind[key][v][1]["relational"] for v in sorted(per)}
        row["pass"] = "two_pass"
        row["map_version"] = next(iter(per.values()))[1]["prompt_version"]
        row["unlabelled_add"] = unlabelled_adds({v: a for v, (_, a) in per.items()})
        row["escalate_reasons"] = row["escalate_reasons"] + [f"blind {r}" for r in mb["escalate_reasons"]]
        row["escalate"] = bool(row["escalate_reasons"])
        rows.append(row)
        if row["escalate"]:
            esc.append({"key": key, "text": text, "reasons": row["escalate_reasons"],
                        "variants": {str(v): {r: a["ranks"][r] for r in RELS} for v, (_, a) in sorted(per.items())}})
    for path, recs in ((out_path, rows), (escalation_path, esc)):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text("".join(canonical_json(r) + "\n" for r in recs), encoding="utf-8")
    update_synonyms(cells, synonyms_path)
    log_candidates(cands, REFINEMENT_DIR if refinement_dir is None else refinement_dir)
    return rows


# ---- the judge ----
def two_pass_report(controls, blind_by_item, map_by_item, *, synonyms, candidates, v4_recall, floor=None, complete_gold=False):
    """Judge the pre-registered predictions (`data/gold/two_pass_predictions.md`). `blind_by_item`, `map_by_item`: {item: {variant: (text,
    answer)}}. Recall of the gold-required domains and precision among judged secondaries come from the v4 calibration judge applied to the
    pass-2 memberships, pooled over the variants (`recall_required`), for each variant (`recall_by_variant`) and for the merged lists
    (`recall_required_merged`, the default merge rule); synonyms are the distinct (label, domain) pairs of kind synonym; candidates the
    distinct proposed new domains of the refinement records of source `blind_unmatched` (every one reviewed non-noise by the mapper); pass-1
    labels are checked structurally; `escalated_controls` counts the controls the merge escalates, `unlabelled_adds` the `unlabelled_add`
    entries of map.v2 answers (0 for map.v1)."""
    floor = membership_fit_floor(4) if floor is None else floor
    rep = calibration_report(controls, map_by_item, floor=floor, prompt_version=4, complete_gold=complete_gold)
    variants = sorted({v for per in map_by_item.values() for v in per})
    by_variant = {}
    for v in variants:
        one = {k: {v: per[v]} for k, per in map_by_item.items() if v in per}
        by_variant[v] = calibration_report(controls, one, floor=floor, prompt_version=4, complete_gold=complete_gold)["recall_required"]
    merged = merged_calibration_report(controls, map_by_item, floor=floor, prompt_version=4, complete_gold=complete_gold)
    cids = {c["id"] for c in controls}
    escalated = sum(1 for k, per in map_by_item.items() if k in cids and len(per) > 1
                    and merge_item(k, "", {v: a for v, (_, a) in per.items()})["escalate"])
    ids = sum(len(domain_ids_in(s)) for per in blind_by_item.values() for _, (_, a) in per.items()
              for s in _strings_of(a))
    syn = {(s["label"], s["domain"]) for s in synonyms if s["kinds"].get("synonym")}
    new = {c["domain"] for c in candidates if c["source"] == "blind_unmatched"}
    answers = [a for per in map_by_item.values() for _, (_, a) in per.items()]
    noise = sum(1 for a in answers for e in a["labels"] if e["action"] == "noise")
    unmatched = sum(1 for a in answers for e in a["labels"] if e["action"] != "match")
    adds = sum(len(a.get("unlabelled_add", [])) for a in answers)
    rec, prec, mrec = rep["recall_required"], rep["precision_judged"], merged["recall_required"]
    out = {
        "recall_required": rec, "recall_by_variant": by_variant, "recall_required_merged": mrec,
        "precision_secondary_merged": merged["precision_secondary"], "padding_single_merged": merged["padding_single"],
        "recall_v4": v4_recall, "precision_judged": prec, "precision_secondary": rep["precision_secondary"],
        "n_unjudged": rep["n_unjudged"], "n_bad": rep["n_bad"], "median_listed": rep["median_listed"],
        "distinct_synonyms": len(syn), "new_domain_candidates": len(new), "noise_labels": noise, "unmatched_labels": unmatched,
        "unlabelled_adds": adds, "escalated_controls": escalated, "controls": len(cids & set(map_by_item)),
        "pass1_domain_ids": ids, "items": len(map_by_item),
        "predictions": {
            "recall_at_least_v4_minus_0.05": rec is not None and rec >= v4_recall - 0.05,
            "recall_each_variant_at_least_0.913": bool(by_variant) and all(r is not None and r >= 0.913 for r in by_variant.values()),
            "recall_merged_at_least_0.926": mrec is not None and mrec >= 0.926,
            "precision_judged_at_least_0.95": prec is not None and prec >= 0.95,
            "escalated_controls_at_most_24_of_32": escalated <= 24,
            "at_least_10_synonyms": len(syn) >= 10,
            "at_least_3_candidates": len(new) >= 3,
            "pass1_labels_never_contain_domain_ids": ids == 0,
        },
    }
    if complete_gold:
        out["padding_single_complete_merged"] = merged["padding_single_complete"]
    return out


def _strings_of(answer):
    from .validate import _strings
    return list(_strings({"blind": answer["blind"], "relational": answer["relational"]}))


# ---- blind.v2 (LI.71): thin lists and the judge of the pre-registered predictions ----
def thin_relations(answer, minimum=None):
    """The relations of a `blind.v2` answer listing fewer than `blind.v2.min_labels` categories (an `unknown` marker is not a category; a null
    outcome lists none)."""
    from .validate import BLIND_UNKNOWN
    minimum = governed("blind.v2.min_labels") if minimum is None else minimum
    return [rel for rel in BLIND_RELS
            if len([e for e in answer["blind"][rel] or [] if norm_label(e["label"]) != BLIND_UNKNOWN]) < minimum]


def _median(xs):
    xs = sorted(xs)
    n = len(xs)
    return None if not n else (xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2)


def blind_v2_report(blind_by_item, judged, *, partial_credit=0.5):
    """Judge `data/gold/blind_v2_predictions.md`. `blind_by_item`: {item: {variant: (text, answer)}} of validated `blind.v2` answers; `judged`:
    [(label_match task, answer)] (empty before the judge has run). Counts are real categories (the `unknown` marker excluded, a null outcome is 0);
    the author-match share of a relation is (match + partial_credit x partial) over the author's labels of that relation, pooled over the two
    author items and the variants; cooking counts the d01 form and content labels containing the word cook."""
    from .validate import BLIND_UNKNOWN
    answers = [(k, v, a) for k, per in sorted(blind_by_item.items()) for v, (_, a) in sorted(per.items())]
    counts = {rel: [len([e for e in a["blind"][rel] or [] if norm_label(e["label"]) != BLIND_UNKNOWN]) for _, _, a in answers] for rel in BLIND_RELS}
    med = {rel: _median(counts[rel]) for rel in ("form", "content", "outcome")}
    present = sum(1 for _, _, a in answers if a["blind"]["outcome"]) / len(answers) if answers else None
    cooking = sum(1 for k, _, a in answers if k == "cal.d01" for rel in ("form", "content") for e in a["blind"][rel] or []
                  if re.search(r"\bcook", e["label"].lower()))
    share, strict = {}, {}
    for rel in BLIND_RELS:
        rows = [a["verdict"] for t, a in judged if t["input"]["relation"] == rel]
        if rows:
            share[rel] = (rows.count("match") + partial_credit * rows.count("partial")) / len(rows)
            strict[rel] = rows.count("match") / len(rows)
    out = {
        "median_labels": med, "outcome_present": present, "cooking_in_d01_form_or_content": cooking,
        "author_match_share": share, "author_match_strict": strict, "n_answers": len(answers), "n_judged": len(judged),
        "thin_answers": sum(1 for _, _, a in answers if thin_relations(a)),
        "setting_unknown": sum(1 for _, _, a in answers if any(norm_label(e["label"]) == BLIND_UNKNOWN for e in a["blind"]["setting"])),
        "predictions": {
            "median_labels_at_least_4": bool(answers) and all(m is not None and m >= 4 for m in med.values()),
            "outcome_present_at_least_0.9": present is not None and present >= 0.9,
            "author_match_at_least_0.6_each_relation": (set(share) == set(BLIND_RELS) and all(x >= 0.6 for x in share.values())) if share else None,
            "no_cooking_in_cal_d01_form_or_content": cooking == 0,
        },
    }
    return out


# ---- blind.v3 (LI.71, LI.72): events, held-out author labels, the quality signals ----
def event_blinds(answer):
    """The `blind` objects of an answer, one per event (a `blind.v2` answer is one event)."""
    return [e["blind"] for e in answer["events"]] if "events" in answer else [answer["blind"]]


def _labels(bl, rel):
    return [e for e in bl[rel] or [] if norm_label(e["label"]) != BLIND_UNKNOWN]


def blind_v3_report(blind_by_item, judged, *, partial_credit=0.5, held_floor=0.6, in_prompt_floor=0.8, ladder_ceiling=0.25, form_median=None):
    """Judge `data/gold/blind_v3_predictions.md`. `blind_by_item`: {item: {variant: (text, answer)}} of validated `blind.v3` answers; `judged`:
    [(label_match task, answer)] (empty before the judge has run). Match share = (match + partial_credit x partial) over the author's labels, pooled
    over the variants. Held-out cells are (item, relation) of `label_match.HELD_OUT` with at least one accepted label; the rejected outcomes
    (`NEGATIVE_LABELS`) are counted apart: produced means a `match` verdict (a `partial` is reported, not counted). A ladder is a list of at least
    `blind.v3.ladder_min_labels` entries in exactly equal weight steps (`validate.equal_step_ladders`); its `share` is over all non-null lists (the facets of
    the pre-registration), and over those of that many entries or more as `share_eligible`."""
    from .label_match import AUTHOR_LABELS, HELD_OUT, NEGATIVE_LABELS
    from .validate import equal_step_ladders
    form_median = governed("blind.v3.min_labels") if form_median is None else form_median
    ladder_min = governed("blind.v3.ladder_min_labels")
    answers = [(k, v, a) for k, per in sorted(blind_by_item.items()) for v, (_, a) in sorted(per.items())]
    events_per = {}
    for k, v, a in answers:
        events_per.setdefault(k, {})[v] = len(a["events"])
    counts = {rel: [len(_labels(bl, rel)) for _, _, a in answers for bl in event_blinds(a)] for rel in BLIND_RELS}
    med = {rel: _median(counts[rel]) for rel in BLIND_RELS}
    lists = [(rel, bl) for _, _, a in answers for bl in event_blinds(a) for rel in BLIND_RELS if bl[rel]]
    ladders = sum(len(equal_step_ladders(bl)) for _, _, a in answers for bl in event_blinds(a))
    eligible = sum(1 for rel, bl in lists if len(bl[rel]) >= ladder_min)
    ladder = {"flagged": ladders, "lists": len(lists), "eligible": eligible, "share": ladders / len(lists) if lists else None,
              "share_eligible": ladders / eligible if eligible else None}

    def credit(rows):
        return (rows.count("match") + partial_credit * rows.count("partial")) / len(rows) if rows else None

    def negative(t):
        return t["input"]["author_label"] in NEGATIVE_LABELS.get(t["input"]["item"]["id"], {}).get(t["input"]["relation"], [])
    held, neg, prompt_rows, strict = {}, {}, [], {}
    for t, a in judged:
        item, rel, lab = t["input"]["item"]["id"], t["input"]["relation"], t["input"]["author_label"]
        if negative(t):
            c = neg.setdefault(item, {}).setdefault(lab, {"match": 0, "partial": 0, "none": 0})
            c[a["verdict"]] += 1
        elif item in HELD_OUT:
            held.setdefault(item, {}).setdefault(rel, []).append(a["verdict"])
        elif item in AUTHOR_LABELS:
            prompt_rows.append(a["verdict"])
    heldout = {k: {rel: credit(rows) for rel, rows in per.items()} for k, per in held.items()}
    heldout_strict = {k: {rel: rows.count("match") / len(rows) for rel, rows in per.items()} for k, per in held.items()}
    cells = [x for per in heldout.values() for x in per.values()]
    maize = events_per.get("cal.m02")
    out = {
        "n_answers": len(answers), "n_judged": len(judged), "events_per_answer": events_per, "median_labels": med, "ladder": ladder,
        "heldout_match": heldout, "heldout_match_strict": heldout_strict, "negatives": neg,
        "in_prompt_match": credit(prompt_rows), "in_prompt_match_strict": prompt_rows.count("match") / len(prompt_rows) if prompt_rows else None,
        "unknown_setting_lists": sum(1 for _, _, a in answers for bl in event_blinds(a) if any(norm_label(e["label"]) == BLIND_UNKNOWN for e in (bl["setting"] or []))),
        "predictions": {
            "heldout_match_at_least_0.6": min(cells) >= held_floor if cells else None,
            "no_rejected_outcome_produced": (not any(c["match"] for per in neg.values() for c in per.values())) if neg else None,
            "maize_split_in_both_variants": (len(maize) >= 2 and all(n >= 2 for n in maize.values())) if maize else None,
            "median_form_labels_at_least_5": med["form"] is not None and med["form"] >= form_median,
            "equal_step_ladders_at_most_25pct": (ladder["share"] <= ladder_ceiling) if ladder["share"] is not None else None,
            "in_prompt_match_at_least_0.8": (credit(prompt_rows) >= in_prompt_floor) if prompt_rows else None,
        },
    }
    return out


# ---- blind.v4 (LI.73): minimum lengths, the actor's own outcomes, a zero-weight `unknown` ----
def competence_form_overlap(bl):
    """The labels a `blind.v4` event lists under both competence and form (the same normalised label; the validator already demands a distinct gloss)."""
    form = {norm_label(e["label"]) for e in bl["form"] or []}
    return [e["label"] for e in bl["competence"] or [] if norm_label(e["label"]) in form]


def blind_v4_report(blind_by_item, judged, *, partial_credit=0.5):
    """Judge `data/gold/blind_v4_predictions.md`: `blind_v3_report`'s measures (held-out and in-prompt match, the rejected outcomes, the maize split, the
    medians of real labels per facet and event) read against the v4 minimums (`blind.v4.min_*`), and the share of facets carrying a `short_reason`
    (over all events times the four facets; at most `blind.v4.short_reason_ceiling`). The held-out claim needs every facet of both items
    (cal.s08 and cal.s04) at 0.6 or more; a missing cell leaves it undecided (None)."""
    from .validate import V4_MINIMUMS
    rep = blind_v3_report(blind_by_item, judged, partial_credit=partial_credit)
    events = [e for per in blind_by_item.values() for _, (_, a) in sorted(per.items()) for e in a["events"]]
    short = sum(len(e.get("short_reason") or {}) for e in events)
    share = short / (len(events) * len(BLIND_RELS_V4)) if events else None
    cells = rep["heldout_match"]
    want = {(k, rel) for k in ("cal.s08", "cal.s04") for rel in BLIND_RELS}
    got = {(k, rel): v for k, per in cells.items() for rel, v in per.items()}
    meds = dict(rep["median_labels"])
    meds["competence"] = _median([len(_labels(e["blind"], "competence")) for e in events])
    rep["median_labels"] = meds
    overlap = sum(1 for e in events if competence_form_overlap(e["blind"])) / len(events) if events else None
    rep["competence_form_overlap_share"] = overlap
    s08 = {}
    for t, a in judged:
        if t["input"]["item"]["id"] == "cal.s08" and t["input"]["relation"] == "competence":
            s08.setdefault(t["variant"], set())
            if a["verdict"] == "match":
                s08[t["variant"]].add(t["input"]["author_label"])
    rep["competence_s08_matched"] = {v: sorted(x) for v, x in sorted(s08.items())}
    p = rep["predictions"]
    for k in ("median_form_labels_at_least_5", "equal_step_ladders_at_most_25pct", "heldout_match_at_least_0.6"):
        p.pop(k, None)
    p["heldout_match_at_least_0.6_each_facet_each_item"] = (all(got[c] >= 0.6 for c in want) if want <= set(got) else None) if got else None
    p["median_labels_at_least_minimum"] = all(meds[rel] is not None and meds[rel] >= governed(key) for rel, key in V4_MINIMUMS.items())
    p["competence_form_overlap_at_most_20pct"] = overlap is not None and overlap <= 0.2
    p["competence_s08_at_least_2_matched_each_variant"] = all(len(x) >= 2 for x in s08.values()) if s08 else None
    p["short_reason_at_most_15pct"] = share is not None and share <= governed("blind.v4.short_reason_ceiling")
    rep["short_reason_share"] = share
    rep["short_reason_facets"] = short
    rep["minimums"] = {rel: governed(key) for rel, key in V4_MINIMUMS.items()}
    rep["setting_unknown_weights_zero"] = all(e["weight"] == 0 for e in (x for ev in events for x in ev["blind"]["setting"] or []) if norm_label(e["label"]) == BLIND_UNKNOWN)
    return rep


# ---- blind.v5 (LI.74): mode, the competence basis, layers, a metric that catches near-copies ----
VALIDATION_TIERS = ("formal", "attested", "claimed", "none")  # the record's validation (LI.74): formal and attested validate; a claim or no record does not
VALIDATED = ("formal", "attested")


def competence_basis(mode, validation, hint=None):
    """LI.74, LI.75: the basis of a competence, assigned by the pipeline and never by the agent's reading: `demonstrated` only when the event is marked `occurred`,
    its record is validated (`formal` or `attested`) and, from `blind.v6`, the competence label's `basis_hint` is `shown`; otherwise `predicted` (a claim, a plan, a
    credential, a role or a self-assessment is predicted competence even when its record is formal; an occurred event nobody validated is predicted until it is; a skill
    an occurred, validated event only implies, such as basketball knowledge from watching a match, is predicted). `validation` None means no validation. `hint` None
    (the `blind.v5` answers, which carry none) keeps the earlier per-event rule: the basis follows the mode and the validation alone."""
    from .validate import BASIS_HINTS, BLIND_MODES
    if mode not in BLIND_MODES:
        raise ValueError(f"mode must be one of {list(BLIND_MODES)}, not {mode!r}")
    validation = "none" if validation is None else validation
    if validation not in VALIDATION_TIERS:
        raise ValueError(f"validation must be one of {list(VALIDATION_TIERS)} or None, not {validation!r}")
    if hint is not None and hint not in BASIS_HINTS:
        raise ValueError(f"hint must be one of {list(BASIS_HINTS)} or None, not {hint!r}")
    return "demonstrated" if mode == "occurred" and validation in VALIDATED and hint != "implied" else "predicted"


NEAR_COPY_JACCARD = 0.6  # a reporting parameter of the overlap metric, not a rule gate: stemmed word sets of two labels overlapping at least this much
_STOP = {"of", "the", "a", "an", "to", "and", "in", "on", "for", "with", "by"}


def _stem(word):
    for suf in ("ing", "ed", "es", "s", "e"):
        if word.endswith(suf) and len(word) - len(suf) >= 2:
            return word[:-len(suf)]
    return word


def _stems(label):
    return {_stem(w) for w in norm_label(label).split() if w not in _STOP}


def competence_form_overlap_detail(bl):
    """The competence labels of a `blind.v4`/`v5` event that copy a form label: `identical` (the same normalised label, as `competence_form_overlap`) and `near`
    (identical, or stemmed word sets with Jaccard at least `NEAR_COPY_JACCARD`: "use of public transport" against "using public transport")."""
    form = [(norm_label(e["label"]), _stems(e["label"])) for e in bl["form"] or []]
    ident, near = [], []
    for e in bl["competence"] or []:
        n, st = norm_label(e["label"]), _stems(e["label"])
        if any(n == fn for fn, _ in form):
            ident.append(e["label"])
            near.append(e["label"])
        elif st and any(fs and len(st & fs) / len(st | fs) >= NEAR_COPY_JACCARD for _, fs in form):
            near.append(e["label"])
    return {"identical": ident, "near": near}


def fresh_basis_agreement(blind_by_item, judged):
    """For each fresh competence label with an author basis, the judgements that found a run label (`match`/`partial`) and whether the basis the pipeline would assign
    that run label (`competence_basis` from its event's mode, the label's `basis_hint` where it carries one, validation `none` and `attested`) equals the author's. Measured
    for `blind.v5` (the basis per event, so disagreement where an occurred event only suggests a competence); a pre-registered prediction of `blind.v6`."""
    from .label_match import HELD_OUT_FRESH
    out = {}
    for t, a in judged:
        item, label = t["input"]["item"]["id"], t["input"]["author_label"]
        want = HELD_OUT_FRESH.get(item, {}).get("competence_basis", {}).get(label)
        if t["input"]["relation"] != "competence" or want is None or a["verdict"] == "none" or a.get("run_ref") is None:
            continue
        ans = blind_by_item[item][t["variant"]][1]
        idx = int(a["run_ref"][1:])
        entries = [(ev, e) for ev in ans["events"] for e in (ev["blind"]["competence"] or []) if norm_label(e["label"]) != BLIND_UNKNOWN]
        ev, entry = entries[idx]
        mode, hint = ev["mode"], entry.get("basis_hint")  # a `blind.v5` label carries no hint: the basis then follows the event's mode alone
        row = out.setdefault(f"{item}:{label}", {"author_basis": want, "judged": 0, "agree_unvalidated": 0, "agree_attested": 0})
        row["judged"] += 1
        row["agree_unvalidated"] += competence_basis(mode, None, hint) == want
        row["agree_attested"] += competence_basis(mode, "attested", hint) == want
    return out


def fresh_short_reason(blind_by_item):
    """Measured (LI.75: list minimums are guidance): over the fresh items' answers, how many events needed a `short_reason`, and for which facets."""
    from .label_match import HELD_OUT_FRESH
    events = [e for k, per in blind_by_item.items() if k in HELD_OUT_FRESH for _, (_, a) in per.items() for e in a["events"]]
    facets = {}
    for e in events:
        for rel in e.get("short_reason") or {}:
            facets[rel] = facets.get(rel, 0) + 1
    return {"events": len(events), "events_with_short_reason": sum(1 for e in events if e.get("short_reason")), "facets": dict(sorted(facets.items()))}


def blind_v5_report(blind_by_item, judged, *, partial_credit=0.5):
    """Judge `data/gold/blind_v5_predictions.md`: `blind_v4_report`'s measures with the v5 thresholds. Development set (`label_match.DEVELOPMENT_ITEMS`: the commuter
    cal.s08 and the ballot cal.s04) cells against commuter form 0.7 and competence 0.5, ballot every facet 0.6; the fresh author items (`HELD_OUT_FRESH`) apart, undecided
    while the slot is empty; the rejected outcomes judged on `match` or `partial` (at most 1 of the 4 judgements); the in-prompt match at 0.85; the mode of each profile
    statement against its gold (an answer is correct when every one of its events carries the gold mode); and the competence/form overlap as a number over events
    (identical labels, the pre-registered line) with the label-level shares and the near-copies reported beside it."""
    from .label_match import HELD_OUT_FRESH, NEGATIVE_LABELS
    rep = blind_v4_report(blind_by_item, judged, partial_credit=partial_credit)
    p = rep["predictions"]
    for k in ("no_rejected_outcome_produced", "in_prompt_match_at_least_0.8", "heldout_match_at_least_0.6_each_facet_each_item",
              "competence_s08_at_least_2_matched_each_variant"):
        p.pop(k, None)
    answers = [(k, v, a) for k, per in sorted(blind_by_item.items()) for v, (_, a) in sorted(per.items())]
    events = [e for _, _, a in answers for e in a["events"]]
    heldout = rep["heldout_match"]
    cell = lambda item, rel: heldout.get(item, {}).get(rel)
    p["commuter_form_at_least_0.7"] = None if cell("cal.s08", "form") is None else cell("cal.s08", "form") >= 0.7
    p["commuter_competence_at_least_0.5"] = None if cell("cal.s08", "competence") is None else cell("cal.s08", "competence") >= 0.5
    ballot = [cell("cal.s04", r) for r in BLIND_RELS]
    p["ballot_all_facets_at_least_0.6"] = None if any(x is None for x in ballot) else all(x >= 0.6 for x in ballot)
    credit = (rep["in_prompt_match"])
    p["in_prompt_match_at_least_0.85"] = None if credit is None else credit >= 0.85
    # rejected outcomes: match or partial both count against the run
    bad = total = 0
    for t, a in judged:
        if t["input"]["author_label"] in NEGATIVE_LABELS.get(t["input"]["item"]["id"], {}).get(t["input"]["relation"], []):
            total += 1
            bad += a["verdict"] in ("match", "partial")
    rep["negatives_judged"] = {"judgements": total, "match_or_partial": bad}
    p["rejected_outcomes_bad_at_most_1_of_4"] = None if not total else bad / total <= 0.25
    # fresh author items, apart from the development set
    fresh = {}
    for t, a in judged:
        item = t["input"]["item"]["id"]
        if item in HELD_OUT_FRESH:
            fresh.setdefault(item, {}).setdefault(t["input"]["relation"], []).append(a["verdict"])
    rep["heldout_fresh"] = {k: {rel: (rows.count("match") + partial_credit * rows.count("partial")) / len(rows) for rel, rows in per.items()} for k, per in fresh.items()}
    cells = [x for per in rep["heldout_fresh"].values() for x in per.values()]
    p["fresh_held_out_at_least_0.6"] = None if not cells else min(cells) >= 0.6
    rep["fresh_basis_agreement"] = fresh_basis_agreement(blind_by_item, judged)
    rep["fresh_short_reason"] = fresh_short_reason(blind_by_item)
    # mode of the profile statements; the modes elsewhere are reported
    gold = profile_gold()
    prof = [(k, a) for k, _, a in answers if k in gold]
    ok = sum(1 for k, a in prof if all(e["mode"] == gold[k] for e in a["events"]))
    rep["mode_profile"] = {"correct": ok, "total": len(prof), "share": ok / len(prof)} if prof else {"correct": 0, "total": 0, "share": None}
    p["mode_correct_at_least_90pct_of_profile"] = None if not prof else ok / len(prof) >= 0.9
    other = {}
    for k, _, a in answers:
        if k not in gold:
            for e in a["events"]:
                other[e["mode"]] = other.get(e["mode"], 0) + 1
    rep["mode_counts_other_items"] = dict(sorted(other.items()))
    # competence/form overlap: a number over events (always, when there are events), the near-copies beside it
    details = [competence_form_overlap_detail(e["blind"]) for e in events]
    n_comp = sum(len(_labels(e["blind"], "competence")) for e in events)
    ne = len(events)
    ov = {"events": ne, "events_identical": sum(1 for d in details if d["identical"]), "events_near": sum(1 for d in details if d["near"]),
          "labels": n_comp, "labels_identical": sum(len(d["identical"]) for d in details), "labels_near": sum(len(d["near"]) for d in details)}
    ov["share_events_identical"] = ov["events_identical"] / ne if ne else None
    ov["share_events_near"] = ov["events_near"] / ne if ne else None
    ov["share_labels_identical"] = ov["labels_identical"] / n_comp if n_comp else None
    ov["share_labels_near"] = ov["labels_near"] / n_comp if n_comp else None
    rep["competence_form_overlap"] = ov
    rep["competence_form_overlap_share"] = ov["share_events_identical"]
    p["competence_form_overlap_at_most_20pct"] = None if ov["share_events_identical"] is None else ov["share_events_identical"] <= 0.2
    # layers declared none
    rep["layers_none"] = {k: sum(1 for e in events if isinstance(e["layers"][k], dict)) for k in ("role", "purpose", "sub_skill")}
    rep["layers_none"]["events"] = ne
    return rep


# ---- blind.v6 (LI.75, LI.76): content as engaged things, a basis per competence label, guidance lengths, stated quantities ----
_NUMBER_WORDS = ("one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|"
                 "sixty|seventy|eighty|ninety|hundred|thousand|million|dozen|half|couple")
_TIME_WORDS = "seconds?|minutes?|hours?|days?|weeks?|months?|years?|decades?|centuries|century|generations?"
_MONEY_WORDS = "euros?|dollars?|pounds?|cents?|yen|francs?|rupees?|pesos?|usd|eur|gbp|jpy"
_STATED = re.compile(
    rf"\d|\b(?:{_NUMBER_WORDS})\b|\b(?:{_TIME_WORDS})\b|\b(?:{_MONEY_WORDS})\b|\bfree(?: of charge)?\b"
    r"|\b(?:daily|weekly|monthly|yearly|annual|annually|hourly|nightly|once|twice|thrice)\b|\bevery\s+\w+", re.I)


def states_quantity(text):
    """Whether a statement states a duration, an amount or a repetition in words (a digit, a number word, a time or money word, `free`, a recurrence word, `every ...`).
    A deterministic detector, the pre-registered operationalisation of "an event with a stated duration or amount" (`data/gold/blind_v6_predictions.md`); it
    over-counts (a second helping) rather than miss a stated quantity."""
    return bool(_STATED.search(text))


def quantities_present(q):
    """Whether an event's `quantities` block holds something: a duration, a cost, a recurrence or a repetition count other than `unknown`."""
    ts, cn = q["timespan"], q["counts"]
    return bool(ts["duration"] is not None or q["costs"] or ts["recurrence"] is not None or cn["entity"] != "unknown")


def list_lengths(events):
    """LI.75: the minimum list lengths are guidance, so they are measured: per facet the median of real labels over the events (a null list has 0), the events below the
    former `blind.v4` minimum (`validate.V4_MINIMUMS`) and their share."""
    from .validate import V4_MINIMUMS
    n = len(events)
    counts = {rel: [len(_labels(e["blind"], rel)) for e in events] for rel in V4_MINIMUMS}
    below = {rel: sum(1 for c in cs if c < governed(V4_MINIMUMS[rel])) for rel, cs in counts.items()}
    return {"events": n, "median": {rel: _median(cs) for rel, cs in counts.items()}, "below_former_minimum": below,
            "share_below_former_minimum": {rel: (below[rel] / n if n else None) for rel in V4_MINIMUMS}}


def blind_v6_report(blind_by_item, judged, *, partial_credit=0.5, stated_floor=0.9, fresh_floor=0.6):
    """Judge `data/gold/blind_v6_predictions.md` (five lines). `blind_by_item`, `judged` as for `blind_v5_report`, whose measures are kept as reported, not registered
    (`reference_checks` holds its checks; the lines of v5 are no longer predictions). The five: fresh content at `fresh_floor` on each fresh item with an author
    content list; fresh form and setting at `fresh_floor` in every cell; `quantities` present (`quantities_present`) on at least `stated_floor` of the events whose text or
    (for a single-event answer) statement states a duration or an amount (`states_quantity`); `counts.world` null on every event; the basis the pipeline assigns the two
    basketball competence labels (event mode, the label's `basis_hint`, validation attested) equal to the author's on every judged match or partial. A line is None when
    the data to decide it is absent."""
    from .label_match import HELD_OUT_FRESH
    rep = blind_v5_report(blind_by_item, judged, partial_credit=partial_credit)
    rep["reference_checks"] = rep.pop("predictions")
    answers = [(k, v, a) for k, per in sorted(blind_by_item.items()) for v, (_, a) in sorted(per.items())]
    events = [e for _, _, a in answers for e in a["events"]]
    fresh = rep["heldout_fresh"]
    want = {k for k, d in HELD_OUT_FRESH.items() if d.get("content")}
    content = [fresh[k]["content"] for k in sorted(want) if k in fresh and "content" in fresh[k]]
    form_set = [fresh[k][r] for k in sorted(fresh) for r in ("form", "setting") if r in fresh[k]]
    forms_expected = {(k, r) for k, d in HELD_OUT_FRESH.items() for r in ("form", "setting") if d.get(r)}
    forms_have = {(k, r) for k in fresh for r in ("form", "setting") if r in fresh[k]}
    stated = present = world = with_duration = with_costs = with_recurrence = 0
    for k, per in sorted(blind_by_item.items()):
        for v, (text, a) in sorted(per.items()):
            for e in a["events"]:
                q = e["quantities"]
                world += q["counts"]["world"] is not None
                with_duration += q["timespan"]["duration"] is not None
                with_costs += bool(q["costs"])
                with_recurrence += q["timespan"]["recurrence"] is not None
                if states_quantity(e["text"]) or (len(a["events"]) == 1 and states_quantity(text)):
                    stated += 1
                    present += quantities_present(q)
    rep["quantities"] = {"events": len(events), "stated": stated, "stated_with_quantities": present, "share_stated": present / stated if stated else None,
                         "with_duration": with_duration, "with_costs": with_costs, "with_recurrence": with_recurrence, "world_filled": world}
    basis = {k: v for k, v in rep["fresh_basis_agreement"].items() if k in ("fresh.f03:basketball knowledge", "fresh.f03:friendly social interaction")}
    rep["list_lengths"] = list_lengths(events)
    rep["predictions"] = {
        "fresh_content_at_least_0.6_each_item": None if not want or len(content) < len(want) else all(x >= fresh_floor for x in content),
        "fresh_form_and_setting_at_least_0.6": None if not forms_expected or not forms_expected <= forms_have else all(x >= fresh_floor for x in form_set),
        "quantities_present_on_90pct_of_stated": None if not stated else present / stated >= stated_floor,
        "world_null_everywhere": None if not events else world == 0,
        "basketball_basis_agrees_with_author_under_attested": (None if len(basis) < 2 else all(r["judged"] > 0 and r["agree_attested"] == r["judged"] for r in basis.values())),
    }
    return rep
