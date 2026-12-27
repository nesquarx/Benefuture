# UW16 stage 1b: the body in the living world (8.253, `P109`)

`sim/battery/uw16_body.jl`, seeds 1301:1332, 120 months, `:bf` with the living population, births on, paired on seeds; run on the
code of commit `a18d6fcc` (rows in `uw16_body_{main,use,fed,shortage}.csv`). Predictions fixed in COORDINATION before any code.
Intervals: mean ± z = 2 standard errors, Student-t inflated. Understanding and happiness are in levels (10 a standard
deviation of adults). `off` (no body) is bit-identical to the build before: 8 rows of the panel battery (seeds 1101:1104) and
the determinism traces of the three worlds (seed 4).

## Against the predictions

| | Prediction | Result | |
|---|---|---|---|
| 1 | off: bit-identical; no record lowered; every fall has a cause; no balance or reputation moves | identical; 0 falls of the records in 448 runs; causes are the known ones with ageing and forgetting; after the first month balances and reputations are equal bit for bit (`P109`) | held |
| 2 | hunger kills anyone in at most 1 run of 32 | 0 of 32 (basics short in 2 runs, never below food's share) | held |
| 3 | floor and median understanding still rise; the median by 0.05 to 0.3 SD less at `use` 0.5 | floor +5.50 [4.96, 6.03], median +1.62 [1.39, 1.86], both in 32 of 32; median 2.13 [1.98, 2.28] levels (0.21 SD) less than without | held |
| 4 | records never fall; the best living being ends below its start by ageing in under half the runs | ends below its start in 8 of 32, 7 of them with falls by ageing: 0.22 [0.11, 0.39] (without the body: 2 of 32) | held |
| 5 | happiness floor and median within 1 point (level) | off minus body: floor 0.09 [-0.34, 0.52], median -0.08 [-0.42, 0.27]; single runs differ by up to 3.6 | held, on the mean |
| 6 | 3 and 5 keep their sign at every `use` | yes at 0, 0.25, 0.5, 0.75, 1 (table below); the size in 3 is 0.02 SD at `use` 1, outside the range given for 0.5 | held |

## The living peak

The best living being's understanding, end less start over ten years (mean ± 2 standard errors, levels): body 0.17 ± 0.34,
off 0.68 ± 0.30. By `use`: 0 gives 0.07 ± 0.35, 0.25 gives 0.11 ± 0.35, 0.5 gives 0.17 ± 0.34, 0.75 gives 0.30 ± 0.30, 1 gives
0.60 ± 0.28. **With bodies, a rise of the living peak is no longer shown at `use` 0 to 0.5.** The floor also loses more than the
median does: 2.83 levels lower than without the body, against 2.13.

## `use`

| `use` | floor change | median change | median lower than without | floor lower than without |
|---|---|---|---|---|
| 0 | 4.64 [4.10, 5.18] | 1.08 [0.85, 1.31] | 2.67 [2.49, 2.85] | 3.69 [3.36, 4.01] |
| 0.25 | 5.02 [4.49, 5.55] | 1.28 [1.05, 1.51] | 2.47 [2.30, 2.65] | 3.30 [2.96, 3.65] |
| 0.5 | 5.50 [4.96, 6.03] | 1.62 [1.39, 1.86] | 2.13 [1.98, 2.28] | 2.83 [2.53, 3.13] |
| 0.75 | 6.25 [5.67, 6.82] | 2.22 [1.98, 2.46] | 1.53 [1.41, 1.65] | 2.08 [1.80, 2.36] |
| 1 | 8.20 [7.49, 8.91] | 3.53 [3.30, 3.77] | 0.22 [0.14, 0.30] | 0.12 [-0.02, 0.27] |
| no body | 8.32 [7.60, 9.05] | 3.75 [3.51, 3.99] | | |

Forgetting carries most of the loss: 286 levels forgotten a run against 34 taken by age (all beings, ten years, `use` 0.5).

## Food and hazard

In the default world the food share (0.15, 0.3) and the hazard (half, double) change nothing: no month is short of food, so
these arms equal the main one bit for bit. With food not met first (share 1) one run of 32 has 4 hunger deaths.

## A world where basics run short (not a calibrated stress)

Losses far above the sourced record (`UW16_SHORT`): basics are short in about 108 of 120 months, with or without the body.
Without the body nobody starves and happiness falls without limit (floor about -1700 levels). With it 108 to 118 of about 129
beings die of hunger (food share 0.15 to 1, hazard half to double), and every run has deaths. The death counts are not to be
relied on (8.253), and readings over the few survivors mean little. One thing they show: **the measures over the living improve
when the hungry die.** Floor and median happiness read about 500 levels higher with the body than without, because fewer
mouths are left. A floor read over survivors rises on removal (`survivor_floor_rises_on_removal`).
