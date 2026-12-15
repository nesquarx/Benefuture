"""LI.76: the tuned extractors' outputs refine the domain maps. `lifeimage/domain_refine.py` aggregates validated blind answers (`blind.v5` and later) into label frequency per
facet, label and domain co-occurrence within events (the input to the LI.60 placement clean-up), synonym candidates (blind labels matching an existing domain label or alias,
exact or normalised, never by a model), and leaf candidates (labels matching no domain, seen on at least `refine.leaf_min_count` items, each with its strongest co-occurring
existing domain as proposed parent, LI.71, and its corpus frequency, the LI.76 world count). The records go to the refinement log (LI.68) with the sources `blind_frequency`
and `leaf_candidate`, never into memberships.
Red first: the baseline tests pass on the code that exists and show the outcome the pipeline replaces (the log has no source for a blind label's frequency or a leaf, the
summary counts a blind label only as a new-domain candidate, and no co-occurrence of blind labels is kept); the pipeline tests are red until it exists."""
import json
from pathlib import Path

import pytest

import lifeimage.refinement as rf
import lifeimage.two_pass as tp

ROOT = Path(__file__).resolve().parent.parent
FACETS = ("form", "content", "outcome", "setting", "competence")
MIN = {"form": 5, "content": 4, "outcome": 2, "setting": 4, "competence": 3}


# ---- fixtures: valid blind.v5 answers with chosen labels ----
def _list(facet, labels, tag):
    real = list(labels)
    while len(real) < MIN[facet]:
        real.append(f"filler {facet} {len(real)} {tag}")
    k = len(real)
    total = k * (k + 1) / 2
    ws = [round((k - i) / total, 4) for i in range(k)]
    ws[-1] = round(1 - sum(ws[:-1]), 4)
    return [{"label": l, "weight": w, "gloss": f"{facet}: {l}"} for l, w in zip(real, ws)]


def event(tag, spec, i=1):
    bl = {f: _list(f, spec.get(f, []), tag) for f in FACETS}
    form = [e["label"] for e in bl["form"]]
    return {"id": f"e{i}", "text": f"event {tag}", "mode": "occurred", "layers": {"role": form[1], "purpose": form[2], "sub_skill": bl["competence"][0]["label"]},
            "blind": bl, "relational": {"participants": [], "action": "does something", "outcome": None, "links": []}}


def answer(tag, *specs):
    evs = [event(tag, s, i) for i, s in enumerate(specs, 1)]
    if len(evs) > 1:
        evs[0]["relational"]["links"] = [{"type": "concurrent", "other": "e2"}]
        evs[1]["relational"]["links"] = [{"type": "concurrent", "other": "e1"}]
    return {"verdict": "blind", "reason": "the key acts", "events": evs}


def pairs_for(tmp_path, items, version=5, name="t"):
    """items: {item id: answer body or (body0, body1)}; writes the batches and the validated answers, returns the (batch, answers) pairs."""
    tasks = [{"id": k, "text": f"statement {k}"} for k in sorted(items)]
    paths = tp.write_blind_batches(name, tp.build_blind_batches(tasks, prompt_version=version), tmp_path, prompt_version=version)
    out = []
    for p in paths:
        lines = p.read_text(encoding="utf-8").splitlines()
        rows = []
        for l in lines[1:]:
            t = json.loads(l)
            body = items[t["input"]["item"]["id"]]
            body = body[t["variant"]] if isinstance(body, tuple) else body
            rows.append(json.dumps({"task_id": t["task_id"], "task_type": "blind", "input_hash": t["input_hash"], "variant": t["variant"],
                                    "model": json.loads(lines[0])["model"], "prompt_version": version, **body}))
        ap = p.with_name(p.name.replace(".jsonl", ".answers.jsonl"))
        ap.write_text("\n".join(rows) + "\n", encoding="utf-8")
        out.append((p, ap))
    return out


def card(i, label, aliases=()):
    return {"id": i, "label": label, "aliases": [{"text": a, "lang": "en"} for a in aliases], "level": "fine"}


