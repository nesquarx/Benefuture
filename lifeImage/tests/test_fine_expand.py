"""Fine expansion (LI.86, LI.54): acceptance (what must be reached, covered and deduplicated) and counterexamples (what must stay out)."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from lifeimage import generation_loop as gl  # noqa: E402
from lifeimage.fine import expand as ex  # noqa: E402
from lifeimage.fine.audit_draft import graph_problems  # noqa: E402
from lifeimage.governed import GOVERNED, governed  # noqa: E402
from lifeimage.validate import ValidationError, validate_answers, validate_card, validate_task  # noqa: E402

FINE = ROOT / "data" / "fine"


# ---- a small world: one empty field, one populated field, one unreached-in-events field ----
def card(i, label, parent, desc=""):
    return {"id": i, "label": label, "aliases": [], "description": desc, "level": "fine", "anchors": [], "links": [{"id": parent, "rel": "upstream", "weight": 1.0}], "axes": None, "radius": None,
            "arc": None, "status": "score_only", "successors": [], "basemap_version": "0.0.0-draft", "provenance": {"label": {"source": "test", "confidence": 0.5}}}


def coarse_card(i, label, desc):
    return {"id": i, "label": label, "aliases": [], "description": desc, "level": "coarse", "anchors": [], "links": [], "axes": None, "radius": None, "arc": None, "status": "score_only",
            "successors": [], "basemap_version": "0.0.0-draft", "provenance": {}}


COOKING = ["Frying", "Boiling", "Roasting", "Grilling", "Steaming", "Making soup", "Making sauces", "Preparing salads"]


@pytest.fixture(scope="module")
def mini():
    coarse = {i: coarse_card(i, l, d) for i, l, d in [
        ("c.baking", "Baking breads and doughs", "Breads, cakes, pastry"),
        ("c.cooking", "Cooking and food preparation", "Preparing meals, kitchen skills"),
        ("c.crime", "Theft and property crime", "Shoplifting, burglary, robbery, vandalism"),
        ("c.reading", "Reading", "Reading books and magazines")]}
    cards = [card(f"f.cook_{n}", l, "c.cooking") for n, l in enumerate(COOKING)] + [card("f.novels", "Reading novels", "c.reading"), card("f.burglary", "Burglary", "c.crime")]
    dwa = [{"code": "1", "label": "Prepare breads or doughs", "iwa_id": "i", "iwa_name": "Prepare food", "gwa_id": "g", "gwa_name": "Handling"},
           {"code": "2", "label": "Cook food", "iwa_id": "i", "iwa_name": "Prepare food", "gwa_id": "g", "gwa_name": "Handling"},
           {"code": "3", "label": "Record information about work performed", "iwa_id": "j", "iwa_name": "Document", "gwa_id": "g", "gwa_name": "Documenting"},
           {"code": "4", "label": "Prepare reports", "iwa_id": "j", "iwa_name": "Document", "gwa_id": "g", "gwa_name": "Documenting"}]
    gaps = {"fields": {"unreached_with_fine": ["c.reading"], "thin_with_fine": [], "events_per_field_with_fine": {}},
            "fine": {"unreached_list": []},
            "activities": {s: {"unmatched": []} for s in ("atus", "esco_skills", "esco_isco", "hetus")}}
    return {"coarse": coarse, "cards": cards, "dwa": dwa, "gaps": gaps}


def build_mini(m, **kw):
    return ex.build(m["cards"], m["coarse"], m["gaps"], kw.get("dwa", m["dwa"]), kw.get("records", []))


# ---- acceptance: the real data ----
@pytest.fixture(scope="module")
def real():
    s = ex.load_snapshot()   # pinned to the inputs the runner answers were built from (data/answers/fine_expand_v1/inputs/source)
    return {"cards": s["cards"], "coarse": s["coarse"], "gaps": s["gaps"], "dwa": s["dwa"], "records": s["records"], "exp": ex.build(s["cards"], s["coarse"], s["gaps"], s["dwa"], s["records"])}


def test_every_thin_field_has_a_candidate_or_an_explicit_reason(real):
    thin = real["exp"]["thin"]
    assert thin
    for f, v in thin.items():
        assert v["candidates"] > 0 or v["reason_no_candidate"] in ("no_source_reaches_this_field", "all_candidates_duplicate_existing_domains"), f


def test_every_field_with_no_fine_child_is_reached_or_explained(real):
    empty = [f for f, v in real["exp"]["thin"].items() if v["children"] == 0]
    kids = ex.children(real["cards"])
    assert empty == sorted(f for f in real["coarse"] if f.startswith("c.") and not kids.get(f))
    for f in empty:
        v = real["exp"]["thin"][f]
        assert v["candidates"] > 0 or "reason_no_candidate" in v


def test_harm_fields_are_covered(real):
    harm = [f for f, v in real["exp"]["thin"].items() if v["harm"]]
    assert harm, "the harm fields that are thin are in the target set"
    assert set(harm) <= set(ex.harm_fields())
    for f in harm:
        v = real["exp"]["thin"][f]
        assert v["candidates"] > 0 or "reason_no_candidate" in v


def test_a_harm_field_is_a_field_of_the_harm_types(real):
    from lifeimage.gaps import HARM_TYPES
    assert "c.drug_crime" in ex.harm_fields() and "c.cooking" not in ex.harm_fields()
    assert {"c." + f for fields, _ in HARM_TYPES.values() for f in fields} == set(ex.harm_fields())


def test_no_candidate_duplicates_a_v2_draft_domain(real):
    existing = ex.Existing(real["cards"], real["coarse"])
    ids = {c["id"] for c in real["cards"]}
    labels = {ex.dedupe_key(c["label"]) for c in real["cards"]}
    for c in real["exp"]["candidates"]:
        dup, _ = existing.match(c["name"], governed("fineexpand.near_jaccard"))
        assert dup is None, (c["name"], dup)
        assert c["id"] not in ids
        assert ex.dedupe_key(c["name"]) not in labels


def test_every_candidate_carries_source_evidence_parents_and_a_name(real):
    thin = real["exp"]["thin"]
    seen = set()
    for c in real["exp"]["candidates"]:
        assert c["id"] not in seen
        seen.add(c["id"])
        assert c["sources"] and all(s["source"] in ex.SOURCES and s["ref"] and s["evidence"] for s in c["sources"])
        assert c["parents"] and all(0 < p["tie"] <= 1.0 and p["id"].startswith("c.") for p in c["parents"])
        ties = [p["tie"] for p in c["parents"]]
        assert ties == sorted(ties, reverse=True)
        assert c["parents"][0]["id"] in thin, "a leaf sits under its strongest-tie parent, which must be thin"
        assert c["name"] == c["name"].strip() and c["name"][0].isupper() and 1 <= len(c["name"].split()) <= ex.MAX_NAME_WORDS
        assert c["id"].startswith("f.")


def test_candidates_per_field_never_exceed_the_fill_to_target(real):
    target = governed("fineexpand.target_children")
    per = {}
    for c in real["exp"]["candidates"]:
        per[c["parents"][0]["id"]] = per.get(c["parents"][0]["id"], 0) + 1
    for f, n in per.items():
        assert n <= max(1, target - real["exp"]["thin"][f]["children"]), f


def test_the_build_is_deterministic_and_the_committed_result_is_current(real):
    again = ex.build(real["cards"], real["coarse"], real["gaps"], real["dwa"], real["records"])
    assert again == real["exp"]
    committed = json.loads((FINE / "expansion_v1.json").read_text(encoding="utf-8"))
    assert [c["id"] for c in committed["candidates"]] == [c["id"] for c in real["exp"]["candidates"]]
    assert committed["counts"]["proposed"] == len(real["exp"]["candidates"])


# ---- acceptance: the small world ----
def test_an_empty_field_gets_a_candidate_from_a_dwa_and_from_its_description(mini):
    exp = build_mini(mini)
    by_field = {}
    for c in exp["candidates"]:
        by_field.setdefault(c["parents"][0]["id"], []).append(c)
    baking = by_field["c.baking"]
    assert any("onet" in c["source_kinds"] and c["name"] == "Preparing breads or doughs" for c in baking)
    crime = {c["name"] for c in by_field["c.crime"]}
    assert {"Shoplifting", "Robbery", "Vandalism"} <= crime, "the sub-kinds the description enumerates"
    assert "Burglary" not in crime, "a sub-kind the field already has as a child is not proposed again"
    assert exp["thin"]["c.baking"]["children"] == 0 and exp["thin"]["c.baking"]["candidates"] > 0


def test_the_strongest_tie_parent_is_the_placement_and_the_others_stay_listed(mini):
    exp = build_mini(mini)
    c = next(c for c in exp["candidates"] if c["name"] == "Preparing breads or doughs")
    assert c["parents"][0] == {"id": "c.baking", "tie": 1.0, "basis": "words"}
    assert len(c["parents"]) <= 3


def test_a_thin_field_without_a_source_gets_an_explicit_reason(mini):
    # c.reading is event-thin with one child and its description yields only "Reading books and magazines": covered; remove the description to leave nothing
    coarse = {i: dict(c) for i, c in mini["coarse"].items()}
    coarse["c.reading"]["description"] = ""
    exp = ex.build(mini["cards"], coarse, mini["gaps"], mini["dwa"], [])
    v = exp["thin"]["c.reading"]
    assert v["candidates"] == 0 and v["reason_no_candidate"] == "no_source_reaches_this_field"


def test_a_candidate_that_repeats_an_existing_domain_is_dropped_with_its_neighbour(mini):
    coarse = {i: dict(c) for i, c in mini["coarse"].items()}
    coarse["c.crime"]["description"] = "Burglary, shoplifting"
    exp = ex.build(mini["cards"], coarse, mini["gaps"], [], [])
    names = {c["name"] for c in exp["candidates"] if c["parents"][0]["id"] == "c.crime"}
    assert "Burglary" not in names and "Shoplifting" in names
    d = next(d for d in exp["dropped"] if d["name"] == "Burglary")
    assert d["of"]["id"] == "f.burglary" and d["of"]["jaccard"] == 1.0 and d["rule"] == "duplicate_v2"


def test_candidates_of_several_sources_merge_into_one(mini):
    records = [{"source": "leaf_candidate", "label": "shoplifting", "item": "blind.v5", "items": 3, "parent": "c.crime", "parent_score": 0.8}]
    exp = build_mini(mini, records=records)
    c = [c for c in exp["candidates"] if c["name"].lower() == "shoplifting"]
    assert len(c) == 1 and c[0]["source_kinds"] == ["description", "refinement"]
    assert c[0]["name"] == "Shoplifting" and c[0]["sources"][0]["source"] == "refinement"


def test_refinement_leaf_candidates_need_items_score_and_a_coarse_parent(mini):
    base = {"source": "leaf_candidate", "item": "blind.v5", "items": 3, "parent": "c.baking", "parent_score": 0.8}
    ok = [{**base, "label": "sourdough starter"}]
    few = [{**base, "label": "rye flour", "items": 1}]
    weak = [{**base, "label": "cake icing", "parent_score": 0.2}]
    sector = [{**base, "label": "pastry cases", "parent": "s.self_care"}]
    names = {c["name"] for c in build_mini(mini, records=ok + few + weak + sector, dwa=[])["candidates"] if c["parents"][0]["id"] == "c.baking"}
    assert "Sourdough starter" in names
    assert not names & {"Rye flour", "Cake icing", "Pastry cases"}


# ---- counterexamples ----
def test_a_populated_field_gets_no_padding(mini):
    exp = build_mini(mini)
    assert "c.cooking" not in exp["thin"]
    assert not [c for c in exp["candidates"] if c["parents"][0]["id"] == "c.cooking"]
    # a DWA that ties strongly to the populated field is dropped, never placed there
    assert not any(c["name"] == "Cooking food" for c in exp["candidates"])
    assert exp["funnel"]["onet"].get("placed_elsewhere", 0) >= 1


def test_no_real_candidate_sits_under_a_populated_field(real):
    thin = set(real["exp"]["thin"])
    kids = ex.children(real["cards"])
    for c in real["exp"]["candidates"]:
        f = c["parents"][0]["id"]
        assert f in thin
        n = len(kids.get(f, []))
        assert n < governed("fineexpand.gap_k"), (c["name"], f, n)
        assert n < governed("fineexpand.thin_k") or f in set(real["gaps"]["fields"]["unreached_with_fine"]) | set(real["gaps"]["fields"]["thin_with_fine"])


@pytest.mark.parametrize("label", ["Record information about work performed", "Prepare reports", "Write reports or evaluations", "Document operational procedures",
                                   "Confer with court staff to clarify information"])
def test_a_pure_task_step_dwa_is_rejected_by_rule(label):
    verb, rest, content = ex.split_dwa(label)
    assert ex.step_rule(verb, content) in ("step.no_content", "step.communication_verb"), (label, content)


@pytest.mark.parametrize("label", ["Prepare breads or doughs", "Operate cranes", "Review art or design materials", "Sort recyclable materials", "Arrange insurance coverage"])
def test_a_dwa_naming_a_domain_passes_the_step_rule(label):
    verb, rest, content = ex.split_dwa(label)
    assert ex.step_rule(verb, content) is None, (label, content)


def test_step_dwas_never_become_candidates(mini):
    exp = build_mini(mini)
    rejected = {r["label"]: r["rule"] for r in exp["rejected_steps"]}
    assert rejected == {"Record information about work performed": "step.no_content", "Prepare reports": "step.no_content"}
    assert not [c for c in exp["candidates"] if any(s["source"] == "onet" and s["ref"] in ("3", "4") for s in c["sources"])]


def test_real_step_dwas_are_rejected_and_none_is_a_candidate(real):
    rej = {r["code"] for r in real["exp"]["rejected_steps"]}
    assert 0.1 < len(rej) / real["exp"]["dwa_total"] < 0.6
    for c in real["exp"]["candidates"]:
        assert not any(s["source"] == "onet" and s["ref"] in rej for s in c["sources"])


def test_a_gap_row_with_no_field_is_not_proposed(mini):
    gaps = json.loads(json.dumps(mini["gaps"]))
    gaps["activities"]["atus"]["unmatched"] = [{"code": "0101", "label": "Activities related to xylophone repair", "broader": "Misc"}]
    exp = ex.build(mini["cards"], mini["coarse"], gaps, [], [])
    assert not [c for c in exp["candidates"] if any(s["source"] == "gaps" for s in c["sources"])]
    assert exp["funnel"]["gaps"]["no_field"] == 1


# ---- naming and rules ----
def test_gerund_and_names():
    assert [ex.gerund(v) for v in ("review", "cut", "plan", "apply", "tie", "mix", "operate", "confer")] == ["reviewing", "cutting", "planning", "applying", "tying", "mixing", "operating", "conferring"]
    assert ex.dwa_name("review", "art or design materials") == "Reviewing art or design materials"
    long_name = ex.dwa_name("develop", "health assessment methods or programs for large public institutions in cities")
    assert len(long_name.split()) <= ex.MAX_NAME_WORDS


def test_clean_row_label_and_description_items():
    assert ex.clean_row_label("Activities Related to HH Children's Education") == "Children's education" or ex.clean_row_label("Activities Related to HH Children's Education").lower().startswith("household children")
    assert ex.description_items("Hair, make-up, cosmetic procedures, style choices") == ["Hair", "make-up", "cosmetic procedures", "style choices"]


def test_thin_rule_counts_children_by_placement_and_adds_event_thin_fields(mini):
    thin = ex.thin_fields(mini["cards"], mini["coarse"], mini["gaps"])
    assert set(thin) == {"c.baking", "c.crime", "c.reading"}
    assert thin["c.baking"]["reason"] == "under_k" and thin["c.reading"]["reason"] == "under_k" and thin["c.reading"]["gap_thin"]
    five = mini["cards"] + [card(f"f.read_{n}", f"Reading kind {n}", "c.reading") for n in range(3)]
    assert "c.reading" in ex.thin_fields(five, mini["coarse"], mini["gaps"])   # 4 children, event-thin, under gap_k
    six = mini["cards"] + [card(f"f.read_{n}", f"Reading kind {n}", "c.reading") for n in range(5)]
    assert "c.reading" not in ex.thin_fields(six, mini["coarse"], mini["gaps"])


def test_a_leaf_counts_under_its_strongest_parent_only_for_placement():
    c = card("f.x", "X", "c.a")
    c["links"] = [{"id": "c.a", "rel": "upstream", "weight": 0.4}, {"id": "c.b", "rel": "upstream", "weight": 0.6}]
    assert ex.children([c]) == {"c.b": ["f.x"]}
    assert ex.children([c], placed=False) == {"c.a": ["f.x"], "c.b": ["f.x"]}


# ---- batches, answers, ingest ----
def fake_answers(batch_lines, pick):
    header = json.loads(batch_lines[0])
    out = []
    for line in batch_lines[1:]:
        t = json.loads(line)
        v = pick(t)
        a = {"task_id": t["task_id"], "task_type": t["task_type"], "input_hash": t["input_hash"], "variant": t["variant"], "model": header["model"], "prompt_version": t["prompt_version"],
             "verdict": v["verdict"], "reason": "test"}
        if "name" in v:
            a["name"] = v["name"]
        out.append(json.dumps(a))
    return out


@pytest.fixture(scope="module")
def batches(real):
    tasks = ex.build_tasks(real["exp"], real["cards"], real["coarse"])
    parts, manifest = ex.build_batches(tasks, model="test-model")
    return {"tasks": tasks, "parts": parts, "manifest": manifest}


def test_batches_are_25_tasks_each_and_validate(batches):
    size = governed("fineexpand.batch_tasks")
    assert size == 25
    for p, lines in batches["parts"].items():
        assert 1 < len(lines) <= size + 1
        for l in lines[1:]:
            validate_task(json.loads(l))
    assert all(len(l) == size + 1 for p, l in batches["parts"].items() if p < len(batches["parts"]) - 1)
    assert sum(len(l) - 1 for l in batches["parts"].values()) == len(batches["tasks"])


def test_every_candidate_is_one_task_and_probes_are_mixed_in_unmarked(batches, real):
    roles = {}
    for t in batches["tasks"]:
        roles.setdefault(t["_meta"]["role"], []).append(t)
    assert len(roles["main"]) == len(real["exp"]["candidates"])
    assert {t["_meta"]["key"] for t in roles["main"]} == {c["id"] for c in real["exp"]["candidates"]}
    assert roles.get("probe_step") and roles.get("probe_dup")
    for lines in batches["parts"].values():
        for l in lines[1:]:
            assert "_meta" not in json.loads(l) and "role" not in l.split('"input"')[0]


def test_task_verdicts_offer_the_fields_and_the_three_decisions(batches):
    for t in batches["tasks"][:50]:
        v = t["allowed_verdicts"]
        assert {"accept", "rename", "reject"} <= set(v)
        fields = {f["id"] for f in t["input"]["fields"]}
        assert {x.split(":")[1] for x in v if x.startswith("reparent:")} == fields


def test_answers_validate_and_rename_needs_a_name(batches):
    lines = batches["parts"][0]

    def pick(t):
        return {"verdict": "accept"}
    assert validate_answers(lines, fake_answers(lines, pick)) == []

    def rename_no_name(t):
        return {"verdict": "rename"}
    assert any("name" in e for e in validate_answers(lines, fake_answers(lines, rename_no_name)))

    def rename(t):
        return {"verdict": "rename", "name": "Baking sourdough bread"}
    assert validate_answers(lines, fake_answers(lines, rename)) == []

    def too_long(t):
        return {"verdict": "rename", "name": "one two three four five six seven eight nine"}
    assert validate_answers(lines, fake_answers(lines, too_long))

    def name_on_accept(t):
        return {"verdict": "accept", "name": "X"}
    assert validate_answers(lines, fake_answers(lines, name_on_accept))

    def foreign(t):
        return {"verdict": "reparent:c.not_offered"}
    assert validate_answers(lines, fake_answers(lines, foreign))


def test_ingest_adds_accepted_renamed_and_reparented_cards_and_only_new_ids(real, batches):
    exp = real["exp"]
    cands = exp["candidates"]
    other = next(f for f in real["exp"]["thin"] if f != cands[2]["parents"][0]["id"])
    decisions = {cands[0]["id"]: {"verdict": "accept"}, cands[1]["id"]: {"verdict": "rename", "name": "Doing a better named thing"}, cands[2]["id"]: {"verdict": f"reparent:{other}"},
                 cands[3]["id"]: {"verdict": "reject"}}
    migration = json.loads((FINE / "fine_v1_to_v2_migration.json").read_text(encoding="utf-8"))["rows"]
    draft, rows, rep = ex.apply_expansion(real["cards"], migration, exp, decisions, real["coarse"])
    new = draft[len(real["cards"]):]
    assert rep["accepted"] == 3 and [c["id"] for c in new] == [cands[0]["id"], cands[1]["id"], cands[2]["id"]]
    assert draft[:len(real["cards"])] == real["cards"], "existing domains are untouched"
    for c in new:
        validate_card(c)
        assert c["level"] == "fine" and c["status"] == "score_only"
        assert sum(l["weight"] for l in c["links"] if l["rel"] == "upstream") == 1.0
    assert new[1]["label"] == "Doing a better named thing" and {"lang": "en", "text": cands[1]["name"]} in new[1]["aliases"]
    assert new[2]["links"][0]["id"] == other and any(l["id"] == cands[2]["parents"][0]["id"] and l["rel"] == "overlap" for l in new[2]["links"])
    added = rows[len(migration):]
    assert [r["new"] for r in added] == [c["id"] for c in new] and all(r["action"] == "new" and r["old"] is None for r in added)
    assert rows[:len(migration)] == migration, "the migration table is only extended"
    assert graph_problems(draft, [r for r in rows if r["action"] != "new"], real["coarse"]) == []


def test_ingest_refuses_an_id_already_in_the_draft(real):
    c = real["exp"]["candidates"][0]
    clash = dict(real["cards"][0], id=c["id"])
    with pytest.raises(ValueError):
        ex.apply_expansion([clash], [], real["exp"], {c["id"]: {"verdict": "accept"}}, real["coarse"])


def test_read_answers_roundtrip_from_a_directory(tmp_path, batches):
    for p, lines in batches["parts"].items():
        if p > 1:
            break
        (tmp_path / f"fine_expand.v1.part{p}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
        ans = fake_answers(lines, lambda t: {"verdict": "reject"})
        (tmp_path / f"fine_expand.v1.part{p}.answers.jsonl").write_text("\n".join(ans) + "\n", encoding="utf-8")
    got, errors, missing = ex.read_answers(tmp_path)
    assert errors == [] and missing == [] and len(got) == 2 * 25 and {a["verdict"] for a in got.values()} == {"reject"}


# ---- the generation loop's targets ----
def test_loop_targets_load_into_the_generation_loop_and_hold_the_pending_candidates(real, tmp_path):
    t = ex.loop_targets(real["exp"], real["cards"], real["coarse"], real["gaps"])
    assert set(t["pending"]) <= set(t["ids"]["fine"]) and len(t["pending"]) == len(real["exp"]["candidates"])
    assert set(t["ids"]["coarse"]) <= set(real["exp"]["thin"])
    committed = json.loads((ROOT / "data" / "events" / "loop_targets_v1.json").read_text(encoding="utf-8"))
    assert committed == json.loads(json.dumps(t))
    path = tmp_path / "targets.json"
    path.write_text(json.dumps(t), encoding="utf-8")
    uni, ids = gl.load_targets(path)
    orders, cut = gl.generation_orders(uni, ids, 1, cap=10_000)
    assert cut == 0 and len(orders) == len(ids["coarse"]) + len(ids["fine"])
    assert {o["id"] for o in orders} >= set(t["pending"])
    pend = next(o for o in orders if o["id"] == t["pending"][0])
    assert pend["level"] == "fine" and pend.get("parent")
    batches_ = gl.build_gen_batches(orders, 1)
    assert batches_


def test_loop_targets_hold_thin_fields_and_existing_unreached_domains_not_populated_ones(real):
    t = ex.loop_targets(real["exp"], real["cards"], real["coarse"], real["gaps"])
    thin = set(real["exp"]["thin"])
    unreached = {r["id"] for r in real["gaps"]["fine"]["unreached_list"]}
    pend = set(t["pending"])
    for i, v in t["universe"]["fine"].items():
        assert v["parent"] in thin
        assert i in pend or i in unreached


# ---- governed ----
def test_the_governed_thresholds_are_listed_in_the_readme():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    keys = [k for k in GOVERNED if k.startswith("fineexpand.")]
    assert len(keys) == 11
    for k in keys:
        assert k in readme, k
        assert GOVERNED[k]["source"] and "default" in GOVERNED[k]


def test_the_validator_rejects_a_blank_name():
    with pytest.raises(ValidationError):
        ex.validate_fine_expand_answer({"verdict": "rename", "name": "  "}, {})
