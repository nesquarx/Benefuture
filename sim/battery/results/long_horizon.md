# Long-Horizon & Century Simulation Report

- **Commit**: `1f660d5337aaf356b56bac1369540b4d2ab43c2e`
- **Consolidation**: Sharded parallel execution merged via statistical pooling
- **Significance Standard**: Pre-stated `z = 2.0` (`z = 3.0` for README/BACKPROPAGATION).

| Suite | Metric | Mean A | Mean B | Paired Diff ± SE | `z` | 95% CI |
|---|---|---|---|---|---|---|
| `10yr_coupled` | `floor_u_bf_vs_sq_stressed` | 53.2825 | 77.0112 | -23.7287 ± 2.9639 | -8.01 | [-29.5379, -17.9196] |
| `10yr_coupled` | `floor_h_bf_vs_sq_stressed` | 54.6504 | 76.9023 | -22.2519 ± 3.6385 | -6.12 | [-29.3834, -15.1203] |
| `10yr_coupled` | `median_u_bf_vs_sq_stressed` | 66.5442 | 93.3830 | -26.8389 ± 3.5386 | -7.58 | [-33.7745, -19.9033] |
| `10yr_coupled` | `median_h_bf_vs_sq_stressed` | 66.1008 | 93.8167 | -27.7160 ± 3.6625 | -7.57 | [-34.8944, -20.5375] |
| `10yr_coupled` | `worst_drop_bf_vs_sq_stressed` | 5.1448 | 18.1710 | -13.0262 ± 6.1099 | -2.13 | [-25.0016, -1.0508] |
| `10yr_coupled` | `gov_acc_bf_vs_sq_stressed` | 0.9552 | 0.9479 | +0.0073 ± 0.0073 | +1.00 | [-0.0070, 0.0216] |
| `10yr_coupled` | `floor_u_bf_vs_sq_unstressed` | 53.6763 | 75.8070 | -22.1306 ± 5.2025 | -4.25 | [-32.3275, -11.9337] |
| `10yr_coupled` | `floor_h_bf_vs_sq_unstressed` | 53.3666 | 76.7848 | -23.4182 ± 5.2594 | -4.45 | [-33.7267, -13.1097] |
| `10yr_coupled` | `median_u_bf_vs_sq_unstressed` | 65.4171 | 91.0381 | -25.6210 ± 5.7752 | -4.44 | [-36.9404, -14.3016] |
| `10yr_coupled` | `median_h_bf_vs_sq_unstressed` | 65.2923 | 91.1465 | -25.8543 ± 5.8879 | -4.39 | [-37.3945, -14.3140] |
| `10yr_coupled` | `worst_drop_bf_vs_sq_unstressed` | 3.8010 | 4.0954 | -0.2944 ± 0.3640 | -0.81 | [-1.0078, 0.4189] |
| `10yr_coupled` | `gov_acc_bf_vs_sq_unstressed` | 0.9531 | 0.9410 | +0.0122 ± 0.0080 | +1.51 | [-0.0036, 0.0279] |
| `10yr_coupled` | `floor_u_stressed_vs_unstressed_bf` | 53.2825 | 53.6763 | -0.3939 ± 1.0768 | -0.37 | [-2.5043, 1.7166] |
| `10yr_coupled` | `floor_h_stressed_vs_unstressed_bf` | 54.6504 | 53.3666 | +1.2838 ± 0.7887 | +1.63 | [-0.2621, 2.8297] |
| `10yr_coupled` | `median_u_stressed_vs_unstressed_bf` | 66.5442 | 65.4171 | +1.1271 ± 1.1424 | +0.99 | [-1.1121, 3.3662] |
| `10yr_coupled` | `median_h_stressed_vs_unstressed_bf` | 66.1008 | 65.2923 | +0.8085 ± 1.0791 | +0.75 | [-1.3065, 2.9235] |
| `10yr_coupled` | `worst_drop_stressed_vs_unstressed_bf` | 5.1448 | 3.8010 | +1.3438 ± 1.2732 | +1.06 | [-1.1516, 3.8393] |
| `10yr_coupled` | `gov_acc_stressed_vs_unstressed_bf` | 0.9552 | 0.9531 | +0.0021 ± 0.0038 | +0.55 | [-0.0053, 0.0095] |
| `10yr_coupled` | `floor_u_stressed_vs_unstressed_sq` | 77.0112 | 75.8070 | +1.2043 ± 2.5925 | +0.46 | [-3.8770, 6.2855] |
| `10yr_coupled` | `floor_h_stressed_vs_unstressed_sq` | 76.9023 | 76.7848 | +0.1175 ± 2.2828 | +0.05 | [-4.3569, 4.5919] |
| `10yr_coupled` | `median_u_stressed_vs_unstressed_sq` | 93.3830 | 91.0381 | +2.3449 ± 2.1524 | +1.09 | [-1.8738, 6.5636] |
| `10yr_coupled` | `median_h_stressed_vs_unstressed_sq` | 93.8167 | 91.1465 | +2.6702 ± 2.2878 | +1.17 | [-1.8139, 7.1543] |
| `10yr_coupled` | `worst_drop_stressed_vs_unstressed_sq` | 18.1710 | 4.0954 | +14.0756 ± 7.1438 | +1.97 | [0.0737, 28.0774] |
| `10yr_coupled` | `gov_acc_stressed_vs_unstressed_sq` | 0.9479 | 0.9410 | +0.0069 ± 0.0045 | +1.53 | [-0.0020, 0.0159] |
| `20yr_coupled_gov` | `floor_u_bf_vs_sq_stressed` | 108.7575 | 194.1772 | -85.4196 ± 15.9338 | -5.36 | [-116.6498, -54.1895] |
| `20yr_coupled_gov` | `floor_h_bf_vs_sq_stressed` | 108.4328 | 194.8493 | -86.4165 ± 16.0577 | -5.38 | [-117.8897, -54.9433] |
| `20yr_coupled_gov` | `median_u_bf_vs_sq_stressed` | 127.3964 | 219.9609 | -92.5645 ± 17.4572 | -5.30 | [-126.7806, -58.3484] |
| `20yr_coupled_gov` | `median_h_bf_vs_sq_stressed` | 126.7180 | 218.7905 | -92.0725 ± 16.0686 | -5.73 | [-123.5670, -60.5780] |
| `20yr_coupled_gov` | `worst_drop_bf_vs_sq_stressed` | 6.3983 | 45.3964 | -38.9981 ± 15.0079 | -2.60 | [-68.4136, -9.5826] |
| `20yr_coupled_gov` | `gov_acc_bf_vs_sq_stressed` | 0.9640 | 0.9647 | -0.0007 ± 0.0023 | -0.31 | [-0.0053, 0.0039] |
| `20yr_coupled_gov` | `floor_u_bf_vs_sq_unstressed` | 108.7873 | 218.5476 | -109.7603 ± 3.3861 | -32.42 | [-116.3970, -103.1236] |
| `20yr_coupled_gov` | `floor_h_bf_vs_sq_unstressed` | 107.1832 | 218.8277 | -111.6444 ± 4.5911 | -24.32 | [-120.6430, -102.6459] |
| `20yr_coupled_gov` | `median_u_bf_vs_sq_unstressed` | 126.5056 | 243.0196 | -116.5140 ± 4.2854 | -27.19 | [-124.9134, -108.1146] |
| `20yr_coupled_gov` | `median_h_bf_vs_sq_unstressed` | 125.9279 | 242.9669 | -117.0390 ± 3.9872 | -29.35 | [-124.8540, -109.2241] |
| `20yr_coupled_gov` | `worst_drop_bf_vs_sq_unstressed` | 6.1687 | 4.5563 | +1.6124 ± 1.6956 | +0.95 | [-1.7110, 4.9357] |
| `20yr_coupled_gov` | `gov_acc_bf_vs_sq_unstressed` | 0.9634 | 0.9637 | -0.0004 ± 0.0021 | -0.17 | [-0.0045, 0.0037] |
| `20yr_coupled_gov` | `floor_u_stressed_vs_unstressed_bf` | 108.7575 | 108.7873 | -0.0297 ± 1.4213 | -0.02 | [-2.8155, 2.7560] |
| `20yr_coupled_gov` | `floor_h_stressed_vs_unstressed_bf` | 108.4328 | 107.1832 | +1.2496 ± 1.9211 | +0.65 | [-2.5158, 5.0150] |
| `20yr_coupled_gov` | `median_u_stressed_vs_unstressed_bf` | 127.3964 | 126.5056 | +0.8909 ± 1.9328 | +0.46 | [-2.8974, 4.6791] |
| `20yr_coupled_gov` | `median_h_stressed_vs_unstressed_bf` | 126.7180 | 125.9279 | +0.7901 ± 1.4421 | +0.55 | [-2.0364, 3.6165] |
| `20yr_coupled_gov` | `worst_drop_stressed_vs_unstressed_bf` | 6.3983 | 6.1687 | +0.2296 ± 0.1090 | +2.11 | [0.0161, 0.4432] |
| `20yr_coupled_gov` | `gov_acc_stressed_vs_unstressed_bf` | 0.9640 | 0.9634 | +0.0006 ± 0.0014 | +0.43 | [-0.0022, 0.0034] |
| `20yr_coupled_gov` | `floor_u_stressed_vs_unstressed_sq` | 194.1772 | 218.5476 | -24.3704 ± 16.8715 | -1.44 | [-57.4386, 8.6977] |
| `20yr_coupled_gov` | `floor_h_stressed_vs_unstressed_sq` | 194.8493 | 218.8277 | -23.9784 ± 17.2052 | -1.39 | [-57.7005, 9.7438] |
| `20yr_coupled_gov` | `median_u_stressed_vs_unstressed_sq` | 219.9609 | 243.0196 | -23.0587 ± 18.6799 | -1.23 | [-59.6713, 13.5540] |
| `20yr_coupled_gov` | `median_h_stressed_vs_unstressed_sq` | 218.7905 | 242.9669 | -24.1765 ± 17.4452 | -1.39 | [-58.3690, 10.0161] |
| `20yr_coupled_gov` | `worst_drop_stressed_vs_unstressed_sq` | 45.3964 | 4.5563 | +40.8401 ± 14.9647 | +2.73 | [11.5093, 70.1709] |
| `20yr_coupled_gov` | `gov_acc_stressed_vs_unstressed_sq` | 0.9647 | 0.9637 | +0.0010 ± 0.0011 | +0.88 | [-0.0012, 0.0032] |
| `100yr_century` | `floor_u_bf_vs_sq_stressed` | 537.6040 | 539.2294 | -1.6255 ± 188.3083 | -0.01 | [-370.7097, 367.4588] |
| `100yr_century` | `floor_h_bf_vs_sq_stressed` | 538.0281 | 538.3639 | -0.3358 ± 186.6356 | -0.00 | [-366.1416, 365.4701] |
| `100yr_century` | `median_u_bf_vs_sq_stressed` | 578.0060 | 572.3387 | +5.6673 ± 195.6000 | +0.03 | [-377.7086, 389.0433] |
| `100yr_century` | `median_h_bf_vs_sq_stressed` | 576.2135 | 570.7904 | +5.4231 ± 193.1389 | +0.03 | [-373.1291, 383.9752] |
| `100yr_century` | `worst_drop_bf_vs_sq_stressed` | 18.9354 | 20.3052 | -1.3698 ± 10.3912 | -0.13 | [-21.7366, 18.9970] |
| `100yr_century` | `gov_acc_bf_vs_sq_stressed` | 0.9546 | 0.9583 | -0.0037 ± 0.0023 | -1.64 | [-0.0082, 0.0007] |
| `100yr_century` | `floor_u_bf_vs_sq_unstressed` | 562.5437 | 474.6681 | +87.8756 ± 167.0473 | +0.53 | [-239.5371, 415.2882] |
| `100yr_century` | `floor_h_bf_vs_sq_unstressed` | 561.3659 | 472.5610 | +88.8049 ± 165.3946 | +0.54 | [-235.3685, 412.9783] |
| `100yr_century` | `median_u_bf_vs_sq_unstressed` | 603.5665 | 505.9862 | +97.5803 ± 172.6926 | +0.57 | [-240.8972, 436.0578] |
| `100yr_century` | `median_h_bf_vs_sq_unstressed` | 601.0380 | 504.3637 | +96.6743 ± 172.9307 | +0.56 | [-242.2698, 435.6184] |
| `100yr_century` | `worst_drop_bf_vs_sq_unstressed` | 7.0804 | 15.5685 | -8.4881 ± 6.6596 | -1.27 | [-21.5410, 4.5648] |
| `100yr_century` | `gov_acc_bf_vs_sq_unstressed` | 0.9531 | 0.9583 | -0.0052 ± 0.0013 | -4.11 | [-0.0077, -0.0027] |
| `100yr_century` | `floor_u_stressed_vs_unstressed_bf` | 537.6040 | 562.5437 | -24.9397 ± 14.7762 | -1.69 | [-53.9010, 4.0216] |
| `100yr_century` | `floor_h_stressed_vs_unstressed_bf` | 538.0281 | 561.3659 | -23.3377 ± 14.7080 | -1.59 | [-52.1654, 5.4899] |
| `100yr_century` | `median_u_stressed_vs_unstressed_bf` | 578.0060 | 603.5665 | -25.5605 ± 13.5115 | -1.89 | [-52.0430, 0.9219] |
| `100yr_century` | `median_h_stressed_vs_unstressed_bf` | 576.2135 | 601.0380 | -24.8245 ± 14.0729 | -1.76 | [-52.4074, 2.7585] |
| `100yr_century` | `worst_drop_stressed_vs_unstressed_bf` | 18.9354 | 7.0804 | +11.8550 ± 5.3493 | +2.22 | [1.3704, 22.3396] |
| `100yr_century` | `gov_acc_stressed_vs_unstressed_bf` | 0.9546 | 0.9531 | +0.0015 ± 0.0013 | +1.14 | [-0.0010, 0.0040] |
| `100yr_century` | `floor_u_stressed_vs_unstressed_sq` | 539.2294 | 474.6681 | +64.5613 ± 51.4054 | +1.26 | [-36.1933, 165.3159] |
| `100yr_century` | `floor_h_stressed_vs_unstressed_sq` | 538.3639 | 472.5610 | +65.8029 ± 51.4001 | +1.28 | [-34.9412, 166.5471] |
| `100yr_century` | `median_u_stressed_vs_unstressed_sq` | 572.3387 | 505.9862 | +66.3524 ± 51.6898 | +1.28 | [-34.9596, 167.6645] |
| `100yr_century` | `median_h_stressed_vs_unstressed_sq` | 570.7904 | 504.3637 | +66.4268 ± 51.5365 | +1.29 | [-34.5847, 167.4383] |
| `100yr_century` | `worst_drop_stressed_vs_unstressed_sq` | 20.3052 | 15.5685 | +4.7367 ± 5.6183 | +0.84 | [-6.2753, 15.7486] |
| `100yr_century` | `gov_acc_stressed_vs_unstressed_sq` | 0.9583 | 0.9583 | -0.0000 ± 0.0013 | -0.00 | [-0.0026, 0.0026] |
| `open_885_better_models` | `takeover_count_decay_vs_window` | 1.7500 | 2.7500 | -1.0000 ± 0.3273 | -3.06 | [-1.6416, -0.3584] |
| `open_885_better_models` | `own_share_decay_vs_window` | 0.6205 | 0.5876 | +0.0329 ± 0.0414 | +0.79 | [-0.0483, 0.1141] |
| `open_885_better_models` | `floor_u_decay_vs_window` | 495.7833 | 502.4089 | -6.6257 ± 9.9909 | -0.66 | [-26.2078, 12.9565] |
