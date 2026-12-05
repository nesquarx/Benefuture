"""LI.78: the recursive generation loop toward a world match (design and builders; no model is run here). See `data/events/LOOP.md`.

One round:
  1. coverage: statements mapped to each domain (coarse fields, fine domains, leaf candidates);
  2. generation orders: for every domain with fewer than `loop.min_statements` statements, a task asking for 3 to 5 typical statements, `loop.domains_per_batch` domains
     per task and one task per batch (a small runner context); prompt `gen_events.v1`;
  3. the new statements are blind-mapped with the frozen blind prompt (`two_pass.build_blind_batches`, version 7, set `gen<round>`);
  4. domains are refined from the blind map (`tools/domain_refine.py`: synonyms, leaf candidates under their strongest-tie parent, new senses);
  5. the next round starts from the updated domain list.
Guards: per-round caps (statements, domains), the validator on every generated statement (`validate_gen_answers`), a re-map sample for drift (`drift_sample`,
`agreement`), and a stopping rule over the round metrics (`round_metrics`, `stop_decision`). Every threshold is governed (`loop.*`). A statement set is a wave of
the event catalogue (`to_rows`: the catalogue's row schema, source `generated`).
"""
import difflib
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from .fine.cards import upstream
from .governed import governed

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
PROMPTS = ROOT / "prompts"
GAPS = DATA / "events" / "gaps_wave1.json"
BANDS = ("momentary", "minutes", "hours-day", "weeks-months", "years", "lifetime-generations")
TASK_TYPE = "gen_events"
PROMPT_VERSION = 1
LEVELS = ("coarse", "fine", "leaf")
_PRIVATE = re.compile(r"@|https?://|\b\d{5,}\b|\b(?:Mr|Mrs|Ms|Dr|Prof)\.?\s+[A-Z][a-z]+")   # an email, a link, a long number or a titled name: a private person leaks
_CAPS = re.compile(r"(?<![.!?]\s)(?<!^)\b[A-Z][a-z]+\s+[A-Z][a-z]+\b")   # two capitalised words mid-sentence: a possible name (places and institutions pass, flagged only in aggregate)


def norm(t):
    return re.sub(r"[^\w]+", "", t.lower())


def norm_label(t):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", t.lower())).strip()


# ---- stage 1: coverage ----
def read_jsonl(path):
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def domain_universe(data=DATA, min_parent_score=None):
    """{level: {id: card-like dict {id, label, description, parent}}}: the 247 coarse fields (seed), the fine domains, the leaf candidates of the refinement log
    (distinct normalised labels of `leaf_candidate` records with strongest-tie `parent_score >= min_parent_score`, default `loop.leaf_parent_score_floor`)."""
    floor = governed("loop.leaf_parent_score_floor") if min_parent_score is None else float(min_parent_score)
    coarse = {r["id"]: {"id": r["id"], "label": r["label"], "description": r.get("description", ""), "parent": None}
              for r in read_jsonl(data / "coarse" / "seed_v3.jsonl") if r["id"].startswith("c.")}
    fine = {}
    for r in read_jsonl(data / "fine" / "fine_v1.jsonl"):
        up = [pid for pid, _ in upstream(r)][:1]
        fine[r["id"]] = {"id": r["id"], "label": r["label"], "description": r.get("description", ""), "parent": up[0] if up else None}
    leaf = {}
    for r in read_jsonl(data / "refinement" / "candidates_v1.jsonl"):
        if r["source"] != "leaf_candidate":
            continue
        n = norm_label(r["label"])
        ps = r.get("parent_score")
        row = leaf.setdefault(
            n,
            {"id": "leaf:" + n.replace(" ", "_"), "label": r["label"], "description": "", "parent": r.get("parent"),
             "parent_score": ps, "_items": {}},
        )
        if ps is not None and (row["parent_score"] is None or ps > row["parent_score"]):
            row["parent_score"] = ps
            row["parent"] = r.get("parent")
        row["_items"][r["item"]] = max(row["_items"].get(r["item"], 0), r["items"])
    kept = {}
    for row in leaf.values():
        row["items"] = sum(row.pop("_items").values())
        ps = row["parent_score"]
        if floor <= 0.0 or (ps is not None and ps >= floor):
            kept[row["id"]] = row
    return {"coarse": coarse, "fine": fine, "leaf": kept}


