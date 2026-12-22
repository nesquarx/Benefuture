# SG4: dependence of the coupled world on per-being foresight (8.208)

Design and predictions: header of [`sim/battery/foresight.jl`](../foresight.jl). Build `68a2ec46` (the simulation sources are unchanged since the design commit). Paired seeds, foresight 0 and 0.5 against 1, 10-year coupled world (120 steps), arms `:bf` and `:status_quo`. Raw rows: one line per seed, arm, foresight in `sim/battery/state/` (not tracked); rerun with the commands in the header.

## Stressed world, seeds 1..120 (the measurement)
```
seeds: 120 (1..120), 10-year coupled world, stressed, 120 steps

means per arm (foresight 1 / 0.5 / 0):
  bf          floor_u        52.078     50.026     48.691
  bf          floor_h        52.189     50.009     48.723
  bf          median_u       65.100     63.557     62.443
  bf          median_h       65.118     63.608     62.526
  bf          peak_u         96.181     94.468     91.379
  bf          worst_drop     13.493     13.474     13.657
  bf          chosen        341.142    343.283    342.642
  bf          executed      361.292    364.292    366.425
  bf          neg_exec        6.608      8.950      9.950
  bf          neg_mass     2393.946    880.282   2696.173
  status_quo  floor_u        37.070     36.306     35.988
  status_quo  floor_h        37.170     36.069     35.600
  status_quo  median_u       49.857     49.561     49.533
  status_quo  median_h       49.434     49.310     49.325
  status_quo  peak_u         77.062     76.355     74.861
  status_quo  worst_drop     26.701     27.351     27.363
  status_quo  chosen        261.192    269.942    272.025
  status_quo  executed      319.183    324.733    325.575
  status_quo  neg_exec        4.225      5.833      6.908
  status_quo  neg_mass      856.015   1066.091    308.143

paired differences, foresight 0 minus 1 (mean, se, n, z-effect read):
  bf          floor_u        -3.387  se    0.377  t-inflated se    0.377
  bf          floor_h        -3.466  se    0.360  t-inflated se    0.360
  bf          median_u       -2.658  se    0.392  t-inflated se    0.392
  bf          median_h       -2.592  se    0.362  t-inflated se    0.362
  bf          peak_u         -4.802  se    0.825  t-inflated se    0.825
  bf          worst_drop      0.163  se    0.122  t-inflated se    0.122
  bf          chosen          1.500  se    2.775  t-inflated se    2.775
  bf          executed        5.133  se    2.183  t-inflated se    2.183
  bf          neg_exec        3.342  se    0.353  t-inflated se    0.353
  bf          neg_mass      302.228  se 1531.734  t-inflated se 1531.734
  status_quo  floor_u        -1.082  se    0.572  t-inflated se    0.572
  status_quo  floor_h        -1.570  se    0.564  t-inflated se    0.564
  status_quo  median_u       -0.325  se    0.622  t-inflated se    0.622
  status_quo  median_h       -0.109  se    0.620  t-inflated se    0.620
  status_quo  peak_u         -2.200  se    0.972  t-inflated se    0.972
  status_quo  worst_drop      0.663  se    0.364  t-inflated se    0.364
  status_quo  chosen         10.833  se    5.294  t-inflated se    5.294
  status_quo  executed        6.392  se    4.000  t-inflated se    4.000
  status_quo  neg_exec        2.683  se    0.296  t-inflated se    0.296
  status_quo  neg_mass     -547.871  se  404.768  t-inflated se  404.768

paired differences, foresight 0.5 minus 1 (dose check):
  bf          floor_u        -2.052  se    0.287
  bf          median_u       -1.543  se    0.303
  bf          worst_drop     -0.020  se    0.103
  bf          chosen          2.142  se    2.226
  status_quo  floor_u        -0.764  se    0.600
  status_quo  median_u       -0.297  se    0.625
  status_quo  worst_drop      0.651  se    0.716
  status_quo  chosen          8.750  se    5.787

verdicts:
  bf          P2 worst_drop deeper: mean 0.163 se 0.122 significant(z=3) false | P3 floor_u lower: mean -3.387 se 0.377 significant true | P4 median_u: mean -2.658 ci [-3.441, -1.874] margin 1.302 equivalent false
  status_quo  P2 worst_drop deeper: mean 0.663 se 0.364 significant(z=3) false | P3 floor_u lower: mean -1.082 se 0.572 significant false | P4 median_u: mean -0.325 ci [-1.568, 0.919] margin 0.997 equivalent false
  P5 bf - sq floor_u at foresight 0: mean 12.704 se 0.743 significant(z=3) true   (at foresight 1: mean 15.008 se 0.791)

resolution (t-inflated se against the quarter-of-effect target):
  P2 bf  se 0.122 target 0.075 not reached
  P3 bf  se 0.377 target 0.500 reached
  P5     se 0.743 target 0.500 not reached
  P4 bf  se 0.392 target 0.326 not reached
```

