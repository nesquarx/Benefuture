"""LI.119 probe: fit the deterministic extractor's governed values on the calibration split, measure on the test split, write the calibration JSON and the report.

Usage: python tools/detextract_probe.py [--write]   (from lifeImage/; without --write it prints the report)."""
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lifeimage import det_extract as de  # noqa: E402
from lifeimage.governed import governed  # noqa: E402

ROOT = de.ROOT
REPORT = ROOT / "data/library/statements/detextract_probe.md"


def scores(ex, items):
    out = []
    for g in items:
        st = ex.stage_scores(g["text"])
        out.append(st)
    return out


def truth_mask(ex, items):
    m = np.zeros((len(items), len(ex.coarse_ids)), bool)
    for r, g in enumerate(items):
        for l in g["labels"]:
            if l in ex.cpos:
                m[r, ex.cpos[l]] = True
    return m


def top_k_hit(score_mat, truth, k):
    """per-item 0/1: a true label among the k highest (ties by index)."""
    hits = []
    for s, t in zip(score_mat, truth):
        order = sorted(range(len(s)), key=lambda i: (-round(float(s[i]), 12), i))[:k]
        hits.append(float(any(t[i] for i in order)))
    return np.array(hits)


def stage_mat(sts, stage):
    return np.array([st["coarse"][stage] for st in sts])


def paired(a, b, z=2.0):
    d = np.asarray(a) - np.asarray(b)
    se = d.std(ddof=1) / math.sqrt(len(d))
    return d.mean(), se, bool(d.mean() > z * se)


def wilson(p, n, z=1.96):
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return c - h, c + h


