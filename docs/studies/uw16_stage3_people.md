# UW16 stage 3 study: agents and people as one population

Read and measure only; no rule or simulation code is changed. Base: `wip/uw16y-domain-debts` at `9b555525`.
Probes: `sim/battery/uw16p_people.jl`, `uw16p_where.jl`, `uw16p_domains.jl` (3 seeds, 1501 to 1503, `:bf`, stressed, living
population, 120 months, births on, 2 threads). Line numbers are of that commit: `m3c` = `sim/src/m3c.jl`,
`lh` = `sim/battery/long_horizon.jl`. Three seeds: read the figures as sizes, not as claims.

## Recommendation

A roster of actors, each of them one grown person, built in small steps (option B in 6). Skill in an act comes from the
actor's own understanding through the learning rule that already exists (`learning_gain_ref`), in place of a constant.
First remove the quadratic cost in the economy step, then put work in all four domains, then join the populations.
Two things to watch: how much work is done must follow from time spent, with each person's share of being reached
re-fitted, or gains multiply with headcount (the A2 fault again); and a newcomer with no currency cannot act at all.

## 1. An agent's fixed properties

`DomainAgent` (`sim/src/m3.jl:13`) holds `skills`, `focus`, `sloppiness`. There is no per-agent prior. Built at `lh:104-112`.

| Property | Set | Read | Could come from the person? By which rule |
| :-- | :-- | :-- | :-- |
| skill | `lh:106-108`, log-normal, median 0.6, leaves 1 and 3 | `skill(a,l)` `m3c:1078` (plus breakthrough shocks); own plan `3657`, `3662`; re-offered slot `4046`; guardian's act `4703` | Yes. `work_shape!` (`m3c:871-882`) gives each reached being `work_rate × skill/work_skill × lead`, and `lead` is that of a *random colleague* (`m3c:3242-3246`). Replace with the actor's: `learning_gain(known_b, reach_b, known_actor, share)` (`learning.jl:11`, Lean `learning_gain_ref`). This removes S6 |
| skill, happiness part | same | `plan_with_mean` (`sim/src/m2.jl:36`): `dh` has mean `skill` | No existing rule. Keep the drawn aptitude for `dh`, or calibrate performance against experience (7) |
| choice noise | `ability_caps` from skill, once, `m3c:2063` (`friction.jl:8`) | co-funding `4481`; AdvAp report `5154` | Yes, unchanged rule, read at the month's understanding |
| voting skill | copied into M5 (`m5.jl:174`) | signal noise `m5.jl:251`, `523`; `coupled.jl:375` | Yes, same rule |
| focus (domain of work) | `lh:108` `[0.5,0,0.5,0]` | draws the act's leaf `m3c:3655`; `marginal` `1431`; stake `5132`; report `5152`; converge gate `3366`; purse currency `5356`; new-domain shock `3320`; M5 `m5.jl:175` | Partly: the domains a person has acted in and holds reputation in (read from outputs). Aptitude by domain stays a world trait |
| sloppiness | `CALIBRATED.sloppiness` 0.25, all alike | `m3c:3715`, `4704` | Stays: a world figure |
| deceit, on-off, frivolous, slander | by index `lh:109-110` (agents 10 to 12) | `m3c:967`, `4388`, `5128`, `5163` | Stays character: a share of people drawn at entry, swept (today 3 of 12 is a stress value) |
| colluders | `[1,2,3]` `lh:111`, `lh:154` | M5 | Same: a share of people |
| opportunists, scripted deaths | indices n-5, n-4, `lh:80-82` | `m3c:3635-3650`, `3533-3537` | Opportunism stays a trait; scripted deaths go (people die) |
| launder, offshore | off by default | `m3c:3743`, `3757` | Traits |
| guardian | agents 1 to 4, `lh:116` | `m3c:3734`, `4694`, `4805`, disasters | A contract held by a person; passes at death or dormancy |
| diligence | 0.95 each | `m3c:4696`, `4807` | World figure |
| care quality of a causer | `m3c:1942` | `2363`, `2617`, `2997` | The parent's own trait; causer and parent become one (today they differ: agent proposes, a being is parent, `m3c` step 5) |
| use of learning | `BodyParams.use = 0.5` | `m3c:2764` | 8.253 item 2: acted, taught or was taught, read from outputs |