CARDS = [card("c.retail", "Retail", ["selling to consumers"]), card("c.food", "Food"), card("f.baking", "Baking", ["bread making"]), card("c.commerce", "Commerce"),
         card("c.transport", "Public transport"), card("c.health", "Health care")]

SALE = {"form": ["sale", "retail"], "content": ["bread", "food"], "outcome": ["money input"], "setting": ["market", "Commerce"], "competence": ["selling"]}
BUS = {"form": ["travel", "Public transport"], "content": ["bus ride", "fare"], "outcome": ["ride made"], "setting": ["inside bus", "Public transport"], "competence": ["navigating"]}


def corpus(tmp_path):
    """Five items: two sales, one bus, one mixed (two events), one health statement; two variants each (the second reads like the first, except that i1's second
    variant names one more thing, so a pair of labels is seen once)."""
    items = {
        "i1": (answer("i1", SALE), answer("i1", {**SALE, "content": ["bread", "extra thing", "food"]})),
        "i2": answer("i2", {**SALE, "content": ["bread", "sourdough starter", "food"]}),
        "i3": answer("i3", BUS),
        "i4": answer("i4", SALE, BUS),
        "i5": answer("i5", {"form": ["Health care", "check"], "content": ["sourdough starter"], "outcome": ["advice"], "setting": ["clinic"], "competence": ["listening"]}),
    }
    return pairs_for(tmp_path, items)


# ---- the baseline: what the log and the summary do today ----
def test_baseline_the_four_earlier_sources_of_the_log_are_kept():
    assert rf.SOURCES[:4] == ("unjudged", "near_floor", "disputed", "blind_unmatched")  # the feed adds two after them and changes none


def test_baseline_a_blind_label_enters_the_log_only_as_an_unmatched_new_domain_candidate():
    rec = rf.blind_unmatched_record("it", "text", 0, 3, "form", {"label": "sourdough starter", "fit": 7, "gloss": "g"},
                                    {"proposed_label": "sourdough starter", "gloss": "g", "nearest": ["f.baking"], "parent": "f.baking"})
    assert rec["source"] == "blind_unmatched" and rec["variant"] == 0  # one record per variant and answer: no frequency over the corpus, no co-occurrence file


# ---- loading ----
def test_events_load_from_validated_answers_of_version_5_and_later(tmp_path):
    import lifeimage.domain_refine as dr
    evs = dr.collect_events(corpus(tmp_path))
    assert len(evs) == 2 * 6  # 6 events per variant (i4 has two), two variants
    assert {e["version"] for e in evs} == {5} and {e["item"] for e in evs} == {"i1", "i2", "i3", "i4", "i5"}
    e = next(e for e in evs if e["item"] == "i1" and e["variant"] == 0)
    assert e["labels"]["form"][:2] == ["sale", "retail"] and "unknown" not in json.dumps(e["labels"])


def test_the_unknown_terminator_is_no_label(tmp_path):
    import lifeimage.domain_refine as dr
    a = answer("u", SALE)
    a["events"][0]["blind"]["setting"].append({"label": "unknown", "weight": 0, "gloss": "nothing more is stated"})
    evs = dr.collect_events(pairs_for(tmp_path, {"u": a}))
    assert all("unknown" not in e["labels"]["setting"] for e in evs)


def test_answers_older_than_version_5_are_refused(tmp_path):
    import lifeimage.domain_refine as dr
    a = answer("o", SALE)
    for e in a["events"]:
        del e["mode"], e["layers"]
    with pytest.raises(ValueError, match="version"):
        dr.collect_events(pairs_for(tmp_path, {"o": a}, version=4))


def test_an_invalid_answer_is_refused(tmp_path):
    import lifeimage.domain_refine as dr
    (bp, ap), *rest = corpus(tmp_path)
    lines = ap.read_text(encoding="utf-8").splitlines()
    bad = json.loads(lines[0])
    del bad["events"][0]["mode"]
    ap.write_text("\n".join([json.dumps(bad), *lines[1:]]) + "\n", encoding="utf-8")
    with pytest.raises(ValueError):
        dr.collect_events([(bp, ap), *rest])


