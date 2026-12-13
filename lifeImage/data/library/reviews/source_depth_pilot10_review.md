# Source depth pilot (source_depth.v1, sd1, 10 tasks + check), lead review 2026-12-13

- Answered 10/10 in both variants; no_basis: main 1 (bike crash), check 1 (lasting effects of a stroke).
- Durations: 8 pairs both estimated, 8/8 within x2 (dentist 45 vs 30 min, clinic 2 vs 3 h, sick leave 2 vs 2 days).
- Frequency: given in only 3/10 (main) and 5/10 (check); null for things that happen to a person (crash, fall, one heavy-drinking occasion), since v1 frames frequency as "among people who do this".
- Confidence: 0.3-0.7, all below or at the depth gate (0.7), so about 0 of 10 become drawable although the pairs agree: honest underclaiming, as in the rarity back-test (claims 0.48, achieved 55% within x2).
- The generic answer schema rejects null frequency/duration (fix in v2 work).
- Prediction (lead, P0.7: at least 7/10 usable figures, at least 6 agreeing within x2) held for durations; it missed on drawability, which needs both figures at the gate.
- Follow-up: source_depth.v2 (frequency for things that happen to a person; lasting states), confidence from a depth back-test computed by code, approximated-depth gate by analogy to LI.141 (P.LI140.7).
