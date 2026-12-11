"""Second-variant batches for wave 1: variant 1 of the non-reject tasks, blind to variant 0 (LI.126)."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
BATCHES = ROOT / "data" / "batches"
V0 = [BATCHES / f"domain_refine_events.v2.wave1.part{i}.jsonl" for i in range(4)]
V0A = [p.with_name(p.name.replace(".jsonl", ".answers.jsonl")) for p in V0]
V1 = [BATCHES / f"domain_refine_events.v2.wave1v1.part{i}.jsonl" for i in range(4)]


def _tool():
    spec = importlib.util.spec_from_file_location("build_dre", ROOT / "tools" / "build_domain_refine_events_batch.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _lines(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("v1")
    _tool().main(["--variant-of", *map(str, V0A), "--variant", "1", "--out-dir", str(out)])
    return out


def _expected_non_reject():
    ids = set()
    for a in V0A:
        for r in _lines(a):
            if r["verdict"] != "reject":
                ids.add(r["input_hash"])
    return ids


def test_four_parts_hold_exactly_the_non_reject_tasks(built):
    got = []
    for i in range(4):
        L = _lines(built / f"domain_refine_events.v2.wave1v1.part{i}.jsonl")
        assert 21 <= len(L) - 1 <= 23
        got += [t["input_hash"] for t in L[1:]]
    assert len(got) == len(set(got)) == 89
    assert set(got) == _expected_non_reject()


def test_variant1_tasks_keep_the_inputs_and_change_only_variant_and_id(built):
    v0 = {t["input_hash"]: t for p in V0 for t in _lines(p)[1:]}
    for i in range(4):
        hdr, *tasks = _lines(built / f"domain_refine_events.v2.wave1v1.part{i}.jsonl")
        assert hdr["model"] == "haiku" and hdr["task_type"] == "domain_refine_events"
        for t in tasks:
            o = v0[t["input_hash"]]
            assert t["input"] == o["input"]
            assert t["variant"] == 1 and t["task_id"] == o["task_id"][:-3] + "-v1"
            assert o["task_id"].endswith("-v0")


def test_variant1_is_blind_to_variant0_answers(built):
    answers = [r for a in V0A for r in _lines(a)]
    inputs = " ".join(json.dumps(t["input"], ensure_ascii=False) for p in V0 for t in _lines(p)[1:]).lower()
    # answer text that the task's own input does not already contain (a name may repeat the candidate label)
    secrets = {r["reason"] for r in answers} | {r["name"] for r in answers if r.get("name") and r["name"].lower() not in inputs}
    secrets |= {e["statement"] for r in answers for e in r.get("candidate_events") or []}
    for i in range(4):
        text = (built / f"domain_refine_events.v2.wave1v1.part{i}.jsonl").read_text(encoding="utf-8")
        for s in secrets:
            assert s not in text, s[:40]
        for t in _lines(built / f"domain_refine_events.v2.wave1v1.part{i}.jsonl")[1:]:
            assert set(t) <= {"kind", "task_id", "task_type", "prompt_version", "input_hash", "variant", "k", "input", "allowed_verdicts"}
            assert set(t["input"]) == {"candidate"}


def test_build_is_deterministic_and_committed_files_match(built, tmp_path):
    _tool().main(["--variant-of", *map(str, V0A), "--variant", "1", "--out-dir", str(tmp_path)])
    for i in range(4):
        n = f"domain_refine_events.v2.wave1v1.part{i}.jsonl"
        assert (tmp_path / n).read_bytes() == (built / n).read_bytes()
        assert V1[i].read_bytes() == (built / n).read_bytes()
