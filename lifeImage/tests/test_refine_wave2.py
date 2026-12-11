"""Refinement wave 2 (LI.130/LI.131): up to 500 tasks in 25-task batches on prompt v3, variant 0, none already in wave 1, weighted to the seven fields."""
import importlib.util
import json
import math
from pathlib import Path

import pytest

from lifeimage import li130
from lifeimage.governed import governed
from lifeimage.render.basemap import load_all_cards

ROOT = Path(__file__).resolve().parent.parent
BATCHES = ROOT / "data" / "batches"


def _tool():
    spec = importlib.util.spec_from_file_location("build_dre", ROOT / "tools" / "build_domain_refine_events_batch.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _read(p):
    lines = Path(p).read_text(encoding="utf-8").splitlines()
    return json.loads(lines[0]), [json.loads(l) for l in lines[1:]]


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("wave2")
    mix = _tool().main(["--wave2-out-dir", str(out)])
    return out, mix


@pytest.fixture(scope="module")
def cards():
    return {c["id"]: c for c in load_all_cards(ROOT)}


def _wave1_ids():
    ids = set()
    for p in BATCHES.glob("domain_refine_events.v2.*.jsonl"):
        if not p.name.endswith(".answers.jsonl"):
            ids |= {t["input"]["candidate"]["id"] for t in _read(p)[1]}
    return ids


def _files(out):
    return sorted(out.glob("domain_refine_events.v3.wave2.part*.jsonl"))


def test_wave2_batches_are_named_part00_upward_on_haiku_prompt_v3_variant_0(built):
    out, _ = built
    files = _files(out)
    assert files and files[0].name == "domain_refine_events.v3.wave2.part00.jsonl"
    assert [f.name for f in files] == [f"domain_refine_events.v3.wave2.part{i:02d}.jsonl" for i in range(len(files))]
    for f in files:
        hdr, tasks = _read(f)
        assert hdr["model"] == "haiku" and hdr["prompt_version"] == 3 and 0 < len(tasks) <= 25
        assert "same concept at the same granularity" in hdr["prefix"]  # the alias boundary
        assert all(t["variant"] == 0 and t["prompt_version"] == 3 and t["task_id"].endswith("-v0") for t in tasks)


def test_no_candidate_of_wave_1_the_pilots_or_twice(built):
    out, _ = built
    ids = [t["input"]["candidate"]["id"] for f in _files(out) for t in _read(f)[1]]
    assert len(ids) == len(set(ids))
    assert not set(ids) & _wave1_ids()
    pilot20 = {json.loads(l)["input"]["candidate"]["id"] for l in _tool().PILOT20.read_text(encoding="utf-8").splitlines()[1:]}
    assert not set(ids) & pilot20


def test_every_batch_meets_the_governed_share_and_the_mix_is_reported(built, cards):
    out, mix = built
    share = governed("refine.li130_share")
    total = 0
    for f in _files(out):
        tasks = _read(f)[1]
        n_in = sum(li130.field_of(t["input"]["candidate"], cards) is not None for t in tasks)
        assert n_in >= math.ceil(len(tasks) * share - 1e-9), f.name
        total += len(tasks)
    assert mix["tasks"] == total and sum(mix["fields"].values()) + mix["outside"] == total
    assert set(mix["fields"]) <= set(li130.FIELDS)


def test_the_share_is_never_diluted_to_reach_500_and_the_in_field_pool_is_used_up(built, cards):
    """Fewer than 500 are built exactly when the share cannot be met with the in-field candidates that remain: all of them are used."""
    out, mix = built
    total = mix["tasks"]
    assert 0 < total <= 500
    if total < 500:
        assert mix["in_field_left"] == 0 and "share" in mix["note"]


def test_build_is_deterministic(built, tmp_path):
    out, _ = built
    _tool().main(["--wave2-out-dir", str(tmp_path)])
    assert [f.name for f in _files(tmp_path)] == [f.name for f in _files(out)]
    for f in _files(out):
        assert (tmp_path / f.name).read_bytes() == f.read_bytes()
