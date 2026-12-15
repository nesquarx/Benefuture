"""`label_map.v1` (LI.67, LI.68, LI.71, LI.76, LI.77): map the blind labels of a mapped wave onto domains, cheaply and reusably.

Wave 1's blind labels (pass 1 of two-pass extraction, never shown the domain set) were counted as reaching a domain only on an exact or normalised text match, so 26 coarse
fields looked unreached for want of a mapping pass (`data/events/gaps_wave1.md`). This module is that pass, in four deterministic parts and one model-judged task:

1. `collect` reads the validated `blind.v7` answers: per event the labels with their weights, per (facet, normalised label) the modal gloss, the distinct statements and two short examples.
2. `label_set` keeps the labels seen on at least `labelmap.min_count` statements that match no domain label or alias (`domain_refine.match_label`).
3. `Shortlister` ranks every domain (sectors, coarse fields and fine domains) by TF-IDF cosine similarity between the label (with its gloss) and the domain's label, aliases and description:
   no model. `shortlist_recall` measures how often the right domain is in the top k on the known exact synonym matches, with the matching text hidden from the domain.
4. `build_batches` writes `label_map.v1` tasks (a stable instruction prefix in the header, the variable label card and shortlist in each task) and `check_sample` draws the second-variant re-run.
5. `ingest` merges the validated answers: kind synonym into the synonym log, narrower into leaf candidates under their parent (LI.71: the strongest tie, confirmed later by co-occurrence),
   broader and related into the refinement log as domain-domain relation candidates (LI.68), and `event_domains` gives the per-event domain view (a label's weight times its match confidence)
   that the gap report and the life-level co-occurrence read as mapped coverage. Nothing here writes a canonical domain file: memberships are built from event text by the membership rules.

Gaming: a runner can match everything at high confidence to look useful. The check sample (a second variant on 10% of the labels, agreement on the top match), the shortlist (only ids it
holds are valid, so no invented domain) and the confidence weighting (a low-confidence match counts little) bound it; the view never feeds back into a runner's input.
"""
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from . import refinement as rf
from .canonical import canonical_json, content_hash
from .domain_refine import domain_index, match_label
from .fine.cards import placement_parents
from .gaps import STOP
from .governed import governed
from .membership import DEFAULT_OUT, MODEL
from .tasks import DEFAULT_PROMPTS
from .validate import BLIND_RELS_V4, BLIND_UNKNOWN, ValidationError, norm_label

ROOT = Path(__file__).resolve().parent.parent
REFINEMENT_DIR = ROOT / "data" / "refinement"
TASK = "label_map"
VERSION = 1
MAX_TASKS = 25
KINDS = ("synonym", "narrower", "broader", "related")
VERDICTS = ["matches", "none"]
MAX_MATCHES = 3
CONFIDENCE_MAX = 10
LABEL_WEIGHT, ALIAS_WEIGHT, DESCRIPTION_WEIGHT = 3.0, 2.0, 1.0  # TF-IDF field weights of a domain's text
QUERY_LABEL_WEIGHT, QUERY_GLOSS_WEIGHT = 2.0, 1.0
EXAMPLE_CHARS = 160
CHECK_VARIANT = 1


