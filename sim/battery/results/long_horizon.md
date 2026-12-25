# Long-Horizon & Century Simulation Report

- **Commit**: `6b3e41ef177eaf1c3140d71139c17349e4880b6d`
- **Consolidation**: Sharded parallel execution merged via statistical pooling
- **Significance Standard**: Pre-stated `z = 2.0` (`z = 3.0` for README/BACKPROPAGATION).

| Suite | Metric | Mean A | Mean B | Paired Diff ± SE | `z` | 95% CI |
|---|---|---|---|---|---|---|
| `10yr_coupled` | `floor_u_bf_vs_sq_stressed` | 107.2735 | 79.1102 | +28.1633 ± 2.6268 | +10.72 | [23.0147, 33.3119] |
| `10yr_coupled` | `floor_h_bf_vs_sq_stressed` | 106.4875 | 77.7050 | +28.7825 ± 1.9887 | +14.47 | [24.8847, 32.6803] |
| `10yr_coupled` | `median_u_bf_vs_sq_stressed` | 124.5162 | 94.8209 | +29.6952 ± 2.2828 | +13.01 | [25.2209, 34.1696] |
| `10yr_coupled` | `median_h_bf_vs_sq_stressed` | 124.1852 | 94.0160 | +30.1692 ± 1.5388 | +19.61 | [27.1531, 33.1853] |
| `10yr_coupled` | `worst_drop_bf_vs_sq_stressed` | 6.2768 | 17.5041 | -11.2273 ± 6.1843 | -1.82 | [-23.3484, 0.8939] |
| `10yr_coupled` | `gov_acc_bf_vs_sq_stressed` | 0.9599 | 0.9479 | +0.0120 ± 0.0126 | +0.95 | [-0.0128, 0.0367] |
| `10yr_coupled` | `floor_u_bf_vs_sq_unstressed` | 107.0334 | 82.2462 | +24.7872 ± 2.9711 | +8.34 | [18.9639, 30.6105] |
| `10yr_coupled` | `floor_h_bf_vs_sq_unstressed` | 105.4556 | 82.3723 | +23.0832 ± 2.4077 | +9.59 | [18.3642, 27.8023] |
| `10yr_coupled` | `median_u_bf_vs_sq_unstressed` | 125.7479 | 97.3777 | +28.3702 ± 3.0115 | +9.42 | [22.4677, 34.2728] |
| `10yr_coupled` | `median_h_bf_vs_sq_unstressed` | 124.2503 | 97.6954 | +26.5548 ± 2.9383 | +9.04 | [20.7958, 32.3139] |
| `10yr_coupled` | `worst_drop_bf_vs_sq_unstressed` | 5.7819 | 4.4213 | +1.3606 ± 0.8211 | +1.66 | [-0.2487, 2.9699] |
| `10yr_coupled` | `gov_acc_bf_vs_sq_unstressed` | 0.9599 | 0.9410 | +0.0189 ± 0.0109 | +1.74 | [-0.0024, 0.0403] |
| `10yr_coupled` | `floor_u_stressed_vs_unstressed_bf` | 107.2735 | 107.0334 | +0.2401 ± 1.6391 | +0.15 | [-2.9726, 3.4527] |
| `10yr_coupled` | `floor_h_stressed_vs_unstressed_bf` | 106.4875 | 105.4556 | +1.0320 ± 2.9231 | +0.35 | [-4.6973, 6.7613] |
| `10yr_coupled` | `median_u_stressed_vs_unstressed_bf` | 124.5162 | 125.7479 | -1.2317 ± 2.4077 | -0.51 | [-5.9508, 3.4873] |
| `10yr_coupled` | `median_h_stressed_vs_unstressed_bf` | 124.1852 | 124.2503 | -0.0650 ± 3.4930 | -0.02 | [-6.9112, 6.7811] |
| `10yr_coupled` | `worst_drop_stressed_vs_unstressed_bf` | 6.2768 | 5.7819 | +0.4949 ± 0.8873 | +0.56 | [-1.2443, 2.2341] |
| `10yr_coupled` | `gov_acc_stressed_vs_unstressed_bf` | 0.9599 | 0.9599 | -0.0000 ± 0.0045 | -0.00 | [-0.0087, 0.0087] |
| `10yr_coupled` | `floor_u_stressed_vs_unstressed_sq` | 79.1102 | 82.2462 | -3.1360 ± 1.7123 | -1.83 | [-6.4922, 0.2202] |
| `10yr_coupled` | `floor_h_stressed_vs_unstressed_sq` | 77.7050 | 82.3723 | -4.6673 ± 1.5271 | -3.06 | [-7.6604, -1.6741] |
| `10yr_coupled` | `median_u_stressed_vs_unstressed_sq` | 94.8209 | 97.3777 | -2.5567 ± 1.8618 | -1.37 | [-6.2058, 1.0924] |
| `10yr_coupled` | `median_h_stressed_vs_unstressed_sq` | 94.0160 | 97.6954 | -3.6794 ± 2.2327 | -1.65 | [-8.0554, 0.6966] |
| `10yr_coupled` | `worst_drop_stressed_vs_unstressed_sq` | 17.5041 | 4.4213 | +13.0828 ± 6.5086 | +2.01 | [0.3259, 25.8398] |
| `10yr_coupled` | `gov_acc_stressed_vs_unstressed_sq` | 0.9479 | 0.9410 | +0.0069 ± 0.0045 | +1.53 | [-0.0020, 0.0159] |
| `20yr_coupled_gov` | `floor_u_bf_vs_sq_stressed` | 228.5903 | 205.0987 | +23.4916 ± 4.6039 | +5.10 | [14.4679, 32.5153] |
| `20yr_coupled_gov` | `floor_h_bf_vs_sq_stressed` | 227.4711 | 205.5003 | +21.9709 ± 4.2697 | +5.15 | [13.6023, 30.3395] |
| `20yr_coupled_gov` | `median_u_bf_vs_sq_stressed` | 253.0875 | 231.6301 | +21.4574 ± 4.1932 | +5.12 | [13.2387, 29.6761] |
| `20yr_coupled_gov` | `median_h_bf_vs_sq_stressed` | 251.1668 | 232.0045 | +19.1623 ± 4.0331 | +4.75 | [11.2575, 27.0672] |
| `20yr_coupled_gov` | `worst_drop_bf_vs_sq_stressed` | 7.0492 | 46.2543 | -39.2051 ± 14.7125 | -2.66 | [-68.0417, -10.3686] |
| `20yr_coupled_gov` | `gov_acc_bf_vs_sq_stressed` | 0.9660 | 0.9650 | +0.0010 ± 0.0013 | +0.76 | [-0.0016, 0.0035] |
| `20yr_coupled_gov` | `floor_u_bf_vs_sq_unstressed` | 227.0497 | 210.5688 | +16.4809 ± 3.3774 | +4.88 | [9.8611, 23.1007] |
| `20yr_coupled_gov` | `floor_h_bf_vs_sq_unstressed` | 227.7891 | 210.2944 | +17.4946 ± 3.2005 | +5.47 | [11.2217, 23.7675] |
| `20yr_coupled_gov` | `median_u_bf_vs_sq_unstressed` | 253.2638 | 234.1765 | +19.0873 ± 2.6252 | +7.27 | [13.9419, 24.2328] |
| `20yr_coupled_gov` | `median_h_bf_vs_sq_unstressed` | 253.6363 | 233.3763 | +20.2600 ± 2.4266 | +8.35 | [15.5039, 25.0161] |
| `20yr_coupled_gov` | `worst_drop_bf_vs_sq_unstressed` | 7.4163 | 6.3310 | +1.0853 ± 0.8859 | +1.23 | [-0.6510, 2.8217] |
| `20yr_coupled_gov` | `gov_acc_bf_vs_sq_unstressed` | 0.9662 | 0.9647 | +0.0014 ± 0.0023 | +0.62 | [-0.0031, 0.0059] |
| `20yr_coupled_gov` | `floor_u_stressed_vs_unstressed_bf` | 228.5903 | 227.0497 | +1.5406 ± 1.8870 | +0.82 | [-2.1579, 5.2390] |
| `20yr_coupled_gov` | `floor_h_stressed_vs_unstressed_bf` | 227.4711 | 227.7891 | -0.3179 ± 2.7415 | -0.12 | [-5.6913, 5.0555] |
| `20yr_coupled_gov` | `median_u_stressed_vs_unstressed_bf` | 253.0875 | 253.2638 | -0.1763 ± 1.3013 | -0.14 | [-2.7268, 2.3742] |
| `20yr_coupled_gov` | `median_h_stressed_vs_unstressed_bf` | 251.1668 | 253.6363 | -2.4695 ± 2.2782 | -1.08 | [-6.9348, 1.9958] |
| `20yr_coupled_gov` | `worst_drop_stressed_vs_unstressed_bf` | 7.0492 | 7.4163 | -0.3671 ± 0.5657 | -0.65 | [-1.4759, 0.7417] |
| `20yr_coupled_gov` | `gov_acc_stressed_vs_unstressed_bf` | 0.9660 | 0.9662 | -0.0002 ± 0.0015 | -0.13 | [-0.0031, 0.0027] |
| `20yr_coupled_gov` | `floor_u_stressed_vs_unstressed_sq` | 205.0987 | 210.5688 | -5.4701 ± 4.8390 | -1.13 | [-14.9545, 4.0143] |
| `20yr_coupled_gov` | `floor_h_stressed_vs_unstressed_sq` | 205.5003 | 210.2944 | -4.7942 ± 5.0105 | -0.96 | [-14.6149, 5.0265] |
| `20yr_coupled_gov` | `median_u_stressed_vs_unstressed_sq` | 231.6301 | 234.1765 | -2.5464 ± 4.3587 | -0.58 | [-11.0894, 5.9966] |
| `20yr_coupled_gov` | `median_h_stressed_vs_unstressed_sq` | 232.0045 | 233.3763 | -1.3719 ± 4.3504 | -0.32 | [-9.8986, 7.1549] |
| `20yr_coupled_gov` | `worst_drop_stressed_vs_unstressed_sq` | 46.2543 | 6.3310 | +39.9233 ± 14.9900 | +2.66 | [10.5430, 69.3037] |
| `20yr_coupled_gov` | `gov_acc_stressed_vs_unstressed_sq` | 0.9650 | 0.9647 | +0.0003 ± 0.0010 | +0.24 | [-0.0018, 0.0023] |
| `100yr_century` | `floor_u_bf_vs_sq_stressed` | 1330.5630 | 988.2125 | +342.3505 ± 142.4403 | +2.40 | [63.1675, 621.5334] |
| `100yr_century` | `floor_h_bf_vs_sq_stressed` | 1329.3036 | 986.4451 | +342.8584 ± 140.3156 | +2.44 | [67.8398, 617.8771] |
| `100yr_century` | `median_u_bf_vs_sq_stressed` | 1389.3881 | 1038.6110 | +350.7771 ± 145.4549 | +2.41 | [65.6854, 635.8687] |
| `100yr_century` | `median_h_bf_vs_sq_stressed` | 1384.1186 | 1038.6323 | +345.4862 ± 145.0933 | +2.38 | [61.1034, 629.8691] |
| `100yr_century` | `worst_drop_bf_vs_sq_stressed` | 21.6693 | 18.2676 | +3.4017 ± 4.7790 | +0.71 | [-5.9651, 12.7685] |
| `100yr_century` | `gov_acc_bf_vs_sq_stressed` | 0.9521 | 0.9566 | -0.0045 ± 0.0023 | -2.00 | [-0.0090, -0.0001] |
| `100yr_century` | `floor_u_bf_vs_sq_unstressed` | 1320.5123 | 1062.3606 | +258.1517 ± 136.1485 | +1.90 | [-8.6994, 525.0028] |
| `100yr_century` | `floor_h_bf_vs_sq_unstressed` | 1313.3356 | 1058.4404 | +254.8951 ± 138.2106 | +1.84 | [-15.9977, 525.7879] |
| `100yr_century` | `median_u_bf_vs_sq_unstressed` | 1379.9528 | 1116.4006 | +263.5521 ± 142.3713 | +1.85 | [-15.4957, 542.5999] |
| `100yr_century` | `median_h_bf_vs_sq_unstressed` | 1369.4982 | 1113.1117 | +256.3865 ± 142.8171 | +1.80 | [-23.5351, 536.3080] |
| `100yr_century` | `worst_drop_bf_vs_sq_unstressed` | 8.8430 | 7.9230 | +0.9200 ± 1.2982 | +0.71 | [-1.6245, 3.4646] |
| `100yr_century` | `gov_acc_bf_vs_sq_unstressed` | 0.9527 | 0.9588 | -0.0061 ± 0.0017 | -3.62 | [-0.0093, -0.0028] |
| `100yr_century` | `floor_u_stressed_vs_unstressed_bf` | 1330.5630 | 1320.5123 | +10.0507 ± 10.3048 | +0.98 | [-10.1467, 30.2481] |
| `100yr_century` | `floor_h_stressed_vs_unstressed_bf` | 1329.3036 | 1313.3356 | +15.9680 ± 9.7357 | +1.64 | [-3.1140, 35.0500] |
| `100yr_century` | `median_u_stressed_vs_unstressed_bf` | 1389.3881 | 1379.9528 | +9.4353 ± 8.3998 | +1.12 | [-7.0283, 25.8990] |
| `100yr_century` | `median_h_stressed_vs_unstressed_bf` | 1384.1186 | 1369.4982 | +14.6204 ± 7.1733 | +2.04 | [0.5607, 28.6801] |
| `100yr_century` | `worst_drop_stressed_vs_unstressed_bf` | 21.6693 | 8.8430 | +12.8262 ± 5.8815 | +2.18 | [1.2986, 24.3539] |
| `100yr_century` | `gov_acc_stressed_vs_unstressed_bf` | 0.9521 | 0.9527 | -0.0006 ± 0.0020 | -0.31 | [-0.0045, 0.0033] |
| `100yr_century` | `floor_u_stressed_vs_unstressed_sq` | 988.2125 | 1062.3606 | -74.1480 ± 59.9160 | -1.24 | [-191.5834, 43.2874] |
| `100yr_century` | `floor_h_stressed_vs_unstressed_sq` | 986.4451 | 1058.4404 | -71.9953 ± 62.5504 | -1.15 | [-194.5941, 50.6035] |
| `100yr_century` | `median_u_stressed_vs_unstressed_sq` | 1038.6110 | 1116.4006 | -77.7896 ± 61.0749 | -1.27 | [-197.4964, 41.9172] |
| `100yr_century` | `median_h_stressed_vs_unstressed_sq` | 1038.6323 | 1113.1117 | -74.4794 ± 64.5691 | -1.15 | [-201.0348, 52.0761] |
| `100yr_century` | `worst_drop_stressed_vs_unstressed_sq` | 18.2676 | 7.9230 | +10.3446 ± 7.1796 | +1.44 | [-3.7275, 24.4167] |
| `100yr_century` | `gov_acc_stressed_vs_unstressed_sq` | 0.9566 | 0.9588 | -0.0021 ± 0.0012 | -1.72 | [-0.0045, 0.0003] |
| `open_885_better_models` | `takeover_count_decay_vs_window` | 2.5000 | 2.8750 | -0.3750 ± 0.4978 | -0.75 | [-1.3506, 0.6006] |
| `open_885_better_models` | `own_share_decay_vs_window` | 0.6791 | 0.6122 | +0.0670 ± 0.0420 | +1.60 | [-0.0153, 0.1492] |
| `open_885_better_models` | `floor_u_decay_vs_window` | 517.6666 | 525.4925 | -7.8259 ± 4.9604 | -1.58 | [-17.5482, 1.8965] |
