"""Final-match rebuild across prompt versions (LI.122, LI.132, LI.137): `tools/final_match_ingest.py --all` replays every stage that has a manifest, whatever its prompt version, in the global stage order
(`fm.stage_order`: the stage number, then the prompt version, then the name), so a v3 stage (stage 7, the source-first rounds) reaches the bank and re-matches an earlier version's events.

Outcomes asserted on a scratch library: a v3 stage's admitted answer is in the bank beside the v2 stages' (red baseline: only the latest version's stages replayed, so the v2 entries vanished and a stage
without a manifest never entered); a later version's re-match of an event replaces the earlier version's verdict; a rerun is byte-identical; the builders write manifests with the source kind."""
import json
import sys
import warnings
from pathlib import Path

import pytest

from lifeimage import bank_v4 as b
from lifeimage import candidate_rarity as cr
from lifeimage import final_match as fm
from lifeimage import source_first as sf
from test_final_match import answer_for, blind_for, event  # noqa: E402  (shared synthetic fixtures)

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))
import final_match_ingest as ing  # noqa: E402

OUTS = ("events.jsonl", "v4.jsonl", "candidates.jsonl", "proposals.jsonl")


def _ev(i, rate_conf=0.85):
    e = event(i)
    e["id"] = f"syn.{i}"
    e["notes"]["prevalence"]["confidence"] = rate_conf
    e["notes"]["snippet"] = "a table row"
    e["notes"]["locator"] = "https://example.org/table"
    e["notes"]["retrieved_on"] = "2026-12-12"
    e["notes"]["prevalence"]["denominator"] = {"population": "all residents", "share_of_population": 1.0, "source": "synthetic"}
    return e


def _jl(p, rows):
    Path(p).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def _answer_file(batch, conf):
    """`<batch>.answers.jsonl`: a valid answer to every task of the batch, at domain confidence `conf`."""
    lines = [json.loads(l) for l in Path(batch).read_text(encoding="utf-8").splitlines() if l.strip()]
    head, out = lines[0], []
    for t in lines[1:]:
        a = answer_for(t, conf=conf, rarity_conf=0.85)
        a["roles"] = [dict(r, confidence=0.8) for r in a["roles"]]
        a.update(task_id=t["task_id"], task_type=t["task_type"], input_hash=t["input_hash"], variant=t["variant"], model=head["model"], prompt_version=t["prompt_version"])
        out.append(a)
    _jl(Path(batch).with_name(Path(batch).name[:-len(".jsonl")] + ".answers.jsonl"), out)


@pytest.fixture
def lib(tmp_path, monkeypatch):
    """A scratch library whose v2 stage1 matches syn.0, syn.1 and syn.3 and whose v3 stage7 (built by `cr.build_stage7`, so its manifest comes from the builder) re-matches syn.0 (below the domain gate)
    and syn.3 (above it) and matches syn.2 afresh. Returns (library dir, the stage directory)."""
    sd, d = tmp_path / "batches", tmp_path / "lib"
    sd.mkdir()
    (d / "data" / "library").mkdir(parents=True)
    for n in OUTS:
        (d / n).write_text("", encoding="utf-8")
    monkeypatch.setattr(fm, "REQUIRE_DRAWABLE", False)
    for attr, path in (("STAGE_DIR", sd), ("ROOT", d), ("EVENTS_V4", d / "events.jsonl"), ("PROPOSALS", d / "proposals.jsonl"), ("REVIEW_ACTIONS", d / "none.jsonl"), ("RERUN_IDS", d / "none.json")):
        monkeypatch.setattr(fm, attr, path)
    monkeypatch.setattr(b, "V4", d / "v4.jsonl")
    monkeypatch.setattr(b, "CANDIDATES", d / "candidates.jsonl")
    ev_a = [_ev(0), _ev(1), _ev(3)]
    ev_b = [_ev(0), _ev(2), _ev(3)]
    orig = fm.load_stage
    everything = {e["id"]: e for e in ev_a + ev_b}
    monkeypatch.setattr(fm, "load_stage", lambda name, out_dir=None, events=None, entries=None, version=fm.VERSION: orig(name, out_dir=sd, events=list(everything.values()), entries=entries, version=version))
    builder2 = fm.Builder(version=2, expand_fine_children=False)
    srcs = [fm.source_from_event(e) for e in ev_a]
    paths = fm.write_stage(srcs, {e["id"]: blind_for(e) for e in ev_a}, builder2, "stage1", sd, version=2)
    _answer_file(paths["main"][0], 0.8)
    (sd / "final_match.v2.stage1.manifest.json").write_text(json.dumps({"stage": "stage1", "source": "events", "version": 2, "events": [{"id": e["id"]} for e in ev_a]}), encoding="utf-8")
    # v3 stage 7 through its builder: the blind answers are found beside the batches (stubbed to the synthetic blind answers)
    for n in ("blind.v12.cand7.part0.jsonl", "blind.v12.cand7.part0.answers.jsonl"):
        (sd / n).write_text("", encoding="utf-8")
    monkeypatch.setattr(fm, "load_blind", lambda batch=None, answers=None: {e["id"]: blind_for(e) for e in ev_b})
    monkeypatch.setattr(fm.Builder, "__init__", _builder_init(fm.Builder.__init__))
    ev7 = d / "events7.jsonl"
    _jl(ev7, ev_b)
    out = cr.build_stage7(events_path=ev7, out_dir=sd, batches_dir=sd)
    assert "built" in out, out
    # syn.0 re-matched below the domain gate (0.75 < 0.8), syn.2 and syn.3 above it: answers per task by event id
    for p in out["built"]["main"]:
        _answer_file(p, 0.8)
        rows = [json.loads(l) for l in Path(p[:-len(".jsonl")] + ".answers.jsonl").read_text().splitlines()]
        tasks = {json.loads(l)["task_id"]: json.loads(l)["input"]["id"] for l in Path(p).read_text().splitlines()[1:]}
        for a in rows:
            if tasks[a["task_id"]] == "syn.0":
                for dm in a["domains"]:
                    dm["confidence"] = 0.75
        _jl(p[:-len(".jsonl")] + ".answers.jsonl", rows)
    return d, sd


