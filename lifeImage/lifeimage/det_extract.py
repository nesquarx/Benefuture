"""LI.119 (probe stage): a deterministic event-to-domain extractor with a calibrated confidence; below `detextract.escalate_below` the statement escalates to the LLM extractor.

It matches a given event statement against the bank (domain cards and labelled bank event statements) and nothing else: it never reads an event's rarity research notes (author correction;
only the final matcher that creates bank values does), the extra keys of an event dict are ignored, and `extract` takes the statement text alone. Gold is never read by the matcher; the
gold files are read only by `load_gold` for the calibration and test splits (`fit`, `measure`), and the fitted calibrator is stored in `data/library/detextract_calibration_v1.json`.

Stages, each a score per domain (coarse fields `c.*` take the maximum over their fine descendants, so a fine hit counts for its field):
1. exact, alias and normalised match (`domain_refine.match_label`) over the statement's 1-4-grams;
2. lexical: TF-IDF cosine (`label_map` tokens and field weights) over the domain cards plus the labelled exemplar statements of each domain (log-damped term frequency, so repetition buys little);
3. dense: LSA, the rank-`detextract.lsa_rank` truncated SVD of the stage-2 matrix (numpy, columns sign-normalised), cosine in the latent space;
4. kNN label transfer: the labels of the `detextract.knn_k` nearest exemplars in the stage-2 space and in the stage-3 space (similarity-weighted vote shares, averaged). Exemplars carry coarse labels,
   so this stage scores coarse fields only.
Fusion is a weighted sum (`detextract.fusion_weights`). Confidence is a Platt fit over (relative top-1/top-2 margin, cross-stage agreement, top score), made monotone by isotonic regression, fitted on
the calibration split only (`calibrate`). Gaming: keyword stuffing is bounded by the log-damped term frequency, by the margin (a salad of several domains' keywords splits the fused score) and by
agreement (stages disagree on a salad); see `tests/test_det_extract.py`."""
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from .domain_refine import domain_index, match_label
from .gaps import STOP
from .governed import governed
from .label_map import EXTRA_STOP, Shortlister, _tokens
from .validate import norm_label

ROOT = Path(__file__).resolve().parent.parent
CALIBRATION = ROOT / "data" / "library" / "detextract_calibration_v1.json"
STAGES = ("match", "lexical", "lsa", "knn")
KIND_ORDER = ("exact_label", "exact_alias", "normalised_label", "normalised_alias")
MAX_GRAM = 4
CAL_SHARE = 50  # percent of gold items (by hash of the item id) in the calibration split; the rest is the test split


# ---- data ----
def split_of(item_id):
    """'cal' or 'test', fixed by the sha256 of the item id (never by order or by seed)."""
    return "cal" if int(hashlib.sha256(item_id.encode("utf-8")).hexdigest()[:8], 16) % 100 < CAL_SHARE else "test"


