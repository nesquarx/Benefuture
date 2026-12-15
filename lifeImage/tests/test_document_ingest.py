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


def test_transcript_social_blurb_parsing_and_confidence_auto_escalation(fitted_classifier):
    class CountingMockBackend:
        def __init__(self):
            self.calls = 0

        def generate_json(self, messages, *, temp, max_tokens, seed):
            self.calls += 1
            return json.dumps({
                "kept": [
                    {
                        "text": "Samir Hassan completed a commercial gas safety certificate in Scotland.",
                        "focus": "Samir Hassan",
                        "valid_time": "2019",
                        "section": "main",
                        "stripped_non_focus_clauses": [],
                    }
                ],
                "rejected": [],
            }), 30

    clean_resume = (
        "Kenichi Takahashi\nEXPERIENCE\nSenior Civil Engineer | Metro Works | 2019-2023\n"
        "- Led structural engineers completing bridge seismic retrofits across Osaka Prefecture.\n"
    )
    mock_clean = CountingMockBackend()
    res_clean = di.ingest_document_to_lifeimage(
        clean_resume,
        "Kenichi Takahashi",
        fitted_classifier,
        doc_type="resume",
        backend=mock_clean,
        splitter="auto",
        use_llm=False,
    )
    assert mock_clean.calls == 0
    assert res_clean["splitter"] == "auto_deterministic"
    assert res_clean["filter_stats"]["needs_llm_escalation"] is False

    messy_blurb = (
        "tbh i started washing dishes at three glasgow curry houses in 2019 lmao "
        "then i completed a commercial gas safety certificate now i repair restaurant ventilation hoods across scotland ngl"
    )
    mock_messy = CountingMockBackend()
    res_messy = di.ingest_document_to_lifeimage(
        messy_blurb,
        "Samir Hassan",
        fitted_classifier,
        doc_type="social_blurb",
        backend=mock_messy,
        splitter="auto",
        use_llm=False,
    )
    assert mock_messy.calls == 1
    assert res_messy["splitter"] == "auto_escalated_doc_llm"
    assert res_messy["filter_stats"]["needs_llm_escalation"] is True

    trn_text = (
        "[00:01:12] Host: Earlier on the show Dr. Richard Lee discussed fusion reactors.\n"
        "[00:01:40] Yuki Sato: Um, yeah, so like I inspected coastal tsunami seawalls in Sendai."
    )
    trn_units = di.segment_document(trn_text, doc_type="transcript")
    trn_f = di.filter_and_bind_subject(trn_units, "Yuki Sato", doc_type="transcript")
    assert len(trn_f["kept"]) == 1
    assert "coastal tsunami seawalls" in trn_f["kept"][0]["text"]
    assert trn_f["kept"][0]["text"][0].isupper()
    assert len(trn_f["rejected"]) == 1