# ---- frequency ----
def test_label_frequency_per_facet_counts_events_and_distinct_items(tmp_path):
    import lifeimage.domain_refine as dr
    res = dr.refine(dr.collect_events(corpus(tmp_path)), CARDS, corpus="t")
    f = res["frequency"]
    assert f["content"]["bread"]["events"] == 2 * 3 + 0 and f["content"]["bread"]["items"] == 3  # i1, i2, i4 (sale event), two variants
    assert f["content"]["sourdough starter"] == {"label": "sourdough starter", "events": 4, "items": 2}
    assert f["form"]["sale"]["events"] == 6 and "sale" not in f["content"]
    assert res["corpus_events"] == 12 and res["corpus_items"] == 5


def test_a_label_counts_once_per_event_in_the_world_frequency_even_under_two_facets(tmp_path):
    import lifeimage.domain_refine as dr
    two = {**SALE, "form": ["sale", "retail"], "setting": ["market", "retail"]}  # retail under form and setting of one event
    res = dr.refine(dr.collect_events(pairs_for(tmp_path, {"a": answer("a", two), "b": answer("b", BUS)})), CARDS, corpus="t")
    assert res["frequency"]["form"]["retail"]["events"] == 2 and res["frequency"]["setting"]["retail"]["events"] == 2
    assert res["world_frequency"]["retail"] == 0.5  # one of the two items' events (both variants), not 2 x


def test_labels_are_compared_normalised_but_keep_their_first_wording(tmp_path):
    import lifeimage.domain_refine as dr
    a = answer("n", {"form": ["Sale", "retail"]})
    b = answer("m", {"form": ["sale!", "retail"]})
    res = dr.refine(dr.collect_events(pairs_for(tmp_path, {"m": b, "n": a})), CARDS, corpus="t")
    assert res["frequency"]["form"]["sale"]["events"] == 4 and res["frequency"]["form"]["sale"]["label"] in ("Sale", "sale!")


# ---- synonym candidates ----
def test_synonym_candidates_match_domain_labels_and_aliases_exact_and_normalised(tmp_path):
    import lifeimage.domain_refine as dr
    items = {"a": answer("a", {"form": ["retail", "Selling to consumers"], "content": ["Bread Making"], "setting": ["commerce", "public-transport"]})}
    res = dr.refine(dr.collect_events(pairs_for(tmp_path, items)), CARDS, corpus="t")
    syn = {(s["label"], s["domain"]): s for s in res["synonyms"]}
    assert syn[("retail", "c.retail")]["kind"] == "exact_label"  # "Retail" vs "retail": case alone is no difference
    assert syn[("selling to consumers", "c.retail")]["kind"] == "exact_alias"
    assert syn[("bread making", "f.baking")]["kind"] == "exact_alias"
    assert syn[("commerce", "c.commerce")]["kind"] == "exact_label"
    assert syn[("public transport", "c.transport")]["kind"] == "normalised_label"  # hyphen and space: the same normalised label, another spelling
    assert syn[("public transport", "c.transport")]["new_alias"] is True and syn[("retail", "c.retail")]["new_alias"] is False
    assert all(s["count"] >= 2 for s in syn.values())  # two variants


def test_an_exact_match_is_kind_exact_and_no_new_alias(tmp_path):
    import lifeimage.domain_refine as dr
    items = {"a": answer("a", {"form": ["Retail", "Selling to consumers"]})}
    res = dr.refine(dr.collect_events(pairs_for(tmp_path, items)), CARDS, corpus="t")
    syn = {(s["label"], s["domain"]): s for s in res["synonyms"]}
    assert syn[("retail", "c.retail")]["kind"] == "exact_label" and syn[("retail", "c.retail")]["new_alias"] is False
    assert syn[("selling to consumers", "c.retail")]["kind"] == "exact_alias" and syn[("selling to consumers", "c.retail")]["new_alias"] is False
    items = {"a": answer("a", {"form": ["Retail!", "Selling to consumers"]})}
    res = dr.refine(dr.collect_events(pairs_for(tmp_path / "x", items)), CARDS, corpus="t")
    assert any(s["new_alias"] for s in res["synonyms"])  # a spelling that is no alias yet


