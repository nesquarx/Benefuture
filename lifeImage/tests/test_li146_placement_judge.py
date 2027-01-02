"""LI.146 placement judge: a runner judges whether a placed domain holds in the sense its description defines."""
import json

import pytest

from tools import li146_placement_judge as pj


def _node(i, label, description=""):
    return {"id": i, "label": label, "description": description or f"About {label}.", "aliases": []}


GRAPH = {
    "nodes": [_node(i, i.split(".")[1].replace("_", " ")) for i in
              ("c.politics", "f.activism", "f.welfare_claiming", "f.lobbying", "f.strike", "c.welfare_benefits", "f.pension",
               "f.region_x", "f.act", "f.cooking")],
    "edges": [{"rel": "upstream", "source": s, "target": t} for s, t in
              (("f.welfare_claiming", "c.welfare_benefits"), ("f.pension", "c.welfare_benefits"),
               ("c.welfare_benefits", "c.politics"), ("f.activism", "c.politics"), ("f.strike", "f.activism"))],
}
TEXT = "Ada was an American welfare rights activist."
SPAN = "was an American welfare rights activist"


class Shortlister:
    def shortlist(self, span, verb="", top_k=25):
        ids = ["c.welfare_benefits", "f.activism", "f.act", "f.region_x", "f.lobbying", "f.cooking"]
        return [{"id": i} for i in ids][:top_k]


def _row(rid="r1", content=("c.welfare_benefits",), form=()):
    act = {"verb": "was", "span": SPAN, "actor": "focus", "agency": "producer", "status": "occurred",
           "relations": {"form": list(form), "content": list(content), "outcome": [], "setting": []},
           "domain_weights": {"c.welfare_benefits": 0.85}, "domain_confidences": {"c.welfare_benefits": 0.9},
           "outcome_text": "", "no_leaf_fits": True}
    return {"id": rid, "focus": "Ada", "text": TEXT, "acts": [act]}


def _bank(tmp_path, *rows):
    p = tmp_path / "samples_x.jsonl"
    p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return p


def _build(tmp_path, *rows, picks=None):
    bank = _bank(tmp_path, *(rows or [_row()]))
    picks = picks or [{"row_id": "r1", "act_index": 0, "slot": "content", "domain": "c.welfare_benefits"}]
    manifest = pj.build(picks, [bank], GRAPH, Shortlister(), tmp_path / "batches", "t", credential_nodes={"f.act"})
    m = json.loads(manifest.read_text(encoding="utf-8"))
    batch = manifest.parent / m["batches"][0]
    lines = [json.loads(x) for x in batch.read_text(encoding="utf-8").splitlines()]
    return bank, manifest, batch, lines


def _answer(batch, header, task, verdict, reason="the description is about receiving aid, not campaigning"):
    a = {k: task[k] for k in ("task_id", "task_type", "input_hash", "variant", "prompt_version")}
    a.update(model=header["model"], verdict=verdict, reason=reason)
    path = batch.with_name(batch.name.replace(".jsonl", ".answers.jsonl"))
    path.write_text(json.dumps(a) + "\n", encoding="utf-8")
    return path


def test_build_offers_shortlist_and_family_without_the_placed_domain(tmp_path):
    _, _, _, (header, task) = _build(tmp_path)
    assert header["task_type"] == "placement_judge" and header["prompt_version"] == 2 and header["prefix"]
    inp = task["input"]
    assert inp["paragraph"] == TEXT and inp["focus"] == "Ada" and inp["slot"] == "content"
    assert inp["act"] == {"span": SPAN, "verb": "was", "agency": "producer", "status": "occurred"}
    assert inp["placed"]["id"] == "c.welfare_benefits" and inp["placed"]["description"]
    offered = {a["id"] for a in inp["alternatives"]}
    # shortlist, children (pension, claiming) and siblings (activism); no placed, credential or region node
    assert offered == {"f.activism", "f.lobbying", "f.cooking", "f.pension", "f.welfare_claiming"}
    assert set(task["allowed_verdicts"]) == {"keep", "remove"} | {f"replace:{i}" for i in offered}
    assert "row_id" not in json.dumps(task)


def test_alternatives_are_capped_at_fifteen(tmp_path):
    graph = {"nodes": [_node(f"f.n{i}", f"n{i}") for i in range(40)] + [_node("c.top", "top")],
             "edges": [{"rel": "upstream", "source": f"f.n{i}", "target": "c.top"} for i in range(40)]}

    class Many:
        def shortlist(self, span, verb="", top_k=25):
            return [{"id": f"f.n{i}"} for i in range(40)][:top_k]

    got = pj.alternatives(graph, Many(), SPAN, "was", "f.n0", seed="s", credential_nodes=set())
    assert len(got) == 15 and "f.n0" not in got and len(set(got)) == 15
    assert got != sorted(got)
    assert got == pj.alternatives(graph, Many(), SPAN, "was", "f.n0", seed="s", credential_nodes=set())


def test_build_rejects_a_placement_the_bank_does_not_hold(tmp_path):
    with pytest.raises(ValueError):
        _build(tmp_path, picks=[{"row_id": "r1", "act_index": 0, "slot": "form", "domain": "c.welfare_benefits"}])


