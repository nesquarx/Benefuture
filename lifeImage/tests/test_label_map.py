"""`label_map.v1` (LI.67, LI.68, LI.71, LI.76, LI.77): wave 1's blind labels are mapped onto domains by a cheap, reusable pass. This file states, first, the outcome of the
repository before any mapping pass (the 26 coarse fields that look unreached have hinting statements and no mapped events) and then what the pass must do: the label set,
the deterministic shortlist and its recall on the known synonyms, the task and its validator, the batch layout (main and check sets), and the ingest (synonym log, leaf and
relation candidates, the per-event domain view that lets the gap report count mapped coverage). No model is run; the wave-1 answers are gitignored, so everything runs on
small fixtures and on the committed records."""
import json
from pathlib import Path

import pytest

import lifeimage.label_map as lm
from lifeimage.validate import ValidationError

ROOT = Path(__file__).resolve().parent.parent
GAPS = ROOT / "data" / "events" / "gaps_wave1.json"
PREDICTIONS = ROOT / "data" / "refinement" / "label_map_predictions.md"


# ---- the baseline: no mapping pass has run ----
def test_baseline_unreached_fields_have_hinting_statements_but_no_mapped_events():
    f = json.loads(GAPS.read_text(encoding="utf-8"))["fields"]
    unreached = f["unreached_with_fine"]
    assert len(unreached) == 26 and f["reached_with_fine"] == 221
    for field in unreached:
        assert f["hint_statements"][field] > 0, field
        assert f["events_per_field_with_fine"][field] == 0, field


def test_baseline_has_no_label_map_results_yet_or_they_are_pre_registered_first():
    # the pre-registration is committed before any answer exists; the results file may not exist without it
    assert PREDICTIONS.exists()
    text = PREDICTIONS.read_text(encoding="utf-8")
    assert text.index("Pre-registration") < (text.index("## Measured") if "## Measured" in text else len(text))
    for needle in ("240", "5%", "70%", "0.5"):
        assert needle in text


# ---- fixtures ----
def card(id_, label, desc="", aliases=(), parent=None, level=None):
    return {"id": id_, "label": label, "aliases": [{"lang": "en", "text": a} for a in aliases], "description": desc, "level": level or ("fine" if id_.startswith("f.") else "coarse"),
            "links": [{"id": parent, "rel": "upstream", "weight": 1.0}] if parent else []}


CARDS = [
    card("s.work", "Work and livelihood", "Jobs, trades and professions"),
    card("c.metalwork", "Metalwork and welding", "Cutting, joining and shaping metal in workshops and factories", parent="s.work"),
    card("c.baking", "Baking", "Making bread, cakes and pastry in an oven", parent="s.work"),
    card("c.gambling", "Gambling", "Betting money on the outcome of games, races and lotteries", parent="s.work"),
    card("f.arc_welding", "arc welding", "Joining metal with an electric arc", aliases=("stick welding",), parent="c.metalwork"),
    card("f.sourdough", "sourdough bread", "Bread leavened with a wild yeast starter", parent="c.baking"),
    card("f.lottery_ticket", "lottery tickets", "Buying a ticket that wins a prize by chance", parent="c.gambling"),
    card("f.accounting", "accounting", "Recording and reporting financial information", parent="s.work"),
]


def label_stat(facet, label, gloss, items, events=None, examples=None):
    return {"facet": facet, "norm": lm.norm_label(label), "label": label, "gloss": gloss, "items": list(items), "events": events or len(items),
            "examples": examples or [{"item": i, "text": f"example for {i}"} for i in items[:2]]}


# ---- the label set ----
def test_label_set_keeps_unmatched_labels_seen_on_enough_items_and_drops_exact_and_normalised_matches():
    stats = {
        ("form", "arc welding"): label_stat("form", "Arc welding", "joining metal", ["a", "b"]),           # matches a domain label (case aside)
        ("form", "stick welding"): label_stat("form", "stick-welding", "welding with a rod", ["a", "b"]),  # matches an alias after normalisation
        ("form", "welding rods"): label_stat("form", "welding rods", "rods used to weld", ["a", "b", "c"]),
        ("content", "tiny rarity"): label_stat("content", "tiny rarity", "seen once", ["a"]),
    }
    got = lm.label_set(stats, CARDS, min_count=2)
    assert [s["norm"] for s in got] == ["welding rods"]
    assert [s["norm"] for s in lm.label_set(stats, CARDS, min_count=1)] == ["welding rods", "tiny rarity"]  # facet order: form before content


def test_min_count_is_a_governed_threshold():
    from lifeimage.governed import governed
    assert governed("labelmap.min_count") == 2