def test_a_label_matching_two_domains_is_a_candidate_for_each_and_nothing_is_guessed(tmp_path):
    import lifeimage.domain_refine as dr
    cards = [card("c.a", "Cooking"), card("c.b", "Food preparation", ["cooking"])]
    res = dr.refine(dr.collect_events(pairs_for(tmp_path, {"a": answer("a", {"form": ["cooking", "x"]})})), cards, corpus="t")
    assert sorted(s["domain"] for s in res["synonyms"] if s["label"] == "cooking") == ["c.a", "c.b"]


def test_matching_never_calls_a_model_and_ignores_unrelated_similar_words(tmp_path):
    import lifeimage.domain_refine as dr
    res = dr.refine(dr.collect_events(pairs_for(tmp_path, {"a": answer("a", {"form": ["retailing", "baker"]})})), CARDS, corpus="t")  # near words, not the label
    assert not any(s["label"] in ("retailing", "baker") for s in res["synonyms"])
    import inspect
    src = inspect.getsource(dr)
    assert "anthropic" not in src.lower() and "subprocess" not in src and "requests" not in src


# ---- leaf candidates ----
def test_leaf_candidates_are_unmatched_labels_seen_on_enough_items(tmp_path):
    import lifeimage.domain_refine as dr
    from lifeimage.governed import governed
    assert governed("refine.leaf_min_count") == 2
    res = dr.refine(dr.collect_events(corpus(tmp_path)), CARDS, corpus="t")
    leaves = {l["label"]: l for l in res["leaves"]}
    assert "sourdough starter" in leaves  # seen on i2 and i5
    assert "bread" in leaves and leaves["bread"]["items"] == 3
    assert "retail" not in leaves and "commerce" not in leaves  # they match domains
    assert "sale" in leaves and "money input" in leaves
    assert "inside bus" in leaves and leaves["inside bus"]["items"] == 2
    assert not any(l["items"] < 2 for l in res["leaves"])  # a label seen on a single item is no candidate, whatever its variants
    assert "advice" not in leaves and "clinic" not in leaves
    res1 = dr.refine(dr.collect_events(corpus(tmp_path / "again")), CARDS, corpus="t", leaf_min_count=3)
    assert {l["label"] for l in res1["leaves"]} < set(leaves) and all(l["items"] >= 3 for l in res1["leaves"])


def test_a_leaf_candidates_world_frequency_is_its_share_of_the_corpus_events(tmp_path):
    import lifeimage.domain_refine as dr
    res = dr.refine(dr.collect_events(corpus(tmp_path)), CARDS, corpus="t")
    leaves = {l["label"]: l for l in res["leaves"]}
    assert leaves["sourdough starter"]["events"] == 4 and leaves["sourdough starter"]["world_frequency"] == 4 / 12
    assert leaves["bread"]["world_frequency"] == 6 / 12
    assert res["corpus_events"] == 12
    assert all(0 < l["world_frequency"] <= 1 for l in res["leaves"])


def test_the_proposed_parent_is_the_strongest_co_occurring_existing_domain_by_dice(tmp_path):
    import lifeimage.domain_refine as dr
    # "sourdough starter" occurs 4 times: twice with Retail+Food+Commerce+Baking sales (i2 both variants), twice with Health care (i5)
    res = dr.refine(dr.collect_events(corpus(tmp_path)), CARDS, corpus="t")
    leaf = {l["label"]: l for l in res["leaves"]}["sourdough starter"]
    cands = {c["domain"]: c for c in leaf["parent_candidates"]}
    assert set(cands) >= {"c.retail", "c.commerce", "c.health"}
    assert cands["c.health"]["events"] == 2 and cands["c.health"]["domain_events"] == 2 and cands["c.health"]["score"] == 2 * 2 / (4 + 2)
    # Retail is in 6 of the 12 events (i1, i2, i4 sale: two variants each): 2 shared with the starter
    assert cands["c.retail"]["domain_events"] == 6 and cands["c.retail"]["score"] == 2 * 2 / (4 + 6)
    assert leaf["parent"] == "c.health"  # the tighter tie wins over the broader one, though both share two events
    assert leaf["parent_score"] == 2 * 2 / (4 + 2)


