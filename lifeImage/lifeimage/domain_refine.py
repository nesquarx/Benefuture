"""LI.76: the tuned extractors' outputs refine the domain maps.

Input: validated pass-1 blind answers (`blind.v5` and later; earlier versions have no mode, layers or quantities and are refused). Nothing here reads a domain pack
into a model or calls one: labels are matched to existing domain labels and aliases by exact and normalised text only.

What it aggregates, over the events of the corpus (an event is one event of one variant's answer; a label counts once per event however many facets list it):
- label frequency per facet (events and distinct items carrying the label);
- label co-occurrence within events and domain co-occurrence (the domains an event's labels resolve to), the input to the LI.60 placement clean-up
  (`data/refinement/label_cooccurrence_v1.json`);
- synonym candidates: a blind label that matches an existing domain label or alias, `exact` (the same text, case aside) or `normalised` (the same after `norm_label`: case,
  punctuation and spacing aside), with `new_alias` set where the spelling is not yet a label or alias of the domain (`blind_synonym_candidates_v1.jsonl`);
- leaf candidates: a label that matches no domain (and is not already mapped in the synonym log) seen on at least `refine.leaf_min_count` distinct items, each with its
  strongest co-occurring existing domain as proposed parent (LI.71: placement by strongest tie; the tie is the Dice score of the label's events and the domain's events,
  2 x shared / (label events + domain events), so a broad domain that co-occurs with everything does not win by size) and its world frequency, the share of the corpus's
  events that carry the label (the LI.76 world count, a corpus frequency of the pilot sample until a population exists).

The records go to the refinement log (LI.68) with the sources `blind_frequency` and `leaf_candidate` (item = the corpus name, variant -1 = pooled over variants), replacing
the earlier records of the same corpus; they are proposals for review and never enter memberships (a membership is built by the membership rules from the event text, not
from this log). The event domains used for the parent come from the label and alias matches and, besides, from the pass-2 synonym log (labels the mapper already placed),
which is placement evidence only and adds no synonym candidate."""
import json
from collections import defaultdict
from pathlib import Path

from . import refinement as rf
from .governed import governed
from .membership_wide import answers_by_item
from .validate import BLIND_RELS_V4, BLIND_UNKNOWN, norm_label

ROOT = Path(__file__).resolve().parent.parent
REFINEMENT_DIR = ROOT / "data" / "refinement"
COOCCURRENCE = REFINEMENT_DIR / "label_cooccurrence_v1.json"
SYNONYM_CANDIDATES = REFINEMENT_DIR / "blind_synonym_candidates_v1.jsonl"
MIN_VERSION = 5
PARENT_CANDIDATES = 5  # how many co-occurring existing domains a leaf candidate lists (the strongest first)
AGGREGATE_SOURCES = ("blind_frequency", "leaf_candidate")
KIND_RANK = {"exact_label": 0, "exact_alias": 1, "normalised_label": 2, "normalised_alias": 3}


# ---- loading ----
def collect_events(pairs, min_version=MIN_VERSION):
    """The events of validated blind answers, `pairs` being (batch, answers) paths. One record per event: item, variant, event id, prompt version (v6 and later also `quantities` and the competence `hints`), `labels` ({facet:
    [normalised label, ...]} in the answer's order, the `unknown` terminator left out) and `surface` ({normalised label: the label as written}). Raises ValueError on an
    invalid answer (`membership_wide.read_validated`) and on an answer older than `min_version`. Sorted by item, variant and event."""
    events = []
    for item, per in sorted(answers_by_item(pairs).items()):
        for v, (_, a) in sorted(per.items()):
            if a["prompt_version"] < min_version:
                raise ValueError(f"{item}: a blind.v{a['prompt_version']} answer; the refinement feed reads version {min_version} and later")
            for e in a["events"]:
                labels, surface = {}, {}
                for rel in BLIND_RELS_V4:
                    labels[rel] = []
                    for x in e["blind"][rel] or []:
                        n = norm_label(x["label"])
                        if n and n != BLIND_UNKNOWN:
                            labels[rel].append(n)
                            surface.setdefault(n, x["label"])
                rec = {"item": item, "variant": v, "event": e["id"], "version": a["prompt_version"], "labels": labels, "surface": surface}
                if "quantities" in e:  # blind.v6 and later (v7, the wave-1 freeze): the stated magnitudes and the basis hint of each competence label ride with the event
                    rec["quantities"] = e["quantities"]
                    rec["hints"] = {norm_label(x["label"]): x["basis_hint"] for x in e["blind"]["competence"] or [] if norm_label(x["label"]) != BLIND_UNKNOWN}
                events.append(rec)
    return events


