# Long-Horizon & Century Coupled Battery Report (L3.1–L3.3; 8.64, 8.81, 8.85, 8.86)

- **Commit**: `9b12bc4`
- **Threads**: `1`
- **Workers**: `4`
- **Status**: `COMPLETED` (95.1 minutes elapsed)
- **Coupling Mode**: `continuous = true` (persistent M3c state across epochs, L3.4 / `run_coupled`)
- **Significance Standard**: Exploratory `z = 2.0`; **README / formal claim bar `z = 3.0`**, contiguous paired seeds `1:N`.
- **Pre-stated Hypotheses & Smallest Effects That Matter (`L3.3`)**:
  - *Mechanisms (`:bf` vs `:status_quo`)*: Under identical world, adversaries, noise, and shocks (`L3.1`), Benefuture (`:decay`, `advap = true`, `ratchet_k = 3`, `:eb`, `dormant_flags`, `bf_unified()`) yields higher `floor_u`, `floor_h`, `median_u`, `median_h`, smaller `worst_drop`, and higher `gov_acc` than `:status_quo` (`:window`, `advap = false`, `ratchet_k = 0`, `:normal`), with strongest advantage under `:stressed`.
  - *Stress (`:stressed` vs `:unstressed`)*: Catastrophes, outages, and metric capture degrade `floor_u`, `floor_h`, and `worst_drop` relative to `:unstressed` (which keeps breakthroughs and baseline hazards/deceivers equal).
  - *Smallest Effects That Matter*: `|Δ floor| >= 2.0`, `|Δ median| >= 2.0`, `|Δ worst_drop| >= 1.0`, `|Δ gov_acc| >= 0.01` (`1.0 pp`), at `z >= 3.0`.

## 1. 10-Year Coupled World (`:bf` × `:status_quo` × `:stressed` × `:unstressed`) (`steps = 120`, `epoch = 24`, `m5_decisions = 120`, `1:32` seeds, 6.5 min)

| Comparison | Mean A | Mean B | Paired Diff ± SE | `z` | 95% CI | `z >= 3` |
|---|---|---|---|---|---|---|
| Floor U (`floor_u`) — Benefuture vs Status-Quo (Stressed) | 50.637 | 38.540 | +12.097 ± 1.196 | +10.12 | [9.706, 14.489] | yes |
| Floor H (`floor_h`) — Benefuture vs Status-Quo (Stressed) | 50.714 | 38.428 | +12.286 ± 1.241 | +9.90 | [9.804, 14.768] | yes |
| Median U (`median_u`) — Benefuture vs Status-Quo (Stressed) | 63.123 | 51.229 | +11.895 ± 1.117 | +10.65 | [9.661, 14.128] | yes |
| Median H (`median_h`) — Benefuture vs Status-Quo (Stressed) | 63.203 | 50.816 | +12.388 ± 1.137 | +10.89 | [10.113, 14.662] | yes |
| Worst drop (`worst_drop`) — Benefuture vs Status-Quo (Stressed) | 10.484 | 21.377 | -10.893 ± 3.741 | -2.91 | [-18.375, -3.412] | no |
| Governance accuracy (`gov_acc`) — Benefuture vs Status-Quo (Stressed) | 0.957 | 0.943 | +0.015 ± 0.004 | +3.51 | [0.006, 0.023] | yes |
| Floor U (`floor_u`) — Benefuture vs Status-Quo (Unstressed) | 51.906 | 43.165 | +8.741 ± 0.655 | +13.35 | [7.432, 10.051] | yes |
| Floor H (`floor_h`) — Benefuture vs Status-Quo (Unstressed) | 51.662 | 42.981 | +8.681 ± 0.574 | +15.12 | [7.533, 9.829] | yes |
| Median U (`median_u`) — Benefuture vs Status-Quo (Unstressed) | 63.732 | 53.952 | +9.780 ± 0.760 | +12.87 | [8.260, 11.299] | yes |
| Median H (`median_h`) — Benefuture vs Status-Quo (Unstressed) | 63.472 | 53.615 | +9.857 ± 0.693 | +14.23 | [8.472, 11.243] | yes |
| Worst drop (`worst_drop`) — Benefuture vs Status-Quo (Unstressed) | 3.993 | 4.295 | -0.302 ± 0.292 | -1.04 | [-0.885, 0.281] | no |
| Governance accuracy (`gov_acc`) — Benefuture vs Status-Quo (Unstressed) | 0.950 | 0.941 | +0.009 ± 0.004 | +2.17 | [0.001, 0.017] | no |
| Floor U (`floor_u`) — Stressed vs Unstressed (Benefuture) | 50.637 | 51.906 | -1.269 ± 0.589 | -2.16 | [-2.446, -0.092] | no |
| Floor H (`floor_h`) — Stressed vs Unstressed (Benefuture) | 50.714 | 51.662 | -0.949 ± 0.699 | -1.36 | [-2.347, 0.449] | no |
| Median U (`median_u`) — Stressed vs Unstressed (Benefuture) | 63.123 | 63.732 | -0.609 ± 0.537 | -1.13 | [-1.683, 0.466] | no |
| Median H (`median_h`) — Stressed vs Unstressed (Benefuture) | 63.203 | 63.472 | -0.269 ± 0.531 | -0.51 | [-1.332, 0.794] | no |
| Worst drop (`worst_drop`) — Stressed vs Unstressed (Benefuture) | 10.484 | 3.993 | +6.491 ± 3.173 | +2.05 | [0.145, 12.837] | no |
| Governance accuracy (`gov_acc`) — Stressed vs Unstressed (Benefuture) | 0.957 | 0.950 | +0.008 ± 0.003 | +2.64 | [0.002, 0.014] | no |
| Floor U (`floor_u`) — Stressed vs Unstressed (Status-Quo) | 38.540 | 43.165 | -4.625 ± 1.067 | -4.34 | [-6.758, -2.492] | no |
| Floor H (`floor_h`) — Stressed vs Unstressed (Status-Quo) | 38.428 | 42.981 | -4.554 ± 1.064 | -4.28 | [-6.682, -2.425] | no |
| Median U (`median_u`) — Stressed vs Unstressed (Status-Quo) | 51.229 | 53.952 | -2.723 ± 0.851 | -3.20 | [-4.426, -1.021] | no |
| Median H (`median_h`) — Stressed vs Unstressed (Status-Quo) | 50.816 | 53.615 | -2.799 ± 0.865 | -3.23 | [-4.530, -1.069] | no |
| Worst drop (`worst_drop`) — Stressed vs Unstressed (Status-Quo) | 21.377 | 4.295 | +17.082 ± 3.774 | +4.53 | [9.535, 24.630] | yes |
| Governance accuracy (`gov_acc`) — Stressed vs Unstressed (Status-Quo) | 0.943 | 0.941 | +0.002 ± 0.003 | +0.57 | [-0.004, 0.008] | no |


