"""LI.127 stage 6 of the final match: every event whose input changed since it was last matched is matched again, so the bank reflects the current statements, rarities and roles.

The set, by reason (an event can have several; it enters the stage once):
  s1_rewrite      the 36 events whose statement the S1 rewrite changed (`provenance.previous_statement`); their blind answers are the rerun's, on the new text
  stock_restated  the 24 events LI.130 restated as a per-person stock (r7.064 to r7.088 where a stock by field was fetched, and r5.043); the unsourced r7.061/062/063/065/067 and r6.010 stay out
  review_hold     r5.023 and r4.27, held by review on their rarity until restated
  s7_blind_rerun  the 65 round-7 events whose blind answers were rerun for a specific role
`stage_ids` is the deduplicated union in file order; `stale_blind` names the rewritten events that still hold a pre-rewrite blind answer, which the builder refuses on."""
from . import blind_rerun as br

STOCK_R7 = tuple(f"li119.r7.{n:03d}" for n in range(64, 89) if n not in (65, 67))
STOCK_RESTATED = STOCK_R7 + ("li119.r5.043",)
REVIEW_HOLD = ("li119.r5.023", "li119.r4.27")
REASONS = ("s1_rewrite", "stock_restated", "review_hold", "s7_blind_rerun")


def changed_set(events):
    """{reason: [ids]} (each reason's ids in file order); an id missing from `events` raises KeyError."""
    have = [e["id"] for e in events]
    known = set(have)
    out = {"s1_rewrite": br.s1_ids(events), "stock_restated": list(STOCK_RESTATED), "review_hold": list(REVIEW_HOLD), "s7_blind_rerun": br.rerun_ids()}
    for ids in out.values():
        for i in ids:
            if i not in known:
                raise KeyError(i)
    return {k: [i for i in have if i in set(v)] for k, v in out.items()}


def stage_ids(events):
    """The deduplicated union of the reasons' ids, in file order."""
    by = changed_set(events)
    want = {i for v in by.values() for i in v}
    return [e["id"] for e in events if e["id"] in want]


def overlaps(by_reason):
    """{id: [reasons]} of the ids that more than one reason names."""
    seen = {}
    for r, ids in by_reason.items():
        for i in ids:
            seen.setdefault(i, []).append(r)
    return {i: rs for i, rs in seen.items() if len(rs) > 1}
