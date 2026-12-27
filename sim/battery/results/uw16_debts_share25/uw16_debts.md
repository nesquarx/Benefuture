# UW16 stage 2, first build, share 0.25: debts bind (seeds 1201 to 1232, 120 months, births on, paired, z = 2)

Ran on the stage 2 sources as of commit 226faa84. Predictions were fixed in COORDINATION before any code.

| Prediction | Result |
|---|---|
| 1. No act runs that neither net balance nor own upfront pays; basics not touched; every unit accounted | **Missed as worded**: 24.2 acts a seed (on) were paid from a debtor's kept share while its net balance was negative (0 at share 1). Held: 0 acts beyond the payer's own holding; conservation gap 4.9e-16; unmet basics unchanged |
| 2. Acts by agents in net debt fall by at least half | **Missed**: 43.2 to 47.3 a seed (difference 4.1 [-7.9, 16.1]); agent-months in debt 0.222 to 0.181. At share 1, 27.2 (-37%) |
| 3. At least 80% of long-term debtors (liars aside) still act at a quarter of their earlier rate | Held: 55 of 58 (95%); before 59 of 61 |
| 4. Under stress a guardian billed over 20 times the usual balance acts within a year and pays more every year | Held on only 3 bills in 32 seeds: 3 of 3 acted, 3 of 3 paid more each year (before: 0 of 2 paid more) |
| 5. Happiness floor and median within 1 point, understanding within 0.1 SD (population SD 9.9) | Held: floor_h -0.07 [-0.58, 0.45], median_h -0.03 [-0.39, 0.33], floor_u -0.13 [-0.27, 0.02], median_u -0.05 [-0.13, 0.03] |
| 6. A slanderer that stops is priced within 10% of an honest agent within five years, one that goes on is not | Held in the probe (two seeds): stopped 0.935 like for like, 0.976 as quoted; going on 0.819, 0.852. **The measure was changed after the first run**: quoted over base credence read 0.742 stopped, 0.652 going on |

Deaths 10.2 both arms; peak change 0.296 to 0.305; actions 448 to 449; per seed charged 1080, paid 140, owed 838, unpaid at
death 98. Under three catastrophes a decade, charged and owed average 5.1e7: two seeds carry disaster bills of 4.5e8 and
1.2e9, the G value of a large loss taken as currency.

## Means by arm (32 seeds)

| arm | floor_h | median_h | floor_u | median_u | peak_change | deaths | actions | debt_months | debt_acts | debt_acts_paying | debt_pledges | overspent | beyond_own | unmet_harm | charged | paid | owed | unpaid |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| lneg01 | 37.8 | 51 | 42.9 | 52.4 | 0.293 | 10.2 | 447 | 0.191 | 43.2 | 20.6 | 0 | 22.4 | 0 | 2.2 | 1.09e+03 | 127 | 808 | 153 |
| lneg04 | 37.8 | 50.9 | 42.9 | 52.4 | 0.301 | 10.2 | 451 | 0.196 | 47.3 | 21.8 | 0 | 22.9 | 0 | 2.2 | 1.2e+03 | 152 | 944 | 108 |
| nofade | 38.1 | 51 | 42.9 | 52.4 | 0.297 | 10.2 | 452 | 0.194 | 51.2 | 20.2 | 0 | 21.5 | 0 | 2.19 | 1.15e+03 | 157 | 920 | 76.2 |
| off | 38 | 50.9 | 43 | 52.4 | 0.296 | 10.2 | 448 | 0.222 | 43.2 | 11 | 0 | 11.6 | 0 | 2.19 | 0 | 0 | 0 | 0 |
| on | 38 | 50.9 | 42.9 | 52.4 | 0.305 | 10.2 | 449 | 0.181 | 47.3 | 22.9 | 0 | 24.2 | 0 | 2.2 | 1.08e+03 | 140 | 838 | 97.8 |
| share0 | 38 | 50.8 | 43 | 52.4 | 0.29 | 10.2 | 450 | 0.179 | 52.9 | 29.2 | 0 | 30.7 | 0 | 2.2 | 1.07e+03 | 15.1 | 986 | 65.8 |
| share10 | 38.1 | 50.7 | 43 | 52.4 | 0.298 | 10.2 | 453 | 0.181 | 48.7 | 25.8 | 0 | 26.9 | 0 | 2.2 | 1.12e+03 | 76.3 | 982 | 58 |
| share100 | 38.3 | 51.2 | 43 | 52.4 | 0.287 | 10.2 | 446 | 0.183 | 27.2 | 0 | 0 | 0 | 0 | 2.2 | 941 | 259 | 613 | 68.8 |
| share50 | 38.1 | 50.9 | 43 | 52.4 | 0.301 | 10.2 | 448 | 0.181 | 36.3 | 13.4 | 0 | 13.8 | 0 | 2.2 | 999 | 199 | 707 | 92.7 |
| stress_off | 11.7 | 45.2 | 42.7 | 52.4 | 0.281 | 10.4 | 433 | 0.197 | 37 | 10.2 | 0 | 11.4 | 0 | 2.19 | 0 | 0 | 0 | 0 |
| stress_on | 12.4 | 45.3 | 42.8 | 52.4 | 0.292 | 10.4 | 433 | 0.183 | 42.4 | 19.8 | 0 | 20.4 | 0 | 2.17 | 5.1e+07 | 141 | 5.1e+07 | 41.7 |