def _rd(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


def _coarse(ids):
    return sorted({i for i in ids if i.startswith("c.")})


def load_gold(root=ROOT):
    """Gold events with coarse labels: [{id, text, labels, source}]. Coverage events (`expected_fields`), the held-out catalogue (`field_hints`, authored for the field) and the membership
    controls (the `fair` coarse domains of any relation). Only coarse `c.*` ids; no fine gold exists."""
    out = []
    for x in _rd(root / "data/gold/coverage_events_v0.jsonl"):
        out.append({"id": "gold:" + x["id"], "text": x["text"], "labels": _coarse(x["expected_fields"]), "source": "coverage"})
    for x in _rd(root / "data/events/catalogue_v1_heldout.jsonl"):
        out.append({"id": "heldout:" + x["id"], "text": x["text"], "labels": _coarse(x["field_hints"]), "source": "heldout"})
    for x in _rd(root / "data/gold/membership_wide_controls_v1.jsonl"):
        out.append({"id": "control:" + x["id"], "text": x["text"], "labels": _coarse(d for rel in x["fair"].values() for d in rel), "source": "controls"})
    return [g for g in out if g["labels"]]


def load_exemplars(root=ROOT, gold=None):
    """Labelled bank event statements (catalogue v1 and the seeded v2 draft, each with its field hints) as [{text, labels}], minus any whose normalised text is a gold text."""
    banned = {norm_label(g["text"]) for g in (gold if gold is not None else load_gold(root))}
    out = []
    for p in ("data/events/catalogue_v1.jsonl", "data/events/catalogue_v2_seeded_draft.jsonl"):
        for x in _rd(root / p):
            lab = _coarse(x["field_hints"])
            if lab and norm_label(x["text"]) not in banned:
                out.append({"text": x["text"], "labels": lab})
    return out


def load_cards(root=ROOT):
    from .render.basemap import load_all_cards
    return load_all_cards(root)


# ---- the extractor ----
class Extractor:
    def __init__(self, cards, exemplars, *, lsa_rank=None, knn_k=None, weights=None, exemplar_weight=None, stage1=None, calibrator=None, escalate_below=None):
        self.rank = governed("detextract.lsa_rank") if lsa_rank is None else lsa_rank
        self.k = governed("detextract.knn_k") if knn_k is None else knn_k
        self.w = dict(governed("detextract.fusion_weights") if weights is None else weights)
        self.ex_w = governed("detextract.exemplar_weight") if exemplar_weight is None else exemplar_weight
        self.s1 = governed("detextract.stage1_weights") if stage1 is None else stage1
        self.escalate_below = governed("detextract.escalate_below") if escalate_below is None else escalate_below
        self.calibrator = calibrator
        self.sl = Shortlister(cards)
        self.ids = sorted(c["id"] for c in cards)
        self.pos = {d: i for i, d in enumerate(self.ids)}
        self.index = domain_index(cards)
        # coarse field of every domain (itself, or the first coarse ancestor by placement parents)
        coarse = []
        for d in self.ids:
            x, seen = d, set()
            while x is not None and not x.startswith("c.") and x not in seen:
                seen.add(x)
                x = self.sl.parents.get(x)
            coarse.append(self.pos[x] if x is not None and x.startswith("c.") else -1)
        self.coarse_of = np.array(coarse)
        self.coarse_ids = [d for d in self.ids if d.startswith("c.")]
        self.cpos = {d: i for i, d in enumerate(self.coarse_ids)}
        self.cidx = np.array([self.pos[d] for d in self.coarse_ids])
        self.fine_mask = np.array([d.startswith("f.") for d in self.ids])
        self._build(exemplars)

    def _tf(self, parts_tokens):
        tf = {}
        for tokens, w in parts_tokens:
            for t in tokens:
                tf[t] = tf.get(t, 0.0) + w
        return tf

    def _build(self, exemplars):
        dom_tf = [self._tf(self.sl.parts[d]) for d in self.ids]
        ex = [(e, [l for l in e["labels"] if l in self.pos]) for e in exemplars]
        ex = [(e, ls) for e, ls in ex if ls]
        ex_tokens = [_tokens(e["text"]) for e, _ in ex]
        for (e, ls), toks in zip(ex, ex_tokens):
            for l in ls:
                tf = dom_tf[self.pos[l]]
                for t in toks:
                    tf[t] = tf.get(t, 0.0) + self.ex_w / len(ls)
        vocab = sorted({t for tf in dom_tf for t in tf})
        self.vocab = {t: i for i, t in enumerate(vocab)}
        n, v = len(self.ids), len(vocab)
        df = np.zeros(v)
        for tf in dom_tf:
            for t in tf:
                df[self.vocab[t]] += 1
        self.idf = np.log((n + 1) / (df + 1)) + 1.0
        D = np.zeros((n, v))
        for i, tf in enumerate(dom_tf):
            for t, x in tf.items():
                D[i, self.vocab[t]] = math.log1p(x)
        D *= self.idf
        D /= np.maximum(np.linalg.norm(D, axis=1, keepdims=True), 1e-12)
        self.D = D
        E = np.zeros((len(ex), v))
        for r, toks in enumerate(ex_tokens):
            for t in toks:
                if t in self.vocab:
                    E[r, self.vocab[t]] += 1
        E = np.log1p(E) * self.idf
        E /= np.maximum(np.linalg.norm(E, axis=1, keepdims=True), 1e-12)
        self.E = E
        self.ex_labels = [[self.cpos[l] for l in ls if l in self.cpos] for _, ls in ex]
        # LSA: SVD of the term-by-domain matrix, columns sign-normalised (largest-magnitude entry positive; ties to the lower row)
        U, S, _ = np.linalg.svd(D.T, full_matrices=False)
        r = min(self.rank, U.shape[1])
        U = U[:, :r].copy()
        for j in range(r):
            if U[np.argmax(np.abs(U[:, j])), j] < 0:
                U[:, j] = -U[:, j]
        self.U = U
        self.DL = D @ U
        self.EL = E @ U

    # -- stage scores, each an array over `ids` (match, lexical, lsa) or over coarse fields (knn) --
    def _qvec(self, text):
        q = np.zeros(len(self.vocab))
        for t in _tokens(text):
            if t in self.vocab:
                q[self.vocab[t]] += 1
        q = np.log1p(q) * self.idf
        nrm = np.linalg.norm(q)
        return q / nrm if nrm else q

    def _match(self, text):
        words = norm_label(text).split()
        sc = np.zeros(len(self.ids))
        for n in range(1, MAX_GRAM + 1):
            for i in range(len(words) - n + 1):
                g = words[i:i + n]
                if all(w in STOP or w in EXTRA_STOP for w in g) or (n == 1 and len(g[0]) < 3):
                    continue
                s = " ".join(g)
                got = match_label(s, [s], self.index)
                if not got:
                    continue
                lw = self.s1["len"][min(n, len(self.s1["len"])) - 1]
                for d, kind in got.items():
                    sc[self.pos[d]] = max(sc[self.pos[d]], self.s1["kind"][KIND_ORDER.index(kind)] * lw / math.sqrt(len(got)))
        return sc

    def _knn(self, sims):
        k = min(self.k, len(sims))
        order = sorted(range(len(sims)), key=lambda i: (-round(float(sims[i]), 12), i))[:k]
        votes = np.zeros(len(self.coarse_ids))
        tot = 0.0
        for i in order:
            w = max(float(sims[i]), 0.0)
            tot += w
            for l in self.ex_labels[i]:
                votes[l] += w / len(self.ex_labels[i])
        return votes / tot if tot > 0 else votes

    def _to_coarse(self, sc):
        out = np.zeros(len(self.coarse_ids))
        for i, c in enumerate(self.coarse_of):
            if c >= 0:
                j = self.cpos[self.ids[c]]
                if sc[i] > out[j]:
                    out[j] = sc[i]
        return out

    def stage_scores(self, text):
        """{stage: dict of arrays}: `all` over every domain (match, lexical, lsa) and `coarse` over coarse fields (all four stages; knn is the mean of its two spaces)."""
        q = self._qvec(text)
        lex = self.D @ q
        ql = q @ self.U
        ln = np.linalg.norm(ql)
        dn = np.linalg.norm(self.DL, axis=1)
        lsa = np.where(dn > 1e-12, (self.DL @ ql) / np.maximum(dn * ln, 1e-12), 0.0) if ln > 1e-12 else np.zeros(len(self.ids))
        mat = self._match(text)
        en = np.linalg.norm(self.EL, axis=1)
        sl = (self.EL @ ql) / np.maximum(en * ln, 1e-12) if ln > 1e-12 and len(en) else np.zeros(len(en))
        knn_a = self._knn(self.E @ q) if len(self.E) else np.zeros(len(self.coarse_ids))
        knn_b = self._knn(sl) if len(self.E) else np.zeros(len(self.coarse_ids))
        allv = {"match": mat, "lexical": lex, "lsa": lsa}
        coarse = {s: self._to_coarse(v) for s, v in allv.items()}
        coarse["knn"] = (knn_a + knn_b) / 2
        coarse["knn_lex"], coarse["knn_lsa"] = knn_a, knn_b
        return {"all": allv, "coarse": coarse}

    def fuse(self, st):
        return sum(self.w[s] * st["coarse"][s] for s in STAGES)

    def features(self, st, fused):
        order = sorted(range(len(fused)), key=lambda i: (-round(float(fused[i]), 12), i))
        f1, f2 = float(fused[order[0]]), float(fused[order[1]]) if len(order) > 1 else 0.0
        margin = (f1 - f2) / f1 if f1 > 1e-12 else 0.0
        top = order[0]
        agree = 0
        for s in STAGES:
            v = st["coarse"][s]
            if v.max() > 1e-12 and sorted(range(len(v)), key=lambda i: (-round(float(v[i]), 12), i))[0] == top:
                agree += 1
        return [margin, agree / len(STAGES), min(f1, 1.0)]

    def confidence(self, feats):
        return 0.0 if self.calibrator is None else apply_calibrator(self.calibrator, feats)

    def extract(self, statement, top=5):
        """Ranked domains with scores and a calibrated confidence for one statement (text only). `coarse` and `fine` are [(id, fused or lexical-lsa score)]; `escalate` is True below the threshold.
        The fine ranking fuses the match, lexical and LSA stages (the kNN stage has no fine labels), with the weights renormalised."""
        st = self.stage_scores(statement)
        fused = self.fuse(st)
        feats = self.features(st, fused)
        conf = self.confidence(feats)
        o = sorted(range(len(fused)), key=lambda i: (-round(float(fused[i]), 12), i))[:top]
        w3 = sum(self.w[s] for s in STAGES[:3]) or 1.0
        fs = sum(self.w[s] * st["all"][s] for s in STAGES[:3]) / w3
        fs = np.where(self.fine_mask, fs, -1.0)
        fo = sorted(range(len(fs)), key=lambda i: (-round(float(fs[i]), 12), i))[:top]
        return {"coarse": [(self.coarse_ids[i], round(float(fused[i]), 12)) for i in o], "fine": [(self.ids[i], round(float(fs[i]), 12)) for i in fo],
                "confidence": round(float(conf), 12), "escalate": conf < self.escalate_below, "features": [round(x, 12) for x in feats],
                "stages": {s: self.coarse_ids[int(np.argmax(st["coarse"][s]))] if st["coarse"][s].max() > 1e-12 else None for s in STAGES}}


# ---- calibration ----
def _platt_fit(X, y, iters=50, l2=1e-2):
    X = np.hstack([np.ones((len(X), 1)), np.asarray(X, float)])
    w = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-X @ w))
        g = X.T @ (p - y) + l2 * w
        H = (X.T * (p * (1 - p))) @ X + l2 * np.eye(len(w))
        w -= np.linalg.solve(H, g)
    return w


