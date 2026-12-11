"""LI.130: refinement batches are weighted to the six high-value fields (governed `refine.li130_share`)."""
import importlib.util
import json
import math
from pathlib import Path

import pytest

from lifeimage import domain_refine_events as dre
from lifeimage.governed import GOVERNED, governed
from lifeimage.render.basemap import load_all_cards

ROOT = Path(__file__).resolve().parent.parent
PILOT20 = ROOT / "data" / "library" / "li119" / "domain_refine_events" / "pilot_20_batch.jsonl"
NAMES = ["domain_refine_events.v2.pilot10.jsonl"] + [f"domain_refine_events.v2.wave1.part{i}.jsonl" for i in range(4)]
SIZES = [10, 25, 25, 25, 25]


def _tool():
    spec = importlib.util.spec_from_file_location("build_dre", ROOT / "tools" / "build_domain_refine_events_batch.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("dre")
    _tool().main(["--out-dir", str(out), "--prompt-version", "2"])
    return out


@pytest.fixture(scope="module")
def cards():
    return {c["id"]: c for c in load_all_cards(ROOT)}


def _tasks(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    return json.loads(lines[0]), [json.loads(l) for l in lines[1:]]


def _field(cand, cards):
    from lifeimage import li130
    return li130.field_of(cand, cards)


def test_share_is_a_governed_threshold_listed_in_the_readme():
    assert governed("refine.li130_share") == 0.7
    assert "LI.130" in GOVERNED["refine.li130_share"]["source"]
    assert "refine.li130_share" in (ROOT / "README.md").read_text(encoding="utf-8")


def test_every_built_batch_meets_the_governed_share_of_high_value_fields(built, cards):
    share = governed("refine.li130_share")
    for name, size in zip(NAMES, SIZES):
        _, tasks = _tasks(built / name)
        assert len(tasks) == size, name
        n_in = sum(_field(t["input"]["candidate"], cards) is not None for t in tasks)
        assert n_in >= math.ceil(size * share - 1e-9), (name, n_in)


def test_the_wave_spans_all_six_fields_and_the_pilot_most_of_them(built, cards):
    from lifeimage import li130
    wave = [t for n in NAMES[1:] for t in _tasks(built / n)[1]]
    seen = {_field(t["input"]["candidate"], cards) for t in wave} - {None}
    assert seen >= set(li130.FIELDS) - {"early_childhood"}  # LI.131: the seventh field enters with the next waves
    pilot = _tasks(built / NAMES[0])[1]
    assert len({_field(t["input"]["candidate"], cards) for t in pilot} - {None}) >= 5


def test_credential_and_standard_concepts_enter_the_batches(built):
    kinds = [t["input"]["candidate"]["kind"] for n in NAMES for t in _tasks(built / n)[1]]
    assert kinds.count("li130_credential_concept") >= 15
    assert "thin_coarse_gap" in kinds and "sector_only_fine" in kinds


def test_batches_are_disjoint_and_exclude_the_local_pilot(built):
    seen = []
    for n in NAMES:
        seen += [t["input"]["candidate"]["id"] for t in _tasks(built / n)[1]]
    assert len(seen) == len(set(seen)) == 110
    pilot20 = {json.loads(l)["input"]["candidate"]["id"] for l in PILOT20.read_text(encoding="utf-8").splitlines()[1:]}
    assert not pilot20 & set(seen)
    task_ids = [t["task_id"] for n in NAMES for t in _tasks(built / n)[1]]
    assert len(set(task_ids)) == 110


def test_build_is_deterministic(built, tmp_path):
    _tool().main(["--out-dir", str(tmp_path), "--prompt-version", "2"])
    for n in NAMES:
        assert (tmp_path / n).read_bytes() == (built / n).read_bytes()


def test_each_batch_is_answerable_by_a_runner(built):
    for n in NAMES:
        hdr, tasks = _tasks(built / n)
        assert hdr["task_type"] == dre.TASK and hdr["prompt_version"] == 2
        assert "c.visual_arts" in hdr["prefix"] and "confidence" in hdr["prefix"]
        for t in tasks:
            assert t["allowed_verdicts"] == list(dre.VERDICTS) and t["input"]["candidate"]["label"]
    assert "domain_refine_events" in (ROOT / "prompts" / "RUNNER.md").read_text(encoding="utf-8")


def test_check_answers_accepts_a_valid_answer_and_rejects_bad_ones(built, cards):
    cids = {i for i in cards if i.startswith("c.")}
    fids = {i for i in cards if i.startswith("f.")}
    lines = (built / NAMES[0]).read_text(encoding="utf-8").splitlines()
    task = json.loads(lines[1])
    rejected = {"task_id": task["task_id"], "task_type": dre.TASK, "input_hash": task["input_hash"], "variant": 0,
                "prompt_version": 2, "model": json.loads(lines[0])["model"], "verdict": "reject",
                "verdict_confidence": 0.8, "reason": "too vague", "candidate_events": []}
    only = [lines[0], lines[1]]
    assert dre.check_answers(only, [json.dumps(rejected)], coarse_ids=cids, fine_ids=fids) == []
    bad = dict(rejected, verdict_confidence=1.0)
    assert dre.check_answers(only, [json.dumps(bad)], coarse_ids=cids, fine_ids=fids)
    assert dre.check_answers(only, [], coarse_ids=cids, fine_ids=fids)  # missing answer
    assert dre.check_answers(only, [json.dumps(dict(rejected, input_hash="x"))], coarse_ids=cids, fine_ids=fids)


def test_split_refuses_to_dilute_the_share_and_classifier_does_not_force_a_field(cards):
    from lifeimage import li130
    assert li130.field_of({"id": "c.air_travel", "label": "Air travel"}, cards) is None
    with pytest.raises(ValueError, match="pools too small"):
        li130.split_weighted([], [{"id": "x", "label": "x"}] * 10, [10], cards)