def _builder_init(orig):
    def init(self, *a, **k):
        k["expand_fine_children"] = False
        orig(self, *a, **k)
    return init


def _bank(d):
    return {r["task_id"]: r for n in ("events.jsonl", "v4.jsonl") for r in map(json.loads, (d / n).read_text().splitlines() if (d / n).read_text().strip() else [])}


def _cands(d):
    return [json.loads(l) for l in (d / "candidates.jsonl").read_text().splitlines() if l.strip()]


def _rebuild():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        ing.main(["--all", "--write"])


def test_the_builder_wrote_stage7_a_manifest_with_its_source_and_order(lib):
    d, sd = lib
    m = json.loads((sd / "final_match.v3.stage7.manifest.json").read_text())
    assert m["stage"] == "stage7" and m["source"] == "candidate_events" and m["order"] == 7 and m["version"] == 3
    assert {e["id"] for e in m["events"]} == {"syn.0", "syn.2", "syn.3"} and set(m["source"] for _ in [0]) == {"candidate_events"}


def test_source_first_rounds_follow_stage_7_and_their_builder_writes_a_manifest(tmp_path, monkeypatch):
    assert fm.stage_order("stage7") == 7 and fm.stage_order("sf1") == 8 and fm.stage_order("stage6r") == 6
    ev = [_ev(5)]
    for n in ("blind.v12.sf1.part0.jsonl", "blind.v12.sf1.part0.answers.jsonl"):
        (tmp_path / n).write_text("", encoding="utf-8")
    monkeypatch.setattr(fm, "load_blind", lambda batch=None, answers=None: {"syn.5": blind_for(ev[0])})
    monkeypatch.setattr(fm.Builder, "__init__", _builder_init(fm.Builder.__init__))
    out = sf.build_final_match(ev, batches_dir=tmp_path, out_dir=tmp_path)
    m = json.loads(Path(out["manifest"]).read_text())
    assert m["stage"] == sf.ROUND and m["source"] == "source_first" and m["order"] == 8 and m["version"] == 3 and [e["id"] for e in m["events"]] == ["syn.5"]


def test_a_v3_stages_admitted_answer_reaches_the_bank_beside_the_v2_stages(lib):
    d, _ = lib
    _rebuild()
    bank = _bank(d)
    assert "syn.2" in bank, "stage 7 (v3) admitted syn.2 but the rebuild never replayed it"
    assert "syn.1" in bank, "replaying the latest version alone dropped the v2 stage's entry"


def test_a_later_versions_rematch_supersedes_an_earlier_versions(lib):
    d, _ = lib
    _rebuild()
    bank = _bank(d)
    assert "syn.0" not in bank and any(c["id"] == "syn.0" and c["field"].startswith("domains") and "bank.gate.domain" in c["reason"] for c in _cands(d)), "syn.0: v2 admitted it, v3 held it below the gate; the latest match wins"
    assert "syn.3" in bank and "final match" in bank["syn.3"]["provenance"]["notes"]
    assert not any(c["id"] == "syn.3" for c in _cands(d)), "syn.3 was admitted by v3: no candidate row of an older match may stay"
    assert {"syn.1", "syn.2", "syn.3"} <= set(bank)
    for st in ("v2_stage1", "v3_stage7"):
        assert (d / "data" / "library" / f"final_match_{st}_report.json").exists(), st


def test_the_rebuild_is_byte_identical_on_rerun_and_does_not_depend_on_the_starting_bank(lib):
    d, _ = lib
    _rebuild()
    first = {n: (d / n).read_bytes() for n in OUTS}
    assert first["events.jsonl"], "premise: the rebuild wrote a bank"
    _rebuild()
    assert first == {n: (d / n).read_bytes() for n in OUTS}, "a second rebuild changed bytes"
    (d / "events.jsonl").write_text('{"task_id": "syn.0", "stale": true}\n', encoding="utf-8")
    _rebuild()
    assert first == {n: (d / n).read_bytes() for n in OUTS}, "the rebuild depends on the bank it started from"
