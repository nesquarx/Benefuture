# SG6: models learn effects from records (8.209)

Design and predictions: header of [`sim/battery/learned_effects.jl`](../learned_effects.jl) (committed before the first measuring run; the predictions are the SG6 row of `COORDINATION.md`). Probe: `P85` (`sim/test/probe_p85_tests.jl`). Build: the head commit of branch `wip/sg6-learned-effects` at the time of the run (the simulation sources changed after the run only by report-only fields and the `min_group` ablation lever). Paired seeds 1..100 (the cap), 10-year stressed coupled world (120 steps), 4 parallel processes. Resolution is reached for P2 (:bf), P4, P5 (:bf) and P6, not for P3, whose reading (+14.2) is far above its smallest effect (2.0) so the shortfall does not change the verdict.

## Main measurement, 100 seeds
```
seeds: 100 (1..100), 10-year coupled world, stressed, 120 steps

means per arm and config:
  bf          truth  floor_u   51.34 median_u   61.17 worst_drop   12.54 chosen  354.4 executed  372.1 neg_exec  3.26 | 
  bf          avg    floor_u   50.81 median_u   60.63 worst_drop   12.74 chosen  361.0 executed  377.4 neg_exec  3.28 | techniques  47.8 records/technique mean  170.7 max  439.4 assessable  46.9 cold-start prices   142.4 assessments  1057.6 held     0.0 touched      0.0 retested    0.0 mod found  0.0/ 0.0 plain with group  0.0/ 0.0
  bf          grp    floor_u   50.78 median_u   60.67 worst_drop   12.72 chosen  361.6 executed  378.0 neg_exec  3.23 | techniques  47.8 records/technique mean  170.8 max  440.0 assessable  46.9 cold-start prices   142.2 assessments  1057.8 held    18.5 touched  22178.2 retested    2.0 mod found  2.8/ 9.2 plain with group  0.0/37.7
  bf          avg_L  floor_u   40.13 median_u   53.61 worst_drop   13.05 chosen  322.9 executed  357.9 neg_exec 12.93 | techniques  47.4 records/technique mean  171.5 max  479.1 assessable  46.4 cold-start prices   161.6 assessments  1038.4 held     0.0 touched      0.0 retested    0.0 mod found  0.0/ 0.0 plain with group  0.0/ 0.0
  bf          grp_L  floor_u   41.04 median_u   54.74 worst_drop   13.03 chosen  328.0 executed  362.5 neg_exec 12.06 | techniques  47.4 records/technique mean  170.7 max  474.5 assessable  46.4 cold-start prices   161.4 assessments  1038.6 held   319.8 touched  21867.5 retested   35.3 mod found  5.5/17.5 plain with group  0.1/28.9
  bf          avg_0  floor_u   50.80 median_u   60.64 worst_drop   12.26 chosen  357.3 executed  374.3 neg_exec  3.28 | techniques  47.7 records/technique mean  170.7 max  447.6 assessable  47.0 cold-start prices   142.3 assessments  1057.7 held     0.0 touched      0.0 retested    0.0 mod found  0.0/ 0.0 plain with group  0.0/ 0.0
  bf          grp_0  floor_u   50.69 median_u   60.59 worst_drop   12.25 chosen  357.2 executed  374.1 neg_exec  3.38 | techniques  47.8 records/technique mean  170.7 max  445.9 assessable  47.0 cold-start prices   142.3 assessments  1057.7 held    12.4 touched  22191.2 retested    1.4 mod found  0.0/ 0.0 plain with group  0.1/47.0
  status_quo  truth  floor_u   38.54 median_u   48.82 worst_drop   27.34 chosen  274.8 executed  327.6 neg_exec  1.21 | 
  status_quo  avg    floor_u   36.63 median_u   47.00 worst_drop   26.50 chosen  273.9 executed  328.9 neg_exec  1.43 | techniques  47.5 records/technique mean  136.4 max  324.1 assessable  46.8 cold-start prices   427.7 assessments   772.3 held     0.0 touched      0.0 retested    0.0 mod found  0.0/ 0.0 plain with group  0.0/ 0.0
  status_quo  grp    floor_u   36.68 median_u   47.15 worst_drop   26.48 chosen  274.8 executed  329.4 neg_exec  1.41 | techniques  47.5 records/technique mean  136.8 max  325.9 assessable  46.8 cold-start prices   427.5 assessments   772.5 held    28.4 touched  16161.0 retested    3.0 mod found  1.8/ 9.1 plain with group  0.0/37.6
  status_quo  avg_L  floor_u   22.05 median_u   33.11 worst_drop   27.42 chosen  175.0 executed  260.2 neg_exec  8.79 | techniques  45.9 records/technique mean  115.0 max  307.3 assessable  43.7 cold-start prices   473.1 assessments   726.9 held     0.0 touched      0.0 retested    0.0 mod found  0.0/ 0.0 plain with group  0.0/ 0.0
  status_quo  grp_L  floor_u   22.27 median_u   33.39 worst_drop   27.46 chosen  177.6 executed  262.7 neg_exec  8.86 | techniques  45.9 records/technique mean  115.6 max  310.0 assessable  43.8 cold-start prices   472.6 assessments   727.4 held   132.4 touched  15253.1 retested   14.2 mod found  3.2/16.6 plain with group  0.0/27.1
  status_quo  avg_0  floor_u   36.85 median_u   47.05 worst_drop   26.67 chosen  273.4 executed  328.4 neg_exec  1.41 | techniques  47.6 records/technique mean  136.9 max  322.8 assessable  46.8 cold-start prices   431.2 assessments   768.8 held     0.0 touched      0.0 retested    0.0 mod found  0.0/ 0.0 plain with group  0.0/ 0.0
  status_quo  grp_0  floor_u   36.88 median_u   47.06 worst_drop   26.67 chosen  273.2 executed  328.3 neg_exec  1.41 | techniques  47.6 records/technique mean  136.9 max  322.3 assessable  46.8 cold-start prices   431.3 assessments   768.7 held    21.3 touched  16128.2 retested    2.1 mod found  0.0/ 0.0 plain with group  0.1/46.8

verdicts (paired differences, mean, se, t-inflated se):
  P2 bf          avg - truth floor_u: -0.527 se 0.270 significant lower (z=3) false
  P2 status_quo  avg - truth floor_u: -1.911 se 0.565 significant lower (z=3) true
     bf          avg - truth median_u   -0.538 se 0.255
     status_quo  avg - truth median_u   -1.824 se 0.574
     bf          avg - truth worst_drop 0.204 se 0.115
     status_quo  avg - truth worst_drop -0.842 se 0.598
     bf          avg - truth neg_exec   0.020 se 0.277
     status_quo  avg - truth neg_exec   0.220 se 0.157
     bf          avg - truth executed   5.300 se 1.665
     status_quo  avg - truth executed   1.260 se 4.030
  P3 bf - status_quo floor_u, both avg: 14.188 se 0.808 significant (z=3) true   (both truth: 12.804 se 0.810)
  P4 bf          grp - avg floor_u: -0.030 ci [-0.298, 0.239] margin 1.016 equivalent true; significant at z=3 false | worst_drop: -0.021 ci [-0.062, 0.019] margin 0.30 equivalent true; significant at z=3 false
  P5 bf          grp_L - avg_L floor_u: 0.911 se 0.373 higher (z=3) false | worst_drop: -0.017 se 0.083 shallower (z=3) false
  P6 bf          grp_0 - avg_0 floor_u: -0.106 ci [-0.300, 0.087] margin 1.016 equivalent true
  P4 status_quo  grp - avg floor_u: 0.057 ci [-0.204, 0.318] margin 0.733 equivalent true; significant at z=3 false | worst_drop: -0.019 ci [-0.049, 0.012] margin 0.30 equivalent true; significant at z=3 false
  P5 status_quo  grp_L - avg_L floor_u: 0.215 se 0.361 higher (z=3) false | worst_drop: 0.040 se 0.032 shallower (z=3) false
  P6 status_quo  grp_0 - avg_0 floor_u: 0.026 ci [-0.019, 0.072] margin 0.737 equivalent true

wall seconds per run (:bf, under four parallel processes, not P7): truth 12.2, avg 8.6, grp 9.6, avg_L 8.5, grp_L 9.5, avg_0 8.6, grp_0 9.5

resolution (t-inflated se against the quarter-of-effect target):
  P2 bf  se 0.270 target 0.500 reached
  P3     se 0.808 target 0.500 not reached
  P5 bf  se 0.373 target 0.500 reached
  P4 bf  se 0.134 target 0.254 reached
  P6 bf  se 0.097 target 0.254 reached
```

## Timing (P7), development seeds 9001..9006, one process alone, every path compiled first
```
  off    mean 8.03 s  ratio to off 1.000
  truth  mean 8.56 s  ratio to off 1.066
  avg    mean 8.55 s  ratio to off 1.064
  grp    mean 9.35 s  ratio to off 1.164
```

## Ablations (seeds 1..24, :bf)
```
ablation seeds 24: mod found/assessed grp_L10 11.67/17.04 (share 0.68) vs grp_L 5.46/17.17 (share 0.32)
  floor_u: grp_L10 - avg_L 2.830 se 1.122; grp_L - avg_L 1.386 se 0.608; difference 1.444 se 1.239; worst_drop grp_L10 - avg_L -0.461 se 0.236; held grp_L10 963.8 grp_L 321.1
ablation 2, spread 1.0: avg_S - truth_S floor_u -4.742 se 1.464 (lower at z=3: true); calibrated avg - truth on the same seeds -0.235 se 0.507; worst_drop 0.194; neg_exec 6.875
```