def test_check_passes_offered_verdicts_and_faults_others(tmp_path):
    _, _, batch, (header, task) = _build(tmp_path)
    assert pj.check(batch, _answer(batch, header, task, "replace:f.activism")) == []
    assert pj.check(batch, _answer(batch, header, task, "replace:f.strike"))
    assert pj.check(batch, _answer(batch, header, task, "replace:c.welfare_benefits"))
    assert pj.check(batch, _answer(batch, header, task, "keep", reason="scored 9 of 10"))


def test_dry_run_changes_nothing_and_apply_replaces_in_place(tmp_path):
    bank, manifest, batch, (header, task) = _build(tmp_path, _row(), _row("r2"))
    _answer(batch, header, task, "replace:f.activism")
    before = bank.read_text(encoding="utf-8")
    log = tmp_path / "log.jsonl"
    rep = pj.apply(manifest, write=False, log=log)
    assert rep["replaced"] == 1 and bank.read_text(encoding="utf-8") == before and not log.exists()
    pj.apply(manifest, write=True, log=log)
    first, second = bank.read_text(encoding="utf-8").splitlines()
    act = json.loads(first)["acts"][0]
    assert act["relations"]["content"] == ["f.activism"]
    assert act["domain_weights"] == {"f.activism": 0.85} and act["domain_confidences"] == {"f.activism": 0.9}
    assert act["no_leaf_fits"] is False
    assert second == before.splitlines()[1]
    entry = json.loads(log.read_text(encoding="utf-8"))
    assert entry["domain"] == "c.welfare_benefits" and entry["replacement"] == "f.activism" and entry["result"] == "replaced"
    # a second run finds the placement gone and changes nothing
    after = bank.read_text(encoding="utf-8")
    assert pj.apply(manifest, write=True, log=log)["stale"] == 1 and bank.read_text(encoding="utf-8") == after


def test_remove_drops_the_domain_and_a_replacement_already_placed_is_not_doubled(tmp_path):
    bank, manifest, batch, (header, task) = _build(tmp_path)
    _answer(batch, header, task, "remove")
    pj.apply(manifest, write=True, log=tmp_path / "log.jsonl")
    act = json.loads(bank.read_text(encoding="utf-8"))["acts"][0]
    assert act["relations"]["content"] == [] and act["domain_weights"] == {} and act["no_leaf_fits"] is True

    d = tmp_path / "two"
    d.mkdir()
    bank, manifest, batch, (header, task) = _build(d, _row(form=("f.activism",)))
    _answer(batch, header, task, "replace:f.activism")
    pj.apply(manifest, write=True, log=d / "log.jsonl")
    act = json.loads(bank.read_text(encoding="utf-8"))["acts"][0]
    assert act["relations"] == {"form": ["f.activism"], "content": [], "outcome": [], "setting": []}


def test_an_answer_that_fails_the_check_is_not_applied(tmp_path):
    bank, manifest, batch, (header, task) = _build(tmp_path)
    _answer(batch, header, task, "replace:f.strike")
    before = bank.read_text(encoding="utf-8")
    rep = pj.apply(manifest, write=True, log=tmp_path / "log.jsonl")
    assert rep["invalid"] == 1 and bank.read_text(encoding="utf-8") == before


def test_the_sealed_test_file_is_refused(tmp_path):
    with pytest.raises(ValueError):
        pj.build([], [tmp_path / "paragraphs_test.jsonl"], GRAPH, Shortlister(), tmp_path, "t", credential_nodes=set())


def test_two_runs_apply_only_the_verdicts_they_agree_on(tmp_path, monkeypatch):
    import json
    from tools import li146_placement_judge as pj
    def run(name, verdicts):
        tasks = [{"kind": "task", "task_id": f"{name}{i}", "task_type": "placement_judge", "prompt_version": 2, "input_hash": "h",
                  "input": {}, "allowed_verdicts": ["keep", "remove", "replace:f.x"]} for i in range(3)]
        batch = tmp_path / f"{name}.part0.jsonl"
        batch.write_text("".join(json.dumps(t) + "\n" for t in [{"kind": "header"}] + tasks))
        (tmp_path / f"{name}.part0.answers.jsonl").write_text("".join(json.dumps({"task_id": t["task_id"], "verdict": v, "reason": "words"}) + "\n" for t, v in zip(tasks, verdicts)))
        man = tmp_path / f"{name}.manifest.json"
        man.write_text(json.dumps({"batches": [batch.name], "tasks": {f"{name}{i}": {"row_id": "r", "act_index": 0, "slot": "form", "domain": f"f.d{i}", "file": "x"} for i in range(3)}}))
        return man
    a, b = run("a", ["remove", "replace:f.x", "keep"]), run("b", ["remove", "keep", "keep"])
    monkeypatch.setattr(pj, "_good_answers", lambda batch, answers: ({x["task_id"]: x for x in map(json.loads, answers.read_text().splitlines())}, 0))
    monkeypatch.setattr(pj, "QUEUE", tmp_path / "queue.jsonl")
    got = pj.agree(a, b, tmp_path / "out")
    assert got["agreed_remove"] == 1 and got["agreed_keep"] == 1 and got["disagreed"] == 1
    out = [json.loads(x) for x in (tmp_path / "out" / "a.part0.answers.jsonl").read_text().splitlines()]
    assert [o["verdict"] for o in out] == ["remove", "keep", "keep"] and pj.QUEUE.read_text().count("placement_disputed") == 1