def _platt(w, X):
    X = np.hstack([np.ones((len(X), 1)), np.asarray(X, float)])
    return 1 / (1 + np.exp(-X @ w))


def _isotonic(x, y):
    """Pool-adjacent-violators: knots (x ascending, ties by index) -> non-decreasing fitted values."""
    order = sorted(range(len(x)), key=lambda i: (x[i], i))
    blocks = []  # [sum y, count, max x]
    for i in order:
        blocks.append([float(y[i]), 1, float(x[i])])
        while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] > blocks[-1][0] / blocks[-1][1]:
            b = blocks.pop()
            blocks[-1][0] += b[0]
            blocks[-1][1] += b[1]
            blocks[-1][2] = b[2]
    return [b[2] for b in blocks], [b[0] / b[1] for b in blocks]


def fit_calibrator(feats, correct):
    """Platt over the features, then isotonic on the Platt score; a dict of plain numbers (JSON-able)."""
    w = _platt_fit(feats, np.asarray(correct, float))
    kx, ky = _isotonic(list(_platt(w, feats)), list(correct))
    return {"platt": [float(x) for x in w], "knots_x": kx, "knots_y": ky}


def apply_calibrator(cal, feats):
    p = float(_platt(np.array(cal["platt"]), [feats])[0])
    kx, ky = cal["knots_x"], cal["knots_y"]
    for x, y in zip(kx, ky):
        if p <= x:
            return y
    return ky[-1]