def test_governed_values_of_the_label_map_are_listed_in_the_readme():
    from lifeimage.governed import GOVERNED
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    keys = [k for k in GOVERNED if k.startswith("labelmap.")]
    assert len(keys) == 6
    for k in keys:
        assert GOVERNED[k]["source"].strip() and k in readme, k


def test_the_committed_prepare_record_states_the_label_count_recall_and_batches():
    rec = json.loads((ROOT / "data" / "refinement" / "label_map_prepare_v1.json").read_text(encoding="utf-8"))
    assert rec["labelmap.min_count"] == 2 and rec["labels"] >= rec["batches"]["tasks"] > 0
    assert rec["labels"] - rec["batches"]["tasks"] == len(rec["labels_without_candidates"])
    assert rec["batches"]["main"] == -(-rec["batches"]["tasks"] // lm.MAX_TASKS)
    assert rec["batches"]["check_tasks"] == round(rec["batches"]["tasks"] * 0.1)
    for r in rec["recall"].values():
        assert 0 <= r["recall"] <= r["recall_field"] <= 1 and r["n"] == rec["recall_cases"]
    assert rec["recall"]["top10+5parents"]["recall_field"] >= 0.85  # the parent-level candidates met the target the plain top 10 did not


# ---- the shortlist ----
def test_shortlist_ranks_the_domain_whose_text_the_label_and_gloss_share_and_gives_the_parent():
    sl = lm.Shortlister(CARDS)
    got = sl.shortlist("welding rods", "consumable rods used to weld metal", k=3)
    assert got[0]["id"] in ("f.arc_welding", "c.metalwork")
    assert {"f.arc_welding", "c.metalwork"} <= {g["id"] for g in got}
    top = next(g for g in got if g["id"] == "f.arc_welding")
    assert top["parent"] == {"id": "c.metalwork", "label": "Metalwork and welding"}
    assert top["level"] == "fine" and top["description"]


def test_shortlist_is_deterministic_and_has_at_most_k_candidates_with_ties_by_id():
    sl = lm.Shortlister(CARDS)
    a = sl.shortlist("lucky draw", "a chance to win", k=4)
    assert a == lm.Shortlister(list(reversed(CARDS))).shortlist("lucky draw", "a chance to win", k=4)
    assert len(a) <= 4 and [g["id"] for g in a][0] in ("f.lottery_ticket", "c.gambling")


def test_hidden_text_is_removed_from_the_domain_before_scoring():
    sl = lm.Shortlister(CARDS)
    shown = sl.shortlist("sourdough bread", "bread from a starter", k=1)[0]
    assert shown["id"] == "f.sourdough"
    hidden = sl.shortlist("sourdough bread", "bread from a starter", k=3, hide={"f.sourdough": ["sourdough bread"]})
    assert "f.sourdough" in [g["id"] for g in hidden]  # the description still carries it, so it stays findable


def test_recall_counts_the_known_domains_found_in_the_top_k_with_their_matching_text_hidden():
    cases = [{"label": "tig welding", "gloss": "welding with a tungsten electrode", "domain": "f.arc_welding", "hide": "arc welding"},
             {"label": "wild yeast loaf", "gloss": "bread leavened with a wild yeast starter", "domain": "f.sourdough", "hide": "sourdough bread"},
             {"label": "xylophone", "gloss": "a musical instrument", "domain": "f.accounting", "hide": "accounting"}]
    r = lm.shortlist_recall(lm.Shortlister(CARDS), cases, k=2)
    assert r["n"] == 3 and r["hits"] == 2 and r["recall"] == pytest.approx(2 / 3)
    assert [m["label"] for m in r["misses"]] == ["xylophone"]


# ---- the task, its batches and its validator ----
def shortlist_of(*ids):
    return [{"id": i, "label": i, "level": "fine", "parent": None, "description": "d"} for i in ids]


def make_task(label="welding rods", shortlist=("f.arc_welding", "c.metalwork", "c.baking")):
    return lm.task_line({"facet": "form", "norm": label, "label": label, "gloss": "g", "examples": [{"item": "a", "text": "x"}, {"item": "b", "text": "y"}]}, shortlist_of(*shortlist),
                        variant=0)


def test_task_shows_label_facet_gloss_two_examples_and_the_shortlist_with_fixed_verdicts():
    t = json.loads(make_task())
    assert t["task_type"] == "label_map" and t["allowed_verdicts"] == ["matches", "none"]
    inp = t["input"]
    assert inp["label"] == "welding rods" and inp["facet"] == "form" and inp["gloss"] == "g" and len(inp["examples"]) == 2
    assert [c["id"] for c in inp["shortlist"]] == ["f.arc_welding", "c.metalwork", "c.baking"]


def test_batches_are_25_tasks_with_a_stable_prefix_in_the_header_only(tmp_path):
    labels = [{"facet": "form", "norm": f"label {i}", "label": f"label {i}", "gloss": "g", "examples": []} for i in range(60)]
    short = {("form", s["norm"]): shortlist_of("f.arc_welding", "c.baking") for s in labels}
    parts = lm.build_batches(labels, short, variant=0)
    assert [len(p) - 1 for p in parts.values()] == [25, 25, 10]
    headers = {p[0] for p in parts.values()}
    assert len(headers) == 1  # the same prefix in every file, so the runner's cache hits
    assert "label_map" in json.loads(next(iter(headers)))["task_type"]
    assert all(json.loads(l)["kind"] == "task" for p in parts.values() for l in p[1:])


def test_check_sample_is_a_tenth_of_the_labels_drawn_deterministically_and_read_with_the_second_variant():
    labels = [{"facet": "form", "norm": f"label {i}", "label": f"label {i}", "gloss": "g", "examples": []} for i in range(200)]
    a, b = lm.check_sample(labels), lm.check_sample(list(reversed(labels)))
    assert a == b and len(a) == 20
    short = {("form", s["norm"]): shortlist_of("f.arc_welding", "f.sourdough") for s in a}
    parts = lm.build_batches(a, short, variant=1)
    tasks = [json.loads(l) for p in parts.values() for l in p[1:]]
    assert {t["variant"] for t in tasks} == {1}
    assert len(tasks) == 20


def answer(task, verdict="matches", **extra):
    base = {"task_id": task["task_id"], "task_type": "label_map", "input_hash": task["input_hash"], "variant": task["variant"], "model": "m", "prompt_version": 1, "verdict": verdict,
            "reason": "r"}
    base.update(extra)
    return base


def test_validator_accepts_matches_from_the_shortlist_and_none_with_a_rejected_candidate():
    t = json.loads(make_task())
    ok = answer(t, matches=[{"domain": "f.arc_welding", "kind": "narrower", "confidence": 8}, {"domain": "c.metalwork", "kind": "related", "confidence": 4}])
    assert lm.validate_label_map_answer(ok, t) is ok
    none = answer(t, "none", best_rejected="c.baking")
    assert lm.validate_label_map_answer(none, t) is none


@pytest.mark.parametrize("extra,verdict", [
    ({"matches": [{"domain": "f.sourdough", "kind": "synonym", "confidence": 5}]}, "matches"),                     # not on the shortlist
    ({"matches": [{"domain": "f.arc_welding", "kind": "parent", "confidence": 5}]}, "matches"),                    # kind outside the set
    ({"matches": [{"domain": "f.arc_welding", "kind": "synonym", "confidence": 11}]}, "matches"),                  # confidence out of range
    ({"matches": []}, "matches"),                                                                                  # neither matches nor none
    ({"matches": [{"domain": d, "kind": "related", "confidence": 3} for d in ("f.arc_welding", "c.metalwork", "c.baking", "c.baking")]}, "matches"),  # more than 3
    ({"matches": [{"domain": "f.arc_welding", "kind": "synonym", "confidence": 5}, {"domain": "f.arc_welding", "kind": "related", "confidence": 2}]}, "matches"),  # repeated domain
    ({}, "none"),                                                                                                  # none without a best rejected candidate
    ({"best_rejected": "f.sourdough"}, "none"),                                                                    # rejected candidate not on the shortlist
    ({"best_rejected": "c.baking", "matches": [{"domain": "c.baking", "kind": "related", "confidence": 2}]}, "none"),  # both
])
def test_validator_refuses_bad_answers(extra, verdict):
    t = json.loads(make_task())
    with pytest.raises(ValidationError):
        lm.validate_label_map_answer(answer(t, verdict, **extra), t)


def test_batch_validator_runs_label_map_answers_through_the_shared_validator():
    from lifeimage.validate import validate_answers
    parts = lm.build_batches([{"facet": "form", "norm": "welding rods", "label": "welding rods", "gloss": "g", "examples": []}],
                             {("form", "welding rods"): shortlist_of("f.arc_welding", "c.baking")}, variant=0)
    lines = next(iter(parts.values()))
    t = json.loads(lines[1])
    model = json.loads(lines[0])["model"]
    good = json.dumps(answer(t, matches=[{"domain": "f.arc_welding", "kind": "narrower", "confidence": 7}], model=model))
    bad = json.dumps(answer(t, matches=[{"domain": "f.sourdough", "kind": "narrower", "confidence": 7}], model=model))
    assert validate_answers(lines, [good]) == []
    assert any("shortlist" in e for e in validate_answers(lines, [bad]))


# ---- ingest ----
def run(label, facet, verdict, **extra):
    return {"label": label, "facet": facet, "verdict": verdict, **extra}


def test_ingest_routes_synonyms_narrower_and_relations_to_their_logs(tmp_path):
    results = [
        {"facet": "form", "norm": "welding rods", "label": "welding rods", "items": 3, "events": 4,
         "matches": [{"domain": "f.arc_welding", "kind": "synonym", "confidence": 8}, {"domain": "c.baking", "kind": "related", "confidence": 3}]},
        {"facet": "content", "norm": "bread starter", "label": "bread starter", "items": 2, "events": 2, "matches": [{"domain": "c.baking", "kind": "narrower", "confidence": 7}]},
        {"facet": "setting", "norm": "betting culture", "label": "betting culture", "items": 2, "events": 2, "matches": [{"domain": "c.gambling", "kind": "broader", "confidence": 6}]},
        {"facet": "form", "norm": "xylophone", "label": "xylophone", "items": 2, "events": 2, "matches": [], "best_rejected": "f.accounting"},
    ]
    out = lm.ingest(results, events=[], cards=CARDS, directory=tmp_path, synonyms_path=tmp_path / "syn.jsonl")
    syn = [json.loads(l) for l in (tmp_path / "syn.jsonl").read_text().splitlines()]
    assert [(r["label"], r["domain"]) for r in syn] == [("welding rods", "f.arc_welding")]
    cand = [json.loads(l) for l in (tmp_path / "candidates_v1.jsonl").read_text().splitlines()]
    leaf = [c for c in cand if c["source"] == "leaf_candidate"]
    assert [(c["label"], c["parent"]) for c in leaf] == [("bread starter", "c.baking")]
    rel = [c for c in cand if c["source"] == "label_map_relation"]
    assert sorted((c["domain"], c["kind"]) for c in rel) == [("c.baking", "related"), ("c.gambling", "broader")]
    assert out["counts"]["synonym"] == 1 and out["counts"]["narrower"] == 1 and out["counts"]["none"] == 1


def test_ingest_is_idempotent(tmp_path):
    results = [{"facet": "form", "norm": "welding rods", "label": "welding rods", "items": 3, "events": 4, "matches": [{"domain": "f.arc_welding", "kind": "synonym", "confidence": 8}]}]
    lm.ingest(results, events=[], cards=CARDS, directory=tmp_path, synonyms_path=tmp_path / "syn.jsonl")
    first = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    lm.ingest(results, events=[], cards=CARDS, directory=tmp_path, synonyms_path=tmp_path / "syn.jsonl")
    assert first == {p.name: p.read_bytes() for p in tmp_path.iterdir()}


EVENTS = [
    {"item": "i1", "variant": 0, "event": "e1", "text": "t", "labels": {"form": [("welding rods", 0.6), ("unmapped thing", 0.4)], "content": [], "outcome": [], "setting": [], "competence": []}},
    {"item": "i2", "variant": 0, "event": "e1", "text": "t", "labels": {"form": [("bread starter", 1.0)], "content": [("welding rods", 0.5)], "outcome": [], "setting": [], "competence": []}},
]
MAPPING = {"welding rods": [("f.arc_welding", 8), ("c.baking", 2)], "bread starter": [("c.baking", 7)]}


def test_event_domain_view_weights_domains_by_label_weight_and_match_confidence():
    view = lm.event_domains(EVENTS, MAPPING)
    e1 = view[("i1", 0, "e1")]
    assert set(e1) == {"f.arc_welding", "c.baking"} and e1["f.arc_welding"] == pytest.approx(0.6 * 0.8) and e1["c.baking"] == pytest.approx(0.6 * 0.2)
    e2 = view[("i2", 0, "e1")]
    assert e2["c.baking"] == pytest.approx(1.0 * 0.7 + 0.5 * 0.2) and e2["f.arc_welding"] == pytest.approx(0.5 * 0.8)


def test_event_domain_view_ignores_low_confidence_matches_below_the_governed_floor():
    view = lm.event_domains(EVENTS, {"welding rods": [("f.arc_welding", 1)]})
    assert view == {}


def test_mapping_reaches_a_field_that_exact_matching_leaves_unreached():
    """The outcome: with no mapping pass the field c.metalwork has no mapped event; with it the first event reaches it through the fine domain's placement parent."""
    from lifeimage.fine.cards import placement_parents
    ups = {c["id"]: [p for p, _ in placement_parents(c)[0]] for c in CARDS if c["level"] == "fine"}
    fields = sorted(c["id"] for c in CARDS if c["id"].startswith("c."))
    before = lm.coverage({}, fields, ups)
    assert before["reached"] == 0
    after = lm.coverage(lm.event_domains(EVENTS, MAPPING), fields, ups)
    assert after["reached"] == 2 and set(after["events_per_field"]) >= {"c.metalwork", "c.baking"}
    assert after["pairs_observed"] == 1 and after["pairs_support_2plus"] == 1  # metalwork and baking co-occur in both events