# ---- reading the corpus ----
def events_from_answers(by_item):
    """(events, stats) of {item: {variant: (item text, validated blind answer)}}. An event: item, variant, event id, `text`, `labels` ({facet: [(normalised label, weight), ...]}, the `unknown`
    terminator left out). `stats`: {(facet, normalised label): {facet, norm, label (the least surface), gloss (the most common, ties to the least), items (sorted distinct item ids), events,
    examples (two short event texts from distinct items, drawn by hash)}}. Sorted and independent of the input order."""
    events, items, surf, glosses, occ = [], defaultdict(set), defaultdict(Counter), defaultdict(Counter), defaultdict(list)
    for item, per in sorted(by_item.items()):
        for v, (_, a) in sorted(per.items()):
            for e in a["events"]:
                labels = {}
                for rel in BLIND_RELS_V4:
                    labels[rel] = []
                    for x in e["blind"][rel] or []:
                        n = norm_label(x["label"])
                        if not n or n == BLIND_UNKNOWN:
                            continue
                        w = x.get("weight", x.get("fit"))
                        labels[rel].append((n, float(w) if w is not None else 0.0))
                        key = (rel, n)
                        items[key].add(item)
                        surf[key][x["label"]] += 1
                        glosses[key][x["gloss"]] += 1
                        occ[key].append((item, e["text"]))
                events.append({"item": item, "variant": v, "event": e["id"], "text": e["text"], "labels": labels})
    stats = {}
    for key in sorted(items):
        rel, n = key
        stats[key] = {"facet": rel, "norm": n, "label": min(surf[key]), "gloss": min(glosses[key], key=lambda g: (-glosses[key][g], g)), "items": sorted(items[key]),
                      "events": len(occ[key]), "examples": _examples(key, occ[key])}
    return events, stats


def _examples(key, occurrences, n=2):
    """Two short event texts of distinct statements, drawn by the hash of the label, the statement and the text (deterministic, not the shortest)."""
    ranked = sorted(set(occurrences), key=lambda o: (hashlib.sha256(f"{key[0]}|{key[1]}|{o[0]}|{o[1]}".encode()).hexdigest(), o))
    out, seen = [], set()
    for item, text in ranked:
        if item in seen:
            continue
        seen.add(item)
        out.append({"item": item, "text": text if len(text) <= EXAMPLE_CHARS else text[:EXAMPLE_CHARS - 1].rstrip() + "…"})
        if len(out) == n:
            break
    return out


def collect(pairs):
    """`events_from_answers` over (batch, answers) path pairs of validated blind answers (`membership_wide.answers_by_item`)."""
    from .membership_wide import answers_by_item
    return events_from_answers(answers_by_item(pairs))


# ---- the label set ----
def label_set(stats, cards, min_count=None):
    """The stats of the labels to map: seen on at least `min_count` (`labelmap.min_count`) distinct statements in their facet, and matching no domain label or alias exactly or after
    normalisation. Sorted by facet order, then normalised label."""
    mc = governed("labelmap.min_count") if min_count is None else min_count
    index = domain_index(cards)
    order = {r: i for i, r in enumerate(BLIND_RELS_V4)}
    out = [s for s in stats.values() if len(s["items"]) >= mc and not match_label(s["norm"], {s["label"]}, index)]
    return sorted(out, key=lambda s: (order[s["facet"]], s["norm"]))


# ---- the shortlist ----
# words of glosses and descriptions that name no topic (copulas, pronouns, vague nouns and verbs), dropped beside `gaps.STOP`
EXTRA_STOP = frozenset("be being been is are was were who whom which that this these those their its his her one someone something somebody person people thing things way "
                       "using used use make makes making made do does doing done have has having get gets getting state process act action activity type kind form "
                       "within without between through during about over under such than then also more most very".split())


def _tokens(text):
    out = []
    for w in norm_label(text).split():
        if w in STOP or w in EXTRA_STOP or len(w) < 2:
            continue
        for suf in ("ing", "ed", "es", "s"):
            if w.endswith(suf) and len(w) - len(suf) >= 4:
                w = w[: -len(suf)]
                break
        out.append(w)
    return out


