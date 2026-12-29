# Long-Horizon & Century Simulation Report

- **Commit**: `34e52c3c699bcd07022fcddc302dc8e2df7d8810`
- **Consolidation**: Sharded parallel execution merged via statistical pooling
- **Significance Standard**: Pre-stated `z = 2.0` (`z = 3.0` for README/BACKPROPAGATION).

| Suite | Metric | Mean A | Mean B | Paired Diff ± SE | `z` | 95% CI |
|---|---|---|---|---|---|---|
| `10yr_coupled` | `floor_u_bf_vs_sq_stressed` | 108.9125 | 79.3209 | +29.5917 ± 2.2384 | +13.22 | [25.2044, 33.9790] |
| `10yr_coupled` | `floor_h_bf_vs_sq_stressed` | 107.4119 | 78.7482 | +28.6637 ± 2.5468 | +11.25 | [23.6719, 33.6554] |
| `10yr_coupled` | `median_u_bf_vs_sq_stressed` | 125.6368 | 95.8659 | +29.7709 ± 2.4371 | +12.22 | [24.9942, 34.5475] |
| `10yr_coupled` | `median_h_bf_vs_sq_stressed` | 125.6727 | 95.0731 | +30.5996 ± 2.4765 | +12.36 | [25.7457, 35.4535] |
| `10yr_coupled` | `worst_drop_bf_vs_sq_stressed` | 6.3874 | 14.0886 | -7.7012 ± 5.8751 | -1.31 | [-19.2164, 3.8140] |
| `10yr_coupled` | `gov_acc_bf_vs_sq_stressed` | 0.9927 | 0.9965 | -0.0038 ± 0.0034 | -1.13 | [-0.0105, 0.0028] |
| `10yr_coupled` | `floor_u_bf_vs_sq_unstressed` | 111.8391 | 79.8058 | +32.0333 ± 2.6370 | +12.15 | [26.8649, 37.2018] |
| `10yr_coupled` | `floor_h_bf_vs_sq_unstressed` | 110.3680 | 80.4077 | +29.9602 ± 1.6277 | +18.41 | [26.7700, 33.1505] |
| `10yr_coupled` | `median_u_bf_vs_sq_unstressed` | 129.6588 | 95.0373 | +34.6215 ± 2.3421 | +14.78 | [30.0309, 39.2121] |
| `10yr_coupled` | `median_h_bf_vs_sq_unstressed` | 127.7681 | 95.3944 | +32.3737 ± 1.1768 | +27.51 | [30.0673, 34.6802] |
| `10yr_coupled` | `worst_drop_bf_vs_sq_unstressed` | 5.4511 | 4.6610 | +0.7900 ± 0.7964 | +0.99 | [-0.7709, 2.3509] |
| `10yr_coupled` | `gov_acc_bf_vs_sq_unstressed` | 0.9927 | 0.9965 | -0.0038 ± 0.0034 | -1.13 | [-0.0105, 0.0028] |
| `10yr_coupled` | `floor_u_stressed_vs_unstressed_bf` | 108.9125 | 111.8391 | -2.9265 ± 2.1316 | -1.37 | [-7.1045, 1.2514] |
| `10yr_coupled` | `floor_h_stressed_vs_unstressed_bf` | 107.4119 | 110.3680 | -2.9561 ± 1.1765 | -2.51 | [-5.2620, -0.6502] |
| `10yr_coupled` | `median_u_stressed_vs_unstressed_bf` | 125.6368 | 129.6588 | -4.0220 ± 1.5155 | -2.65 | [-6.9924, -1.0517] |
| `10yr_coupled` | `median_h_stressed_vs_unstressed_bf` | 125.6727 | 127.7681 | -2.0954 ± 1.5123 | -1.39 | [-5.0596, 0.8688] |
| `10yr_coupled` | `worst_drop_stressed_vs_unstressed_bf` | 6.3874 | 5.4511 | +0.9363 ± 0.7008 | +1.34 | [-0.4373, 2.3099] |
| `10yr_coupled` | `gov_acc_stressed_vs_unstressed_bf` | 0.9927 | 0.9927 | +0.0000 ± 0.0000 | +0.00 | [0.0000, 0.0000] |
| `10yr_coupled` | `floor_u_stressed_vs_unstressed_sq` | 79.3209 | 79.8058 | -0.4849 ± 2.1224 | -0.23 | [-4.6448, 3.6750] |
| `10yr_coupled` | `floor_h_stressed_vs_unstressed_sq` | 78.7482 | 80.4077 | -1.6595 ± 3.2800 | -0.51 | [-8.0884, 4.7694] |
| `10yr_coupled` | `median_u_stressed_vs_unstressed_sq` | 95.8659 | 95.0373 | +0.8286 ± 2.1514 | +0.39 | [-3.3882, 5.0454] |
| `10yr_coupled` | `median_h_stressed_vs_unstressed_sq` | 95.0731 | 95.3944 | -0.3213 ± 2.5794 | -0.12 | [-5.3769, 4.7344] |
| `10yr_coupled` | `worst_drop_stressed_vs_unstressed_sq` | 14.0886 | 4.6610 | +9.4275 ± 6.2165 | +1.52 | [-2.7569, 21.6119] |
| `10yr_coupled` | `gov_acc_stressed_vs_unstressed_sq` | 0.9965 | 0.9965 | +0.0000 ± 0.0000 | +0.00 | [0.0000, 0.0000] |
| `20yr_coupled_gov` | `floor_u_bf_vs_sq_stressed` | 236.3003 | 198.3528 | +37.9475 ± 6.1041 | +6.22 | [25.9834, 49.9116] |
| `20yr_coupled_gov` | `floor_h_bf_vs_sq_stressed` | 234.8326 | 197.5262 | +37.3064 ± 4.6237 | +8.07 | [28.2438, 46.3689] |
| `20yr_coupled_gov` | `median_u_bf_vs_sq_stressed` | 265.5735 | 223.4277 | +42.1458 ± 5.7326 | +7.35 | [30.9099, 53.3817] |
| `20yr_coupled_gov` | `median_h_bf_vs_sq_stressed` | 262.6991 | 223.2801 | +39.4189 ± 5.9251 | +6.65 | [27.8058, 51.0321] |
| `20yr_coupled_gov` | `worst_drop_bf_vs_sq_stressed` | 6.9823 | 49.1679 | -42.1856 ± 13.6800 | -3.08 | [-68.9984, -15.3729] |
| `20yr_coupled_gov` | `gov_acc_bf_vs_sq_stressed` | 0.9914 | 0.9888 | +0.0026 ± 0.0010 | +2.60 | [0.0006, 0.0046] |
| `20yr_coupled_gov` | `floor_u_bf_vs_sq_unstressed` | 241.9734 | 207.8509 | +34.1225 ± 3.0871 | +11.05 | [28.0718, 40.1731] |
| `20yr_coupled_gov` | `floor_h_bf_vs_sq_unstressed` | 238.9730 | 209.0902 | +29.8828 ± 4.0337 | +7.41 | [21.9768, 37.7888] |
| `20yr_coupled_gov` | `median_u_bf_vs_sq_unstressed` | 269.0400 | 234.0594 | +34.9806 ± 4.4536 | +7.85 | [26.2516, 43.7096] |
| `20yr_coupled_gov` | `median_h_bf_vs_sq_unstressed` | 266.9612 | 230.9850 | +35.9763 ± 4.7488 | +7.58 | [26.6685, 45.2840] |
| `20yr_coupled_gov` | `worst_drop_bf_vs_sq_unstressed` | 7.4083 | 5.8725 | +1.5359 ± 1.2200 | +1.26 | [-0.8553, 3.9270] |
| `20yr_coupled_gov` | `gov_acc_bf_vs_sq_unstressed` | 0.9916 | 0.9890 | +0.0026 ± 0.0010 | +2.52 | [0.0006, 0.0046] |
| `20yr_coupled_gov` | `floor_u_stressed_vs_unstressed_bf` | 236.3003 | 241.9734 | -5.6731 ± 1.9099 | -2.97 | [-9.4165, -1.9297] |
| `20yr_coupled_gov` | `floor_h_stressed_vs_unstressed_bf` | 234.8326 | 238.9730 | -4.1405 ± 1.3872 | -2.98 | [-6.8594, -1.4215] |
| `20yr_coupled_gov` | `median_u_stressed_vs_unstressed_bf` | 265.5735 | 269.0400 | -3.4665 ± 2.4979 | -1.39 | [-8.3625, 1.4294] |
| `20yr_coupled_gov` | `median_h_stressed_vs_unstressed_bf` | 262.6991 | 266.9612 | -4.2621 ± 1.3195 | -3.23 | [-6.8483, -1.6760] |
| `20yr_coupled_gov` | `worst_drop_stressed_vs_unstressed_bf` | 6.9823 | 7.4083 | -0.4261 ± 0.2306 | -1.85 | [-0.8780, 0.0258] |
| `20yr_coupled_gov` | `gov_acc_stressed_vs_unstressed_bf` | 0.9914 | 0.9916 | -0.0002 ± 0.0002 | -1.00 | [-0.0007, 0.0002] |
| `20yr_coupled_gov` | `floor_u_stressed_vs_unstressed_sq` | 198.3528 | 207.8509 | -9.4981 ± 5.1132 | -1.86 | [-19.5200, 0.5237] |
| `20yr_coupled_gov` | `floor_h_stressed_vs_unstressed_sq` | 197.5262 | 209.0902 | -11.5641 ± 6.1980 | -1.87 | [-23.7121, 0.5840] |
| `20yr_coupled_gov` | `median_u_stressed_vs_unstressed_sq` | 223.4277 | 234.0594 | -10.6317 ± 5.3136 | -2.00 | [-21.0463, -0.2171] |
| `20yr_coupled_gov` | `median_h_stressed_vs_unstressed_sq` | 223.2801 | 230.9850 | -7.7048 ± 5.3095 | -1.45 | [-18.1114, 2.7017] |
| `20yr_coupled_gov` | `worst_drop_stressed_vs_unstressed_sq` | 49.1679 | 5.8725 | +43.2954 ± 14.2224 | +3.04 | [15.4195, 71.1713] |
| `20yr_coupled_gov` | `gov_acc_stressed_vs_unstressed_sq` | 0.9888 | 0.9890 | -0.0003 ± 0.0003 | -1.00 | [-0.0007, 0.0002] |
| `100yr_century` | `floor_u_bf_vs_sq_stressed` | 1308.2739 | 988.1706 | +320.1033 ± 179.4098 | +1.78 | [-31.5398, 671.7465] |
| `100yr_century` | `floor_h_bf_vs_sq_stressed` | 1300.7541 | 984.6061 | +316.1480 ± 182.0113 | +1.74 | [-40.5941, 672.8901] |
| `100yr_century` | `median_u_bf_vs_sq_stressed` | 1371.2527 | 1038.7901 | +332.4626 ± 186.0044 | +1.79 | [-32.1060, 697.0312] |
| `100yr_century` | `median_h_bf_vs_sq_stressed` | 1361.3638 | 1034.2735 | +327.0903 ± 187.6858 | +1.74 | [-40.7740, 694.9545] |
| `100yr_century` | `worst_drop_bf_vs_sq_stressed` | 28.5439 | 16.7794 | +11.7646 ± 12.6617 | +0.93 | [-13.0524, 36.5816] |
| `100yr_century` | `gov_acc_bf_vs_sq_stressed` | 0.9899 | 0.9870 | +0.0028 ± 0.0013 | +2.17 | [0.0003, 0.0054] |
| `100yr_century` | `floor_u_bf_vs_sq_unstressed` | 1312.3977 | 981.1997 | +331.1980 ± 173.4874 | +1.91 | [-8.8374, 671.2334] |
| `100yr_century` | `floor_h_bf_vs_sq_unstressed` | 1306.7166 | 973.5791 | +333.1375 ± 172.5138 | +1.93 | [-4.9896, 671.2646] |
| `100yr_century` | `median_u_bf_vs_sq_unstressed` | 1376.7473 | 1030.3752 | +346.3721 ± 179.1398 | +1.93 | [-4.7420, 697.4861] |
| `100yr_century` | `median_h_bf_vs_sq_unstressed` | 1366.8451 | 1026.6316 | +340.2135 ± 178.7913 | +1.90 | [-10.2175, 690.6444] |
| `100yr_century` | `worst_drop_bf_vs_sq_unstressed` | 9.5373 | 6.3580 | +3.1793 ± 0.6783 | +4.69 | [1.8498, 4.5088] |
| `100yr_century` | `gov_acc_bf_vs_sq_unstressed` | 0.9905 | 0.9872 | +0.0032 ± 0.0015 | +2.11 | [0.0002, 0.0063] |
| `100yr_century` | `floor_u_stressed_vs_unstressed_bf` | 1308.2739 | 1312.3977 | -4.1238 ± 9.3485 | -0.44 | [-22.4468, 14.1993] |
| `100yr_century` | `floor_h_stressed_vs_unstressed_bf` | 1300.7541 | 1306.7166 | -5.9626 ± 10.9525 | -0.54 | [-27.4295, 15.5043] |
| `100yr_century` | `median_u_stressed_vs_unstressed_bf` | 1371.2527 | 1376.7473 | -5.4946 ± 9.2679 | -0.59 | [-23.6597, 12.6705] |
| `100yr_century` | `median_h_stressed_vs_unstressed_bf` | 1361.3638 | 1366.8451 | -5.4813 ± 10.5407 | -0.52 | [-26.1410, 15.1785] |
| `100yr_century` | `worst_drop_stressed_vs_unstressed_bf` | 28.5439 | 9.5373 | +19.0066 ± 8.8779 | +2.14 | [1.6059, 36.4073] |
| `100yr_century` | `gov_acc_stressed_vs_unstressed_bf` | 0.9899 | 0.9905 | -0.0006 ± 0.0006 | -1.01 | [-0.0019, 0.0006] |
| `100yr_century` | `floor_u_stressed_vs_unstressed_sq` | 988.1706 | 981.1997 | +6.9709 ± 4.0450 | +1.72 | [-0.9573, 14.8991] |
| `100yr_century` | `floor_h_stressed_vs_unstressed_sq` | 984.6061 | 973.5791 | +11.0270 ± 6.4272 | +1.72 | [-1.5703, 23.6242] |
| `100yr_century` | `median_u_stressed_vs_unstressed_sq` | 1038.7901 | 1030.3752 | +8.4149 ± 4.0707 | +2.07 | [0.4363, 16.3935] |
| `100yr_century` | `median_h_stressed_vs_unstressed_sq` | 1034.2735 | 1026.6316 | +7.6419 ± 5.3160 | +1.44 | [-2.7774, 18.0613] |
| `100yr_century` | `worst_drop_stressed_vs_unstressed_sq` | 16.7794 | 6.3580 | +10.4213 ± 5.5255 | +1.89 | [-0.4087, 21.2514] |
| `100yr_century` | `gov_acc_stressed_vs_unstressed_sq` | 0.9870 | 0.9872 | -0.0002 ± 0.0007 | -0.28 | [-0.0017, 0.0013] |
| `open_885_better_models` | `takeover_count_decay_vs_window` | 2.5000 | 2.8750 | -0.3750 ± 0.4978 | -0.75 | [-1.3506, 0.6006] |
| `open_885_better_models` | `own_share_decay_vs_window` | 0.6791 | 0.6122 | +0.0670 ± 0.0420 | +1.60 | [-0.0153, 0.1492] |
| `open_885_better_models` | `floor_u_decay_vs_window` | 517.6666 | 525.4925 | -7.8259 ± 4.9604 | -1.58 | [-17.5482, 1.8965] |