## 2. 20-Year Coupled Governance (1,200 decisions as epochs; 4 factorial arms) (`steps = 240`, `epoch = 20`, `m5_decisions = 1200`, `1:32` seeds, 10.0 min)

| Comparison | Mean A | Mean B | Paired Diff ± SE | `z` | 95% CI | `z >= 3` |
|---|---|---|---|---|---|---|
| Floor U (`floor_u`) — Benefuture vs Status-Quo (Stressed) | 102.488 | 79.722 | +22.766 ± 3.694 | +6.16 | [15.377, 30.154] | yes |
| Floor H (`floor_h`) — Benefuture vs Status-Quo (Stressed) | 103.093 | 79.731 | +23.362 ± 3.579 | +6.53 | [16.204, 30.520] | yes |
| Median U (`median_u`) — Benefuture vs Status-Quo (Stressed) | 119.993 | 97.136 | +22.857 ± 3.828 | +5.97 | [15.201, 30.512] | yes |
| Median H (`median_h`) — Benefuture vs Status-Quo (Stressed) | 119.893 | 97.299 | +22.594 ± 3.717 | +6.08 | [15.160, 30.028] | yes |
| Worst drop (`worst_drop`) — Benefuture vs Status-Quo (Stressed) | 12.281 | 37.364 | -25.083 ± 5.746 | -4.37 | [-36.575, -13.591] | no |
| Governance accuracy (`gov_acc`) — Benefuture vs Status-Quo (Stressed) | 0.960 | 0.962 | -0.002 ± 0.001 | -1.36 | [-0.005, 0.001] | no |
| Floor U (`floor_u`) — Benefuture vs Status-Quo (Unstressed) | 102.322 | 83.193 | +19.128 ± 3.069 | +6.23 | [12.991, 25.266] | yes |
| Floor H (`floor_h`) — Benefuture vs Status-Quo (Unstressed) | 101.625 | 83.942 | +17.683 ± 3.076 | +5.75 | [11.531, 23.835] | yes |
| Median U (`median_u`) — Benefuture vs Status-Quo (Unstressed) | 119.582 | 98.451 | +21.131 ± 3.398 | +6.22 | [14.335, 27.926] | yes |
| Median H (`median_h`) — Benefuture vs Status-Quo (Unstressed) | 118.599 | 98.933 | +19.666 ± 3.519 | +5.59 | [12.627, 26.705] | yes |
| Worst drop (`worst_drop`) — Benefuture vs Status-Quo (Unstressed) | 5.166 | 4.617 | +0.549 ± 0.453 | +1.21 | [-0.357, 1.456] | no |
| Governance accuracy (`gov_acc`) — Benefuture vs Status-Quo (Unstressed) | 0.960 | 0.961 | -0.001 ± 0.001 | -0.92 | [-0.004, 0.001] | no |
| Floor U (`floor_u`) — Stressed vs Unstressed (Benefuture) | 102.488 | 102.322 | +0.166 ± 1.119 | +0.15 | [-2.072, 2.404] | no |
| Floor H (`floor_h`) — Stressed vs Unstressed (Benefuture) | 103.093 | 101.625 | +1.468 ± 1.057 | +1.39 | [-0.646, 3.582] | no |
| Median U (`median_u`) — Stressed vs Unstressed (Benefuture) | 119.993 | 119.582 | +0.411 ± 1.149 | +0.36 | [-1.887, 2.710] | no |
| Median H (`median_h`) — Stressed vs Unstressed (Benefuture) | 119.893 | 118.599 | +1.295 ± 1.038 | +1.25 | [-0.781, 3.370] | no |
| Worst drop (`worst_drop`) — Stressed vs Unstressed (Benefuture) | 12.281 | 5.166 | +7.115 ± 3.644 | +1.95 | [-0.174, 14.403] | no |
| Governance accuracy (`gov_acc`) — Stressed vs Unstressed (Benefuture) | 0.960 | 0.960 | +0.000 ± 0.001 | +0.46 | [-0.001, 0.002] | no |
| Floor U (`floor_u`) — Stressed vs Unstressed (Status-Quo) | 79.722 | 83.193 | -3.471 ± 3.236 | -1.07 | [-9.944, 3.001] | no |
| Floor H (`floor_h`) — Stressed vs Unstressed (Status-Quo) | 79.731 | 83.942 | -4.211 ± 3.345 | -1.26 | [-10.902, 2.480] | no |
| Median U (`median_u`) — Stressed vs Unstressed (Status-Quo) | 97.136 | 98.451 | -1.315 ± 3.574 | -0.37 | [-8.463, 5.834] | no |
| Median H (`median_h`) — Stressed vs Unstressed (Status-Quo) | 97.299 | 98.933 | -1.633 ± 3.622 | -0.45 | [-8.878, 5.612] | no |
| Worst drop (`worst_drop`) — Stressed vs Unstressed (Status-Quo) | 37.364 | 4.617 | +32.747 ± 6.185 | +5.29 | [20.377, 45.118] | yes |
| Governance accuracy (`gov_acc`) — Stressed vs Unstressed (Status-Quo) | 0.962 | 0.961 | +0.001 ± 0.000 | +2.81 | [0.000, 0.002] | no |


