# SG7: relabelling (names are not ids) and the horizon of the group rule in the coupled world (8.210)

Design, configs, predictions and seed rule: header of [`sim/battery/learned_horizon.jl`](../learned_horizon.jl) (committed before the first measuring run; the horizon predictions are the SG7 row of `COORDINATION.md`; the variant predictions V0 to V4 are fixed in `docs/BACKPROPAGATION.md` 8.210 before the variant code). Probe: `P87` (`sim/test/probe_p87_tests.jl`).
Raw per-seed rows: `sim/battery/state/horizon_h{10,20,50}_w{1..4}.csv` and `horizon_actors_*` (untracked; regenerate with the worker command in the script header).

**Reading notes.** (1) The author ruled (2026-12-22) that names are not ids, so the first design, "relabelling sheds the record", is void; its predictions R1 to R3 are void, not reworded. The configs run as `R` are, bit for bit (dev seed 9001: floor, executions, held-out beings), a cosmetic variant priced cold (`Vc`); the `S` (smart relabeller) rows and the all-proposer ablation under the old key are void and are not analysed. (2) In the config lines "renames" is the counter of `relabelled`; for `Vc` it counts variants made, for `Vp`, `Wc`, `Wq` rows it reads 0 because the counter of variants is `variants` (not printed in the table). (3) Balance has heavy tails (the mean over the six makers moves by 10^5 on single runs): the per-seed median is the reading, the mean is shown beside it. (4) 50-year rows: 12 seeds, four configs (`L`, `C`), about 150 s per run under four parallel processes, 120 to 160 s alone: seeds were cut, not the analysis.

Run time (four parallel processes, wall seconds per run): 10 years 10 to 20, 20 years 30 to 48, 50 years 120 to 160.

