"""Statement writer (LI.92, LI.96-97). Acceptance: compose is deterministic, picks fillers from the type's placeholders and a persona within the
type's ages; the prompt example is a valid answer; the batch hides the agency (truth kept apart). Counterexamples: a statement that copies the type
name, is too long, or names a domain id is rejected."""
import json
import re
from pathlib import Path

import pytest

from lifeimage import writer as wr
from lifeimage.validate import ValidationError

ROOT = Path(__file__).resolve().parent.parent
ET = {"name": "repairing a bicycle puncture", "summary": "s", "roles": [{"role": "repairer", "agency": "producer", "who": "w"}, {"role": "owner", "agency": "beneficiary", "who": "w"}],
      "placeholders": [{"slot": "method", "filler_class": "m", "examples": ["patch", "new tube"]}], "age_range": [10, 80], "regions": "global", "setting_hint": "home"}


def test_compose_is_deterministic_and_within_the_type():
    a, ag = wr.compose(ET, "owner", 1)
    assert (a, ag) == wr.compose(ET, "owner", 1) and ag == "beneficiary"
    assert a["fillers"]["method"] in ("patch", "new tube") and 10 <= a["persona"]["age"] <= 80 and a["voice"] in wr.VOICES
    assert a["persona"]["region"] in wr.REGIONS and a["perspective"] == "owner"


def test_batch_keeps_truth_apart():
    lines, truth = wr.build_batch([wr.compose(ET, "owner", 1)], "t")
    assert len(lines) == 2 and truth == {"st.t.0000": "beneficiary"} and lines[1]["allowed_verdicts"] == ["written"]


def test_prompt_example_is_valid_and_bad_statements_are_rejected():
    p = (ROOT / "prompts" / "statement.v1.md").read_text(encoding="utf-8")
    ex = json.loads(re.findall(r"```json\n(.*?)\n```", p, re.S)[0])
    task = {"input": {"event": {"name": ET["name"]}}}
    wr.validate_statement_answer(ex, task)
    for bad, m in ((dict(ex, statement="I was repairing a bicycle puncture."), "word for word"), (dict(ex, statement="w " * 61), "at most"),
                   (dict(ex, statement="It was f.cycling all day."), "domain id"), (dict(ex, statement="a\nb"), "one non-empty line")):
        with pytest.raises(ValidationError, match=m):
            wr.validate_statement_answer(bad, task)
