# Continuous-Coupled Break-Even & Threshold Map (`z = 3.0`, Student-t inflated)

- **Commit**: `b2748e5` · **Runtime**: `139.6 min` · **Workers**: `4`

## 1. Coupled Break-Even & Open-Entry Horizons (`10yr..50yr`, `1:24` seeds, `:stressed`, `epoch = 24`)
| Horizon (`steps`) | Arm Pair | `floor_u` Δ ± SE (`z_raw`, `z>=3`) | `floor_h` Δ ± SE (`z_raw`, `z>=3`) | `median_u` Δ ± SE | `gov_acc` Δ ± SE | `entries` (`bf_open`) |
|---|---|---|---|---|---|---|
| `120` (`10yr`) | `:bf_closed - :sq_closed` | +11.05 ± 1.16 (`9.57`, yes) | +11.39 ± 1.12 (`10.18`, yes) | +10.62 ± 0.71 | +0.0226 ± 0.0112 | 8.00 |
| `120` (`10yr`) | `:bf_open - :sq_closed` | +15.81 ± 1.62 (`9.78`, yes) | +15.44 ± 1.63 (`9.46`, yes) | +16.01 ± 1.39 | +0.0274 ± 0.0128 | 8.00 |
| `240` (`20yr`) | `:bf_closed - :sq_closed` | +21.82 ± 4.53 (`4.82`, yes) | +19.96 ± 4.58 (`4.36`, yes) | +20.20 ± 4.77 | +0.0007 ± 0.0062 | 8.00 |
| `240` (`20yr`) | `:bf_open - :sq_closed` | +32.24 ± 4.86 (`6.63`, yes) | +31.58 ± 4.97 (`6.36`, yes) | +32.38 ± 5.21 | +0.0064 ± 0.0079 | 8.00 |
| `360` (`30yr`) | `:bf_closed - :sq_closed` | +47.06 ± 10.49 (`4.49`, yes) | +46.15 ± 10.67 (`4.33`, yes) | +49.92 ± 11.09 | -0.0073 ± 0.0031 | 8.00 |
| `360` (`30yr`) | `:bf_open - :sq_closed` | +67.28 ± 10.30 (`6.53`, yes) | +66.37 ± 10.30 (`6.44`, yes) | +71.50 ± 10.95 | -0.0050 ± 0.0065 | 8.00 |
| `480` (`40yr`) | `:bf_closed - :sq_closed` | +54.95 ± 11.93 (`4.60`, yes) | +51.24 ± 12.00 (`4.27`, yes) | +56.05 ± 12.90 | -0.0038 ± 0.0033 | 8.00 |
| `480` (`40yr`) | `:bf_open - :sq_closed` | +71.74 ± 11.35 (`6.32`, yes) | +69.17 ± 11.51 (`6.01`, yes) | +75.68 ± 12.45 | +0.0097 ± 0.0065 | 8.00 |
| `600` (`50yr`) | `:bf_closed - :sq_closed` | +50.34 ± 12.41 (`4.06`, yes) | +51.95 ± 12.54 (`4.14`, yes) | +52.08 ± 13.51 | +0.0001 ± 0.0027 | 8.00 |
| `600` (`50yr`) | `:bf_open - :sq_closed` | +73.45 ± 13.80 (`5.32`, yes) | +74.25 ± 13.69 (`5.43`, yes) | +78.70 ± 14.66 | +0.0129 ± 0.0045 | 8.00 |

## 2. Composed 50-Year Coupled Governed-Threshold Map (`600` steps, `epoch = 25`, `1:16` seeds, `8.164` touch check)
| Threshold | Setting | Touch | `floor_u` Δ | `floor_h` Δ | `median_u` Δ | `harm` Δ | `adv` Δ | Verdict |
|---|---|---|---|---|---|---|---|---|
| `ratchet_horizon` | `5` | yes (audits 158) | 5.12 | 2.80 | 4.51 | -0.13 | 1.29 | no effect |
| `ratchet_horizon` | `40` | NONE (0) | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | inconsequential |
| `ratchet_horizon` | `100` | NONE (0) | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | inconsequential |
| `model_z` | `1` | yes (audits 121) | 5.60 | 2.67 | 6.20 | -0.29 | 2.51 | no effect |
| `model_z` | `4` | yes (audits 72) | 3.03 | 2.70 | 1.32 | 0.05 | -2.62 | no effect |
| `model_z` | `10` | yes (audits 232) | -0.01 | -1.53 | 0.14 | 0.07 | 5.96 | no effect |
| `acc_halflife` | `1.75` | yes (audits 155) | -1.01 | -1.33 | -0.29 | -0.55 | -3.17 | no effect |
| `acc_halflife` | `28` | yes (audits 195) | 1.05 | 0.27 | 1.16 | -0.06 | -0.30 | no effect |
| `threshold` | `0.45` | yes (audits 186) | 5.84 | 6.20 | 6.06 | -4.23 | -533.18 | no effect |
| `threshold` | `0.99` | yes (audits 265) | -4.98 | -3.29 | -5.75 | -4.48 | -520.59 | no effect |
| `adv_z` | `1.5` | yes (audits 242) | 3.32 | 3.32 | 2.05 | -0.26 | -2.41 | no effect |
| `adv_z` | `6` | yes (audits 213) | 6.37 | 4.62 | 5.84 | -0.44 | -1.92 | no effect |
| `pattern_attention` | `2.25` | yes (audits 211) | 2.73 | 1.78 | 1.72 | -4.76 | -529.50 | no effect |
| `pattern_attention` | `45` | yes (audits 597) | -1.67 | -2.10 | -2.37 | -0.62 | -3.15 | no effect |
| `adv_min_records` | `1` | yes (audits 97) | 3.52 | 2.99 | 2.39 | -0.13 | -5.28 | no effect |
| `adv_min_records` | `25` | yes (audits 131) | 1.80 | 0.25 | 0.88 | 0.64 | 8.22 | no effect |
| `min_records` | `1` | yes (audits 201) | 4.74 | 3.86 | 3.97 | -4.71 | -528.78 | no effect |
| `min_records` | `50` | yes (audits 235) | -7.40 | -10.97 | -11.05 | -4.28 | -534.48 | no effect |
