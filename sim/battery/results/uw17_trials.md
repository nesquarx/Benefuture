# Trials the commons funds in stages (UW17, probe `P132`, 8.258, 8.277)

The world is judged and unsourced (`TrialWorld`): one hypothesis a month for ten years, 2,000 people who could use each.
"Good" is the net good done (harm taken off) over what a chooser who knew the truth would have done. Intervals are 2 standard errors.

## With the first order of funding: seeds 3801:3864, settings frozen before it (this order failed under a flood, see below)

| | nobody funds | everyone at once | in stages | in stages, both caps x4 |
|---|---|---|---|---|
| Good | 0 | 0.971 [0.960, 0.982] | 0.540 [0.512, 0.567] | 0.682 [0.664, 0.700] |
| People harmed, over everyone at once | 0 | 1 | 0.077 [0.063, 0.091] | 0.191 [0.165, 0.216] |

Useless hypotheses in ordinary use: 0 of 2,669. Worth doing and in use: 621 of 1,731. Rare harm (1 in 2,000): 76 of 790 reached
ordinary use, and use found 70. Most drawn in a month 150 (cap 150), by one hypothesis 500 (cap 500). Drawn per hypothesis
proposed once 433, twenty times 433, twenty times and read by name 8,648. Waiting for funds at the end: 94 of 120.

## What was tried before it

| Attempt | Seeds | Good in stages | People harmed, over everyone at once |
|---|---|---|---|
| 1. Stage 3 tolerates 2% harm; the trial nearest its answer first | 1:64 | 0.001 | 0.009 |
| 2. Stage 3 tolerates 5% | 65:128 | 0.206 [0.179, 0.234] | 0.038 |
| 3. First each new hypothesis's few volunteers, then the largest good still possible (the frozen settings) | 161:224 | 0.568 [0.545, 0.591] | 0.088 |

Attempt 1 could not work: 500 people with nobody harmed cannot show harm under 2% at the bar for repeated reading, so nothing
ever passed. Caps were swept at attempts 2 (seeds 129:160) and 3 (161:192): one hypothesis 400 to 2,000, all trials 150 to
1,200 a month; 0.08 to 0.70 of the good. The caps kept are the first ones chosen, not the best of the sweep.

## A flood of empty hypotheses, and the order that resists it (8.278)

Good done, as above. "Empty": nothing in it, each different, added every month to the one real hypothesis.

| | First order of funding, seeds 225:288 | Present order, seeds 353:416 |
|---|---|---|
| No flood | 0.593 | 0.537 [0.512, 0.563] |
| One empty a month | 0.000 | 0.532 [0.505, 0.558] |
| Ten a month from one proposer | 0.000 | 0.542 [0.518, 0.565] |
| Ten a month from ten proposers | not run | 0.489 [0.463, 0.514] |
| A hundred a month from one proposer | not run | 0.542 [0.518, 0.565] |

Present order: new hypotheses take at most 70% of a month's budget while others wait, and both stages are weighed by the
proposer's record. Built on seeds 289:352, where a 50% share gave 0.42 without a flood and 70% gave 0.54, and where counting a
pass of the first stage as a success let the flood through (0.02). Seeds 353:416 were read after that. People harmed on seeds
417:480: 0.100 [0.083, 0.118] of everyone at once; good 0.537 [0.505, 0.568].

## In the living world (`P133`, `battery/uw19_trials.jl`, `uw19_trials.csv`)

32 seeds (3933:3964), ten years, 120 people, about 20 acts no model covers. Paired differences, 95%.

| | Commons funds trials, over only those who can pay | The same with five empty acts a month from one proposer, over without them |
|---|---|---|
| Happiness, floor | +4.8 [2.5, 7.1] | -0.1 [-1.6, 1.5] |
| Happiness, median | +5.6 [3.5, 7.8] | -0.4 [-1.8, 1.0] |
| Understanding, floor | +0.31 [0.08, 0.53] | -0.1 [-0.3, 0.1] |
| Acts done | +33 [16, 49] | -7 [-16, 2] |
| People harmed in trials | +36 [24, 47] | 0 [-8, 9] |
| Net good (SD-months) | +2749 [1469, 4030] | -684 [-1291, -76] |

Worthwhile acts that reached ordinary use: 0 of 119 without the commons, 38 (32% [24, 41]) with it, 34 under the flood; no
harmful or useless one did. The commons spends 55% of what is paid into it on trials.

First run, seeds 3901:3932, with the first order of funding (`uw19_trials_first.csv`): 35 of 136 (26%) reached use, floor +6.3
[3.2, 9.3]. In the 11 seeds where nothing passed the floor moved by -0.6 [-2.3, 1.1].