def test_approved_fine_domain_reincorporation_clean_trace(tmp_path):
    from lifeimage import fine_detail_audit as fda
    from tools import local_loop

    loop_dir = tmp_path / "loop"
    loop_dir.mkdir()
    cand_ev = {
        "id": "lcev.test001",
        "statement": "Malala studies bacterial disease in urban Edinburgh pigeons.",
        "focus": "Malala",
        "domain_id": "c.life_sciences",
        "upstream": {"c.life_sciences": 1.0},
        "proposed_domains": [
            {
                "label": "urban pigeon pathology",
                "proposal_key": "urban_pigeon_pathology",
                "parent_id": "c.life_sciences",
                "chain": ["urban pigeon pathology", "Life sciences"],
                "rel": "content",
                "confidence": 0.72,
                "source": "auto_fine_detail_proposal",
                "status": "proposed",
            }
        ],
        "fine_detail_audit": {"uncovered_fine_details": [], "proposed_domains": [{"label": "urban pigeon pathology"}], "fine_detail_preserved": True},
    }
    (loop_dir / "candidate_events_local.jsonl").write_text(json.dumps(cand_ev) + "\n", encoding="utf-8")
    (loop_dir / "extracted_domain_proposals_local.jsonl").write_text(
        json.dumps({
            "label": "urban pigeon pathology",
            "proposal_key": "urban_pigeon_pathology",
            "parent_id": "c.life_sciences",
            "rel": "content",
            "status": "proposed",
            "source_event_id": "lcev.test001",
            "source_event_ids": ["lcev.test001"],
        }) + "\n",
        encoding="utf-8",
    )
    (loop_dir / "domain_proposals_local.jsonl").write_text(
        json.dumps({
            "id": "local_promo.test001",
            "kind": "fine_domain",
            "domain_id": "f.urban_pigeon_pathology",
            "name": "Urban pigeon pathology",
            "aliases": ["urban pigeon pathology"],
            "verdict": "accept_new_fine",
            "proposal_key": "urban_pigeon_pathology",
            "source_candidate_id": "ext.urban_pigeon_pathology",
            "source_candidate_label": "urban pigeon pathology",
            "source_event_ids": ["lcev.test001"],
        }) + "\n",
        encoding="utf-8",
    )

    stats = fda.reincorporate_approved_fine_domains(ROOT, loop_dir, apply=True)
    assert stats["events_updated"] == 1
    assert stats["fine_links_reincorporated"] == 1
    assert stats["proposals_marked_reincorporated"] == 1

    updated_ev = json.loads((loop_dir / "candidate_events_local.jsonl").read_text(encoding="utf-8").strip())
    assert any(d["domain"] == "f.urban_pigeon_pathology" for d in updated_ev["fine_domains"])
    assert any(tr["domain_id"] == "f.urban_pigeon_pathology" and tr["proposal_key"] == "urban_pigeon_pathology" for tr in updated_ev["reincorporated_fine_domains"])
    assert updated_ev["proposed_domains"] == []
    assert updated_ev["fine_detail_audit"]["fine_detail_preserved"] is True

    q_row = json.loads((loop_dir / "extracted_domain_proposals_local.jsonl").read_text(encoding="utf-8").strip())
    assert q_row["status"] == "reincorporated"
    assert q_row["resolved_domain_id"] == "f.urban_pigeon_pathology"
    assert "lcev.test001" in q_row["reincorporated_event_ids"]

    picks = local_loop._select_domain_candidates(ROOT, set(), 500, loop_dir=loop_dir)
    assert not any(p.get("id") == "ext.urban_pigeon_pathology" for p in picks)


def test_proposal_sanity_filters_reject_age_person_verb_fragments():
    from lifeimage import fine_detail_audit as fda

    bad_stmt = (
        "Twenty-nine-year-old postdoctoral fellow Mei operates a five-axis CNC milling machine "
        "while structural engineer Tariq inspected coastal tsunami seawalls."
    )
    frags = fda.extract_salient_fine_details(bad_stmt, focus="Mei")
    joined = " | ".join(frags).lower()
    assert "twenty-nine-year-old" not in joined
    assert "tariq" not in joined
    assert any("cnc milling machine" in x or "coastal tsunami seawalls" in x for x in frags)

    good = fda.extract_salient_fine_details(
        "Malala studies bacterial disease in Edinburgh pigeons and recorded deposition proceedings in parish archives.",
        focus="Malala",
    )
    assert "bacterial disease" in good
    assert "edinburgh pigeons" in good
    assert "deposition proceedings" in good