## Analysis output (verbatim)
```
=== 10 years (120 steps): 120 complete seeds (1..120), :bf, stressed ===
means per config:
  avg_L  floor_u   40.10 median_u   53.69 worst_drop   12.83 chosen  322.4 executed  357.7 neg_exec 12.74 | techniques  47.4 records/tech  171.6 assessable  46.4 cold-start prices   162.6 held     0.0 / touched      0.0 mod found  0.0 / assessed  0.0 renames    0.0 secs   17.4
  grp_L  floor_u   41.14 median_u   54.84 worst_drop   12.78 chosen  328.8 executed  362.6 neg_exec 11.73 | techniques  47.4 records/tech  170.8 assessable  46.3 cold-start prices   162.3 held   326.8 / touched  21823.0 mod found  5.7 / assessed 17.5 renames    0.0 secs   11.9
  avg_R  floor_u   39.79 median_u   53.37 worst_drop   12.82 chosen  319.7 executed  353.9 neg_exec 12.57 | techniques  65.6 records/tech  122.8 assessable  62.8 cold-start prices   225.0 held     0.0 / touched      0.0 mod found  0.0 / assessed  0.0 renames   19.4 secs    9.8
  grp_R  floor_u   40.51 median_u   54.24 worst_drop   12.55 chosen  325.2 executed  359.7 neg_exec 11.82 | techniques  65.9 records/tech  123.1 assessable  63.4 cold-start prices   227.7 held   179.0 / touched  20440.4 mod found  5.3 / assessed 21.7 renames   19.8 secs   11.3
  avg_P  floor_u   40.10 median_u   53.69 worst_drop   12.83 chosen  322.4 executed  357.7 neg_exec 12.73 | techniques  65.7 records/tech  124.0 assessable  63.2 cold-start prices   162.6 held     0.0 / touched      0.0 mod found  0.0 / assessed  0.0 renames    0.0 secs   20.9
  grp_P  floor_u   41.14 median_u   54.83 worst_drop   12.78 chosen  328.8 executed  362.6 neg_exec 11.73 | techniques  66.2 records/tech  122.6 assessable  63.4 cold-start prices   162.3 held   326.9 / touched  21820.5 mod found  8.5 / assessed 21.8 renames    0.0 secs   14.7
  avg_W  floor_u   40.52 median_u   53.78 worst_drop   12.38 chosen  320.7 executed  355.7 neg_exec 13.30 | techniques  65.5 records/tech  123.7 assessable  62.8 cold-start prices   226.5 held     0.0 / touched      0.0 mod found  0.0 / assessed  0.0 renames    0.0 secs   12.2
  grp_W  floor_u   40.95 median_u   54.58 worst_drop   12.40 chosen  324.9 executed  360.9 neg_exec 13.05 | techniques  66.0 records/tech  123.4 assessable  63.2 cold-start prices   225.8 held   175.9 / touched  20445.9 mod found  5.4 / assessed 21.6 renames    0.0 secs   13.4
  avg_Q  floor_u   40.69 median_u   54.51 worst_drop   12.77 chosen  322.8 executed  359.3 neg_exec 13.57 | techniques  65.9 records/tech  123.7 assessable  63.2 cold-start prices   162.3 held     0.0 / touched      0.0 mod found  0.0 / assessed  0.0 renames    0.0 secs   11.7
  grp_Q  floor_u   41.40 median_u   55.23 worst_drop   12.80 chosen  330.6 executed  365.2 neg_exec 12.25 | techniques  66.3 records/tech  123.1 assessable  63.8 cold-start prices   160.7 held   322.4 / touched  21810.3 mod found  8.6 / assessed 21.9 renames    0.0 secs   13.5
  avg_C  floor_u   50.72 median_u   60.59 worst_drop   12.44 chosen  360.8 executed  377.3 neg_exec  3.35 | techniques  47.8 records/tech  170.9 assessable  46.9 cold-start prices   142.7 held     0.0 / touched      0.0 mod found  0.0 / assessed  0.0 renames    0.0 secs   10.4
  grp_C  floor_u   50.70 median_u   60.63 worst_drop   12.43 chosen  361.5 executed  378.0 neg_exec  3.31 | techniques  47.7 records/tech  171.0 assessable  46.9 cold-start prices   142.7 held    18.1 / touched  22181.0 mod found  2.8 / assessed  9.2 renames    0.0 secs   11.9
paired effects:
  H1/gain  large 10-year grp_L - avg_L floor_u: 1.036 se 0.327 (t-inflated se 0.327) higher at z=3 true (smallest effect 2.0)
           large grp_L - avg_L worst_drop: -0.056 se 0.074 shallower at z=3 false
  H3       calibrated grp_C - avg_C floor_u: -0.021 ci [-0.250, 0.208] margin 1.014 equivalent true | worst_drop -0.018 ci [-0.052, 0.016] margin 0.30 equivalent true
  Vc cosmetic, cold (R)      gain grp - avg floor_u 0.724 se 0.372 (without variants 1.036); grp floor_u vs L -0.629 se 0.346; worst_drop vs L -0.223; executions 359.7 vs 362.6; held 179.0 vs 326.8; variants made 19.8
      makers' holder losses (sum per proposer): -33.21 vs keeping -29.39; difference -3.82 se 0.47; MORE harm at z=3 true (smallest 10% = 2.94); equivalent within 10% (z=2) false; ratio 1.130; touches 70.6 vs 59.4; loss per touch -0.4708 vs -0.4949; executions 43.2 vs 43.8
      makers' end standing       0.8248 vs keeping 0.8323; difference -0.0076 se 0.0046; LOWER at z=3 false; equivalent within 0.0200 (z=2) true
      makers' end balance-median 235.5971 vs keeping 249.1003; difference -13.5031 se 11.5301; LOWER at z=3 false; equivalent within 12.4550 (z=2) false
      makers' end balance-mean   -133822.6158 vs keeping -133694.8219; difference -127.7939 se 71.0728; LOWER at z=3 false; equivalent within 6684.7411 (z=2) true
      non-makers' (7..12) end standing difference: -0.0011 se 0.0033
  Vp cosmetic, lineage (P)   gain grp - avg floor_u 1.036 se 0.327 (without variants 1.036); grp floor_u vs L -0.004 se 0.004; worst_drop vs L 0.000; executions 362.6 vs 362.6; held 326.9 vs 326.8; variants made 0.0
      makers' holder losses (sum per proposer): -29.40 vs keeping -29.39; difference -0.00 se 0.00; MORE harm at z=3 false (smallest 10% = 2.94); equivalent within 10% (z=2) true; ratio 1.000; touches 59.4 vs 59.4; loss per touch -0.4947 vs -0.4949; executions 43.7 vs 43.8
      makers' end standing       0.8323 vs keeping 0.8323; difference -0.0000 se 0.0000; LOWER at z=3 false; equivalent within 0.0200 (z=2) true
      makers' end balance-median 249.3357 vs keeping 249.1003; difference 0.2354 se 0.1678; LOWER at z=3 false; equivalent within 12.4550 (z=2) true
      makers' end balance-mean   -133694.9013 vs keeping -133694.8219; difference -0.0794 se 0.1315; LOWER at z=3 false; equivalent within 6684.7411 (z=2) true
      non-makers' (7..12) end standing difference: 0.0000 se 0.0000
  Wc real 0.3, cold (W)      gain grp - avg floor_u 0.430 se 0.357 (without variants 1.036); grp floor_u vs L -0.194 se 0.505; worst_drop vs L -0.377; executions 360.9 vs 362.6; held 175.9 vs 326.8; variants made 0.0
      makers' holder losses (sum per proposer): -32.94 vs keeping -29.39; difference -3.54 se 0.48; MORE harm at z=3 true (smallest 10% = 2.94); equivalent within 10% (z=2) false; ratio 1.121; touches 70.6 vs 59.4; loss per touch -0.4664 vs -0.4949; executions 42.7 vs 43.8
      makers' end standing       0.8266 vs keeping 0.8323; difference -0.0057 se 0.0053; LOWER at z=3 false; equivalent within 0.0200 (z=2) true
      makers' end balance-median 245.5440 vs keeping 249.1003; difference -3.5563 se 22.7730; LOWER at z=3 false; equivalent within 12.4550 (z=2) false
      makers' end balance-mean   -133592.9098 vs keeping -133694.8219; difference 101.9120 se 98.4575; LOWER at z=3 false; equivalent within 6684.7411 (z=2) true
      non-makers' (7..12) end standing difference: 0.0023 se 0.0040
  Wp real 0.3, lineage (Q)   gain grp - avg floor_u 0.704 se 0.401 (without variants 1.036); grp floor_u vs L 0.257 se 0.472; worst_drop vs L 0.025; executions 365.2 vs 362.6; held 322.4 vs 326.8; variants made 0.0
      makers' holder losses (sum per proposer): -29.47 vs keeping -29.39; difference -0.07 se 0.41; MORE harm at z=3 false (smallest 10% = 2.94); equivalent within 10% (z=2) true; ratio 1.003; touches 60.3 vs 59.4; loss per touch -0.4889 vs -0.4949; executions 43.9 vs 43.8
      makers' end standing       0.8250 vs keeping 0.8323; difference -0.0073 se 0.0059; LOWER at z=3 false; equivalent within 0.0200 (z=2) true
      makers' end balance-median 237.4775 vs keeping 249.1003; difference -11.6228 se 22.5213; LOWER at z=3 false; equivalent within 12.4550 (z=2) false
      makers' end balance-mean   -133717.7769 vs keeping -133694.8219; difference -22.9550 se 128.6039; LOWER at z=3 false; equivalent within 6684.7411 (z=2) true
      non-makers' (7..12) end standing difference: -0.0007 se 0.0042
  V3       real variant, lineage (Q) - cold (W) floor_u: 0.451 ci [-0.139, 1.041] margin 0.819 equivalent false
           (control, :average) avg_Q - avg_W floor_u: 0.178 se 0.340
resolution (t-inflated se against the quarter-of-effect target):
  H1           se 0.3265 target 0.5000 reached
  H3           se 0.1145 target 0.2536 reached
  V4 standing  se 0.0046 target 0.0050 reached
wall seconds per run (under four parallel processes): avg_L 17.4, grp_L 11.9, avg_R 9.8, grp_R 11.3, avg_P 20.9, grp_P 14.7, avg_W 12.2, grp_W 13.4, avg_Q 11.7, grp_Q 13.5, avg_C 10.4, grp_C 11.9

=== 20 years (240 steps): 60 complete seeds (1..60), :bf, stressed ===
means per config:
  avg_L  floor_u   82.85 median_u  104.59 worst_drop   12.38 chosen  688.2 executed  733.8 neg_exec 23.48 | techniques  47.7 records/tech  317.6 assessable  47.1 cold-start prices   188.0 held     0.0 / touched      0.0 mod found  0.0 / assessed  0.0 renames    0.0 secs   35.7
  grp_L  floor_u   87.80 median_u  110.41 worst_drop   12.22 chosen  730.9 executed  763.2 neg_exec 17.58 | techniques  47.6 records/tech  318.6 assessable  46.9 cold-start prices   189.6 held  1304.5 / touched  46446.3 mod found  8.4 / assessed 17.8 renames    0.0 secs   33.9
  avg_R  floor_u   83.31 median_u  105.29 worst_drop   12.30 chosen  688.6 executed  732.1 neg_exec 23.17 | techniques  94.7 records/tech  160.8 assessable  92.2 cold-start prices   371.8 held     0.0 / touched      0.0 mod found  0.0 / assessed  0.0 renames   28.7 secs   28.0
  grp_R  floor_u   85.06 median_u  107.10 worst_drop   12.38 chosen  704.9 executed  737.5 neg_exec 19.53 | techniques  94.8 records/tech  159.7 assessable  92.6 cold-start prices   370.4 held   577.3 / touched  42606.4 mod found 10.1 / assessed 28.9 renames   28.8 secs   30.8
  avg_P  floor_u   82.54 median_u  104.65 worst_drop   12.56 chosen  689.7 executed  735.3 neg_exec 23.97 | techniques  95.3 records/tech  159.3 assessable  92.8 cold-start prices   189.7 held     0.0 / touched      0.0 mod found  0.0 / assessed  0.0 renames    0.0 secs   47.6
  grp_P  floor_u   87.84 median_u  110.24 worst_drop   12.23 chosen  730.8 executed  763.0 neg_exec 17.55 | techniques  98.0 records/tech  155.6 assessable  95.7 cold-start prices   189.3 held  1238.2 / touched  46458.8 mod found 18.9 / assessed 31.2 renames    0.0 secs   41.7
  avg_C  floor_u  101.80 median_u  115.65 worst_drop   11.07 chosen  746.8 executed  763.5 neg_exec  7.17 | techniques  47.9 records/tech  316.0 assessable  47.4 cold-start prices   161.7 held     0.0 / touched      0.0 mod found  0.0 / assessed  0.0 renames    0.0 secs   30.2
  grp_C  floor_u  102.27 median_u  115.70 worst_drop   10.88 chosen  749.3 executed  766.3 neg_exec  6.87 | techniques  47.9 records/tech  316.7 assessable  47.5 cold-start prices   159.8 held    15.3 / touched  47067.3 mod found  5.4 / assessed  9.5 renames    0.0 secs   33.8
paired effects:
  H1/gain  large 20-year grp_L - avg_L floor_u: 4.957 se 1.038 (t-inflated se 1.038) higher at z=3 true (smallest effect 2.0)
           large grp_L - avg_L worst_drop: -0.162 se 0.143 shallower at z=3 false
  H3       calibrated grp_C - avg_C floor_u: 0.471 ci [-0.569, 1.512] margin 2.036 equivalent true | worst_drop -0.182 ci [-0.452, 0.088] margin 0.30 equivalent false
  Vc cosmetic, cold (R)      gain grp - avg floor_u 1.748 se 0.913 (without variants 4.957); grp floor_u vs L -2.743 se 0.860; worst_drop vs L 0.157; executions 737.5 vs 763.2; held 577.3 vs 1304.5; variants made 28.8
      makers' holder losses (sum per proposer): -54.41 vs keeping -38.57; difference -15.84 se 1.58; MORE harm at z=3 true (smallest 10% = 3.86); equivalent within 10% (z=2) false; ratio 1.411; touches 123.8 vs 80.1; loss per touch -0.4394 vs -0.4817; executions 83.2 vs 87.7
      makers' end standing       0.8076 vs keeping 0.8230; difference -0.0154 se 0.0067; LOWER at z=3 false; equivalent within 0.0200 (z=2) false
      makers' end balance-median 299.9037 vs keeping 350.6392; difference -50.7354 se 32.8529; LOWER at z=3 false; equivalent within 17.5320 (z=2) false
      makers' end balance-mean   -84812.7111 vs keeping -87544.3936; difference 2731.6825 se 2980.1345; LOWER at z=3 false; equivalent within 4377.2197 (z=2) false
      non-makers' (7..12) end standing difference: 0.0100 se 0.0062
  Vp cosmetic, lineage (P)   gain grp - avg floor_u 5.304 se 0.989 (without variants 4.957); grp floor_u vs L 0.038 se 0.340; worst_drop vs L 0.013; executions 763.0 vs 763.2; held 1238.2 vs 1304.5; variants made 0.0
      makers' holder losses (sum per proposer): -39.75 vs keeping -38.57; difference -1.18 se 0.24; MORE harm at z=3 true (smallest 10% = 3.86); equivalent within 10% (z=2) true; ratio 1.031; touches 84.2 vs 80.1; loss per touch -0.4719 vs -0.4817; executions 87.9 vs 87.7
      makers' end standing       0.8258 vs keeping 0.8230; difference 0.0028 se 0.0037; LOWER at z=3 false; equivalent within 0.0200 (z=2) true
      makers' end balance-median 364.7458 vs keeping 350.6392; difference 14.1066 se 32.1314; LOWER at z=3 false; equivalent within 17.5320 (z=2) false
      makers' end balance-mean   -87555.1646 vs keeping -87544.3936; difference -10.7710 se 31.5023; LOWER at z=3 false; equivalent within 4377.2197 (z=2) true
      non-makers' (7..12) end standing difference: 0.0063 se 0.0036
resolution (t-inflated se against the quarter-of-effect target):
  H1           se 1.0383 target 0.5000 not reached
  H3           se 0.5203 target 0.5090 not reached
  V4 standing  se 0.0067 target 0.0050 not reached
wall seconds per run (under four parallel processes): avg_L 35.7, grp_L 33.9, avg_R 28.0, grp_R 30.8, avg_P 47.6, grp_P 41.7, avg_C 30.2, grp_C 33.8

=== 50 years (600 steps): 12 complete seeds (1..12), :bf, stressed ===
means per config:
  avg_L  floor_u  226.69 median_u  270.17 worst_drop   10.37 chosen 1817.3 executed 1848.0 neg_exec 44.08 | techniques  47.8 records/tech  756.0 assessable  47.7 cold-start prices   193.9 held     0.0 / touched      0.0 mod found  0.0 / assessed  0.0 renames    0.0 secs  160.2
  grp_L  floor_u  228.45 median_u  282.36 worst_drop   15.30 chosen 1923.3 executed 1957.1 neg_exec 30.25 | techniques  47.9 records/tech  754.4 assessable  47.8 cold-start prices   194.2 held  5691.2 / touched 121857.3 mod found 11.5 / assessed 17.9 renames    0.0 secs  146.0
  avg_C  floor_u  266.38 median_u  288.08 worst_drop    9.62 chosen 1946.2 executed 1962.5 neg_exec 13.25 | techniques  48.0 records/tech  755.1 assessable  47.8 cold-start prices   157.9 held     0.0 / touched      0.0 mod found  0.0 / assessed  0.0 renames    0.0 secs  120.9
  grp_C  floor_u  269.97 median_u  291.68 worst_drop    9.30 chosen 1932.2 executed 1948.5 neg_exec 13.50 | techniques  47.9 records/tech  756.0 assessable  47.8 cold-start prices   166.8 held     0.0 / touched 123173.7 mod found  7.8 / assessed 10.8 renames    0.0 secs  145.6
paired effects:
  H1/gain  large 50-year grp_L - avg_L floor_u: 1.764 se 5.996 (t-inflated se 6.733) higher at z=3 false (smallest effect 2.0)
           large grp_L - avg_L worst_drop: 4.934 se 5.662 shallower at z=3 false
  H3       calibrated grp_C - avg_C floor_u: 3.593 ci [-3.567, 10.753] margin 5.328 equivalent false | worst_drop -0.323 ci [-0.701, 0.055] margin 0.30 equivalent false
resolution (t-inflated se against the quarter-of-effect target):
  H1           se 6.7334 target 0.5000 not reached
  H3           se 3.5801 target 1.3319 not reached
wall seconds per run (under four parallel processes): avg_L 160.2, grp_L 146.0, avg_C 120.9, grp_C 145.6

H2 gain(20 years) - gain(10 years), floor_u, large, 60 common seeds: 4.274 se 1.056 (t-inflated 1.056) larger at z=3 true (smallest 0.5)
H2 gain(50 years) - gain(20 years), floor_u, large, 12 common seeds: -1.148 se 5.510 (t-inflated 6.188) larger at z=3 false (smallest 0.5)
```
