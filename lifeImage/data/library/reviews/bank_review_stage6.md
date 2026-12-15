# Bank review, stages 6 and 6r (re-match of 106 changed events)

Lead review, 2026-12-11. Stage 6 re-matched the events whose inputs changed (36 S1 rewrites, 24 stock restatements, r5.023,
r4.27, 65 S7 blind reruns; 106 unique); stage 6r re-ran 35 whose tasks a builder bug distorted (person names as roles; stale
notes after the stock restatement was lost; fixed in 3486d61). Reports: `final_match_v2_stage6_report.json`, `..._stage6r_report.json`.

## Predictions
- At least 60% of the 106 admitted, P0.75: 65 of 106 are in the bank (61%). Held, narrowly.
- The stale r5.043 flow entry gone, P0.9: gone.

## Lapsed actions (LI.132)
40 earlier actions lapsed (27 holds, 13 corrections). 20 of the 40 events are back in the bank.
- The flow-as-stock holds (r7.069–081) are resolved by the restatement: lifetime frequency, stock shares from ACS and Statistics
  Canada. Kept.
- The four consumption corrections (r7.008, r7.009, r7.028, r7.029) came back right (participant 1.0) without the correction.
- Seven solo routines came back wrong again (pure producer or participant, or 0.6/0.4): r7.001 ironing, r7.002 tending hens,
  r7.007 model building, r7.013 self-study, r7.017 pruning, r7.021 hiking, r7.027 listing a bicycle. Corrected to producer 0.7 /
  participant 0.3 (LI.114). Cause: `prompts/final_match.v2.md` does not state the LI.114 relation conventions, so each re-match
  repeats the error. Fix: a v3 prompt that states them, for later stages.

## Other notes
- Stage 6r agreement with the authoring intent is low (top coarse 0.43); check agreement between the two runners is 0.8. The
  intent is not gold; the low figure mostly reflects coarse placements (43 of 132 in stage 5 were coarse-only).
- Owen's dental check-up has no sourced rarity (it carried an internet-use share); it stays a candidate.
