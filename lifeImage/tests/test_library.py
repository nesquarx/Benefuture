"""Event-type library (LI.96-97). Acceptance: the prompt's worked example is a valid type; a stage batch builds with one task per anchor; ingest appends
drafted types. Counterexamples: a type naming a domain id, a role without agency, an unknown life stage, a share above 1 are rejected (LI.92: types never
carry domains)."""
import copy
import json
import re
import sys
from pathlib import Path

import pytest

from lifeimage import library as lb
from lifeimage.validate import ValidationError, validate_answers

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))


def _example(v=lb.VERSION):
    p = (ROOT / "prompts" / f"event_type.v{v}.md").read_text(encoding="utf-8")
    return json.loads(re.findall(r"```json\n(.*?)\n```", p, re.S)[0])


def test_prompt_example_is_a_valid_type():
    lb.validate_event_type(_example()["event_type"])
    lb.validate_event_type(_example(1)["event_type"], version=1)  # v1 stays reproducible


def test_v2_needs_span_and_teaches_process_and_direction():
    e = copy.deepcopy(_example()["event_type"])
    e.pop("span")
    with pytest.raises(ValidationError, match="keys"):
        lb.validate_event_type(e)
    e["span"] = {"value": 2, "unit": "month"}
    lb.validate_event_type(e)
    e["span"] = {"value": 2, "unit": "decade"}
    with pytest.raises(ValidationError, match="span"):
        lb.validate_event_type(e)
    p = re.sub(r"\s+", " ", (ROOT / "prompts" / "event_type.v2.md").read_text(encoding="utf-8"))
    assert "crawling comes before walking" in p and "A lesson lasts an hour" in p and "a few percent" in p


@pytest.mark.parametrize("mutate,match", [
    (lambda e: e.__setitem__("setting_hint", "under f.cycling_repair"), "domain id"),
    (lambda e: e["roles"][0].pop("agency"), "agency"),
    (lambda e: e.__setitem__("life_stages", ["toddlerhood"]), "life_stages"),
    (lambda e: e["prevalence"].__setitem__("share_engaged", 1.4), "prevalence"),
    (lambda e: e.__setitem__("domains", ["cycling"]), "keys"),
    (lambda e: e["placeholders"][0].__setitem__("examples", ["one"]), "2 to 8"),
])
def test_bad_types_are_rejected(mutate, match):
    e = copy.deepcopy(_example()["event_type"])
    mutate(e)
    with pytest.raises(ValidationError, match=match):
        lb.validate_event_type(e)


def test_stage_batch_and_ingest(tmp_path):
    import library as tool
    lines = lb.build_batch(tool.anchors("s01"), "s01", version=1)
    assert len(lines) == 11 and lines[0]["task_type"] == "event_type" and all(t["allowed_verdicts"] == ["drafted", "skip"] for t in lines[1:])
    b = lb.write_batch(lines, tmp_path / "b.jsonl")
    ans = []
    for t in lines[1:]:
        base = {k: t[k] for k in ("task_id", "task_type", "input_hash", "variant", "prompt_version")} | {"model": lines[0]["model"], "reason": "r"}
        ans.append(base | ({"verdict": "skip"} if t["task_id"].endswith("0009") else {"verdict": "drafted", "event_type": _example(1)["event_type"]}))
    a = tmp_path / "a.jsonl"
    a.write_text("".join(json.dumps(x) + "\n" for x in ans))
    assert validate_answers(b.read_text().splitlines(), a.read_text().splitlines()) == []
    added, skipped, errors = lb.ingest(b, a, tmp_path / "lib.jsonl")
    assert (added, skipped, errors) == (9, 1, [])
    assert lb.ingest(b, a, tmp_path / "lib.jsonl")[0] == 0  # idempotent
    bad = dict(ans[0]); bad.pop("event_type")
    a.write_text("".join(json.dumps(x) + "\n" for x in [bad] + ans[1:]))
    assert any("drafted answer" in e for e in validate_answers(b.read_text().splitlines(), a.read_text().splitlines()))


def test_stage_s02_has_100_anchors_weighted_to_childhood_and_no_held_out_words():
    import library as tool
    an = tool.s02()
    assert len(an) == 100 and len({a[2] for a in an}) == 100
    kids = [a for a in an if a[0].split(",")[0] in ("infancy", "early childhood", "middle childhood", "adolescence")]
    assert len(kids) >= 50
    low = " ".join(a[2].lower() for a in an)
    for w in ("vote", "voting", "ballot", "commut", "polling", "maize"):
        assert w not in low, w