def test_ties_in_the_parent_score_break_by_shared_events_then_by_id(tmp_path):
    import lifeimage.domain_refine as dr
    cards = [card("c.b", "Bb"), card("c.a", "Aa")]
    items = {"x": answer("x", {"form": ["Aa", "Bb"], "content": ["thing"]}), "y": answer("y", {"form": ["Aa", "Bb"], "content": ["thing"]})}
    res = dr.refine(dr.collect_events(pairs_for(tmp_path, items)), cards, corpus="t")
    assert {l["label"]: l for l in res["leaves"]}["thing"]["parent"] == "c.a"


def test_parents_are_existing_domain_ids_or_none(tmp_path):
    import lifeimage.domain_refine as dr
    res = dr.refine(dr.collect_events(corpus(tmp_path)), CARDS, corpus="t")
    ids = {c["id"] for c in CARDS}
    assert res["leaves"] and all(l["parent"] in ids or l["parent"] is None for l in res["leaves"])
    assert all(c["domain"] in ids for l in res["leaves"] for c in l["parent_candidates"])
    assert all(not str(l["parent"]).startswith("new:") for l in res["leaves"])  # a candidate never parents a candidate
    assert sum(1 for l in res["leaves"] if l["parent"]) > 0


def test_a_leaf_with_no_co_occurring_domain_has_no_parent(tmp_path):
    import lifeimage.domain_refine as dr
    items = {"x": answer("x", {"form": ["alpha", "beta"], "content": ["thing"]}), "y": answer("y", {"form": ["alpha", "beta"], "content": ["thing"]})}
    res = dr.refine(dr.collect_events(pairs_for(tmp_path, items)), CARDS, corpus="t")
    leaf = {l["label"]: l for l in res["leaves"]}["thing"]
    assert leaf["parent"] is None and leaf["parent_candidates"] == [] and leaf["parent_score"] is None


def test_the_logged_synonyms_extend_the_event_domains_for_placement_only(tmp_path):
    import lifeimage.domain_refine as dr
    items = {"x": answer("x", {"form": ["baking bread", "alpha"], "content": ["thing"]}), "y": answer("y", {"form": ["baking bread", "alpha"], "content": ["thing"]})}
    evs = dr.collect_events(pairs_for(tmp_path, items))
    plain = dr.refine(evs, CARDS, corpus="t")
    logged = dr.refine(evs, CARDS, corpus="t", synonym_log=[{"label": "baking bread", "domain": "f.baking", "count": 4, "items": 2}])
    assert {l["label"]: l for l in plain["leaves"]}["thing"]["parent"] is None
    assert {l["label"]: l for l in logged["leaves"]}["thing"]["parent"] == "f.baking"
    assert plain["synonyms"] == logged["synonyms"]  # the logged mapping is not a label/alias match: it adds no synonym candidate
    assert "baking bread" not in {l["label"] for l in logged["leaves"]}  # and a logged label is already mapped, so it is no leaf


# ---- co-occurrence ----
def test_label_cooccurrence_counts_events_with_both_labels_across_facets(tmp_path):
    import lifeimage.domain_refine as dr
    res = dr.refine(dr.collect_events(corpus(tmp_path)), CARDS, corpus="t", pair_min_count=1)
    pairs = {(a, b): n for a, b, n in res["cooccurrence"]["label_pairs"]}
    assert pairs[("bread", "sale")] == 6 and pairs[("bread", "market")] == 6 and pairs[("bread", "selling")] == 6
    assert pairs[("bus ride", "inside bus")] == 4 and ("bread", "bus ride") not in pairs  # i4 holds them in different events
    assert all(a < b for a, b in pairs)  # each pair once, sorted
    assert pairs[("sale", "sourdough starter")] == 2