# ---- matching ----
def _collapse(text):
    return " ".join(text.lower().split())


def domain_index(cards):
    """({exact text: [(domain, field)]}, {normalised text: [(domain, field)]}) over the cards' labels and aliases, field `label` or `alias`."""
    exact, normal = defaultdict(list), defaultdict(list)
    for c in sorted(cards, key=lambda c: c["id"]):
        for field, texts in (("label", [c["label"]]), ("alias", [a["text"] for a in c.get("aliases") or []])):
            for t in texts:
                exact[_collapse(t)].append((c["id"], field))
                normal[norm_label(t)].append((c["id"], field))
    return exact, normal


def match_label(n, surfaces, index):
    """{domain: kind} of the domains a normalised label matches: `exact_label`, `exact_alias` (a surface equal to the label or alias, case and spacing aside),
    `normalised_label`, `normalised_alias` (equal after `norm_label`); the best kind per domain (exact before normalised, label before alias)."""
    exact, normal = index
    got = {}

    def put(d, kind):
        if d not in got or KIND_RANK[kind] < KIND_RANK[got[d]]:
            got[d] = kind
    for s in sorted(surfaces):
        for d, field in exact.get(_collapse(s), []):
            put(d, f"exact_{field}")
    for d, field in normal.get(n, []):
        put(d, f"normalised_{field}")
    return dict(sorted(got.items()))


