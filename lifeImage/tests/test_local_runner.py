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


def test_normalize_dre_vocab_upstream_and_implied_domains():
    ctx = lr.ValidationContext.load_default(ROOT)
    coarse = load_cards(ROOT / "data/coarse/seed_v3.jsonl")
    tag = lr.short_model_tag(lr.DEFAULT_MODEL_ID)
    lines = dre.build_batch(
        [{"id": "disc.patristics", "label": "Patristics", "kind": "discipline_suffix_audit", "count": 2}],
        coarse,
        model=tag,
        prompt_version=4,
    )
    task = json.loads(lines[1])

    payload = _valid_dre_payload()
    payload["task_id"] = task["task_id"]
    payload["input_hash"] = task["input_hash"]
    payload["variant"] = task["variant"]
    payload["prompt_version"] = 4
    payload["model"] = tag
    # Simulate observed hallucinations: c.classics instead of f.classics, c.theology non-existent, c.archaeology instead of f.archaeology's parents
    arch_id = next((k for k in ctx.fine_to_coarse if "arch" in k), next(iter(ctx.fine_to_coarse)))
    c_arch_hallucination = f"c.{arch_id[2:]}"
    classics_id = next((fid for fid in ctx.fine_ids if fid == "f.classics"), next(iter(ctx.fine_ids)))
    c_classics_hallucination = f"c.{classics_id[2:]}"

    payload["upstream"] = {"c.cultural_identity": 0.6, c_arch_hallucination: 0.4}
    payload["upstream_confidences"] = {"c.cultural_identity": 0.9, c_arch_hallucination: 0.85}
    payload["typed_parents"] = [
        {"id": c_classics_hallucination, "rel": "via_content", "weight": 0.7, "confidence": 0.88},
        {"id": "c.invented_theology", "rel": "via_content", "weight": 0.5, "confidence": 0.82},
    ]
    payload["candidate_events"][0]["implied_domains"] = ["c.legal_system", "c.nonexistent_domain"]

    normed = lr._normalize_parsed_answer(payload, task, ctx)
    assert all(k in ctx.coarse_ids for k in normed["upstream"])
    assert abs(sum(normed["upstream"].values()) - 1.0) < 1e-5
    tp_ids = [tp["id"] for tp in normed["typed_parents"]]
    assert classics_id in tp_ids
    assert "c.invented_theology" not in tp_ids
    assert normed["candidate_events"][0]["implied_domains"] == ["c.legal_system"]

    validated = dre.validate_answer(normed, task, coarse_ids=ctx.coarse_ids, fine_ids=ctx.fine_ids)
    assert validated["verdict"] == "accept_new_fine"


def test_normalize_relevance_verdict_and_rarity_reason_digits():
    from lifeimage import event_rarity as er

    ctx = lr.ValidationContext(coarse_ids={"c.medical_care"}, fine_ids=set())
    rel_task = {"task_type": "candidate_event_relevance", "allowed_verdicts": ["judged"]}
    norm_rel = lr._normalize_parsed_answer({"verdict": None, "relevant": True}, rel_task, ctx)
    assert norm_rel["verdict"] == "judged"

    rar_task = {
        "task_id": "rar-test-v0",
        "task_type": "candidate_event_rarity",
        "input_hash": "h123",
        "variant": 0,
        "prompt_version": 2,
        "allowed_verdicts": ["approximated", "no_basis"],
        "input": {
            "event_id": "ev.1",
            "statement": "Test event statement.",
            "domains": ["c.medical_care"],
            "anchors": [{"id": "anc.1", "label": "Anchor one", "share": 0.1}],
        },
    }
    rar_ans = {
        "task_id": "rar-test-v0",
        "task_type": "candidate_event_rarity",
        "input_hash": "h123",
        "variant": 0,
        "prompt_version": 2,
        "verdict": "approximated",
        "reason": "About 2x as common\n(10% vs 5%)",
        "picks": [{
            "anchor": "anc.1",
            "relation": "sibling",
            "factor": 2.0,
            "low": 1.0,
            "high": 3.0,
            "reason": "Roughly 2x broader than anchor (15%)",
        }],
    }
    norm_rar = lr._normalize_parsed_answer(rar_ans, rar_task, ctx)
    assert "\n" not in norm_rar["reason"]
    assert not er.FOREIGN.search(norm_rar["reason"])
    assert not er.FOREIGN.search(norm_rar["picks"][0]["reason"])
    er.validate_answer(norm_rar, rar_task)


