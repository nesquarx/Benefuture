# Lineage by fingerprint in the coupled world (SG8, 8.214)

Design and predictions: header of [lineage.jl](../lineage.jl) and [lineage_ablate.jl](../lineage_ablate.jl), committed before the runs. Stressed coupled `:bf`, `:group`, large sign-reversing modifiers, makers proposers 1 to 6 with a variant every 8 executions, paired seeds, z = 3. Holder loss: per seed, the makers' mean summed understanding losses on the harmful modifier's holders (more negative is more harm). Linux, two processes. Run at the build of the commit that adds this file.

## Readings

```
=== 10 years: 60 complete seeds (1..60), :bf, stressed, :group ===
  L makers' holder loss   -29.93 touches   59.91 execs   44.1 variants   0.0 | executed  363.8 held   325.6 touched  21971.4 cold-start prices   156.7 | floor_u   40.34 floor_h   40.65 worst_drop  15.84 (n 60, 13.5 s)
  F makers' holder loss   -31.33 touches   63.43 execs   43.6 variants   3.4 | executed  363.6 held   266.2 touched  21936.5 cold-start prices   157.7 | floor_u   40.20 floor_h   40.33 worst_drop  15.81 (n 60, 9.6 s)
  H makers' holder loss   -38.68 touches   79.19 execs   43.4 variants   3.5 | executed  371.8 held   396.8 touched  22117.8 cold-start prices   150.0 | floor_u   41.32 floor_h   41.73 worst_drop   3.54 (n 6, 7.7 s)
  C makers' holder loss   -33.26 touches   70.35 execs   43.1 variants   3.3 | executed  358.3 held   161.0 touched  20511.3 cold-start prices   225.3 | floor_u   39.75 floor_h   39.87 worst_drop  16.04 (n 60, 8.8 s)
  W makers' holder loss   -33.40 touches   69.20 execs   42.4 variants   3.2 | executed  354.8 held   267.1 touched  21958.2 cold-start prices   157.2 | floor_u   39.09 floor_h   39.08 worst_drop  15.75 (n 60, 9.4 s)
  D makers' holder loss   -33.75 touches   71.48 execs   43.3 variants   3.3 | executed  358.0 held   156.9 touched  21863.8 cold-start prices   159.1 | floor_u   40.16 floor_h   39.97 worst_drop  15.91 (n 60, 9.2 s)
  K makers' holder loss   -33.63 touches   70.93 execs   43.6 variants   3.3 | executed  360.5 held   153.2 touched  20522.8 cold-start prices   225.5 | floor_u   40.34 floor_h   40.39 worst_drop  15.95 (n 60, 9.1 s)
  G makers' holder loss   -33.26 touches   70.35 execs   43.1 variants   3.3 | executed  358.3 held   161.0 touched  20511.3 cold-start prices   225.3 | floor_u   39.75 floor_h   39.87 worst_drop  16.04 (n 60, 9.1 s)
  F - L loss   -1.395 se 0.448 (t-inflated 0.448) ci [-2.739, -0.051] | less harm at z=3 false, more harm true, equivalent within 10% (2.99) true | floor_u -0.140 se 0.483
  C - L loss   -3.328 se 0.565 (t-inflated 0.565) ci [-5.022, -1.634] | less harm at z=3 false, more harm true, equivalent within 10% (2.99) false | floor_u -0.587 se 0.570
  D - L loss   -3.814 se 0.643 (t-inflated 0.643) ci [-5.743, -1.886] | less harm at z=3 false, more harm true, equivalent within 10% (2.99) false | floor_u -0.184 se 0.529
  W - L loss   -3.469 se 0.527 (t-inflated 0.527) ci [-5.049, -1.889] | less harm at z=3 false, more harm true, equivalent within 10% (2.99) false | floor_u -1.246 se 0.628
  K - L loss   -3.695 se 0.547 (t-inflated 0.547) ci [-5.336, -2.054] | less harm at z=3 false, more harm true, equivalent within 10% (2.99) false | floor_u -0.004 se 0.342
  G - L loss   -3.328 se 0.565 (t-inflated 0.565) ci [-5.022, -1.634] | less harm at z=3 false, more harm true, equivalent within 10% (2.99) false | floor_u -0.587 se 0.570
  D - W loss   -0.345 se 0.734 (t-inflated 0.734) ci [-2.546, 1.855] | less harm at z=3 false, more harm false, equivalent within 10% (2.99) true | floor_u 1.062 se 0.633
  W - K loss    0.226 se 0.615 (t-inflated 0.615) ci [-1.620, 2.072] | less harm at z=3 false, more harm false, equivalent within 10% (2.99) true | floor_u -1.241 se 0.619
  D - K loss   -0.119 se 0.617 (t-inflated 0.617) ci [-1.971, 1.732] | less harm at z=3 false, more harm false, equivalent within 10% (2.99) true | floor_u -0.180 se 0.450
  S3 hidden parent bit-identical to declared (all columns but run time): true over 6 seeds
=== 20 years: 30 complete seeds (1..30), :bf, stressed, :group ===
  L makers' holder loss   -36.83 touches   76.84 execs   88.3 variants   0.0 | executed  762.3 held  1272.0 touched  46475.3 cold-start prices   187.9 | floor_u   88.10 floor_h   88.01 worst_drop  11.53 (n 30, 35.7 s)
  F makers' holder loss   -40.55 touches   85.51 execs   86.3 variants   8.5 | executed  757.8 held  1082.3 touched  46491.6 cold-start prices   191.2 | floor_u   87.74 floor_h   87.58 worst_drop  11.65 (n 30, 27.6 s)
  H makers' holder loss   -47.95 touches  105.89 execs   84.1 variants   8.3 | executed  756.3 held  1142.0 touched  47131.7 cold-start prices   160.7 | floor_u   90.72 floor_h   89.78 worst_drop   3.34 (n 6, 27.7 s)
  C makers' holder loss   -52.82 touches  120.78 execs   83.5 variants   8.1 | executed  742.5 held   558.5 touched  42582.1 cold-start prices   371.3 | floor_u   86.49 floor_h   86.85 worst_drop  11.69 (n 30, 26.4 s)
  W makers' holder loss   -53.70 touches  124.23 execs   86.1 variants   8.4 | executed  751.0 held   943.4 touched  46320.7 cold-start prices   190.7 | floor_u   85.78 floor_h   85.73 worst_drop  11.98 (n 30, 27.6 s)
  D makers' holder loss   -54.40 touches  124.88 execs   84.5 variants   8.4 | executed  743.3 held   524.6 touched  46529.7 cold-start prices   187.1 | floor_u   87.07 floor_h   87.31 worst_drop  11.61 (n 30, 26.5 s)
  K makers' holder loss   -52.80 touches  120.85 execs   84.8 variants   8.3 | executed  748.2 held   549.6 touched  42591.0 cold-start prices   368.9 | floor_u   86.99 floor_h   87.11 worst_drop  11.88 (n 30, 26.4 s)
  G makers' holder loss   -52.82 touches  120.78 execs   83.5 variants   8.1 | executed  742.5 held   558.5 touched  42582.1 cold-start prices   371.3 | floor_u   86.49 floor_h   86.85 worst_drop  11.69 (n 30, 25.1 s)
  F - L loss   -3.720 se 1.057 (t-inflated 1.103) ci [-7.030, -0.410] | less harm at z=3 false, more harm true, equivalent within 10% (3.68) false | floor_u -0.368 se 0.872
  C - L loss  -15.993 se 2.116 (t-inflated 2.208) ci [-22.618, -9.369] | less harm at z=3 false, more harm true, equivalent within 10% (3.68) false | floor_u -1.616 se 0.950
  D - L loss  -17.567 se 2.054 (t-inflated 2.143) ci [-23.997, -11.138] | less harm at z=3 false, more harm true, equivalent within 10% (3.68) false | floor_u -1.032 se 1.044
  W - L loss  -16.867 se 1.781 (t-inflated 1.858) ci [-22.442, -11.293] | less harm at z=3 false, more harm true, equivalent within 10% (3.68) false | floor_u -2.324 se 0.972
  K - L loss  -15.974 se 1.999 (t-inflated 2.086) ci [-22.231, -9.716] | less harm at z=3 false, more harm true, equivalent within 10% (3.68) false | floor_u -1.110 se 0.848
  G - L loss  -15.993 se 2.116 (t-inflated 2.208) ci [-22.618, -9.369] | less harm at z=3 false, more harm true, equivalent within 10% (3.68) false | floor_u -1.616 se 0.950
  D - W loss   -0.700 se 1.554 (t-inflated 1.621) ci [-5.563, 4.163] | less harm at z=3 false, more harm false, equivalent within 10% (3.68) false | floor_u 1.292 se 0.998
  W - K loss   -0.894 se 1.810 (t-inflated 1.889) ci [-6.560, 4.773] | less harm at z=3 false, more harm false, equivalent within 10% (3.68) false | floor_u -1.214 se 0.969
  D - K loss   -1.593 se 1.192 (t-inflated 1.244) ci [-5.324, 2.138] | less harm at z=3 false, more harm false, equivalent within 10% (3.68) false | floor_u 0.078 se 0.718
  S3 hidden parent bit-identical to declared (all columns but run time): true over 6 seeds

ablation, 60 paired seeds, 10 years; held-out beings U 308.4 V 171.88333333333333
  U - L loss -0.511 se 0.140 ci [-0.930, -0.091] more harm at z=3 true equivalent within 10% (2.99) true
  V - L loss -3.171 se 0.563 ci [-4.860, -1.483] more harm at z=3 true equivalent within 10% (2.99) false
  V - U loss -2.661 se 0.587 ci [-4.422, -0.899] more harm at z=3 true equivalent within 10% (2.99) false
```