# ---- the aggregation ----
def refine(events, cards, *, corpus="blind", synonym_log=None, leaf_min_count=None, pair_min_count=None):
    """Aggregate `events` (`collect_events`) against the domain `cards` (id, label, aliases). Returns a dict: `corpus`, `prompt_versions`, `corpus_events`,
    `corpus_items`, `frequency` ({facet: {label: {label, events, items}}}), `world_frequency` ({label: share of events}), `synonyms` (label/alias matches),
    `leaves` (leaf candidates with parent), `cooccurrence` (label pairs, domain pairs, domain event counts). `synonym_log` (records of the pass-2 synonym log: label,
    domain) adds placement evidence for the parents only. Deterministic, independent of the input order."""
    leaf_min = governed("refine.leaf_min_count") if leaf_min_count is None else leaf_min_count
    pair_min = governed("refine.pair_min_count") if pair_min_count is None else pair_min_count
    events = sorted(events, key=lambda e: (e["item"], e["variant"], e["event"]))
    total = len(events)
    index = domain_index(cards)
    ids = {c["id"] for c in cards}
    logged = defaultdict(set)
    for r in synonym_log or []:
        if r["domain"] in ids:
            logged[norm_label(r["label"])].add(r["domain"])

    freq = {rel: defaultdict(lambda: {"events": 0, "items": set(), "surfaces": set()}) for rel in BLIND_RELS_V4}
    ev_count, label_items, label_facets, surfaces = defaultdict(int), defaultdict(set), defaultdict(lambda: defaultdict(int)), defaultdict(set)
    for e in events:
        seen = set()
        for rel in BLIND_RELS_V4:
            for n in e["labels"][rel]:
                f = freq[rel][n]
                f["events"] += 1
                f["items"].add(e["item"])
                f["surfaces"].add(e["surface"][n])
                label_facets[n][rel] += 1
                surfaces[n].add(e["surface"][n])
                seen.add(n)
        for n in seen:
            ev_count[n] += 1
            label_items[n].add(e["item"])
    display = {n: min(s) for n, s in surfaces.items()}
    frequency = {rel: {n: {"label": min(f["surfaces"]), "events": f["events"], "items": len(f["items"])} for n, f in sorted(freq[rel].items())} for rel in BLIND_RELS_V4}
    world = {n: ev_count[n] / total for n in sorted(ev_count)}

    matches = {n: match_label(n, surfaces[n], index) for n in sorted(surfaces)}
    synonyms = []
    for n in sorted(matches):
        for d, kind in matches[n].items():
            synonyms.append({"label": n, "domain": d, "kind": kind, "via": kind.split("_")[1], "new_alias": kind.startswith("normalised"), "count": ev_count[n],
                             "items": len(label_items[n]), "facets": dict(sorted(label_facets[n].items()))})
    synonyms.sort(key=lambda s: (s["label"], s["domain"]))

    resolved = {n: set(matches[n]) | logged.get(n, set()) for n in surfaces}
    ev_domains = []
    for e in events:
        ds = set()
        for rel in BLIND_RELS_V4:
            for n in e["labels"][rel]:
                ds |= resolved[n]
        ev_domains.append(ds)
    dom_events = defaultdict(int)
    for ds in ev_domains:
        for d in ds:
            dom_events[d] += 1

    # leaf candidates: no match, not mapped, seen on enough items; the parent is the strongest co-occurring existing domain
    leaves = []
    for n in sorted(surfaces):
        if resolved[n] or len(label_items[n]) < leaf_min:
            continue
        shared = defaultdict(int)
        for e, ds in zip(events, ev_domains):
            if any(n in e["labels"][rel] for rel in BLIND_RELS_V4):
                for d in ds:
                    shared[d] += 1
        cands = [{"domain": d, "events": k, "domain_events": dom_events[d], "score": 2 * k / (ev_count[n] + dom_events[d])} for d, k in shared.items()]
        cands.sort(key=lambda c: (-c["score"], -c["events"], c["domain"]))
        cands = cands[:PARENT_CANDIDATES]
        facets = dict(sorted(label_facets[n].items()))
        primary = max(BLIND_RELS_V4, key=lambda r: (facets.get(r, 0), -BLIND_RELS_V4.index(r)))
        leaves.append({"label": display[n], "norm": n, "relation": primary, "facets": facets, "events": ev_count[n], "items": len(label_items[n]),
                       "world_frequency": ev_count[n] / total, "parent": cands[0]["domain"] if cands else None,
                       "parent_score": cands[0]["score"] if cands else None, "parent_candidates": cands})
    leaves.sort(key=lambda l: (-l["items"], -l["events"], l["norm"]))

    # co-occurrence: label pairs (kept from `pair_min` events) and domain pairs, each pair once, sorted
    pairs, dpairs = defaultdict(int), defaultdict(int)
    for e, ds in zip(events, ev_domains):
        ls = sorted({n for rel in BLIND_RELS_V4 for n in e["labels"][rel]})
        for i, a in enumerate(ls):
            for b in ls[i + 1:]:
                pairs[(a, b)] += 1
        dl = sorted(ds)
        for i, a in enumerate(dl):
            for b in dl[i + 1:]:
                dpairs[(a, b)] += 1
    label_pairs = sorted(([a, b, k] for (a, b), k in pairs.items() if k >= pair_min), key=lambda t: (-t[2], t[0], t[1]))
    domain_pairs = sorted(([a, b, k] for (a, b), k in dpairs.items()), key=lambda t: (-t[2], t[0], t[1]))
    return {"corpus": corpus, "prompt_versions": sorted({e["version"] for e in events}), "corpus_events": total, "corpus_items": len({e["item"] for e in events}),
            "frequency": frequency, "world_frequency": world, "synonyms": synonyms, "leaves": leaves,
            "matches": {n: [{"domain": d, "kind": k} for d, k in m.items()] for n, m in matches.items() if m},
            "cooccurrence": {"label_pairs": label_pairs, "domain_pairs": domain_pairs, "domains": dict(sorted(dom_events.items())), "pair_min_count": pair_min,
                             "labels": {n: ev_count[n] for n in sorted(ev_count)}}}