def test_run_batch_flat_retry_window_and_dre_neighbor_hint(tmp_path):
    coarse = load_cards(ROOT / "data/coarse/seed_v3.jsonl")
    tag = lr.short_model_tag(lr.DEFAULT_MODEL_ID)
    lines = dre.build_batch(
        [{"id": "disc.patristics", "label": "Patristics", "kind": "discipline_suffix_audit", "count": 2}],
        coarse,
        model=tag,
        prompt_version=4,
        fine_neighbors_by_cand={"disc.patristics": [{"id": "f.apologetics", "label": "Apologetics"}]},
    )
    batch_path = tmp_path / "dre_v4.jsonl"
    answers_path = tmp_path / "dre_v4.answers.jsonl"
    batch_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    task = json.loads(lines[1])
    bad = _valid_dre_payload()
    bad["task_id"] = task["task_id"]
    bad["input_hash"] = task["input_hash"]
    bad["prompt_version"] = 4
    bad["typed_parents"] = [{"id": "c.invented_only", "rel": "via_content", "weight": 0.5, "confidence": 0.8}]

    good = _valid_dre_payload()
    good["task_id"] = task["task_id"]
    good["input_hash"] = task["input_hash"]
    good["prompt_version"] = 4
    good["typed_parents"] = [{"id": "f.apologetics", "rel": "via_content", "weight": 0.6, "confidence": 0.85}]

    msg_lens: list[int] = []

    def responder(call_idx, messages, temp, seed):
        msg_lens.append(len(messages))
        if call_idx < 2:
            if call_idx == 1:
                assert "f.apologetics" in messages[-1]["content"]
                assert "NEVER invent c.* IDs" in messages[-1]["content"]
            return json.dumps(bad)
        return json.dumps(good)

    backend = MockBackend(responder)
    metrics = lr.run_batch(batch_path, answers_path, backend=backend, max_retries=3, model_tag=tag)
    assert metrics["failed"] == 0
    assert metrics["retried_valid"] == 1
    assert msg_lens == [2, 4, 4]


def test_supervisor_last_token_age_and_ui_html(tmp_path):
    class FakeWorkerHandler(BaseHTTPRequestHandler):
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
            _ = self.rfile.read(length)
            resp = {
                "choices": [{"message": {"role": "assistant", "content": "pong"}}],
                "usage": {"prompt_tokens": 12, "completion_tokens": 4},
            }
            body = json.dumps(resp).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

    worker_srv = HTTPServer(("127.0.0.1", 0), FakeWorkerHandler)
    w_port = worker_srv.server_address[1]
    threading.Thread(target=worker_srv.serve_forever, daemon=True).start()

    sup = sll.LocalLlmSupervisor(model_path=tmp_path, port=0, worker_port=w_port)
    sup._state = "running"
    sup._started_at = 1.0
    ctrl_srv = sll.make_control_server(sup)
    c_port = ctrl_srv.server_address[1]
    threading.Thread(target=ctrl_srv.serve_forever, daemon=True).start()
    try:
        import urllib.request

        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://127.0.0.1:{c_port}/", timeout=5) as resp_html:
            html_txt = resp_html.read().decode("utf-8")
        assert 'id="last-token-line"' in html_txt
        assert "Intl.RelativeTimeFormat" in html_txt

        with opener.open(f"http://127.0.0.1:{c_port}/api/state", timeout=5) as resp_st0:
            st0 = json.loads(resp_st0.read().decode("utf-8"))
        assert st0["last_token_at"] is None
        assert st0["last_token_age_s"] is None

        ask_res = sup.ask("ping")
        assert ask_res["content"] == "pong"

        with opener.open(f"http://127.0.0.1:{c_port}/api/state", timeout=5) as resp_st1:
            st1 = json.loads(resp_st1.read().decode("utf-8"))
        assert isinstance(st1["last_token_at"], (int, float)) and st1["last_token_at"] > 0
        assert isinstance(st1["last_token_age_s"], (int, float)) and 0.0 <= st1["last_token_age_s"] < 10.0

        with opener.open(f"http://127.0.0.1:{c_port}/api/glimpse", timeout=5) as resp_gl:
            gl = json.loads(resp_gl.read().decode("utf-8"))
        assert isinstance(gl["last_token_age_s"], (int, float)) and 0.0 <= gl["last_token_age_s"] < 10.0
    finally:
        ctrl_srv.shutdown()
        ctrl_srv.server_close()
        worker_srv.shutdown()
        worker_srv.server_close()


