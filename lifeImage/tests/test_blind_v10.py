"""`blind.v10` (LI.99, after the LI.98 second reader): any made thing is production and reach is impact; people acted on (examined, weighed,
presented with a gift, a change in their own body) are subjects; taking part is not the fallback. Baseline: v9 defines the producer as making
for others, so the w02 second reader's self-directed makers and people acted on were read as participants (14 of 14 v9 misses)."""
import json
import re
from pathlib import Path

import lifeimage.two_pass as tp
from lifeimage.validate import validate_blind_answer
from test_blind_v9 import _blocks, _prompt

ROOT = Path(__file__).resolve().parent.parent


def test_baseline_v9_defines_producer_as_making_for_others():
    assert "brings about something for others or for the world" in re.sub(r"\s+", " ", _prompt(9))


def test_latest_is_10_and_examples_still_validate():
    assert tp.LATEST_BLIND_VERSION == 10
    blocks = _blocks(10)
    assert len(blocks) == len(_blocks(9))
    for b in blocks:
        validate_blind_answer({"verdict": "blind", "reason": "r", **b}, version=10)


def test_prompt_v10_carries_li99_and_subject_cues():
    p = re.sub(r"\s+", " ", _prompt(10))
    assert "brings about something for others or for the world" not in p
    for needle in ("Anything made counts, whether for others or only for oneself", "Who the thing reaches is its impact",
                   "weighed, vaccinated", "a voice breaking", "Taking part is not the fallback", "as far as it reaches"):
        assert needle in p, needle