class Shortlister:
    """TF-IDF cosine similarity of a label to every domain card. A domain's text is its label (weight 3), aliases (2), description (1) and its placement parent's label (1.5) and aliases
    (1.05): a fine domain whose own text is one word is still found through the field it sits under. The query is the label (2) and its gloss (1); the weights are
    `labelmap.text_weights`. Deterministic: no model, no randomness, ties by domain id, scores rounded before ranking.

    A shortlist is the top `labelmap.shortlist_size` domains by similarity (`via` similar), then up to `labelmap.parent_candidates` placement parents of those, in rank order, that are not
    listed yet (`via` parent): a label whose own domain is not found but whose field is can still be put under it as narrower."""

    def __init__(self, cards, weights=None):
        self.w = dict(governed("labelmap.text_weights") if weights is None else weights)
        self.cards = {c["id"]: c for c in sorted(cards, key=lambda c: c["id"])}
        self.parents = {}
        for cid, c in self.cards.items():
            ps = placement_parents(c)[0] if c.get("links") else []
            self.parents[cid] = ps[0][0] if ps and ps[0][0] in self.cards else None
        self.parts = {cid: self._parts(c) for cid, c in self.cards.items()}
        df = Counter()
        for parts in self.parts.values():
            df.update({t for tokens, _ in parts for t in tokens})
        n = len(self.cards)
        self.idf = {t: math.log((n + 1) / (k + 1)) + 1.0 for t, k in sorted(df.items())}
        self._vec = {}

    def _parts(self, card, hidden=()):
        hid = {norm_label(h) for h in hidden}
        w = self.w
        parts = []
        if norm_label(card["label"]) not in hid:
            parts.append((_tokens(card["label"]), w["label"]))
        for a in card.get("aliases") or []:
            if norm_label(a["text"]) not in hid:
                parts.append((_tokens(a["text"]), w["alias"]))
        parts.append((_tokens(card.get("description") or ""), w["description"]))
        pc = self.cards.get(self.parents.get(card["id"]))
        if pc:
            parts.append((_tokens(pc["label"]), w["parent"]))
            parts += [(_tokens(a["text"]), w["parent"] * 0.7) for a in pc.get("aliases") or []]
        return parts

    def _vector(self, parts):
        tf = Counter()
        for tokens, w in parts:
            for t in tokens:
                tf[t] += w
        vec = {t: x * self.idf.get(t, 0.0) for t, x in sorted(tf.items())}
        norm = math.sqrt(sum(x * x for x in vec.values()))
        return {t: x / norm for t, x in vec.items()} if norm else {}

    def _domain_vector(self, cid, hidden):
        if not hidden:
            if cid not in self._vec:
                self._vec[cid] = self._vector(self.parts[cid])
            return self._vec[cid]
        return self._vector(self._parts(self.cards[cid], hidden))

    def ranked(self, label, gloss="", hide=None):
        """[(rounded score, domain id)] of every domain with a positive similarity, best first (ties by id)."""
        q = self._vector([(_tokens(label), self.w["query_label"]), (_tokens(gloss), self.w["query_gloss"])])
        hide = hide or {}
        scored = []
        for cid in self.cards:
            d = self._domain_vector(cid, hide.get(cid, ()))
            s = sum(x * d[t] for t, x in q.items() if t in d)
            if s > 0:
                scored.append((-round(s, 12), cid))
        scored.sort()
        return [(-neg, cid) for neg, cid in scored]

    def entry(self, cid, score, via):
        c, p = self.cards[cid], self.parents[cid]
        return {"id": cid, "label": c["label"], "level": c.get("level", "coarse"), "parent": {"id": p, "label": self.cards[p]["label"]} if p else None,
                "description": c.get("description") or "", "score": score, "via": via}

    def shortlist(self, label, gloss="", k=None, hide=None, parents=None):
        """The shortlist of a label: dicts id, label, level, parent ({id, label} or None), description, score, via. `hide` ({domain id: [texts]}) removes the label or aliases of those domains
        that equal one of the texts after normalisation (the recall test hides the known match). `k` and `parents` default to the governed sizes."""
        k = governed("labelmap.shortlist_size") if k is None else k
        extra = governed("labelmap.parent_candidates") if parents is None else parents
        top = self.ranked(label, gloss, hide)[:k]
        out = [self.entry(cid, s, "similar") for s, cid in top]
        listed = {e["id"] for e in out}
        added = 0
        for _, cid in top:
            p = self.parents[cid]
            if p and p not in listed and added < extra:
                listed.add(p)
                out.append(self.entry(p, 0.0, "parent"))
                added += 1
        return out


