# UW16 stage 2b: debts in their own domain (seeds 1401 to 1432, 120 months, births on, paired with main, z = 2)

Ran on this branch after the fading of old marks was taken out (commit `2edc7151`). **These are the same seeds as the run
before the removal**, so they are not fresh evidence; the `off` rows are unchanged from that run. `off` is
`currencies_apart = false` (checked bit for bit against main on two living seeds before the 8.260 merge). Predictions were
fixed in COORDINATION before the code.

| Prediction | Result |
|---|---|
| 1. No payment made or refused in one currency because of another; none from a negative balance | Acts: held (0 short payments; refused for another currency 0, main 64 and 71). **Missed as worded**: the clusters still pool every currency into one reserve and pay purses into one (not built: no rule says which currency they mint or spend) |
| 2. Acts carried out change by under 3% | Held: 0.000% [0.000, 0.000]; stress 0.000% [0.000, 0.000] |
| 3. Of agents negative in a currency 12 months or more, 80% still act, a third act in that currency | Held: 238 of 244 (98%), 225 (92%); stress 226 of 234 (97%), 218 (93%). Main: the same counts |
| 4. Floor and median of happiness within 1 point, understanding within 0.1 SD (SD 9.9) | Held: every difference 0.000 [0.000, 0.000], both pairs |
| 5. A stopped slanderer is priced within 10% of an honest agent, one that goes on is not (8 seeds, 21 to 28) | As main: stopped 0.960 [0.909, 1.011] (held on the mean); going 0.925 [0.872, 0.977], not separated from 0.9 (**not held** as worded). Going is below stopped, paired over the seeds |

In the living world the switch now changes no reading but the refusal count: every column of the 64 paired runs is equal
except `refused_other`. On seed 1401 the three acts main refused on the summed balance are refused by the resources check
instead (refused for price 567 to 564, for resources 14 to 17). The toy worlds of `P110` are where it binds. The
differences of the run before the removal (acts -1.10% [-2.17, -0.03]) therefore came from the fading.

seeds 32; mean population SD of understanding at the start 9.93

== on against off
| reading | off | on | on minus off |
|---|---|---|---|
| floor_h | 38.438 | 38.438 | 0.000 [0.000, 0.000] |
| median_h | 51.411 | 51.411 | 0.000 [0.000, 0.000] |
| floor_u | 42.842 | 42.842 | 0.000 [0.000, 0.000] |
| median_u | 52.236 | 52.236 | 0.000 [0.000, 0.000] |
| deaths | 9.750 | 9.750 | 0.000 [0.000, 0.000] |
| alive | 129.719 | 129.719 | 0.000 [0.000, 0.000] |
| actions | 450.562 | 450.562 | 0.000 [0.000, 0.000] |
| actions, relative | | | 0.000 [0.000, 0.000] % |
off: short payments 0, refused for another currency 64, cluster purses paid into one currency 1536; debtor agents 244, still active 238, working in that currency 225; agent-currency debts 440, active 432, worked in 351
on: short payments 0, refused for another currency 0, cluster purses paid into one currency 1536; debtor agents 244, still active 238, working in that currency 225; agent-currency debts 440, active 432, worked in 351

== stress_on against stress_off
| reading | off | on | on minus off |
|---|---|---|---|
| floor_h | 18.059 | 18.059 | 0.000 [0.000, 0.000] |
| median_h | 46.102 | 46.102 | 0.000 [0.000, 0.000] |
| floor_u | 42.621 | 42.621 | 0.000 [0.000, 0.000] |
| median_u | 52.193 | 52.193 | 0.000 [0.000, 0.000] |
| deaths | 9.938 | 9.938 | 0.000 [0.000, 0.000] |
| alive | 129.500 | 129.500 | 0.000 [0.000, 0.000] |
| actions | 430.031 | 430.031 | 0.000 [0.000, 0.000] |
| actions, relative | | | 0.000 [0.000, 0.000] % |
stress_off: short payments 0, refused for another currency 71, cluster purses paid into one currency 1536; debtor agents 234, still active 226, working in that currency 218; agent-currency debts 416, active 402, worked in 331
stress_on: short payments 0, refused for another currency 0, cluster purses paid into one currency 1536; debtor agents 234, still active 226, working in that currency 218; agent-currency debts 416, active 402, worked in 331
