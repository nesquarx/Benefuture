"""Unit tests for the closed-loop LI.146 domain & bank refinement orchestrator."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import li146_refinement_loop as rl


def test_collect_recurring_proposals(tmp_path):
    b1 = tmp_path / "b1.jsonl"
    b2 = tmp_path / "b2.jsonl"
    b1.write_text(
        json.dumps({"id": "p1", "new_domains": [{"name": "Honours and awards", "description": "Awards", "span": "won prize"}]}) + "\n"
        + json.dumps({"id": "p2", "new_domains": [{"name": "Singleton domain", "description": "One off", "span": "x"}]}) + "\n",
        encoding="utf-8",
    )
    b2.write_text(
        json.dumps({"id": "p3", "new_domains": [{"name": "honours and awards", "description": "Public honours", "span": "named after"}]}) + "\n",
        encoding="utf-8",
    )
    rec, single = rl.collect_recurring_proposals([b1, b2], min_texts=2)
    assert len(rec) == 1
    assert rec[0]["name"] == "honours and awards"
    assert rec[0]["count"] == 2
    assert rec[0]["paragraphs"] == ["p1", "p3"]
    assert len(single) == 1
    assert single[0]["name"] == "singleton domain"


def test_partition_review_queue(tmp_path):
    b = tmp_path / "b.jsonl"
    b.write_text(
        json.dumps({"id": "p1", "review_status": "neon_verified", "acts": []}) + "\n"
        + json.dumps({"id": "p2", "review_status": "opus_verified", "acts": []}) + "\n"
        + json.dumps({"id": "p3", "review_status": "auto_high_conf", "acts": []}) + "\n"
        + json.dumps({"id": "p4", "review_status": "needs_review", "acts": []}) + "\n",
        encoding="utf-8",
    )
    verified, review = rl.partition_review_queue([b])
    assert [r["id"] for r in verified] == ["p1", "p2", "p3"]
    assert [r["id"] for r in review] == ["p4"]
