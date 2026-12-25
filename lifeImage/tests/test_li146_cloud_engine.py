"""LI.146 cloud engine: the extractor runs on any Linux CPU through llama.cpp with the same prompts, schemas and greedy decoding."""
import json

import pytest

from lifeimage import li146_cloud_engine as cloud
from lifeimage import li146_extractor as ext
from lifeimage import li146_step1_parse as step1


class FakeLlama:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def create_completion(self, **kw):
        self.calls.append(kw)
        return {"choices": [{"text": self.replies.pop(0)}]}


def engine(replies, grammars):
    fake = FakeLlama(replies)
    eng = cloud.LlamaCppEngine(llama_factory=lambda *a: fake, grammar_factory=lambda s: grammars.append(s) or f"G{len(grammars)}")
    return eng, fake


def test_prompt_is_qwen3_with_thinking_off():
    assert cloud.qwen3_prompt("S", "U") == (
        "<|im_start|>system\nS<|im_end|>\n<|im_start|>user\nU<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    )


def test_step1_is_greedy_grammar_constrained_json_with_the_step1_prompt():
    grammars = []
    eng, fake = engine(['{"life_stage": "adult", "overall_confidence": 0.9, "acts": []}'] * 2, grammars)
    schema = step1.build_step1_schema()
    assert eng.step1_backend("Focus person: X", schema)["life_stage"] == "adult"
    eng.step1_backend("Focus person: Y", schema)
    call = fake.calls[0]
    assert call["temperature"] == 0.0 and call["top_k"] == 1 and "<|im_end|>" in call["stop"]
    assert call["prompt"].startswith("<|im_start|>system\n" + step1.STEP1_SYSTEM_PROMPT)
    assert json.loads(grammars[0]) == schema and len(grammars) == 1  # one grammar per schema, reused


def test_step3_returns_text_and_constrains_only_when_given_a_schema():
    grammars = []
    eng, fake = engine(['{"form": [0]}', "free text"], grammars)
    assert eng.step3_backend("sys", "user", 220, schema=ext.build_step3_index_schema(25)) == '{"form": [0]}'
    assert eng.step3_backend("sys", "user", 220) == "free text"
    assert fake.calls[0]["grammar"] is not None and fake.calls[1]["grammar"] is None


def test_auto_backend_is_llamacpp_without_mlx(monkeypatch):
    monkeypatch.setattr(cloud, "mlx_available", lambda: False)
    assert cloud.resolve_backend("auto") == "llamacpp"
    with pytest.raises(ValueError):
        cloud.resolve_backend("cuda")


def test_batch_runs_on_the_cloud_backend(tmp_path):
    inp = tmp_path / "in.jsonl"
    inp.write_text(json.dumps({"id": "p1", "focus": "Ann Lee", "text": "Ann Lee earned a PhD in English."}) + "\n")
    graph = tmp_path / "g.json"
    graph.write_text(json.dumps({"nodes": [{"id": "f.english", "label": "English literature", "level": "fine", "description": "Studying literature in English."}], "edges": []}))
    s1 = {"life_stage": "adult", "overall_confidence": 0.9, "acts": [{"verb": "earned", "span": "earned a PhD in English", "actor": "focus",
          "status": "occurred", "agency": "beneficiary", "outcome_text": "a PhD in English", "outcome_strength": "strong", "life_stage": "adult", "confidence": 0.9}]}
    s3 = {"form": [], "content": [0], "outcome": [], "setting": [], "weight": 0.9, "confidence": 0.9, "outcome_strength": "strong", "no_leaf_fits": False}

    class Shortlister:
        def shortlist(self, span, verb="", top_k=25):
            return [{"id": "f.english", "label": "English literature", "level": "fine", "description": "", "parents": [], "score": 0.9}]

    eng, _ = engine([json.dumps(s1), json.dumps(s3)], [])
    out = tmp_path / "out.jsonl"
    summary = ext.run_extraction_batch(inp, out, graph_path=graph, id_map_path=None, backend="llamacpp",
                                       engine_factory=lambda: eng, shortlister_factory=lambda g: Shortlister())
    rec = json.loads(out.read_text())
    assert summary["backend"] == "llamacpp" and summary["paragraphs"] == 1
    act = rec["acts"][0]
    assert act["relations"]["content"] == ["f.english"] and act["credential"]["record"] == "cred.isced.8_doctorate"


def test_mlx_adapters_are_refused_on_the_cloud_backend(tmp_path):
    with pytest.raises(ValueError):
        ext.run_extraction_batch(tmp_path / "x.jsonl", tmp_path / "o.jsonl", backend="llamacpp", adapter_path="a")


def test_score_attaches_credentials_to_old_references_so_today_s_output_is_not_penalised():
    from tools import li146_cloud_score as cs
    graph = {"nodes": [{"id": "f.english", "label": "English literature"}, {"id": "f.doctorate", "label": "Doctorate"}], "edges": []}
    base = {"verb": "earned", "span": "earned a PhD in English", "actor": "focus", "status": "occurred", "agency": "beneficiary"}
    ref = [{"id": "p1", "acts": [dict(base, relations={"content": ["f.english"], "outcome": ["f.doctorate"]})]}]
    pred = [{"id": "p1", "acts": [dict(base, relations={"content": ["f.english"], "outcome": []},
                                       credential={"record": "cred.isced.8_doctorate"})]}]
    s = cs.score(pred, {"dev": ref}, graph, None)["dev"]
    assert s["paragraphs"] == 1 and s["act_f1"] == 1.0 and s["leaf_exact"] == 1.0
    assert "| dev | 1 |" in cs.markdown({"dev": s})


def test_grammar_keeps_the_schema_s_key_order():
    grammars = []
    eng, _ = engine(['{"life_stage": "adult", "overall_confidence": 0.9, "acts": []}'], grammars)
    eng.step1_backend("p", step1.build_step1_schema())
    assert list(json.loads(grammars[0])["properties"]) == ["life_stage", "overall_confidence", "acts"]
    item = json.loads(grammars[0])["properties"]["acts"]["items"]["properties"]
    assert list(item)[:2] == ["span", "verb"]  # span first, or constrained decoding clips spans


def test_cut_off_output_is_retried_with_a_larger_budget_then_degrades_without_stopping_the_batch(tmp_path):
    class CutOff(FakeLlama):
        def create_completion(self, **kw):
            self.calls.append(kw)
            return {"choices": [{"text": '{"life_stage": "adult", "acts": [{"verb": "x"', "finish_reason": "length"}]}

    fake = CutOff([])
    eng = cloud.LlamaCppEngine(llama_factory=lambda *a: fake, grammar_factory=lambda s: "G")
    inp = tmp_path / "in.jsonl"
    inp.write_text(json.dumps({"id": "p1", "focus": "A", "text": "A did x."}) + "\n")
    graph = tmp_path / "g.json"
    graph.write_text(json.dumps({"nodes": [{"id": "f.a", "label": "A"}], "edges": []}))
    summary = ext.run_extraction_batch(inp, tmp_path / "o.jsonl", graph_path=graph, id_map_path=None, backend="llamacpp",
                                       engine_factory=lambda: eng, shortlister_factory=lambda g: None)
    assert [c["max_tokens"] for c in fake.calls] == [1200, 2400]
    assert summary["degraded"] == 1 and json.loads((tmp_path / "o.jsonl").read_text())["degraded"]["substitute"] == "no acts"
