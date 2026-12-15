# Source depth pilot (source_depth.v1, sd1, 10 tasks + check), lead review 2026-12-13

- Answered 10/10 in both variants; no_basis: main 1 (bike crash), check 1 (lasting effects of a stroke).
- Durations: 8 pairs both estimated, 8/8 within x2 (dentist 45 vs 30 min, clinic 2 vs 3 h, sick leave 2 vs 2 days).
- Frequency: given in only 3/10 (main) and 5/10 (check); null for things that happen to a person (crash, fall, one heavy-drinking occasion), since v1 frames frequency as "among people who do this".
- Confidence: 0.3-0.7, all below or at the depth gate (0.7), so about 0 of 10 become drawable although the pairs agree: honest underclaiming, as in the rarity back-test (claims 0.48, achieved 55% within x2).
- The generic answer schema rejects null frequency/duration (fix in v2 work).
- Prediction (lead, P0.7: at least 7/10 usable figures, at least 6 agreeing within x2) held for durations; it missed on drawability, which needs both figures at the gate.
- Follow-up: source_depth.v2 (frequency for things that happen to a person; lasting states), confidence from a depth back-test computed by code, approximated-depth gate by analogy to LI.141 (P.LI140.7).

## Addendum 2026-12-13: source_depth.v2 pilot (sd2) and duration back-test (bt1)
- sd2 pilot, 10 tasks + check: frequency now answered for things that happen to a person and for lasting states (onset as lifetime, the years lived with it as duration); pairs agree within x2 on 5/6 frequencies and 8/8 durations.
- Back-test (`tools/source_depth.py --calibrate`, `data/library/li130/depth_calibration.json`): duration within x2 7/16 = 0.44 against a constant-guess baseline of 0.62 (x4: baseline 0.81), so duration is NOT calibrated (no skill over a constant guess); frequency has 1 scored case (min_n 15), not calibrated. Runner depth stays capped at 0.6, below every gate; none of the 80 depth-held events becomes drawable this way.
- Agent prediction (P0.5 that duration calibrates) resolved: it did not.
- Possible confound to check before concluding runners lack skill: the truth is HETUS participation time (minutes per day among those who did the activity that day), which sums several occurrences for activities done more than once a day, while the prompt asks for one occurrence. Lead reading: the sourced path is stronger anyway: a runner classifies the event to a HETUS activity (a matching task, where runners do well) and code reads the sourced time, as P.LI140.7 already proposes.
- Process: the dispatcher's commits carry its own session trailer and no co-author line, against the stated trailer; already pushed, left as is.

## Addendum 2026-12-13 (later): the confound checked, the sourced path built (P.LI140.8)
- On the 16 back-test durations the runners sit above the truth in 12 (below in 3), median x1.83, rank correlation 0.08: a sum-of-episodes truth would put them below, so it does not explain the failure. The measure (class participating-day time against a narrated, often long occurrence; 3 aggregate classes among the 16) and unskilled runners both contribute; leaf activities alone: within x2 6/13, x4 10/13.
- Built: `hetus_match` (runner classifies, code reads the HETUS figure; `prompts/hetus_match.v1.md`, `tools/hetus_match.py`), pilot `hetus_match.v1.hm1.pilot10[.check]` built, not run.