## Ablation 1: unstressed world, seeds 1..60
```
seeds: 60 (1..60), 10-year coupled world, unstressed, 120 steps

means per arm (foresight 1 / 0.5 / 0):
  bf          floor_u        53.525     51.393     49.797
  bf          floor_h        53.521     51.096     49.802
  bf          median_u       66.311     64.159     63.000
  bf          median_h       65.340     63.907     62.939
  bf          peak_u         97.227     94.423     91.076
  bf          worst_drop      4.224      4.459      4.385
  bf          chosen        343.850    346.767    345.867
  bf          executed      362.967    368.367    367.850
  bf          neg_exec        6.233      8.967     10.067
  bf          neg_mass     2069.646   5290.625   1415.278
  status_quo  floor_u        42.279     39.646     38.924
  status_quo  floor_h        42.288     39.493     38.765
  status_quo  median_u       53.024     51.037     50.340
  status_quo  median_h       52.958     50.878     50.027
  status_quo  peak_u         80.547     76.930     74.964
  status_quo  worst_drop      4.284      4.279      4.283
  status_quo  chosen        273.450    265.950    263.850
  status_quo  executed      328.900    322.033    319.900
  status_quo  neg_exec        3.667      6.500      6.717
  status_quo  neg_mass     1112.016    366.807    407.735

paired differences, foresight 0 minus 1 (mean, se, n, z-effect read):
  bf          floor_u        -3.729  se    0.498  t-inflated se    0.498
  bf          floor_h        -3.719  se    0.489  t-inflated se    0.489
  bf          median_u       -3.311  se    0.477  t-inflated se    0.477
  bf          median_h       -2.401  se    0.458  t-inflated se    0.458
  bf          peak_u         -6.151  se    1.346  t-inflated se    1.346
  bf          worst_drop      0.161  se    0.166  t-inflated se    0.166
  bf          chosen          2.017  se    2.289  t-inflated se    2.289
  bf          executed        4.883  se    1.924  t-inflated se    1.924
  bf          neg_exec        3.833  se    0.488  t-inflated se    0.488
  bf          neg_mass     -654.369  se 1133.155  t-inflated se 1133.155
  status_quo  floor_u        -3.356  se    0.603  t-inflated se    0.603
  status_quo  floor_h        -3.523  se    0.608  t-inflated se    0.608
  status_quo  median_u       -2.684  se    0.735  t-inflated se    0.735
  status_quo  median_h       -2.931  se    0.659  t-inflated se    0.659
  status_quo  peak_u         -5.583  se    1.317  t-inflated se    1.317
  status_quo  worst_drop     -0.001  se    0.160  t-inflated se    0.160
  status_quo  chosen         -9.600  se    6.315  t-inflated se    6.315
  status_quo  executed       -9.000  se    4.940  t-inflated se    4.940
  status_quo  neg_exec        3.050  se    0.457  t-inflated se    0.457
  status_quo  neg_mass     -704.280  se  504.314  t-inflated se  504.314

paired differences, foresight 0.5 minus 1 (dose check):
  bf          floor_u        -2.132  se    0.417
  bf          median_u       -2.152  se    0.389
  bf          worst_drop      0.235  se    0.120
  bf          chosen          2.917  se    2.735
  status_quo  floor_u        -2.633  se    0.598
  status_quo  median_u       -1.987  se    0.665
  status_quo  worst_drop     -0.005  se    0.163
  status_quo  chosen         -7.500  se    4.941

verdicts:
  bf          P2 worst_drop deeper: mean 0.161 se 0.166 significant(z=3) false | P3 floor_u lower: mean -3.729 se 0.498 significant true | P4 median_u: mean -3.311 ci [-4.265, -2.356] margin 1.326 equivalent false
  status_quo  P2 worst_drop deeper: mean -0.001 se 0.160 significant(z=3) false | P3 floor_u lower: mean -3.356 se 0.603 significant true | P4 median_u: mean -2.684 ci [-4.153, -1.214] margin 1.060 equivalent false
  P5 bf - sq floor_u at foresight 0: mean 10.873 se 0.897 significant(z=3) true   (at foresight 1: mean 11.246 se 0.743)

resolution (t-inflated se against the quarter-of-effect target):
  P2 bf  se 0.166 target 0.075 not reached
  P3 bf  se 0.498 target 0.500 reached
  P5     se 0.897 target 0.500 not reached
  P4 bf  se 0.477 target 0.332 not reached
```