## 3. 100-Year Coupled Century World (4 factorial arms) (`steps = 1200`, `epoch = 25`, `m5_decisions = 1200`, `1:32` seeds, 68.5 min)

| Comparison | Mean A | Mean B | Paired Diff ± SE | `z` | 95% CI | `z >= 3` |
|---|---|---|---|---|---|---|
| Floor U (`floor_u`) — Benefuture vs Status-Quo (Stressed) | 513.184 | 302.559 | +210.625 ± 36.874 | +5.71 | [136.877, 284.372] | yes |
| Floor H (`floor_h`) — Benefuture vs Status-Quo (Stressed) | 509.444 | 301.147 | +208.297 ± 36.739 | +5.67 | [134.820, 281.775] | yes |
| Median U (`median_u`) — Benefuture vs Status-Quo (Stressed) | 550.513 | 331.386 | +219.128 ± 39.162 | +5.60 | [140.803, 297.452] | yes |
| Median H (`median_h`) — Benefuture vs Status-Quo (Stressed) | 547.972 | 329.068 | +218.904 ± 38.976 | +5.62 | [140.952, 296.856] | yes |
| Worst drop (`worst_drop`) — Benefuture vs Status-Quo (Stressed) | 14.566 | 16.010 | -1.445 ± 5.950 | -0.24 | [-13.345, 10.456] | no |
| Governance accuracy (`gov_acc`) — Benefuture vs Status-Quo (Stressed) | 0.953 | 0.955 | -0.001 ± 0.002 | -0.79 | [-0.005, 0.002] | no |
| Floor U (`floor_u`) — Benefuture vs Status-Quo (Unstressed) | 509.886 | 337.975 | +171.912 ± 36.060 | +4.77 | [99.791, 244.033] | yes |
| Floor H (`floor_h`) — Benefuture vs Status-Quo (Unstressed) | 507.290 | 334.857 | +172.432 ± 35.542 | +4.85 | [101.348, 243.517] | yes |
| Median U (`median_u`) — Benefuture vs Status-Quo (Unstressed) | 546.707 | 367.283 | +179.424 ± 37.807 | +4.75 | [103.811, 255.037] | yes |
| Median H (`median_h`) — Benefuture vs Status-Quo (Unstressed) | 544.057 | 364.851 | +179.206 ± 37.578 | +4.77 | [104.049, 254.363] | yes |
| Worst drop (`worst_drop`) — Benefuture vs Status-Quo (Unstressed) | 6.001 | 6.415 | -0.414 ± 0.634 | -0.65 | [-1.683, 0.854] | no |
| Governance accuracy (`gov_acc`) — Benefuture vs Status-Quo (Unstressed) | 0.952 | 0.954 | -0.002 ± 0.001 | -1.54 | [-0.005, 0.001] | no |
| Floor U (`floor_u`) — Stressed vs Unstressed (Benefuture) | 513.184 | 509.886 | +3.298 ± 7.301 | +0.45 | [-11.305, 17.900] | no |
| Floor H (`floor_h`) — Stressed vs Unstressed (Benefuture) | 509.444 | 507.290 | +2.154 ± 7.205 | +0.30 | [-12.256, 16.564] | no |
| Median U (`median_u`) — Stressed vs Unstressed (Benefuture) | 550.513 | 546.707 | +3.806 ± 7.635 | +0.50 | [-11.464, 19.076] | no |
| Median H (`median_h`) — Stressed vs Unstressed (Benefuture) | 547.972 | 544.057 | +3.915 ± 7.377 | +0.53 | [-10.838, 18.669] | no |
| Worst drop (`worst_drop`) — Stressed vs Unstressed (Benefuture) | 14.566 | 6.001 | +8.565 ± 3.823 | +2.24 | [0.918, 16.212] | no |
| Governance accuracy (`gov_acc`) — Stressed vs Unstressed (Benefuture) | 0.953 | 0.952 | +0.001 ± 0.001 | +1.27 | [-0.001, 0.003] | no |
| Floor U (`floor_u`) — Stressed vs Unstressed (Status-Quo) | 302.559 | 337.975 | -35.415 ± 32.527 | -1.09 | [-100.469, 29.638] | no |
| Floor H (`floor_h`) — Stressed vs Unstressed (Status-Quo) | 301.147 | 334.857 | -33.711 ± 32.265 | -1.04 | [-98.241, 30.820] | no |
| Median U (`median_u`) — Stressed vs Unstressed (Status-Quo) | 331.386 | 367.283 | -35.898 ± 34.219 | -1.05 | [-104.335, 32.540] | no |
| Median H (`median_h`) — Stressed vs Unstressed (Status-Quo) | 329.068 | 364.851 | -35.783 ± 33.967 | -1.05 | [-103.716, 32.150] | no |
| Worst drop (`worst_drop`) — Stressed vs Unstressed (Status-Quo) | 16.010 | 6.415 | +9.595 ± 3.863 | +2.48 | [1.869, 17.321] | no |
| Governance accuracy (`gov_acc`) — Stressed vs Unstressed (Status-Quo) | 0.955 | 0.954 | +0.000 ± 0.001 | +0.22 | [-0.001, 0.002] | no |


## 4. High-Seed Sweep: Open Question 8.85 (800-step Better-Models Takeover, `1:64` seeds, 10.0 min)

- **Takeover regime (`:decay`)**: `64 / 64` (100.0%, 95% interval `[0.941, 1.000]`)
- **Takeover regime (`:window`)**: `63 / 64` (98.4%, 95% interval `[0.914, 0.997]`)

| Metric (`1:64` paired seeds) | `:decay` Mean | `:window` Mean | Paired Diff ± SE | `z` | 95% CI |
|---|---|---|---|---|---|
| Takeover count per run | 2.375 | 2.781 | -0.406 ± 0.129 | -3.14 | [-0.665, -0.148] |
| Own-currency pricing share | 0.651 | 0.589 | +0.062 ± 0.013 | +4.67 | [0.035, 0.088] |
| Floor understanding growth (`floor_u`) | 495.578 | 483.580 | +11.998 ± 6.312 | +1.90 | [-0.626, 24.623] |