# ---- the records and the files ----
def records(res):
    """The refinement-log records of a result: `blind_frequency` (one per facet and label) and `leaf_candidate` (one per leaf), item = the corpus name, variant -1 (pooled),
    prompt version the corpus's latest. A frequency record's domain is `blind:<slug>` (a label namespace, never a pack id) with its `matched` existing domains; a leaf's
    domain is `new:<slug>`, its `listed` the co-occurring existing domains (strongest first) and `parent` the proposed one."""
    corpus = res["corpus"]
    pv = max(res["prompt_versions"]) if res["prompt_versions"] else 0
    base = {"item": corpus, "item_hash": rf.text_hash(corpus), "prompt_version": pv, "variant": -1}
    out = []
    for rel, labels in res["frequency"].items():
        for n, f in labels.items():
            out.append({**base, "relation": rel, "domain": f"blind:{rf.slug(n)}", "fit": f["events"], "source": "blind_frequency", "listed": [], "label": f["label"],
                        "events": f["events"], "items": f["items"], "world_frequency": res["world_frequency"][n], "matched": res["matches"].get(n, [])})
    for l in res["leaves"]:
        out.append({**base, "relation": l["relation"], "domain": f"new:{rf.slug(l['norm'])}", "fit": l["events"], "source": "leaf_candidate",
                    "listed": [c["domain"] for c in l["parent_candidates"]], "label": l["label"], "events": l["events"], "items": l["items"],
                    "world_frequency": l["world_frequency"], "facets": l["facets"], "parent": l["parent"], "parent_score": l["parent_score"]})
    return sorted(out, key=rf._key)


def _dump(obj):
    """A deterministic JSON text: sorted keys, one list element or one dict entry per line at the top level, compact below."""
    def c(x):
        return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    parts = []
    for k in sorted(obj):
        v = obj[k]
        if isinstance(v, list) and v:
            parts.append(f" {c(k)}: [\n" + ",\n".join("  " + c(x) for x in v) + "\n ]")
        elif isinstance(v, dict) and v:
            parts.append(f" {c(k)}: {{\n" + ",\n".join(f"  {c(a)}: {c(b)}" for a, b in sorted(v.items())) + "\n }")
        else:
            parts.append(f" {c(k)}: {c(v)}")
    return "{\n" + ",\n".join(parts) + "\n}\n"


def write(res, directory=REFINEMENT_DIR):
    """Write a result into the refinement directory: the log (`candidates_v1.jsonl`, the earlier records of this corpus replaced, every other record kept) and its
    summary, `label_cooccurrence_v1.json` (the latest corpus) and `blind_synonym_candidates_v1.jsonl`. Returns the paths written. Nothing else is touched: memberships
    are never written here."""
    d = Path(directory)
    d.mkdir(parents=True, exist_ok=True)
    rf.log_aggregates(records(res), d, res["corpus"], AGGREGATE_SOURCES)
    co = res["cooccurrence"]
    (d / COOCCURRENCE.name).write_text(_dump({"version": 1, "corpus": res["corpus"], "prompt_versions": res["prompt_versions"], "events": res["corpus_events"],
                                              "items": res["corpus_items"], **co}), encoding="utf-8")
    (d / SYNONYM_CANDIDATES.name).write_text("".join(json.dumps(s, sort_keys=True, ensure_ascii=False) + "\n" for s in res["synonyms"]), encoding="utf-8")
    return [d / "candidates_v1.jsonl", d / "summary_v1.json", d / COOCCURRENCE.name, d / SYNONYM_CANDIDATES.name]
