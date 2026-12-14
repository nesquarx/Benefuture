"""Tests for deterministic document splitting, subject-focus filtering & challenge suite (LI.133)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import document_ingest as di

SUITE_PATH = ROOT / "data/library/local_loop/document_challenge_suite.jsonl"


def test_deterministic_resume_and_subject_filtering():
    resume_txt = (
        "Jacob MacLeod\n"
        "Edinburgh, Scotland | jacob.macleod@example.uk\n\n"
        "EXPERIENCE\n"
        "Night Janitor | Crown Hospitality | 2021-2024\n"
        "- Cleaned kitchen floors and restaurant waste traps across Edinburgh.\n"
        "- Completed municipal chemical safety certification.\n"
        "Crown Hospitality is an award-winning Michelin-starred dining group. "
        "Head Chef Luc Laurent won international pastry awards in Lyon.\n"
    )
    units = di.segment_document(resume_txt, doc_type="resume")
    res = di.filter_and_bind_subject(units, "Jacob MacLeod", doc_type="resume")
    kept_texts = [k["text"] for k in res["kept"]]
    rej_texts = [r["text"] for r in res["rejected"]]

    assert any("Cleaned kitchen floors" in t for t in kept_texts)
    assert any("chemical safety certification" in t for t in kept_texts)
    assert all(k["valid_time"] == "2021" for k in res["kept"])
    assert any("Michelin-starred" in t for t in rej_texts)
    assert any("Luc Laurent" in t for t in rej_texts)
    assert not any("Luc Laurent" in t for t in kept_texts)


def test_biography_pronoun_coref_and_anti_gaming_scrub():
    bio_txt = (
        "Malala Khan works in Edinburgh. She studies bacterial disease in urban pigeons.\n\n"
        "Meanwhile, her husband Tariq runs an admiralty law firm. He argued three shipping disputes in Glasgow.\n\n"
        "Lindiwe Dlamini provided pedicures for Navi Pillay, who won the Nobel Peace Prize for human rights."
    )
    units = di.segment_document(bio_txt, doc_type="biography")
    malala_res = di.filter_and_bind_subject(units[:4], "Malala Khan", doc_type="biography")
    malala_kept = " ".join(k["text"] for k in malala_res["kept"])
    assert "Malala Khan works" in malala_kept and "She studies bacterial" in malala_kept
    assert "Tariq" not in malala_kept and "argued three shipping" not in malala_kept

    lindiwe_res = di.filter_and_bind_subject(units[4:], "Lindiwe Dlamini", doc_type="biography")
    assert len(lindiwe_res["kept"]) == 1
    assert "pedicures for Navi Pillay" in lindiwe_res["kept"][0]["text"]
    assert "Nobel Peace Prize" not in lindiwe_res["kept"][0]["text"]
    assert lindiwe_res["kept"][0]["stripped_non_focus_clauses"]


def test_nine_document_challenge_suite_cpu_filter_and_extract(fitted_classifier):
    docs = [json.loads(l) for l in SUITE_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(docs) == 9
    for doc in docs:
        res = di.ingest_document_to_lifeimage(
            doc["text"],
            doc["subject"],
            fitted_classifier,
            doc_type=doc["doc_type"],
            cohort_aliases=doc.get("cohort_aliases"),
            use_llm=False,
        )
        kept_blob = "\n".join(k["text"] for k in res["kept"]).lower()
        for sub in doc["expected_kept_substrings"]:
            assert sub.lower() in kept_blob, f"{doc['id']}: missed kept substring {sub!r}"
        for sub in doc["expected_rejected_substrings"]:
            assert sub.lower() not in kept_blob, f"{doc['id']}: leaked trap substring {sub!r}"
        assert res["extraction_summary"]["verification_errors"] == 0
        assert res["bts_invalid"] == 0
        assert res["bts_count"] >= 1


def test_fine_detail_preservation_and_auto_proposal(fitted_classifier, tmp_path):
    from lifeimage import neurosymbolic_extract as nx
    from tools import local_loop

    items = [{
        "id": "fd.001",
        "statement": "Malala studies bacterial disease in Edinburgh pigeons and restaurant cuisines.",
        "focus": "Malala",
    }]
    prop_path = tmp_path / "extracted_domain_proposals_local.jsonl"
    recs, summary = nx.extract_profile(
        items,
        fitted_classifier,
        use_llm=False,
        raw_prose=True,
        auto_propose_fine_details=True,
        proposed_domains_path=prop_path,
    )
    assert summary["verification_errors"] == 0
    assert summary["fine_detail_failures"] == 0
    assert summary["proposed_domains_count"] >= 1
    assert recs[0]["fine_detail_audit"]["fine_detail_preserved"] is True
    assert prop_path.is_file() and prop_path.read_text(encoding="utf-8").strip()

    # Check _select_domain_candidates picks up extracted fine-detail proposals
    loop_dir = tmp_path / "loop"
    loop_dir.mkdir()
    (loop_dir / "extracted_domain_proposals_local.jsonl").write_text(
        prop_path.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    picks = local_loop._select_domain_candidates(ROOT, set(), 500, loop_dir=loop_dir)
    assert any(p.get("kind") == "extracted_fine_detail" for p in picks)

    # Disabling auto-proposal or losing fine details MUST fail verification
    fail_recs, fail_summary = nx.extract_profile(
        items,
        fitted_classifier,
        use_llm=False,
        raw_prose=True,
        auto_propose_fine_details=False,
    )
    assert fail_summary["fine_detail_failures"] >= 1
    assert any("fine_detail_loss" in e for e in fail_recs[0]["verification_errors"])


def test_llm_splitter_only_feeds_existing_cpu_extractor(fitted_classifier):
    class MockSplitterBackend:
        def generate_json(self, messages, *, temp, max_tokens, seed):
            return json.dumps({
                "kept": [
                    {
                        "text": "Lindiwe Dlamini provided therapeutic pedicures for Navi Pillay in Johannesburg.",
                        "focus": "Lindiwe Dlamini",
                        "valid_time": "2022",
                        "section": "experience",
                        "stripped_non_focus_clauses": ["who won the Nobel Peace Prize"],
                    },
                ],
                "rejected": [
                    {
                        "text": "Dr. Nomsa Khumalo earned a doctorate in dermatology.",
                        "rejected_reason": "non_subject_entity",
                    },
                ],
            }), 42

    res = di.ingest_document_to_lifeimage(
        "Mock input doc",
        "Lindiwe Dlamini",
        fitted_classifier,
        doc_type="resume",
        backend=MockSplitterBackend(),
        splitter="llm",
        use_llm=False,
    )
    assert res["splitter"] == "llm"
    assert res["fallback_used"] is False
    assert res["extraction_summary"]["llm_escalated"] == 0
    assert res["extraction_summary"]["verification_errors"] == 0
    assert res["fine_detail_failures"] == 0
    assert res["bts_invalid"] == 0
    assert res["proposed_domains_count"] >= 1