def ece(conf, correct, bins=10):
    conf, correct = np.asarray(conf, float), np.asarray(correct, float)
    tot = 0.0
    for b in range(bins):
        m = (conf >= b / bins) & ((conf < (b + 1) / bins) | (b == bins - 1) & (conf <= 1.0))
        if m.any():
            tot += m.mean() * abs(conf[m].mean() - correct[m].mean())
    return tot


def choose_threshold(conf, correct, target, min_n=20):
    """The lowest confidence t whose cal-split precision over {conf >= t} is at least `target` with at least `min_n` items; if none, the t of the best precision with `min_n` items.
    Returns (t, how)."""
    conf, correct = np.asarray(conf, float), np.asarray(correct, float)
    best = None
    for t in sorted(set(conf.tolist())):
        m = conf >= t
        if m.sum() < min_n:
            continue
        prec = correct[m].mean()
        if prec >= target:
            return float(t), "target"
        if best is None or prec > best[1]:
            best = (float(t), prec)
    return (best[0] if best else 1.0), "best_available"


def build_default(root=ROOT):
    """The extractor with the fitted governed values (the calibration JSON written by `tools/detextract_probe.py`) over the bank's cards and exemplars."""
    c = json.loads((root / "data/library/detextract_calibration_v1.json").read_text(encoding="utf-8"))
    return Extractor(load_cards(root), load_exemplars(root), lsa_rank=c["lsa_rank"], knn_k=c["knn_k"], weights=c["weights"], calibrator=c["calibrator"], escalate_below=c["escalate_below"])


def extract_event(ex, event):
    """Extract for an event dict: only its `text` is read; every other key (rarity research notes included) is ignored."""
    return ex.extract(event["text"])


def ranked_ids(ex, text):
    return [d for d, _ in ex.extract(text, top=len(ex.coarse_ids))["coarse"]]
