"""BASELINE STUB (red run only): the naive behaviour the tests must reject. Replaced by the real final matcher."""


def blind_event(event):
    return dict(event)


class Builder:
    def __init__(self, cards=None, ex=None):
        from .render.basemap import load_all_cards
        self.cards = cards or load_all_cards()

    def shortlist(self, source, blind=None, variant=0):
        intended = [d["id"] for d in source.get("intended_domains", [])]
        rest = [c["id"] for c in self.cards if c["id"] not in intended]
        return [{"id": i, "label": i, "level": "coarse"} for i in intended + rest]  # every domain, intended first, marked by position

    def task(self, source, blind=None, variant=0):
        return {"input": {"shortlist": self.shortlist(source), "notes": source["notes"], "roles": [], "intended": source.get("intended_domains")}}


def source_from_event(e):
    return dict(e, kind="event")


def source_from_entry(e):
    return {"id": e["task_id"], "kind": "entry", "entry": e, "notes": {}, "statement": e["summary"]}


def validate_final_match_answer(answer, task):
    return answer


class Result:
    def __init__(self):
        self.admitted, self.candidates, self.proposals, self.degraded = [], [], [], []


def ingest(sources, mains, checks=None, floor=None):
    return Result()  # nothing is matched: the bank stays as it is


def proposal_rows(event_id, variant, answer):
    return [dict(n, event=event_id, variant=variant) for n in answer.get("new_domains", [])]


import json  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STAGE_DIR = ROOT / "data" / "batches" / "li122"


def load_events(path=None):
    return [json.loads(l) for l in (ROOT / "data/library/li119/events_r1_r3_2026-12-08.jsonl").read_text().splitlines()]


def load_blind(*a):
    return {e["id"]: {} for e in load_events()}


def batch_lines(tasks):
    return [json.dumps({"kind": "header", "task_type": "final_match", "model": "m", "prompt_version": 1, "prefix": ""})] + [json.dumps(t) for t in tasks]


def validate_record(r):
    return r


def agreement(a, b):
    return {"top_coarse_equal": True}


def append_proposals(path, rows, cards):
    Path(path).write_text("".join(json.dumps(dict(r, kind="proposal")) + "\n" for r in rows))


def report(*a, **k):
    return {}


def promote(rows, cards):
    return [{"label": r["label"], "parent_id": r["parent_id"]} for r in rows]  # promotes any proposal at once