def test_pair_threshold_is_governed_and_prunes_the_label_pairs(tmp_path):
    import lifeimage.domain_refine as dr
    from lifeimage.governed import governed
    assert governed("refine.pair_min_count") == 2
    evs = dr.collect_events(corpus(tmp_path))
    full = dr.refine(evs, CARDS, corpus="t", pair_min_count=1)["cooccurrence"]["label_pairs"]
    cut = dr.refine(evs, CARDS, corpus="t")["cooccurrence"]["label_pairs"]
    assert len(cut) < len(full) and all(n >= 2 for _, _, n in cut)


def test_domain_cooccurrence_is_over_the_domains_each_event_resolves_to(tmp_path):
    import lifeimage.domain_refine as dr
    res = dr.refine(dr.collect_events(corpus(tmp_path)), CARDS, corpus="t")
    co = res["cooccurrence"]
    dp = {(a, b): n for a, b, n in co["domain_pairs"]}
    assert dp[("c.commerce", "c.retail")] == 6
    assert ("c.retail", "c.transport") not in dp  # i4's sale and bus rides are two events: Retail and Public transport never share an event
    assert co["domains"]["c.retail"] == 6 and co["domains"]["c.transport"] == 4 and co["domains"]["c.health"] == 2
    assert all(a < b for a, b in dp)


def test_the_cooccurrence_file_is_written_for_the_placement_cleanup(tmp_path):
    import lifeimage.domain_refine as dr
    out = tmp_path / "out"
    dr.write(dr.refine(dr.collect_events(corpus(tmp_path)), CARDS, corpus="t"), out)
    f = json.loads((out / "label_cooccurrence_v1.json").read_text(encoding="utf-8"))
    assert f["version"] == 1 and f["corpus"] == "t" and f["events"] == 12 and f["items"] == 5
    assert set(f) >= {"label_pairs", "domain_pairs", "domains", "labels", "pair_min_count", "prompt_versions"} and f["prompt_versions"] == [5]


# ---- the refinement log ----
def test_records_use_the_two_new_sources_and_the_log_key(tmp_path):
    import lifeimage.domain_refine as dr
    assert "blind_frequency" in rf.SOURCES and "leaf_candidate" in rf.SOURCES
    res = dr.refine(dr.collect_events(corpus(tmp_path)), CARDS, corpus="t")
    recs = dr.records(res)
    assert {r["source"] for r in recs} == {"blind_frequency", "leaf_candidate"}
    assert len({rf._key(r) for r in recs}) == len(recs)
    assert all(r["variant"] == -1 and r["prompt_version"] == 5 and r["item"] == "t" for r in recs)
    freq = [r for r in recs if r["source"] == "blind_frequency"]
    assert len(freq) == sum(len(v) for v in res["frequency"].values())
    r = next(r for r in freq if r["relation"] == "content" and r["label"] == "bread")
    assert r["events"] == 6 and r["items"] == 3 and r["world_frequency"] == 0.5 and r["domain"] == "blind:bread" and r["matched"] == []
    r = next(r for r in freq if r["relation"] == "form" and r["label"] == "retail")
    assert r["matched"] == [{"domain": "c.retail", "kind": "exact_label"}]
    leaf = [r for r in recs if r["source"] == "leaf_candidate"]
    assert all(r["domain"].startswith("new:") for r in leaf) and all(set(r["listed"]) <= {c["id"] for c in CARDS} for r in leaf)
    s = next(r for r in leaf if r["label"] == "sourdough starter")
    assert s["parent"] == "c.health" and s["world_frequency"] == 4 / 12 and s["relation"] in ("content", "form")


