# UW16 stage 2b: debts in their own domain (seeds 1401 to 1432, 120 months, births on, paired with main, z = 2)

Ran on the sources of this branch at its battery commit; `off` is `currencies_apart = false`, checked bit for bit against main
on two living seeds. Predictions were fixed in COORDINATION before the code.

| Prediction | Result |
|---|---|
| 1. No payment made or refused in one currency because of another; none from a negative balance | Acts: held (0 short payments; refused for another currency 0, main 64 and 71). **Missed as worded**: the clusters still pool every currency into one reserve and pay purses into one (not built: no rule says which currency they mint or spend) |
| 2. Acts carried out change by under 3% | Held: -1.10% [-2.17, -0.03]; stress 0.32% [-0.97, 1.61] |
| 3. Of agents negative in a currency 12 months or more, 80% still act, a third act in that currency | Held: 235 of 237 (99%), 218 (92%); stress 243 of 247, 225. Main: 238 of 244, 225; stress 226 of 234, 218 |
| 4. Floor and median of happiness within 1 point, understanding within 0.1 SD (SD 9.9) | Held; under stress the happiness floor's interval is too wide to say: -0.55 [-1.87, 0.77] |
| 5. A stopped slanderer is priced within 10% of an honest agent, one that goes on is not (8 fresh seeds, 21 to 28) | Point estimates hold: stopped 0.961, going 0.888. Per seed [0.90, 1.01] and [0.83, 0.95], so going on is not separated from 0.9. Main already priced the stopped one at 0.963 (going 0.919) |

seeds 32; mean population SD of understanding at the start 9.93

== on against off
| reading | off | on | on minus off |
|---|---|---|---|
| floor_h | 38.438 | 38.255 | -0.184 [-0.732, 0.365] |
| median_h | 51.411 | 51.409 | -0.002 [-0.325, 0.321] |
| floor_u | 42.842 | 42.859 | 0.017 [-0.101, 0.135] |
| median_u | 52.236 | 52.277 | 0.040 [-0.013, 0.093] |
| deaths | 9.750 | 9.750 | 0.000 [0.000, 0.000] |
| alive | 129.719 | 129.719 | 0.000 [-0.132, 0.132] |
| actions | 450.562 | 445.656 | -4.906 [-9.789, -0.024] |
| actions, relative | | | -1.097 [-2.166, -0.027] % |
off: short payments 0, refused for another currency 64, cluster purses paid into one currency 1536; debtor agents 244, still active 238, working in that currency 225; agent-currency debts 440, active 432, worked in 351
on: short payments 0, refused for another currency 0, cluster purses paid into one currency 1536; debtor agents 237, still active 235, working in that currency 218; agent-currency debts 437, active 428, worked in 345

== stress_on against stress_off
| reading | off | on | on minus off |
|---|---|---|---|
| floor_h | 18.059 | 17.512 | -0.548 [-1.869, 0.774] |
| median_h | 46.102 | 46.099 | -0.003 [-0.517, 0.512] |
| floor_u | 42.621 | 42.649 | 0.028 [-0.124, 0.179] |
| median_u | 52.193 | 52.183 | -0.011 [-0.061, 0.040] |
| deaths | 9.938 | 9.938 | 0.000 [0.000, 0.000] |
| alive | 129.500 | 129.531 | 0.031 [-0.083, 0.145] |
| actions | 430.031 | 431.125 | 1.094 [-4.431, 6.619] |
| actions, relative | | | 0.322 [-0.969, 1.614] % |
stress_off: short payments 0, refused for another currency 71, cluster purses paid into one currency 1536; debtor agents 234, still active 226, working in that currency 218; agent-currency debts 416, active 402, worked in 331
stress_on: short payments 0, refused for another currency 0, cluster purses paid into one currency 1536; debtor agents 247, still active 243, working in that currency 225; agent-currency debts 422, active 411, worked in 337
