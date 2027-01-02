# Long-Horizon & Century Coupled Battery Report (L3.1–L3.3; 8.64, 8.81, 8.85, 8.86)

- **Commit**: `06c2fd0d`
- **Threads**: `1`
- **Status**: `IN PROGRESS` (10.9 minutes elapsed)
- **Coupling Mode**: `continuous = true` (persistent M3c state across epochs, L3.4 / `run_coupled`)
- **Significance Standard**: Exploratory `z = 2.0`; **README / formal claim bar `z = 3.0`**, contiguous paired seeds `1:N`.
- **Pre-stated Hypotheses & Smallest Effects That Matter (`L3.3`)**:
  - *Mechanisms (`:bf` vs `:status_quo`)*: Under identical world, adversaries, noise, and shocks (`L3.1`), Benefuture (`:decay`, `advap = true`, `ratchet_k = 3`, `:eb`, `dormant_flags`, `bf_unified()`) yields higher `floor_u`, `floor_h`, `median_u`, `median_h`, smaller `worst_drop`, and higher `gov_acc` than `:status_quo` (`:window`, `advap = false`, `ratchet_k = 0`, `:normal`), with strongest advantage under `:stressed`.
  - *Stress (`:stressed` vs `:unstressed`)*: Catastrophes, outages, and metric capture degrade `floor_u`, `floor_h`, and `worst_drop` relative to `:unstressed` (which keeps breakthroughs and baseline hazards/deceivers equal).
  - *Smallest Effects That Matter*: `|Δ floor| >= 2.0`, `|Δ median| >= 2.0`, `|Δ worst_drop| >= 1.0`, `|Δ gov_acc| >= 0.01` (`1.0 pp`), at `z >= 3.0`.

## 1. 10-Year Coupled World (`:bf` × `:status_quo` × `:stressed` × `:unstressed`) (`steps = 120`, `epoch = 24`, `m5_decisions = 120`, `1:32` seeds, 10.9 min)

| Comparison | Mean A | Mean B | Paired Diff ± SE | `z` | 95% CI | `z >= 3` |
|---|---|---|---|---|---|---|
| Floor U (`floor_u`) — Benefuture vs Status-Quo (Stressed) | 5.311 | 5.269 | +0.042 ± 0.080 | +0.52 | [-0.118, 0.202] | no |
| Floor H (`floor_h`) — Benefuture vs Status-Quo (Stressed) | 1.274 | 0.830 | +0.443 ± 0.198 | +2.24 | [0.047, 0.839] | no |
| Median U (`median_u`) — Benefuture vs Status-Quo (Stressed) | 2.918 | 2.871 | +0.046 ± 0.040 | +1.15 | [-0.034, 0.126] | no |
| Median H (`median_h`) — Benefuture vs Status-Quo (Stressed) | 0.134 | -0.372 | +0.506 ± 0.096 | +5.26 | [0.314, 0.699] | yes |
| Worst drop (`worst_drop`) — Benefuture vs Status-Quo (Stressed) | 8.600 | 8.812 | -0.212 ± 0.262 | -0.81 | [-0.737, 0.313] | no |
| Governance accuracy (`gov_acc`) — Benefuture vs Status-Quo (Stressed) | 0.991 | 0.992 | -0.001 ± 0.003 | -0.39 | [-0.007, 0.005] | no |
| Floor U (`floor_u`) — Benefuture vs Status-Quo (Unstressed) | 5.314 | 5.235 | +0.079 ± 0.059 | +1.35 | [-0.038, 0.196] | no |
| Floor H (`floor_h`) — Benefuture vs Status-Quo (Unstressed) | 1.028 | 0.869 | +0.159 ± 0.179 | +0.89 | [-0.199, 0.518] | no |
| Median U (`median_u`) — Benefuture vs Status-Quo (Unstressed) | 2.930 | 2.854 | +0.077 ± 0.032 | +2.43 | [0.014, 0.140] | no |
| Median H (`median_h`) — Benefuture vs Status-Quo (Unstressed) | -0.088 | -0.409 | +0.321 ± 0.121 | +2.66 | [0.080, 0.563] | no |
| Worst drop (`worst_drop`) — Benefuture vs Status-Quo (Unstressed) | 8.363 | 8.639 | -0.277 ± 0.278 | -0.99 | [-0.834, 0.280] | no |
| Governance accuracy (`gov_acc`) — Benefuture vs Status-Quo (Unstressed) | 0.990 | 0.989 | +0.001 ± 0.003 | +0.35 | [-0.006, 0.008] | no |
| Floor U (`floor_u`) — Stressed vs Unstressed (Benefuture) | 5.311 | 5.314 | -0.003 ± 0.057 | -0.05 | [-0.118, 0.111] | no |
| Floor H (`floor_h`) — Stressed vs Unstressed (Benefuture) | 1.274 | 1.028 | +0.245 ± 0.191 | +1.28 | [-0.138, 0.628] | no |
| Median U (`median_u`) — Stressed vs Unstressed (Benefuture) | 2.918 | 2.930 | -0.013 ± 0.025 | -0.51 | [-0.062, 0.036] | no |
| Median H (`median_h`) — Stressed vs Unstressed (Benefuture) | 0.134 | -0.088 | +0.222 ± 0.110 | +2.01 | [0.001, 0.443] | no |
| Worst drop (`worst_drop`) — Stressed vs Unstressed (Benefuture) | 8.600 | 8.363 | +0.237 ± 0.166 | +1.43 | [-0.094, 0.569] | no |
| Governance accuracy (`gov_acc`) — Stressed vs Unstressed (Benefuture) | 0.991 | 0.990 | +0.001 ± 0.003 | +0.42 | [-0.004, 0.006] | no |
| Floor U (`floor_u`) — Stressed vs Unstressed (Status-Quo) | 5.269 | 5.235 | +0.034 ± 0.036 | +0.95 | [-0.038, 0.105] | no |
| Floor H (`floor_h`) — Stressed vs Unstressed (Status-Quo) | 0.830 | 0.869 | -0.039 ± 0.170 | -0.23 | [-0.378, 0.301] | no |
| Median U (`median_u`) — Stressed vs Unstressed (Status-Quo) | 2.871 | 2.854 | +0.018 ± 0.027 | +0.67 | [-0.036, 0.071] | no |
| Median H (`median_h`) — Stressed vs Unstressed (Status-Quo) | -0.372 | -0.409 | +0.038 ± 0.119 | +0.32 | [-0.200, 0.275] | no |
| Worst drop (`worst_drop`) — Stressed vs Unstressed (Status-Quo) | 8.812 | 8.639 | +0.172 ± 0.235 | +0.73 | [-0.298, 0.643] | no |
| Governance accuracy (`gov_acc`) — Stressed vs Unstressed (Status-Quo) | 0.992 | 0.989 | +0.003 ± 0.003 | +1.07 | [-0.003, 0.010] | no |