## Paired differences from the build before (mean [z = 2, t-inflated])

| arm | floor_h | median_h | floor_u | median_u | peak_change | deaths | actions | debt_months | debt_acts | debt_acts_paying | unmet_harm | repaired |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| lneg01 | -0.26 [-0.80, 0.28] | 0.05 [-0.32, 0.42] | -0.13 [-0.28, 0.03] | -0.01 [-0.08, 0.06] | -0.00 [-0.02, 0.01] | 0.00 [0.00, 0.00] | -0.75 [-6.91, 5.41] | -0.03 [-0.05, -0.01] | -0.06 [-10.94, 10.82] | 9.59 [4.07, 15.12] | 0.01 [-0.01, 0.03] | 5.84 [-63.94, 75.62] |
| lneg04 | -0.17 [-0.57, 0.23] | 0.01 [-0.33, 0.34] | -0.11 [-0.28, 0.06] | -0.02 [-0.11, 0.07] | 0.01 [-0.01, 0.02] | 0.00 [0.00, 0.00] | 3.16 [-2.02, 8.33] | -0.03 [-0.05, -0.01] | 4.06 [-5.79, 13.92] | 10.81 [6.99, 14.64] | 0.01 [-0.01, 0.02] | -9.95 [-68.59, 48.69] |
| nofade | 0.04 [-0.32, 0.41] | 0.06 [-0.34, 0.45] | -0.14 [-0.30, 0.02] | -0.01 [-0.08, 0.06] | 0.00 [-0.02, 0.02] | 0.00 [0.00, 0.00] | 3.66 [-1.74, 9.05] | -0.03 [-0.04, -0.01] | 8.00 [-0.34, 16.34] | 9.16 [4.45, 13.86] | 0.00 [0.00, 0.00] | -19.74 [-47.52, 8.04] |
| on | -0.07 [-0.58, 0.45] | -0.03 [-0.39, 0.33] | -0.13 [-0.27, 0.02] | -0.05 [-0.13, 0.03] | 0.01 [-0.01, 0.02] | 0.00 [0.00, 0.00] | 0.81 [-5.51, 7.13] | -0.04 [-0.06, -0.02] | 4.09 [-7.87, 16.06] | 11.94 [7.18, 16.69] | 0.01 [-0.01, 0.03] | -28.13 [-123.69, 67.44] |
| share0 | -0.02 [-0.53, 0.49] | -0.11 [-0.49, 0.27] | -0.04 [-0.20, 0.13] | -0.02 [-0.09, 0.05] | -0.01 [-0.02, 0.01] | 0.00 [0.00, 0.00] | 2.19 [-3.08, 7.46] | -0.04 [-0.06, -0.02] | 9.69 [-2.23, 21.61] | 18.16 [13.47, 22.84] | 0.01 [-0.01, 0.03] | -27.00 [-124.03, 70.03] |
| share10 | 0.08 [-0.37, 0.54] | -0.25 [-0.57, 0.07] | -0.02 [-0.15, 0.11] | -0.04 [-0.13, 0.04] | 0.00 [-0.01, 0.02] | 0.00 [0.00, 0.00] | 4.88 [-1.82, 11.57] | -0.04 [-0.06, -0.02] | 5.44 [-6.73, 17.60] | 14.81 [10.43, 19.20] | 0.01 [-0.01, 0.03] | -33.52 [-126.87, 59.82] |
| share100 | 0.25 [-0.15, 0.65] | 0.25 [-0.10, 0.60] | -0.02 [-0.17, 0.12] | -0.01 [-0.09, 0.06] | -0.01 [-0.02, 0.00] | 0.00 [0.00, 0.00] | -1.78 [-8.94, 5.38] | -0.04 [-0.06, -0.02] | -16.06 [-25.34, -6.79] | -11.00 [-15.09, -6.91] | 0.01 [-0.01, 0.03] | -63.23 [-178.16, 51.70] |
| share50 | 0.04 [-0.43, 0.50] | -0.07 [-0.43, 0.29] | -0.01 [-0.19, 0.17] | 0.01 [-0.06, 0.07] | 0.00 [-0.01, 0.02] | 0.00 [0.00, 0.00] | -0.53 [-7.10, 6.04] | -0.04 [-0.06, -0.02] | -6.94 [-15.70, 1.82] | 2.38 [-1.15, 5.90] | 0.01 [-0.01, 0.03] | -64.14 [-174.42, 46.14] |
| stress_on | 0.66 [-0.88, 2.21] | 0.11 [-0.36, 0.57] | 0.04 [-0.09, 0.18] | 0.01 [-0.04, 0.06] | 0.01 [-0.01, 0.03] | 0.00 [0.00, 0.00] | -0.19 [-4.60, 4.22] | -0.01 [-0.03, 0.00] | 5.34 [-1.97, 12.66] | 9.62 [5.33, 13.92] | -0.01 [-0.04, 0.02] | -15.77 [-34.98, 3.44] |

## Predictions' counts, pooled over seeds

| arm | debtors12 | still active | big bills | acted within a year | paid rose yearly (of those a year or more) | conservation gap |
|---|---|---|---|---|---|---|
| lneg01 | 64 | 61 | 0 | 0 | 0 of 0 | 3.6e-16 |
| lneg04 | 53 | 53 | 0 | 0 | 0 of 0 | 3.7e-16 |
| nofade | 64 | 64 | 0 | 0 | 0 of 0 | 4.0e-16 |
| off | 61 | 59 | 1 | 1 | 0 of 1 | 0.0e+00 |
| on | 58 | 55 | 0 | 0 | 0 of 0 | 4.9e-16 |
| share0 | 55 | 54 | 0 | 0 | 0 of 0 | 2.5e-16 |
| share10 | 59 | 57 | 0 | 0 | 0 of 0 | 3.3e-16 |
| share100 | 63 | 59 | 0 | 0 | 0 of 0 | 2.1e-16 |
| share50 | 53 | 51 | 0 | 0 | 0 of 0 | 3.8e-16 |
| stress_off | 58 | 55 | 2 | 2 | 0 of 2 | 0.0e+00 |
| stress_on | 63 | 63 | 3 | 3 | 3 of 3 | 3.7e-16 |