def test_sentence_level_auto_escalation_locks_certain_units(fitted_classifier, tmp_path):
    from tools import local_loop

    class SentenceMockBackend:
        def __init__(self):
            self.calls = 0
            self.targets: list[str] = []

        def generate_json(self, messages, *, temp, max_tokens, seed):
            self.calls += 1
            payload = json.loads(messages[-1]["content"])
            self.targets.append(payload["target_unit"])
            return json.dumps({
                "decision": "reject",
                "kept_statements": [],
                "rejected_reason": "non_mappable_fact",
            }), 25

    bio_with_uncertain_third = (
        "Rhyno Christo Smith is a South African professional rugby union player for Benetton.\n"
        "He usually plays as a fullback in rugby matches.\n"
        "The 2009 NAIA football championship was played at Barron Stadium in Georgia."
    )
    mock_b = SentenceMockBackend()
    res = di.ingest_document_to_lifeimage(
        bio_with_uncertain_third,
        "Rhyno Smith",
        fitted_classifier,
        doc_type="biography",
        backend=mock_b,
        splitter="auto",
        use_llm=False,
    )
    assert mock_b.calls == 1
    assert "Barron Stadium" in mock_b.targets[0]
    assert res["splitter"] == "auto_escalated_sentence_llm"
    assert res["filter_stats"]["escalated_units_count"] == 1
    kept_blob = " ".join(k["text"] for k in res["kept"])
    assert "rugby union player" in kept_blob
    assert "plays as a fullback" in kept_blob
    assert "Barron Stadium" not in kept_blob

    # Guaranteed 1 slot per cycle for extracted_fine_detail even with small cycle limit=3
    loop_dir = tmp_path / "loop_slot"
    loop_dir.mkdir()
    (loop_dir / "extracted_domain_proposals_local.jsonl").write_text(
        json.dumps({
            "label": "urban pigeon pathology",
            "proposal_key": "urban_pigeon_pathology",
            "parent_id": "c.life_sciences",
            "rel": "content",
            "status": "proposed",
            "source_event_ids": ["ev.1", "ev.2"],
        }) + "\n",
        encoding="utf-8",
    )
    picks = local_loop._select_domain_candidates(ROOT, set(), 3, loop_dir=loop_dir)
    assert len(picks) == 3
    assert picks[0]["kind"] == "extracted_fine_detail"
    assert picks[0]["proposal_key"] == "urban_pigeon_pathology"




def test_fine_detail_rejects_generic_single_words_and_blocks_false_reincorporation(tmp_path):
    from lifeimage import fine_detail_audit as fda

    stmt = (
        "Girish Verma in Ho Chi Minh City spent three years compiling a document about "
        "oral histories, while doctors saw patients and ensure compliance with standards."
    )
    frags = fda.extract_salient_fine_details(stmt, focus="Girish")
    low = {f.lower() for f in frags}
    for bad in ("document", "documents", "application", "patients", "attends", "findings", "ensure compliance"):
        assert bad not in low
    assert "ho chi minh city" in low

    loop_dir = tmp_path / "loop"
    loop_dir.mkdir()
    (loop_dir / "domain_proposals_local.jsonl").write_text(
        "".join([
            json.dumps({
                "id": "local_promo.fake_doc",
                "kind": "fine_domain",
                "domain_id": "f.ethnographic_agricultural_fieldwork",
                "name": "Ethnographic agricultural fieldwork",
                "aliases": ["rural agrarian ethnography"],
                "verdict": "accept_new_fine",
                "proposal_key": "document",
                "source_candidate_id": "ext.document",
                "source_candidate_label": "document",
            }) + "\n",
            json.dumps({
                "id": "local_promo.fake_app",
                "kind": "fine_domain",
                "domain_id": "f.residency_and_immigration_application_processing",
                "name": "Residency and immigration application processing",
                "aliases": ["visa residency filing"],
                "verdict": "accept_new_fine",
                "proposal_key": "application",
                "source_candidate_id": "ext.application",
                "source_candidate_label": "application",
            }) + "\n",
        ]),
        encoding="utf-8",
    )
    evs = [
        {
            "id": "lcev.hag",
            "statement": "Girish compiled oral histories to document a saint's life.",
            "focus": "Girish",
            "domain_id": "f.hagiography",
            "proposed_domains": [{"label": "document", "proposal_key": "document"}],
        },
        {
            "id": "lcev.job",
            "statement": "I tailor my resume for each job application on local portals.",
            "focus": "I",
            "domain_id": "f.urban_job_market_navigation",
            "proposed_domains": [{"label": "application", "proposal_key": "application"}],
        },
    ]
    (loop_dir / "candidate_events_local.jsonl").write_text(
        "".join(json.dumps(e) + "\n" for e in evs),
        encoding="utf-8",
    )
    stats = fda.reincorporate_approved_fine_domains(ROOT, loop_dir, apply=True)
    assert stats["fine_links_reincorporated"] == 0
    rows_after = [json.loads(l) for l in (loop_dir / "candidate_events_local.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert not rows_after[0].get("fine_domains")
    assert not rows_after[1].get("fine_domains")