def load_targets(path):
    """(universe, ids) of a targets file (`lifeimage.fine.expand.loop_targets`, `data/events/loop_targets_v1.json`): the domains to generate for, as `generation_orders` reads them, in place of
    the domains found under the minimum (thin fields and fine domains that expansion proposes or leaves unreached, pending candidates among them)."""
    t = json.loads(Path(path).read_text(encoding="utf-8"))
    uni = {lv: t["universe"].get(lv, {}) for lv in LEVELS}
    return uni, {lv: list(t["ids"].get(lv, [])) for lv in LEVELS}


def mapped_targets(gaps_path=None, draft_path=None, data=DATA, min_parent_score=None):
    """The round-1 targets file (`load_targets` format) on mapped coverage: the coarse fields with under `loop.min_statements` mapped events (`gaps_wave1_mapped.json`, `tools/gap_report.py --mapped`),
    the fine domains of the expanded draft (`fine_v2_expanded_draft.jsonl`: the audit draft plus the accepted `fine_expand.v1` domains, so pruned and merged domains are not ordered) that no mapped
    event reaches (an accepted domain no wave-1 event could have reached counts as unreached), and the leaf candidates over the parent-score floor (`loop.leaf_parent_score_floor`) seen on fewer items than
    the minimum. `pending` lists the accepted expansion domains among them."""
    gaps = json.loads(Path(gaps_path or data / "events" / "gaps_wave1_mapped.json").read_text(encoding="utf-8"))
    uni = domain_universe(data, min_parent_score)
    draft = read_jsonl(draft_path or data / "fine" / "fine_v2_expanded_draft.jsonl")
    fine = {}
    for r in draft:
        up = [pid for pid, _ in upstream(r)][:1]
        fine[r["id"]] = {"id": r["id"], "label": r["label"], "description": r.get("description", ""), "parent": up[0] if up else None}
    uni["fine"] = fine
    reached_known = {r["id"] for r in gaps["fine"]["unreached_list"]}
    base = {r["id"] for r in read_jsonl(data / "fine" / "fine_v1.jsonl")}   # the domains the gap report counted
    counts = {"coarse": {i: gaps["fields"]["events_per_field_with_fine"].get(i, 0) for i in uni["coarse"]},
              "fine": {i: (0 if i in reached_known or i not in base else None) for i in fine},
              "leaf": {i: v["items"] for i, v in uni["leaf"].items()}}
    under, unknown = underserved(counts)
    pending = sorted(i for i in under["fine"] if i not in base)
    need = {lv: {i: uni[lv][i] for i in under[lv]} for lv in LEVELS}
    for lv in ("fine", "leaf"):   # the parent fields stay in the universe so an order can name its parent
        for v in need[lv].values():
            if v.get("parent") in uni["coarse"] and v["parent"] not in need["coarse"]:
                need["coarse"][v["parent"]] = uni["coarse"][v["parent"]]
    leaf = {i: {k: v for k, v in c.items() if k != "_items"} for i, c in need["leaf"].items()}
    return {"version": 2, "basis": "gaps_wave1_mapped.json (label_map.v1 mapped events), fine_v2_expanded_draft.jsonl, candidates_v1.jsonl leaf candidates at the parent-score floor",
            "pending": pending, "universe": {"coarse": dict(sorted(need["coarse"].items())), "fine": dict(sorted(need["fine"].items())), "leaf": dict(sorted(leaf.items()))},
            "ids": {lv: sorted(under[lv]) for lv in LEVELS}, "unknown_counts": unknown}