def test_normalize_dre_role_capitalization_and_focus_sync():
    ctx = lr.ValidationContext.load_default(ROOT)
    coarse = load_cards(ROOT / "data/coarse/seed_v3.jsonl")
    tag = lr.short_model_tag(lr.DEFAULT_MODEL_ID)
    lines = dre.build_batch(
        [{"id": "disc.mechanics", "label": "Classical mechanics", "kind": "discipline_suffix_audit", "count": 2}],
        coarse,
        model=tag,
        prompt_version=4,
    )
    task = json.loads(lines[1])

    payload = _valid_dre_payload()
    payload["task_id"] = task["task_id"]
    payload["input_hash"] = task["input_hash"]
    payload["variant"] = task["variant"]
    payload["prompt_version"] = 4
    payload["model"] = tag
    payload["candidate_events"][0]["focus"] = "Mechanical engineer"
    payload["candidate_events"][0]["statement"] = "A Mechanical engineer models the kinematic chain of a robotic arm."
    payload["candidate_events"][1]["focus"] = "Music listener"
    payload["candidate_events"][1]["statement"] = "The music listener queued three baroque symphonies on her headphones."

    normed = lr._normalize_parsed_answer(payload, task, ctx)
    assert normed["candidate_events"][0]["statement"] == "A mechanical engineer models the kinematic chain of a robotic arm."
    assert normed["candidate_events"][0]["focus"] == "mechanical engineer"
    assert normed["candidate_events"][1]["focus"] == "music listener"

    validated = dre.validate_answer(normed, task, coarse_ids=ctx.coarse_ids, fine_ids=ctx.fine_ids)
    assert validated["verdict"] == "accept_new_fine"


def test_a_an_article_hygiene_partial_resume_and_trimmed_kv_cache(tmp_path):
    from lifeimage import event_statement_lint as esl

    s_fixed, f_fixed = lr._normalize_role_opening_and_focus(
        "A Aerodynamicist tested the wing inside a transonic wind tunnel.",
        "Aerodynamicist",
    )
    assert s_fixed == "An aerodynamicist tested the wing inside a transonic wind tunnel."
    assert f_fixed == "aerodynamicist"
    assert esl.lint_statement(s_fixed, f_fixed) == []

    cmd = sll.build_server_cmd("/tmp/fake-model", port=9090)
    assert cmd[cmd.index("--prompt-cache-size") + 1] == "4"
    assert cmd[cmd.index("--prompt-cache-bytes") + 1] == "536870912"

    # Partial answers recovery when answers.jsonl doesn't exist yet
    specs = sf.load_specs()
    tag = lr.short_model_tag(lr.DEFAULT_MODEL_ID)
    head = sf.draft_header(model=tag)
    t1 = sf.draft_task(specs[0])
    batch_path = tmp_path / "sf_partial.jsonl"
    answers_path = tmp_path / "sf_partial.answers.jsonl"
    partial_path = answers_path.with_suffix(".partial.jsonl")
    batch_path.write_text(json.dumps(head) + "\n" + json.dumps(t1) + "\n", encoding="utf-8")

    partial_ans = {
        "task_id": t1["task_id"],
        "task_type": t1["task_type"],
        "input_hash": t1["input_hash"],
        "variant": t1["variant"],
        "prompt_version": t1["prompt_version"],
        "model": tag,
        "verdict": "written",
        "reason": "describes enrolling a toddler in early language play",
        "statement": "Marco dropped his two-year-old daughter Lucia off at the neighbourhood nursery morning playgroup before catching the bus.",
        "focus": "Marco",
    }
    partial_path.write_text(json.dumps(partial_ans) + "\n", encoding="utf-8")

    backend = MockBackend(lambda *a: pytest.fail("should resume completed task from .partial.jsonl without calling backend"))
    m = lr.run_batch(batch_path, answers_path, backend=backend, resume=True, model_tag=tag)
    assert m["tasks_resumed"] == 1
    assert m["tasks_newly_completed"] == 0
    assert m["tasks_completed"] == 1
    assert answers_path.exists()


def test_validation_context_excludes_sector_ids():
    ctx = lr.ValidationContext.load_default(ROOT)
    assert ctx.coarse_ids
    assert all(cid.startswith("c.") for cid in ctx.coarse_ids)
    assert not any(cid.startswith("s.") for cid in ctx.coarse_ids)
    for ups in ctx.fine_to_coarse.values():
        assert all(pid.startswith("c.") for pid in ups)


def test_multiword_role_opening_lowercased():
    s_fixed, f_fixed = lr._normalize_role_opening_and_focus(
        "A Systems Biologist developed predictive algorithms for protein interaction networks.",
        "Systems Biologist",
    )
    assert s_fixed == "A systems biologist developed predictive algorithms for protein interaction networks."
    assert f_fixed == "systems biologist"
