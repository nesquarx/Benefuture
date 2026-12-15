# blind.v6 (LI.75, LI.76): pre-registered predictions

Registered 2026-11-28, before any `blind.v6` answer exists. Rule under test: pass 1 `blind.v6` (`prompts/blind.v6.md`; v1 to v5 kept) changes only four things, each named by
the `blind.v5` pilot verdict (`blind_v5_predictions.md`, "Pilot judged") and the author's fresh categorisations (LI.75) and event-magnitude ruling (LI.76):
1. Content is what the event engages, exchanges or consumes: the things handled or used, the information given or taken, the people involved, the media consumed and the
   occasion (v5 asked for the activity first, then the objects, and scored lowest on the fresh items: 0.42 to 0.50 per cell). The act belongs to the form, the place to the
   setting, the change to the outcome. The two author examples in the prompt now show the author's own content labels (bread, baked goods, food, direct human-to-human
   transaction; ticket/pass, receipt, train, public transportation) without the activity added in front.
2. Competence basis per label (LI.75): each real competence label carries `basis_hint` in {shown, implied}. `two_pass.competence_basis(mode, validation, hint)` returns
   `demonstrated` only for mode `occurred`, validation `formal` or `attested`, and hint `shown`; otherwise `predicted`. Without a hint (the `blind.v5` answers carry none) the
   earlier per-event rule holds. The agent marks mode and hint; the pipeline assigns the basis.
3. List lengths are guidance (LI.75): the validator no longer rejects a short list (an optional `short_reason` is still accepted and checked for shape); the report
   measures the lengths (`list_lengths`: medians, and the events below the former `blind.v4` minimums).
4. Quantities per event (LI.76): `quantities` {timespan {start, end, duration {value, unit}, recurrence, span_unit}, costs [{amount, unit, what}], counts {entity, world}}.
   The agent extracts only what the statement states or plainly implies (a breath lasts seconds), never invents an amount; `counts.world` is never filled by the agent
   (computed later from data). The validator checks the units against governed lists (`blind.v6.duration_units`, `blind.v6.cost_units`, or a three-capital currency code),
   non-negative values, and `world` null.
Kept from v5: event splitting, `mode`, `layers`, the zero-weight `unknown`, the outcome rule, the author baker and ticket examples, the held-out answers and the fresh items
out of the prompt (a test checks no fresh statement or multi-word label appears in any prompt).

Pilot: the 32 membership calibration controls plus the 8 profile statements (`data/batches/blind.v6.controls.var{0,1}.part0.jsonl`, 40 tasks each) and the three fresh
author items (`blind.v6.fresh.var{0,1}.part0.jsonl`, 3 tasks each), 2 variants; built by `python3 lifeImage/tools/build_two_pass.py pilot --blind-version 6 --sets
controls,fresh`, not run. Judging: `label_match.v1` unchanged; batches `data/batches/label_match.v1.blind_v6.part*.jsonl` are built from the validated answers by
`build_two_pass.py label_match --blind-version 6`; report `build_two_pass.py report_v6` (`two_pass.blind_v6_report`).

## Caveat on the fresh items (lead, 2026-11-28)
The three fresh items (`fresh.f01` tutoring, `fresh.f02` doctor visit, `fresh.f03` basketball on TV) were clean held-out items for v5 and have guided only one revision since:
the content rule (item 1), whose prompt text was written from what their v5 scores showed (content 0.42 to 0.50). Their content cells are therefore no longer fully
unseen evidence for the new content rule: a pass on them says the revision fixed the fault it was written against, and a miss says it did not even on the items that exposed
it. Their form and setting cells are untouched by any revision (v6 changes neither rule) and stay clean. No fresh text or label is in any prompt. A further clean
test needs new author categorisations.

| # | Prediction | Metric | Smallest effect that matters |
|---|------------|--------|------------------------------|
| 1 | Fresh content now matches the author on all three items | `heldout_fresh[item]["content"]` for `fresh.f01`, `fresh.f02`, `fresh.f03`: share of the author's content labels a run's list matches, pooled over the two variants, `partial` 0.5 | each item >= 0.6 (v5: 0.44, 0.50, 0.42) |
| 2 | Fresh form and setting stay | every fresh (item, form) and (item, setting) cell, the same measure (the basketball setting is no cell: the author gave none) | every cell >= 0.6 (v5: form 0.67 to 0.75, setting 0.75) |
| 3 | Quantities are filled where the statement gives them | events whose own text, or, for a single-event answer, whose statement, states a duration, an amount or a repetition (`two_pass.states_quantity`: a digit, a number word, a time or money word, `free`, a recurrence word, `every ...`); present means the block holds a duration, a cost, a recurrence or an entity count other than `unknown` (`two_pass.quantities_present`) | >= 90% of those events |
| 4 | `world` is never filled | `counts.world` null on every event of every answer (also enforced by the validator, so a miss means an answer passed unvalidated) | 100% (structural) |
| 5 | The basis follows the author's on the basketball competences | for the judged matches and partials on `fresh.f03`, the basis `competence_basis(mode, "attested", basis_hint)` assigns the run's label equals the author's: basketball knowledge predicted, friendly social interaction demonstrated | both labels agree on every judged run label |