def shortlist_recall(sl, cases, k=None, parents=None):
    """The recall of the shortlist on `cases` ({label, gloss, domain, hide}: a known match; `hide` the text of the domain's label or alias that equals the label, hidden from the domain so it
    cannot be found by that text, the hardest fair test since the best evidence is gone). Returns {n, hits, recall (the domain in the top k by similarity), recall_with_parents (in the
    shortlist including the parent-level candidates), recall_field (the domain or any of its ancestors in that shortlist: enough to place the label under its field), misses (the cases
    whose field is not found either), ranks}."""
    k = governed("labelmap.shortlist_size") if k is None else k
    hits = with_parents = fieldwise = 0
    misses, ranks = [], Counter()
    for c in cases:
        hide = {c["domain"]: [c["hide"]]}
        top = [cid for _, cid in sl.ranked(c["label"], c.get("gloss", ""), hide)]
        r = top.index(c["domain"]) + 1 if c["domain"] in top else 0
        ranks[r if r <= 50 else 0] += 1
        got = [e["id"] for e in sl.shortlist(c["label"], c.get("gloss", ""), k=k, hide=hide, parents=parents)]
        anc, p = [c["domain"]], sl.parents.get(c["domain"])
        while p and p not in anc:
            anc.append(p)
            p = sl.parents.get(p)
        hits += 0 < r <= k
        with_parents += c["domain"] in got
        if any(a in got for a in anc):
            fieldwise += 1
        else:
            misses.append(c)
    n = len(cases)
    div = n or 1
    return {"n": n, "hits": hits, "recall": hits / div if n else 0.0, "recall_with_parents": with_parents / div, "recall_field": fieldwise / div, "misses": misses, "ranks": dict(sorted(ranks.items()))}


# ---- the task, its batches and its check sample ----
DESCRIPTION_CHARS = 200


def _card_entry(e):
    return {"id": e["id"], "label": e["label"], "level": e["level"], "parent": e["parent"], "description": e["description"][:DESCRIPTION_CHARS]}


def _read_prefix(prompts_dir=DEFAULT_PROMPTS):
    return (Path(prompts_dir) / f"{TASK}.v{VERSION}.md").read_text(encoding="utf-8")


def task_line(stat, shortlist, variant=0):
    """One task line (canonical JSON). Input: the label as written, its facet, its gloss, two short example statements and the shortlist (id, label, level, parent, description). The input hash
    is that of the input with the shortlist sorted by id, so both variants of a label share it; variant 0 lists the shortlist in similarity order (parent-level candidates last), a later
    variant in an order drawn by the hash (as `tasks.variant_order`), so that the check run also tests the position bias."""
    cands = [_card_entry(e) for e in shortlist]
    base = {"label": stat["label"], "facet": stat["facet"], "gloss": stat["gloss"], "examples": [x["text"] for x in stat["examples"][:2]],
            "shortlist": sorted(cands, key=lambda c: c["id"])}
    h = content_hash(base)
    ordered = cands if variant == 0 else sorted(cands, key=lambda c: hashlib.sha256(f"{h}:{variant}:{c['id']}".encode()).hexdigest())
    return canonical_json({"kind": "task", "task_id": f"{h[:16]}-v{variant}", "task_type": TASK, "prompt_version": VERSION, "input_hash": h, "variant": variant, "k": 1,
                           "input": dict(base, shortlist=ordered), "allowed_verdicts": list(VERDICTS)})


