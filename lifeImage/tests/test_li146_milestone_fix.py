"""LI.146 milestone review (2026-12-27): code-only faults in the training bank."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import li146_bank_build as bb  # noqa: E402

PARA = "Sheryl Sandberg joined the company in 2008 and led its advertising business."
ENTRY = ('Swaminathan, M. S.; Hougas, R. W. (1954). "Cytogenetic Studies in Solanum verrucosum Variety Spectabilis". '
         "American Journal of Botany. 41 (8): 645-651.")


def _act(span: str = "joined the company", verb: str = "joined", agency: str = "participant", actor: str = "focus") -> dict:
    return {"verb": verb, "span": span, "actor": actor, "status": "occurred", "agency": agency, "confidence": 0.9,
            "relations": {"form": ["f.x"], "content": [], "outcome": [], "setting": []}}


def _row(pid: str, focus: str, text: str = PARA, acts: list | None = None) -> dict:
    return {"id": pid, "focus": focus, "text": text, "review_status": "needs_review",
            "acts": acts if acts is not None else [_act()]}


def _write(path: Path, *rows: dict) -> Path:
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def _read(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def test_same_being_under_a_shorter_name_is_a_repeat(tmp_path):
    a = _write(tmp_path / "samples_batch13.jsonl", _row("wiki.ss.p1", "Sheryl Sandberg"))
    b = _write(tmp_path / "samples_multisubject.jsonl", _row("multi.ss.p1.subj_0", "Sandberg"))
    assert bb.lint_bank_corpus([a, b], {"f.x"})["same_focus_repeat"] == 1


def test_different_beings_on_one_paragraph_are_not_repeats(tmp_path):
    text = "Dewey wrote Schools of To-morrow with Evelyn Dewey; Shackleton's father found him a berth."
    f = _write(
        tmp_path / "samples_multisubject.jsonl",
        _row("multi.d.p1.subj_0", "Dewey", text), _row("multi.d.p1.subj_1", "Evelyn Dewey", text),
        _row("multi.d.p1.subj_2", "Shackleton", text), _row("multi.d.p1.subj_3", "Shackleton's father", text),
        _row("multi.d.p1.subj_4", "Oleg Navalny", text),
    )
    g = _write(tmp_path / "samples_other.jsonl", _row("wiki.i", "I", text), _row("wiki.g", "George I", text))
    assert bb.lint_bank_corpus([f, g], {"f.x"})["same_focus_repeat"] == 0


def test_fix_drops_repeats_keeping_the_original_batch_row(tmp_path):
    from tools import li146_milestone_fix as fix

    multi = _write(tmp_path / "samples_local_qwen35b_multisubject.jsonl",
                   _row("multi.ss.p1.subj_0", "Sandberg"), _row("multi.ss.p1.subj_1", "Mark Zuckerberg"))
    batch = _write(tmp_path / "samples_local_qwen35b_batch13.jsonl", _row("wiki.ss.p1", "Sheryl Sandberg"))
    other = _write(tmp_path / "samples_x.jsonl", _row("dup", "Ada", "Ada wrote a note on the engine."))
    same = _write(tmp_path / "samples_y.jsonl", _row("dup", "Ada", "Ada wrote a note on the engine."),
                  _row("dup", "Grace", "Grace built the first compiler for the machine."))
    files = [multi, batch, other, same]
    fix.fix_corpus(files, apply=True)
    assert [r["id"] for r in _read(multi)] == ["multi.ss.p1.subj_1"]
    assert [r["id"] for r in _read(batch)] == ["wiki.ss.p1"]
    rep = bb.lint_bank_corpus(files, {"f.x"})
    assert rep["dup_ids"] == 0 and rep["same_focus_repeat"] == 0 and rep["paragraphs"] == 4


def test_reference_list_entries_are_not_acts(tmp_path):
    from tools import li146_milestone_fix as fix

    prose = "She published the study in 1954 and first presented it in Washington, D.C. (1955)."
    f = _write(
        tmp_path / "samples_b.jsonl",
        _row("ref", "M. S. Swaminathan", ENTRY, [_act(ENTRY, "published")]),
        _row("prose", "Ada", prose, [_act("published the study in 1954", "published")]),
    )
    assert bb.lint_bank_records(_read(f), {"f.x"})["bibliography_act"] == 1
    fix.fix_corpus([f], apply=True)
    assert [r["id"] for r in _read(f)] == ["prose"]
    for entry in ("Hardy, Godfrey Harold (1940). Ramanujan: Twelve Lectures.",
                  "Deming, W. Edwards; Massachusetts Institute of Technology (1982). Quality, Productivity.",
                  "Imagine All the People: A Conversation, Wisdom Publications, 2001, ISBN 978-0-86171-150-5"):
        assert bb.is_reference_entry(entry), entry
    for said in (prose, "In Paris, France (1920) he studied art.", "Washington, D.C. (1963) saw the march."):
        assert not bb.is_reference_entry(said), said


def test_a_graduate_is_not_the_producer_of_the_degree(tmp_path):
    from tools import li146_milestone_fix as fix

    said = "graduated from the university with a bachelor's degree"
    taught = "advised 76 Ph.D. graduates"
    text = f"He {said} and later {taught}."
    f = _write(tmp_path / "samples_b.jsonl", _row("g", "Ada", text, [
        _act(said, "graduated", "producer"), _act(taught, "advised", "producer")]))
    assert bb.lint_bank_records(_read(f), {"f.x"})["graduate_as_producer"] == 1
    fix.fix_corpus([f], apply=True)
    acts = _read(f)[0]["acts"]
    assert [a["agency"] for a in acts] == ["beneficiary", "producer"]
    assert bb.lint_bank_records(_read(f), {"f.x"})["graduate_as_producer"] == 0


def test_grown_acts_carry_their_credential(tmp_path):
    from tools import li146_grow_guard as gg

    said = "graduated from the university with a bachelor's degree"
    item = _row("p1", "Ada", f"Ada {said}.", [_act(said, "graduated", "producer")])
    accepted = tmp_path / "accepted.jsonl"
    rep = gg.process_batch(
        "bank", [item], cfg=gg.GrowGuardConfig(li146_dir=tmp_path), valid_ids={"f.x"}, accepted_out=accepted,
        llm_fn=lambda s, u: {"verdict": "good", "category": "clean", "reason": "ok", "confidence": 0.9},
    )
    assert rep["good"] == 1, rep
    act = _read(accepted)[0]["acts"][0]
    assert act["agency"] == "beneficiary"
    assert act["credential"]["record"] == "cred.isced.6_bachelors"


def test_promoted_domains_and_chess_reach_the_built_map(tmp_path):
    from tools import li146_graph_hygiene as gh

    out = tmp_path / "clean.json"
    assert gh.main(["--out-graph", str(out), "--out-map", str(tmp_path / "map.json"), "--apply"]) == 0
    g = json.loads(out.read_text(encoding="utf-8"))
    ids = {n["id"] for n in g["nodes"]}
    parents = {}
    for e in g["edges"]:
        if e.get("rel") == "upstream":
            parents.setdefault(e["source"], set()).add(e["target"])
    promoted = _read(ROOT / "data/library/li146/domain_proposals_promoted.jsonl")
    assert {r["id"] for r in promoted} <= ids
    assert all(set(r["parents"]) <= parents[r["id"]] for r in promoted)
    assert parents["f.chess"] == {"c.games_play"}
    assert {"f.honours_and_public_recognition", "f.philanthropic_founding_and_giving"} <= ids


def test_an_organisation_never_holds_a_degree_and_graduate_programmes_are_not_degrees():
    from lifeimage import li146_credential_attach as attach
    said = "Mayo Clinic Graduate School of Biomedical Sciences is for graduate students (master's degree, M.D.-Ph.D.)"
    act = {"actor": "focus", "agency": "producer", "status": "occurred", "span": said, "outcome_text": "",
           "relations": {"form": [], "content": [], "outcome": [], "setting": []},
           "credential": {"record": "cred.isced.7_masters", "patch": None, "scores": None, "score_source": None, "migrated_from": "words"}}
    assert attach.attach_credential(act, "organisation") == "removed" and "credential" not in act
    assert not attach.CRED_WORD_RX.search("offers graduate programs and graduate students")
    assert attach.CRED_WORD_RX.search("He is a graduate of Macquarie University")
