"""Wave 2 variant 1 batches (blind) and the relevance 100 stage."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
BATCHES = ROOT / "data" / "batches"
V0 = [BATCHES / f"domain_refine_events.v3.wave2.part{i:02d}.jsonl" for i in range(8)]
V0A = [p.with_name(p.name.replace(".jsonl", ".answers.jsonl")) for p in V0]
V1 = [BATCHES / f"domain_refine_events.v3.wave2v1.part{i:02d}.jsonl" for i in range(7)]
QUEUE = ROOT / "data/library/li130/candidate_event_queue.jsonl"


def _tool(name="build_domain_refine_events_batch"):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _lines(p):
    return [json.loads(l) for l in Path(p).read_text(encoding="utf-8").splitlines() if l.strip()]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("w2v1")
    _tool().main(["--variant-of", *map(str, V0A), "--variant", "1", "--parts", "7", "--out-dir", str(out)])
    return out


def test_seven_parts_of_at_most_25_hold_the_170_non_reject_tasks_on_haiku_prompt_v3(built):
    got = []
    for i in range(7):
        hdr, *tasks = _lines(built / f"domain_refine_events.v3.wave2v1.part{i:02d}.jsonl")
        assert hdr["model"] == "haiku" and hdr["task_type"] == "domain_refine_events" and 0 < len(tasks) <= 25
        assert all(t["variant"] == 1 and t["prompt_version"] == 3 and t["task_id"].endswith("-v1") for t in tasks)
        got += [t["input_hash"] for t in tasks]
    expected = {r["input_hash"] for a in V0A for r in _lines(a) if r["verdict"] != "reject"}
    assert len(got) == len(set(got)) == 170 and set(got) == expected
    assert not list(built.glob("*wave1v1*"))


def test_variant1_is_blind_and_keeps_the_inputs(built):
    v0 = {t["input_hash"]: t for p in V0 for t in _lines(p)[1:]}
    answers = [r for a in V0A for r in _lines(a)]
    # a name may repeat a candidate label or a label of the shared domain pack in the header; only text beyond both would be a leak
    inputs = (" ".join(json.dumps(t["input"], ensure_ascii=False) for t in v0.values()) + _lines(V0[0])[0]["prefix"]).lower()
    secrets = {r["reason"] for r in answers} | {r["name"] for r in answers if r.get("name") and r["name"].lower() not in inputs}
    secrets |= {e["statement"] for r in answers for e in r.get("candidate_events") or []}
    for i in range(7):
        f = built / f"domain_refine_events.v3.wave2v1.part{i:02d}.jsonl"
        text = f.read_text(encoding="utf-8")
        assert not any(s in text for s in secrets)
        for t in _lines(f)[1:]:
            o = v0[t["input_hash"]]
            assert t["input"] == o["input"] and t["task_id"] == o["task_id"][:-3] + "-v1" and set(t["input"]) == {"candidate"}


def test_committed_files_match_a_deterministic_build(built):
    for i in range(7):
        n = f"domain_refine_events.v3.wave2v1.part{i:02d}.jsonl"
        assert (BATCHES / n).read_bytes() == (built / n).read_bytes()


def test_wave_1_variant_names_are_unchanged(tmp_path):
    v0 = [BATCHES / f"domain_refine_events.v2.wave1.part{i}.answers.jsonl" for i in range(4)]
    _tool().main(["--variant-of", *map(str, v0), "--variant", "1", "--out-dir", str(tmp_path)])
    assert sorted(p.name for p in tmp_path.iterdir()) == [f"domain_refine_events.v2.wave1v1.part{i}.jsonl" for i in range(4)]


# --- relevance 100 ---------------------------------------------------------------------------------------------------------
def _rows():
    return _lines(QUEUE)


def test_relevance_stage_100_is_four_parts_of_25_distinct_from_the_pilot_and_spread_across_domains(tmp_path):
    t = _tool("build_event_relevance_batch")
    t.main(["--stage100", "--out-dir", str(tmp_path)])
    pilot = {x["input"]["event_id"] for x in _lines(BATCHES / "candidate_event_relevance.v1.pilot10.jsonl")[1:]}
    ids, doms = [], []
    by_id = {r["id"]: r for r in _rows()}
    for i in range(4):
        hdr, *tasks = _lines(tmp_path / f"candidate_event_relevance.v1.s100.part{i}.jsonl")
        assert hdr["task_type"] == "candidate_event_relevance" and hdr["model"] == "haiku" and hdr["prompt_version"] == 1 and len(tasks) == 25
        ids += [x["input"]["event_id"] for x in tasks]
        doms += [by_id[x["input"]["event_id"]]["domain_proposal"]["name"] for x in tasks]
    assert len(ids) == len(set(ids)) == 100 and not set(ids) & pilot
    n_domains = len({r["domain_proposal"]["name"] for r in _rows()})
    assert len(set(doms)) >= min(n_domains, 100) * 0.95 or len(set(doms)) == n_domains  # one row per domain before any second
    assert max(doms.count(d) for d in set(doms)) <= 2
    for i in range(4):
        n = f"candidate_event_relevance.v1.s100.part{i}.jsonl"
        assert (BATCHES / n).read_bytes() == (tmp_path / n).read_bytes()


def test_the_pilot_answers_are_ingested_into_the_queue():
    ans = _lines(BATCHES / "candidate_event_relevance.v1.pilot10.answers.jsonl")
    by_id = {r["id"]: r for r in _rows()}
    batch = {t["task_id"]: t for t in _lines(BATCHES / "candidate_event_relevance.v1.pilot10.jsonl")[1:]}
    for a in ans:
        row = by_id[batch[a["task_id"]]["input"]["event_id"]]
        assert row["relevance"]["relevant"] == a["relevant"] and row["relevance"]["confidence"] == a["confidence"]
    mis = by_id["cev.f87a1f6fd7bb0db7.02"]
    assert mis["relevant"] is False and mis["relevance"]["better_domain_hint"] == "Amateur astronomy"
