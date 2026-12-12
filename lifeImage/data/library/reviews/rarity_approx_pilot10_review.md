# Rarity approximation pilot (LI.139), lead review, 2026-12-12

`candidate_event_rarity.v2.pilot10` and `pilot10v1`: 10 held-out events with known sourced rates (own anchor and same-source
anchors removed), two Haiku variants, all valid. One abstained (`no_basis`, the prison spell).

- Within x2: 4 of 9 (44%), against the builder's prediction of 4 of 10 (P0.70 for 2 to 6): held.
- Median error x2.75 (2^1.46), against 2x to 4x at P0.75: held. Worst x5 (one over, the rest under).
- Calibration: mean claimed 0.46 against coverage 0.44; the uncalibrated mapping is already near honest on this sample (gap -0.02).
- Bias: 7 of 9 estimates fall below the truth (ratios 0.20 to 0.68). Runners shade "subset" factors low; nine cases cannot
  separate bias from noise, but the next stage should report the signed median as well as the absolute error.
- The cap (0.6) and the 30-case floor hold; no estimate reaches the 0.8 gate. LI.124 asks P(within x2) >= 0.8, which this
  method, at about 45% coverage, cannot honestly claim for single events; approximated rows will mostly stay candidates unless
  calibration shows a subset (e.g. tight subset relations) that clears it.
- Next: back-test of 30 more held-out events (LI.97 next stage), then fit.

## Pilot + 30-event back-test combined (lead, 2026-12-12)
40 held-out events, two Haiku variants each; 9 abstained (`no_basis`), 31 estimated.
- Within x2: 17 of 31 (55%, Wilson 95% 38-71%). Within x3: 20 (65%, 47-79%). Within x4: 26 (84%, 67-93%).
- Median absolute error x1.87; signed median -0.28 log2 (estimates run about 0.83x low): a mild bias, smaller than the pilot
  suggested; not corrected yet.
- Mean claimed 0.48 against x2 coverage 0.55: the uncalibrated claims are honest, slightly under.
- Verdict: approximation cannot honestly claim P(within x2) >= 0.8 (upper bound 71%). It can claim about P(within x4) >= 0.8
  only at the point estimate (84%), not at the lower bound (67%). Admission of approximated rows waits on the author's ruling on
  the tier's claim; abstention (9 of 40) is itself useful: the runners decline where no anchor is near.