def build_batches(labels, shortlists, variant=0, *, max_tasks=MAX_TASKS, model=MODEL, prompts_dir=DEFAULT_PROMPTS):
    """{part: [header, task lines...]} of `labels` (stats, in order) with `shortlists` ({(facet, normalised label): entries}); `max_tasks` (25) per part, the same header (the fixed
    instruction prefix) in every file."""
    header = json.dumps({"kind": "header", "task_type": TASK, "model": model, "prompt_version": VERSION, "prefix": _read_prefix(prompts_dir)}, sort_keys=True, ensure_ascii=False)
    lines = [task_line(s, shortlists[(s["facet"], s["norm"])], variant) for s in labels]
    return {p // max_tasks: [header] + lines[p:p + max_tasks] for p in range(0, len(lines), max_tasks)}


def write_batches(parts, name, out_dir=DEFAULT_OUT):
    """`<out_dir>/label_map.v1.<name>.part<n>.jsonl` per part (name e.g. `wave1` or `wave1.check`)."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for p, lines in sorted(parts.items()):
        path = out / f"{TASK}.v{VERSION}.{name}.part{p}.jsonl"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        paths.append(path)
    return paths


def check_sample(labels, share=None):
    """The labels of the check run: `labelmap.check_share` (10%) of them, drawn by the hash of facet and label, returned in the label set's order. Deterministic and independent of the input order."""
    share = governed("labelmap.check_share") if share is None else share
    n = max(1, round(len(labels) * share)) if labels else 0
    order = {r: i for i, r in enumerate(BLIND_RELS_V4)}
    pick = sorted(labels, key=lambda s: (hashlib.sha256(f"{s['facet']}|{s['norm']}".encode()).hexdigest(), s["facet"], s["norm"]))[:n]
    return sorted(pick, key=lambda s: (order[s["facet"]], s["norm"]))


# ---- the validator ----
def validate_label_map_answer(answer, task):
    """`matches` (1 to 3 entries {domain, kind, confidence}: a shortlist id, a kind of `KINDS`, an integer 0 to 10, no domain twice) or `none` with `best_rejected` (a shortlist id) and no matches."""
    ids = {c["id"] for c in task["input"]["shortlist"]}
    matches, rejected = answer.get("matches"), answer.get("best_rejected")
    if answer["verdict"] == "none":
        if matches:
            raise ValidationError("verdict none must carry no matches")
        if rejected not in ids:
            raise ValidationError(f"verdict none needs best_rejected, one of the shortlist ids; got {rejected!r}")
        return answer
    if rejected is not None:
        raise ValidationError("verdict matches must carry no best_rejected")
    if not isinstance(matches, list) or not 1 <= len(matches) <= MAX_MATCHES:
        raise ValidationError(f"verdict matches needs 1 to {MAX_MATCHES} matches")
    seen = set()
    for m in matches:
        if not isinstance(m, dict) or set(m) != {"domain", "kind", "confidence"}:
            raise ValidationError(f"a match is {{domain, kind, confidence}}: {m!r}")
        if m["domain"] not in ids:
            raise ValidationError(f"match domain {m['domain']!r} is not on the shortlist")
        if m["domain"] in seen:
            raise ValidationError(f"match domain {m['domain']!r} is listed twice")
        seen.add(m["domain"])
        if m["kind"] not in KINDS:
            raise ValidationError(f"match kind {m['kind']!r} is not one of {KINDS}")
        c = m["confidence"]
        if isinstance(c, bool) or not isinstance(c, int) or not 0 <= c <= CONFIDENCE_MAX:
            raise ValidationError(f"match confidence {c!r} is not an integer from 0 to {CONFIDENCE_MAX}")
    return answer


# ---- reading answers ----
def read_results(pairs):
    """The results of validated `label_map` answers over (batch, answers) path pairs: one dict per task, `facet`, `norm`, `label`, `variant`, `matches` ([{domain, kind, confidence}], strongest first:
    confidence, then kind order, then id) and `best_rejected`. Raises ValueError listing the errors of an invalid answers file."""
    from .validate import validate_answers
    out = []
    for bp, ap in pairs:
        b, a = Path(bp).read_text(encoding="utf-8").splitlines(), Path(ap).read_text(encoding="utf-8").splitlines()
        errs = validate_answers(b, a)
        if errs:
            raise ValueError(f"{ap}: " + "; ".join(errs[:5]))
        tasks = {json.loads(l)["task_id"]: json.loads(l) for l in b[1:]}
        for line in a:
            ans = json.loads(line)
            t = tasks[ans["task_id"]]
            inp = t["input"]
            ms = sorted(ans.get("matches") or [], key=lambda m: (-m["confidence"], KINDS.index(m["kind"]), m["domain"]))
            out.append({"facet": inp["facet"], "norm": norm_label(inp["label"]), "label": inp["label"], "variant": t["variant"], "matches": ms, "best_rejected": ans.get("best_rejected")})
    return sorted(out, key=lambda r: (r["variant"], r["facet"], r["norm"]))


def top_match(result):
    """The strongest match of a result as (domain, kind) or None when it is `none`."""
    ms = result.get("matches") or []
    return (ms[0]["domain"], ms[0]["kind"]) if ms else None


def agreement(main, check):
    """Agreement of the check run with the main run over the labels both answered: {n, top (same top domain, or both none), top_kind (same domain and kind), overlap (some domain in common, or both none)}."""
    by = {(r["facet"], r["norm"]): r for r in main}
    n = top = top_kind = overlap = 0
    for c in check:
        m = by.get((c["facet"], c["norm"]))
        if m is None:
            continue
        n += 1
        a, b = top_match(m), top_match(c)
        top += (a[0] if a else None) == (b[0] if b else None)
        top_kind += a == b
        da, db = {x["domain"] for x in m["matches"]}, {x["domain"] for x in c["matches"]}
        overlap += (not da and not db) or bool(da & db)
    return {"n": n, "top": top / n if n else 0.0, "top_kind": top_kind / n if n else 0.0, "overlap": overlap / n if n else 0.0}


# ---- the per-event view and the coverage ----
def mapping_from_results(results, min_confidence=None):
    """{normalised label: [(domain, confidence), ...]} from main-run results: matches at or above `labelmap.min_confidence`; a label mapped in several facets keeps each domain's highest confidence.
    Sorted by confidence (descending), then domain."""
    floor = governed("labelmap.min_confidence") if min_confidence is None else min_confidence
    acc = defaultdict(dict)
    for r in results:
        for m in r.get("matches") or []:
            if m["confidence"] >= floor:
                d = acc[r["norm"]]
                d[m["domain"]] = max(d.get(m["domain"], 0), m["confidence"])
    return {n: sorted(d.items(), key=lambda x: (-x[1], x[0])) for n, d in sorted(acc.items())}


def event_domains(events, mapping, min_confidence=None):
    """{(item, variant, event id): {domain: weight}} of the events whose labels are mapped: a label contributes, to each domain it maps to, its weight in the event times the match confidence over 10
    (summed over the facets that list it). Matches below `labelmap.min_confidence` are ignored; an event with no mapped label is left out."""
    floor = governed("labelmap.min_confidence") if min_confidence is None else min_confidence
    out = {}
    for e in events:
        acc = defaultdict(float)
        for ls in e["labels"].values():
            for n, w in ls:
                for d, conf in mapping.get(n, ()):
                    if conf >= floor:
                        acc[d] += w * conf / CONFIDENCE_MAX
        if acc:
            out[(e["item"], e["variant"], e["event"])] = {d: acc[d] for d in sorted(acc)}
    return out


def coverage(view, fields, upstream_of, base=None, min_weight=0.0):
    """Coarse-field coverage of events: each event takes the domains of `view` (`event_domains`) with weight above `min_weight`, plus `base` ({key: set of domain ids}: the exact-match domains of
    `gaps.resolve_events`), read as coarse fields (`gaps.to_fields`: a coarse id itself, a fine id through its upstream links `upstream_of`). Returns `gaps.pair_stats` of the events (the gap report's measure, which also counts the sector ids that fine domains placed under a sector bring)
    plus `reached`, `unreached`, `events_per_field` and `fields_only` (the same pair counts over the 247 coarse fields alone)."""
    from .gaps import pair_stats, to_fields
    keep = set(fields)
    keys = sorted(set(view) | set(base or {}))
    per_event = []
    for k in keys:
        ds = {d for d, w in view.get(k, {}).items() if w > min_weight} | set((base or {}).get(k, ()))
        per_event.append(to_fields(ds, upstream_of))
    per_field = Counter(f for fs in per_event for f in fs if f in keep)
    s = pair_stats(per_event, fields)  # as the gap report counts them: a fine domain placed under a sector brings the sector id too
    s.pop("_pairs")
    only = pair_stats([fs & keep for fs in per_event], fields)
    only.pop("_pairs")
    return {**s, "events": len(per_event), "reached": sum(1 for f in fields if per_field[f]), "unreached": sorted(f for f in fields if not per_field[f]),
            "events_per_field": {f: per_field[f] for f in fields if per_field[f]},
            "fields_only": {k: only[k] for k in ("pairs_observed", "pairs_support_2plus", "share", "share_support_2plus")}}


# ---- ingest ----
SOURCES = ("leaf_candidate", "label_map_relation")
RESULTS_FILE, EVENTS_FILE, SUMMARY_FILE = "label_map_v1.jsonl", "label_map_events_v1.jsonl", "label_map_summary_v1.json"
CORPUS = "label_map.wave1"


def _dice(label_events, domain_events, shared):
    return 2 * shared / (label_events + domain_events) if label_events + domain_events else 0.0


def ingest(results, events, cards, directory=REFINEMENT_DIR, synonyms_path=None, corpus=CORPUS, min_confidence=None):
    """Merge main-run `results` (`read_results`, or dicts with `facet`, `norm`, `label`, `matches`, optional `best_rejected`, `items`, `events`) into the logs of `directory`, and the per-event view of
    `events` (`collect`). Matches under `labelmap.min_confidence` are dropped first. Writes, all deterministic and idempotent:
    - the synonym log (`synonyms_path`, default `two_pass.SYNONYMS`): kind synonym, one cell per (facet, label, domain) with match = confidence / 10;
    - the refinement log (`candidates_v1.jsonl`, LI.68; records of this corpus replaced, every other kept): `leaf_candidate` for kind narrower (domain `new:<slug>`, `parent` the matched domain,
      with several narrower matches the one with the strongest tie, the Dice score of the label's events and the domain's mapped events when `events` is given, else the highest confidence; the
      other narrower domains are `listed`), `label_map_relation` for kind broader and related (the matched domain, `kind`, the label's other matched domains `listed`: a domain-domain relation candidate);
    - `label_map_v1.jsonl` (every label with its matches or best rejected), `label_map_events_v1.jsonl` (the per-event domain view) and `label_map_summary_v1.json` (counts).
    Nothing canonical changes: a leaf candidate or a relation is a proposal for review, never a membership. Returns {counts, files}."""
    from . import two_pass as tp
    floor = governed("labelmap.min_confidence") if min_confidence is None else min_confidence
    d = Path(directory)
    d.mkdir(parents=True, exist_ok=True)
    ids = {c["id"] for c in cards}
    results = sorted(({**r, "matches": [m for m in r.get("matches") or [] if m["confidence"] >= floor and m["domain"] in ids]} for r in results),
                     key=lambda r: (r["facet"], r["norm"]))
    mapping = mapping_from_results(results, floor)
    view = event_domains(events, mapping, floor)
    label_ev, dom_ev, shared = Counter(), Counter(), defaultdict(Counter)
    for e in events:
        key = (e["item"], e["variant"], e["event"])
        labs = {n for ls in e["labels"].values() for n, _ in ls}
        for n in labs:
            label_ev[n] += 1
        for dom in view.get(key, {}):
            dom_ev[dom] += 1
            for n in labs:
                shared[n][dom] += 1

    counts = Counter()
    cells, recs = {}, []
    for r in results:
        ms = r["matches"]
        n, rel = r["norm"], r["facet"]
        item = f"{corpus}|{n}"
        rec = {"item": item, "item_hash": rf.text_hash(item), "prompt_version": VERSION, "variant": -1, "relation": rel, "label": r["label"], "events": r.get("events", 0),
               "items": r.get("items", 0)}
        if not ms:
            counts["none"] += 1
            continue
        for k in sorted({m["kind"] for m in ms}):
            counts[k] += 1
        for m in ms:
            if m["kind"] == "synonym":
                cells[f"label_map|{rel}|{n}|{m['domain']}"] = {"label": n, "domain": m["domain"], "relation": rel, "kind": "synonym", "match": m["confidence"] / CONFIDENCE_MAX, "item": corpus}
        narrow = [m for m in ms if m["kind"] == "narrower"]
        if narrow:
            scored = sorted(((_dice(label_ev[n], dom_ev[m["domain"]], shared[n][m["domain"]]) if events else 0.0, m) for m in narrow),
                            key=lambda x: (-x[0], -x[1]["confidence"], x[1]["domain"]))
            best = scored[0][1]
            recs.append({**rec, "domain": f"new:{rf.slug(n)}", "fit": best["confidence"], "source": "leaf_candidate", "listed": [m["domain"] for m in narrow if m is not best],
                         "parent": best["domain"], "parent_score": round(scored[0][0], 6) if events else None, "confidence": best["confidence"]})
        for m in ms:
            if m["kind"] in ("broader", "related"):
                recs.append({**rec, "domain": m["domain"], "fit": m["confidence"], "source": "label_map_relation", "kind": m["kind"], "confidence": m["confidence"],
                             "listed": [o["domain"] for o in ms if o is not m]})
    recs = sorted(recs, key=rf._key)
    keep = [x for x in rf.read_log(d / "candidates_v1.jsonl") if not (x["source"] in SOURCES and str(x["item"]).split("|")[0] == corpus)]
    (d / "candidates_v1.jsonl").write_text("".join(json.dumps(x, sort_keys=True, ensure_ascii=False) + "\n" for x in keep), encoding="utf-8")
    rf.log_candidates(recs, d)  # merge by key; the records of this corpus were removed above, so the new ones replace them
    if cells:
        tp.update_synonyms(cells, tp.SYNONYMS if synonyms_path is None else synonyms_path)

    def dump(path, rows):
        Path(path).write_text("".join(json.dumps(x, sort_keys=True, ensure_ascii=False) + "\n" for x in rows), encoding="utf-8")
    dump(d / RESULTS_FILE, [{k: r.get(k) for k in ("facet", "norm", "label", "items", "events", "matches", "best_rejected")} for r in results])
    dump(d / EVENTS_FILE, [{"item": k[0], "variant": k[1], "event": k[2], "domains": {dom: round(w, 6) for dom, w in v.items()}} for k, v in sorted(view.items())])
    counts["labels"] = len(results)
    counts["mapped"] = sum(1 for r in results if r["matches"])
    summary = {"corpus": corpus, "counts": dict(sorted(counts.items())), "events_with_domains": len(view), "min_confidence": floor}
    (d / SUMMARY_FILE).write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return {"counts": dict(sorted(counts.items())), "files": [d / "candidates_v1.jsonl", d / "summary_v1.json", d / RESULTS_FILE, d / EVENTS_FILE, d / SUMMARY_FILE]}