def test_the_log_is_written_replaced_and_never_duplicated(tmp_path):
    import lifeimage.domain_refine as dr
    out = tmp_path / "out"
    res = dr.refine(dr.collect_events(corpus(tmp_path)), CARDS, corpus="t")
    other = rf.blind_unmatched_record("it", "text", 0, 3, "form", {"label": "kept", "fit": 7, "gloss": "g"}, {"proposed_label": "kept", "gloss": "g", "nearest": [], "parent": None})
    rf.log_candidates([other], out)
    dr.write(res, out)
    first = (out / "candidates_v1.jsonl").read_bytes()
    dr.write(res, out)
    assert (out / "candidates_v1.jsonl").read_bytes() == first  # idempotent
    rows = rf.read_log(out / "candidates_v1.jsonl")
    assert sum(1 for r in rows if r["source"] == "blind_unmatched") == 1  # the earlier source is kept
    # a changed corpus under the same name replaces the aggregates, it does not stack on them
    smaller = dr.refine(dr.collect_events(pairs_for(tmp_path / "s", {"i1": answer("i1", SALE)})), CARDS, corpus="t")
    dr.write(smaller, out)
    rows = rf.read_log(out / "candidates_v1.jsonl")
    assert not any(r["source"] == "leaf_candidate" for r in rows)  # one item: no label reaches two
    assert sum(1 for r in rows if r["source"] == "blind_frequency") == sum(len(v) for v in smaller["frequency"].values())
    # another corpus name coexists
    dr.write(dr.refine(dr.collect_events(corpus(tmp_path / "c2")), CARDS, corpus="u"), out)
    assert {r["item"] for r in rf.read_log(out / "candidates_v1.jsonl") if r["source"] == "blind_frequency"} == {"t", "u"}


def test_the_summary_counts_blind_frequency_by_source_without_listing_each_label_as_a_domain(tmp_path):
    import lifeimage.domain_refine as dr
    out = tmp_path / "out"
    dr.write(dr.refine(dr.collect_events(corpus(tmp_path)), CARDS, corpus="t"), out)
    s = json.loads((out / "summary_v1.json").read_text(encoding="utf-8"))
    assert s["by_source"]["blind_frequency"] > 0 and s["by_source"]["leaf_candidate"] > 0
    assert not any(d.startswith("blind:") for d in s["domains"])
    assert any(d.startswith("new:") for d in s["domains"])
    assert any(p["listed"] == "c.health" for p in s["pairs"])  # the leaf's co-occurring domains feed the candidate-link pairs


def test_a_synonym_candidate_file_is_written_beside_the_log(tmp_path):
    import lifeimage.domain_refine as dr
    out = tmp_path / "out"
    dr.write(dr.refine(dr.collect_events(corpus(tmp_path)), CARDS, corpus="t"), out)
    rows = [json.loads(l) for l in (out / "blind_synonym_candidates_v1.jsonl").read_text(encoding="utf-8").splitlines()]
    assert rows and all(set(r) >= {"label", "domain", "kind", "count", "items", "facets", "new_alias"} for r in rows)
    assert [r["label"] for r in rows] == sorted(r["label"] for r in rows) or rows == sorted(rows, key=lambda r: (r["label"], r["domain"]))


# ---- the guards ----
def _snapshot(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(Path(root).rglob("*")) if p.is_file()}


def test_nothing_enters_memberships_and_only_the_refinement_files_are_written(tmp_path):
    import lifeimage.domain_refine as dr
    work = tmp_path / "work"
    pairs = corpus(work)
    events_dir = tmp_path / "data" / "events"
    events_dir.mkdir(parents=True)
    table = events_dir / "two_pass_memberships_v1.jsonl"
    table.write_text('{"key": "kept"}\n', encoding="utf-8")
    out = tmp_path / "data" / "refinement"
    before = _snapshot(tmp_path / "data" / "events")
    res = dr.refine(dr.collect_events(pairs), CARDS, corpus="t")
    dr.write(res, out)
    assert _snapshot(tmp_path / "data" / "events") == before
    assert sorted(_snapshot(out)) == ["blind_synonym_candidates_v1.jsonl", "candidates_v1.jsonl", "label_cooccurrence_v1.json", "summary_v1.json"]
    for r in rf.read_log(out / "candidates_v1.jsonl"):
        assert "memberships" not in r and r["source"] in rf.SOURCES
        assert not any(k in r for k in ("weights", "types", "ranks"))
    import inspect
    assert "TABLE" not in inspect.getsource(dr).replace("two_pass_memberships", "")  # the module never names the memberships table


