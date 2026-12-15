"""Runner-strength check (`data/gold/runner_strength_predictions.md`): the same `blind.v5` prompt answered by a stronger runner, scored beside the low-effort run.

The strong answers live beside the low-effort ones as `*.strong.answers.jsonl` (fresh items: `blind.v5.fresh.var<v>.part0`; the two development controls, the
commuter cal.s08 and the ballot cal.s04: batch `blind.v5.strongctl.var<v>.part0.jsonl`, answers `blind.v5.controls.var<v>.part0.strong.answers.jsonl`). Their
`label_match` batches are `label_match.v1.strong_v5.part*.jsonl`. The measure is `blind_v5_report`'s: per (item, facet) the share of author labels judged
`match` plus half of those judged `partial`, over both variants; the author's rejected outcomes are not counted. No model is run here.
"""
from .label_match import DEVELOPMENT_ITEMS, HELD_OUT_FRESH, NEGATIVE_LABELS, PARTIAL_CREDIT


def cell_shares(judged, items, *, partial_credit=PARTIAL_CREDIT):
    """{item: {facet: share}} over `judged` ((task, answer) pairs) for the given item ids; rejected (negative) labels are left out."""
    rows = {}
    for t, a in judged:
        inp = t["input"]
        item, rel = inp["item"]["id"], inp["relation"]
        if item not in items or inp["author_label"] in NEGATIVE_LABELS.get(item, {}).get(rel, []):
            continue
        rows.setdefault(item, {}).setdefault(rel, []).append(a["verdict"])
    return {k: {rel: (v.count("match") + partial_credit * v.count("partial")) / len(v) for rel, v in sorted(per.items())} for k, per in sorted(rows.items())}


def mean_cells(shares, items):
    cells = [x for k in items for x in shares.get(k, {}).values()]
    return sum(cells) / len(cells) if cells else None


def compare(low_judged, strong_judged, *, threshold=0.10):
    """Side by side per item and facet: the low-effort share, the strong share and their difference, the fresh mean of both over the facets both have, and the
    pre-registered verdict (the strong fresh mean at least `threshold` above the low-effort one; None while a side is empty)."""
    fresh, dev = sorted(HELD_OUT_FRESH), list(DEVELOPMENT_ITEMS)
    items = set(fresh) | set(dev)
    low, strong = cell_shares(low_judged, items), cell_shares(strong_judged, items)
    table = {k: {rel: {"low": low.get(k, {}).get(rel), "strong": s, "diff": None if low.get(k, {}).get(rel) is None else s - low[k][rel]}
                 for rel, s in per.items()} for k, per in strong.items()}
    common = {k: {rel for rel in per if rel in low.get(k, {})} for k, per in strong.items()}
    mean = lambda d, ks: (lambda c: sum(c) / len(c) if c else None)([d[k][r] for k in ks if k in common for r in common[k]])
    out = {"cells": table, "fresh_cells": sum(len(common.get(k, ())) for k in fresh)}
    for name, ks in (("fresh", fresh), ("development", dev)):
        lo, st = mean(low, ks), mean(strong, ks)
        out[f"mean_{name}"] = {"low": lo, "strong": st, "diff": None if lo is None or st is None else st - lo}
    d = out["mean_fresh"]["diff"]
    out["prediction_fresh_rise_at_least_0.10"] = None if d is None else d >= threshold - 1e-12
    return out
