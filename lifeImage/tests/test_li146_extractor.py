"""Unit tests for the end-to-end LI.146 neurosymbolic extractor (CI-safe, no model downloads)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lifeimage import li146_extractor as ext
from lifeimage import li146_score


def _mini_graph() -> dict:
    return {
        "nodes": [
            {"id": "c.health", "label": "Health", "level": "coarse", "description": "Medical care and health services", "aliases": []},
            {"id": "c.education", "label": "Education", "level": "coarse", "description": "Formal and informal learning", "aliases": []},
            {"id": "f.dental_studies", "label": "Dental studies", "level": "fine", "description": "Training in preventing, diagnosing, and treating tooth and gum conditions.", "aliases": ["dentistry", "studying dentistry"]},
            {"id": "f.doctorate", "label": "Doctorate", "level": "fine", "description": "Completing an advanced doctoral research degree.", "aliases": ["PhD"]},
        ],
        "edges": [
            {"source": "f.dental_studies", "target": "c.health", "rel": "upstream"},
            {"source": "f.doctorate", "target": "c.education", "rel": "upstream"},
        ],
    }


def test_guard_blocks_sealed_test():
    with pytest.raises(ValueError, match="sealed"):
        ext.guard_not_sealed_test(Path("lifeImage/data/library/li146/paragraphs_test.jsonl"))


def test_verify_step3_selection_enforces_rules():
    valid_ids = {"c.health", "c.education", "f.dental_studies", "f.doctorate"}
    id_map = {"f.studying_dentistry": "f.dental_studies"}

    # actor != focus => always empty relations
    act_other = {"verb": "taught", "span": "Her teacher taught her", "actor": "other", "status": "occurred", "agency": "producer"}
    res_other, stats_other = ext.verify_step3_selection(
        {"relations": {"form": ["f.dental_studies"], "content": [], "outcome": [], "setting": []}},
        act_other,
        valid_ids=valid_ids,
        id_map=id_map,
    )
    assert res_other["relations"] == {"form": [], "content": [], "outcome": [], "setting": []}
    assert stats_other["dropped_invalid_domains"] == 0

    # focus act => canonicalizes id_map, drops hallucinated ids, clamps weights/confidences, flags needs_review
    act_focus = {"verb": "studied", "span": "studied dentistry", "actor": "focus", "status": "occurred", "agency": "participant", "outcome_text": ""}
    raw = {
        "relations": {
            "form": ["f.studying_dentistry", "f.does_not_exist"],
            "content": ["c.health"],
            "outcome": [],
            "setting": [],
        },
        "domain_weights": {"f.studying_dentistry": 1.8, "c.health": -0.2},
        "domain_confidences": {"f.studying_dentistry": 0.92, "c.health": 0.55},
        "outcome_strength": None,
        "no_leaf_fits": False,
        "new_domains": [],
    }
    res, stats = ext.verify_step3_selection(raw, act_focus, valid_ids=valid_ids, id_map=id_map)
    assert res["relations"]["form"] == ["f.dental_studies"]
    assert res["relations"]["content"] == ["c.health"]
    assert res["domain_weights"]["f.dental_studies"] == 1.0
    assert res["domain_weights"]["c.health"] == 0.1
    assert res["domain_confidences"]["f.dental_studies"] == 0.92
    assert res["domain_confidences"]["c.health"] == 0.55
    assert res["min_confidence"] == 0.55
    assert res["needs_review"] is True
    assert stats["dropped_invalid_domains"] == 1


def test_shortlister_ranks_with_mock_embedder():
    graph = _mini_graph()

    class _MockEmbedder:
        prompts = {}

        def encode(self, texts, normalize_embeddings=True, **kwargs):
            # Simple 2D orthogonal mock vectors: [health/dental, education/phd]
            import math
            out = []
            for t in texts:
                tl = t.lower()
                h = 1.0 if any(k in tl for k in ("tooth", "dent", "health", "medical")) else 0.05
                e = 1.0 if any(k in tl for k in ("phd", "doctor", "educat", "learn")) else 0.05
                n = math.hypot(h, e)
                out.append([h / n, e / n])
            return out

    sl = ext.GraniteShortlister(graph, embedder=_MockEmbedder(), lex_weight=0.12)
    cands = sl.shortlist("studied dentistry", top_k=2)
    assert len(cands) == 2
    assert cands[0]["id"] == "f.dental_studies"
    assert cands[0]["parents"] == ["Health"]


def test_extract_paragraph_end_to_end_stubbed():
    graph = _mini_graph()
    para = {"id": "p1", "focus": "Maya Lin", "text": "Maya Lin studied dentistry and completed a PhD."}

    def step1_stub(prompt, schema):
        return {
            "life_stage": "youth",
            "acts": [
                {
                    "verb": "studied",
                    "span": "Maya Lin studied dentistry",
                    "actor": "focus",
                    "status": "occurred",
                    "agency": "participant",
                    "outcome_text": "",
                    "life_stage": "youth",
                    "confidence": 0.92,
                },
                {
                    "verb": "completed",
                    "span": "completed a PhD",
                    "actor": "focus",
                    "status": "occurred",
                    "agency": "participant",
                    "outcome_text": "completed a PhD",
                    "life_stage": "youth",
                    "confidence": 0.9,
                },
            ],
        }

    class _StubShortlister:
        def shortlist(self, span, verb="", top_k=25):
            return [
                {"id": "f.dental_studies", "label": "Dental studies", "level": "fine", "description": "Tooth care", "parents": ["Health"], "score": 0.9},
                {"id": "f.doctorate", "label": "Doctorate", "level": "fine", "description": "Doctoral degree", "parents": ["Education"], "score": 0.85},
            ]

    def step3_stub(system, user, max_tokens=360):
        if '"verb": "studied"' in user:
            return '{"relations":{"form":["f.dental_studies"],"content":[],"outcome":[],"setting":[]},"domain_weights":{"f.dental_studies":0.9},"domain_confidences":{"f.dental_studies":0.91},"outcome_strength":null,"no_leaf_fits":false,"new_domains":[]}'
        return '{"relations":{"form":["f.doctorate"],"content":[],"outcome":["f.doctorate"],"setting":[]},"domain_weights":{"f.doctorate":0.95},"domain_confidences":{"f.doctorate":0.88},"outcome_strength":"strong","no_leaf_fits":false,"new_domains":[]}'

    rec, meta = ext.extract_paragraph(
        para,
        graph=graph,
        shortlister=_StubShortlister(),
        step1_backend=step1_stub,
        step3_backend=step3_stub,
        id_map={},
    )
    assert rec["id"] == "p1"
    assert len(rec["acts"]) == 2
    assert rec["acts"][0]["relations"]["form"] == ["f.dental_studies"]
    # LI.146(e): the doctorate is a credential, not a domain: it leaves the slots and is attached from the credential bank.
    assert rec["acts"][1]["relations"]["outcome"] == [] and rec["acts"][1]["relations"]["form"] == []
    assert rec["acts"][1]["credential"]["record"] == "cred.isced.8_doctorate"
    assert rec["acts"][1]["outcome_strength"] == "strong"
    assert rec["review_status"] == "auto_high_conf"
    assert rec["min_confidence"] >= 0.88
    assert meta["dropped_invalid_domains"] == 0

    # Compatible with li146_score.compare
    sc = li146_score.compare([rec], [rec], graph)
    assert sc["act_f1"] == 1.0
    assert sc["leaf_exact"] == 1.0


def test_resolve_index_selection_maps_and_clamps():
    candidates = [
        {"id": "f.dental_studies", "label": "Dental studies"},
        {"id": "c.health", "label": "Health"},
        {"id": "f.doctorate", "label": "Doctorate"},
    ]
    raw = {
        "form": [0, 99, 0, 2],  # 99 ignored, dup 0 collapsed, capped at max 2
        "content": [1],
        "outcome": [],
        "setting": [],
        "weight": 0.9,
        "confidence": 0.87,
        "outcome_strength": None,
        "no_leaf_fits": False,
    }
    out = ext.resolve_index_selection(raw, candidates)
    assert out["relations"]["form"] == ["f.dental_studies"]
    assert out["relations"]["content"] == ["c.health"]
    assert out["domain_weights"]["f.dental_studies"] == 0.9
    assert out["domain_confidences"]["c.health"] == 0.87


def test_enclosing_sentence_for_span():
    para = "She grew up in Lisbon. Later she studied dentistry at university. She moved to Porto."
    s = ext.enclosing_sentence_for_span(para, "studied dentistry")
    assert s == "Later she studied dentistry at university."
    assert ext.enclosing_sentence_for_span(para, "not present") == "not present"


def test_shortlister_disk_cache(tmp_path):
    graph = _mini_graph()
    calls = {"n": 0}

    class _CountingEmbedder:
        prompts = {}

        def encode(self, texts, normalize_embeddings=True, **kwargs):
            calls["n"] += 1
            return [[1.0, 0.0] for _ in texts]

    sl1 = ext.GraniteShortlister(graph, embedder=_CountingEmbedder(), cache_dir=tmp_path)
    assert calls["n"] == 1
    sl2 = ext.GraniteShortlister(graph, embedder=_CountingEmbedder(), cache_dir=tmp_path)
    # Reloaded from cache without re-encoding docs
    assert calls["n"] == 1
    assert len(sl1.doc_vecs) == len(sl2.doc_vecs)


def test_step3_schema_cardinality_and_empty_outcome_guard():
    schema = ext.build_step3_index_schema(15)
    props = schema["properties"]
    assert props["form"]["maxItems"] == 1
    assert props["content"]["maxItems"] == 2
    assert props["outcome"]["maxItems"] == 1
    assert props["setting"]["maxItems"] == 1

    # When outcome_text is empty, outcome is cleared (and promoted to form if form was empty)
    act = {"verb": "studied", "span": "studied dentistry", "actor": "focus", "status": "occurred", "agency": "participant", "outcome_text": "", "confidence": 0.9}
    raw = {
        "relations": {"form": [], "content": [], "outcome": ["f.dental_studies"], "setting": []},
        "domain_weights": {"f.dental_studies": 0.9},
        "domain_confidences": {"f.dental_studies": 0.88},
        "outcome_strength": "weak",
        "no_leaf_fits": False,
    }
    res, _ = ext.verify_step3_selection(raw, act, valid_ids={"f.dental_studies"})
    assert res["relations"]["outcome"] == []
    assert res["relations"]["form"] == ["f.dental_studies"]
    assert res["outcome_strength"] is None


def test_cross_encoder_reranker_mock():
    cands = [
        {"id": "f.a", "label": "Alpha", "description": "First"},
        {"id": "f.b", "label": "Beta", "description": "Second"},
        {"id": "f.c", "label": "Gamma", "description": "Third"},
    ]
    rr = ext.CrossEncoderReranker(scorer=lambda pairs: [0.1, 0.95, 0.4])
    top = rr.rerank("verb: span", cands, top_k=2)
    assert [c["id"] for c in top] == ["f.b", "f.c"]
    assert top[0]["rerank_score"] == 0.95


def test_step3_adapter_path_accepted_in_signature_and_rejected_on_llamacpp():
    import inspect

    from lifeimage import li146_extractor as ext

    assert "step3_adapter_path" in inspect.signature(ext.SharedMLXEngine.__init__).parameters
    assert "step3_adapter_path" in inspect.signature(ext.run_extraction_batch).parameters
    with pytest.raises(ValueError, match="only on the mlx backend"):
        ext.run_extraction_batch(
            Path("in.jsonl"),
            Path("out.jsonl"),
            backend="llamacpp",
            step3_adapter_path=Path("s3_adapter"),
        )


def test_verify_step3_cross_slot_dedup_preserves_form_outcome():
    valid_ids = {"f.dental_studies", "c.health", "f.doctorate", "c.education"}
    act = {
        "verb": "completed",
        "span": "completed dental clinic training",
        "actor": "focus",
        "status": "occurred",
        "agency": "participant",
        "outcome_text": "completed dental clinic training",
        "confidence": 0.9,
    }
    raw = {
        "relations": {
            "form": ["f.dental_studies"],
            "content": ["f.dental_studies", "c.health"],
            "outcome": ["f.dental_studies", "f.doctorate"],
            "setting": ["f.dental_studies", "c.health", "f.doctorate", "c.education"],
        },
        "domain_weights": {d: 0.85 for d in valid_ids},
        "domain_confidences": {d: 0.9 for d in valid_ids},
        "outcome_strength": "strong",
        "no_leaf_fits": False,
    }
    res, stats = ext.verify_step3_selection(raw, act, valid_ids=valid_ids)
    assert res["relations"]["form"] == ["f.dental_studies"]
    assert res["relations"]["content"] == ["c.health"]
    assert res["relations"]["outcome"] == ["f.dental_studies", "f.doctorate"]
    assert res["relations"]["setting"] == ["c.education"]
    assert stats["domains_kept"] == 4


def test_verify_and_normalize_parse_drops_duplicate_acts():
    from lifeimage import li146_step1_parse as step1

    text = "He went through radiation therapy in 1990."
    raw = {
        "id": "p_dup",
        "life_stage": "adult",
        "acts": [
            {
                "verb": "went through",
                "span": "He went through radiation therapy in 1990.",
                "actor": "focus",
                "status": "occurred",
                "agency": "beneficiary",
            },
            {
                "verb": "Went Through",
                "span": "He went through radiation therapy in 1990.",
                "actor": "focus",
                "status": "occurred",
                "agency": "beneficiary",
            },
        ],
    }
    cleaned, stats = step1.verify_and_normalize_parse(raw, text, set())
    assert len(cleaned["acts"]) == 1
    assert stats["dropped_dup_acts"] == 1


def test_verify_step3_routes_region_domains_to_setting():
    valid_ids = {"f.mountaineering", "f.region_tibet"}
    act = {
        "verb": "climbed",
        "span": "climbed in Tibet",
        "actor": "focus",
        "status": "occurred",
        "agency": "participant",
        "outcome_text": "",
        "confidence": 0.9,
    }
    raw = {
        "relations": {"form": ["f.mountaineering"], "content": ["f.region_tibet"], "outcome": [], "setting": []},
        "domain_weights": {"f.mountaineering": 0.9, "f.region_tibet": 0.8},
        "domain_confidences": {"f.mountaineering": 0.9, "f.region_tibet": 0.85},
        "outcome_strength": None,
        "no_leaf_fits": False,
    }
    res, stats = ext.verify_step3_selection(raw, act, valid_ids=valid_ids)
    assert res["relations"]["form"] == ["f.mountaineering"]
    assert res["relations"]["content"] == []
    assert res["relations"]["setting"] == ["f.region_tibet"]
    assert stats["domains_kept"] == 2


def test_credential_attach_handles_degree_abbreviations():
    from lifeimage import li146_credential_attach as attach

    for text, expected in [
        ("She earned a BSc in Horticulture", "cred.isced.6_bachelors"),
        ("He holds a B.A. in Economics", "cred.isced.6_bachelors"),
        ("Completed an MSc in Ecology", "cred.isced.7_masters"),
        ("Received an AAS degree in Electrical Technology", "cred.isced.5_associate"),
    ]:
        assert attach.names_a_credential(text), text
        assert attach.record_named_in(text) == expected, text
    # Lowercase ordinary words must never trigger degree abbreviations
    assert attach.record_named_in("The ma and ba rhythm of the song was ms fast") is None