def test_default_write_target_is_the_refinement_directory_not_the_events_directory():
    import lifeimage.domain_refine as dr
    assert dr.REFINEMENT_DIR == ROOT / "data" / "refinement"
    assert dr.COOCCURRENCE.name == "label_cooccurrence_v1.json" and dr.COOCCURRENCE.parent == ROOT / "data" / "refinement"


def test_output_is_deterministic_and_independent_of_the_order_of_the_inputs(tmp_path):
    import lifeimage.domain_refine as dr
    pairs = corpus(tmp_path / "w")
    a, b = tmp_path / "a", tmp_path / "b"
    dr.write(dr.refine(dr.collect_events(pairs), CARDS, corpus="t"), a)
    dr.write(dr.refine(dr.collect_events(list(reversed(pairs))), list(reversed(CARDS)), corpus="t"), b)
    assert _snapshot(a) == _snapshot(b) and _snapshot(a)
    res = dr.refine(dr.collect_events(pairs), CARDS, corpus="t")
    assert json.dumps(res, sort_keys=True) == json.dumps(dr.refine(dr.collect_events(pairs), CARDS, corpus="t"), sort_keys=True)


def test_the_cooccurrence_file_has_no_wall_clock_or_path_in_it(tmp_path):
    import lifeimage.domain_refine as dr
    out = tmp_path / "out"
    dr.write(dr.refine(dr.collect_events(corpus(tmp_path)), CARDS, corpus="t"), out)
    text = (out / "label_cooccurrence_v1.json").read_text(encoding="utf-8")
    assert str(tmp_path) not in text and "T00:" not in text


def test_governed_values_of_the_refinement_feed_are_listed():
    from lifeimage.governed import GOVERNED
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for k in ("refine.leaf_min_count", "refine.pair_min_count"):
        assert GOVERNED[k]["source"].strip() and k in readme, k


def test_the_tool_and_the_readme_describe_the_feed():
    src = (ROOT / "tools" / "domain_refine.py").read_text(encoding="utf-8")
    for needle in ("--blind-version", "blind_frequency", "leaf_candidate", "label_cooccurrence_v1.json", "never into memberships"):
        assert needle in src, needle
    r = (ROOT / "data" / "refinement" / "README.md").read_text(encoding="utf-8")
    for needle in ("blind_frequency", "leaf_candidate", "label_cooccurrence_v1.json", "LI.76", "world frequency"):
        assert needle in r, needle


# ---- smoke on the real v5 answers, when they are on disk ----
def test_smoke_on_the_blind_v5_answers_when_present():
    import lifeimage.domain_refine as dr
    from lifeimage.membership import DEFAULT_OUT
    pairs = [(b, b.with_name(b.name.replace(".jsonl", ".answers.jsonl"))) for b in sorted(Path(DEFAULT_OUT).glob("blind.v5.*.var*.part*.jsonl"))
             if not b.name.endswith(".answers.jsonl")]
    pairs = [(b, a) for b, a in pairs if a.exists()]
    if not pairs:
        pytest.skip("no blind.v5 answers on disk (gitignored)")
    res = dr.refine(dr.collect_events(pairs), tp.load_domain_cards(), corpus="blind.v5")
    assert res["corpus_events"] > 0 and res["frequency"]["form"] and res["leaves"]
    ids = {c["id"] for c in tp.load_domain_cards()}
    assert all(l["parent"] in ids or l["parent"] is None for l in res["leaves"])