def main(write=False):
    gold = de.load_gold()
    cards = de.load_cards()
    ex_data = de.load_exemplars(gold=gold)
    cal = [g for g in gold if de.split_of(g["id"]) == "cal"]
    test = [g for g in gold if de.split_of(g["id"]) == "test"]
    L = [f"# Deterministic extractor probe (LI.119)\n", f"Gold items {len(gold)}: calibration {len(cal)}, test {len(test)} (sha256 of the item id, `det_extract.split_of`); exemplars {len(ex_data)} bank statements (never gold).\n"]
    # --- baseline: the existing shortlister alone, cards only
    base = de.Extractor(cards, [], lsa_rank=10)
    sl = base.sl

    def sl_top1(items):
        hits = []
        for g in items:
            rk = [cid for _, cid in sl.ranked(g["text"])]
            seen, top = set(), []
            for cid in rk:
                x = cid
                chain = set()
                while x is not None and not x.startswith("c.") and x not in chain:
                    chain.add(x)
                    x = sl.parents.get(x)
                if x and x.startswith("c.") and x not in seen:
                    seen.add(x)
                    top.append(x)
                if len(top) >= 3:
                    break
            hits.append((float(bool(top) and top[0] in g["labels"]), float(any(t in g["labels"] for t in top))))
        return np.array(hits)
    b_cal, b_test = sl_top1(cal), sl_top1(test)
    L.append(f"Baseline (the existing `Shortlister`, cards only, coarse via fine ancestors): top-1 cal {b_cal[:,0].mean():.3f}, test {b_test[:,0].mean():.3f}; top-3 cal {b_cal[:,1].mean():.3f}, test {b_test[:,1].mean():.3f}.\n")
    # --- choose rank and k on cal
    ranks = {}
    for r in (100, 200, 400, 800):
        e = de.Extractor(cards, ex_data, lsa_rank=r, knn_k=10)
        sts = scores(e, cal)
        tr = truth_mask(e, cal)
        ranks[r] = (top_k_hit(stage_mat(sts, "lsa"), tr, 1).mean(), top_k_hit(stage_mat(sts, "knn"), tr, 1).mean())
    best_r = max(ranks, key=lambda r: (ranks[r][0], -r))
    ks = {}
    for k in (5, 10, 20, 40):
        e = de.Extractor(cards, ex_data, lsa_rank=best_r, knn_k=k)
        sts = scores(e, cal)
        ks[k] = top_k_hit(stage_mat(sts, "knn"), truth_mask(e, cal), 1).mean()
    best_k = max(ks, key=lambda k: (ks[k], -k))
    L.append(f"Rank sweep (cal top-1 of LSA / kNN): {json.dumps({r: [round(a, 3), round(b, 3)] for r, (a, b) in ranks.items()})}; chosen rank {best_r}. k sweep (cal kNN top-1): {json.dumps({k: round(v, 3) for k, v in ks.items()})}; chosen k {best_k}.\n")
    ex = de.Extractor(cards, ex_data, lsa_rank=best_r, knn_k=best_k)
    nex = de.Extractor(cards, [], lsa_rank=best_r, knn_k=best_k)  # cards only (ablation)
    sc_cal, sc_test = scores(ex, cal), scores(ex, test)
    t_cal, t_test = truth_mask(ex, cal), truth_mask(ex, test)
    # --- weights on cal (grid step 0.1)
    M = np.stack([stage_mat(sc_cal, s) for s in de.STAGES])  # (4, n, c)
    bestw, bestacc = None, -1
    for w in itertools.product(range(11), repeat=3):
        if sum(w) > 10:
            continue
        ww = list(w) + [10 - sum(w)]
        fused = np.tensordot(np.array(ww) / 10, M, axes=1)
        acc = top_k_hit(fused, t_cal, 1).mean() + 0.01 * top_k_hit(fused, t_cal, 3).mean()
        if acc > bestacc + 1e-12:
            bestacc, bestw = acc, ww
    weights = {s: w / 10 for s, w in zip(de.STAGES, bestw)}
    ex.w = dict(weights)
    L.append(f"Fusion weights (grid step 0.1 on cal top-1, top-3 as tie-break): {weights}.\n")
    # --- confidence
    def fz(e, sts):
        F, ok = [], []
        for st in sts:
            f = e.fuse(st)
            F.append(e.features(st, f))
        return np.array(F)
    fused_cal = np.array([ex.fuse(s) for s in sc_cal])
    fused_test = np.array([ex.fuse(s) for s in sc_test])
    ok_cal = top_k_hit(fused_cal, t_cal, 1)
    ok_test = top_k_hit(fused_test, t_test, 1)
    F_cal, F_test = fz(ex, sc_cal), fz(ex, sc_test)
    cal_fit = de.fit_calibrator(F_cal, ok_cal)
    conf_cal = np.array([de.apply_calibrator(cal_fit, f) for f in F_cal])
    conf_test = np.array([de.apply_calibrator(cal_fit, f) for f in F_test])
    target = governed("detextract.precision_target")
    thr, how = de.choose_threshold(conf_cal, ok_cal, target)
    # --- accuracy table
    rows = []
    for name, sts_c, sts_t, key in (("1 match", sc_cal, sc_test, "match"), ("2 lexical, cards only", None, None, None), ("2 lexical + exemplars", sc_cal, sc_test, "lexical"),
                                    ("3 LSA", sc_cal, sc_test, "lsa"), ("4 kNN (lex+LSA)", sc_cal, sc_test, "knn"), ("4a kNN lexical space", sc_cal, sc_test, "knn_lex"), ("4b kNN LSA space", sc_cal, sc_test, "knn_lsa")):
        if key is None:
            nt = scores(nex, test)
            nc = scores(nex, cal)
            m_t, m_c = stage_mat(nt, "lexical"), stage_mat(nc, "lexical")
        else:
            m_t, m_c = stage_mat(sts_t, key), stage_mat(sts_c, key)
        rows.append((name, top_k_hit(m_c, t_cal, 1), top_k_hit(m_c, t_cal, 3), top_k_hit(m_t, t_test, 1), top_k_hit(m_t, t_test, 3), m_t))
    rows.append(("fused", ok_cal, top_k_hit(fused_cal, t_cal, 3), ok_test, top_k_hit(fused_test, t_test, 3), fused_test))
    L.append("## Coarse-field accuracy (a true field among the top k; 150-ish items per split, see Wilson interval for the test top-1)\n")
    L.append("| stage | cal top-1 | cal top-3 | test top-1 | test top-3 | test top-1 95% interval |\n|---|---|---|---|---|---|")
    for name, c1, c3, t1, t3, _ in rows:
        lo, hi = wilson(t1.mean(), len(t1))
        L.append(f"| {name} | {c1.mean():.3f} | {c3.mean():.3f} | {t1.mean():.3f} | {t3.mean():.3f} | {lo:.2f}-{hi:.2f} |")
    L.append(f"| baseline Shortlister (cards) | {b_cal[:,0].mean():.3f} | {b_cal[:,1].mean():.3f} | {b_test[:,0].mean():.3f} | {b_test[:,1].mean():.3f} | |")
    # paired tests (hypotheses stated in the pre-registration below)
    lex_cards_t = rows[1][3]
    d1 = paired(ok_test, lex_cards_t)
    d2 = paired(ok_test, rows[2][3])
    d3 = paired(rows[3][3], rows[2][3])
    L.append(f"\nPaired on the test items: fused minus lexical-cards-only {d1[0]:+.3f} (se {d1[1]:.3f}, beats z=2: {d1[2]}); fused minus lexical+exemplars {d2[0]:+.3f} (se {d2[1]:.3f}, {d2[2]}); LSA minus lexical+exemplars {d3[0]:+.3f} (se {d3[1]:.3f}, {d3[2]}).\n")
    # by source
    L.append("Fused test top-1 by source: " + ", ".join(f"{s} {ok_test[[i for i, g in enumerate(test) if g['source'] == s]].mean():.3f} (n={sum(g['source'] == s for g in test)})" for s in ("coverage", "heldout", "controls") if any(g['source'] == s for g in test)) + ".\n")
    # novelty: max exemplar cosine in the lexical space
    nov = []
    for g in test:
        q = ex._qvec(g["text"])
        nov.append(float((ex.E @ q).max()) if len(ex.E) else 0.0)
    nov = np.array(nov)
    low = nov < 0.5
    L.append(f"Leakage check: test items whose nearest exemplar has lexical cosine below 0.5 (novel wording): {int(low.sum())} of {len(test)}; fused top-1 there {ok_test[low].mean():.3f}, on the rest {ok_test[~low].mean():.3f}.\n")
    # fine: field-consistent
    fc = []
    for g in test:
        r = ex.extract(g["text"], top=3)
        anc = []
        for d, _ in r["fine"]:
            x, seen = d, set()
            while x is not None and not x.startswith("c.") and x not in seen:
                seen.add(x)
                x = ex.sl.parents.get(x)
            anc.append(x)
        fc.append((float(bool(anc) and anc[0] in g["labels"]), float(any(a in g["labels"] for a in anc))))
    fc = np.array(fc)
    L.append(f"Fine level: no fine-labelled gold exists, so fine exact accuracy is not measurable. Field-consistency of the fine ranking (the top fine domain sits under a true field / one of the top 3 does): test {fc[:,0].mean():.3f} / {fc[:,1].mean():.3f}, against the coarse fused {ok_test.mean():.3f} / {rows[-1][4].mean():.3f}.\n")
    # --- confidence report
    e_cal, e_test = de.ece(conf_cal, ok_cal), de.ece(conf_test, ok_test)
    L.append(f"## Confidence\n\nExpected calibration error (10 equal-width bins): cal {e_cal:.3f} (fitted there), test {e_test:.3f}. Brier test {np.mean((conf_test - ok_test) ** 2):.3f} (constant-rate baseline {np.mean((ok_cal.mean() - ok_test) ** 2):.3f}).\n")
    L.append("Test coverage versus precision by confidence threshold (the curve):\n\n| confidence >= | coverage test | precision test | coverage cal | precision cal |\n|---|---|---|---|---|")
    for t in sorted({0.0, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, round(thr, 3)}):
        mt, mc = conf_test >= t, conf_cal >= t
        L.append(f"| {t:.3f} | {mt.mean():.2f} | {ok_test[mt].mean() if mt.any() else float('nan'):.3f} | {mc.mean():.2f} | {ok_cal[mc].mean() if mc.any() else float('nan'):.3f} |")
    mt = conf_test >= thr
    mc = conf_cal >= thr
    L.append(f"\nEscalation threshold `detextract.escalate_below` = {thr:.4f} ({how}: the lowest confidence whose cal-split precision over the items at or above it is at least {target} with at least 20 items; else the best precision available). At it: cal coverage {mc.mean():.2f}, precision {ok_cal[mc].mean() if mc.any() else float('nan'):.3f}; test coverage {mt.mean():.2f}, precision {ok_test[mt].mean() if mt.any() else float('nan'):.3f} (n={int(mt.sum())}).\n")
    # monotone bins on test
    order = np.argsort(conf_test, kind="stable")
    bins = np.array_split(order, 5)
    L.append("Test quintiles by confidence (mean confidence, accuracy): " + "; ".join(f"{conf_test[b].mean():.2f}/{ok_test[b].mean():.2f}" for b in bins) + ".\n")
    # LSA vs lexical examples
    lsa_win = [i for i in range(len(test)) if rows[3][3][i] == 1 and rows[2][3][i] == 0]
    lex_win = [i for i in range(len(test)) if rows[3][3][i] == 0 and rows[2][3][i] == 1]
    red = lambda i: " ".join(test[i]["text"].split()[:4]) + " ..."
    L.append(f"## LSA versus lexical (test)\n\nLSA right and lexical+exemplars wrong: {len(lsa_win)}; lexical right and LSA wrong: {len(lex_win)}. Redacted (first four words, id): LSA wins {[(red(i), test[i]['id']) for i in lsa_win[:5]]}; lexical wins {[(red(i), test[i]['id']) for i in lex_win[:5]]}.\n")
    # --- outputs
    result = {"lsa_rank": best_r, "knn_k": best_k, "weights": weights, "escalate_below": thr, "how": how, "calibrator": cal_fit}
    L.append("```json\n" + json.dumps({k: v for k, v in result.items() if k != "calibrator"}) + "\n```\n")
    text = "\n".join(L)
    print(text)
    if write:
        de.CALIBRATION.write_text(json.dumps({"lsa_rank": best_r, "knn_k": best_k, "weights": weights, "escalate_below": thr, "calibrator": cal_fit}, indent=1) + "\n", encoding="utf-8")
        REPORT.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main("--write" in sys.argv)
