# Long-Horizon & Century Simulation Report

- **Commit**: `4cb9cba7b981ff874216416f9160f346184788e5`
- **Consolidation**: Sharded parallel execution merged via statistical pooling
- **Significance Standard**: Pre-stated `z = 2.0` (`z = 3.0` for README/BACKPROPAGATION).

| Suite | Metric | Mean A | Mean B | Paired Diff ± SE | `z` | 95% CI |
|---|---|---|---|---|---|---|
| `10yr_coupled` | `floor_u_bf_vs_sq_stressed` | 55.9504 | 41.0535 | +14.8969 ± 2.2883 | +6.51 | [10.4118, 19.3820] |
| `10yr_coupled` | `floor_h_bf_vs_sq_stressed` | 55.3793 | 41.5430 | +13.8364 ± 2.1409 | +6.46 | [9.6403, 18.0325] |
| `10yr_coupled` | `median_u_bf_vs_sq_stressed` | 68.0161 | 54.1710 | +13.8451 ± 1.0457 | +13.24 | [11.7956, 15.8946] |
| `10yr_coupled` | `median_h_bf_vs_sq_stressed` | 68.3957 | 54.7507 | +13.6450 ± 1.3555 | +10.07 | [10.9882, 16.3017] |
| `10yr_coupled` | `worst_drop_bf_vs_sq_stressed` | 4.5924 | 17.9375 | -13.3451 ± 6.4285 | -2.08 | [-25.9450, -0.7452] |
| `10yr_coupled` | `gov_acc_bf_vs_sq_stressed` | 0.9594 | 0.9479 | +0.0115 ± 0.0083 | +1.38 | [-0.0048, 0.0277] |
| `10yr_coupled` | `floor_u_bf_vs_sq_unstressed` | 55.5914 | 44.9513 | +10.6401 ± 1.2452 | +8.54 | [8.1994, 13.0807] |
| `10yr_coupled` | `floor_h_bf_vs_sq_unstressed` | 56.7855 | 45.3533 | +11.4322 ± 1.2274 | +9.31 | [9.0265, 13.8379] |
| `10yr_coupled` | `median_u_bf_vs_sq_unstressed` | 68.9960 | 56.2301 | +12.7658 ± 1.2193 | +10.47 | [10.3759, 15.1558] |
| `10yr_coupled` | `median_h_bf_vs_sq_unstressed` | 68.3891 | 55.8837 | +12.5053 ± 0.8335 | +15.00 | [10.8716, 14.1391] |
| `10yr_coupled` | `worst_drop_bf_vs_sq_unstressed` | 3.7733 | 3.9962 | -0.2229 ± 0.4817 | -0.46 | [-1.1671, 0.7212] |
| `10yr_coupled` | `gov_acc_bf_vs_sq_unstressed` | 0.9562 | 0.9410 | +0.0153 ± 0.0089 | +1.72 | [-0.0022, 0.0327] |
| `10yr_coupled` | `floor_u_stressed_vs_unstressed_bf` | 55.9504 | 55.5914 | +0.3590 ± 0.8422 | +0.43 | [-1.2916, 2.0097] |
| `10yr_coupled` | `floor_h_stressed_vs_unstressed_bf` | 55.3793 | 56.7855 | -1.4061 ± 0.6144 | -2.29 | [-2.6103, -0.2020] |
| `10yr_coupled` | `median_u_stressed_vs_unstressed_bf` | 68.0161 | 68.9960 | -0.9799 ± 0.8423 | -1.16 | [-2.6308, 0.6710] |
| `10yr_coupled` | `median_h_stressed_vs_unstressed_bf` | 68.3957 | 68.3891 | +0.0066 ± 0.6695 | +0.01 | [-1.3057, 1.3189] |
| `10yr_coupled` | `worst_drop_stressed_vs_unstressed_bf` | 4.5924 | 3.7733 | +0.8192 ± 0.9377 | +0.87 | [-1.0187, 2.6571] |
| `10yr_coupled` | `gov_acc_stressed_vs_unstressed_bf` | 0.9594 | 0.9562 | +0.0031 ± 0.0077 | +0.41 | [-0.0120, 0.0182] |
| `10yr_coupled` | `floor_u_stressed_vs_unstressed_sq` | 41.0535 | 44.9513 | -3.8978 ± 1.8930 | -2.06 | [-7.6082, -0.1875] |
| `10yr_coupled` | `floor_h_stressed_vs_unstressed_sq` | 41.5430 | 45.3533 | -3.8103 ± 1.7629 | -2.16 | [-7.2657, -0.3550] |
| `10yr_coupled` | `median_u_stressed_vs_unstressed_sq` | 54.1710 | 56.2301 | -2.0592 ± 0.8486 | -2.43 | [-3.7224, -0.3959] |
| `10yr_coupled` | `median_h_stressed_vs_unstressed_sq` | 54.7507 | 55.8837 | -1.1330 ± 1.2004 | -0.94 | [-3.4859, 1.2198] |
| `10yr_coupled` | `worst_drop_stressed_vs_unstressed_sq` | 17.9375 | 3.9962 | +13.9413 ± 7.1348 | +1.95 | [-0.0429, 27.9255] |
| `10yr_coupled` | `gov_acc_stressed_vs_unstressed_sq` | 0.9479 | 0.9410 | +0.0069 ± 0.0045 | +1.53 | [-0.0020, 0.0159] |
| `20yr_coupled_gov` | `floor_u_bf_vs_sq_stressed` | 111.3638 | 90.4456 | +20.9182 ± 1.4087 | +14.85 | [18.1572, 23.6792] |
| `20yr_coupled_gov` | `floor_h_bf_vs_sq_stressed` | 110.6765 | 90.1735 | +20.5030 ± 2.0019 | +10.24 | [16.5792, 24.4268] |
| `20yr_coupled_gov` | `median_u_bf_vs_sq_stressed` | 129.3390 | 107.6014 | +21.7376 ± 1.5518 | +14.01 | [18.6961, 24.7792] |
| `20yr_coupled_gov` | `median_h_bf_vs_sq_stressed` | 128.5809 | 108.1356 | +20.4453 ± 1.7698 | +11.55 | [16.9766, 23.9140] |
| `20yr_coupled_gov` | `worst_drop_bf_vs_sq_stressed` | 5.2179 | 45.5331 | -40.3152 ± 14.6296 | -2.76 | [-68.9891, -11.6412] |
| `20yr_coupled_gov` | `gov_acc_bf_vs_sq_stressed` | 0.9648 | 0.9652 | -0.0005 ± 0.0017 | -0.30 | [-0.0038, 0.0028] |
| `20yr_coupled_gov` | `floor_u_bf_vs_sq_unstressed` | 111.2954 | 91.3833 | +19.9122 ± 3.2999 | +6.03 | [13.4443, 26.3800] |
| `20yr_coupled_gov` | `floor_h_bf_vs_sq_unstressed` | 111.4910 | 92.5005 | +18.9905 ± 3.1088 | +6.11 | [12.8974, 25.0837] |
| `20yr_coupled_gov` | `median_u_bf_vs_sq_unstressed` | 129.9031 | 108.3986 | +21.5044 ± 3.8051 | +5.65 | [14.0464, 28.9625] |
| `20yr_coupled_gov` | `median_h_bf_vs_sq_unstressed` | 129.3674 | 109.4736 | +19.8937 ± 3.6752 | +5.41 | [12.6904, 27.0971] |
| `20yr_coupled_gov` | `worst_drop_bf_vs_sq_unstressed` | 4.7120 | 4.2956 | +0.4164 ± 0.7790 | +0.53 | [-1.1104, 1.9432] |
| `20yr_coupled_gov` | `gov_acc_bf_vs_sq_unstressed` | 0.9640 | 0.9637 | +0.0002 ± 0.0025 | +0.09 | [-0.0046, 0.0050] |
| `20yr_coupled_gov` | `floor_u_stressed_vs_unstressed_bf` | 111.3638 | 111.2954 | +0.0684 ± 1.8567 | +0.04 | [-3.5708, 3.7076] |
| `20yr_coupled_gov` | `floor_h_stressed_vs_unstressed_bf` | 110.6765 | 111.4910 | -0.8145 ± 2.4457 | -0.33 | [-5.6080, 3.9790] |
| `20yr_coupled_gov` | `median_u_stressed_vs_unstressed_bf` | 129.3390 | 129.9031 | -0.5640 ± 2.4295 | -0.23 | [-5.3259, 4.1978] |
| `20yr_coupled_gov` | `median_h_stressed_vs_unstressed_bf` | 128.5809 | 129.3674 | -0.7865 ± 2.8629 | -0.27 | [-6.3977, 4.8247] |
| `20yr_coupled_gov` | `worst_drop_stressed_vs_unstressed_bf` | 5.2179 | 4.7120 | +0.5060 ± 0.4451 | +1.14 | [-0.3664, 1.3784] |
| `20yr_coupled_gov` | `gov_acc_stressed_vs_unstressed_bf` | 0.9648 | 0.9640 | +0.0008 ± 0.0015 | +0.51 | [-0.0022, 0.0037] |
| `20yr_coupled_gov` | `floor_u_stressed_vs_unstressed_sq` | 90.4456 | 91.3833 | -0.9377 ± 2.4712 | -0.38 | [-5.7813, 3.9058] |
| `20yr_coupled_gov` | `floor_h_stressed_vs_unstressed_sq` | 90.1735 | 92.5005 | -2.3270 ± 2.1860 | -1.06 | [-6.6116, 1.9575] |
| `20yr_coupled_gov` | `median_u_stressed_vs_unstressed_sq` | 107.6014 | 108.3986 | -0.7972 ± 3.0553 | -0.26 | [-6.7856, 5.1911] |
| `20yr_coupled_gov` | `median_h_stressed_vs_unstressed_sq` | 108.1356 | 109.4736 | -1.3380 ± 2.6873 | -0.50 | [-6.6052, 3.9291] |
| `20yr_coupled_gov` | `worst_drop_stressed_vs_unstressed_sq` | 45.5331 | 4.2956 | +41.2376 ± 14.8702 | +2.77 | [12.0920, 70.3832] |
| `20yr_coupled_gov` | `gov_acc_stressed_vs_unstressed_sq` | 0.9652 | 0.9637 | +0.0015 ± 0.0010 | +1.53 | [-0.0004, 0.0034] |
| `100yr_century` | `floor_u_bf_vs_sq_stressed` | 556.5884 | 456.9778 | +99.6106 ± 58.9113 | +1.69 | [-15.8556, 215.0768] |
| `100yr_century` | `floor_h_bf_vs_sq_stressed` | 554.9175 | 455.0552 | +99.8622 ± 59.9154 | +1.67 | [-17.5719, 217.2963] |
| `100yr_century` | `median_u_bf_vs_sq_stressed` | 598.8409 | 495.6346 | +103.2063 ± 63.3505 | +1.63 | [-20.9606, 227.3732] |
| `100yr_century` | `median_h_bf_vs_sq_stressed` | 597.8066 | 492.1043 | +105.7023 ± 61.7322 | +1.71 | [-15.2928, 226.6975] |
| `100yr_century` | `worst_drop_bf_vs_sq_stressed` | 30.1887 | 11.7548 | +18.4339 ± 14.2016 | +1.30 | [-9.4011, 46.2690] |
| `100yr_century` | `gov_acc_bf_vs_sq_stressed` | 0.9529 | 0.9573 | -0.0044 ± 0.0024 | -1.82 | [-0.0090, 0.0003] |
| `100yr_century` | `floor_u_bf_vs_sq_unstressed` | 558.7887 | 461.7459 | +97.0428 ± 43.4401 | +2.23 | [11.9002, 182.1854] |
| `100yr_century` | `floor_h_bf_vs_sq_unstressed` | 555.1264 | 461.3618 | +93.7646 ± 42.9439 | +2.18 | [9.5945, 177.9347] |
| `100yr_century` | `median_u_bf_vs_sq_unstressed` | 597.2762 | 497.9813 | +99.2949 ± 44.9214 | +2.21 | [11.2490, 187.3409] |
| `100yr_century` | `median_h_bf_vs_sq_unstressed` | 594.9892 | 495.9607 | +99.0284 ± 45.1641 | +2.19 | [10.5068, 187.5500] |
| `100yr_century` | `worst_drop_bf_vs_sq_unstressed` | 6.2846 | 6.7717 | -0.4871 ± 1.3058 | -0.37 | [-3.0465, 2.0723] |
| `100yr_century` | `gov_acc_bf_vs_sq_unstressed` | 0.9556 | 0.9571 | -0.0014 ± 0.0016 | -0.89 | [-0.0046, 0.0017] |
| `100yr_century` | `floor_u_stressed_vs_unstressed_bf` | 556.5884 | 558.7887 | -2.2003 ± 9.2790 | -0.24 | [-20.3872, 15.9866] |
| `100yr_century` | `floor_h_stressed_vs_unstressed_bf` | 554.9175 | 555.1264 | -0.2089 ± 9.1188 | -0.02 | [-18.0818, 17.6639] |
| `100yr_century` | `median_u_stressed_vs_unstressed_bf` | 598.8409 | 597.2762 | +1.5647 ± 10.8841 | +0.14 | [-19.7681, 22.8975] |
| `100yr_century` | `median_h_stressed_vs_unstressed_bf` | 597.8066 | 594.9892 | +2.8175 ± 10.4815 | +0.27 | [-17.7262, 23.3612] |
| `100yr_century` | `worst_drop_stressed_vs_unstressed_bf` | 30.1887 | 6.2846 | +23.9041 ± 10.9094 | +2.19 | [2.5216, 45.2866] |
| `100yr_century` | `gov_acc_stressed_vs_unstressed_bf` | 0.9529 | 0.9556 | -0.0027 ± 0.0022 | -1.20 | [-0.0071, 0.0017] |
| `100yr_century` | `floor_u_stressed_vs_unstressed_sq` | 456.9778 | 461.7459 | -4.7681 ± 67.7114 | -0.07 | [-137.4824, 127.9462] |
| `100yr_century` | `floor_h_stressed_vs_unstressed_sq` | 455.0552 | 461.3618 | -6.3066 ± 67.0538 | -0.09 | [-137.7320, 125.1189] |
| `100yr_century` | `median_u_stressed_vs_unstressed_sq` | 495.6346 | 497.9813 | -2.3467 ± 71.0105 | -0.03 | [-141.5273, 136.8339] |
| `100yr_century` | `median_h_stressed_vs_unstressed_sq` | 492.1043 | 495.9607 | -3.8564 ± 70.1419 | -0.05 | [-141.3345, 133.6216] |
| `100yr_century` | `worst_drop_stressed_vs_unstressed_sq` | 11.7548 | 6.7717 | +4.9831 ± 5.5945 | +0.89 | [-5.9822, 15.9484] |
| `100yr_century` | `gov_acc_stressed_vs_unstressed_sq` | 0.9573 | 0.9571 | +0.0002 ± 0.0012 | +0.18 | [-0.0021, 0.0025] |
| `open_885_better_models` | `takeover_count_decay_vs_window` | 1.7500 | 2.7500 | -1.0000 ± 0.3273 | -3.06 | [-1.6416, -0.3584] |
| `open_885_better_models` | `own_share_decay_vs_window` | 0.6205 | 0.5876 | +0.0329 ± 0.0414 | +0.79 | [-0.0483, 0.1141] |
| `open_885_better_models` | `floor_u_decay_vs_window` | 495.7833 | 502.4089 | -6.6257 ± 9.9909 | -0.66 | [-26.2078, 12.9565] |
