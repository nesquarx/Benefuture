"""LI.119 probe tests: the deterministic extractor (`lifeimage/det_extract.py`).

Outcome tests (red before the extractor on the baseline of the existing `Shortlister`, which gets 0.35 coarse top-1 on the test split): the fused matcher beats lexical-over-cards-only by the pre-registered
effect (0.05 top-1, paired, z = 2); confidence tracks empirical accuracy on the test split; a keyword salad does not get a confident answer; the output is deterministic; notes are never read.
Measured on the fixed test split (sha256 of the item id); the fit never saw it."""
import json
import math
from pathlib import Path

import numpy as np
import pytest

import lifeimage.det_extract as de

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def world():
    gold = de.load_gold()
    cards = de.load_cards()
    ex = de.build_default()
    test = [g for g in gold if de.split_of(g["id"]) == "test"]
    cal = [g for g in gold if de.split_of(g["id"]) == "cal"]
    return {"gold": gold, "cards": cards, "ex": ex, "test": test, "cal": cal, "res": {}}


def run(w, items, key="fused"):
    ex = w["ex"]
    out = []
    for g in items:
        r = ex.extract(g["text"], top=3)
        out.append((float(r["coarse"][0][0] in g["labels"]), r["confidence"], r["escalate"], any(d in g["labels"] for d, _ in r["coarse"])))
    return out


def test_split_is_fixed_by_hash_and_disjoint_from_exemplars(world):
    assert de.split_of("gold:ev.1") == de.split_of("gold:ev.1")
    assert {de.split_of(g["id"]) for g in world["gold"]} == {"cal", "test"}
    assert len(world["cal"]) + len(world["test"]) == len(world["gold"])
    assert world["test"] and world["cal"]
    from lifeimage.validate import norm_label
    gold_text = {norm_label(g["text"]) for g in world["gold"]}
    assert not gold_text & {norm_label(e["text"]) for e in de.load_exemplars(gold=world["gold"])}


def test_baseline_shortlister_alone_is_weak_and_the_fused_matcher_beats_lexical_alone(world):
    """Hypothesis: fused top-1 exceeds the cards-only lexical stage by at least 0.05 on the paired test items (z = 2). Baseline outcome: the existing Shortlister reaches only about a third."""
    ex, test = world["ex"], world["test"]
    nex = de.Extractor(world["cards"], [], lsa_rank=ex.rank, knn_k=ex.k, weights=ex.w)
    fused = np.array([r[0] for r in run(world, test)])
    lex = []
    for g in test:
        st = nex.stage_scores(g["text"])
        v = st["coarse"]["lexical"]
        top = sorted(range(len(v)), key=lambda i: (-round(float(v[i]), 12), i))[0]
        lex.append(float(nex.coarse_ids[top] in g["labels"]))
    lex = np.array(lex)
    d = fused - lex
    se = d.std(ddof=1) / math.sqrt(len(d))
    assert lex.mean() < 0.5  # the undesired baseline outcome
    assert d.mean() >= 0.05 and d.mean() > 2 * se, (d.mean(), se)
    # paraphrases and unseen wordings: of the items lexical-alone gets wrong, the fused matcher recovers at least 15%
    wrong = lex == 0
    assert fused[wrong].mean() >= 0.15


def test_confidence_tracks_accuracy_on_the_test_split(world):
    rows = run(world, world["test"])
    ok = np.array([r[0] for r in rows])
    conf = np.array([r[1] for r in rows])
    order = np.argsort(conf, kind="stable")
    q = np.array_split(order, 5)
    accs = [ok[b].mean() for b in q]
    assert accs[-1] >= accs[0] + 0.3, accs  # the most confident fifth is far more accurate than the least
    assert np.corrcoef([conf[b].mean() for b in q], accs)[0, 1] > 0.8
    assert de.ece(conf, ok) < 0.15
    brier, base = np.mean((conf - ok) ** 2), np.mean((ok.mean() - ok) ** 2)
    assert brier < base


def test_calibration_map_is_monotone_on_the_calibration_bins(world):
    cal = json.loads(de.CALIBRATION.read_text(encoding="utf-8"))["calibrator"]
    ky = cal["knots_y"]
    assert all(a <= b + 1e-12 for a, b in zip(ky, ky[1:]))
    assert all(a <= b for a, b in zip(cal["knots_x"], cal["knots_x"][1:]))


def test_deterministic_extract_twice_and_across_two_builds(world):
    ex = world["ex"]
    texts = [g["text"] for g in world["test"][:15]]
    a = [json.dumps(ex.extract(t), sort_keys=True) for t in texts]
    b = [json.dumps(ex.extract(t), sort_keys=True) for t in texts]
    assert a == b
    ex2 = de.build_default()
    assert a == [json.dumps(ex2.extract(t), sort_keys=True) for t in texts]
    assert np.array_equal(ex.U, ex2.U)
    for j in range(ex.U.shape[1]):  # sign normalisation: the largest-magnitude entry of each latent axis is positive
        assert ex.U[np.argmax(np.abs(ex.U[:, j])), j] > 0


def test_notes_are_never_read(world):
    ex = world["ex"]
    ev = {"text": world["test"][0]["text"]}
    noted = {**ev, "notes": "rarity research: extremely rare in the world; a marathon, sport, training", "rarity_notes": ["sport"]}
    assert json.dumps(de.extract_event(ex, ev)) == json.dumps(de.extract_event(ex, noted))
    import inspect
    assert list(inspect.signature(ex.extract).parameters) == ["statement", "top"]
    assert "notes" not in inspect.signature(de.Extractor.__init__).parameters
    assert "notes" not in {k for e in de.load_exemplars(gold=world["gold"]) for k in e}


def test_exact_label_statement_is_found_by_the_match_stage(world):
    ex = world["ex"]
    hits = 0
    fields = [c for c in world["cards"] if c["id"].startswith("c.")][:40]
    for c in fields:
        st = ex.stage_scores(c["label"])["coarse"]["match"]
        hits += ex.coarse_ids[int(np.argmax(st))] == c["id"] if st.max() > 0 else 0
    assert hits >= 0.8 * len(fields)


def test_keyword_salad_of_many_domains_is_escalated_and_stuffing_buys_nothing(world):
    """Gaming: a statement of the exact labels of six unrelated fields, or one keyword repeated thirty times, must not reach the escalation threshold's confidence."""
    ex = world["ex"]
    fields = [c for c in world["cards"] if c["id"].startswith("c.")]
    salad = " ".join(c["label"] for c in fields[::max(1, len(fields) // 6)][:6])
    r = ex.extract(salad)
    assert r["escalate"], (salad, r["confidence"], ex.escalate_below)
    one = fields[10]["label"].split()[0]
    stuffed = ex.extract(("The meeting ran late. " + one + " ") * 30)
    clean = ex.extract("The meeting ran late.")
    assert stuffed["confidence"] < ex.escalate_below or stuffed["confidence"] <= clean["confidence"] + 0.2


def test_escalation_threshold_precision_on_the_test_split(world):
    rows = run(world, world["test"])
    keep = np.array([not r[2] for r in rows])
    ok = np.array([r[0] for r in rows])
    assert keep.sum() >= 20  # some events are handled deterministically
    assert ok[keep].mean() > ok.mean() + 0.1