def counts_from_gaps(universe, gaps_path=GAPS):
    """{level: {id: statements or None}} from the wave-1 gap report: coarse = mapped events per field (an upper bound on statements, so 'under 3' is a lower bound);
    fine = 0 for the unreached list and None (at least one, exact count unknown without the answers) otherwise; leaf = the items its label was seen on."""
    g = json.loads(Path(gaps_path).read_text(encoding="utf-8"))
    ev = g["fields"]["events_per_field_with_fine"]
    unreached = {r["id"] for r in g["fine"]["unreached_list"]}
    return {"coarse": {i: ev.get(i, 0) for i in universe["coarse"]},
            "fine": {i: (0 if i in unreached else None) for i in universe["fine"]},
            "leaf": {i: v["items"] for i, v in universe["leaf"].items()},
            "basis": "gaps_wave1.json: coarse events (upper bound on statements), fine reached/unreached, leaf items"}


def counts_from_resolved(universe, resolved, upstream_of):
    """Exact statements per domain from `gaps.resolve_events` output ({(item, variant, event): domain ids}): distinct items per coarse field (through the
    fine upstream links), fine domain and leaf candidate id (leaf counts stay those of the refinement log)."""
    items = defaultdict(set)
    for (item, _v, _e), ds in resolved.items():
        for d in ds:
            items[d].add(item)
            for p in upstream_of.get(d, ()):
                items[p].add(item)
    return {"coarse": {i: len(items[i]) for i in universe["coarse"]}, "fine": {i: len(items[i]) for i in universe["fine"]},
            "leaf": {i: v["items"] for i, v in universe["leaf"].items()}, "basis": "resolved blind answers: distinct statements per domain"}


def underserved(counts, minimum=None):
    """{level: ids with a known count below `minimum`} (an unknown count, None, is at least one and not listed), sorted; and the unknown counts per level."""
    m = governed("loop.min_statements") if minimum is None else minimum
    return {lv: sorted(i for i, c in counts[lv].items() if c is not None and c < m) for lv in LEVELS}, {lv: sum(1 for c in counts[lv].values() if c is None) for lv in LEVELS}


# ---- stage 2: generation orders and batches ----
def suggested_bands(domain_id, round_no):
    """Two bands per domain, rotated deterministically by hash so scale and span vary across domains and rounds."""
    h = int(hashlib.sha256(f"{round_no}:{domain_id}".encode()).hexdigest(), 16)
    a = h % len(BANDS)
    return [BANDS[a], BANDS[(a + 3) % len(BANDS)]]


def generation_orders(universe, ids, round_no=1, cap=None):
    """The domains to generate for, in order (coarse before fine before leaf, then id), cut at the round's domain cap (`loop.round_domain_cap`); returns
    (orders, cut) with `cut` the number left for the next round. Each order is the domain's card view the prompt reads."""
    cap = governed("loop.round_domain_cap") if cap is None else cap
    order = []
    for lv in LEVELS:
        for i in sorted(ids[lv]):
            c = universe[lv][i]
            order.append({"id": i, "label": c["label"], "description": c.get("description", "")[:200], "level": lv,
                          **({"parent": universe["coarse"][c["parent"]]["label"]} if c.get("parent") in universe["coarse"] else {}),
                          "suggested_bands": suggested_bands(i, round_no)})
    return order[:cap], max(0, len(order) - cap)


def read_prefix(version=PROMPT_VERSION, prompts_dir=PROMPTS):
    return (Path(prompts_dir) / f"{TASK_TYPE}.v{version}.md").read_text(encoding="utf-8")


