# Convergence & Population-Diversity Sizing Report

- **Commit**: `9e8c84578ed1e47c278af037a01da70baa05cfac`
- **Sharded Execution**: Consolidated across parallel shards
- **Convergence Criteria**: Running-mean settling within `10%` (`3%` for M5 accuracy), between-seed relative 95% CI half-width `<= 10%`, and signal-to-noise `z = mean / se >= 3.0`.

## 1. M1 Metric Competition & Distributed Choice
| Horizon (`steps`, `n = 200`) | `floor_u` Mean ± SE | Rel 95% Half-Width | `z` (`mean/se`) | `floor_h` Rel 95% Half-Width |
|---|---|---|---|---|
| `50` | 2.20 ± 0.21 | 18.5% | 10.6 | 18.6% |
| `100` | 6.14 ± 0.26 | 8.3% | 23.5 | 13.3% |
| `200` | 15.97 ± 0.52 | 6.4% | 30.6 | 8.4% |
| `300` | 26.14 ± 0.48 | 3.6% | 54.2 | 7.4% |
| `500` | 48.35 ± 0.71 | 2.9% | 68.0 | 5.9% |
| `1000` | 107.65 ± 1.26 | 2.3% | 85.8 | 3.6% |

| Diverse Population (`n`, distributed G, `150` steps) | `floor_u` Mean ± SE | Rel 95% Half-Width | `z` (`mean/se`) | Settling Step (med / max) |
|---|---|---|---|---|
| `20` | 16.93 ± 0.30 | 3.5% | 56.0 | 107 / 129 |
| `50` | 10.68 ± 0.27 | 4.9% | 39.9 | 114 / 149 |
| `100` | 8.28 ± 0.62 | 14.6% | 13.4 | 128 / 144 |
| `200` | 6.99 ± 0.28 | 8.0% | 24.6 | 123 / 135 |
| `500` | 6.34 ± 0.37 | 11.4% | 17.3 | 134 / 143 |
| `1000` | 5.85 ± 0.31 | 10.5% | 18.7 | 120 / 129 |

## 2. M3c Calibrated Realistic Economy (Log-Normal Agent Skills)
| Total Steps (`50` init + active, `n = 80`, `8` agents) | Post-Init `floor_u` Gain ± SE | Rel 95% Half-Width | `z` (`mean/se`) | `floor_h` Rel 95% Half-Width |
|---|---|---|---|---|
| `100` (`50` active) | 50.56 ± 1.19 | 4.6% | 42.4 | 2.0% |
| `150` (`100` active) | 104.35 ± 2.11 | 4.0% | 49.5 | 3.2% |
| `250` (`200` active) | 215.02 ± 2.69 | 2.5% | 79.9 | 3.1% |
| `350` (`300` active) | 323.60 ± 3.06 | 1.9% | 105.6 | 2.1% |
| `400` (`350` active) | 377.63 ± 4.08 | 2.1% | 92.5 | 2.3% |

| Diverse Population (`n` beings, `n_agents` log-normal, `150` steps) | Post-Init `floor_u` Gain ± SE | Rel 95% Half-Width | `z` (`mean/se`) | Gain / Being | Gain / Plan |
|---|---|---|---|---|---|
| `n = 20`, `agents = 4`, `plans = 10` | 248.89 ± 3.76 | 3.0% | 66.2 | 12.444 | 24.89 |
| `n = 40`, `agents = 6`, `plans = 10` | 185.02 ± 4.91 | 5.2% | 37.7 | 4.625 | 18.50 |
| `n = 80`, `agents = 8`, `plans = 10` | 101.77 ± 1.56 | 3.0% | 65.2 | 1.272 | 10.18 |
| `n = 160`, `agents = 12`, `plans = 20` | 89.10 ± 0.68 | 1.5% | 130.5 | 0.557 | 4.45 |
| `n = 240`, `agents = 16`, `plans = 30` | 109.85 ± 0.72 | 1.3% | 152.6 | 0.458 | 3.66 |

## 3. M5 Governance with Diverse Voter Skills & Ability Caps
| Decisions (`n_voters = 60`) | Accuracy Mean ± SE | Acc 95% Half-Width | Wisdom Gain vs Equal ± SE | Wisdom Gain `z` |
|---|---|---|---|---|
| `50` | 0.9900 ± 0.0038 | 0.75% | +0.3050 ± 0.0258 | +11.80 |
| `100` | 0.9888 ± 0.0040 | 0.79% | +0.3125 ± 0.0184 | +16.99 |
| `200` | 0.9875 ± 0.0025 | 0.50% | +0.3063 ± 0.0172 | +17.79 |
| `300` | 0.9888 ± 0.0020 | 0.39% | +0.3063 ± 0.0139 | +22.02 |
| `500` | 0.9882 ± 0.0021 | 0.41% | +0.2988 ± 0.0091 | +32.74 |
| `800` | 0.9895 ± 0.0014 | 0.28% | +0.2970 ± 0.0062 | +48.15 |

| Diverse Voters (`n_voters`, `300` decisions) | Late Accuracy Mean ± SE | Acc 95% Half-Width | Wisdom Gain vs Equal ± SE | Wisdom Gain `z` |
|---|---|---|---|---|
| `12` voters | 0.9742 ± 0.0034 | 0.69% | +0.2508 ± 0.0139 | +18.10 |
| `24` voters | 0.9800 ± 0.0036 | 0.71% | +0.2642 ± 0.0131 | +20.09 |
| `48` voters | 0.9900 ± 0.0013 | 0.25% | +0.3083 ± 0.0073 | +42.13 |
| `80` voters | 0.9792 ± 0.0027 | 0.53% | +0.2967 ± 0.0188 | +15.77 |
| `140` voters | 0.9842 ± 0.0047 | 0.94% | +0.3000 ± 0.0102 | +29.31 |
| `240` voters | 0.9917 ± 0.0030 | 0.60% | +0.2758 ± 0.0199 | +13.85 |

## 4. M7 Population with Diverse Teachers, Learners & Novelty (Distributed G)
| Steps (`n = 100`) | `floor_u` Gain ± SE | `floor_u` Rel 95% Half-Width | `floor_u` `z` | `median_u` Rel 95% Half-Width |
|---|---|---|---|---|
| `25` | 10.92 ± 0.19 | 3.4% | 57.0 | 2.8% |
| `50` | 12.54 ± 0.17 | 2.7% | 72.6 | 1.8% |
| `80` | 14.42 ± 0.24 | 3.2% | 60.4 | 2.6% |
| `120` | 16.26 ± 0.27 | 3.2% | 60.5 | 2.6% |
| `150` | 17.53 ± 0.21 | 2.4% | 82.7 | 1.7% |

| Diverse Beings (`n`, `teacher_cv = 0.5`, `reception_σ = 0.5`, `80` steps) | `floor_u` Gain ± SE | Rel 95% Half-Width | `z` (`mean/se`) | Gain / Being |
|---|---|---|---|---|
| `n = 20` | 11.57 ± 0.34 | 5.8% | 33.9 | 0.579 |
| `n = 40` | 13.05 ± 0.43 | 6.4% | 30.7 | 0.326 |
| `n = 80` | 13.41 ± 0.27 | 4.0% | 49.1 | 0.168 |
| `n = 150` | 13.56 ± 0.24 | 3.5% | 56.0 | 0.090 |
| `n = 300` | 13.72 ± 0.11 | 1.6% | 125.5 | 0.046 |
| `n = 500` | 14.12 ± 0.18 | 2.4% | 80.0 | 0.028 |

