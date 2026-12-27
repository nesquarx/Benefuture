# UW16 stage 2, second build, share 1: debts bind (seeds 1233 to 1264, 120 months, births on, paired, z = 2)

Ran on commit 075b83bd. Predictions were fixed in COORDINATION (on main) before the run. The first build (share 0.25, seeds
1201 to 1232) is in `uw16_debts_share25/`.

| Prediction | Main | Stress (three catastrophes a decade) |
|---|---|---|
| 1. No act is paid from a net debtor's balance | Held: 0 (19.5 a seed before); conservation gap 2.2e-16; no unmet basics in either arm | Held: 0 (17.3 before); gap 3.5e-16 |
| 2. Acts by agents in net debt fall by at least 20% | Held: 48.6 to 29.5 a seed, -39% [-53, -25] | Held: 46.6 to 27.5, -41% [-57, -25] |
| 3. At least 80% of long-term debtors (liars aside) still act at a quarter of their earlier rate | Held: 58 of 64 (91%; before 65 of 67) | Held: 66 of 69 (96%; before 67 of 68) |
| 4. A guardian billed over 20 times the usual balance acts within a year and pays more every year (not judged under 10 bills) | Not judged: no bill | Not judged: 1 bill (acted, paid more each year) |
| 5. Happiness floor and median within 1 point, understanding within 0.1 SD | Held: floor_h 0.01 [-0.42, 0.43], median_h -0.00 [-0.26, 0.26], floor_u -0.05 [-0.17, 0.07] | Median and understanding held; floor_h -0.39 [-1.68, 0.89]: within 1 as a mean, not shown by the interval |

Deaths 11.3 both arms (stress 11.8 both); the best living being's change of understanding 0.351 to 0.345 (stress 0.340 to
0.347); actions 451 to 446 (stress 435 to 431). Per seed charged 1110, paid 308, owed 729, unpaid at death 73; under stress
charged and owed average 5.55e6, from one bill of 1.8e8 (seed 1246).

**Prediction 6** (probe, two seeds): a stopped slanderer is priced at 0.935 of an honest agent like for like (0.976 as
quoted), one that goes on at 0.819 (0.852). The measure was changed after its first run: quoted over base credence read
0.742 stopped and 0.652 going on. **Prediction 4** rested on 3 bills in the first build and 1 here; it is not claimed.

**A bill that can never be paid.** At share 1 such an account keeps nothing, so only acts whose own upfront pays their price
are open (by construction, `may_spend_ref`). It still acts: after the bill 8.5 and 5.5 acts a year (seeds 1207 and 1208,
about 5 and 4.5 before), 4.4 a year on seed 1246 (3.7 before), none of them priced. Whether keeping nothing discourages work
is not testable while accounts do not choose how much to work.

## Means by arm (32 seeds)

| arm | floor_h | median_h | floor_u | median_u | peak_change | deaths | actions | debt_months | debt_acts | debt_acts_paying | debt_pledges | overspent | beyond_own | unmet_harm | charged | paid | owed | unpaid |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| off | 37.7 | 50.6 | 42.7 | 52.2 | 0.351 | 11.3 | 451 | 0.228 | 48.6 | 17.8 | 0 | 19.5 | 0 | 0 | 0 | 0 | 0 | 0 |
| on | 37.7 | 50.6 | 42.6 | 52.3 | 0.345 | 11.3 | 446 | 0.207 | 29.5 | 0 | 0 | 0 | 0 | 0 | 1.11e+03 | 308 | 729 | 72.5 |
| stress_off | 15.5 | 46.1 | 42.6 | 52.2 | 0.34 | 11.8 | 435 | 0.221 | 46.6 | 15.7 | 0 | 17.3 | 0 | 0 | 0 | 0 | 0 | 0 |
| stress_on | 15.1 | 46.4 | 42.5 | 52.2 | 0.347 | 11.8 | 431 | 0.201 | 27.5 | 0 | 0 | 0 | 0 | 0 | 5.55e+06 | 299 | 5.55e+06 | 22.3 |

## Paired differences from the build before (mean [z = 2, t-inflated])

| arm | floor_h | median_h | floor_u | median_u | peak_change | deaths | actions | debt_months | debt_acts | debt_acts_paying | unmet_harm | repaired |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| on | 0.01 [-0.42, 0.43] | -0.00 [-0.26, 0.26] | -0.05 [-0.17, 0.07] | 0.02 [-0.05, 0.08] | -0.01 [-0.02, 0.01] | 0.00 [0.00, 0.00] | -4.72 [-10.11, 0.68] | -0.02 [-0.04, -0.00] | -19.12 [-25.94, -12.31] | -17.84 [-21.53, -14.16] | 0.00 [0.00, 0.00] | -0.27 [-202.78, 202.23] |
| stress_on | -0.39 [-1.68, 0.89] | 0.26 [-0.21, 0.72] | -0.05 [-0.21, 0.11] | 0.01 [-0.05, 0.07] | 0.01 [-0.01, 0.02] | 0.00 [0.00, 0.00] | -3.81 [-8.51, 0.89] | -0.02 [-0.04, -0.00] | -19.06 [-26.37, -11.75] | -15.69 [-20.29, -11.09] | 0.00 [0.00, 0.00] | 98.25 [-132.92, 329.41] |

## Predictions' counts, pooled over seeds

| arm | debtors12 | still active | big bills | acted within a year | paid rose yearly (of those a year or more) | conservation gap |
|---|---|---|---|---|---|---|
| off | 67 | 65 | 0 | 0 | 0 of 0 | 0.0e+00 |
| on | 64 | 58 | 0 | 0 | 0 of 0 | 2.2e-16 |
| stress_off | 68 | 67 | 1 | 1 | 0 of 1 | 0.0e+00 |
| stress_on | 69 | 66 | 1 | 1 | 1 of 1 | 3.5e-16 |