def build_gen_batches(orders, round_no=1, per_batch=None, model="haiku", version=PROMPT_VERSION, prompts_dir=PROMPTS):
    """{batch file name: [header, task line]}: one task per batch, `loop.domains_per_batch` domains each, sorted as the orders are."""
    per = governed("loop.domains_per_batch") if per_batch is None else per_batch
    header = json.dumps({"kind": "header", "task_type": TASK_TYPE, "model": model, "prompt_version": version, "prefix": read_prefix(version, prompts_dir)}, sort_keys=True, ensure_ascii=False)
    out = {}
    for n, i in enumerate(range(0, len(orders), per)):
        inp = {"domains": orders[i:i + per], "round": round_no}
        h = hashlib.sha256(json.dumps(inp, sort_keys=True).encode()).hexdigest()
        task = {"kind": "task", "task_id": h[:16], "task_type": TASK_TYPE, "prompt_version": version, "input_hash": h, "input": inp, "allowed_verdicts": ["statements"]}
        out[f"{TASK_TYPE}.v{version}.r{round_no:02d}.{n:04d}.jsonl"] = [header, json.dumps(task, sort_keys=True, ensure_ascii=False)]
    return out


def write_gen_batches(batches, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name, lines in batches.items():
        (out / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return [out / n for n in batches]


# ---- the validator ----
def _words(t):
    return len(t.split())


def validate_gen_answers(batch_lines, answer_lines, existing=(), near=0.9):
    """Problems (list of strings; empty = valid) of the answers to a gen_events batch: one answer per task with every input domain once in order, 3 to 5 statements
    (`loop.statements_min`, `loop.statements_max`) of 6 to 40 words, bands among the six, at least two distinct scale bands and two span bands once a domain has
    four or more statements, no private-person pattern, and no statement near-identical (ratio >= `near` on normalised text) to an `existing` one or to another in the batch."""
    lo, hi = governed("loop.statements_min"), governed("loop.statements_max")
    tasks = {json.loads(l)["task_id"]: json.loads(l) for l in batch_lines[1:] if l.strip()}
    problems, seen = [], [norm(t) for t in existing]
    answered = set()
    for line in answer_lines:
        if not line.strip():
            continue
        a = json.loads(line)
        tid = a.get("task_id")
        if tid not in tasks:
            problems.append(f"answer for unknown task {tid!r}")
            continue
        answered.add(tid)
        ans = a.get("answer", a)
        if ans.get("verdict") != "statements":
            problems.append(f"{tid}: verdict must be 'statements'")
            continue
        want = [d["id"] for d in tasks[tid]["input"]["domains"]]
        got = [d.get("id") for d in ans.get("domains", [])]
        if got != want:
            problems.append(f"{tid}: domains {len(got)} do not match the input's {len(want)} in order")
            continue
        for d in ans["domains"]:
            sts = d.get("statements", [])
            if not lo <= len(sts) <= hi:
                problems.append(f"{tid} {d['id']}: {len(sts)} statements, expected {lo}-{hi}")
            for s in sts:
                t = s.get("text", "")
                if not isinstance(t, str) or not 6 <= _words(t) <= 40:
                    problems.append(f"{tid} {d['id']}: statement of {_words(t) if isinstance(t, str) else 'non-text'} words, expected 6-40")
                    continue
                if _PRIVATE.search(t):
                    problems.append(f"{tid} {d['id']}: private-person pattern in {t[:40]!r}")
                if s.get("scale_band") not in BANDS or s.get("span_band") not in BANDS:
                    problems.append(f"{tid} {d['id']}: unknown band in {t[:40]!r}")
                n = norm(t)
                if any(difflib.SequenceMatcher(None, n, m, autojunk=False).ratio() >= near for m in seen if abs(len(m) - len(n)) < 0.2 * len(n)):
                    problems.append(f"{tid} {d['id']}: near-duplicate of an earlier statement: {t[:40]!r}")
                seen.append(n)
            if len(sts) >= 4 and (len({s.get("scale_band") for s in sts}) < 2 or len({s.get("span_band") for s in sts}) < 2):
                problems.append(f"{tid} {d['id']}: statements not varied in scale and span")
    for tid in tasks:
        if tid not in answered:
            problems.append(f"{tid}: no answer")
    return problems


def to_rows(batch_lines, answer_lines, wave):
    """Catalogue rows (`data/events/WAVES.md` schema) of valid answers: id `w<wave>-<sha1 of the normalised text>`, source `generated`, seed {db: domain, record: id};
    a coarse domain gives its id as the field hint, a fine or leaf domain its parent's. Duplicated texts keep the first. Raises ValueError on an invalid answer."""
    probs = validate_gen_answers(batch_lines, answer_lines)
    if probs:
        raise ValueError("; ".join(probs[:5]))
    tasks = {json.loads(l)["task_id"]: json.loads(l) for l in batch_lines[1:] if l.strip()}
    rows, ids = [], set()
    for line in answer_lines:
        if not line.strip():
            continue
        a = json.loads(line)
        ans = a.get("answer", a)
        cards = {d["id"]: d for d in tasks[a["task_id"]]["input"]["domains"]}
        for d in ans["domains"]:
            for s in d["statements"]:
                rid = f"w{wave}-" + hashlib.sha1(norm(s["text"]).encode()).hexdigest()[:8]
                if rid in ids:
                    continue
                ids.add(rid)
                rows.append({"id": rid, "wave": wave, "text": s["text"], "scale_band": s["scale_band"], "span_band": s["span_band"], "sector_hint": None,
                             "field_hints": [d["id"]] if cards[d["id"]]["level"] == "coarse" else [], "harm": False, "source": "generated",
                             "lang": "en", "extreme": None, "shapes": [], "seed": {"db": "domain", "record": d["id"]}})
    return rows


# ---- stage 3 and 4: the mapping step (commands; the runners do the work) ----
def blind_items(rows):
    """Pass-1 items {id, text} of generated catalogue rows, for `two_pass.build_blind_batches` (the frozen blind prompt, version 7)."""
    return sorted(({"id": r["id"], "text": r["text"]} for r in rows), key=lambda i: i["id"])


def stage_commands(round_no):
    """The commands of stages 3 and 4 for the round (documentation; each is run by a person or an orchestrator, never here)."""
    s = f"gen{round_no:02d}"
    return {"blind": f"python3 tools/generation_loop.py blind --round {round_no}   # writes blind.v7.{s}.var*.part*.jsonl for the runners",
            "refine": f"python3 tools/domain_refine.py --blind-version 7 --sets {s} --corpus {s}.blind.v7   # synonym, leaf and co-occurrence candidates",
            "remap_sample": f"python3 tools/generation_loop.py drift-sample --round {round_no}   # ids to re-map with another variant; compare with `generation_loop.drift_report`"}


# ---- drift ----
def drift_sample(ids, n=None, seed="loop"):
    """A deterministic sample of `n` statement ids (hash order), the ones re-mapped to check that the mapping agrees with itself."""
    n = governed("loop.drift_sample") if n is None else n
    return sorted(sorted(ids, key=lambda i: hashlib.sha256(f"{seed}:{i}".encode()).hexdigest())[:n])


def agreement(domains_a, domains_b, floor=None):
    """Jaccard of two domain sets of one statement and whether it reaches the governed agreement floor of `membership.agree_floor` (the LI.67 rule for variants)."""
    f = governed("membership.agree_floor") if floor is None else floor
    a, b = set(domains_a), set(domains_b)
    j = len(a & b) / len(a | b) if a | b else 1.0
    return j, j >= f


def drift_report(first, second, floor=None):
    """{sampled, agree, share}: `first` and `second` are {statement id: domain ids} of the first mapping and the re-map over the sampled ids."""
    ks = sorted(set(first) & set(second))
    ok = sum(1 for k in ks if agreement(first[k], second[k], floor)[1])
    return {"sampled": len(ks), "agree": ok, "share": ok / len(ks) if ks else None}


# ---- round metrics and the stopping rule ----
def round_metrics(round_no, counts, universe, statements, new_domains, source_coverage, drift=None):
    """The metrics of one round, from the counts after it: `statements` mapped in the round, `new_domains` (leaf candidates and new senses the refinement logged),
    `source_coverage` {source: share} (ATUS, O*NET, ESCO skills and occupations, as in `gap_report`), `drift` a `drift_report`. Shares are over the domains with a known
    count; unknown counts (at least one) are reported apart."""
    m = governed("loop.min_statements")
    known = [c for lv in LEVELS for c in counts[lv].values() if c is not None]
    per_level = {lv: {"domains": len(universe[lv]), "under_min": sum(1 for c in counts[lv].values() if c is not None and c < m),
                      "unknown": sum(1 for c in counts[lv].values() if c is None)} for lv in LEVELS}
    return {"round": round_no, "statements": statements, "new_domains": new_domains, "new_domain_rate": (new_domains / statements) if statements else None,
            "domains": sum(len(universe[lv]) for lv in LEVELS), "share_at_min": (sum(1 for c in known if c >= m) / len(known)) if known else None,
            "per_level": per_level, "source_coverage": dict(source_coverage), "drift": drift}


def stop_decision(history):
    """(stop, reasons) from the list of round metrics so far. Stops (converged) when, for `loop.quiet_rounds` rounds in a row, the new-domain rate is under
    `loop.new_domain_rate_floor` and every source's coverage gained under `loop.source_gain_floor`, and the share of domains at the minimum is at least
    `loop.share_ge3_target`. Halts (needs review, never silently continues) on the guards: a round over its caps, drift agreement under
    `loop.drift_agreement_floor`, or `loop.max_rounds` reached."""
    reasons, halt = [], False
    last = history[-1]
    if last["statements"] > governed("loop.round_statement_cap"):
        reasons.append("statement cap exceeded")
        halt = True
    if last["new_domains"] > governed("loop.round_domain_cap"):
        reasons.append("new domains over the cap: runaway generation")
        halt = True
    d = last.get("drift")
    if d and d["share"] is not None and d["share"] < governed("loop.drift_agreement_floor"):
        reasons.append(f"drift: re-map agreement {d['share']:.2f} under the floor")
        halt = True
    if len(history) >= governed("loop.max_rounds"):
        reasons.append("max rounds reached")
        halt = True
    q = governed("loop.quiet_rounds")
    if len(history) >= q + 1:
        recent = history[-q:]
        prev = history[-q - 1]
        quiet = all(h["new_domain_rate"] is not None and h["new_domain_rate"] < governed("loop.new_domain_rate_floor") for h in recent)
        gains_ok = all(h["source_coverage"].get(s, 0) - p["source_coverage"].get(s, 0) < governed("loop.source_gain_floor")
                       for h, p in zip(recent, history[-q - 1:-1]) for s in h["source_coverage"])
        full = last["share_at_min"] is not None and last["share_at_min"] >= governed("loop.share_ge3_target")
        if quiet and gains_ok and full:
            return True, ["converged: new-domain rate, source coverage gains and share at the minimum all within the thresholds"] + reasons
    return halt, reasons


# ---- the dry run ----
def dry_run(gaps_path=GAPS, data=DATA, round_no=1):
    """Stage 1 and the round-1 batch count on the current data (no model): per level the domains, those under the minimum, unknown counts, and the batches."""
    floor = governed("loop.leaf_parent_score_floor")
    uni = domain_universe(data, min_parent_score=floor)
    unfiltered_leaf = len(domain_universe(data, min_parent_score=0.0)["leaf"])
    counts = counts_from_gaps(uni, gaps_path)
    under, unknown = underserved(counts)
    orders, cut = generation_orders(uni, under, round_no)
    batches = build_gen_batches(orders, round_no)
    per = governed("loop.domains_per_batch")
    full = sum(len(v) for v in under.values())
    return {"basis": counts["basis"], "leaf_parent_score_floor": floor, "leaf_filtered_out": unfiltered_leaf - len(uni["leaf"]),
            "domains": {lv: len(uni[lv]) for lv in LEVELS}, "under_min": {lv: len(under[lv]) for lv in LEVELS}, "under_min_total": full,
            "unknown_count_reached": unknown, "round1_orders": len(orders), "round1_cut_by_cap": cut, "round1_batches": len(batches), "round1_batches_uncapped": -(-full // per),
            "round1_statements_expected": [len(orders) * governed("loop.statements_min"), len(orders) * governed("loop.statements_max")]}