## Ablation 2: unstressed, hazard and side-effect hits off, seeds 1..40
```
seeds: 40 (1..40), 10-year coupled world, unstressed no hazards, 120 steps

means per arm (foresight 1 / 0.5 / 0):
  bf          floor_u        53.859     51.597     50.625
  bf          floor_h        53.647     50.876     50.448
  bf          median_u       66.098     63.980     63.580
  bf          median_h       65.823     63.856     63.404
  bf          peak_u         99.036     94.389     91.061
  bf          worst_drop      3.874      3.951      4.169
  bf          chosen        344.800    348.425    344.950
  bf          executed      363.500    370.425    368.575
  bf          neg_exec        5.150      8.800      9.500
  bf          neg_mass      650.073    677.071    915.994
  status_quo  floor_u        43.313     42.398     42.090
  status_quo  floor_h        42.941     42.049     41.689
  status_quo  median_u       54.256     54.197     53.845
  status_quo  median_h       54.325     53.523     53.497
  status_quo  peak_u         82.456     80.316     77.862
  status_quo  worst_drop      3.453      3.656      3.630
  status_quo  chosen        287.475    288.500    288.250
  status_quo  executed      337.475    338.500    338.250
  status_quo  neg_exec        1.800      3.775      5.150
  status_quo  neg_mass        6.811     18.807     23.061

paired differences, foresight 0 minus 1 (mean, se, n, z-effect read):
  bf          floor_u        -3.235  se    0.528  t-inflated se    0.528
  bf          floor_h        -3.199  se    0.530  t-inflated se    0.530
  bf          median_u       -2.518  se    0.490  t-inflated se    0.490
  bf          median_h       -2.418  se    0.487  t-inflated se    0.487
  bf          peak_u         -7.975  se    1.376  t-inflated se    1.376
  bf          worst_drop      0.296  se    0.156  t-inflated se    0.156
  bf          chosen          0.150  se    3.450  t-inflated se    3.450
  bf          executed        5.075  se    2.616  t-inflated se    2.616
  bf          neg_exec        4.350  se    0.575  t-inflated se    0.575
  bf          neg_mass      265.921  se  379.616  t-inflated se  379.616
  status_quo  floor_u        -1.222  se    0.333  t-inflated se    0.333
  status_quo  floor_h        -1.252  se    0.346  t-inflated se    0.346
  status_quo  median_u       -0.410  se    0.362  t-inflated se    0.362
  status_quo  median_h       -0.828  se    0.336  t-inflated se    0.336
  status_quo  peak_u         -4.594  se    1.203  t-inflated se    1.203
  status_quo  worst_drop      0.177  se    0.095  t-inflated se    0.095
  status_quo  chosen          0.775  se    1.564  t-inflated se    1.564
  status_quo  executed        0.775  se    1.564  t-inflated se    1.564
  status_quo  neg_exec        3.350  se    0.445  t-inflated se    0.445
  status_quo  neg_mass       16.250  se    2.565  t-inflated se    2.565

paired differences, foresight 0.5 minus 1 (dose check):
  bf          floor_u        -2.262  se    0.461
  bf          median_u       -2.118  se    0.429
  bf          worst_drop      0.077  se    0.137
  bf          chosen          3.625  se    3.755
  status_quo  floor_u        -0.915  se    0.308
  status_quo  median_u       -0.059  se    0.347
  status_quo  worst_drop      0.203  se    0.099
  status_quo  chosen          1.025  se    1.748

verdicts:
  bf          P2 worst_drop deeper: mean 0.296 se 0.156 significant(z=3) false | P3 floor_u lower: mean -3.235 se 0.528 significant true | P4 median_u: mean -2.518 ci [-3.498, -1.538] margin 1.322 equivalent false
  status_quo  P2 worst_drop deeper: mean 0.177 se 0.095 significant(z=3) false | P3 floor_u lower: mean -1.222 se 0.333 significant true | P4 median_u: mean -0.410 ci [-1.133, 0.313] margin 1.085 equivalent false
  P5 bf - sq floor_u at foresight 0: mean 8.534 se 0.475 significant(z=3) true   (at foresight 1: mean 10.547 se 0.501)

resolution (t-inflated se against the quarter-of-effect target):
  P2 bf  se 0.156 target 0.075 not reached
  P3 bf  se 0.528 target 0.500 not reached
  P5     se 0.475 target 0.500 reached
  P4 bf  se 0.490 target 0.330 not reached
```