Also reported, no prediction attached (v5 measures kept as `reference_checks` and in the report): the quantities block counts (`quantities`: events, stated, filled, with a
duration, with costs, with a recurrence, `world` filled); the list lengths against the former minimums (`list_lengths`, the guidance reading of LI.75: how many events fall
below form 5, content 4, setting 4, competence 3, outcome 2 and for which facet); the development-set cells (commuter, ballot), the strict shares, the rejected outcomes, the
mode on the 8 profile statements, the competence/form overlap, the layers declared `none`, the short reasons on the fresh items, and the basis agreement without validation
(`agree_unvalidated`).

Confidence 0.5 for the set (the lines are separate claims and the set can fail in parts). Lines 4 and 2 are the surest (a structural check and two facets no rule touched);
line 1 is the least certain: content scored 0.42 to 0.50 under a rule that already listed the objects, the new wording moves the activity out and asks for information,
people, media and the occasion, and three items give few labels per cell (one to four), so one label moves a cell by 0.25 to 1.0. Line 3 depends on the detector's reading
of "stated" and on the agent leaving no stated figure unrecorded; line 5 rests on the agent marking the `basis_hint` the way the author does (basketball knowledge only
implied by watching, friendship shown by watching with friends), with two labels and two variants (4 judgements).

Stated before measuring:
- Line 1 is judged per item, not pooled: one weak item fails the line. The fresh content cells stay few-label cells; a miss by one label is read as unresolved.
- Line 3 is judged on events, with the detector over-counting by design (a "second helping" counts as stated): an over-count lowers the share, so the line is conservative.
  An event is read from its own text and, for a single-event statement, the statement; a compound statement's figure is read from the event text the agent wrote.
- Line 5 is measured on the run label the judge found (`run_ref`), so it needs `match` or `partial` verdicts on the two basketball labels; with no such verdict it is
  undecided (None), not failed.
- Lengths are guidance (LI.75): a list below the former minimum is not a failure of the run. The report shows whether the shortening of lists helps (fewer padded labels) or hurts
  (cells lose matched labels); that reading decides whether the guidance wording needs a target again.
- A pass inside 0.05 of a threshold is read as unresolved. One re-run on a changed prompt before any adoption; the prompt version is recorded with every result.

Reading and adaptation (decision rule, before the numbers): if 1 fails with 2 holding, read which of the author's content labels are missed per item (the people, the
information, the medium) before adding any example, and whether the run's content lists still lead with the act; a lexical gap goes to the judge's `partial`, never a rule. If
2 fails, the content change leaked into form or setting; read the lists. If 3 fails, read the events with a stated figure and an empty block: the figure may sit in an event the
agent split off (a compound statement), which is a detector reading, or in a unit the validator would refuse (check the answers the runner could not validate first). If 5
fails, read the hints chosen for the two labels against the author's reading of "implied" and "shown"; the rule to improve is the prompt's wording of the hint with a new example,
not the `competence_basis` function. ETA: minutes of runner time for 86 answers and about 150 judgements; judged by the lead on the first complete set.

## Pilot judged (lead, 2026-11-29)
Fresh held-out: tutoring form 0.58, content 0.19, outcome 0.92, setting 0.50, competence 0.45; doctor form 0.88, content 0.00,
outcome 0.50, setting 1.00, competence 0.25; basketball form 0.63, content 0.92, outcome 0.75, competence 0.25. Predictions:
fresh content >= 0.6 each **failed** (0.19, 0.00, 0.92); fresh form and setting >= 0.6 **failed** (tutoring); quantities on
>= 90% of stated **failed** (5 of 12); world null everywhere met; basketball basis: knowledge agreed (predicted), friendly
social interaction not matched by any run label (undecided). In-prompt match fell to 0.767 (v5 0.914). Lists shrank once the
minimums became guidance: medians content 3, setting 2 (v5 5 and 4); setting below the former minimum on every event.
Reading: v6 regressed. Item-level scores swing widely between versions (doctor content 0.50 -> 0.00, basketball content
0.42 -> 0.92) on 3 items x 2 runs, so these pilots cannot separate prompt versions from noise; the low-effort runner and the
single judge add variance. Next: a larger, stable evaluation set and a check of runner strength before further prompt edits.
