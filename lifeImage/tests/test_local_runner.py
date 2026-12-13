"""Offline unit tests for `tools/local_runner.py` (no model weights required)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from http.server import BaseHTTPRequestHandler, HTTPServer
import threading
import xml.etree.ElementTree as ET

from tools import local_runner as lr
from tools import serve_local_llm as sll
from lifeimage import domain_refine_events as dre
from lifeimage import source_first as sf
from lifeimage.render.basemap import load_cards


class MockBackend:
    """Deterministic scriptable test double implementing `GenerationBackend`."""

    def __init__(self, responder):
        self.responder = responder
        self.calls: list[dict] = []
        self.load_seconds = 0.01

    def generate_json(self, messages, *, temp, max_tokens, seed):
        self.calls.append({"messages": messages, "temp": temp, "max_tokens": max_tokens, "seed": seed})
        raw = self.responder(len(self.calls) - 1, messages, temp, seed)
        return raw, max(1, len(raw.split()))

    def peak_gb(self):
        return 0.42


def _valid_dre_payload():
    return {
        "verdict": "accept_new_fine",
        "verdict_confidence": 0.87,
        "name": "Clinical trial auditing",
        "name_confidence": 0.89,
        "alias_target": None,
        "aliases": [{"text": "clinical protocol audit", "confidence": 0.84}],
        "upstream": {"c.medical_care": 0.6, "c.science_research_work": 0.4},
        "upstream_confidences": {"c.medical_care": 0.86, "c.science_research_work": 0.82},
        "typed_parents": [{"id": "c.legal_system", "rel": "via_content", "weight": 0.5, "confidence": 0.78}],
        "reason": "Narrow medical research quality audit workflow.",
        "candidate_events": [
            {
                "relation_type": "form",
                "agency": "producer",
                "focus": "Nadia",
                "statement": "Nadia completed a clinical trial compliance audit at the hospital.",
                "cadence_hint": "month",
                "track": "high_value",
                "suggested_source_hint": "national clinical trials oversight registry",
                "confidences": {
                    "relation_type": 0.9,
                    "agency": 0.91,
                    "cadence": 0.83,
                    "track": 0.88,
                    "naturalness": 0.92,
                },
            },
            {
                "relation_type": "competence",
                "agency": "participant",
                "focus": "Tariq",
                "statement": "Tariq passed a good clinical practice audit training workshop.",
                "cadence_hint": "year",
                "track": "high_value",
                "suggested_source_hint": "medical research training accreditation records",
                "confidences": {
                    "relation_type": 0.86,
                    "agency": 0.85,
                    "cadence": 0.81,
                    "track": 0.84,
                    "naturalness": 0.9,
                },
            },
            {
                "relation_type": "outcome",
                "agency": "producer",
                "focus": "Elena",
                "statement": "Elena issued a corrective action report after inspecting site trial logs.",
                "cadence_hint": "month",
                "track": "high_value",
                "suggested_source_hint": "institutional review board compliance reports",
                "confidences": {
                    "relation_type": 0.88,
                    "agency": 0.89,
                    "cadence": 0.8,
                    "track": 0.85,
                    "naturalness": 0.91,
                },
            },
        ],
    }


def test_short_model_tag_and_extract_json(tmp_path):
    assert lr.DEFAULT_MODEL_ID == "mlx-community/Qwen3.6-35B-A3B-4bit"
    assert lr.short_model_tag(lr.DEFAULT_MODEL_ID) == "local-mlx:qwen3.6-35b-a3b-4bit"
    assert lr.short_model_tag("local-mlx:custom") == "local-mlx:custom"
    parsed = lr.extract_json_object('<think>reasoning {ignored: true}</think>\n```json\n{"a": 1, "b": {"c": "}"}}\n```\n')
    assert parsed == {"a": 1, "b": {"c": "}"}}

    empty_dir = tmp_path / "empty_model"
    empty_dir.mkdir()
    assert lr.model_cached_locally(str(empty_dir)) is False
    assert lr.local_snapshot_path(str(empty_dir)) is None
    (empty_dir / "config.json").write_text("{}", encoding="utf-8")
    (empty_dir / "model.safetensors").write_bytes(b"")
    assert lr.model_cached_locally(str(empty_dir)) is True
    assert lr.local_snapshot_path(str(empty_dir)) == empty_dir


def test_openai_compat_backend_and_serve_cli(tmp_path):
    received: list[dict] = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_GET(self):
            if self.path == "/v1/models":
                body = json.dumps({"object": "list", "data": [{"id": "qwen3.6"}]}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(body)

        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            req = json.loads(self.rfile.read(length).decode("utf-8"))
            received.append(req)
            content = json.dumps({
                "verdict": "written",
                "reason": "describes enrolling a toddler in early language play",
                "statement": "Marco dropped his two-year-old daughter Lucia off at the neighbourhood nursery morning playgroup before catching the bus.",
                "focus": "Marco",
            })
            resp = {
                "choices": [{"message": {"role": "assistant", "content": f"<think>brief</think>\n{content}"}}],
                "usage": {"completion_tokens": 27},
            }
            body = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

    srv = HTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        base = f"http://127.0.0.1:{port}/v1"
        st = sll.server_status(base)
        assert st["data"][0]["id"] == "qwen3.6"

        specs = sf.load_specs()
        tag = lr.short_model_tag(lr.DEFAULT_MODEL_ID)
        head = sf.draft_header(model=tag)
        t = sf.draft_task(specs[0])
        batch_path = tmp_path / "srv.jsonl"
        answers_path = tmp_path / "srv.answers.jsonl"
        batch_path.write_text(json.dumps(head) + "\n" + json.dumps(t) + "\n", encoding="utf-8")

        backend = lr.OpenAiCompatBackend(base, model_id=lr.DEFAULT_MODEL_ID)
        metrics = lr.run_batch(batch_path, answers_path, backend=backend, model_tag=tag)
        assert metrics["failed"] == 0
        assert metrics["output_tokens"] == 27
        assert received[0]["chat_template_kwargs"] == {"enable_thinking": False}

        asked = sll.ask_once("ping", api_base=base, model_id=lr.DEFAULT_MODEL_ID, as_json=True)
        assert json.loads(asked)["verdict"] == "written"
    finally:
        srv.shutdown()
        srv.server_close()

    cmd = sll.build_server_cmd("/tmp/fake-model", port=9090)
    assert "--prompt-cache-bytes" in cmd and "9090" in cmd
    xml = sll.launchd_plist_xml("/tmp/fake-model", port=9090)
    root_el = ET.fromstring(xml)
    assert root_el.tag == "plist"


def test_run_batch_retry_then_succeed_and_resume(tmp_path):
    coarse = load_cards(ROOT / "data/coarse/seed_v3.jsonl")
    tag = lr.short_model_tag("mlx-community/Qwen2.5-14B-Instruct-4bit")
    lines = dre.build_batch(
        [{"id": "cand.trial_audit", "label": "Clinical trial auditing", "kind": "li76_leaf_candidate", "count": 2}],
        coarse,
        model=tag,
        prompt_version=3,
    )
    batch_path = tmp_path / "batch.jsonl"
    answers_path = tmp_path / "answers.jsonl"
    batch_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    bad_payload = _valid_dre_payload()
    bad_payload["verdict_confidence"] = 1.0  # violates strict (0, 1)

    good_payload = _valid_dre_payload()

    def responder(call_idx, messages, temp, seed):
        if call_idx == 0:
            return json.dumps(bad_payload)
        assert "Validation error" in messages[-1]["content"] or "failed validation" in messages[-1]["content"]
        return json.dumps(good_payload)

    backend = MockBackend(responder)
    metrics = lr.run_batch(batch_path, answers_path, backend=backend, max_retries=2, model_tag=tag)
    assert metrics["failed"] == 0
    assert metrics["first_pass_valid"] == 0
    assert metrics["retried_valid"] == 1
    assert metrics["tasks_completed"] == 1
    saved = [json.loads(l) for l in answers_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(saved) == 1
    assert saved[0]["model"] == tag
    assert (tmp_path / "answers.jsonl.metrics.json").exists()

    # Running again with resume=True skips already valid answers (0 LLM calls)
    backend2 = MockBackend(lambda *a: pytest.fail("should not invoke backend on resumed completed task"))
    metrics2 = lr.run_batch(batch_path, answers_path, backend=backend2, resume=True, model_tag=tag)
    assert metrics2["tasks_resumed"] == 1
    assert metrics2["tasks_newly_completed"] == 0


def test_source_statement_runner(tmp_path):
    specs = sf.load_specs()
    tag = lr.short_model_tag("mlx-community/Qwen2.5-14B-Instruct-4bit")
    head = sf.draft_header(model=tag)
    t = sf.draft_task(specs[0])
    batch_path = tmp_path / "sf.jsonl"
    answers_path = tmp_path / "sf.answers.jsonl"
    batch_path.write_text(json.dumps(head) + "\n" + json.dumps(t) + "\n", encoding="utf-8")

    def responder(call_idx, messages, temp, seed):
        assert temp == 0.0
        return json.dumps({
            "verdict": "written",
            "reason": "describes enrolling a toddler in early language play",
            "statement": "Marco dropped his two-year-old daughter Lucia off at the neighbourhood nursery morning playgroup before catching the bus.",
            "focus": "Marco",
        })

    backend = MockBackend(responder)
    m = lr.run_batch(batch_path, answers_path, backend=backend, model_tag=tag)
    assert m["failed"] == 0
    assert m["first_pass_valid"] == 1