Beings hold **one** understanding; agents hold a skill **per domain**. Nothing turns one into the other. Cheapest reading:
`skill_{person,l} = aptitude_{person,l}` (today's draw) for the happiness part, and the person's `known` level for what an
act teaches. Understanding by domain for beings would change floors, learning and the Goal, and is not needed for stage 3.

## 2. What assumes twelve fixed agents

- **Arrays sized `na` once**: `m3c:1111-1132`, `1210`, `1522` (balances), `1529-1540` (dormant, dead, families, `ext_c`
  na×na), `1597-1633` (records, convictions, bars), `1857`, `1871`, `1922-1957` (population ledgers by agent),
  `2008-2011`, `2040`, `2055`, `2094`.
- **Built once from `length(econ.agents)`**: trust network, liar community, trailing newcomers and sybils
  (`unified.jl:183-216`); `coupled.jl:118`, `157-158` (reputation and vote records), `172-174`; M5 skills and focus.
- **Rings**: `agent_of_being` (`unified.jl:221`) and `supporter` (`m3c:2338`) tie being `b` to agent `1 + (b-1) % na`. Both
  go: a person is their own agent; cluster readings come from who reached whom.
- **Endowment**: `balance .= p.endowment` for every agent at the start (`m3c:1522-1525`) and for each entrant (`4027-4029`).

**Existing machinery covers most of a changing set**, in preallocated slots:

| Need | Exists | Gap |
| :-- | :-- | :-- |
| not yet here | `dormant`, zero balance and share (`m3c:1592-1594`) | entrants are the trailing slots only |
| entry | `open_entry`, `bind!` (`4017-4040`, `2105`); `born_step`, `newborn_base_vote` | admits when a proposal cannot pay, not when a person comes of age (8.72: entry at binding points) |
| death | `dead`, shares zeroed, `sweep_dead!` (`3533-3537`, `3095`) | fired by a script; wire to `being_dies!` (`m3c` pop step) |
| forks, merges | `fork_family`, `act_share`, `base_share` (`1589`, `3523`) | none |
| identity | newcomers, sybils, binding (`identity.jl`) | sized once |

## 3. How acts reach people today (measured, 12 agents)

| | seeds 1501, 1502, 1503 |
| :-- | :-- |
| acts carried out in 120 months | 461, 465, 395 (3.3 to 3.9 a month) of 10 proposals a month (`ToyParams.plans`) |
| acts per agent | 14 to 76 (agents 1501: 63, 76, 60, 40, 54, 42, 14, 19, 36, 15, 16, 26), about 0.3 a month each |
| people reached by a priced act | median 19 or 20, range 2 to 48, of about 130 living |
| times a person is reached a month | about 0.55 |
| positive record held by the top quarter / bottom half of agents | 45 to 47% / 25 to 30% |

- Who benefits: a random share of the living (`plan_with_mean`, `headcount` `m3c:863-868` keeps the founding headcount);
  need plays no part (S8). Happiness gains are weighted by distance from usual (`hweight`).
- **The actor learns nothing from its own act**: an agent is not a being. Work contact learning is off in the living world
  (`learning_month!(...; work = false)`, `m3c` pop step; `learning.jl:333`).
- Acts a month do not depend on the number of agents: 3.3 to 3.9 at 12, 24, 48 and 120. Proposals are fixed at 10.

## 4. Why only two domains have work

World data only: `draw_skills(..., [1,3])` (`lh:106`) and focus `[0.5,0,0.5,0]` (`lh:108`), one leaf under each parent
(`leaf_parent = [1,1,2,2]`). Leaves are **1 and 3**; BACKPROPAGATION S15 says "domains 1 and 2", which should be corrected.
Currencies, models, `known = trues(4)`, guardians and hazards already cover four.
Probe with skill and focus over all four leaves (no code change): acts by leaf 77/109/81/146, 67/141/103/97,
60/110/100/56; acts 442, 435, 358 (4 to 9% fewer), priced acts 413, 408, 326 (7 to 15% fewer); no stall. To check in the
step: each leaf opens its converge gate, and RA allocation with four.

## 5. Choosing how much to work

Nothing does. A proposer is drawn at random (`m3c:3628`); `adaptive_proposals` lowers the weight of the refused, and is on
only with entrants; `participation` (0.9) covers co-funding only. An act has no time cost: `resource_cost`
(`economy.jl:46-61`, with `time`, `time_cost`) is not called by `m3c`, and `units()` counts people reached.

The rules are already there: L82 competes on `ΔV / (ΔRc + Δt)`; Benefuture currency (aspect Resource Accounting) records
hours as a physical resource and values time at foregone understanding and happiness, "varying by skills and Reputation".
So: hours are a resource of the act; their price is what else they would have given the person (a lesson:
`learning_gain` at the adult share; their own happiness); the person proposes when the expected credit exceeds it.
Duties stay: 8.46, a minimum of contribution, a governed line. Basics never depend on work.

**Gaming**: many tiny acts to be reached by the minimum (price per hour, not per act); claiming high skill to raise one's
time price (skill is read from outcomes); acting only to avoid fading (fine, it is use); parents having children to draw
entrants' endowments (give entrants none, see 8).

## 6. Ways to unify

Run time, one living-world run of 120 months: 3.1 to 4.2 s at 12 agents (first run in a session about 213 s with
compiling); 4.1 to 4.7 s at 24; 8 to 13 s at 48; 43 to 80 s at 120. The cost is all in the economy step: at 120, economy
alone 69 s, with governance 70 s, unified 75 s. It grows about as `na²`; the likely place is the AdvAp read loop, every
reader against every actor, each rebuilding peers' records (`m3c:5127-5145`), **not profiled**. At 480 slots that law
gives about 18 minutes a run. Grown people in the living world: 80 at the start, 95 after ten years; at the world's share
in work (58%, section 7) that is 46 to 55 actors.

| | A. Twelve people | **B. Actor roster (recommended)** | C. Every person an actor |
| :-- | :-- | :-- | :-- |
| What | each agent slot is tied to one living grown person; on death the slot is re-issued | a slot per person who ever acts (about 128 preallocated), tied for life; entry at maturity, exit at death | agent index = being index; all arrays grow |
| Replaces | constant skill | 12 agents, random colleague's lead, `use` | also `na`, both rings, causer/parent split |
| Removes | scripted deaths | scripted deaths, `entrants` trigger, rings | `M3cParams.agents` |
| Toy assumptions left | only 12 act; skill slot re-use | who never acts is fixed by a drawn share; aptitude by domain drawn; one understanding per person | aptitude, one understanding |
| Run time | about 4 s | 10 to 20 s at 50 active if the loops skip dead and dormant; 60 s or more if not | 18 min until the economy step is rewritten |
| Meets the brief | no (others still only receive) | yes | yes, fully |

A is a useful first commit of B, not a place to stop. C is B with the share that acts set to one; build B with a
slot-to-person map so C needs no second design.

### Order of steps for B, each with its probe (red first, on the outcome)

0. **Speed**: profile; skip dead and dormant in the pair loops; compute peers once. Probe: results bit-identical, time at
   120 slots at least halved (target, not measured).
1. **Four domains** (world data). Probe: each leaf is worked, priced and converges; no domain stalls.
2. **Slot ↔ person, death.** Probe: a person who dies proposes nothing, their balance goes to the commons, their record
   stays; a guardian contract passes on. Red today: the dead person's agent goes on acting.
3. **Skill follows understanding.** Probe: a teacher further ahead raises the reached more; an actor who knows less than
   the reached teaches nothing. Red today: it teaches the average colleague's lead. Re-check `work_rate`'s back-test
   (CALIBRATION, +0.041 against about +0.05 SD a year).
4. **Own work teaches and keeps.** The actor picks up from those worked with (the existing work branch), and `use` is 1 in
   months acted, taught or taught others, else fading. Probe: an idle person forgets more than a working one.
5. **Entry at maturity and ageing** (8.72, 8.186 (4)): bind at 18, vote rising. Probe: entry only at the binding point;
   money in existence does not jump with a birth cohort.
6. **Time and participation**: hours as a resource, proposals from who chooses to work, reach per act re-fitted to hours
   so that times reached a month is a world figure. Probe: cheaper time, more work; dearer time (a child to teach, poor
   credit), less; doubling people leaves acts per person the same.
7. **Enter, fail, improve**: no new mechanism: a person with no covered price is refused (fail), co-funded or small first
   acts (enter), learning raises the next act (improve). Probe: a newcomer's first year against a veteran's.

Predictions for the whole stage (bit-identity of switches off, floors, spread of credit) belong in the COORDINATION row.

### Gaming to answer with B

Births to mint entrants' endowment (grant none; fund first acts in small amounts); a second identity on death or debt
(binding at entry points, 8.72); actors teaching only those far behind for larger credit (real need, but check the
peak and median); re-teaching what will be forgotten (noted open in 8.254; valued at what lasts); a low-understanding
actor acting for happiness alone (the Goal reads both).

## 7. World figures

"Baseline" marks what today's institutions produce: a comparison or sweep, never a default (CLAUDE.md). "Opened" means the
page was fetched here; "excerpt" means only a search result showed it, to be checked before use.

| Figure | Source | Kind |
| :-- | :-- | :-- |
| 58.1% of people 15+ in work, 2025 (58.2% in 2024) | [FRED copy of World Bank WDI](https://fred.stlouisfed.org/series/SLEMPTOTLSPZSWLD), opened | baseline |
| Those with jobs work about 43 h a week, all adults about 25 h; hours lowest among teenagers, peak at prime age, fall after 60; hours at ages 20 to 59 fairly constant across development | [Gethin, IMF F&D 2026, after Gethin and Saez 2025](https://www.imf.org/-/media/files/publications/fandd/article/2026/06/gethin.pdf.md), opened | baseline; the prime-age constancy is the nearest to invariant |
| 34.5% of working-age people volunteer in a month, 25% informally | [ILOSTAT](https://ilostat.ilo.org/blog/new-global-estimates-reveal-that-2-1-billion-people-volunteer-monthly/), excerpt (page refused) | baseline; unpaid contribution |
| Output SD as a share of the mean: 19%, 32%, 48% for low, medium, high complexity (non-sales) | [Hunter, Schmidt and Judiesch 1990, abstract](https://stafforini.com/works/hunter-1990-individual-differences-output/), opened; [HUN90] in CALIBRATION | human spread: carries over |
| Work experience and performance correlate 0.27 (corrected; 44 studies), more for amount of task practice | [Quiñones et al. 1995, as listed](https://www.betonit.ai/p/work_experiencehtml) (page opened: only the ordering; 0.27 excerpt) | human; unconfirmed figure |
| Age is largely unrelated to core task performance | [Ng and Feldman 2008](https://pubmed.ncbi.nlm.nih.gov/18361640/), excerpt (page refused) | human; so ageing should act through understanding only, as 8.253 does |
| Wage growth with experience about twice as steep in rich countries as poor | [Lagakos et al. 2018, abstract](https://researchonline.lse.ac.uk/id/eprint/102401), opened | institution-made: how much work teaches varies; sweep |
| EU enterprise births 10.5%, deaths 8.7% a year, 2022; by country 6 to 18% and 3 to 25% | [Eurostat news](https://ec.europa.eu/eurostat/web/products-eurostat-news/w/ddn-20241025-2), opened | baseline |
| US establishments: about 79% survive 1 year, 47 to 52% five years | [BLS Business Employment Dynamics table 7](https://www.bls.gov/bdm/us_age_naics_00_table7.txt), opened | baseline |
| US separations 3.3% of employment a month (quits 2.1%), 2024 | [BLS JOLTS](https://www.bls.gov/news.release/archives/jolts_03112025.htm), opened | baseline |
| US median tenure with an employer 4.1 years, January 2026 | [BLS tenure](https://www.bls.gov/news.release/tenure.nr0.htm), opened | baseline |

Not obtained: a global rate of new and closed undertakings by people (the GEM report was too large to fetch); a curve of
performance by years of experience from an opened page. None of these blocks steps 0 to 5.

## 8. What the rulings do not settle

Most is settled: G per entity (8.50); duties (8.46); entry at binding points and what a preliminary identity may do (8.72,
safe transactions; base vote withheld is an assumption); newcomers at a port of entry are provided for (8.167 (c)); use read
from outputs (8.253); work may lift floor and median but rarely the peak (8.232); property not inherited (B25).

1. **What a newcomer's first act is paid from.** A price must be held in each currency (`currencies_cover`), so a person
   with nothing never acts, unless given an endowment, which mints with every cohort. Proposal [P]: a small commons
   advance, limited in size, repaid from the first credits, growing with the record.
2. **The bound of a "safe transaction"** before full binding (8.72 says it needs a governed cap): a threshold to list in
   `sim/README.md`, not a new ruling.
3. **Work before maturity.** No ruling found. Assume grown people only (world figure), noted as a toy assumption.
4. **Whether an actor's understanding changes what its act does for happiness.** No rule; kept as a drawn aptitude.
