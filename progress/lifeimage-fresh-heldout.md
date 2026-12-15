Status: DONE 2026-11-28 (fresh batches built, not run; no LLM batch run)

## Goal and acceptance
LI.75 fresh held-out items in `label_match.HELD_OUT_FRESH` (`fresh.f01`-`f03`, verbatim, per facet in the author's order, basketball setting None, competence basis on the two
basketball labels); blind.v5 fresh batches (2 variants, unchanged v5 prompt); `label_match --blind-version 5` and `report_v5` include fresh items when answers exist, judged
apart from cal.s08/cal.s04; basis agreement and short_reason counts reported as measured lines; record in `data/gold/blind_v5_predictions.md`.
Acceptance: fresh set matches LI.75; no fresh text/label in any prompt; `cd lifeImage && python3 -m pytest -q` green.

## Decisions
- Fresh items are a pilot set of their own (`fresh`), not part of `controls`: the controls batch the runners are answering stays untouched (40 tasks).
- `competence_basis` ({label: basis}) lives in the fresh entry but is not a facet: `held_out` leaves it out; `two_pass.fresh_basis_agreement` reads it, mapping each judged run
  label to its event's mode and comparing `competence_basis(mode, None)` and `(mode, "attested")` with the author's basis. Measured, no threshold.
- `fresh_short_reason`: events and facets needing `short_reason` on fresh items. Validator unchanged.
- CLI: `label_match`/`report_v5` add fresh pairs only if their answers exist; authors for fresh items without answers are dropped from the label_match build.
- Prompt-leak test checks statements and multi-word labels (single generic words such as "education" occur in prompts by chance).

## Done
Data, report keys, CLI, tests (`tests/test_blind_v5.py`, 74), predictions-file section, built `data/batches/blind.v5.fresh.var{0,1}.part0.jsonl` (3 tasks each, gitignored).

## Next
Run the fresh batches (not here), then `python3 tools/build_two_pass.py label_match --blind-version 5`, run them, `python3 tools/build_two_pass.py report_v5`.

## Files touched
progress/lifeimage-fresh-heldout.md; lifeImage/{lifeimage/{label_match,two_pass}.py,tools/build_two_pass.py,tests/test_blind_v5.py,data/gold/blind_v5_predictions.md}

## Resume
cd /home/user/Benefuture/lifeImage && python3 tools/build_two_pass.py pilot --blind-version 5 --sets fresh && python3 -m pytest -q
