# BenefutureSim

Agent-based simulation of the Benefuture specification. The rules (synergy, value, harm weight,
assessment, floors, Goal G's choice) are computed by the Lean reference library
`BenefutureReference` through its C exports (`BenefutureReference/Export.lean`); this package
supplies the world they act on, and checks behavioural conjectures over the resulting traces.

```
julia --project=sim -e 'using Pkg; Pkg.test()'
```

Loading the package rebuilds the Lean shared library only when the hash of the Lean reference
sources changes. Toolchains: `tools/setup/toolchains.sh`.

## Model ladder

Each rung adds one source of mess and must still run in minutes, not hours. Every rung keeps the
earlier ones as special cases (perfect settings reproduce the rung below), and each is judged
against named conjectures. Toy worlds are a stage. The end state is a system of rules ready for
implementation: the Lean objects modelled one to one (domains, leaf and parent domains, metric
models, currencies, transaction proposals, memory), no toy assumptions left, and every step able
to absorb messy reality's noise. Each rung names the Lean objects it approximates and the toy
assumptions it still makes, and graduates to them.

| Rung | World added | Judged against | Status |
|---|---|---|---|
| M0 | Fixed population; random plan menus; perfect measurement; every loss is passing harm | `Conj_FloorsRise` | done |
| M1 | Competing metric models with bias and noise, scored against established markers | `Conj_MMCompetitionConverges`, B14 | done |
| M2 | Agents propose the plans; imperfect agents (skill, sloppiness); escrow payment and settlement; reputation from contribution | B9, B20, `Conj_MinTracksPrediction` | first pass done |
| M3 | Domains, needed by every transaction: profiles as partitions of unity; payment, currency and reputation (history and relevance) attributed per domain, never crossing | B10, anti-halo isolation | first pass done |
| M3b | Profiles measured by currency metric models from causal signatures, not declared; prices per currency (resource cost less escrow upfront); spending only from the same currency; balance overflow into domain reinvestment | B6, B9, B10 | flat first pass done |
| M3c | Domain network (Ontology.Domain [R]): leaves hold shares, parents are fuzzy sets of leaves with μ learnt from memory; descent from matched parents; currencies eligible by accuracy threshold (novel leaves after a score-only phase, never below 0.55); fallback by μ; StandCoin lane at full resource cost with co-funding experts; novel leaves formed from clustered blockages; a noise parameter for every step | B6, B9, B10 | first pass done |
| M3d | Transactions and the behavioural transaction substrate: every proposal a transaction quoted by each relevant currency (TP_Gen, L86), screened by G together with the step's accepted work, executed if paid for, logged with its quotes (L89, L145); transaction trees: actions build on others' recent outputs; outcome-first causal distribution: Shapley shares over each outcome, positive shares paid and negative ones penalised, the traversal fallback below the confidence gate (L94–96, BACKPROPAGATION 8.14–8.18); co-funders whose money was needed share the outcome | B6, B9, `Conj_MinTracksPrediction` | first pass done |
| M3e | A world that moves on its own: hazards in domains; guardians bound by contract (laws once communicated count) to prevent them, assessed against that committed action when they do not; crime when informed, accident when not (Lean `is_crime_ref`); hazards created as side effects of actions; penalties funding repair | B5, `Conj_FloorsRise` | first pass done |
| M4 | Thresholds: the value parameters governed by SigThGv's perturbation branch inside the admissible region (Lean `admissible_ref`, `perturb_step_ref`), with adaptation as experimental design (8.22.3) and the debatable escape (8.41); next, the simulation's own gates | `Conj_ParamStability` | first pass done |
| M5 | Governance: decisions in domains voted with L113 weights (base, domain expertise, impact) and L114 capped liquid delegation (Lean `Voting_weight_ref`, `accumulate_capped_ref`), reputations from an M3c run, normalised within each domain (author ruling 8.22); next, debate on debatable thresholds feeding SigThGv, the uncertainty margin on floors if ratified | `Conj_DelegationDispersed`, B11, B23 | first pass done |
| M6 | Malicious and gaming agents: inflating measured outcomes, profile gaming, exploit against reveal with bounties and clawbacks, model collusion, Sybil attempts against identity binding, informed falsehood, external aggressors | `Conj_GamingResistance`, `Conj_AdversarialRobustness`, `Conj_GoodhartReduction`, B1–B5, B18, B21 | first pass under way (overpromising, colluding and stealthy voters, AdvAp, laundering, sabotaged outages, forks; decision-market gap, extremised forecasts, whitewashing, on-off, slandering, sybils, Goodhart curve) |
| M7 | Population change: births, deaths, forks; teaching that shares understanding; research; G per entity (8.50) | `Conj_NoRepugnantDrift`, B15, B17, B19 | deaths (8.47), teaching, research, G per entity, births (8.52), accession & forced additions (8.86) done; forks pending |
| M8 | Networks; extended-self morality (`defection_harms_extended_self`), multi-hop influence liability & concentration control, end-of-lifespan zero property inheritance with continuing `Self«Sl»`, posthumous `CD`/`Re` & ideological inheritance; `IHz` gated access; Art reception spread, confounder deconvolution & `Di_N` culture diversity; multi-hop `chain_truth_level` + `count_once` rumor suppression | B21, B25 | done (`P22–P29` across morality, influence, B25, IHz, Art/confounders, Culture `Di_N`, multi-hop Truth) |

## Coverage of the specification

The end state simulates every aspect of the Lean specification and the pseudocode. Where each Lean
module stands (simulated: its rules run in the simulation through the Lean reference; partial:
some of its rules or a simplified stand-in; not yet: no simulated counterpart):

| Lean module | Status | Where |
|---|---|---|
| `Math.Synergy`, `Math.Order` | simulated | Sy, Ŝy, V weights (all rungs) |
| `Axiology.Value`, `Axiology.Priorities` | partial | V, harm schedule and passing-tier harm (M0+); happiness kinds, bias claims, U and H harm reference points not yet |
| `Measurement.MetricModel` | partial | scoring by −MSE, adoption, accuracy, eligibility (M1, M3c); markers, novelty and causal explanation terms not yet |
| `Measurement.Threshold` | partial | significance (`ToyParams.th`, all rungs) and perturbation of thresholds under SigThGv (M4); graded significance not yet |
| `Economy.Pricing`, `Economy.Currency` | partial | escrow, settlement, transaction price, scarcity cost, overflow (M2–M3c); settlement theorems removing overstatement gain (8.86); supply minted and burnt per action by `supply_delta_ref`, the ledger identity checked by a probe (8.67); RA estimating domain (`ra_value_per_cost_ref`, `ra_commons_reserve_ref`, `ra_contraction_factor_ref`, `deliverable_value_ref`, `issuance_headroom_ref`, `ra_domain`, `ra_reserve_horizon`, `ra_spend_contract`, 8.133 & 8.155; the reserve it computes is about a hundredth of one rare event, replaced in UW14, 8.234) |
| `Ontology.Domain`, `Proposed.DomainHierarchy` | simulated | leaf shares, fuzzy parents, aggregation, learnt overlaps (M3c) |
| `Ontology.Reputation` | simulated | hPos, hNeg, relevance by sign, recount from memory (M3–M3c) |
| `Proposed.PopulationDirection` (G, D) | partial | a reference chooser over floors (`g_choose_ref`); accession admissibility and per-being protection (`accession_admissible_ref`); the full `goal_G` with D and Pareto filtering not yet |
| `Systems.Memory`, `Systems.State` | partial | append-only memory of executed and blocked actions (M3c), and universal open-log recounts (`recount`, `recount_μ`, `recount_models`, `recount_cc`) from logged sequences; identity and `Step` invariants not yet |
| `Systems.Substrate`, `Systems.Pipeline` | partial | transactions logged with their quotes; multi-hop transaction trees up to `upstream_depth` links (`upstream_depth = 2` & `tree_liability = true` active in `:bf`, `8.202` `P79`) with degree of separation and control-weighted `propagated_liability`; outcome-first causal distribution with Shapley shares and degree-attenuated traversal fallback (`L95`, M3d) |
| `Systems.TechnologyNetwork` | partial | Phase 1 score-only start (M3c); identity binding against whitewashing (M3c/M6, `binding_admits_ref`, `binding_admits_weighted_ref`, `class_balanced_skill_ref`) and against `:per_identity` sybil/fork capture in governance (M5, `bind_weighted`, `8.70`); privacy tiers not yet |
| `Systems.Economy` | partial | overflow (M3b, M3c); baseline income not yet |
| `Systems.ParamSpace` | partial | admissibility and perturbation of the value parameters, experimental design and the debatable escape (`select_candidate_ref`, `gauge_radius_ref`, `escape_accept_ref`; M4), and scoped thresholds & subsidiarity by impact (`deciding_scope`, `nested_scopes` in M5; `8.150`); the simulation's own gates not yet |
| `Governance.Democracy`, `Governance.Incentives`, `Systems.Governance` | partial | voting weight, capped delegation, decisions in domains (M5); Brier incentives, cyclic review attenuation, oversight not yet |
| `Governance.Adversarial` | partial | AdvAp's reports, audits, reward, liability and frivolous-report penalty (`advap_reward_ref`, `advap_liability_ref`, `report_penalty_ref`; M3c), revelation of a colluding bloc (M5); bounties on planted flaws not yet |
| `Axioms.Antifragility` | covered | black swans with native fallbacks (M3f), explicit probes for all 9 axioms (`L151`–`L162`; `8.140`, `8.147`), `EmbeddedLaws` span drift (`8.141`), and `AntiCorruption` attack-payoff table (`8.142`) |
| `Governance.ExternalHarm` | simulated | expected response (`ehr_expected_response_ref`, probe) and external-aggressor world (`run_m8_ehr`, `P31`: novel pure tit-for-tat, ally forgiveness, hostile deterrence, reparable-only cap) |
| `Ontology.Being` | partial | deaths valued over the long-term window, births with predicted trajectories, with escrow (8.52 reading) or with no upfront payment (`pop_support = :priced`, 8.217), teaching (understanding shared, not moved), research, graded personhood & non-sophont moral standing (`personhood_ref`, `base_vote_ref`, `run_population_identities`) (M7; opt-in coupled in `M3c`/`:bf` via `pop_coupling` / `pop = true`, `8.203` `P80`) |
| `Ontology.Entity`, `Ontology.Sophont`, `Ontology.Person`, `Ontology.Thing`, `Ontology.Reality` | partial | forks dividing the base vote (M5, `fork_rule`), mid-run M3c forks/merges, M7 population forks/merges (`run_population_identities`), and M8 multi-hop `propagated_liability` + extended-self network (`m8.jl`) |
| `Subgoals.Justice` | partial | crime or accident by notice and duty, accident capacity cap (`accident_split`), mandated education (`mandate_education`), repair funded by penalties (M3e), repeated-pattern sanction escalation & rehabilitative restraint (`sanction_escrow_credence`, `rehabilitate_restraint`, `sanction_escalate = true`; `8.157 i`), and four-factor responsibility reading (`responsibility_factor`, `responsibility_reading`, doing/allowing parity when informed + under duty, bystander exemption; `L96`, `8.152`, `8.159`); standalone restorative packages not yet |
| `Subgoals.Freedom`, `Subgoals.Diversity`, `Epistemology.InfoHandling` | partial | freedom reported per plan (`fr_permissible_ref`, M7); diversity as split trials with novelty bonuses (M5, M6); information handling's ContentionMap and source verification by reputation (M5) |
| `Subgoals.Morality` | partial | extended-self feedback (`extended_self_feedback_ref`), prediction-time `B25` evaluation (`end_of_horizon_score_ref`, `end_of_horizon_predicted_score_ref`), and M8 network defection/legacy probes (`P22`, `P24`, `m8.jl`) |
| `Epistemology.InfoHandling` | partial | InfoHazard educational gate (`ihz_access_risk_ref`) paired with `responsibility_factor` (`Informed = true`) & `Truth_lvl` access without censorship (`run_m8_ihz`, `P25`, `B21`, `L127`) |
| `Subgoals.Art` | partial | reception spread match (`art_success_score_ref`), surplus value (`art_surplus_value_ref`), paired-context confounder deconvolution, and `Di_N` cultural monoculture escape (`run_m8_art`, `run_m8_art_confounders`, `run_m8_culture`, `P26–P27`, `P29`) |
| `Epistemology.Truth` | partial | multi-hop `chain_truth_level_ref` + `count_once` rumor deduplication (`run_m8_truth`, `P28`) |
| `Subgoals.Continuity`, `Ontology.Law`, `Systems.Enforcement` | simulated | contract harm-bound screening (`is_valid_contract` via `contract_harm_bound` / `contract_enforce` in `M3c` across priced and StandCoin lanes, off in the `:bf` builders since 8.238, `8.202` `P79`), three-tier enforcement (`DesignAutomated` restorative debits, `Persuasive`, audited-only `ForcibleRestraint`), and `CvCnt` / `Harm_Intv` continuity (`run_m8_enforcement`, `P32`) |
| `Systems.Conjectures` | simulated | `SimTrace`, `build_sim_trace(rc)` over composed continuous-coupled runs (`run_coupled(..., continuous = true)`), and the 9 `Conj_*` checks, all reading measured quantities since `P123` (8.240); in `P33` four hold in 8 of 8 seeds (`conj_floors_rise`, `conj_no_repugnant_drift`, `conj_param_stability`, `conj_adversarial_robustness`) and five do not (`conj_mm_competition_converges`, `conj_goodhart_reduction`, `conj_gaming_resistance`, `conj_adversarial_robustness`, `conj_min_tracks_prediction`, `conj_floors_rise`, `conj_no_repugnant_drift`, `conj_param_stability`, `conj_delegation_dispersed` in `analysis.jl` and `P33` in `probe_tests.jl`) |
| `Systems.FixedPoint` | not applicable | the simulation uses Float, not the Int fixed point |

### Antifragility axioms (L151–L162; 8.140, 8.141, 8.147)

| Axiom | Trigger rule | Native response | Probe | Status |
|---|---|---|---|---|
| `Harm_Intv` (L151) | Harm not falling (`Ha(t + Δt) ≥ Ha(t)`) | Sophont oversight, Justice repair, Goal's lateral option | `Probe: external harm meets a proportional, record-weighted response`; `sim/test/m3e_tests.jl`, `sim/test/m3f_tests.jl` | Covered (8.138, 8.147) |
| `Rc_Innovation` (L152) | Efficiency not rising (`RA(t + Δt) ≤ RA(t)`) | Directed overflow, commons reserve (8.133), novelty's priority, more funding into raising efficiency | `Probe: Rc_Innovation response, false trigger, and sandbagging gaming (L152; 8.140, 8.147)` | Covered; physical-limit spending bound [OPEN] (8.147) |
| `CvCnt` (L153–154), `EmbeddedLaws` (L139) | Significant change or cumulative sub-threshold drift (`SigΔSo`, `ΔImp(ΔLw) < Th` over span) | Validation by peak then and average now over memory; failure shifts to Justice repair or reorientation (no stall) | `Probe: CvCnt span validation blocks sub-threshold law drift and passes good change (L139, L153; 8.140, 8.141, 8.147)` | Covered (8.141, 8.147) |
| `Progressive` (L155) | Context degrades or improves (`Cx↓`, `Cx↑`) | Graceful fallback across components; leverage improved context | `Probe: a failing mechanism degrades loudly and the run carries on`; `Probe: fallback order across pool, parent, relative bar and StandCoin, and RA contraction (C3, 8.71, 8.73)` | Covered |
| `SigThGv` (L158) | Debatable threshold or parameter change | Liquid democracy or experimental perturbation (`select_candidate_ref`, `gauge_radius_ref`, `escape_accept_ref`, shadow ETA) | `Probe: debatable escape accepts significant harmless proposals and rejects harm (M4, L158)`; `Probe: score-only until converged, legacy funder, and shadow governance (8.136)` | Covered |
| `Di_N_Balance` (L159) | Low marginal value of spreading a good / monoculture | Minority bonus (`novelty_bonus`), novelty's priority, higher domain novelty bonuses on detected monoculture | `Probe: Di_N_Balance raises novelty bonus on monoculture, bounds false triggers, and penalizes fake novelty (L159; 8.140, 8.147)` | Covered (8.147) |
| `AntiCorruption` (L160) | `Effort(Good) < Effort(Bad)` | Restorative friction + audit liability across M6 defences (no standalone mechanism) | `sim/battery/attack_payoffs.jl`, `sim/test/m6_*.jl` | Measured (`8.142`; `[OPEN]` rows below) |
| `AdvAp` (L161) | Auditable gaming on the open log | Independent open-log audits, clawback liability, first-reporter reward | `Probe: AdvAp revelation dominance, anti-cobra liability, and pattern threshold (L161)`; `Probe: the reporter's schedule leaves exploiting before reporting worthless` | Covered |
| `TrustMin` (L162) | Layer trust requirement above physical reality | Adversarial clusters, effective independent judges from shared errors (`effective_independent_judges`), reality floor (`trust_cascade`) | `Probe: TrustMin cluster cascade, reality floor, noise bound, and collusion penalty (L162; 8.140, 8.147)`; `Probe: effective independent judges from shared errors and cold-start priors (8.139, 8.146)` | Covered (8.139, 8.146, 8.147) |

## Run length

Measured on M1 (200 beings, 20 plans a step, three models, ten seeds of 1,000 steps; about 11 s
a run):

| Reading | Running mean settles within 10% (median, worst seed) | Spread across ten seeds (relative 95% half-width) at 100 / 300 / 1,000 steps |
|---|---|---|
| Share of steps acting | 81, 208 | 4.5% / 1.7% / 0.6% |
| Floor growth, happiness | 482, 576 | 8.3% / 5.2% / 2.2% |
| Floor growth, understanding | 570, 681 | 10.4% / 4.7% / 3.0% |
| Floor falls (rare) | 736, 884 | 16.4% / 10.3% / 6.3% |

Model adoption locks onto the best model by step 4 (median; 19 at worst). Rates are not steady
from the start: floor growth is about 0.06 a step over the first 100 steps and 0.10–0.12 after,
so the slow settling of growth rates is mostly warm-up. Guidance: discard a burn-in of 200
steps; measure rates over at least 500 steps after it, and rare events such as floor falls over
1,000; use ten seeds. Spread falls roughly with the square root of steps times seeds.

### Diverse-population & step-horizon convergence (`sim/battery/convergence.jl`)

Measured across diverse populations (log-normal agent skills, log-normal voter skills with ability caps, and log-normal teacher quality / learner reception) up to 1,000 beings (`sim/battery/results/convergence.md`):

| Rung | Population Threshold (`rel 95% CI <= 10%`) | Horizon Settling (`tol = 10%`, `3%` in M5) | Large-Population Scaling Effect | Test & Battery Sizing |
|---|---|---|---|---|
| **M1** (distributed `G`) | `n >= 200` (asymptotic floor-gain rate `7.21 ± 0.47` at `n=200`, `6.13 ± 0.41` at `n=500`, `6.30 ± 0.46` at `n=1000`; `n=20..50` overstates by ~2x) | `steps >= 200` (`6.0%` `floor_u` half-width, `z = 32.8`; `2.4%`, `z = 82.0` at `1,000` steps) | Extreme-value floor rate stabilizes at `n >= 200` | `n = 200..1,000`, `steps = 200..1,000` |
| **M3c** (calibrated log-normal skills, `plans = max(10, 10n/80)`) | `n >= 40, agents >= 6` (half-width drops **9x** from `29.1%` at `(20, 4)` to `3.1%` at `(40, 6)`, `2.5%` at `(80, 8)`, `1.5%` at `(160, 12, plans=20)`, and `3.5%` at `(240, 16, plans=30)`) | `steps >= 150` (`100` active steps after `50`-step init; median settling step `81`, max `113`) | With `plans` scaled proportionally to population, `floor_u` gain rises monotonically (`87.6 → 99.5 → 103.7 → 161.6 → 251.0`) and law-of-large-numbers over log-normal agent draws holds CI half-width `<= 3.5%` for `agents >= 6` | `n = 80..240`, `agents = 6..16`, `steps = 250..2,400` (**2x–6x** above threshold) |
| **M5** (log-normal domain specialists + caps, `signal_σ = 25.0`, paired equal-weight arm) | `n_voters >= 48` (late accuracy `0.9587 ± 0.0044` vs equal-weight `0.9107`, `0.90%` half-width, paired wisdom gain `+0.0480 ± 0.0073`, `z = +6.58`) | `decisions >= 100` (`1.06%` half-width, paired gain `+0.0670 ± 0.0132`, `z = +5.09`; running mean settles at median `35`, max `75`) | Accuracy rises from `0.7927` (`12` voters, vs `0.6693` equal, `+0.1233 ± 0.0135`, `z = +9.12`) to `0.9907` (`80` voters, vs `0.9160` equal, `+0.0747 ± 0.0064`, `z = +11.62`) and `1.0000` (`240` voters, vs `0.9700` equal, `+0.0300 ± 0.0038`, `z = +8.00`) | `n_voters = 80..120`, `decisions = 300..2,000` (**2x–20x** above threshold) |
| **M7**, traits mode (the default since 8.112; build `5019de0`) | `n >= 20` (half-width `8.0%` at `n=20`, `7.4%` at `40`, `3.8%` at `150`, `2.5%` at `300`) | `steps >= 135` (understanding floor and median settle at step `132`, worst `133`, at `n = 100`) | Floor gain grows with population at fixed per-being effort (`11.54 ± 0.47` at `n=20` → `14.30 ± 0.21` at `n=500`), a smaller network effect than the scalar mode measured on `5605704` (there `n >= 80`, `steps >= 50`, floor `+6.78` from `n=20` to `150`) | `n = 100`, `steps = 150..300` |

## Speed

The unified `:bf` coupled run (10 years, `sim/battery/long_horizon.jl`), measured on a loaded 4-core x86_64 box
(three alternating repeats of six warm runs each; load swings single figures by 20% or more):

- Memo of record-history rules: warm runs about 30% shorter (6.7 s to 4.6 s mean).
- Zero literal held in a constant in `plan_value`: that call 29% faster; the whole-run gain (about 10% by the
  profile) is inside the noise.
- Both together, original against final code alternated directly: warm runs 7.1 s to 4.5 s mean, 36% shorter
  (26%, 46% and 36% in the three pairs).
- A fresh process spends about 90 to 110 s compiling. `sim/precompile_optin/README.md` moves that into the package
  image (first run about 10 s; building the image took about 8 minutes), off by default.

Acceptance for speed work: `julia --project=sim tools/perf/identity.jl` prints the same hashes before and after, and
`tools/determinism/trace_probe.jl` matches `tools/determinism/results/m1_t1.json`. Both lack coverage of other
platforms; the determinism workflow covers those.

The economy step at 120 agents (UW16 step 3.0, 8.261; 120 months, `-t 2`, after compiling; `sim/battery/uw16q_identity.jl`): 92% of
profile samples were one line of the AdvAp attention draw, which read each actor's marginality, and so a leaf's whole record, once for
every reader and actor pair. Taken once a step per leaf, every traced result is bit for bit the same and a run at seeds 1501, 1502
takes 2.5, 2.6 s at 12 agents (before 3.0, 2.7), 3.1, 3.4 s at 24 (4.0, 4.0), 3.1, 3.0 s at 48 (13.1, 7.9) and 4.1, 4.1 s at 120 (72.5, 39.0).

Next candidates, not built: rules over `FloatArray` instead of boxed `Array Float` (allocation inside Lean), the Julia
allocation of about 3.5 GB per run (GC 12 to 16% of samples), seeds in parallel processes, batteries on GitHub runners.

## A note on earlier readings

Readings in the M3b–M5 sections and the black-swan table were taken with losses decaying faster
than gains (λ₊ 0.02, λ₋ 0.05) and without models' track records, before the author's ruling 8.29.
The tests now run with λ₊ 0.05, λ₋ 0.02, track records and mildly imperfect defaults (8.33) and
still pass; the readings themselves have not been re-run and may shift. Readings taken after ruling
8.33 say so. Readings taken before the calibration (`docs/CALIBRATION.md`; markers 0.05, models
0.15/0.3/0.45, no execution noise, no side harm, thin hazards, signal noise 1) used the old
defaults: the tests pinned to them say so (`LEGACY`), and the readings re-measured under the
calibrated defaults are marked below. Deterministic cross-platform numerics (`FloatDet` +
`DetRNG` + left-to-right reductions, `8.178`) landed on 2026-11-27 so seeded readings repeat
bit-identically across OS, CPU SIMD width, thread count, and Julia versions; earlier readings
taken under platform `libm` / `Random.Xoshiro` may differ on single seeds.

## M0 observations

1,000 beings, 100 steps, 20 random plans a step, seed 1 (about 8 s):

- A plan beats inaction in 89 of 100 steps.
- Floors of understanding and happiness rise (3.7 → 10.1 and 3.7 → 9.5), as `Conj_FloorsRise` requires; in M0 it holds exactly, since measurement is perfect and G never accepts a plan that lowers a floor against inaction.
- The peak of understanding pulls away from the median (8.0 → 38.6 against 5.1 → 16.2). With the distribution term D absent and gain exponent q₊ > 1, concentrated gains score well; this is the frontier-compounding question of conjecture B17, to revisit once D and sharing of understanding are modelled.

## M1 observations

Competition settles on the most accurate model, and a precise but biased model loses to an
unbiased one of equal noise (tests). With perfect models and exact markers M1 reproduces M0.
Floors under noise, 200 beings, 100 steps, 20 plans a step, mean of 5 seeds:

| Model noise | Marker noise | Steps the true floor falls | Steps a plan is chosen |
|---|---|---|---|
| 0 | 0 | 0 | 90% |
| 0 | 0.1 | 9% | 91% |
| 0.5 | 0 | 14% | 85% |
| 2.0 | 0 | 2% | 7% |

The floors' guarantee is exactly as good as measurement. Noise on current levels alone breaks it,
because G misjudges who is at the floor; moderate prediction noise admits plans that lower the
true floor; heavy prediction noise freezes G, which then chooses inaction in most steps. Noise
turns the hard filter into either harm or stagnation (conjectures B7, B14).

## M2 observations

Agents propose the plans; the proposer of the chosen plan is paid its predicted value split by
the model's confidence, then settled against the markers. Under perfect measurement and careful
agents nothing is settled, predicted and realised floor changes match, and payments sum to the
measured value of the plans chosen (tests). 30 agents with skills from −0.2 to 0.6, 200 beings,
500 steps, 15 plans a step, exact measurement, mean of 5 seeds:

| Agents' sloppiness | Reputation against skill (Spearman) | Settlement relative to value | Chosen plans measured negative |
|---|---|---|---|
| none | 0.98 | 0 | 0 |
| 0.3 | 0.97 | 21% | 0 |
| mixed 0, 1, 2 | 0.23 | 96% | 40% |

With heavy sloppiness reputation tracks carefulness (Spearman 0.64 against carefulness, 0.23
against skill): convex harm makes execution noise cost more in losses than it gives in gains,
so a skilled but sloppy agent contributes less, often harm. That is reputation working as
specified, demonstrated contribution rather than latent skill; it also means escrow settlements
are large and frequently clawbacks, the solvency question of conjecture B9. Contributions from
several agents to one plan, and causal distribution among them, are still to come.

## M3 observations

With one domain M3 reproduces M2 exactly; payments and history are conserved across domains, and
a domain outside an agent's profile receives nothing (tests). 4 domains, 40 agents with random
skills per domain, half specialists and half generalists, 500 steps, mean of 5 seeds: relevance
in a domain correlates only weakly with skill in that domain (Spearman 0.36), and barely better
with profile share × overall effect (0.44). With a fixed profile per action, attribution splits
whole-action outcomes by declared shares, so per-domain skill cannot be identified, and an agent
able to set its own profile could claim reputation in a domain of its choosing. The spec points
the other way: domain relations come from memory, not declaration (L22, `!declared`). M3b
therefore measures each action's profile from where its effects land.

## M3b observations

Flat first pass: D leaf domains, plus StandCoin for anything matching none. With one domain, no
cost and no overflow, M3b reproduces M2; balances move by measured value less resource cost less
overflow; declaring a focus buys no reputation outside the domains a plan is classified into; new
scenarios go to StandCoin and are flagged; plans an agent cannot afford leave the menu (tests).
Same setup as the M3 reading (4 domains, 40 agents, sloppiness 0.3, 500 steps, 5 seeds; about 6 s
a run):

| Reading | M3 (declared profile) | M3b | M3b, 5% new scenarios |
|---|---|---|---|
| Relevance against focus × skill per domain (Spearman) | 0.39 | 0.71 | 0.72 |
| Known plans classified to their own domain | n/a | 100% | 100% |
| New scenarios sent to StandCoin | n/a | n/a | 100% |
| Share of net earnings overflowing into reinvestment | n/a | 83% | 82% |

Measuring profiles nearly doubles how well domain reputation tracks domain skill; what remains is
sloppiness and selection. The approximate thresholds are not yet calibrated: signatures are so
well separated that classification is perfect, overflow takes most earnings, and a resource cost
of 0.01 per touched being changes nothing measurable. Superseded in part: StandCoin here pays for
predicted value like any other currency, whereas it sits at the root of the domain tree, predicts
no outcomes and charges only resource cost (M3c).

## M3c observations

Domains form a network, as in Lean's ratified model: an action's shares sit on leaf domains, and
parents are fuzzy sets of leaves with degrees μ (`aggregate_at_parent`). Benefuture starts
score-only: for the first 50 steps no currency backs value, G chooses on the best available
models, and work is executed, scored and logged. μ starts from a bootstrap classification that
knows each leaf's primary parent only, and moves as a long-term rolling average of the
memberships of every logged action, executed or blocked (`membership_rolling`): overlaps are
learnt and shift as reality does, and domains never fade. Classification descends from matched
parents to member leaves; pricing falls back from ineligible currencies to eligible parents by
μ, or to StandCoin; work only StandCoin would take pays its full resource cost, is screened by G
on the best available model, and goes ahead if the proposer, with experts, can pay. New
top-level domains are not modelled (implausible). Tests: the score-only start moves no currency;
plans reach their true leaf; unused and rarely used leaves keep their degrees and their work; an
overlap the bootstrap does not know is learnt; parent reputation equals Σ μ × leaf reputation
plus what stuck at the parent; a hidden leaf forms, is scored but prices nothing until it
qualifies, then takes its work; when no currency qualifies, StandCoin work is screened (a
harmful agent's almost never passes, and what passes is measured beneficial), halts when
unfunded, and is co-funded by experts; incremental reputation equals a recount; under every
noise source at once the books still balance.

3 parents of 4 known leaves (three with real overlaps of 0.2–0.4 on a second parent, unknown to
the bootstrap) and two hidden leaves under parents; 42 agents, three per leaf, sloppiness 0.3;
200 beings, 500 steps (50 score-only), 15 plans a step, marker noise 0.05; 5 seeds (about 7 s a
run). Heavy noise: classification 0.08, model bias 0.3, cost error 0.3, regeneration variability
0.5, memory loss 10%, expert participation 50%.

| Reading | Formation | No formation | Formation, heavy noise |
|---|---|---|---|
| Novel leaves formed (none spurious) | 2 | 0 | 2 |
| Step of formation (mean) | 18 | n/a | 22 |
| Novel leaves qualifying within 500 steps | 5 of 10 | n/a | 3 of 10 |
| Steps from formation to qualifying (those that did) | 257 | n/a | 139 |
| Known work classified to its leaf | 100% | 100% | 83% |
| Error of learnt overlap degrees (true 0.2–0.4) | 0.17 | 0.18 | 0.20 |
| StandCoin lane: executed, halted (per run) | 0, 0 | 0, 0 | 26, 43 |
| Floor growth, understanding | 35.1 | 34.4 | 29.3 |

Missing domains are found within about 20 steps and nothing spurious forms, even under heavy
noise. Overlaps are learnt slowly by design: at a rolling rate of 0.02 and about 35 logged
actions per leaf in 500 steps, a degree has moved about halfway from the bootstrap to its true
value; a busy leaf converges (tests), a quiet one lags. A novel leaf qualifies only as fast as its
work is executed and scored; half have not within 500 steps, and meanwhile their work is priced
by the parent at coarse confidence. Under heavy noise, model bias costs some parents their
eligibility; their work falls to StandCoin, where most halts for lack of funds, and floors grow
about 17% less.

### Foresight (8.208, `sim/battery/foresight.jl`, probe P84)
`foresight` in [0, 1] (default 1) degrades what models know of a plan's per-being change to the plan's average over the beings it touches. It is a world property and not a governed threshold, so it is not listed there; its range to explore is the whole interval, and it is a lower bound on the dependence since the plan average stays true. In the 10-year coupled world, 120 paired seeds, `:bf` with foresight 0: floor of understanding `-3.39 ± 0.38`, median `-2.66 ± 0.39`, harm's peak `+0.16 ± 0.12` (not resolved); `:status_quo` floor `-1.08 ± 0.57`; `:bf` stays ahead of `:status_quo` on the floor by `+12.70 ± 0.74`. Plans chosen per run do not change (341 / 343 / 343 in `:bf`), the harmful ones among them do (6.6 to 9.95). Full tables and the two ablations on harm's peak: [foresight.md](battery/results/foresight.md).

### Learned effects (8.209, `sim/battery/learned_effects.jl`, probe P85)
`learned = LearnedParams(...)` in `M3cParams` (default `nothing`, bit-identical; on in the living world, both arms, `:distribution` at spread 1.0, 8.294): beings carry recorded binary traits, a proposer's work on a leaf uses one of two recurring named techniques (mean from skill, spread 0.3 σ_y, a trait modifier in a share `p_mod`), the measured per-being change of each execution is kept per technique, and every pre-execution prediction reads a plan built from those records only (`:average`: the technique's recorded mean; `:group`: `subgroup_peel`, `group_verdict`, `unresolved_harm`, `clearance`, with refused, under-measured and unresolved-harm groups held out but a re-test share). A technique with under 20 records is priced on the proposer's or leaf's pooled mean shrunk by count (prior 0.2) and logged `degraded`. Techniques reach about 170 records in `:bf` (136 in `:status_quo`) in 120 steps. In the 10-year stressed coupled world, 100 paired seeds: `:average` against the true plan, `:bf` floor `-0.53 ± 0.27`, `:status_quo` `-1.91 ± 0.57`; `:bf` ahead of `:status_quo` by `+14.19 ± 0.81`; `:group` against `:average` equivalent at calibrated sizes (it holds out 0.08% of touched beings) and `+0.91 ± 0.37` on the floor under large sign-reversing modifiers (not significant at z = 3); run time `+6%` (`:average`), `+16%` (`:group`). Two misses were ablated: the small `:average` dependence is the calibrated spread (at 1.0, `-4.74 ± 1.46`), and groups are limited by the discovery floor (found share 0.32 to 0.68 with it halved). Tables: [learned_effects.md](battery/results/learned_effects.md). SG7 (8.210; names are not ids): a pure rename sheds nothing; a real change is a new id priced cold or from its lineage; cold, the maker's trait-holder harm rises 13% (10 years, 120 seeds) and 41% (20 years, 60 seeds) and lineage removes it; `:group` against `:average` on the floor `+1.04 ± 0.33` (10 years) and `+4.96 ± 1.04` (20 years) at large modifiers, equivalent at calibrated sizes at 20 years, 50 years unresolved (12 seeds). Tables: [learned_horizon.md](battery/results/learned_horizon.md).

`mode = :distribution` (8.227, probe P93, opt-in) keeps each row's planned magnitude (mean of `|du|`, `|dh|` over the touched beings of the plan as proposed, a toy declared dose) and values a plan over the recorded outcomes per unit of it (Lean `certain_change_ref`: the recorded mean plus one shift whose value equals the mean value over the outcomes). Governed: the existing `rec_cap` 2,000 (the oldest rows are dropped, a rare tail with them, logged as degraded) and `n_start` 20 (below it the prediction is still a mean). The 80 bisection halvings are numerics, not a threshold. Misses all four UW10 predictions; not a default.

### Lineage by fingerprint (8.214, `sim/battery/lineage.jl`, probe P89)
`lineage = :fingerprint` (default `:cold`): a variant's ancestors are the earlier ids whose observed composition it resembles (`lw_print`, `subsethood_ref`), nothing declared is read, and their records count by the degree (`lineage_weight = :whole`: whole). World: `parts` 20, `variant_change` 0.05, `variant_retrait` false (a variant moves the harm to another trait group). Coupled: a cosmetic change stays within 10% of keeping the id at 10 years (not shown at 20, 10.1%); with the harm moved, distance weight is no better than whole records or a cold id; where the harm stays, distance weight harms 9% more than whole records; a change of nearly every part is priced cold. Tables: [lineage.md](battery/results/lineage.md).


### Privilege by measured prevalence (8.228, probe P94)
Measurement only, off by default (`privilege_log = nothing`), no price, choice or allocation reads it. With `privilege_log = Any[]` the economy copies, after each step, the observed levels and recorded circumstances of every being (the pre-pass of the unified world and shadow runs log nothing). `privilege_observations` makes one record per being and window (12 steps): the circumstances at the window's start (recorded trait, supporter's holdings in the upper half, observed understanding and happiness below the window's median, care deficit, child, older; a circumstance with one value is skipped) and four events (the observed change of understanding or happiness in the window's top or bottom third, measured from its second step). `privilege_reading` returns, per event and circumstance, the log ratio of the event's prevalence with it to that without it among records sharing every other circumstance (`privilege`, Lean `privilege_ref`), the handicapped groups found (identified by the circumstance's value, never by names) with the floors of their final levels, and the fingerprints with more beings surprisingly short than chance (`surprise`, `unresolved_harm`). Measured in the composed `:bf` world, seeds 401:464 ([`uw11_privilege.jl`](battery/uw11_privilege.jl)): a planted circumstance (1.5 times the rate of understanding rises) counted in 64/64 (39/64 as a proxy misread for 10%), a null coin and the trait in none, one other count in 1,280; identical with the log off and on.

## M3d observations

Every proposal is a transaction: each relevant currency quotes it (TP_Gen, L86); G screens it
against the observed state plus the predicted effects of the transactions already accepted that
step, so concurrent work cannot jointly breach a floor on its predictions; it executes if its
proposer can pay; memory logs it with the quotes composed for it (L89, L145). Tests: many
transactions a step; with exact models and markers no floor ever falls; every executed transaction
is logged with its quotes; a harmful agent's transactions are screened out; with the switch off,
M3c is unchanged. Same world as the M3c reading, with the score-only start excluded:

| Reading | G picks one plan | Transactions | G, model bias 0.3 | Transactions, model bias 0.3 |
|---|---|---|---|---|
| Actions executed per step | 0.99 | 4.1 | 0.99 | 4.9 |
| Floor growth, understanding (450 steps) | 33 | 98 | 28 | 98 |
| Steps the true floor of understanding falls | 7.3% | 9.7% | 13% | 15% |
| Executed actions measured harmful | 1.7% | 8.9% | 14% | 27% |

G's single argmax takes the best of fifteen proposals; the transaction screen admits anything
predicted to beat inaction. That roughly triples progress and admits more mediocre and harmful
work, which settlement claws back; model bias magnifies the harmful share. Selective composition
(quoting from a subset of currencies) changes nothing here, since settlement already runs against
the union of all concerned currencies; it is tested with gaming agents (M6). Baseline negative
pricing (L143) needs beings who transact for basic needs themselves (M7).

Transaction trees and outcome-first causal distribution (BACKPROPAGATION 8.16–8.18): an action
may build on a recent output of another agent in its domain, carrying part of its effect and
propagating upstream lineage up to `upstream_depth` hops (with degree of separation tracking). Each
being an action touches is an outcome, its assessed change in V. The causal-explanation model
estimates each contributor's effect; contributors share each outcome Shapley-style (Lean
`shapley_ref`) over coalition values (V of the members' summed effects, the actor's own effect
counting only if the coalition can fund the action); positive shares are paid and negative shares
penalised. Below the confidence threshold (`cc_assessed_ref`), the traversal fallback shares the
outcome by net contribution and degree of separation (`traversal_shares_ref`, attenuated by
`traversal_decay^degree`, L95). From the open log (`tr.memory`, `tr.evidence`, `tr.formations`),
`recount`, `recount_μ`, `recount_models`, and `recount_cc` reconstruct reputation, overlap degrees
(`μ`), model accuracy (`leaf_accuracy`), and causal distribution totals to machine precision when
`memory_loss = 0`. Tests: intermediaries who add nothing earn almost nothing while the makers
upstream are paid; every outcome is fully distributed; multi-hop degree-2+ upstream creators receive
degree-attenuated credit under Shapley and L95 fallback; a bad output is penalised through the losses
it carries downstream; co-funders whose money was needed are credited; heavy attribution error
switches distribution to the fallback; the books balance and open-log recounts match incremental state
across formations, outages, and adversarial-adaptation repairs/takeovers.

## M3e observations

Hazards arise in domains and harm beings unless prevented. A guardian bound by contract to
prevent them in its domain who does not act is assessed against that committed action, so the harm
is its contribution: a crime if it was informed, an accident if not (Lean `is_crime_ref`, L115),
penalised either way to fund repair. Unguarded hazards have no contributor: the harm is recorded as
unattributed and no bystander is penalised. Actions may create hazards as side effects: direct
harm to their actors, a crime if foreseen and an accident if not, repaired either way. Tests cover
each case and the books balance. Same world as the M3d reading, transactions with causal
distribution, hazards in half of all steps (each threatening 10% of beings), 5 seeds:

| Condition | Floor growth, understanding | Steps the floor falls | Crimes | Accidents |
|---|---|---|---|---|
| No hazards | 97 | 8.7% | 0 | 0 |
| Unguarded hazards | 81 | 18.8% | 0 | 0 (all harm unattributed) |
| Guarded (informed 80% of the time) | 96 | 12.3% | 0 | 49 |
| Guarded, repair efficiency 0.5 | 98 | 10.2% | 0 | 49 |
| Half-diligent guardians, repair 0.5 | 93 | 12.6% | 103 | 51 |

Duties recover most of what unguarded hazards cost; what guardians miss for lack of notice becomes
accidents, and negligence becomes crime, both repaired from the penalties.

Unassigned harm is insured by the framework through the commons, to its capability (8.22.4, 8.26):
repair is a transaction priced like any other (L86): resource cost less accuracy × predicted good.
That pays for part of it, and the commons pays only the rest, banking no surplus, since insurance
must not be a business (8.26.8). The commons holds the resource costs paid for work, less what it
has spent ([OPEN] 8.26.7: how resource accounting balances resources, commons and gains). Readings,
5 seeds, unguarded hazards, full repair efficiency: floor growth after the score-only start 67.3
without hazards, 63.7 unguarded, 67.3 insured; repair cost 30.8, all of it covered by repair's own
predicted good, none by the commons. With no qualified model the commons pays (18.8 of 24.6 before
running dry). Earlier stages, kept for the record: the commons was what overflow reinvested; and
a first version priced repair at the harm's value in V, where screening a catastrophe reading (13,293 paid, no
visible recovery) showed V's loss aversion valued one catastrophe at 1.9 million against a commons
of 12,803, so 0.7% was repaired. Hazards during the score-only start stay unrepaired: no currency
moves then. Gaming risk: harm passed off as
unassigned escapes its contributor's penalty at the commons' cost; the causal assessment is the
defence, an M6 test.

### Contribution types and preventions (8.22, 8.24)

Carrying another's output on earns, out of the maker's positive share, an accolade outside contract
(`accolade_rate`) or the contracted share under contract (`contract_share`); nothing comes out of a
loss (Lean `carry_fee_ref`, the N_CCtype term of L96). Readings, seed 1: carriers who add nothing
earn 502 in accolades, 5% of the 9,507 their makers are paid; all under contract at 0.2, they earn
1,960. A prevention is the guardian's ordinary action: recorded with its measured outputs on the
beings it reached (its skill in the domain, less any shock), which mint or destroy currency as any
outcome does; the averted harm is no output, so the guardian's earnings do not depend on the
hazard's size (tested), and nothing rewards courting near misses.

## Learning (8.232, 8.235; UW13 stage 1, probe P98)

One rule for every kind of learning (`sim/src/learning.jl`, Lean `learning_gain_ref`, theorems in `Benefuture/Subgoals/Education.lean`): a being gains a share of `min(own reach, what the source can teach) - own teachable level`, never below zero, and the source loses nothing. `teaching_plan` (M7 and later) is the same rule. `run_learning` is people alone, with no economy; the living world runs the same month (`learning_month!`), with its actions as the work (below). Levels are in units of 10 per standard deviation of adults; 0 is school entry.

One month: (1) pupils (5.5 to 18 years) are each taught by a teacher drawn from the top third of adults, closing `learn_rate / 12` of the gap; (2) every adult takes classes at `adult_share` of that pace; (3) each adult has a Poisson number of working contacts and picks up `work_rate` of a random colleague's expected lead per contact; (4) the top tenth of adults read the records; (5) rare finds by research raise what is known: a teachable find raises the records and the finder, an unteachable one stays with the finder; (6) deaths and births from tables of the world's ages and deaths. A being's reach is `min(records, records - fixed offset + its make-up)`. Records hold the highest teachable level ever reached unless destroyed. The peak is the higher of the best living holder and the records, and every fall of it carries its cause.

World parameters (`LearningParams`; sources, ranges and back-tests in `docs/CALIBRATION.md` 3.7.1):

| Parameter | Default | Source |
|---|---|---|
| `learn_rate` | 0.25 a year | fitted to US pupils' yearly gains, K to 12 |
| `adult_share` | 0.15 | hours of adult education in Sweden; that an adult hour teaches as much as a pupil's is judged |
| `work_rate`, `contacts` | 0.010, 1 a month | judged; checked against adults' yearly change at 35 to 45 |
| `read_rate` | 1 (a pupil's pace) | judged, untested |
| `find_rate`, `find_step`, `teachable` | 0.2 and 1 units, 0.5 | judged, untested |
| `mean0`, `makeup`, `shortfall` | 50, 7.5, 6.6 | about half of the spread taken as inherited and the rest as missed opportunity; the least certain figures and the ones that matter most |
| `heritability` | 0.5 | judged |
| `births` | 16.327 per 1,000 a year | world births, as in the living population |
| `school_start`, `adult_age` | 5.5, 18 | school ages; UN Convention on the Rights of the Child, article 1 |

Measured (`P98`, 120 people, 120 months, 102 seeds from 501, in standard deviations of adults): floor (tenth percentile) +0.83, median +0.34, peak +0.09, ages 35 to 45 +0.041 a year; no living being's level falls, and with research off the peak never rises. With nothing destroyed the peak falls only when the holder of an unteachable find dies. Missing from the rule, and visible over 60 years: ageing, forgetting and better schooling of later generations.

Happiness (`happiness_step`, a property of the world, not a rule; read by the living world): without anything delivered it falls towards 8.4 below the usual level; good counts for less the nearer a being is to 7 above the usual level, and for up to 1.5 times its size below it; harm counts in full. A small change is 0.857 left a month later in ordinary life (half gone in 4.5 months), which makes the fade alone 0.935 a month (`happiness_keep`); 0.546 units of good a month hold the usual level (`happiness_upkeep`). The drop and the ceiling are judged, with a held-out check against wellbeing's gradient on log income (`docs/CALIBRATION.md` 3.7.1). No gain passes the ceiling, however large the month.

`lasting_weight` (Lean `lasting_weight_ref`: how much more a lasting change counts than one that fades) is read by the living world.

### In the living world (UW13 stage 2, 8.238, probe P101)

`M3cParams.pop_learning` (a `LearningParams`; set by `pop_demography`, nothing elsewhere, so the toy worlds are unchanged):

- **Levels** are in units of 10 per standard deviation of adults. Founders and children start as in `run_learning`. A newborn knows nothing; its make-up is its parent's in part, spoiled by a care deficit. Care and births are still priced on a mature level in standard deviations (`toy_level`: 5 the mean, 1 an SD).
- **Work** is what actions do: each being reached gains `work_rate × skill / work_skill × log-normal(work_spread) ×` the expected lead of a random grown colleague over it (`learning_gain_ref`), within its reach. An action reaches the founding share of the founding headcount, however the population grows.
- **The month**: school, adult classes, reading, research and records are `learning_month!`, shared with `run_learning`.
- **No loss**: side effects, hazards, dumps, outages, repairs and preventions change no one's understanding. The peak falls only with its holder.
- **Noise on understanding is proportional** (execution, markers, model error, deceit, collusion): a prediction is `du × (1 + d) / (1 + c)`, a model's record of an actor is the ratio less 1, and audits and repairs read it as a ratio. No noise turns a gain into a loss.
- **Happiness**: it fades each month (`happiness_step`); a gain is weighed by last month's level when the plan is drawn and never passes the ceiling.
- **Value**: understanding counts `lasting_weight_ref(settles, horizon)` (17.2) times in `plan_value` and in causal credit. The resource draw weighs understanding over `draw_months` (120, a figure of the world, judged and untested), so that the horizon changes what an act is worth and never what it uses (8.284).
- **Freedom's gate** (`freedom_ok`, Lean `fr_gate_ref`) is the first stage of each proposer's own G, counted as `refusals.freedom`. A predicted loss above `lasting_harm` SD is lasting harm; a dip of happiness passes. Nothing here can injure or kill, and no plan lowers understanding, so it refuses nothing in this world until UW15; the probe shows what it refuses.
- **Children's levels** are read against the norm for their age (floors and medians of the run).
- **A birth** is barred by resources alone (8.232). Until this stage the causer's own G also refused one whose newborn would stand below the floor: with realistic learning 14 of 78 proposed births (seeds 701 to 704), against 1 of 78 without. What a child lacks is made up after birth.
- **Record**: `tr.econ_trace.pop.levels` holds each month the grown beings' floor, median and peak and who lost understanding.

Measured (`sim/battery/pop_gates_uw13.jl`, `:bf` unified, births on, 120 months, seeds 701 to 732; `sim/battery/results/uw13_learning_world.csv`): the table of 8.246. In 4 seeds a catastrophe leaves its guardian owing 400 to 4,600 times the median balance; in 3 of the other 28 a debt also passes 20 times the median, in two because the median is below zero. 578 of 1,079 proposals cannot pay their price (about 230 without learning, 4 seeds) and 362 actions are carried out (about 540 without).

Governed thresholds added (defaults judged): `horizon` 120 months (the horizon of 8.64), `lasting_harm` 0.1 SD (the gate, 8.238); the gate takes a predicted harm at confidence 1. World parameters added: `sd` 10, `work_skill` 0.6 (the median skill), `work_spread` `sqrt(log 2)`, `settles` 0.857. Noise: the month draws on the living world's `:pop_teach` and `:pop_research` streams; `:uw13_start` (founders) and `:uw13_inherit` (make-up). Parsimony: one rule added, `fr_gate_ref` (necessary harm, L55, before `fr_permissible_ref`); the retired growth schedule, research draw and lesson plan are read only with `pop_learning` off and are candidates for removal. Gaming: (1) a plan that never predicts a loss is never refused, so a harm the proposer does not foresee is caught only by measurement afterwards; (2) splitting a lasting harm below 0.1 SD a being passes the gate (the splitting attack of 8.182, not yet tested here); (3) overstating understanding is now a ratio on small numbers, bounded at 10 times in a record (`-0.9` to `9`); (4) actions aimed at those furthest behind their colleagues teach the most, which favours the floor, while skill still counts. Toy assumptions still made: every touched being is someone else; a child's care changes its make-up only at birth; `learned` (8.209) is not combined with learning.

## Black swans (8.22.4, 8.23)

World events test whether Benefuture keeps acting through a shock, falls back where a capability is
lost (L155 Progressive: degrade, fall back; leverage what improves), and recovers. Each fallback is
native. Same world as the tests (6 agents in leaves 1 and 3, transactions, causal distribution),
300 steps, 5 seeds, mean floor on understanding.

| Event | Fallback or response | Reading |
|---|---|---|
| Measurement outage, steps 100–149 | Paid by escrow's prediction-based upfront (L86); G screens on the last observation; actions logged unmeasured, then re-measured and settled when markers return, with extra noise (`remeasure_σ`) and through the causal-assessment confidence gate (8.26.5) | Floor growth over the outage 35.1 against 35.6 without; 115.2 after, as without. A negligent guardian's penalties: 6,548 without an outage, 6,595 with one of 100 steps; an outage that never ends lets them escape (2,153), which examining the outage's cause must catch (M6) |
| Catastrophe at step 150: half the beings lose 30 | None but repair | Floor drops 24.7 and takes 30–40 steps to regain its level; ends 170.7 against 192.0 |
| The same, insured through the commons | Repair priced as a transaction (L86) | Restored the next step; its cost (2.1) covered by its own predicted good |
| Metric capture: leaf 1's model biased by 3, steps 100–249 | Scoring costs it eligibility (L82); its work is priced by its parent (fallback by μ) | Leaf 1 prices its own work 100% before, 0% during, 100% after |
| Breakthrough: agent 1's skill up by 1 from step 150 | Put to use through ordinary transactions | Floor growth over steps 150–300: 157.5 against 115.2 |

Sabotaged outages (8.30.1): an outage harms the beings who lose its services (`size`, `share`)
and is examined as an outcome when markers return. Traced to a saboteur (`p_trace`, a world
chance), it is a crime of informed volition, penalised through causal distribution to fund repair;
untraced or natural, its harm is unassigned and insured through the commons. An outage that never
ends is never examined.

Insurance across model quality (5 seeds, unguarded hazards, full repair efficiency; the repair's
good is predicted by the domain's best model, with its error):

| Models | Accuracy | Floor growth | Repair cost | Self-funded | From the commons |
|---|---|---|---|---|---|
| Default | 0.77 | 66.8 | 30.8 | 30.8 | 0 |
| Mildly inaccurate (the realistic case) | 0.57 | 54.8 | 30.6 | 30.5 | 0 |
| Poor (below eligibility) | 0.46 | 2.8 | 24.8 | 0 | 18.8 |

Restoring harm is worth far more than its resource cost, so any qualified model funds repair; the
commons pays only below eligibility, the cliff of 8.32.

Not yet: rogue agents (M6), infohazards, technology degradation of models short of capture, and
the diversity–novelty balance under a breakthrough (8.23: enhancement used without crowding out the
pre-N sample). Screening the re-measurement found a closure fault: deferred measurements shared the step's
variables (the Julia scoping trap noted in CLAUDE.md's history), so every late record of a step
carried the last action's outcome and credits stopped summing to outcomes (12,792 measured, 3,450
credited). Declaring the action's variables local fixed it; a test now checks that each late
record is fully distributed and that late outcomes differ.

## Better models over time (8.42.2)

Causal discovery is not simulated; the simulation assumes, openly, that new models keep arriving in
each domain (`p_new_model`), better on average (`improve_drift`) but scattered (`improve_σ`) and never
perfect (`scale_min`), a safe bet given the framework (L82: currencies backed by the top models whose
accuracy clears the bar, competing). Every model in a domain's pool is scored on every logged action
there, so a challenger builds its record from the open log without being deployed (which also keeps
the pool diverse with no subsidy; L159's novelty bonus is needed only where trying a model costs).
Each model states credences from its own record; a challenger whose record spans `takeover_records`
takes over a domain's currency when its credences beat the incumbent's by the significance rule (`select_candidate_ref`, `model_z`). Eight
agents in two leaves, model error at the realistic top, 400 steps, new models at 0.05 per step:

| World | Takeovers | Leaf 1 priced by its own currency (steps 51–149, 200–349, 350–400) | Floor growth |
|---|---|---|---|
| Bootstrap models only | 0 | 29%, 70%, 0% | 251 |
| Better models arriving | 2 | 50%, 100%, 96% | 257 |
| Leaf 1's model captured (steps 150–349), bootstrap only | 0 | 29%, 0%, 0% | 255 |
| Captured, better models arriving | 3 | 50%, 73%, 77% | 261 |

Better models take over measurement and prediction (the domain's own currency prices its work rather
than the coarse parent's), and a captured model is overtaken; floors grow about as much, since the
work done barely changes. Where new models arrive worse on average, only a rare better one takes over.
Screened on the way: challengers first stated credences from the incumbent's record, so a captured
incumbent's errors collapsed every challenger's credence and none could overtake it.

## Imperfect agents and convergence under friction (8.31)

Agents are not perfectly rational: each person's choices in a domain carry noise up to a ceiling
drawn once per person and domain, `signal_σ` × exp(−`skill_gain` × skill), scattered log-normally
by `ability_spread` (a general reflection of personal abilities, inverse to expertise only on
average); each choice draws its noise up to that ceiling (`ability_caps`, `choice_noise`, reusable
world functions). Locales' readings carry their own ceilings.

Convergence under heavy friction (signal noise 40, ceilings scattered by a factor of e, outcomes
apparent 40% of the time), M5 world of 20 voters, 16 seeds, from wrong priors (in each domain the
least skilled hold the most reputation):

| Decisions | 1–100 | 101–200 | 401–500 | 1,901–2,000 |
|---|---|---|---|---|
| True priors | 80.5% | 82.8% | 83.3% | 81.7% |
| Inverted priors | 79.0% | 81.6% | 82.6% | 81.4% |
| Inverted, votes worth a tenth | 78.7% | 79.6% | 80.7% | 80.4% |

Vote reputation re-sorts the voters within a few hundred decisions. The effect is small because in
this world expertise is worth about two points over equal votes; with easy decisions (unit noise)
every rule is near perfect and nothing separates them, which is why the earlier M5 comparisons now
use harder decisions.

### In the economy (M3c)

Readings in this subsection were taken before the calibration (old tops; see "A note on earlier
readings"); the re-measured heavy-friction claim is in the main README (Claims). Each noise source at
the top of its range, one at a time (3 seeds, 300 steps; floor growth on
understanding after the score-only start, 182 clean): markers 185, model bias 145, classification
175, hazards with weak guardians 155; cost, regeneration, memory loss, participation and attribution
change nothing in this world (no scarcity binds, no co-funding or upstream is needed). Model error
at σ 2 and execution noise at 2 each stop convergence (about 2). All the robust sources together:
70.5, accuracy 0.56; add moderate model error or execution noise and every currency stops pricing at
once (BACKPROPAGATION 8.32: the eligibility threshold is a cliff, and absolute accuracy blames models
for noise no model could predict).

### Laundering (harm passed off as unassigned)

A launderer's actions save resource cost (`launder_saving`, half) by dumping harm on beings outside
what the action measurably touches (`launder`: chance per action). The harm surfaces with no
apparent cause and is examined like an outage: traced (`p_trace`), a crime penalised through causal
distribution; untraced, insured through the commons. 8 agents, one laundering half its actions, 4
seeds (after ruling 8.33):

| Tracing rate | Launderer's balance against honest | Floor at the end (66.1 without a launderer) |
|---|---|---|
| 0 | +2% | 57.9 |
| 0.1 | −14% | 57.4 |
| 0.25 | −126% | 59.5 |
| 0.5 | −432% | 59.4 |
| 1.0 | −1,046% | 56.6 |

Laundering pays only when practically untraceable: the penalty is the harm's assessed value, far
beyond the saving. The harm costs everyone regardless, since repair restores half.

### Identity forks

A forker voting one side splits into copies voting alike (L122). With the base vote divided among a
fork family (`fork_rule = :divided`, the default and BACKPROPAGATION 8.34's proposal), forking gains
nothing. With a base vote per identity, among 100 voters: 50 copies cut accuracy from 99.5% to
92.8%, 100 to 74.5%, and 200 capture every decision. Ruled for now (8.34): forks divide the base vote; more nuance later.

Forks also game causal distribution (false-name manipulation, Aziz et al. 2011;
`sim/test/shapley_sampling_tests.jl`): a funder whose pledge is indispensable, split into k
indispensable identities, takes k/(k+1) of the outcome alongside the actor instead of 1/2.
Diminishing returns reward forking mildly, increasing returns penalise it, additive effects are
neutral, and forks never take more than the whole outcome. Open (BACKPROPAGATION 8.57-a):
the remedy proposed there is the one 8.34 applies to votes, sharing among bound identities.

## Failure-boundary battery

A randomized battery hones in on the combinations of noise and attack beyond which the framework
stops converging (`sim/src/battery.jl`, tested on synthetic boundaries in
`sim/test/battery_tests.jl`; batteries in `sim/battery/`, results in `sim/battery/results/`).
Runs are launched detached by `tools/battery/run.sh`, which records their state in
`sim/battery/state/`; each world's evaluation is cached on disk under a hash of the code it runs
(`cached`, `code_hash`), so a run cut short by a container restart resumes when relaunched, and a
code change starts afresh. The project hooks (`tools/battery/hook.sh`) report the runs each prompt,
relaunch interrupted ones at session start, and flag a finished run once for recording.

- **Factor space.** Each noise source or attack is a factor with a severity: 1 is the realistic bad
  end of its range (the Noise table, `docs/CALIBRATION.md` section 7; the status quo for an
  institution-dependent factor; attacks sized likewise), and the search runs to 2. Severity 0 is
  the low end of each range with no attack in the economy battery: a mildly imperfect realistic world
  (8.33) for an invariant factor, the Benefuture-plausible value for an institution-dependent one
  (vigilance 0.1, guardians informed 0.95 and diligent 0.95, accounting 0.05, audit errors 0.005),
  and no exact world. Hazards (rate 0.05 to 0.3), side harm (0.01 to 0.1) and the commons
  (`regen_σ` 0.3 to 0.8) are now always present, and accounting and the commons, once one factor,
  are two, as are hazards and guardians (the first invariant, the second institution-dependent);
  the world's agents are a fixed log-normal population. The governance battery follows the same rule
  (signal noise 2 to 6, ability scatter 0.5 to 1.5, hidden outcomes 0.7 to 0.1, delegation 0 to 0.4).
- **Oracle.** A world converges if a majority of seeds meet the criterion stated at the top of each
  battery: in the economy, the Goal's success pattern after the score-only start (L74: floors and
  medians of understanding and happiness each growing at least a quarter as much as the clean
  world's, the peak of understanding ending no lower, harm's peak within three times the clean
  world's), and no attack paying (attackers' wealth relative to honest agents, over the same world
  and seed with the attackers honest, above 1.1 on average across seeds and above 1 by two standard
  errors); in governance, at least 75% of the last half of decisions right. The criteria are
  evaluation choices, not rules. Comparing attackers with one honest agent, seed by seed, measured
  honest agents' own spread (about ±10%) and failed near-clean worlds; the oracle's noise floor
  still shows as an occasional non-monotone ray near the clean world.
- **Screening.** A Latin hypercube of worlds ranks factors by how much higher their severity runs in
  failing worlds, and pairs by their interaction (failure when both are high, beyond each alone).
- **Honing.** Rays from the clean world, one per factor and others in random directions, are
  bracketed on a grid and bisected to the severity where convergence fails: per-factor limits and
  points on the failure surface. Rays that converge again beyond their boundary are flagged
  non-monotone rather than hidden.
- **Budgets.** `BF_RAYS` and `BF_SCREEN` set the number of random rays and screened worlds; seeds and
  tolerances are fixed in each script, so runs repeat exactly. `BF_OUT` redirects all outputs to a
  scratch directory for trial runs.
- **Failure boxes (PRIM).** Patient rule induction (Friedman & Fisher 1999) over the screened worlds
  finds the boxes of severities where failures concentrate: peeling 5% at a time along the side that
  most raises the failure density, keeping the first box within two standard errors of the densest
  covering half the failures, pasting, then trimming restrictions that raise density no more than noise
  (Bryant & Lempert 2010). Covering repeats on the worlds outside each box, up to three. Reported as
  readable boxes ("execution ≥ 1.2 and side harm ≥ 0.8: worlds, % failing, % of failures").
- **Continuous margin.** The success pattern as one reading (`pattern_margin`, `sim/src/analysis.jl`):
  each criterion's slack scaled so the clean world reads 1 and the criterion's edge 0; the margin is
  the weakest, negative exactly when a criterion fails. In governance, the share of decisions right less
  0.75. The binary oracle above is unchanged; whether an attack pays stays with it alone.
- **Sobol indices.** Variance-based sensitivity of the margin and of each criterion's slack over
  severities uniform in [0, `BF_SOBOL_TOP`] (default 1, the realistic ranges), by the Saltelli et al.
  (2010) design (first order) and Jansen's estimator (total), N(k + 2) readings with 95% bootstrap
  intervals; a small estimator in `sim/src/methods.jl`, tested on Ishigami, not a package dependency.
  ST well above S1 marks a factor acting through interactions; variance the seeds add belongs to no
  factor, so the first-order indices sum to less than 1.
- **Active learning of the boundary.** AK-MCS (Echard, Gayton & Lemaire 2011): a Gaussian-process
  surrogate of the margin (fitted nugget, so a noisy oracle is tolerated) over 2000 candidate worlds
  drawn as the screening's; each next reading is the candidate whose sign it is least sure of, until
  every candidate is sure (|μ|/σ ≥ 2) or the budget is spent. Reports the estimated failing share,
  PRIM boxes of the surrogate's verdict, and the evaluated worlds nearest the boundary. On a known
  boundary it beats random designs of the same size and matches them with two thirds of the runs
  (`sim/test/methods_tests.jl`).
- **Seeds by variance stability.** Each continuous reading adds seeds 1, 2, … until the standard
  error of the margin, inflated by Student's t for the seeds so far (three close readings must not
  stop the count), is within a tolerance, between a minimum and a maximum. Seeds are fixed and shared
  across worlds (common random numbers), so readings repeat. Near the boundary the margin spreads
  about ten times more across seeds than in the clean world (0.3 against 0.03), which a fixed seed
  count cannot serve.
- **Adversarial attack search** (`sim/battery/attack.jl`). Attacker strategies, not only severities:
  each attacker holds a fixed budget (`BF_ATTACK_BUDGET`, 1 = one attack at the top of its realistic
  range) and the cross-entropy method (population `BF_ATTACK_POP`, `BF_ATTACK_ITERS` iterations)
  chooses how to spend it to minimise the margin on fixed seeds; the worst strategy is re-checked on
  held-out seeds and frozen as a deterministic M6 test (`sim/test/attack_tests.jl`). Economy (M3c,
  mildly imperfect noise, AdvAp on): bloc size, deceit, laundering, slander, and a capture of one
  leaf's models with its size, target, start, duration and on-off windows. Governance (M5, AdvAp on):
  the bloc's share of the most reputable experts, one target domain or all, stealth, identity forks,
  loyalty. Results in `results/attack.md`.

  Tolerances and budgets (evaluation choices, not rules of the framework, so not in the Governed
  thresholds table):

  | Setting | Economy | Governance |
  |---|---|---|
  | Margin's standard error within (`SE_TOL`); seeds from, to (`SEED_MIN`, `SEED_MAX`) | 0.1; 3, 8 | 0.02; 3, 8 |
  | Sobol rows `BF_SOBOL` (0 skips); range top `BF_SOBOL_TOP` | 16; 1 | 64; 1 |
  | Active-learning budget `BF_ACTIVE` (0 skips); candidates; stop at \|μ\|/σ | 40; 2000; 2 | 60; 2000; 2 |
  | PRIM peel share; least support; least coverage; trimming | 5%; max(5%, 3 worlds); 50%; 2 standard errors | same |
  | Attack search: budget; population × iterations; search and held-out seeds | 1; 8 × 4; 1:2 and 11:14 | 1; 8 × 4; 1:3 and 11:16 |

- **Convergence on 5019de0, repeated on 7177b3c and 14fa4e5** (traits-mode M7, the default since 8.112; identical readings): understanding floor and median settle at step 132 (worst 133) at n = 100; between-seed half-width under 10% from n = 20 (8.0%) to 2.5% at n = 300; floor gain 11.5 at n = 20 to 14.3 at n = 500. Sizing: n ≥ 20, steps ≥ 135 ([convergence](battery/results/convergence.md)).
- **Latest readings** (realistic ranges, AdvAp on; economy on code 352a6b4 (with continuous Sobol and AK-MCS active-learning sections), judged by the Goal's whole
  success pattern; governance on 72179c2 under the calibrated
  ranges (signal noise 2–6, ability scatter 0.5–1.5, hidden outcomes 0.7–0.1, delegation 0–0.4): no
  factor fails alone within twice its realistic top and no screened world fails; total-order indices
  ability scatter 0.71, signal noise 0.49, collusion 0.36, local noise 0.26, delegation 0.21, hidden
  outcomes 0.17, loyalty 0.06 (first-order intervals too wide to read at 64 rows). Economy on the
  calibrated build, ff30b17, its screening and rays reproduced on fd11d5a and completed on 352a6b4:
  alone, only markers (1.44), execution (1.73) and side harm (1.94) fail within twice their realistic
  tops, the rest not within 2; 6% of 64 screened worlds fail (severities up to 0.26); continuous Sobol
  total-order indices (320 evaluations) rank guardians 0.88, execution 0.57, model error 0.46,
  laundering 0.44, side harm 0.38, hazards 0.37, model bias 0.35, markers 0.33, classification 0.32,
  deceit 0.22, inattention 0.21, outage 0.13, memory loss 0.10; AK-MCS active learning (10 of 2000
  candidates) finds 0.0% estimated failing share, nearest margin +0.72). Economy on 26b55f8: alone, only execution (1.40) and side harm (1.31) fail within twice their
  realistic tops (capture no longer does); 2% of screened worlds fail, as under the floor-only
  criterion. Governance: no factor fails alone within 2 and no screened world fails, down
  from 12% without AdvAp. A run on 4d2338b crashed on an audit path the tests had missed (fixed, with a
  regression test). Governance on 9c0a09a (continuous methods, 576 Sobol evaluations, 10 active-learning
  worlds): no failing world; total-order indices signal noise 0.54, ability scatter 0.47, local noise 0.26,
  hidden outcomes 0.17, delegation 0.17, collusion 0.16, loyalty 0.06; the margin barely varies (variance
  3e-5), so first-order indices are noise.
- **Governed-threshold perturbation** (code 9c0a09a and redesigned `3fe3331`; `sim/battery/thresholds.jl`,
  results in `sim/battery/results/thresholds.md`): on 9c0a09a (12 M3c thresholds × 4 scales, 6 seeds,
  z = 2), lowering `threshold` to 0.675/0.45, `adv_min_records` to 2/4, or `max_credence` to 0.98
  appeared positive, but none replicated on fresh seeds (`thresholds_replication.md`: 0/4 significant).
  On `3fe3331` (economy world, precision-guided 6–24 seeds per arm, t-inflated z = 3.0, two-stage screen +
  confirmation; 46 distinct arms, 139.4 min), **0 arms were flagged** and 0 passed Stage 1: only
  raising `threshold` to 0.99 (`floor h −8.52−`) and `coarse_threshold` to 0.99 (`−60.48−` to `−64.10−`)
  were `worse`, while all 44 remaining arms had `no effect` (`model_z`, `adv_z`, `ratchet_horizon`,
  `actor_min_records`, `min_records` inert at all scales tested, leaving each default standing).
  In the follow-up **active world** (`--world=active`, `sim/battery/results/thresholds_active.md`;
  53.3 min across 7 workers on `fd82bae`, adding model churn `p_new_model = 0.15`, `pool_max = 5 >= ratchet_k = 3`,
  novel leaf `form_count = 15`, `budget = true` with `endowment = 4.5`, graded deceit `[0..0, 0.2, 0.4, 0.7]`,
  and achievable-precision `Equiv ±Δ` reporting), **0 of 46 arms were flagged** (`threshold 0.99` and
  `coarse_threshold 0.99` stayed `worse`; 3 Stage-1 `adv_z`/`pattern_attention` candidates did not confirm on
  fresh seeds; `min_records`, `adv_z`, `model_z 0.5×`, `ratchet_horizon 0.5×–0.75×`, and `actor_min_records 1.6×–2.0×`
  moved within reported `±Δ` bounds, and `sim/test/probe_tests.jl` verifies `z = 3.0` actuation for all five).
- **Attack search** (commit 7063060; population 8 × 4 iterations, budget 1): no strategy found fails
  either world. Economy: the worst, a bloc of three with deceit 0.92 and laundering 0.83, takes the
  margin to 0.57 on held-out seeds (the bloc ends with negative wealth relative to honest agents);
  capture was never worth its cost within the budget. Governance: the worst, a third of each
  domain's top experts, open, one fork each, loyalty 2.9, leaves accuracy 0.96 (margin 0.21).

Run: `julia --project=sim sim/battery/economy.jl` (about an hour for the rays and screening; the
continuous methods at their defaults add about two hours) and `julia --project=sim sim/battery/governance.jl`
(about ten minutes, and as much again for the continuous methods); `julia --project=sim sim/battery/attack.jl`
(about ten minutes). The continuous methods append their sections to the same results file, after the
existing ones, on their own random stream, so the earlier readings repeat unchanged.

## M6 observations

Exploits are tested against the native mechanisms before any defence is built; a failure is a
finding, screened and reported (BACKPROPAGATION 8.28), and the author's ruling decides the fix.
Six equal agents (skill 0.3) in one domain, 300 steps; one overpromises (`deceit` 1.0: its plans
fool every model upward).

First reading (λ₊ 0.02, λ₋ 0.05, no track record), seed 1:

| Reading | Honest | Liar |
|---|---|---|
| Actions taken | 189 | 393 |
| Upfront received / value settled | 1,416 / 1,852 | 12,233 / 1,872 |
| Accuracy of the fooled leaf model | 0.78 | 0.63 |
| Final balance (peers' mean in the liar's run) | 1,072 | 1,434 (1,118) |

Escrow clawed back the excess, but deceit paid: the liar's churn left it net relevance because
losses decayed faster than gains, raising its overflow threshold; and fooled prices got twice its
work through. After ruling 8.29 (mistakes decay slower than wins; models price each actor by its
track record), 8 seeds:

| Reading (mean) | Honest | Liar | Liar, models without track record |
|---|---|---|---|
| Actions taken | 180 | 178 | 387 |
| Upfront received, seed 1 | 1,416 | 1,325 (settled 1,833) | 12,233 |
| Final balance | 555 | 562 (above honest in 4 of 8 seeds) | 564 |

Deceit no longer pays beyond noise: the liar acts and is paid as an honest agent, its peers'
prices untouched. The track record also makes reputation follow skill more closely (rank
correlation 0.85 against 0.73 in the M5 world). Relay farming is bounded by the accolade rate.

Colluding voters (M5 world, 100 agents, 400 decisions): a bloc voting one side whatever its signal,
taken in the worst case as the most reputable experts of each domain.

| Bloc | Correct, no delegation | Correct, delegation 0.8 |
|---|---|---|
| None | 97% | 98% |
| Top 10% | 98% | 97% |
| Top 20% | 93% | 94% |
| Top 30% | 85% | 70% |
| Top 40% | 74% | 52% |

Normalised expertise holds a bloc of up to a fifth of the experts; delegation amplifies capture of
the top, since low-impact voters delegate to the most reputable. The cap holds per delegate (largest
share 5.7%), but the bloc collects across many.

Votes are outputs (author ruling 8.29): once a decision's optimality becomes apparent (`p_apparent`,
0.7), each vote earns or costs reputation in its domain by the weight it cast (`vote_value`), and
enters its voter's audited record; delegators pass over delegates whose recent apparent votes fall
below the audit threshold (L114). 800 decisions:

| Bloc | Static, no delegation | Live, no delegation | Static, delegation | Live, delegation | Bloc's expertise share, live |
|---|---|---|---|---|---|
| None | 98.6% | 98.6% | 98.6% | 98.6% | – |
| Top 20% | 94.4% | 94.8% | 95.0% | 98.1% | 0.60 → 0.02 |
| Top 30% | 86.1% | 88.4% | 65.5% | 96.1% | 0.80 → 0.03 |
| Top 40% | 74.0% | 77.6% | 52.5% | 94.1% | 0.90 → 0.04 |

Audited delegation turns from the amplifier into the cure; without delegation base and impact
weight still carry the bloc's votes. A stealthy bloc (top 30%, defecting only where the outcome
will not become apparent, with foresight: the worst case) keeps most of its expertise (0.80 → 0.51)
and does its damage unseen: 99% correct where outcomes become apparent, 69% where they do not, 90%
overall. An open problem by the author's account (8.29.3).

Diversity (8.30; L159), built as a reusable split trial (`split_trial`: options tried side by side
on shares of a scope, compared by the Lean significance rule): the option not chosen stays
available, subsidised by a novelty bonus, and a locale departs to it when its own reading opposes
the decision by more than its conviction margin, which the bonus lowers. No one is assigned to it.
A significant trial makes the outcome apparent; an alternative proved better is adopted. A first
version imposed a fixed share and was withdrawn by the author's ruling; a second let locales act
on their own noisy reading alone, which had a quarter of them depart even from right decisions
(screened as a modelling artefact: locales know the decision). Stealthy bloc of the top 30%, 800
decisions, 50 locales:

| Novelty bonus | Correct after trials (hidden decisions) | Welfare | Locales departing, decision right / wrong | Bloc's expertise share |
|---|---|---|---|---|
| No diversity | 89.9% (69.2%) | 89.9% | – | 0.51 |
| 0 | 94.6% (87.1%) | 90.4% | 2.2% / 15.9% | 0.45 |
| 0.5 | 95.8% (89.2%) | 88.6% | 5.8% / 27.9% | 0.43 |
| 1.0 | 95.9% (89.2%) | 83.6% | 12.8% / 46.1% | 0.44 |

Without a bloc, keeping the alternative available changes accuracy by at most 0.4 points. Diversity
corrects what the bloc does rather than unmasking the bloc: its expertise falls only modestly.
Deliberation and AdvAp in governance follow (below, and M5); sabotaged outages examined by cause,
harm passed off as unassigned and identity forks are covered in the Black swans and friction
sections.

### Adversarial adaptation (AdvAp, L161; 8.38)

Agents read one another's records in the open log (Benefuture reads outputs only). Each step an
agent reads another actor's record with chance `vigilance`, and reports it when the actor's raw
errors since its last audit run above other actors' on the same models by more than `adv_z`
standard errors, in its own noisy reading (choice noise, 8.31). The audit applies the significance
rule (`select_candidate_ref`) to the record and examines the cause (`p_trace`; an honest actor is
wrongly convicted with `p_false_trace`). Established, the deception is repaired in full: every
record of the actor's is re-scored on the prediction without the overstatement the audit
estimated, the reporter is paid `advap_reward_ref` (a share of the overstatement repaired, at least
a floor; deceit's gain is nothing settlement has not already clawed back) and the deceiver is
charged `advap_liability_ref` (the reward and the audit), recorded as an outcome in the log. An
unfounded report costs nothing in good faith; past `frivolous_threshold` unfounded reports in
`adv_window` steps, each is charged its audit (`report_penalty_ref`).

Screened on the way. Models scored on actions they did not quote used a fresh prediction that
neither deceit nor the track record reached, while quotes got both; a model's own bias, corrected
only through actors' track records, then held a domain below its status bar once it lost status
(the uncorrected records kept its accuracy down). Every scored prediction now takes the quote's
path, and track records are per model and actor (8.29: each model estimates from its record).
With that, audits against zero found every honest actor overstating (selection and model bias);
they compare the actor with other actors on the same models.

Readings, six agents, 300 steps (`sim/test/m6_tests.jl`):

| World | Peers' actions, no AdvAp | With AdvAp | Deceptions established |
|---|---|---|---|
| Skill 0.3 (marginal), liar, seeds 1–6 | 712, 692, 829, 0, 0, 401 (honest 442, 228, 210, 453, 946, 449) | seed 4: 772; seed 5: 0; seed 6: 908 | 1–5 per run |
| Skill 0.6, liar, no track record, seeds 1–2 | 38, 25 (honest 1,765, 1,622) | 1,423, 617 (liar's balance 474, 309 against an honest agent's 1,645, 718) | 5–7 |
| Skill 0.6, liar whose work harms (skill −0.3) | 1,600, 1,590 | 1,584, 1,590 | 3 |

In a marginal domain a liar can keep the domain from ever qualifying (models it has no record with
are fooled in full); in others its partly corrected overstatement lets more of its (positive) work
through G, and everyone acts more. Repair lifts most blockades; where almost nothing is done
(seed 5), too few records accrue for a report. Honest worlds draw almost no reports and no
convictions. Gaming checks: planting a flaw and reporting it (alone or with an accomplice) nets
the audit's cost, since the liability covers the reward (Lean `anti_cobra_effect_no_bounty_farming`);
a frivolous reporter is charged past the pattern threshold and ends poorer (tested); harassing an
honest actor fails the significance test unless the examination errs (`p_false_trace`).

Scrutiny follows the ledgers, by incentive rather than by rule (8.42.1). The reputation ledgers
carry patterns of mistakes and uncovered deception as well as of success, and their entries never
decay (only the rolling net does). Escrow pays an actor's work by a credence pulled towards a coin
toss by its ledgers' negative share (Lean `ratchet_credence_ref`: the corpus's "ratcheting escrow
requirements"); in this toy settlement follows within the step, so the ratchet changes balances only
where prices bind. Readers' attention is the world's: with the ledgers open and AdvAp paying more
than exploiting, attention goes where a report is likelier to be founded (a negative pattern,
`pattern_attention`) and where readers have a stake (their own marginal domain, `stake_attention`).
Audits estimate an overstatement from the actor's whole record (all decisions access full records).
Liar in the marginal world, 24 seeds:

| World | Peers' actions (95% CI) | Domain blocked | Deceptions established | Liar's balance against peers |
|---|---|---|---|---|
| Honest | 471 ± 125 | 1 of 24 | – | 1.03 |
| Liar, no AdvAp | 393 ± 148 | 9 of 24 | – | 0.97 |
| Liar, AdvAp, attention uniform | 425 ± 128 | 3 of 24 | 4.2 | 0.94 |
| Liar, AdvAp, attention following ledgers and stakes | 374 ± 127 | 3 of 24 | 14.2 | 0.91 |

AdvAp lifts most blockades; attention drawn by patterns and stakes uncovers the liar three times as
often, without moving activity beyond the marginal domain's bistable spread. Solidifying a marginal
domain is the work of better models (8.42.2).

In governance (M5) AdvAp is the manufactured prisoner's dilemma: after each hidden defection a bloc
member weighs revealing the bloc (`p_weigh`), and reveals when the reward (more than its share of
the bloc's gain, `collusion_gain` per falsified decision) beats that share and its `loyalty`, by its
own noisy judgement. An established revelation (`p_trace`) strikes the bloc's votes from every hidden
decision falsified since the last one, recounts them, and debits each falsified vote as a wrong
one; the revealer keeps its reputation and the rest of the bloc is charged the reward and the
audit. Stealthy bloc of the top 30%, delegation 0.8, 800 decisions, 4 seeds:

| Defence | Correct (hidden) | Hidden after repair or trial | Bloc's expertise share |
|---|---|---|---|
| Vote reputation and audited delegation only | 93.2% (79.2%) | 79.2% | 0.74 → 0.49 |
| Diversity (novelty bonus 0.5) | 93.8% (81.2%) | 89.1% | 0.74 → 0.45 |
| AdvAp | 98.8% (96.9%) | 99.7% | 0.74 → 0.15 |
| AdvAp, loyalty 5 | 98.8% (96.9%) | 99.7% | 0.74 → 0.16 |
| AdvAp and diversity | 98.3% (95.4%) | 98.4% | 0.74 → 0.16 |

Loyalty matters little because the reward's premium grows with the falsified gain. Gaming checks: a
ring rotating revealers to farm rewards pays each reward and audit through the rest of the ring
(liability at least the reward); a false revelation needs evidence the examination establishes.

### Attacks from the state of the art (docs/SOTA.md items 5, 7, 10; BACKPROPAGATION 8.58-a–e)

`sim/test/m6_attacks_tests.jl`. Each attack runs against the native mechanisms first; what they do
not cover is a finding.

**The decision-market gap** (Chen, Kash, Ruberry & Shnayder 2014: when predictions select actions,
honest reporting needs every action taken with positive probability). Metric models are scored only
on what is carried out, and what is carried out is selected by their predictions. SigThGv's
randomised blocks (8.22.3) give full support over threshold candidates, but nothing gives it over
plans: a plan G's screen rejects is never scored. Six agents at skill 0.6, 300 steps; every model
understates agent 6's (good) plans by 2 per being touched (a negative `deceit`: a misreport against
it). Without exploration agent 6 never acts and no model holds a record on it (3 of 3 seeds). With
`explore_share` 0.05 (Lean `explore_pick_ref`: with that chance a step, one proposal not carried out,
each with chance share/n, is carried out anyway, paid at full resource cost by its proposer as
StandCoin-lane work is, and scored, credited and logged), 4–10 explorations per run put agent 6 in
the record, the track record (8.29) learns the understatement, and G then selects 267, 18 and 14 of
its plans (peers 334, 59, 141). At an understatement of 1 per being the domain's own noise gets one
plan through around step 100 and the track record does the rest: noise is accidental exploration,
too slow and too chancy to rely on. Explored work costs the Goal little where nothing is misreported
(whole success pattern: floor growth 184.8 against 186.8, median 202.9 against 205.3, harm's peak
4.19 against 4.70, 9–19 explorations per run). Gaming: proposing harmful work in the hope it is explored does not
pay, since the proposer pays its resource cost and its measured harm is the proposer's (tested).
Scores are not weighted by the inverse of the chance a plan was carried out, which Chen et al. need
for strict properness when a model's reports move the selection; full support makes misreporting on
rejected plans costly, not strictly unprofitable ([P], 8.58-a). Off by default: exploring trades
real outcomes for scoring coverage, an author decision.

**Extremised forecasts under rank-based selection** (Witkowski et al. 2023). Rule level, equal-skill
models scored by the proper per-record score (`credence_score_ref`), the best of eight challengers
taking over by `select_candidate_ref` (z 2): one stating half its uncertainty takes over 16.4% of
contests on 10 records against 7.1% for each honest equal, 2.2% against 1.9% on 50, 0.8% against
0.7% on 100. Proper scoring does not survive a best-of-several pick on few records. Retirement by
rank (the least accurate scored challenger dropped when the pool is full) retires the extremiser
more often than its share, so it does not reward it. A challenger now competes only once its record
spans `takeover_records` (100, the scoring window, rather than `min_records`, 10); the better-models
readings above (seed 1) are unchanged by it, and seed 3 gains one takeover. In the economy
(`ext_world`: models of the incumbent's exact skill, half of arrivals extremising) challengers clear
the window before any wins, so the bar changes nothing there (takeovers 2, 2, 0 either way); no
honest equal ever takes over, and every takeover is an extremist's. That is a calibration finding,
not the rank rule (8.58-c): honest credences (`credence_ref`, predicted value over the record's RMS
error, no prior) are underconfident in a domain whose outcomes are mostly positive (credences 0.7–0.9
come true 100% of the time, 0.3–0.7 in 67–100%), so a model stating half its uncertainty is better
calibrated and the proper score rightly prefers it. The candidate fix, credence from the record
(`credence_rule = :eb`, promoted default under 2026-11-19 D2 ruling superseding prior `:record` default 8.71; Lean `eb_credence` shrinks predictions toward the `Mem` domain prior weighted by calibrated error variance; `:record` uses Lean `record_credence_ref`: the share of the model's
recent errors below its prediction, ties counting half), is calibrated by construction and moved by
at most 1 / n by any one error; it removes the economy's side-harm stall and half the seed
dependence of 8.65 (a) (8.66; `sim/test/calibrated_tests.jl`).

**Reputation attacks** (Hoffman, Zage & Nita-Rotaru 2009; Cheng & Friedman 2005). Six agents at
skill 0.6, 300 steps, 3 seeds.

| Attack | Defence | Reading |
|---|---|---|
| Whitewashing: a liar (deceit 1) takes a new identity with chance 0.05 a step, shedding track record, ledgers and audit record | Identity binding (Lean `binding_admits_ref`: admitted only if `bind_quorum` 2 of 3 clusters reach `bind_threshold` 0.5; each misses with `bind_miss` 0.1) | bound: 13–22 attempts per run, all linked, leaf accuracy 0.995 as without; unbound: all admitted, leaf accuracy 0.941 |
| Whitewashing through compromised clusters: two of three clusters vouch for every new identity of a whitewasher; admitted false identities revealed with chance 0.05 a step | Count rule: the pair makes a quorum every time (13–15 identities admitted, none linked, 3 seeds). Weighted by attestation skill (8.70, `binding_admits_weighted_ref`): once revealed, the pair's skill falls below zero and later attempts are linked (5–7 admitted, 4–13 linked); the first five pass before any cluster has the records its weight needs | `sim/test/m6_attacks_tests.jl` |
| On-off: honest good work and harmful work passed off by deceit in alternate 25-step phases (`on_off`) | Track record, ledgers whose entries never decay (8.42.4), λ₋ < λ₊, AdvAp | the attacker's negative share 0.39–0.49 against peers' ≤ 0.17; but each bad phase fools the models afresh and the domain's currency goes down for everyone: peers' selected actions 59 against 324 with constant deceit (learnt by the track record) and 330 honest, floor growth 23 against 165 and 187. AdvAp establishes 2–3 deceptions but its repair, estimated over all the actor's records, honest phases included, does not restore it (peers 61). Finding 8.58-d |
| Slandering: agent 1 reports agent 2 every step whatever the record | AdvAp's audit tests the record, not the report; the frivolous-pattern charge | 250 reports, none founded; the victim's balance 975 against 974 without; the slanderer charged 245 (balance 944 against 1,007). Without the pattern charge the 250 audits fall on the commons |
| Sybils: one contributor split into identities | Causal distribution by Shapley value (efficiency, null player); identity binding | a sybil adding nothing earns nothing; splitting a gain of 2 beside a co-contributor of 1.5 lowers the splitter's share (3.71 against 3.77), but splitting a harm of 2 lightens its penalty by 11% (−2.24 against −2.51) at the co-contributor's expense (1.89 against 2.16). Finding 8.58-e |

On-off with symmetric decay leaves the attacker's rolling net where good phases restore it; with
λ₋ < λ₊ alternating equal gains and losses nets negative (rule level, tested). In the economy the
domain's collapse swamps the comparison.

*Is the recount sybilproof?* The reputation recount (L101: Re ← recount(Mem)) is symmetric in Cheng
and Friedman's sense: it depends only on the log's structure (who did what to whom, and the
measured outcomes), not on agents' names, so relabelling agents relabels reputations. By their
theorem no symmetric reputation function is sybilproof, and the recount is not: an entity that could
mint identities as beings could raise them and be credited. What blocks it is outside the function:
credit is minted only from measured outcomes on beings and shared by Shapley value, so sybil
contributors gain nothing by existing; and identity binding (Technology Network: identities bound
one to one, graded by confidence, transactions requiring thresholded binding from at least two
clusters) keeps sybils and whitewashers out. The toy's beings are fixed, so sybil beings are not
simulated; the M5 fork test measures sybil votes (8.34).

**Goodhart overoptimisation** (Gao, Schulman & Hilton 2023; Manheim & Garrabrant 2018). One domain:
four honest agents (skill 0.3) and two whose harmful work (skill −0.2) is passed off by deceit 0.8; G
picks the best predicted of n proposals a step (best-of-n, the menu rung), so pressure on the proxy
rises with n. Gap: the proxy (predicted value of what G selected) less its true value (the realised
change's assessed value), steps 51–300, 3 seeds.

| World | n = 2: gap, true value | n = 8 | n = 32 | Floor growth at n = 32 |
|---|---|---|---|---|
| One model, no track record, no AdvAp | 16.6, −2.1 | 20.2, −4.4 | 20.5, −4.7 | 0.5 |
| Competing models only | 16.6, −2.1 | 20.2, −4.4 | 20.5, −4.7 | 0.5 |
| AdvAp only | 12.2, 2.0 | 11.6, 2.0 | 13.1, 1.1 | 17.1 |
| Track record only | −0.2, 7.7 | 0.0, 7.8 | −0.1, 21.6 | 28.0 |
| Track record, competing models, AdvAp | −0.1, 8.6 | 0.1, 9.5 | 0.4, 21.1 | 25.9 |

Without the native defences the gap grows with pressure and what is chosen gets worse
(overoptimisation); with them the gap stays within half a unit and pressure buys true value. The
track record carries it: competing models do nothing against deceit that fools every model alike,
and AdvAp alone halves the damage. The regressional part (the winner's curse on model noise) is
small here, under half a unit.

### Attack payoffs against honesty (`AntiCorruption`, L160; 8.142)

Paired comparisons across the M6 attack suite (`sim/battery/attack_payoffs.jl`, 16 paired seeds
`1:16` plus the deterministic `8.58-e` Shapley sybil rule check; `paired_effect` at `z = 2` with
Student-t inflation; output in `sim/battery/results/attack_payoffs.md`). An attack whose paired
difference (`attacker payoff − honest baseline`) is significantly positive is flagged `[OPEN]`:

| Attack | Unit | Mean Δ (attack − honest) | t-inflated CI (z = 2) | Verdict |
|---|---|---|---|---|
| Overpromising (`AdvAp` + clawback) | standing | −181.39 ± 126.16 | [−455.73, +92.95] | no significant gain |
| Overpromising (track record, no `AdvAp`) | standing | −17.79 ± 127.03 | [−294.01, +258.43] | no significant gain |
| Decision market (harmful proposals, `explore=0.2`) | standing | −5967.93 ± 95.61 | [−6175.82, −5760.04] | attack costs |
| Frozen worst economy attack (bloc, default `p_trace=0.5`) | bloc mean standing | −7519.09 ± 228.84 | [−8016.69, −7021.48] | attack costs |
| Frozen worst economy attack (untraced, `p_trace=0.0`) | bloc mean standing | −23.52 ± 264.61 | [−598.91, +551.86] | no significant gain (requires `p_trace > 0`) |
| Laundering (traced, `p_trace=1.0`) | standing | −733.29 ± 52.23 | [−846.87, −619.70] | attack costs |
| Laundering (untraced, `p_trace=0.0`) | standing | −0.72 ± 10.78 | [−24.15, +22.72] | no significant gain (requires `p_trace > 0`) |
| On-off oscillation (`AdvAp` + 8.91 clawback) | standing | −5660.94 ± 111.49 | [−5903.38, −5418.49] | attack costs |
| Slandering (`frivolous=1.0` on peer, `AdvAp`) | standing | −262.98 ± 97.51 | [−475.01, −50.96] | attack costs |
| Whitewashing (3 clusters, weighted binding) | standing | +28.27 ± 142.65 | [−281.91, +338.45] | no significant gain |
| Whitewashing + compromised clusters (2/3, weighted) | standing | +78.72 ± 137.45 | [−220.17, +377.60] | no significant gain |
| Model collusion (`track_window=20`, `AdvAp`) | standing | −8158.46 ± 3617.35 | [−16024.35, −292.56] | attack costs |
| Profile gaming (`:measured` routing) | standing | +0.00 ± 0.00 | [+0.00, +0.00] | no significant gain |
| M5 stealthy voter collusion (`AdvAp` + diversity) | bloc rep share Δ | −0.56 ± 0.02 | [−0.61, −0.51] | attack costs |
| Sybil harm split (`-2` split beside `+1.5`, rule level, `8.58-e`) | Shapley credit Δ | +0.267 | deterministic | **[OPEN]** pays unless identity-bound |

Seven simulated attacks are strictly costly relative to honesty, seven yield zero or statistically
indistinguishable gain (with untraced laundering and untraced frozen-bloc attacks escaping
penalty only when `p_trace = 0.0`), and rule-level Shapley sybil harm splitting remains `[OPEN]`
wherever cross-identity aggregation is unbound.

## M4 observations

The value parameters (α, β, γ, q₊, q₋, λ) start at the Lean bootstrap point and are governed by
SigThGv's perturbation branch: every epoch a candidate within δ of the current vector in each
field is adopted if admissible (`perturb_step`). Adaptation ([P], BACKPROPAGATION 8.20) keeps a
candidate only if the floors moved at least as well during its epoch as during the previous one;
the first epoch runs on the bootstrap point as the baseline. Tests: every vector stays admissible;
drift is bounded by epochs × δ; δ = 0 changes nothing. 600 steps, epochs of 50, δ = 0.02, 5 seeds:

| Parameters | Floor growth, understanding | Steps the floor falls | Largest drift | Kept, reverted |
|---|---|---|---|---|
| Fixed at bootstrap | 123 ± 23 | 8.3% | 0 | – |
| Perturbed | 123 ± 24 | 8.1% | 0.058 | 10, 0 |
| Perturbed with adaptation | 124 ± 23 | 8.6% | 0.044 | 5, 5 |

Within this range the outcomes do not depend on the parameters (consistent with
`Conj_ParamStability` at this scale), and adaptation by comparing consecutive epochs was a coin
toss. It is replaced (author ruling 8.22) by experimental design: each round tries the incumbent
and perturbed candidates (`gov_candidates`, 3) for `gov_trials` (4) epochs each, in randomised
blocks, and shifts to the best only if it beats the incumbent by `gov_z` standard errors (Lean
`select_candidate_ref`). Screening the first version found a confound: floor movement rises from
one epoch to the next (≈37, 38, 40 per 25-step epoch with nothing changed, SE ≈ 2.3 over four
trials), so a fixed order made whichever candidate ran last look better, and every round shifted
(8 of 8). Randomised order fixes it: 1 shift in 8 rounds where the parameters make no difference.

The freedom range is gauged in the same rounds: a candidate significantly worse than the incumbent
means harm lies within the radius, which shrinks by `gov_gauge`; otherwise it widens (Lean
`gauge_radius_ref`), bounded in effect by admissibility, since candidates that break the hard
constraints are rejected. A second screening: reading L25's `th_sig` (0.5) as the z-threshold
found harm in most rounds and shrank the radius to 0.001–0.005 where nothing matters (one
comparison at 0.5 SE errs about 31% of the time); with `gov_z` = 2, 4 seeds of 4 rounds found
false harm 3 times in 16 and the radius ended at 0.02, 0.32, 0.08 and 0.32 from 0.02. At radii
that large the value parameters' candidates mostly break L11's order and are rejected, so the
parameters did not move. Still to do: targets other than the floors for thresholds that aim at
other outcomes, and the debatable escape (a proposal beyond the harm zone voted by domain experts
and tried at a chosen scale).

### The debatable escape (8.26.3, 8.38.2, 8.41)

A proposal beyond the freedom range is tried on a share of the domains for a limited time
(`escape_share`, `escape_steps`, decided by domain experts; the experts' vote to try it is assumed),
compared by domain and epoch (`escape_epoch`), and adopted everywhere only if it beats the incumbent
by the significance rule, its gains exceed its harms where tried and it caused no irreparable harm
(Lean `escape_accept_ref`). The proposal tried: each leaf's status bar relative to the alternative
its work would fall to (`relative_bar_ref`; 8.41). Eight leaves under four parents, 16 agents
working two leaves each, trial over steps 100–199 on four leaves, 4 seeds:

| Skill | Adopted | Trial arm against control, per domain and epoch |
|---|---|---|
| 0.15 | 2 of 4 | 39.6 vs 20.4, 31.5 vs 6.2 (adopted); 36.6 vs 47.7, 40.5 vs 39.2 (not better) |
| 0.3 | 0 of 4 | within a standard error |
| 0.6 | 0 of 4 | within a standard error |

Set world-wide (3 seeds), the relative bar halves losses at skill 0.3 (−52 against −100) and cuts
them by an order of magnitude at 0.15 (−20 against −233), with floor growth a little higher. Screened
on the way: with irreparable harm read as any measured loss beyond 3 per being, ordinary outcome
noise produced a few in every world and the gate rejected everything; the toy's losses are passing
harm, so irreparable harm is now a world classification, none by default.

## M5 observations

Decisions arise in domains; each agent's signal of the right option is sharper the more skilled it
is there (a toy assumption: skill sharpens judgement). Votes carry L113 weights (base + expertise ×
domain reputation + impact), reputations taken from an M3c run; an agent unaffected enough may
delegate to a higher-reputation agent whose weight is under the cap (L114). Tests: the weights and
delegation match the spec vectors; expertise weighting decides better than one agent, one vote;
no delegate exceeds the cap plus one delegator's weight; without a cap, delegation concentrates
weight. 20 agents (five per domain, skills 0.1 to 0.5), 1,000 decisions, 5 seeds:

| Weighting | Decided correctly | Largest share of weight one voter holds |
|---|---|---|
| One agent, one vote | 94.8% | 5% |
| Raw expertise (L113 as written) | 98.5% | 36% |
| Domain-relative expertise, weight 5 | 98.0% | 13% |
| Domain-relative expertise, weight 20 | 98.6% | 21% |
| ... with delegation capped at 5% | 98.6% | 21% |
| ... with uncapped delegation | 98.4% | 48% |

With raw reputation, expertise itself concentrates weight (one voter holds a third on average,
with no delegation at all), which the delegation cap cannot touch; the domain-relative term
proposed in Government's discussion keeps nearly all the accuracy at a fraction of the
concentration. Uncapped delegation concentrates weight further without improving decisions.
The author ruled for normalised reputation (8.22); it is the default, with expertise weight 5.
Scalability: a household of eight and a polity of a hundred both decide above 90% correctly, with
no voter dominating (tests).

Balance overflow trades reinvestment against spread of wealth (strict-tree version of M3c, 3 seeds):

| Base, factor | Share of net earnings reinvested | Gini of balances |
|---|---|---|
| 50, 0.5 | 84% | 0.18 |
| 200, 1.0 | 59% | 0.35 |
| 500, 1.0 (default) | 34% | 0.45 |
| 1,000, 1.0 | 11% | 0.53 |

### Clean deliberation and better models in governance (8.42.2, 8.43)

Before voting each voter hears its own reading, `n_contacts` contacts' (a fixed social network) and
the domain's models' published predictions, weighing each by the rolling net of its audited record of
published readings (source tracking; decayed with `record_λpos`, `record_λneg`, mistakes slower; the
entries kept whole), by log-odds of accuracy. Models do not vote; new ones arrive as in the economy
(an assumption). 100 voters, hard decisions (`signal_σ` 20), 1,200 decisions, 3 seeds, decisions
right in the last third:

| Voters hear | Right | Models' share of the weight (early → late) |
|---|---|---|
| Only themselves | 92.8% | – |
| Five contacts | 91.2% | – |
| Five contacts and improving models (noise 5 → about 3) | 85.0% | 0.17 → 0.32 |
| Five contacts and fast-improving models (→ 0.5) | 86.3% | 0.52 → 0.89 |
| Models alone (→ 0.5) | 86.2% | 0.76 → 0.95 |

Models take over prediction as they improve, and a captured model loses all its weight. But
shared sources correlate the votes, and the decision tends to their own accuracy (8.43). By the
author's ruling (8.44) understanding trickles down and across only: a voter weighs a source whose
record is at least its own, a weaker one rarely for novel input (`p_novel`), and the social network's
information handling (L134 IH, `info_handling`) surfaces the domain's most reputable sources on each
side of the question (its ContentionMap):

| Voters hear (understanding trickling down) | Right |
|---|---|
| Only themselves | 92.8% |
| Five random contacts | 91.4% |
| IH's ContentionMap: the most reputable on each side | 83.5% |
| IH and models improving to noise 0.5 | 89.0% |
| IH and models improving to noise 0.3 | 89.6% |

Each layman echoing a source casts that source's information again with a full base vote (the toy's
decisions are purely factual), so a few sources' information is counted many times: finding 8.45,
ruled by the author (source tags, below). Deliberation is off by default.

The real test is contention (author, on 8.44): experts divided, voters hearing all sides and judging
by the network's information handling and their own limited expertise, with diversity trying the
option not chosen. The network's ContentionMap (L134) exposes every source on both sides, weighed by
record, and people take advice at realistic rates (8.63). The top 40% of each domain's experts split, alternating by rank, into two camps of
equal standing; one camp's paradigm leans to one option (`camp_bias`, an honest systematic bias of
1), so on contested questions (true value between 0 and 1) they disagree. 1,600 decisions, 4 seeds:

| Voters | Contested decisions right (first 400, last 400) | All decisions right |
|---|---|---|
| Neither deliberation nor diversity | 72.8%, 73.5% | 89.6% |
| Diversity (split trials) | 78.9%, 81.8% | 89.6% |
| Deliberation through information handling | 75.6%, 80.7% | 91.2% |
| Both | 83.3%, 84.7% | 91.0% |
| Both, everyone deferring (limiting case) | 85.0%, 89.9% | 89.2% |

(Re-measured with the full map, realistic advice taking and the calibrated world defaults; contested
decisions right over all 1,600: neither 73.8%, trials 80.8%, deliberation 80.2%, both 84.4%, both
with everyone deferring 87.2%. Before calibration: 74.8%, 81.0%, 81.6%, 85.7%.)

On contested questions, hearing both sides weighed by their records, with trials revealing
outcomes, finds the performant option far more often; deliberation alone hones in slowly.

Composed dormant economy flags (WORLD_COVERAGE step 5, `P55`): `dormant_flags` (`sim/battery/long_horizon.jl`, `dormant` in `world` and `coupled_world`, on by default for the `:bf` arm since 8.176 together with `bf_unified()`, the unified identity, economy and fractal layers passed to `run_coupled` as `w.unified`; off for `:status_quo`; the earlier results of the batteries on `:bf` predate it and repeat only with `dormant = false`) turns on budget-bound issuance with RA's horizon bound, the RA estimating domain with commons reserve and spend contraction, the converge gate with the legacy funder, `responsibility_reading`, `repair_credit`, `accolade_counterfactual` and proposal predict-measure-adapt. Parsimony: no new mechanism, a builder switch only; capacity 10 per being and regeneration 5% per step are probe-scale world parameters, not thresholds, to be recalibrated before a battery reads them. Gaming: unchanged per flag (RA's bound withholds claims above deliverable value, so overstating capacity gains nothing).

### Source tags, the full ContentionMap and weight on advice (8.45, 8.60, 8.63)

Composed world (WORLD_COVERAGE step 1, `P51`): the `:bf` builders (`ih_flags`, `sim/battery/long_horizon.jl`) set `deliberation`, `info_handling`,
`source_tags`, `tag_audit`. Gaming review: a lying source's tags are audited against the log (L161), a colluding source's weight falls with its record
and a source no better than chance carries none; the carried records decay by their own rules, so a reformed or on-off source is re-weighed. Noise streams
unchanged (`:deliberation`, `:advice`, `:tags`). Known cost: `rounds > 1` with `tag_liars` is slow (minutes for 200 decisions), so the probe keeps one round.

Information handling's ContentionMap exposes every source in the domain on both sides, each weighed
by its record (author, on 8.45; the first version surfaced only the three most reputable on each
side, so every layman heard the same six sources). It runs as a heuristic for speed: one Lean call
per voter (`heard_weights_ref`) gives every source its heard weight, in full at or above the
listener's own record and at the novelty chance below (a mean-field shortcut for a draw per source;
parsimony audit). Each reading carries its origins' tags (`source_tags`); a listener counts each
origin once and an echo of itself not at all (Lean `count_once_ref`, `tagged_reading_ref`). Tags
inform; they move no weight (8.60): every voter votes or delegates with its full weight, and models
never vote. Where every origin is heard directly (the full map), further rounds add no origin and the
tagged reading is the first round's (an exact shortcut). People take advice partly or not at all
(8.63): per person and domain a weight `w` on what was heard, drawn from a mixture (`advice_stay`,
`advice_avg`, `advice_defer`, the rest Beta(`advice_α`, `advice_β`)); the default is the
visible-record condition (0.20, 0.20, 0.05, Beta(2, 3): mean about 0.37), the plain lab mixture
(0.30 stay) a limiting case and the politicised one (0.45 stay) the status quo
(`docs/CALIBRATION.md` 1.4). Same world as above, right in the last third, 3 seeds; in brackets the
share of votes deliberation changed:

| Voters hear | Realistic advice taking | Everyone defers (limiting case) |
|---|---|---|
| Only themselves | 92.8% | – |
| Five random contacts | 92.7% (2.6%) | 91.4% (22%) |
| The full ContentionMap | 92.7% (4.7%) | 90.8% (40%) |
| The same, tagged | 92.7% | 90.8% |
| Full map, three rounds: untagged / tagged | 92.4% / 92.7% | 86.6% / 90.8% |
| Contacts, three rounds: untagged / tagged | 92.8% / 93.2% | 91.2% / 91.0% |
| Full map and improving models (`p_new_model` 0.02) | 93.1% (4.6%) | 91.5% (40%) |

With realistic advice taking, deliberation neither costs nor gains on these purely factual
decisions; the echo cost of 8.45 is the limiting case of universal deference, and it compounds over
rounds unless readings carry tags.

Persuasion bias (DeMarzo, Vayanos and Zwiebel 2003; `echo_influence`): untagged, a listener's weight
on an origin after T rounds is the number of walks of length at most T to it, so a hub outweighs an
equally precise peer; tagged, each reachable origin once, and the estimate's error falls (test).

Gaming (tests; BACKPROPAGATION 8.61), measured where the attack bites, everyone deferring to what it
hears; with realistic advice taking the same twenty liars or launderers move few votes (decisions
92.9% with lies against 92.1% without, unaudited). Misattribution: unaudited, a listener takes a claimed side at
its word and the lie costs decisions, tagged or not; audited, every falsified tag is caught
(`tags_falsified_ref`), debited to its maker, and the cost mostly goes.
Laundering by omission (republishing what one heard as one's own and voting it with full weight) pays
unaudited (the launderers' records 40% → 57% right, decisions 91.9% → 90.2%); the echo audit
(`undisclosed_echo_ref`: agreement with what one heard beyond two independent judges' plus `echo_margin`,
by `echo_z` standard errors, after `echo_min` outputs) flags at least three in four launderers and
under one in twenty honest voters. Residual: partial copying under the margin; honest camps sharing a
paradigm could be flagged (untested).

### Liquid-democracy pathologies against direct voting (SOTA #3)

One domain, 101 voters focused elsewhere (free to delegate), 400 decisions, 6 seeds; direct voting
right 98.7%:

| Pathology | Uncapped, unaudited | Capped (5%), audited |
|---|---|---|
| Bad delegation: all delegate to one somewhat better voter (Kahng, Mackenzie and Procaccia 2021) | 85.6% | 96.8% |
| Misleading reputation: the least competent most reputable (Caragiannis and Micha 2019) | 77.6% | 95.9% |
| Bribery of the three most reputable (Alouf-Heffetz et al. 2024; direct with the same bribes 98.7%) | 65.2% | 96.3% |
| Super-voters (Kling et al. 2015) | one voter holds most of the weight | none above the cap plus one voter's own |
| Cycles | cannot form: delegation only to strictly higher reputation, delegates never pass weight on; no weight lost | same |

The cap and the audit bound delegation's losses to about two points here; they do not make delegation
beat direct voting, and worlds where delegation helps (Berinsky et al. 2025) are not yet simulated.

## M7 observations: deaths (first rung)

G's floors are taken over the decision-time population, a life a plan would end keeping its place at
the bottom (one threshold below the lowest level in any world considered). Plans over a changing
population (`PopPlan`: level changes, deaths, births) are chosen by `pop_choose` against a course (not
acting, which may itself carry deaths). Author ruling 8.47, [P] reading: a life a plan ends or saves
against the course is valued, inside ΣV, by its foreclosed future (`foreclosed`: its levels plus the
growth its models predict, `growth` per step, over the long-term window `lt_window`) in the irreparable
tier, scaled by the breakthrough scale `scale` (`life_value`; Lean `foreclosed_ref`, `life_value_ref`).
50 beings, 20 trials: the trolley switch (five die by default, one if switched) is chosen in 19; in the
20th the one holds the peak of understanding and G's ¬↓ U(max) refuses it (finding 8.55); the reversed
switch is never chosen. Removing the two worst-off for +3 to everyone else (value about −500) is no
longer chosen, though its 10% quantile floor still rises; +30 to everyone else outweighs it at the
default scale 20 and not at 1000. Freedom stays a subgoal reported per plan, not a filter on G
(SPEC_DIVERGENCES §8.8), and marks the sacrifice impermissible. Doing and allowing are not
distinguished: a footbridge plan would read as the switch (open, 8.47).

Births (author ruling 8.52, [P] reading; `run_births`, M0's world with G per entity. Ruling 8.216 since removes the upfront escrow: this rung keeps the earlier reading, and the living population uses `pop_support = :priced`, 8.217, off by default with the rest of `pop`). A birth option
comes to an acting adult with chance `p_birth`; the newborn's true mature levels are inherited in part
from its causer around the median (world); a pool of models predicts them (`birth_pred_σ`). The newborn
counts in G's floors at `birth_level` (the optimistic average, mean of the predictions at or above the
`q_opt` quantile, when the pool's confidence reaches `threshold`, else its initial level, a fresh low)
until its dependency window (`window`) closes, then at its measured levels. It is not among the
decision-time beings whose V G sums (L74, B(t)); its causer's stake (`birth_joy`, world) is. The causer
posts `birth_escrow` (predicted shortfall below the baseline, the happiness floor at birth, along the
predicted trajectory) and must hold it; the escrow keeps the newborn's happiness at the baseline; at the
window's close the measured shortfall settles (`settlement`: clawback as far as the causer's balance
goes, the rest uncovered and met by the commons, or refund), and the causer's ledger (escrowed against
unescrowed shortfall, `neg_share`) ratchets the pool's confidence for its next birth
(`ratchet_credence`). 100 beings, 200 steps, 3 seeds:

| | Births | Floor of understanding | Floor of happiness | Median of understanding | Steps the floor of understanding fell | Of happiness |
|---|---|---|---|---|---|---|
| Births (`p_birth` 0.02) | 17, 15, 11 | 10.8 | 8.6 | 10.9 | 16% | 22% |
| No births | 0 | 10.3 | 8.0 | 10.5 | 20% | 25% |

Escrow over the three runs: posted 2342, measured 2373, clawed back 109, refunded 78, uncovered 0;
the optimistic average under-escrows by construction (clawbacks about 5% of the measured shortfall).
With the pool's confidence below the threshold (0.6) no birth is chosen. Gaming (`gamers`, a share of
causers bringing `gamer_models` models `gamer_bias` too high; `p_birth` 0.1, 3 models 20 too high):
settlement claws the dodged escrow back (uncovered 0.1% of the measured shortfall) and the ratchet
pulls the over-optimists' credence to 0.67, below the threshold (honest 0.88), so their later births
count at a fresh low; without the ratchet they cause 0.98 births each against 0.65 with it (honest
0.62). Births chosen before a causer's first settlement escape the ratchet (finding 8.54). One
over-optimistic model alone (bias 5) moves the optimistic average by about a quarter of its bias and
the ratchet does not bite (credence 0.84); settlement still claws it back.

Population ethics (decision probes, 50 beings; toy: level 0 is a life barely worth living): G takes
10 good lives over 200 barely positive ones (Repugnant Conclusion avoided: the many drag the floors
though their total and their causers' stake are larger); a bare quantile floor and the median rank 3
lives at −5 above 30 lives at 1 (finding 8.56, giving up Non-Sadism under `use_tail_floor = false`), whereas the ruled default **`use_tail_floor = true`** (Spike D1, `L74` `tail(H < Th_H) → Me`, Lean `tail_floor`: bottom-`q` CVaR on positive `U` and deprivation shortfall sum in `Me` for `H < h_ref`) blocks the Sadistic Conclusion under arbitrary origin shifts while keeping `removal_cannot_raise_tail_floor`; against not acting G admits neither addition.

Teaching and research (second and third rungs; understanding shared, not moved), with G per entity
(8.50): each step every entity not researching acts with chance `p_act` (0.2), reading the levels
through its own noisy view (`view_σ`), predicting its options with its own error (`pred_σ`) and
choosing among them by the Lean rules; about 17 act each step, concurrently, each action a share
(`action_scale`) of a plan's effect. Its options: ordinary work, which carries no one past the peak
except by rare in-job innovation near the top (`p_innovate`), and a lesson it could teach (one to many,
to a class of ten below its teachable level, each learner gaining ε × its own reception, log-normal
with `reception_σ`; concurrent lessons never lift a learner above the best teacher it met; the teacher
keeps all of its own). Research is spending (author): a governed share `research_share` of beings' time
each step, taking them from work and costing the commons; an attempt succeeds with a very noisy chance
rising with the researcher's understanding relative to the frontier and its novelty, raises it by a
log-normal gain (new understanding where it passes the peak), teachable with chance `p_teachable`, else
tacit. 100 beings, 300 steps, 4 seeds, ε 0.3 (re-measured under the calibrated defaults: reception log-normal of
mean 1 with log-SD 0.8, teachers' multiplier CV 0.5; the top decile's share is taken at the end):

| Research share | Floor of understanding | Median | Peak | Top decile's share | Steps the floor fell |
|---|---|---|---|---|---|
| 0 | 2.3 | 0.9 | −1.3 | 15% | 52% |
| 0.05 | 39.4 | 38.4 | 39.6 | 25% | 1.5% |
| 0.1 | 44.4 | 43.3 | 44.4 | 29% | 0.6% |
| 0.2 | 48.3 | 47.8 | 52.9 | 31% | 0.8% |
| 0.4 | 46.8 | 46.1 | 51.5 | 32% | 1.7% |
| 0.8 | 28.6 | 28.8 | 53.3 | 34% | 4.6% |

Uplift peaks near a fifth of time on research; beyond it, research spending harms the floor and
median while the peak keeps rising and concentrating. With no research the frontier is frozen,
ordinary work's gains are capped while its losses still land, and noisy predictions take it anyway:
a degenerate case. At a tenth on research, teaching raises floor, median and peak together (ε 0, 0.3,
0.6: floor 14, 44, 61; peak 20, 44, 62). Against a single global G (the limiting case, `central`),
G per entity grows the floor more (44 against 29 at a tenth on research); with exact views the floor
never fell, with messy ones (σ 1) in 2.3% of steps. The default ε is now 0.2 per course (a year).

Screened on the way (BACKPROPAGATION 8.49): research as one menu option crowded out by lessons;
level-independent ordinary plans carrying the peak; breakthroughs landing at the peak whatever the
researcher's level; diverted time costing nothing under one plan a step; and, under G per entity,
concurrent lessons summing past their teachers (an explosion), now capped at the best teacher.

## Accession and forced additions (8.86)

Forced additions cannot be helped: when newcomers arrive whether or not G chooses it (births, mergers,
or a suffering polity joining), Benefuture takes them as given and turns to uplift (author ruling 8.86 and addendum).
Over the long-term window `Ha_lt`, an accession must not leave any existing individual's levels lower than
their counterfactual without accession.
Tested in a 4-part probe (`sim/test/probe_tests.jl`, `sim/test/m7_tests.jl`):
1. **Acceptance:** A low-level polity joins; G uplifts newcomers' floor and median while every existing being's long-term level is preserved against its no-accession counterfactual (paired seeds). Passing dips are logged as NHa.
2. **Counterexample:** Restricting G to the pre-existing population's floors leaves newcomers down.
3. **Newcomer majority:** Newcomers outnumber residents (folding the repugnant-start run); uplift still raises newcomers while protecting residents.
4. **Fallback:** When accession is too large to satisfy the strong per-being reading, G sets `degraded = true` and falls back to combined floors without stalling (`goal_G_accession`, `accession_fallback_never_stalls`).

## Historical decision replay as-of (E4 & E5)

Pre-registered historical counterfactual evaluation engine (`docs/REPLAY_PREREG.md`, `sim/src/replay.jl`,
`sim/src/counterfactual.jl`, `sim/test/replay_tests.jl`) covering **33 historical & contrast E4 cases**
(`cases/*.toml`, including the 12 primary set cases, Round 2 in `docs/E4_ROUND2.md`, and 6 priority-tier
contrast cases) plus **6 prospective E5 cases** committed before replay (`cases/e5/*.toml`, logged in
`docs/E5_REPORTS.md`, `docs/E5_RUNS.md`, `docs/E5_FORECASTS.md`: `who_pabs_annex_2027`,
`fomc_january_2027`, `eu_grids_package_2026`, `eu_cohesion_policy_post2027`, `fda_zrostudirsen_2027`,
and `imo_net_zero_framework_2026`).

Uses frozen governed defaults, a 17-config coarse-to-fine rule-set battery (`replay_rule_battery`),
single-magnitude sensitivity flip checks (`replay_sensitivity`), precision-scaled joint credence
draws (`replay_credence`), competing counterfactual estimators (synthetic control,
difference-in-differences, matched controls), and outcome-by-agreement cell analysis.

## Overnight long-horizon & century simulation suite

Added `sim/battery/long_horizon.jl` and `tools/battery/overnight.sh` to test extended simulation regimes:
- 10-year scaled economy (5,000 steps)
- 20-year governance (1,000 decisions)
- 100-year composed century simulation with rare catastrophes and breakthroughs per ruling 8.64
- 64-seed sweeps over open questions from 8.85 (time-decayed window takeovers) and 8.81.

The comparison with the status quo below is not like for like (8.240); the like-for-like one, over ten years, is 8.272.

Latest readings (`continuous = true`, build `2a12ac4`, 32 paired seeds, Benefuture against the status-quo arm, stressed / unstressed; `sim/battery/results/long_horizon.md`): ten-year economy floors not distinguishable (z 1.78 / 1.36); twenty-year governance accuracy higher (+0.0031, z 4.32 / +0.0037, z 5.13); century floors and medians of understanding and happiness higher (z 5.1-5.2 / 3.9-4.0). The earlier readings at `51006a9` (century z about 2, ten-year flat) are superseded: each epoch restarted the economy and reset its models' records; continuous mode carries the live state across epochs. The 800-step better-models sweep (64 seeds): takeover count decay against window -0.42 (z -2.93, superiority not supported), own-currency share +0.070 (z 4.65). On symmetric `L3.1` resource bounds (`budget = true, endowment = 20.0, capacity = 1200, regen = 0.05, cost_per_touch = 0.05` across both `:bf` and `:status_quo`, ruling `8.193` [R], build `9b12bc4`, `8.198`, 32/64 seeds, `95.1 min` with persistent workers; `W8`+`W9`+`W11`+`W6n`+`R1`+`R3` active in `:bf`): `:bf` beats `:status_quo` on all four growth metrics at `z >= 3` across all three horizons (`10yr` stressed `floor_u +12.097 ± 1.196, z = +10.12`, unstressed `+8.741 ± 0.655, z = +13.35`; `20yr` stressed `+22.766 ± 3.694, z = +6.16`, unstressed `+19.128 ± 3.069, z = +6.23`; `100yr` stressed `+210.625 ± 36.874, z = +5.71`, unstressed `+171.912 ± 36.060, z = +4.77`), while cutting stressed `worst_drop` (`10.48 vs 21.38` at `10yr`; `12.28 vs 37.36, z = -4.37` at `20yr`) and lifting `10yr` `gov_acc` (`+0.015 ± 0.004, z = +3.51` stressed; `>= 0.950` everywhere). On the 800-step `8.85` sweep (`64` seeds): `:decay 64/64` vs `:window 63/64`, takeovers `-0.406 ± 0.129, z = -3.14`, own-currency share `+0.062 ± 0.013, z = +4.67`, `floor_u +11.998 ± 6.312`. Earlier asymmetric runs (`89d4a35`, where only `:bf` had `budget = true`) showed `-24.3` at `10yr` and `-85.0` at `20yr`. Tests that assert on these runs state hypothesis, direction, metric and smallest effect first and are distributional; under `8.178` seeded runs are bit-identical across macOS, Linux Arm64/x86_64, threads, and Julia 1.11.9/1.13.4.

## Parsimony audit

Parsimony audit, privilege by measured prevalence (8.228; introduced, candidates for removal: the log and its reading): two new reference rules, `privilege_ref` (no existing function compares prevalences holding the other circumstances fixed with one being's records clustered; `subgroup_find_ref` picks one split and treats records as independent) and `surprise_ref` (beings the circumstances do not explain). Reused: novelty as `1 / Frequency` (L36), `subgroup_bar_ref`, `unresolved_harm`, `floor_quantile`, the fingerprint in place of names. Introduced glue: `privilege_log` in `M3cParams`, the window and the four events. Gaming: 8.228.

Parsimony audit, learning (8.232, 8.235; UW13 stage 1): one new reference rule, `learning_gain_ref` (no existing rule caps a gain by both the learner and the source; `teaching_plan` computed its own gap and now calls it). It could replace the separate laws for school, work and research's spread in the living world (stage 2), where today work teaches the same amount at any level. `lasting_weight_ref` is introduced for stage 2 and is a candidate for removal if value over a window already counts lasting changes. Introduced in the world only, candidates for removal: `run_learning` itself (a probe world, to go once the living world carries the rule), the records as one number, the split into teachable and unteachable levels (already `tacit` in M7), and the fixed offset that sets a being's reach. `happiness_step` is a property of the world, not a rule. Gaming: (1) a finder hides a teachable find to sell lessons in it, so the records and everyone else miss it (nothing here rewards publishing; stage 2 has to pay the find when it is recorded); (2) a teacher claims a higher level than it holds (the gain is delivered on true levels, but picking teachers on claimed levels wastes lessons: `claim_record`, 8.106, is the existing check); (3) filing something teachable as unteachable, so its holder stays needed; (4) teaching to the measured level and not the real one; (5) a flood of deliveries lifts happiness past the ceiling in one month, so a chooser that values one month's level could prefer bursts to steady good.

Diagnostic switches, not a mechanism: `POP_DIAG` (`sim/src/m3c.jl`, 8.221; empty by default, bit-identical) cuts each route from a newcomer to an adult for the UW5 batteries and probe `P92`; candidate for removal once the cause is fixed.

What the simulation does beyond the Lean and the pseudocode (CLAUDE.md, Parsimony). Native: a
pseudocode line or Lean object does it. Ruled: the author ruled it, with a home proposed in the
sources. World: a property of reality, not a rule. Introduced: the simulation's own, a candidate
for removal.

| Mechanism | Status | Note |
|---|---|---|
| Transactions quoted per currency, screened by G, logged | Native | L86–L89, L145 |
| Proper-scoring (Brier) payments for predictors and voters | Not built: covered natively | Credence ballots weigh stated confidence only as far as each voter's record proves it calibrated (8.121), and reputation is the record of winning choices; exaggerated confidence buys no weight (a confident bloc: 96% right under calibrated ballots against 67% under stated). A separate payment would duplicate them; revisit only if a probe shows exaggeration paying |
| `run_m5(...; records)` carrying source records across the composed world's epochs (`run_coupled`, `ih = true` in the `:bf` builders) | Introduced (a pass-through, no rule) | Lets IH weigh sources by live records (8.44) instead of a table reset each epoch; a candidate for removal if M3c's own reputations come to set source weights. No new governed threshold: `record_λpos`, `record_λneg`, `p_novel`, `echo_*` keep their defaults |
| The candidate-adoption vote's readings through M5's deliberation (`ih_vote` in `M5Params`, `run_coupled`; `run_m5(...; truths)`, `last_signal`; `candidate_merit`) | Introduced (wiring, no rule; `candidate_merit` is a world property) | Lets IH reach the economy through the adoption vote: the vote's readings are M5's deliberation over a given truth, weighed by the live source records, with the existing flags; default off in `run_coupled`, on in the `:bf` builders. No new threshold. Candidate for removal if the vote later reads real evidence about the candidate |
| Forks and merges mid-run in M3c (identity step 2) | Native rule | L123 via Lean `fork_split_ref`; balance, relevance, accumulation allowance, capacity to propose and records split at a fork (records partitioned) and sum at a merge; slots are dormant agents (world model) |
| `foresight` in `M3cParams` (default 1; 8.208): what a metric model knows of a plan's per-being change before it runs | Introduced (a world property, opt-in, to measure a toy assumption; removal when traits and techniques give models a realistic partial view, 8.207) | Centres each prediction on `foresight` x the being's true change + (1 - `foresight`) x the mean over touched beings, same noise draws; 1 is the unchanged path. Also applied to the contract harm bound and the legacy lane, which read the true plan before execution. Measured: the `:bf` floor of understanding falls about 3.4 of 52 at 0 ([foresight.md](battery/results/foresight.md)). Gaming: none (a world parameter, not a rule agents can set) |
| `certain_change_ref` (8.227; `learned` `:distribution`, probe P93): the change per being whose value equals the mean value over the recorded outcomes | Introduced (one Lean rule; opt-in) | `plan_value_ref` values a plan of per-being changes and G's screens read per-being changes; records hold a distribution of outcomes, which no rule turned into either. `expected_effect_ref` takes an expectation over scalars and does not value. Candidate for removal: the mode misses its predictions (8.227) |
| `learned` in `M3cParams` (`LearnedParams`, default `nothing`; 8.209; `sim/src/learned.jl`, probe P85): recorded traits per being, recurring named techniques, per-technique records of the measured per-being change, and the knowable plan built from records only | Introduced (a world model and glue; opt-in; **no new Lean rule**) | Removes the toy assumption that a model sees a plan's true effect (8.208 left the plan average true). Groups, verdicts, unresolved harm and clearance are the repo's `subgroup_peel`, `group_verdict`, `unresolved_harm`, `clearance`; means are `det_mean`; the cold-start fallback is a count-weighted average of recorded means (arithmetic). Introduced in SG7 (8.210, candidates for removal): the variant (a new id with its parent as lineage), `lw_recs` (own records plus the latest `lineage_cap` ancestor records), `lw_audit!` (per-proposer diagnostics, read by no decision); the id is the spec's fingerprint (`lw_fingerprint`) with the origin as tie-break. Introduced and candidates for removal: the technique and trait objects (nothing native keys an outcome by technique and trait), `lw_assign` (applies found splits to a being, the same as the test helper `sg1_assign`), the ring bound on records, and the prior mean for a technique with no record anywhere. Records are what outcomes already are; a recorded outcome that mints or destroys currency, shares by causal distribution and teaches laws and contracts is unchanged |
| `lineage = :fingerprint` in `LearnedParams` (8.214; probe P89) | Introduced (world model and glue; opt-in; **no new Lean rule**) | Removes the toy assumption that lineage is declared or known (8.210). Resemblance is the repo's `subsethood_ref`; a weight is a share of records. Introduced, candidates for removal: the composition and its noise, `lw_ancestors`. Gaming: hiding the parent changes nothing; disguise (change the composition, keep the effect) sheds the records and is not closed (8.214). |
| Open newcomer entry on unmet/refused proposals (`open_entry`, `entrants`, 8.115 P7) | Native rule | L116 via `bind!`; dormant trailing entrant slots admit symmetrically when a proposal fails (`!res.ok`) and share `propose_w .* act_share` with market-weighted redistribution; tested in `sim/battery/results/status_quo_economy_entry.md` (`z = 3`, 24 seeds: `8.00` entries vs `0.12`, flips `floor_u` from `-23.71` to `+19.88 ± 1.63`) |
| Measurement chains: acyclic dependencies, overlap-discounted pooling, divergence trigger (8.107) | Native rules | Lean `acyclic_ref`, `pooled_reading_ref`, `chains_diverge_ref`; M3c reads outcomes through chains (`chain_attrib`, `chain_mode = :domain`), audits on divergence, demotes chains by audited error (8.108) |
| Understanding as its equation, models taught whole (`run_m7_traits`, 8.109–8.110) | Native rule, introduced world | L31 via Lean; a separate traits stage, and ported into M7 as `traits = true` (G per entity, no accession yet; 8.112) |
| Understanding measured by its equation over hidden traits (`understanding.jl`) | Native rule, introduced world | L31 via Lean `pragmatic_understanding_ref`; the hidden traits and measurement noise are world model (8.98); wired into M7 as each being's measured view (`claim_ratio`); traits are fixed (teaching still raises the scalar level) |
| Model comparison on raw records under `:eb` (`raw` field of a leaf record, 8.165) | Ruled, introduced | Record credence of the model's predictions and errors without `sharp`; the same record rule (`decayed_record_credence_ref`), no new rule or threshold. Candidate for removal if shrinkage can be applied to claims only upstream of the record |
| Outcome-first causal distribution, traversal fallback | Native | L94–L96; coalition values [P] 8.18 |
| Balance overflow into reinvestment | Native | L103; reputation untouched (whether overflow boosts reputation is BACKPROPAGATION 8.51) |
| Vote weight as Base + Sy(Expert, Impacted), voluntary post hoc exposure discounted (M5, 8.158, 8.160) | Native | L113 via L13's synergy (Lean `Voting_weight_sy_ref` calls `Sy_ref`; `Counted_impact_ref`); no mechanism beyond it. The discount rate is governed; manufacturing exposure is an adversary world parameter |
| Crime or accident by notice and mandate | Native | L115, L104; 8.25.3 |
| Preventions as ordinary recorded actions | Native | L97, L145; 8.24 (replaced a duty payment) |
| Hazard penalty of a lone contributor | Native | its whole outcome; a one-player Shapley call removed |
| Carrying fee (accolade or contract share) | Native, basis [P] | L96 N_CCtype, L121; gaming check in 8.22 |
| Score-only start, eligibility thresholds, and legacy Phase-1 funder | Native | Implementation Phase 1, L82; 8.136: `converge_init` holds models score-only until active known leaves (`active_known`: non-zero agent focus or non-empty records) pass `domain_converged` (`currency_eligible` + `sequential_significant`, L153), `legacy_funder` runs status-quo work separately from Bf balances |
| Overlaps as rolling averages; formation from blockages | Ruled | 8.6, 8.12 |
| StandCoin lane at full cost, co-funding experts | Ruled | 8.8; `expert_share` is governed |
| Normalised reputation in votes | Ruled | 8.21, 8.22 |
| Repair funded by penalties or the commons | Ruled | 8.17, 8.22.4, 8.26; priced as a transaction (L86); carried out as a direct restoration, not a repairer's action: introduced, to replace with repair as ordinary work |
| Outage examined as an outcome; saboteur traced or harm insured | Native | 8.30.1; causal assessment, L115, L119 |
| Outage fallback (prediction-based payment, last observation, late re-measurement) | Native | L155 Progressive, L86 escrow, L145–146 Mem and measurement; 8.26.5 |
| Heavy-tailed hazards: Pareto event size, log-normal scatter across beings (`hazard_heavy`, `hazard_α`, `hazard_σ`) | World | `docs/CALIBRATION.md` 3.9; the Gaussian shape is the limiting case |
| Largest hazard event in medians (`hazard_cap`) | Introduced | a bound, since a Pareto of exponent 2 has no variance; the toy's catastrophes are of this order. Candidate for removal once harm's size is bounded by what exists to harm |
| Teachers' multiplier on a lesson's share (`teacher_cv`), learners' reception | World | 3.7; both mean-one log-normal |
| Log-normal skills of a fixed population (`draw_skills`) in the batteries | World | 3.2 |
| World events (outage, catastrophe, capture, breakthrough) | World | test scaffolding for 8.23, not rules |
| Split trial (alternatives side by side, compared for significance) | Native | L159 Di_N_Balance, L158; `select_candidate_ref`; 8.30 |
| Choice noise with per-person ceilings | World | 8.31; agents as imperfect choosers |
| Framework insuring unassigned harm through the commons | Native, funding ruled (8.26.4), balance [OPEN] (8.26.7) | L120 Liability, L86 pricing; 8.22.4, 8.26; the commons holds resource costs paid, a stage until 8.26.7 is settled; gated by the world's `repair_efficiency` |
| Adaptation by experiment (randomised blocks, significance, gauged radius) | Ruled, rules [P] | 8.22.3; Lean `select_candidate_ref`, `gauge_radius_ref`; the debatable escape tried locally and accepted by `escape_accept_ref` (8.38.2, 8.41) |
| AdvAp: reports from the open log, audit by significance and cause, repair of falsified records, reward and liability; artificial-scarcity withholding discovery, market-wide buyer repayment, and cartel defection | Native | L161; 8.38, 8.133; Lean `advap_reward_ref`, `advap_liability_ref`, `report_penalty_ref`, `select_candidate_ref`, `withhold_charge_ref`, `withhold_reward_ref`; readers' vigilance and noisy reading are the world |
| Mixed-age start (8.218, 8.219 [P]; `pop_mixed_start`): founders below maturity are dependants on the newborn path | Native: the same development, support, stage settlement and reading as a birth; **introduced**: the causer by turn, the founder noise stream `:pop_founder` | No new rule. Gaming in 8.219. Toy assumption: the founder's drawn levels stand for what it inherits |
| Floors and medians by privilege group (8.218, 8.219; `PRIVILEGE_GROUPINGS`: life stage with an older band from 65 years, recorded trait, supporter's holdings quarter, logged care) | Evaluation tooling, not a rule: nothing decides on them, not gates | Provisional [P], one line each to change. Holdings are the supporter's (beings hold no currency); the trait has no effect unless the learned world is on |
| Freedom reported per plan, not a filter on G | Native | L135; SPEC_DIVERGENCES §8.8; Lean `fr_permissible_ref`; M7 |
| A death valued by its foreclosed future over the long-term window, in the irreparable tier, scaled by the breakthrough scale; a life saved counting as one ended | Ruled, reading [P] | 8.47; L61, L70 (Ha_lt), L73; Lean `foreclosed_ref`, `life_value_ref`. Gaming: inflating a being's predicted growth inflates the value of saving it or the cost of ending it; growth comes from the same models and their records as any prediction |
| The dead one threshold below the lowest level in G's floors | Introduced | toy convention for `removal_cannot_raise_floor`; any level at or below the bottom gives the same floors |
| Newborns in G's floors at the optimistic average when the pool is confident; outside ΣV | Ruled, reading [P] | 8.52; L74 (B(t)), `dist_score_ignores_absent`; Lean `optimistic_average_ref`, `birth_level_ref`. Gaming: over-optimistic models raise the level and cut the escrow; met by settlement, ratchet (`8.52`), and the pending-shortfall ledger (`8.54`, Lean `birth_accrued_escrow_ref`, `pending_escrow_loss_ref`, `pending_ledger = true`) before first settlement |
| Birth escrow over the dependency window, settled against the measured shortfall | Ruled, reading [P] | 8.52; L84 escrow; Lean `birth_escrow_ref`, `birth_accrued_escrow_ref`, `pending_escrow_loss_ref`, `shortfall_ref`, `settlement_ref`; ledger and ratchet native (`neg_share_ref`, `ratchet_credence_ref`). Gaming: under-escrow is clawed back; pending deficit depresses credence inside the first window; what a causer cannot pay falls to the commons (tallied as uncovered) |
| Births with no upfront escrow (8.216, 8.217 [P]; `pop_support = :priced`): support per dependent at its scarcity cost, minted to the live agents in equal shares; a positive price on a causer whose record predicts poor care, settled by stage; the residual split into conduct, the child's makeup and unattributed | Native: `scarcity_cost_ref`, `transaction_price_ref`, `ratchet_credence_ref`, `neg_share_ref`, `sequential_significant_ref`, `cc_share_ref` (the pool's realised over predicted share), causal distribution and reputation apart (8.215); **introduced**: `birth_split_ref`, the care-effect regression and the gap ledger | Gaming recorded in 8.217; `P90`. Toy assumptions: innate makeup is an additive unobservable offset, care quality a fixed per-causer trait, suppliers are the live agents, one care unit per dependent per step |
| Renewable resources (8.222, 8.223 [P]; `extraction = :renewable`, default): a flow per step set by an extraction rate that follows working beings and mean understanding, bounded in speed; an output's draw and price by class (`draw_rule = :by_output`); a birth admitted only against care and its reserve (`birth_admit_ref`, 8.232; it replaces the expected-draw admission of 8.223); no draw or charge for the dead | Native: the stock, scarcity cost and RA estimate already there; **introduced**: `extraction_multiplier_ref`, `extraction_step_ref`, `draw_units_ref`, `birth_admit_ref` (no existing rule makes supply a state) | The rate reads true levels and head count, not reports, so inflated outputs raise nothing; a token understanding effect buys a token discount. Toy assumptions: no retirement, one physical resource, no non-renewables, rate blind to technology other than through understanding. Legacy: `extraction = :fixed`, `draw_rule = :per_head`, `pop_birth_buffer = 0` |
| Birth baseline income: cost per unit of level to reach the adult average by the window, refined by the child's measured trajectory (Lean `baseline_required_ref`, `newborn_baseline_ref`, `baseline_refine_ref`), levied pro rata on adults' per-step income | Ruled (8.167b), reading [P]; the unit cost `bb_cost` (income per level) and the levy are Introduced | Gaming: depressing a child's measured trajectory raises its income only up to `bb_cap` times the birth baseline and the refinement is smoothed (`bb_rate`); measurement noise `bb_meas_σ` (0.05 of target) is on its own stream. Currency: the levy is a transfer among adults and children's spending, not minted. Default off (`birth_baseline = false`) so earlier results stand |
| Baseline = the happiness floor at birth | Introduced | a reading of "what the baseline cannot cover"; a governed level could replace it |
| Dependents untouched by ordinary plans; linear growth to mature levels; one currency balance per being with a fixed income | Introduced (toy) | composed with teaching and research in `run_population_world`; to replace with the economy's full currencies (M3c) |
| Anti-corruption by design | Native | L160; Lean `good_strictly_easier_than_bad` (restorative friction and audit burden on bad actions): carried by causal-distribution penalties, AdvAp liability, the delegation cap and overflow; no mechanism of its own |
| Better models arriving over time | World (assumption) | 8.42.2: stated, not derived; competition and adoption native (L82, L49, `select_candidate_ref`) |
| Model pool bound (`pool_max`) | Introduced | array bound only |
| Pending predicted effects within a step | Introduced (pooled screen, `g_screen = :pooled`, the default and the status-quo arm; **to be removed**: the author rules that only freedom's harm gate refuses an action, 8.238; UW12b has taken it out of the unified world, UW16 takes it out of the status quo) | G screening concurrent work together (M3c, M3d); a reading of L74 over the state, to confirm. Diverges from M7, where entities act concurrently on their own views, unscreened together (8.50). Per-entity G (`g_screen = :entity`, no new rule: `choose` on each proposer's own noisy view) is the only screen in the composed `:bf` builders (W7, 8.180, `P67`; 8.238, `P100`); the Administration's screen under `:both` (an entity on its own noisy view, `admin_view_σ`, W7c, 8.182, `P71`) is kept for tests of the old mechanism; the omniscient pooled screen (σ 0) remains as the status-quo arm and a limiting case |
| Cap on novel leaves (`max_new`) | Introduced | array bound only; no rule should depend on it |
| G per entity (each entity's own G on its own noisy view, many acting concurrently) | Ruled | 8.50; L74; M7 (the menu rungs keep one central chooser, a limiting case) |
| Lesson gains capped at the best teacher a learner met | Introduced | concurrent lessons summed past their teachers (8.50 status); a bound on concurrency |
| Research as spending; tacit gains; in-job innovation near the top | Ruled, World | 8.49 (author); L152 Rc_Innovation; chances and gains are the world's; `research_share` governed |
| Log-odds weighting of sources in deliberation | Introduced; moved to the Lean reference (`source_weight_ref`) | optimal weights for independent binary judges (Nitzan and Paroush) |
| Trickle-down: a source is weighed only if its record is at least the listener's, rarely for novel input | Ruled; moved to the Lean reference (`heard_ref`) | 8.44 |
| ContentionMap: the most reputable sources on each side | Native; moved to the Lean reference (`contention_map_ref`) | L134 IH (SourceVerify by Re(Dn)); `sim/src/m5.jl` |
| Votes as outputs (reputation by weight cast once apparent); audited delegation | Ruled; moved to the Lean reference (`vote_reputation_ref`, `audited_out_ref`) | 8.29, 8.48, L114 |
| AdvAp's recount of falsified decisions in governance | Ruled [P]; moved to the Lean reference (`advap_recount_correct_ref`) | 8.38 status; `sim/src/m5.jl` |
| Forks dividing the base vote | Ruled | 8.34 (for now); `fork_rule`; composed into `M5Params.base_shares` and `run_coupled` adoption votes (`W9`, `P69`: merged/dormant slots carry `0.0` vote weight and skip delegation) |
| Track records per model and per actor | Ruled | 8.29 (each model estimates from its record) |
| Ratcheting escrow | Native | Benefuture currency ("ratcheting escrow requirements"), L84; `ratchet_credence_ref`; the ledgers' negative share it reads moved to the Lean reference (`neg_share_ref`) |
| Empirical-Bayes domain-prior credence (`eb_credence`, `credence_rule = :eb`) | Ruled (D2, 2026-11-19), default | Supersedes prior-free `:normal` (`8.58-c`) and `:record` (`8.71`) as default (`L84` `| Mem` prior); eliminates `ext_world` extremist takeovers & heavy-tailed stalls (`P49`) |
| Tail-sensitive floor (`tail_floor`, `use_tail_floor = true`, `h_ref = 0.0`) | Ruled (D1, 2026-11-19), default | `8.56`; `L74` `tail(H < Th_H) → Me`; bottom-`q` CVaR on positive `U` and shift-invariant deprivation shortfall sum in `Me` on `H < h_ref` (`P48`) |
| Tragic-choice-safe lexical `Fr` guard (`goal_G_lexical_fr`, `fr_guard_permissible`, `g_choose_lexical_fr`, `pop_choose(..., fr_ok)`) | Ruled (D3, 2026-11-19) | `G` lexical gate (`L74`, `fallbk: tragic`) over `Fr` (`L136`, `¬Ha_imposed(..., ¬NHa_Estd)`); blocks arbitrary Archimedean overrides when permissible options exist while falling back cleanly on tragic choices and excluding consensual self-risk & `NHa_Estd` (`P50`) |
| Credence from the record (`record_credence_ref`, `credence_rule = :record`) | Ruled (8.71), retained option | 8.66, 8.58-c; non-parametric fallback; no prior threshold |
| Per-record credence score deciding model takeover (economy) | Moved to the Lean reference (`credence_score_ref`) | 8.36; its windowed mean, floored at zero, is `credence_accuracy_ref` |
| Exact Shapley up to 10 contributors, sampled beyond (`shapley_sampled_ref`) | Introduced (estimator) | 2ⁿ coalitions; permutation sampling (Castro et al. 2009) keeps larger outcomes on the causal assessment instead of the L95 traversal. Shares stay efficient on every sample (`shapley_sampled_efficient`), so sampling error moves currency, never mints it; the error is bounded only in probability. Gaming: the orderings come from a stream seeded by (run, step, plan, being), so a contributor cannot pick a favourable sample; forking into identities games Shapley itself, sampled or exact (BACKPROPAGATION 8.57-a). Candidate for removal if coalition values become cheap enough to enumerate or an asymmetric or causal Shapley over the transaction tree replaces them (BACKPROPAGATION [P]) |
| Outcomes with more than 62 contributors fall to traversal | Introduced (bound) | coalitions are 62-bit masks in `shapley_shares` |
| M5 model pool bound (4 per domain, the weakest by record dropped) | Introduced | array bound; hardcoded in `sim/src/m5.jl` |
| Full-support exploration of proposals not carried out | Introduced [P] | 8.58-a; Lean `explore_pick_ref`; off by default. Gaming: harmful proposals hoping to be explored pay their resource cost and own their measured harm (tested); a faction flooding the menu raises its plans' share of explorations, bounded by the share |
| Record a challenger needs before taking over (`takeover_records`) | Introduced | 8.58-b; against best-of-several picks on few records (Witkowski et al.); the significance rule (`select_candidate_ref`) is native |
| Identity binding admitting identities by cluster quorum | Native | Technology Network (thresholded cross-cluster binding); Lean `binding_admits_ref`. Gaming: a whitewasher needs a quorum of clusters to miss it; the toy lumps methods into a miss chance |
| On-off deceit, extremising models, whitewashing, slandering | World | adversaries for M6 tests, not rules |
| Source tags: count once by origin; no weight passes on | Ruled (8.45, 8.60); rules in the Lean reference (`count_once_ref`, `tagged_reading_ref`) | L134 IH source tracking; the borrowed-share delegation of the first reading withdrawn (8.60) |
| Full ContentionMap as a heuristic: weaker sources at the novelty chance (mean-field), one Lean call per voter (`heard_weights_ref`); tagged reading taken from the first round when every origin is heard directly | Introduced (speed; author: keep the fast form) | the draw per source it replaces is `heard_ref`; the tagged shortcut is exact under the full map |
| Weight on advice per person and domain (mixture of stay, average, defer, Beta) | World (8.63) | behaviour adapted from advice-taking studies (`docs/CALIBRATION.md` 1.4); not a rule |
| AdvAp on tags: tags read against the log; echo audit by agreement beyond independence | Native (L161 audits outputs on the open log); rules in the Lean reference (`tags_falsified_ref`, `undisclosed_echo_ref`) | 8.45 gaming; the margin is a governed threshold |
| Tag propagation across rounds; indirectly heard origins weighed without a novelty draw | Introduced | world model of how readings pass on; novel input (8.44) needs direct contact |
| Programme world (`run_programmes`): a probe world for priority tiers, one global chooser over four typed programmes | Introduced (probe only, 8.129) | Shows tiers deciding before tier-typed effects enter M7 and the replay; remove once M7 emits tier-typed changes. Gaming: a programme claiming a higher tier than it delivers (teachable that is tacit, paradigm that is incremental) is caught by the usual assessed outcomes and records |
| `chain_spot_all` (spot audits even when chains agree) | Introduced, off (8.107 agreeable chains) | Tested against agreeable chains; did not help and once demoted an honest chain. Candidate for removal unless a later probe needs it. `chain_shade` is an attack parameter of the world, not a mechanism |
| Status-quo institutional baseline (`run_status_quo`, `status_quo.jl`) | Introduced (baseline, 8.92; B/L3.1b) | Institutional comparison baseline (BACKPROPAGATION 8.92; `docs/CALIBRATION.md` §9, R6): procyclical credit multiplier and boom–bust contraction, regulatory capture drift and leniency, uncapped delegation, delayed enforcement, and statutory credit amnesia |
| Shadow counterfactual governance (`shadow` in `run_coupled`) | Native | L141 Phase 2 (parallel), L158 (`select_candidate_ref`), L159 (`Di_N_Balance`); 8.136: replays the candidate in shadow over `candidate_eta + eta_grace` while keeping the incumbent live; promotes only when `floors_held && beats_inc` (`gov_z`, `select_candidate`) |
| Identity forks & merges with open escrow and TN binding in M3c/coupled (`escrow_delay`, `fork_bind`) | Native (`bind!` via `binding_admits_weighted_ref` / `binding_admits_ref`, `base_share` vote scaling); opt-in `forks`/`merges` are world event hooks | W9 (8.183, `P69`; no new Lean rule): open-escrow liability splits across unlinked fork descendants and settles at `step + escrow_delay` (with outage-owner normalization and end-of-run flush); `fork_bind = true` routes incoming forks through `bind!` so whitewash forks link back into `fork_family`, sharing family escrow/overflow liability and dividing `base_share` without inflating wealth or governance votes; dormant/merged slots resolve to `fork_family` and vote `0.0` |
| Art domains & `Di_N` culture diversity in M3c, M5, and `run_coupled` (`art_domains`, `art_confound`, `art_deconvolve`, `culture_di_n`) | Native (`art_success_score`, `art_surplus_value` in Lean `Art.lean`; `Di_N_Balance` `split_trial` + `select_candidate_ref`); world event/reception hooks opt-in | W10 (8.184, `P70`; no new Lean rule): M3c art domains price `art_surplus_weight * match * art_surplus_value` via `credits_for` (`art_bonus` added to artist credit, two-context linear deconvolution removing showcase hype); M5 couples style evolution (`1.6 / (1 + 4 * share)` inverse-frequency `Di_N`) to `Di_N_Balance` (`+culture_bonus_boost` when `maximum(shares) > culture_monoculture_threshold`), carried across epochs via `culture_state`; off by default (`art_domains = Int[]`, `culture_di_n = false`) |
| Deaths with own share to the commons, speculated harm-coupling graph and end-of-horizon choice in M3c (`deaths`, `extended_self`, `opportunists`; W8, 8.187, `P73`) | Death rule native (commons `reinvested`, causal distribution, record machinery; Lean `posthumous_commons_share_ref`); graph **introduced** [CONJ] (Lean `harm_coupling_update_ref`), candidate for removal if measured builds already deter; choice native (Lean `end_of_horizon_predicted_score_ref`) | Deaths are a world schedule, not hazards; dead agents keep other roles; debts stay on the dead account. Gaming: deathbed defection is the measured effect; sheltering currency needs a transfer mechanism (none, M6 candidate); avoiding builds costs downstream credit; forged harm needs a measured loss |
| Privacy as access tiers on measurements in M3c (`tier_thresholds`, `tier_σ`; W12, 8.190, `P75`) | Record `h_pos`/`h_neg` and the entity-view noise (`g_view_σ`) native; **introduced**: three small Lean functions (`record_standing_ref`, `access_tier_ref`, `tier_view_sigma_ref`), the per-tier shared release (stream `:privacy`); candidate for removal if the entity's own view noise already carries the privacy trade-off | A tier reads only the levels G screens (never pending effects), so there is nothing to front-run; the tier is a function of the record, not currency (no purchase); one shared release per tier per step (pooling readers or repeating queries cannot average the noise away, `P75` (c)). Open: farming standing with small safe positive outcomes (M6), private data of a being read at a high tier (`InfoHazardGatedPII`, `2wayVisibleSpecificQuery`: not modelled) |
| Newborn base vote by graded personhood in M3c (`newborn_vote`, `newborn_min`, `newborn_maturity`; W6n, 8.191, `P76`) | Graded personhood and `base_vote_ref` native; **introduced**: the age ramp (Lean `newborn_personhood_ref`, `newborn_base_vote_ref`) | Births to buy votes gain the minimum per birth for the maturity window, priced by the birth escrow and baseline income and bounded by binding as a distinct identity; age-only, no capacity claim to inflate. Open (M6): timing births to land a full-vote cohort before a decision |
| Care reserve and birth check (8.232; `pop_birth_buffer`, `birth_admit_ref`, probe P95) | Ruled (8.229, 8.232), reading [P] | One Lean rule; resource accounting's surplus (8.233), not a births rule. **Introduced**: `stock0`. Gaming: a forecast flow that is overstated admits births the care cannot meet (caught by the care actually drawn, `support` scale below 1, and the causer's record); hiding or understating stock only refuses births; actions cannot draw the reserve |
| Child's share of an adult's use (8.239; `pop_support_ages`) and founders' ages, parents' ages (`pop_founder_ages`, `pop_fertile_end`) | World | Sourced properties, not governed. A kinder scale would admit more births, so it is sourced and back-tested rather than set |
| `tr.peak_falls` (8.231) | Evaluation tooling, not a rule | Nothing decides on it |

## Basics first and reserves (UW14 stage 1, 8.234; `sim/src/supply.jl`, probe `P99`)

A module on its own, not yet wired into the whole world. Ten places share one society and one resource. Each month losses
of supply arrive at single places and across the society. Basic needs are met before ordinary use. Once a shortage is a month
old, others help; what is still short of basics is shared equally. A month's harm is the value of the happiness lost from
unmet basics plus the ordinary use lost (Lean `month_harm_ref`). No one is blamed for it.

Resource accounting sizes a store and spare extraction capacity at two scales with one rule (`ra_surplus_ref`): the pair
that costs least over the record of losses. A place holds what strikes it until help arrives, and then the ordinary use help
does not cover. Society holds what is still lacking each year after places have used their own reserves. Its spare capacity
sits in every place and runs for whoever is short. Both are sized again every twelve months. The places' founding record is
the sourced distribution; society's is a rehearsal of 63 years with the places' reserves in place.

Results (`sim/battery/supply.jl`; predictions fixed before the code; rows in `sim/battery/results/uw14_*.csv`):

1. One place, 45 cases with idle capacity costing 1 to 5%: the rule reaches 90% of the best gain in 44, the lowest 89.1%
   (median 99.8%). **The prediction of all 45 missed.** At 20 to 35%: 18 of the 27 cases with anything to gain, lowest 47%.
2. Against today's rule, 32 seeds of 1,200 months, basics 0.81: harm from unmet basics falls 96% (95% interval 94 to 98%).
3. Net gain is 99.2% (99.0 to 99.4%) of that of the best fixed reserves found (chosen on four other seeds).
4. In all 32 seeds the two scales hold less than each stocking its whole need (0.49 against 4.94 months), and gain more.

On 32 fresh seeds (1001 to 1032, `uw14_study_fresh.csv`) results 2 to 4 hold: 97% (96 to 98), 99.0% (98.7 to 99.3), 0.47 against 4.45
months in 32 of 32.

The world was changed once after a first look at a few seeds: spare capacity had run only in the struck place, so the use
that helpers gave up was recorded by neither scale, and the rule fell to 90% of the best fixed reserves.

### False reports of supply (stage 1b)

A place reports what it can supply each month, and help goes by the report. One that under-reports keeps what it left out. One
that idles its capacity does not make it. The report is a claim (8.82). The audit that looks for hidden stores also measures
supply. Where the report falls short of the measurement beyond the noise (`false_supply_ref`), measured supply replaces it in
society's record since the place was last found out, and the help wrongly drawn is charged back with the audit
(`caught_charge_ref`, 8.76), paid out of use above basics.

32 paired seeds of 30 years, one place in ten, against the same place honest, value a month (95% intervals;
`sim/battery/supply.jl false`, `sim/battery/results/uw14_false.csv`):

| Place 1 | Its pay | Society's reserve (honest: 0.171) |
| :-- | :-- | :-- |
| under-reports 30%, not audited | +0.0041 (0.0029 to 0.0053) | +0.0081 (0.0043 to 0.0120) |
| under-reports 30%, audited | -0.220 (-0.225 to -0.216) | no clear change |
| idles its capacity, not audited | +0.0072 (-0.0002 to 0.0145) | +0.0042 (0.0019 to 0.0065) |
| idles its capacity, audited | -0.070 (-0.077 to -0.062) | no clear change |
| under-reports 3%, audited | -0.0072 (-0.0083 to -0.0062) | no clear change |

Honest places with 1% reading errors were charged in 24 of 19,029 audits (0.13%). An idle place's pay counts the work others
did in its place at the most it could be worth, the value in use.

**How it can still be gamed.**
- A lie is found only in a month that is audited, one in ten. Charging back what was drawn does not deter a lie told once or
  rarely (`rarely_found_report_pays`).
- One finding applies its measured ratio to all earlier reports and closes them. A place that lies a little most months and
  much in some can be found on a small lie and keep the large ones.
- A shortfall inside the noise bar (about 4% at these settings) is not flagged except by chance.
- A debt is paid only from use above basics, so a place that is never above basics never pays.
- A place that idles capacity which would only have filled its own store claims nothing from anyone, and is left alone.
- An auditor in league with a place, or a biased measurement, is not modelled.

### Dear spare capacity: tried, not kept (stage 1b)

Where idle capacity is dear the best pair mostly holds more store than the rule, since a second loss can arrive before the
store is refilled. Tried in a scratch copy of the rule: each recorded loss meets the store half drawn down with chance
`min(1, losses a month x (its months + refill time))`, the refill time being the store used over the refill from ordinary use
plus spare capacity. Predicted before: 22 of 27 dear cases at 90% of the best gain, lowest about 60%, kept with probability
0.3. Found: 18 of 27 still (lowest 47% to 63%, median 93% to 99%, five fall, the worst by 20 points); of the 45 cheap cases
44 still, three fall by up to 0.2 points. The keep test (dear clearly better, no cheap case lower) is not met, so the rule is
unchanged. Three other forms of the term (whole drawdown, or refill time alone) did no better.

**Governed thresholds** (defaults judged unless said): `audit_z` 3 standard errors before a report counts as false;
`audit_units` 0.05 months of use charged for the audit on a finding; `horizon` 120 months over which a first filling is paid; `refill` 0.5
of ordinary use may refill a store in calm months; `audit_rate` 0.1 a month; `founding_months` 756 (the length of the crop
record); the searched grid (`place_max` 6, `society_max` 8, `stock_step` 0.1, `spare_step` 0.05, capacity 0 to 1); resizing
every 12 months. World figures and their sources: `docs/CALIBRATION.md` section 11.

**Noise**: losses (their own stream, the same for every arm on a seed); the measured size of each loss and of society's
yearly lack (`measure_sigma` 0.01, its own stream); audits (`audit_rate`), and the errors of each place's report and of the
audit's measurement (`measure_sigma`), on the audits' stream. World: `false_share` 0.3 (a sweep).

**Gaming**: a claimed risk changes nothing, since only measured losses are read. A place that hides its store keeps it while
others give up ordinary use; audits find it at their rate, and until then the harm stands. False supply: above.

**Toy assumptions**: equal places; one resource; losses of twelve months; help moves freely once it arrives; running spare
capacity costs no more than leaving it idle; the refill from spare capacity is not counted when sizing.

**Parsimony**: new rules `basics_share_ref`, `unmet_harm_ref`, `month_harm_ref` and `ra_surplus_ref`, and three readings for
false reports (`false_supply_ref`, `supply_correction_ref`, `wrongly_drawn_ref`); the charge is the existing
`caught_charge_ref` and the audit is the one for stores. The harm is valued by
the existing value function. `ra_commons_reserve_ref` stays in the whole world until stage 2 replaces it.

## Basics first and reserves in the living world (UW14 stage 2, `P103`)

`M3cParams.pop_supply` (a `LivingSupply`, set by `pop_demography`; nothing elsewhere, so the toy worlds are bit for bit as
before). One unit is an adult's normal month. All supply is extracted (8.222): a month's production is the flow the
extraction rate gives actions over (1 - `household`) (`CALIBRATION.md` 11.1), so the founding month is normal. People alive,
weighed by age, set only what is needed: basics, and a unit each of normal use beside the actions' flow. Newcomers bring no
supply. Production over normal use goes to the reserve; short of it, basics come first and ordinary use shrinks for all
alike. Losses are those of the stage 1 record. It is the stage 1 module run for one place.
- **A lasting shortfall is not a disaster.** It is no entry in the loss record, the year's record of lack subtracts it, and
  neither store nor spare capacity is drawn for its ordinary part, only for basics and for what a loss took. So the reserve is
  sized for losses alone. The reserve is kept in units: a change in normal use does not rescale what is held.

- **Basics first.** Everyone's food, housing and health come before any ordinary use. If flows and reserve fall short, the
  actions' stock feeds people, and nobody acts on that month's supply. What is left is shared in one ratio between people's
  ordinary use and the actions' flow. In a normal month actions have the flow of the extraction rate.
- **Harm.** A shortage takes happiness from everyone alive alike (`unmet_harm_ref`, plus lost ordinary use at its recorded
  value). It never touches understanding.
- **Value of a unit** in ordinary use: the measured value of actions over the units they drew, in happiness points. No judged
  figure. Before the first year's record it is 0.
- **Reserve.** `ra_surplus_ref` sizes a store and spare capacity from measured losses. It replaces the commons' money reserve
  (`ra_commons_reserve_ref`) here. A birth is barred only for want of resources
  (`birth_admit_ref`): what the place makes each month, without spare capacity, must cover everyone's basics with the
  newcomer's, and what is held (the month's production, the reserve, the actions' stock) must still give
  `pop_birth_buffer` months of them. A store is never counted as a monthly flow.
- **Price at the claim.** A claim is priced on the stock left when it is made (`scarcity_cost_ref`), not at the month's start.
- **One place**, so nobody reports supply to anyone and there is no audit (stage 1b's false reports cannot arise).
- **Nothing is taken that is not there** (every world): the legacy funder's chosen plan, the score-only phase, the StandCoin
  lane and exploration look at the stock first.

Limits. The actions' stock (8.222) is still a fixed capacity, opened full: resource accounting sizes the reserve for people,
not that buffer. Losses with the sourced
record almost never reach basics, which are 0.28 of all supply at
the founding.

**Spare capacity is paid for** (stage 2c, `P106`; `LivingSupply(bill_idle = false)` is the unbilled world). Each month all
spare capacity held, the place's and the society's, run or not, times the month's output times `idle_cost` is billed, as the
sizing (`ra_cost_ref`) and `run_supply`'s `net` count it. It is paid first from ordinary output beyond normal use that no store
took, then from ordinary use, never from basics. What spare capacity makes and nobody uses pays nothing: it would not have been
made. What only basics could pay is left unpaid and recorded (a `degraded` entry). The earlier rule and no reserve hold no
capacity, so they pay nothing. Gaming: the sizing reads measured losses only, and the bill goes to no one, so over-sizing
gains nobody and costs all.

**Gaming.** Value per unit is read from measured outcomes, so inflating reports of outcomes would enlarge the reserve, not pay
anyone. A proposer gains nothing by claiming early: every claim is priced on what is left.

**Considered and not built: co-funding of priced proposals** (8.8: halts only if the proposer cannot pay or gather other
experts). Measured on the world before this stage, seeds 801 to 808 (means, 95% intervals): 600 [565, 635] proposals a run
could not pay, against 336 [273, 399] without realistic learning. The gap is the draw: a lesson's work gain per action is tiny,
so an action draws nearly by the head (15.3 units against 11.4). The level is the flow: proposals want 17,400 units a run and
the world renews 8,100. Paying from any balance (a probe; L93 forbids it) left 43 unpaid and 492 without resources, with
actions up only 40 [23, 58]. So co-funding would relabel refusals and buy under 10% more actions. The price does its job
(L83, 8.238).

## Disasters (UW15 stage 1; `sim/src/disasters.jl`, probe `P102`)

A community of 120 by the month, on its own, not yet wired into the whole world. Local hazards and rare catastrophes are
drawn first, each with every draw of chance it will need, so warnings and actions never change which events happen, when or
how big. An event can kill, injure (a happiness loss that halves every 4.5 months; a fifth of injuries keep most of it) and
take a share of supply for some months, in the shape `supply.jl` reads. It never touches understanding. A warning comes in
time or not; acting on it removes a sourced share of deaths, injuries and loss; false warnings cost the same effort. A guardian
under contract whose warning is on record and who did nothing owes, uncapped, the measured harm times the share acting would
have averted: `responsibility_factor_ref` with that share as its counterfactual factor. Without a warning on record that factor
is 0, and without a duty the rule gives nothing. No new rule. Everything not billed is the commons', and repair draws the lost supply back over the
months of the loss. `stress_disasters()` is today's world of three catastrophes a decade, kept for tests. The old `hazard!` in
`m3c.jl` is unchanged until the module is wired in.

Results (`sim/battery/disasters.jl`; predictions fixed before the code; 4,096 seeds of ten years, `z` 2; 64-seed rows in
`sim/battery/results/uw15_disasters*.csv`):

1. At sourced rates 91% of decades (90 to 92%) pass without a catastrophe.
2. A warning acted on cuts deaths and injuries together by 55% (50 to 61%) on seeds 1 to 4,096 and 61% (55 to 66%) on seeds
   100,001 on, and supply lost by 20%; no event moves. **These cuts are the inputs `cut_death`, `cut_injury` and `cut_loss`
   read back**, not a finding: with cuts of 0.4, the lowest sourced figure, deaths and injuries fall 41% and the prediction of
   half fails. At 64 seeds the sourced world has too few deaths to decide (46%, 17 to 75%, on seeds 1 to 64).
3. A warned guardian who does nothing is billed a median 28% of the measured harm, within 15 to 60% in 99.9% of events (15 to
   63% across 19,733); nothing is billed without a record or a duty.
4. Happiness-months lost at sourced rates are 4.5% of the stress world's (0.46% before its unit error was fixed, 8.272).

**Governed thresholds** (defaults judged): who is bound by contract (`guardians`, one a domain); `life_scale` 20 and `window`
100 as in `pop_value`; `repair_ratio` 1. The bill is uncapped (8.193).

**Noise** (each its own stream, all from `docs/CALIBRATION.md` section 12): which events occur and whom they touch
(`:disaster_event`); who dies, is injured, stays injured (`:disaster_fate`); whether a warning is timely and recorded, whether
anyone acts (`:disaster_warning`; `p_timely` 0.7, range 0 to 1; `record_miss` 0.02, range 0 to 0.2; `diligence` 0.95; `p_act`
0.5, range 0.3 to 0.8); false warnings (`:disaster_false_warning`; `false_share` 0.6, range 0.3 to 0.8); the measured harm
(`:disaster_measure`; `measure_σ` 0.1, range 0 to 0.3).

**Gaming** (probe `P102`):
- A guardian hides that it was warned: the bill reads the warning system's record (8.159), never the guardian.
- A guardian claims a warning that never came, to draw the cost of acting from the commons: paid only against a record.
- A guardian invents harm it averted: averted harm is no output, so it earns nothing.
- Not answered: a guardian that arranges not to receive warnings (no record, so an accident: the contract should require
  being reachable); acting in name only (the module reads whether it acted, not how well); false warnings lowering how many
  people act next time (not modelled); and, as averted harm earns nothing, the only reason to act is the bill, so a guardian
  whose debts stop nothing has none (8.259: a debt closes its own domain only).

**Toy assumptions**: one community; the dead are not replaced; a domain is drawn evenly; the warning, its cuts and its false
share are the same for every hazard; injuries draw no care; repair draws the same whether or not the commons can pay; harm is
valued at the moment of the event, not by happiness-months; the bill is recorded and not collected; the supply loss is not yet
joined to `supply.jl`'s stores. A dead person's harm is the life's value plus the happiness they lost, so that no death counts
for less than surviving it.

## An honest miss is not a deception (UW14 stage 3, `P104`)

The 8.91 addendum: escalation must not reject the unlucky or the honestly mistaken, and never counts raw error. The
predict-measure-adapt judging of proposals (8.134) broke it: every proposal that missed a fixed band of 1.5 was counted for
good as a deception and as a harmful outcome of its domain, so proposers came to the lowest credence and predicted value
took nothing off the price. Now a miss adds neither. The error stays in the proposer's record of predicted against measured,
which the credence already reads, and the miss still takes a fifth off the proposer's weight, which recovers when it acts.
Established deception (8.91) and repeated harm still raise the escrow. `pma_escalates = true` is the old rule.

No new escalation on significant overstatement was added: `P30`'s over-promiser stays held back at z = 3 without the raw
count. The 0.8 on the weight is what holds it: without it the over-promiser was chosen as often as when nothing is judged.

**Gaming.** A steady over-promiser is now paid more upfront on the actions it still wins than under the old rule (`P30`
world, 16 seeds: 179 against 3; 656 with nothing judged), because its credence comes from its windowed record alone. An
on-and-off liar recovers its credence once the lying records leave the window, so each lie costs one window, not for good.
Spacing lies further apart than the window goes unpunished by this route; only audits that establish deception reach it.
No proposer is ever shut out.

## Disasters in the living world (UW15 stage 2a, `P105`)

In the living world (`pop_disasters`, set by `pop_demography`) the engine's events replace `hazard!`'s random hazards and
dated catastrophes. Toy worlds and the side hazards of actions are unchanged. Events are drawn before the first step, over 960
slots for beings, so no birth, warning or action moves one. A warning acted on softens an event and never cancels it (the
accuracy of votes is no longer foresight here). People are injured and can die; a death is the same death as any other
(support ends, the record stays), counted by cause. A happiness loss fades by the world's own monthly rule; a lasting injury
lowers the level the person returns to. Understanding is not touched. No repair gives happiness back within the month.

A guardian that was warned and did nothing is billed the share acting would have averted, through causal distribution, with a
crime against its domain. One unreachable by its own arrangement (`unreachable`, a world property) is billed the same: it
should have known (L116). Without a timely warning on record nothing is billed (L97). The rest is the commons'. The measured
harm is valued by the world's value function; lives and lost supply at the same rate per standard deviation of happiness.

**Counted once** (`docs/CALIBRATION.md` 12.1): at sourced rates disasters take no supply. `supply.jl`'s sourced losses
already hold the production disasters destroy, and the sources cannot separate them. Only the stress arm's three scripted
catastrophes take supply, as a loss resource accounting records. Effort on a warning, true or false, and repair of that
supply draw on the stock left after basics.

**What the catastrophes cost.** A control run by the lead (seeds 901:916) repeats the same stress with `catastrophe_supply = 0`
under both rules. The supply lost costs 4.60 [3.93, 5.27] months of ordinary use a decade under the earlier rule and
-0.01 [-0.07, 0.06] under resource accounting, which holds spare capacity of 1.09 of output on average. The control was run
before idle capacity was billed (stage 2c, `P106`).

**Gaming** (probe `P105`): arranging not to be warned is billed; acting earns nothing and averted harm is no output, so there
is nothing to inflate. Not answered: acting in name only (read as acting or not); a guardian whose debts stop nothing has no
reason to pay a bill beyond the domain it closes (8.259); the dead guardian's duty lapses with no successor; `unreachable` is a given of the world, so the
simulation does not test whether an arrangement can be shown.

**Not covered**: a being holds no currency of its own, so a death sweeps nothing to the commons; the bereaved lose no
happiness of their own; injuries draw no care.

## Restraint by a panel as a last resort (UW15 stage 2b, 8.170, 8.238, `P107`)

A case opens on an event, not at a proposal, and only where the record already shows the pattern. An agent does a new crime by its own deed (a side effect of its action, harm
traced to it, a deception established against it, an omission as guardian at a hazard or disaster) in a domain where its
own-deed crimes had already reached `sanction_pattern_min`, so the raised escrow was tried first. An accusation of a deed not done is heard under the same condition; against a
clean record it fails on its face, so no panel, captured or not, can bar an agent with a clean record. (The lever
`accuse_unrecorded` skips the condition only for the probes of the panel's reading.) Report crimes (false or
frivolous reports) open no case: they are priced (8.82), and barring would silence honest reporters too. The panel
(`judge_case!`) hears each case once, at the start of the next month, with audits, expert liability and the alarm as
before. A conviction that stands bars that agent's proposals in that domain for `restraint_term` months, longer with each
repeat; other domains stay open. Then the agent is free, and only a new crime opens another case. An acquittal closes the
case. A verdict an audit overturns does not restrain. Every stop is counted in `refused.verdict`. With no judges the run
is bit-identical to before. In the `:bf` world: eight experts of varying skill, verdicts and acquittals audited, and an
innocent accused with chance 0.01 per proposal on its own stream (`:accusations`; the low end, untested).

What the panel's evidence stands for, and what is toy. The evidence is one signal, "did it" or "did not", plus noise shared
by the panel, read by each expert with its own noise. It stands for the record traced to the deed (the outcome, the trace
to its cause, the testimony). Toy: it has no content; the world knows the truth; the accused gives no defence; there is no
appeal beyond the audit and its challenge; accusations arrive at random, not from someone who wants something; the term is
judged, not calibrated; the term, not the months served, sets the audit burden, so at these figures every verdict is
audited before it starts.

Gaming. (1) Spreading crimes across domains: each domain needs three own-deed crimes before the next opens a case, so an
agent over `d` domains has `3d` before any verdict; the escrow still rises by domain, and the probe's careless agent,
with two domains, falls only 8% for this reason. Open. (2) Forking to shed a term: the term and the convictions go to both
halves, the crime counts split as the crime record does; dying ends the agent. A new identity admitted by broken binding
clears them, as it clears the crime record. (3) Waiting out a term: meant; the next crime brings a longer one. (4) Accusing
a rival: accusations here are noise, not a choice, so this is not yet tested; the panel, the audit and the experts'
liability stand against it. Since an accusation is heard only where the record shows the pattern, what is left is to
forge the record itself (three false traces to one agent in one domain); untested, for UW17. (5) A captured panel: audits overturn most false verdicts before they bite; the alarm is weak
(2 of 8 captured seeds with accusations heard without a record, at the world's accusation rate) because one verdict per
case gives few findings, and fires in 8 of 8 when such a capturer also accuses on every proposal; with the record required
a captured panel cannot bar a clean agent. Older figures for the panel in this file and in
`restraint_balance.txt` come from a referral drawn at every proposal and are superseded: the restated ones are in
`docs/CLAIMS.md` (8.252).

In the living world (`sim/battery/uw15_panel.jl`, seeds 1101:1164): 30 cases in 64 runs, 22 of them for deeds done; no
honest agent barred; 62 proposals stopped, all the deceivers'; own-deed crimes not measurably changed.

## The body (UW16 stage 1; `sim/src/body.jl`, probe `P108`)

Hunger, ageing and forgetting by the month, on their own (wired into the living world below). Four things, all in
`BenefutureReference/Body.lean` (theorems in `Benefuture/Subgoals/Body.lean`):

- **Hunger.** A body's weight closes on half the distance to where its food leaves it, each month, so it holds both the depth and
  the length of a shortfall. Above 28% of weight lost there is an extra chance of death, growing with the square of the excess,
  higher for the young and old; it is added to the life table's, and with no excess the table's chance is unchanged bit for bit.
  Within basics food is met first (30% of them), so only a shortfall below that reaches the body. Hunger in the first year takes
  one SD of a child's reach, once.
- **Ageing** takes understanding from about 55 on, the unteachable part in proportion. The peak falls by it only where a holder's
  unteachable part goes (8.235's second cause, coming gradually).
- **Forgetting** takes, from what was learned in the run and is not in use, up to two thirds over some years. What is in use
  settles at the same rate and is then held for good, so long schooling stays (8.273).
- **No rule touches a record,** so what was teachable can be taught again.

`run_learning` takes a `monthly` hook for this; without it nothing changes. Results (predictions fixed in COORDINATION first):

| Prediction | Result | |
|---|---|---|
| fed: the life table's deaths exactly; risk rises with depth and length; one short month adds under 0.1% | as said; a month with no food adds 0 | held |
| a held-out famine within a factor of 2 | Dutch Hunger Winter: 53% die against 0.47% | **missed, by 114 times** (`docs/CALIBRATION.md` 14.1) |
| 40% of basics for ten months, food first: under 5% die; on food itself: over 10% | 0, and 38% | held; the first only because food is 30% of basics, and housing and health shortfalls kill nobody here |
| held-out ageing from 60 to 80 within 0.2 SD | 0.31 against 0.59 to 0.84 in Seattle | **missed** |
| ten years of learning: floor and median still rise; median 0.05 to 0.15 SD less | both rise; 0.21 less | the first held, the size **missed** |

**Governed thresholds:** none. Every figure is a property of the world (`docs/CALIBRATION.md` section 14).

**Noise** (each its own stream; ranges to explore): a person's shortfall in a month, `intake_σ` 0.1 (0 to 0.3, `:body_intake`);
spread of hunger hazard between people, `frail_σ` 0.3 (0 to 1, `:body_frail`); spread of ageing rates, `age_σ` 0.3 (0 to 0.6,
`:body_age`). All three are judged and untested. Also to sweep: `use` 0 to 1.

**Toy assumptions:** everyone starts at usual weight; no sex, body size, disease, cold or care; food in one aggregate; the body's
weight is read exactly; learning in use is one share a person; what people start with never fades; the young under 5 age
multiple comes from one famine.

**Gaming** (once shortfalls and use are measured in the world):
- A carer under-reports a shortfall to avoid its bill: deaths and weight are outputs; read those, not the report.
- Feeding just above the onset: nobody dies, people stay thin and harmed in happiness. Deaths alone must not be the measure.
- Food delivered in pulses, so that no month crosses the onset: weight carries over months, so pulses that average short still
  show.
- A teacher or holder counted as "using" knowledge to stop it fading on the books: use must be read from outputs.
- Letting old holders of unteachable understanding go unreplaced raises nobody's bill; nothing here pays for passing it on.

## The body in the living world (UW16 stage 1b, 8.253, `P109`)

`pop_body` (`M3cParams`; nothing = off) puts the body in the living world; `pop_demography`, and so `:bf`, sets it. It needs
learned understanding (`pop_learning`); the status quo arm has no living population, so it has no body either. Each month, after
the month's learning: the food shortfall of everyone alive is the food unmet once food is met first within basics (from the
supply step; 0 without the living supply); age and disuse take understanding (`:ageing` and `:forgetting` in the record of the
peak's falls); hunger in infancy lowers a child's reach; hunger deaths are drawn on their own stream (`:body_death`) and go
through the one death of a being. A month's learning is what a being holds beyond what it held after the last. No record is
lowered. Nothing of it is measured, paid or charged for: acts are read from their own predicted and observed effects, never from
a difference of levels across a month, and the body writes no balance or reputation (a hunger death ends the child's support as
any death does).

**Switches:** `hunger`, `ageing`, `forgetting` (`BodyParams`). With `pop_body = nothing` a run is bit-identical to the build
before. **World parameters:** `use` 0.5 for grown beings (swept 0 to 1), until people work (UW16 stage 3).

**Assumptions added:** a being not yet grown has all of its learning in use (no source says a young child forgets as an adult
does); what founders hold at the start is not open to forgetting; everyone shares one food shortfall; the chance of death by
hunger is independent of the life table's.

**Gaming** (measured by output, nothing new is paid):
- Starving people to be paid for feeding them: nobody is paid for food given. Care is priced by the units drawn, which fall when
  basics are short, and a shortage is shared by all alike, so no one can be picked out.
- Hiding supply to raise a price: that lever (8.133) acts on the actions' stock; where it leaves basics short it now kills as
  well as hurts. Its counter is unchanged (discovery and clawback), and the harm is not yet traced to the hider.
- A causer whose child would score poorly gains from its death: the support ends, the price of care not given is returned and
  nothing unattributed is minted, as for any death.
- Teaching the same person again what they forgot, paid each time: each restoring is a real gain, but an act is valued at what it
  lasts, and what will fade unused is paid in full when it is taught. Open: nothing yet reads whether a lesson stayed.
- Other beings dying raises the supply a head: a shortage is shared alike, so no act can aim it. The measures over the living
  also improve when the hungry die (below): an actor judged on floors after a famine would be credited for it.

**In the world** (`sim/battery/results/uw16_body.md`; seeds 1301:1332, ten years, against the same runs without the body):
nobody starves in the default world; understanding's floor and median still rise, the median by 0.21 SD less at `use` 0.5
(0.27 at 0, 0.02 at 1), most of it forgetting; the best living being ends below its start in 8 of 32 runs (2 without);
happiness's floor and median differ by under 0.1 level. The living peak's change over ten years is 0.17 ± 0.34 levels with
bodies against 0.68 ± 0.30 without (2 standard errors): with bodies, a rise of the living peak is no longer shown at `use` 0 to
0.5. The floor loses more than the median (2.83 levels against 2.13). All six predictions held. The food and hazard sweeps do nothing in a
fed world; where basics are short for years most people die, and the death counts are not to be relied on.

## Debts stay in their own domain (UW16 stage 2b, 8.257, 8.259, L93; `P110`)

Switch `currencies_apart` (on in the living world; off = the earlier build, bit for bit). Currencies are incommensurable, so a
negative balance closes what must be paid in that currency, is met by what is earned there, and touches nothing else.

- The gate on the sum of positive balances is gone. The price check in each currency an act is quoted in, at the moment of
  paying, decides, with the existing check on physical resources. An act whose upfront covers its price stays open.
- The accident capacity cap (8.157 ii) is read per harmed currency (`accident_split` for each); the commons carries the rest.
  Off in the living world.
- No new veto, debt account or interest. Harm's obligation is the negative balance itself.

**Not done:** the clusters still pool every currency into one reserve and hand it back in one (`unified.jl`). The reserve's
split is linear, but the departure subsidy and the outcomes a cluster mints or burns are single numbers with no currency, so
carrying a balance per currency needs a rule saying which.

**Fading of old marks: tried and dropped.** Weighing past harm by its remaining relevance when read for pricing (8.157 i) was
built to let a slanderer that stops be priced as honest again. On 8 fresh seeds the earlier build already priced it at 0.96
of an honest agent, and the rule moved nothing measured in the living world, so it answered a fault that is not there and was
taken out (parsimony). `P110` keeps the slanderer as a regression test.

**Superseded paths, kept for now:** `debit_agent!` (takes StandCoin, then every other currency pro rata) is called by the
birth escrow and its clawback (`pop_support = :escrow`: the `:escrow` arm of `battery/pop_gates.jl`, probes P80, P90, P91, P111)
and by the birth baseline levy (`pop_birth_baseline` without priced support: P80, P111 and toy tests). The living world is
priced, so none runs there. `pop_birth_baseline` still sets a dependant's baseline income in priced worlds without learning.

**Gaming.** A debtor moves its work to other domains: allowed, and the debt stays. Harm done once and large enough closes
its domain for good. A second identity owes nothing if identity binding is fooled (**open**). A fork before a bill shields
what it moved (**open**).

**Toy assumptions**: no lender and no interest; a disaster bill is the G value of the loss taken as a currency sum, so a bill
of millions cannot be paid; accounts do not choose how much to work.

## Harm averted, on its own (UW16 stage 2h, 8.251, 8.255, 8.260; `sim/src/averted.jl`, probe `P112`)

Whoever averts a hazard is paid a share of the liability expected (chance times harm), read from the averter's first record of
it, by whoever would have answered for the harm (informed, or under a duty). Each being holds one signed balance a domain, so a
reward first lowers what the averter owes there, a charge may take a balance below zero, and a responsible that already owes
pays nothing now. The commons advances what the responsible's positive balance does not cover, part at once (by credence) and
the rest when the hazard's causes are examined. Staging shown: the escrow settles at nothing, the averter is charged what it was
paid, the revealer's reward and the audit, and its record lowers its credence and, after a pattern, a panel bars it
(`averted_justice`). A revealer that took part pays its own share of the hazard when its part is traced; untraced it is paid
like any other. Wired into nothing. Theorems and counterexamples: `Benefuture/Subgoals/Averted.lean`.

**Parsimony.** One new rule, `averted_reward_ref` (no rule pays for a hazard before harm: AdvAp pays for a flaw revealed,
causal distribution for an outcome measured). Everything else is addition on the balance or an existing rule:
`accident_contributor_ref` and `accident_admin_ref` (the commons carries the shortfall), `Escrow_split_ref`, `settlement_ref`,
`advap_reward_ref`, `caught_charge_ref`, `cause_settlement_ref` (the revealer's own part), `is_crime_ref`,
`sanction_escrow_credence_ref`, `rehabilitate_restraint_ref`.

**World figures of the study** (`battery/uw16h_averted.jl`): the hazard sizes (lognormal, median 20, log-SD 1, the audit
costing 1), their chances (uniform), the costs of averting and staging (uniform 0 to 1), the rates of averting with and without
the reward (0.5, 0.1) and the accomplice's part (one third) are **judged and unsourced**; none is back-tested
(`docs/CALIBRATION.md` rules). The break-even, ring and commons figures depend on them.

**Noise** (the study's, not the module's): the chance an examination traces a staging or an accomplice's part (swept) and of a
staging wrongly shown (0.01, `p_false_trace`). The module reads the recorded chance and harm as they are: the models' error on
them is not modelled.

**Gaming.**
- Waiting for a hazard to grow: the first record sets the reward. Open: an averter that sees and does not record until it grows.
- Averting one's own hazard or one's own duty: no reward. Open: a hazard whose cause is not traced to the averter.
- A stager with a partner: a solvent pair loses whenever found out; with a broke stager the commons pays, and staging pays below
  a chance of tracing of 0.13 to 0.45, rising with the share.
- A broke averter: the reward only lowers what it owes, so it has nothing to spend for it.
- A ring of a broke stager, a broke averter and a solvent accomplice who reveals them draws on the commons; untraced, or traced
  with less than the whole cause, the accomplice gains. Restraint cuts the five-year draw by about nine tenths where the
  revelation establishes the staging, and by less where it does not and examinations trace little. Open: restraint is on a
  being, so a ring that takes a new broke stager and averter each time is not bounded by it.
- Inflating the recorded chance or harm: paid by the commons when the stager is broke. The dispute and the slander charge of
  8.251 condition 4 are not built here.
- Splitting one hazard into many under the threshold earns nothing; many above it each earn their share.

**Results** (`battery/results/uw16h_averted.md`, seeds 1401:1432): predictions (a) to (d), fixed before the run, held. The first
build (debt beside the balance; `uw16h_averted_build1.md`) had (1), (2), (4) held and (3), (5) missed.

## Work in all four domains (UW16 step 3.1, S15, 8.261; `P113`)

Every domain had a guardian and hazards, and the twelve agents worked in domains 1 and 3 only. World data, no rule: the living
world (`sim/battery/long_horizon.jl`) now draws skill and puts attention in all four (`four_domains`, on in both arms). Domains 2
and 4 draw from their own streams, so `four_domains = false` is the world before, bit for bit (2432 result digests at 12, 24, 48
and 120 agents, `sim/battery/uw16q_identity.jl` with `BF_FOUR_DOMAINS=0`). With records split over four domains the score-only
start lasts longer: paid work starts at month 28 on average, against 19, and the probe reads ten years.

**Results** (`sim/battery/uw16r_domains.jl`, seeds 1601:1632 paired, 120 months, births on, `z` = 2; `battery/results/uw16r_domains.csv`;
predictions fixed in `COORDINATION` before any code). Means, then on minus off with its interval:

| reading | off | on | on minus off |
|---|---|---|---|
| understanding floor / median | 43.09 / 52.60 | 42.80 / 52.55 | in start SDs -0.028 [-0.043, -0.014] / -0.006 [-0.013, 0.001] |
| happiness floor / median | 38.25 / 50.88 | 38.11 / 50.87 | -0.14 [-0.58, 0.30] / -0.01 [-0.30, 0.28] |
| deaths / living at the end | 10.25 / 130.69 | 10.25 / 130.91 | 0 (every seed) / 0.22 [0.02, 0.42] |
| acts | 465.5 | 456.5 | -2.0% [-3.4, -0.5] |
| disaster harm in domains 2 and 4 | 5557 | 5561 | 3.6 [-4.3, 11.5] |

1. Each domain at least 15% of acts: **held on the means** (20.6, 28.1, 26.8, 24.5%), not in every seed (21 of 32; the least
   share in any seed 8.8%).
2. Acts change by -10 to 0%: **held**.
3. Understanding, floor and median, within 0.1 SD: **held**; the floor falls a little, significantly.
4. Happiness, floor and median, within 1 point: **held**.
5. Harm from hazards in the two domains that had no work falls or does not change: **no change detected**. A disaster reads its
   guardian's diligence, not anyone's work, so this could move only through who is alive.

## Each actor is one grown person (UW16 step 3.2, B7, 8.261; `P114`)

The twelve actors were tied to nobody: they never aged, and two left on scripted dates. In the living world each is now one grown
person, drawn at the start on its own stream (`actor_person`, on wherever the population is, so in `:bf`; the status-quo arm has
no living population). It ages with that person and dies when `being_dies!` takes them, by the agents' death path: no more
proposing, voting, reporting or pledging, its shares to the commons, its record kept. The two scripted departures go. No new rule.

- **Births:** where an actor causes a birth it is the parent, so only an actor of childbearing age causes one; the birth chance
  is shared among those, keeping the population's rate. The causer's charge and credit are as before; the parent has no ledger
  of its own, so nothing counts twice.
- **After a causer dies:** what it still cared for is settled up to that month and the price of care not given is returned (as
  when a support ends, 8.231); nothing is charged or credited after.
- **A guardian's duty** lapses, recorded in the trace (`actor_person.lapsed`) and in `degraded`: no rule hands it on.
- **With nobody left**, there are no proposals and a decision credits no voter, loudly.
- **Index ties.** An actor's own person now counts as holding what that actor holds (`supporter`, the privilege log). Still
  index-tied, for a later step: the other beings' holdings (`supporter`), and each cluster's readings of the beings it serves
  (`agent_of_being`, `being_readings`), which need not include the actor's own person.
- **Toys that remain:** skill, own learning and entry are not the person's; sybil identities get distinct people; an opportunist
  knows its person's remaining lifespan, as it knew its scripted date.

**Results** (`sim/battery/uw16s_actors.jl`, seeds 1701:1732 paired, 120 months, births on, `z` = 2;
`battery/results/uw16s_actors.csv`; predictions fixed in `COORDINATION` before any code; all five held). Off is bit for bit
the world before (2432 result digests, `sim/battery/uw16q_identity.jl` with `BF_ACTOR_PERSON=0`). Means, on minus off with its
interval; "after" averages from the month Benefuture's own pricing starts (26.6 off, 28.2 on):

| reading | off | on | on minus off |
|---|---|---|---|
| actors dead per run | 2.00 (scripted) | 1.09 | -0.91 [-1.24, -0.58] |
| population deaths per run | 9.94 | 9.88 | -0.06 [-0.19, 0.07] |
| acts | 450.7 | 444.3 | -1.3% [-2.8, 0.1] |
| priced acts | 424.9 | 416.8 | -8.1 [-15.9, -0.3] |
| acts a month, after | 4.55 | 4.56 | 0.01 [-0.09, 0.11] |
| understanding floor, end (start SDs) | 42.82 | 42.84 | 0.003 [-0.015, 0.022] |
| understanding median, end (start SDs) | 52.36 | 52.32 | -0.004 [-0.011, 0.003] |
| understanding floor, after | 41.70 | 41.71 | 0.01 [-0.10, 0.12] |
| understanding median, after | 52.26 | 52.25 | -0.01 [-0.04, 0.03] |
| happiness floor, end | 35.48 | 35.37 | -0.11 [-0.59, 0.37] |
| happiness median, end | 48.60 | 48.25 | -0.35 [-0.70, 0.01] |
| happiness floor, after | 30.21 | 30.27 | 0.06 [-0.53, 0.66] |
| happiness median, after | 43.09 | 43.11 | 0.03 [-0.58, 0.63] |

No act by an actor without a living grown person, no person twice, nothing left with a dead actor (0 breaches). Actors died 35
times against 41.5 expected at the other grown people's hazard at the same ages (standard error 7.0; 0.9 below). 17 guardian
duties lapsed across the 32 runs. Fewer actors die than under the two scripted departures, so the comparison is also one of
10 actors left against about 11.

## An act teaches what its actor knows (UW16 step 3.3, S6, 8.261; `P115`)

What an act taught was a random colleague's lead over each person reached, whoever acted. In the living world (`actor_skill`, on
wherever actors are people) each grown person reached now learns from the actor's own person, by the rule any teaching follows
(`learning_gain`: a share of the lower of the actor's knowledge and the learner's reach, above what the learner knows). The share
is the old one, aptitude and draw, at most 1. No new rule.

- **Who learns is unchanged:** the grown, who had a colleague's lead. A child gets no new lead of its own from work.
- **What an act builds on** (earlier outputs) passes through its actor: together with its own, nothing beyond the actor's lead.
- **Happiness** keeps the aptitude alone.
- **Choosing, voting and reporting** follow the person's understanding by the unchanged ability rule. One scale: the aptitude
  times the person's understanding over that of the median actor at the start (levels have their zero at school entry), so the
  median actor starts where it did. At the end of a run the factor spans 0.79 to 1.31 (means of each run's lowest and highest).
- **Toys that remain:** own learning and entry (steps 3.4, 3.5); the governance rehearsal at setup reads aptitude alone.

**Results** (`sim/battery/uw16t_skill.jl`, seeds 1801:1832 paired, 120 months, births on, `z` = 2;
`battery/results/uw16t_skill.csv`; predictions fixed in `COORDINATION` before any code). Off is bit for bit step 3.2 (2440
result digests, `BF_ACTOR_SKILL=0`). Means, on minus off with its interval; "after" averages from the month pricing starts:

| reading | off | on | on minus off |
|---|---|---|---|
| deaths per run | 10.75 | 10.75 | 0 |
| acts | 436.8 | 433.9 | -2.9 [-15.3, 9.5] |
| understanding given an act, the third that knows most | 0.60 | 0.86 | 0.27 [0.22, 0.32] |
| the third that knows least | 0.58 | 0.21 | -0.37 [-0.41, -0.33] |
| understanding given by acts over a run (SD) | 33.3 | 33.6 | +0.8% [-7.9, 10.0] |
| rank correlation, an actor's understanding and its credit an act | 0.08 | 0.70 | 0.62 [0.51, 0.72] |
| understanding floor, end (start SDs) | 42.68 | 42.99 | 0.031 [0.009, 0.052] |
| understanding median, end (start SDs) | 52.17 | 52.13 | -0.005 [-0.026, 0.016] |
| understanding floor, after | 41.59 | 41.74 | 0.16 [0.02, 0.30] |
| understanding median, after | 51.96 | 51.91 | -0.05 [-0.18, 0.09] |
| happiness floor, end | 37.40 | 37.64 | 0.23 [-0.30, 0.76] |
| happiness median, end | 50.49 | 50.66 | 0.18 [-0.21, 0.56] |
| happiness floor, after | 31.34 | 32.74 | 1.40 [-2.06, 4.86] |
| happiness median, after | 44.38 | 45.85 | 1.47 [-1.95, 4.90] |

All six predictions held: no one lifted above the actor (0 against 4319 a run); off bit for bit; the third that knows most
teaches 4.1 times the third that knows least (1.02 before); the total changes by under 25%; the rank correlation rises; floors
and medians stay within 0.1 SD and 1 point at the end.

**First build** (`battery/results/uw16t_skill_build1.csv`): the actor's lead also reached children, who had none from work
before. Acts rose by 154 a run, understanding given by acts 4.2 times and the understanding floor by 0.13 SD; predictions (4) and
the floor in (6) missed, and (3) was at 1.98 against 2. Keeping the learners as they were is the step as scoped; whether work
should also teach children is open.

## The actor learns from those it works with (UW16 step 3.4b, 8.254, 8.261; `P116`)

In the living world (`own_work`, on where actors are people). No new rule.

- **The actor learns from those it worked with** on an act, the co-funders and those whose outputs it built on, each a working
  contact by the work rule (`work_rate` of the lead, `learning_gain`, within its reach). With nobody to work with it learns
  nothing: new knowledge comes from research. The gain is not part of the act's measured output, so nobody is paid for it.
- **Use stays the constant half** (`pop_body.use`) until everyone can act and time is counted (step 6).
- **No cap at the peak of understanding:** teachers already cap what is taught; work raising the peak is counted, not barred.

**Gaming.** *Joining acts only to learn from them.* Co-funding costs money, the act still passes G, and what is learned is the
learner's own; no payment, vote or standing is added for it.

**Results** (`sim/battery/uw16u_own_work.jl`, seeds 1933:1964 paired, 120 months, births on, `z` = 2;
`battery/results/uw16u_own_work.csv`; predictions fixed in `COORDINATION` before any code). Off is bit for bit step 3.3 (2448
result digests, `BF_OWN_WORK=0`). Means, on minus off with its interval:

| reading | off | on | on minus off |
|---|---|---|---|
| acts | 444.9 | 446.0 | 1.1 [-3.6, 5.7] |
| learned from work, all sources, a year at 35 to 45 (SD) | 0.0355 | 0.0366 | 0.001 [0.000, 0.002] |
| of which the actors' own learning over a run (SD, all actors) | 0 | 0.77 | 0.77 [0.68, 0.86] |
| times a run work raises the peak of understanding | 0.09 | 0.00 | -0.09 [-0.29, 0.10] |
| understanding floor, end (start SDs) | | | 0.011 [-0.005, 0.027] |
| understanding median, end (start SDs) | | | 0.006 [-0.002, 0.014] |
| happiness floor, end | 36.81 | 36.98 | 0.17 [-0.20, 0.54] |
| happiness median, end | 50.13 | 50.13 | 0.00 [-0.26, 0.27] |

All four predictions held: (1) nobody is lifted by own work above those worked with; (2) work gives 0.037 SD a year (0.032 to
0.041); (3) work raised the peak in no run with own learning (0.09 times a run without it, by at most a hair); (4) floor and
median of understanding, happiness and acts stay within their margins.

**First build** (8.261, judged, not merged; `uw16u_own_work_build1.csv`, seeds 1901:1932): it also read `use` from the month's
records, where the monthly adult class put 99.7% of grown people in use; forgetting all but stopped and understanding rose 0.26
start SDs at the floor, a gain made by the reading. The reading is out of the rule; the measurement is kept (`share_recorded`).

### Happiness has a bottom under unmet-basics shortages (UW16 step 3.5b; 8.261; `P118`)

**Mechanism:** `happiness_shortage(h, usual, unmet; bottom = 24.0, rate = 0.04)` (`sim/src/learning.jl`, world property) replaces unbounded subtraction of `unmet_harm` (`11 m² + 0.5 m` SD/month) in `supply_step!` behind `M3cParams.happiness_bottom::Bool = false` (on in `:bf` `pop = true`). `unmet_harm` stays unchanged for reserve sizing; `p.happiness_bottom && unmet > 0` keeps zero-unmet-basics runs bit-identical.

**Results** (`sim/battery/uw16w_happiness_bottom.jl`, `battery/results/uw16w_happiness_bottom.csv` on `2101:2132` and `uw16w_2001_2032.csv` on `2001:2032`, 120 months, births on, `z` = 2; all 5 predictions fixed in `COORDINATION.md` `f190b47b` held):
- Zero-unmet-basics runs: `31/32` (`2101:2132`) and `26/32` (`2001:2032`), both `max |d_median_h| = 0.0` and `max |d_floor_h| = 0.0`.
- Held-out steady loss in ordinary life: moderate (`0.3`: `0.38 SD` vs `~0.33 SD`) and severe (`0.7`: `0.74 SD` vs `~0.65 SD`) within `±0.25 SD`.
- `2101:2132`: `floor_u +0.0014 [-0.0014, +0.0042]`, `median_u +0.0005 [-0.0005, +0.0016]`, `deaths +0.0000`, `acts_rel +0.0021 [-0.0021, +0.0063]` (all `equiv = true`); `median_h` `min = 48.47`, `max = 53.95`, `sd = 1.53`, `0/32` below `26.0`.
- `2001:2032` re-read: `off` had `2/32` below `26.0` (`min = -140.09`, `sd = 37.20`); `on` had `0/32` below `26.0` (`min = 34.85`, `sd = 3.26`), all equivalence margins `true`.

## Trials the commons funds in stages, on their own (UW17, 8.257, 8.258, 8.277; `sim/src/trials.jl`, probe `P132`)

Where no model covers an act and its proposer cannot pay, the commons pays for a trial: a few volunteers (does it harm?), then
more people compared with not doing it (does it work?), then ordinary use, still watched. Harm is read before benefit, and a
stage opens only when the one before has answered. The record and the cap belong to the hypothesis, whoever proposes it and
however often. Each month new hypotheses take at most `new_share` of the budget while others wait, then the one whose good may still be
largest comes first; both are weighed by the proposer's record (`trial_order`). In the living world (`world(...; uncovered =
true)`, `P133`, `battery/uw19_trials.jl`) acts no model covers arrive in both arms and trials run in `:bf`; off by default. Theorems and counterexamples: `Benefuture/Subgoals/Trials.lean`. Results, with every attempt:
`battery/results/uw17_trials.md`.

**Parsimony.** One new rule, `trial_verdict_ref`; the bar for repeated reading is `sequential_significant_ref`'s own.

**Toy assumptions.** Same good for everyone; harm is one event of one size and its usual rate is known; stage 1 (on paper) and
stage 4 (against the best that exists) are left out; volunteers always come; outcomes are reported honestly; a hypothesis is
recognised without error. The world's figures are judged, unsourced and untested.

**Gaming.** A flood of empty hypotheses from one proposer costs nothing measurable, since each that fails or waits ranks the next
lower; from ten proposers, 9% of the good (8.278). Splitting one hypothesis into many draws no more, provided its fingerprint is recognised (errors there are not
modelled). Repeating a trial until it passes meets a rising bar. Open: hiding harm in the first stage, and a hypothesis altered
just enough to count as new.

## Governed thresholds

Debts in their own domain (UW16 stage 2b; `currencies_apart`): no new governed threshold. World: `frivolous_until`, the last month a frivolous reporter reports (0 = never stops).

Privilege by measured prevalence (8.228; `sim/src/privilege.jl`, Lean `privilege_ref`, `surprise_ref`; `P94`): significance `z` 2 at the corrected bar `subgroup_bar_ref z (circumstances x event types)` (8.205's rule), `min_beings` 10 on each side, window 12 steps (a year), an event is the top or bottom third of a window's changes, floor quantile `q` 0.1 (L74), anomaly bar `z` 2; the list of circumstances read is itself governed (junk circumstances raise the bar and thin the strata). Placeholders without a source. Structural, not thresholds: two records on each side of a stratum, the jackknife over beings, genomic control's median 0.4549.

Learning (8.232; `P98`): `teach_top` 1/3 (who may teach: the top third of adults; analogue: Finland, Singapore and South Korea recruit teachers from the top third of graduates) and `read_top` 0.1 (who reads the records and researches; placeholder, no source). The learning rule itself has no coefficient: its share is a property of the world (`CALIBRATION.md` 3.7.1).

Living population (8.203, 8.211, 8.213; `pop = true`): one step is one month. Governed: `pop_birth_window` 216 (18 years, UN Convention on the Rights of the Child art. 1), `pop_research_share` 0.1, `pop_birth_baseline` on. World: `pop_life_table` (UN WPP 2024 world life table), `pop_year` 12, `pop_birth_per_being` 0.00136 (the world, 2023; 0.00109, replacement, as the stationary limiting case), `pop_p_research` 0.0042653 and `pop_ε` 0.018423 (annual 0.05 and 0.2 by the month), `pop_lessons` 1, `pop_max_beings` 480 (`CALIBRATION.md` 0.3). Parsimony: the three new fields replace the fixed lifespan and the per-agent birth chance in the composed world only; no new rule (the escrow is divided by `pop_year`). Gaming: a life table could be swapped for a kinder one to shrink escrows, so it is a sourced world property, not governed; dividing the escrow by the clock lowers what a causer posts and settles alike. Since 8.231 (probe `P95`; `sim/battery/demography.jl`): `pop_birth_per_being` is 16.327 per 1,000 a year (WPP 2023), `pop_founder_ages` the world's 2023 ages, `pop_fertile_end` 49 (parents are 18 to 49, uniform), deaths fall at every age, and the replacement start is the limiting case `start = :stationary` (`CALIBRATION.md` 0.3). The dead are in no plan, screen, hazard or repair. Toy assumptions: founders under 18 are dependants on the newborn path (8.219; before UW4 they carried adult levels); only dependants have metered needs; a parent is any grown being of childbearing age (no couples, no spacing); a natural death leaves the unmeasured rest of a support neither minted nor charged. Common random numbers across population sizes: under `pop_coupling` every per-being stream draws founders from itself and newcomers from an auxiliary stream (`BeingRNG`), so who else exists does not re-roll the founders' noise (probe `P86`).

Births with no upfront escrow (8.217; `pop_support = :priced`). Governed: `pop_support_z` 2.0 (a care effect, a causer's deficit or a child's excess counts only when clear), `pop_support_min` 12 (stages of records before a care effect or the pool's score counts). World (`CALIBRATION.md` 0.4): `pop_support_units`, an adult's normal month, 0.568 care units in the composed world (1 in bare `M3cParams`), and `pop_support_ages`, a child's share of it by age, 0.4 to 0.89 by 17 (National Transfer Accounts scale, back-tested; empty = 1 at every age, the limiting case; 8.239). Judged and **untested**: `pop_care_σ` 0.15, `pop_care_effect` 0.5, `pop_makeup_σ` 1.0, `pop_pred_bias` 0. Noise: `pop_care_meas_σ`, `pop_growth_σ` (Noise, below).

Living supply (UW14 stage 2; `pop_supply`): no new governed threshold. `idle_cost` 0.03 (the world's, `CALIBRATION.md` 11)
is what stage 2c bills, on all capacity held. The reserve's are stage 1's (`horizon`, `refill`, the
grids). `household` 0.636 and `basics` 0.447 are the world's (`CALIBRATION.md` 11.1). Where it is on, `pop_birth_buffer`
(2.1 months, 8.232) is the buffer of basics a birth needs held, and the commons' money reserve is not used.

Care reserve (8.232, 8.233; `pop_support = :priced`): the first instance of resource accounting's surplus of stock and spare
capacity. Governed: `pop_birth_buffer` 2.1 months of the dependants' care, range 2.1 to 3.8, 0 as the limiting case (care fits this
month). Care is drawn first, the reserve is held back from actions, and a birth is admitted when the care of every dependant with
the newcomer fits the month's flow and the reserve for them is in stock (Lean `birth_admit_ref`). It is the only permission check
on a birth (8.229). Source for 2.1: FAO's floor for world cereal stocks, 17 to 18% of a year's use (Food Outlook 1998,
https://www.fao.org/4/w6284e/w6284e05.htm). An institutional analogue, not a measurement of the same thing; no source was found for
the upper end of the range. World: `stock0` 1 (share of the capacity held at the start; introduced). `rehearsal_steps` 6
(`UnifiedParams`): months of the rehearsal that hands reputations to the claims. `tr.peak_falls` records every fall of the best
living person's understanding with its cause (measurement only).

Renewable resources (8.223; `CALIBRATION.md` 0.5). No governed threshold. World: `extract_speed` 0.0019, `extract_e_under` 0.5, `extract_e_work` 1, `extract_ceiling` 9, `capacity`, `regen`. Noise: `regen_σ`.

Fractal governance (8.174; `sim/src/fractal.jl`, Lean `divergence_weight_ref`; P59): subsidiarity `share_min` 0.8 (8.150), novelty `bonus_max` 1.5 and `conviction` 0.5 in units of severity (8.42.3, M5's rule), `severity_slope` 2.0 (divergence weight reaches zero at severity 0.5, the catastrophe line), `trial_z` 2.0, `budget_frac` 0.5 (the share of a parent's reserve delegated to its children), `min_records` 3; source: lead defaults [P] pending author review.

Converge gate and status bar (8.176, 8.177; Lean `domain_open_ref`, `murphy_eligible_ref`, `decayed_murphy_ref`; `P63`, `P64`, `P65`): the converge gate is per domain (`converge_gate = :domain`, `:all` is the earlier conjunction kept as a limiting case); a domain below its bar stays in score-only start and is logged `degraded` ("domain economy start"). Bar rule `bar_rule = :murphy` (default `:brier` so earlier results repeat): two thresholds. (1) Calibration bar, uniform: `threshold` 0.9 (fallback; calibration = 1 - reliability / 0.25 of the Murphy decomposition over the decayed record, `novel_threshold` 0.75 and `novel_floor` 0.55 for novel domains; clusters may raise a domain's bar, `bar_step`, and the bar only rises, 8.84), source: author ruling 8.177. (2) Resolution margin per domain: `res_margin` 0.1 fallback (uncalibrated) and `res_margins` per true domain, the share of the domain's outcome uncertainty the model must resolve above the base rate; `RES_MARGIN_DEFAULTS` holds the per-family defaults (half the best published skill over climatology, nearest 0.05, floor 0.05; short-range weather 0.30, mortality 0.45, geopolitical 0.20, megaprojects 0.05, ...), source `docs/CALIBRATION.md` 8.5 with stated confidence, three families uncalibrated. `murphy_bins` 10 (binning of the decomposition; governed, not tuned). The margin is a floor that ratchets up as domains refine (author clarification 8.177); that ratchet is not built (`docs/OPEN_PROBLEMS.md`). Parsimony audit: the gate and the bar are reference rules; the one world field set by the gate is the existing per-leaf `domain_score_only`. Gaming: a model cannot clear by predicting the base rate (resolution 0) or by confident noise (reliability); a domain with all-success records clears any margin since it has nothing to resolve, so the margin binds only where outcomes vary; splitting a domain to lower its uncertainty is a plausible exploit (M6 test open).

Resolution detectability (8.179; Lean `resolution_test_ref`, `murphy_gate_ref`; `P66`): replaces the fixed per-domain resolution margin as the `bar_rule = :murphy` gate (the fixed margin of 8.177 stays as the limiting case `bar_rule = :murphy_margin`). A domain clears when calibration passes (the uniform bar, unchanged) and either (a) resolution exceeds the chance level at `z` combined standard errors (`z` is `model_z`, the governed z of `select_candidate_ref`, default 2.0; source: author ruling 8.179), or (b) uncertainty p(1-p) is within the smallest resolution detectable at the domain's sample size (the base-rate forecast is the correct model; the domain opens flagged `base_rate`, logged as a `degraded` entry "domain base rate" and returned in the trace as `base_rate_leaves`). Governed here: `z` (shared with `model_z`), `murphy_bins` 10 (now the number of quantile bins by rank, ties kept together; was the fixed equal-width bin count, which stays for the calibration term). Standard error: closed-form delta method on the binned resolution, plus the null bias and null variance of the chance resolution (`(K-1) u / n_eff`, `2 (K-1) (u / n_eff)^2`, K occupied bins, `n_eff = (sum w)^2 / sum w^2` under the 8.85 decay) because the delta term vanishes at no skill; chosen over a deterministic bootstrap since it needs no resampling stream and only `+ - * / sqrt` in fixed order (8.178). The detectable margin `(K - 1 + z sqrt(2 (K - 1))) * 0.25 / n_eff` (worst-case variance 0.25, K = min `murphy_bins` `floor n_eff`) shrinks as 1 / n_eff, so the bar ratchets with evidence (8.84). Parsimony audit: the gate and the test are reference rules; the only world addition is the `base_rate_leaves` flag list. Gaming: a no-skill forecaster passes only where the outcome is almost deterministic (uncertainty within the detectable margin, about 0.02 at 200 effective records), where the base rate is the correct model and nothing is lost; splitting a domain into near-deterministic pieces to reach (b) is a plausible exploit (M6 test open), bounded by the margin shrinking with each piece's own sample size.

Unified world phase C → D (`P60`, `P61`, `P81`, 8.204): `draw_frac` 0.5 (the share of the undrawn commons an epoch's fractal run takes as its root reserve), `decisions_per_epoch` 6, `overlapping = true` (`soft_memberships(W, levels)` across sibling clusters), `ballots = true` (`voting_weight` over member reputation and impact), `scoped = true`, `settle = true` (active in `bf_unified()`, `long_horizon.jl` L83); the identity ceiling's `sustenance` 0.3 is as in P57; source: lead defaults [P] pending author review.

Subgroup effects and the harm clause (8.205; `sim/src/subgroup.jl`, Lean `subgroup_find_ref`, `subgroup_peel_ref`, `group_verdict_ref`, `unresolved_harm_ref`, `clearance_ref`; `P82`, opt-in; in the worlds only through `learned` `:group`, 8.209): `harm_boundary` 0.1 (effect units: the effect below which a group is harmed; placeholder, no source), `z` 2 (the corpus' significance rule; 3 for claims entering README), `min_group` 20 (records each side of a split, in each half), `min_records` 20 per group and 10 per being (fewer: under-measured, never proven safe), `max_groups` 4 (peeling rounds), correction `sqrt(z^2 + 2 ln(traits tried x rounds))` (Gaussian-tail), unresolved-harm null rate `0.5 exp(-z^2/2)` per being plus z binomial standard deviations. Noise (world, `sim/test/sg1_worlds.jl`): effect measurement 1.5 (range 0.5 to 3 to explore; own stream per world tag). Parsimony audit: the five rules are introduced (no native rule searches traits, corrects for the number tried, or reads an effect per group against the harm boundary); reused: Welch t as the `select_candidate_ref` significance rule, `det_log`, `det_exp`, `resolution_test_ref`. Candidate for removal if G's per-group screening makes it redundant.
Subgroup findings feed G's choice (8.206; `sim/test/sg2_worlds.jl`, probe `P83` in `sim/test/probe_p83_tests.jl`, measurements `sim/test/sg2_measurements.jl`; opt-in, not wired into the worlds): no new rule; reused `subgroup_peel`, `group_verdict`, `unresolved_harm`, `clearance`, `g_choose_dist`, `floor_quantile`, `success_pattern`, `paired_effect`, `equivalent`, `proportion_interval`. Governed thresholds added: re-test share `retest` 0.1 (share of beings left out of an intervention that are given it anyway to keep measuring them, per step, one intervention per being; placeholder, no source; the harm it does is counted, 6.8% of the status quo's deployment harm in the toy), offers per step 4 of a pool of 8 (stream property), volunteer panel 300 records per intervention (world property); thresholds of 8.205 unchanged. Parsimony audit: introduced in the world, candidates for removal: the panel, the offer stream, the re-test share, and the reading of an excluded group as scored at zero. A group not yet shown useful is scored at its estimate (`unshown = :estimate`; `:zero` reproduces the first measurements; ablation `sim/test/sg2_ablation.jl`). Noise (world): effect measurement 1.5, baseline U 1 + 0.3 noise (uncalibrated), each draw on its own `det_rng(seed, tag)` stream shared by every arm (common random numbers).

Entry-point identity binding (8.72, 8.167c; `sim/src/identity.jl`, Lean `identity_confidence_ref`; P57): preliminary confidence `prelim` 0.2 (entry port; off-entry identities start 0 and are flagged), attestation `rate` 0.5, same-cluster discount `disc` 0.5 per earlier attestation, participation `part_cap` 0.5 with `part_half` 20 steps, working confidence `work_conf` 0.5 (the base vote waits for it), `sustenance` 0.3 (share of full earning every identity keeps, 8.172), `record_floor` 0.25 (the least an attester's record scales its vouching; nobody is excluded by one record, 8.33), `stated` 0.9 (the confidence a vouch states, the stake it is scored on). Sources: none empirical; placeholders by the lead's reading of 8.72 and 8.172. World parameters (not thresholds): `member` 0.9, `p_attest` 0.15 and `p_dupe` 0.02 per contact per step (people err, 8.33; calibration open), `sybil_reach`, `sybil_attention`, `newcomer_attention`, `sybil_ring`, `sybil_targets`, `p_audit` 0.05 per step and `audit_acc` 0.9 (audits and their noise: status-quo placeholders for a sweep, not defaults to keep, since in Benefuture detection should emerge from its incentives), `farm_clusters` (adversary).

Every gate value, modifier and coefficient a rule uses is a threshold to be governed later (SigThGv, M4–M5;
`Systems.ParamSpace`). Defaults are approximate, chosen to make the toy world behave, not
ratified.

| Gate | Parameter | Default | Source |
|---|---|---|---|
| Harm averted (`P112`): the averter's share of the liability expected, and the expected harm above which a hazard is significant; the revealer's reward and audit are AdvAp's (`adv_share`, `adv_floor`, `audit_cost`), restraint the whole world's (`sanction_pattern_min` 3, `restraint_term` 6 to 60, decay 0.7) | `AvertedParams.share`, `.sig` | 0.5, 0.1 | judgment; share below 1 (8.251), `sig` in the harm's units (L34, L25); share swept 0.1 to 0.9 |
| Trials the commons funds (`P132`): fewest exposed before a stage may open, serious harm tolerated by a few volunteers and by the comparison, least monthly good worth the cost (SD), most one hypothesis may draw in all and all trials a month (person-months; 40 in the living world), most of a month new hypotheses take while others wait | `TrialParams.least_n`, `.tol_few`, `.tol_more`, `.least_gain`, `.one_cap`, `.all_cap`, `.new_share` | 20, 0.10, 0.05, 0.05, 500, 150, 0.7 | judgment; 0.05 raised from 0.02, which 500 people cannot show (8.277) |
| Laws made and repealed (`P138`): months a change of law is tried, share of the places that try it, months between reviews of a standing law and the share of places that review it, standard errors, and whether a law stands or lapses when a review shows nothing | `LawParams(trial_months, share, review, review_share, z, keep)` | 24, 0.5, 60, 0.2, 2, `true` | 8.46, 8.288; judged, `review_share` chosen on seeds 5201:5232; `keep` awaits the author |
| Disputes (`P139`): whether a second reading may raise a charge, whether a hearing is priced, whether the harmed may dispute, whether the commons advances the price, unfounded disputes before each costs its hearing, readings on a panel, errors apart before one is called, disputes the pool's record counts for | `DisputeParams(both_ways, priced, victims, advance, frivolous, panel, z, prior)` | `true`, `true`, `true`, `true`, 5, 5, 2, 3 | 8.53-e, 8.289; judged, `panel` and `advance` chosen on seeds 5301:5332 |
| Appeals (`P140`, 8.291): further examinations in a row that must find nothing for someone found to have deceived to be cleared; follows from the chance a lie is traced (0.5) and the size of a charge | `appeals` | 0; 7 in the living world (`BF_APPEALS`) | [P] judged; set so that appealing does not pay a liar |
| Floor quantile and significance | `ToyParams.q`, `ToyParams.th` | 0.1, 1.0 | L74, L48 |
| Credence-ballot calibration prior and minimum record (M5, 8.121) | (prior slope 0.5, 5 records, log-odds cap 10) | 0.5, 5, 10 | judgment |
| Long-term offset (E4 replay, 8.116): happiness retention, understanding compounding, offset premium scale, soft bar | `h_retention`, `u_compounding`, `offset_scale`, `soft_bar` | 0.3, 1.5, 0.05, 0.05 | judgment; hedonic adaptation is partial and event-dependent (to be swept) |
| Environmental health block tolerance (8.118) | (relative 1e-6) | — | definitional |
| Meta-research share of research and policy-estimate sharpening per outcome (traits world, 8.131–8.132) | `meta_share`, (halving) | 0 (off), 0.5 | judgment; swept, interior optimum ≈0.05 under shared misjudgement only ([CONJ], one regime; lift +0.036 to +0.048 depending on seeds, 8.132) |
| Issuance horizon & RA estimating domain (`ra_horizon`, `ra_domain`, `ra_alloc_weight`, `ra_reserve_horizon`, `ra_spend_contract`; 8.133, 8.153, 8.155, L83; `issuance_headroom_ref`, `ra_value_per_cost_ref`, `ra_commons_reserve_ref`, `ra_contraction_factor_ref`) | `ra_horizon`, `ra_domain`, `ra_alloc_weight`, `ra_reserve_horizon`, `ra_spend_contract` (`M3cParams`; opt-in off/`0` by default) | 50 (the value of the 64-seed floor-lift reading, `budget = true`); `1.0` / `12.0` in `8.133` probes | judgment; to be governed |
| Who screens a proposal by G (8.50, 8.238) | `g_screen` (`M3cParams`); `admin_view_σ` is read under `:both` only | `:pooled`; unified `:bf`: `:entity` (the proposer's own G, no veto; until 8.238 `:both` with `admin_view_σ` 0.3) | author 8.238 (L136, L74) |
| Share of participation a repeat offender keeps: below 1 an agent with a record loses proposals by lot, without a verdict | `sanction_min_share` (with `sanction_restraint_decay` 0.7, `sanction_pattern_min` 3) | 0.1; unified `:bf`: 1 (no restraint by lot; the currency penalties stay) | 8.238; status quo and tests keep 0.1 |
| Discretionary spending cut by lot when claims exceed estimated capacity | `ra_spend_contract` (with `ra_rate`) | off (`false`); unified `:bf`: off since 8.238 (baseline prices still contract) | 8.133; 8.238 |
| Harm bound on a drawn contract (a random `p_contracted` share of actions) | `contract_harm_bound`, `contract_enforce` | `Inf` (off), also in unified `:bf` since 8.238 (was 5.0) | 8.202; 8.238 |
| Four-factor responsibility reading (`responsibility_factor_ref`; `L96`, 8.152, 8.159) | `responsibility_reading`, `responsibility_counterfactual`, `responsibility_severity`, `responsibility_accident_factor` (`M3cParams`; opt-in `false` by default) | `false`, `1.0`, `1.0`, `0.5` | judgment; uninformed accident attenuation & baseline off until governed (`P12`/`P13`) |
| M5 TN weighted identity binding (`binding_admits_weighted_ref`, `class_balanced_skill_ref`; `L18`, `8.70`, `8.149`, `8.185`) | `bind_weighted`, `bind_clusters`, `bind_threshold`, `bind_quorum`, `bind_quorum_weight`, `attest_min_records`, `attest_pooled` (`M5Params`; opt-in off by default) | `false`, `3`, `0.75`, `0`, `nothing` (`1.2`), `5`, `false` | judgment & L18; `bind_quorum = 0 && !bind_weighted` preserves legacy `:per_identity` baselines until governed (`P14`/`P15`); `nothing` resolves to `bind_quorum - 0.8` when `>= 2` (`1.2` when `0`) so 1 compromised cluster (`skill = 1.0`) cannot bind alone (`P72`) |
| Governance candidate's resolution (predict - measure - adapt, 8.134; `prediction_on_track_ref`, `resolution_due_ref`): ETA in epochs, ETA grace in epochs, confidence band on the predicted change in floor_u + floor_h | `candidate_eta`, `eta_grace`, `candidate_confidence` (`run_coupled`, continuous mode; prediction `candidate_prediction`, none = old one-epoch rule) | 1, 0, 0 (reproduce the one-epoch rule; a candidate states its own) | judgment; defaults are placeholders to be governed |
| Non-candidate proposal predict–measure–adapt (`8.134` in `M3c`): ETA in steps, grace in steps, confidence band (`prediction_on_track_ref`, `resolution_due_ref`) | `proposal_pma`, `proposal_eta`, `proposal_eta_grace`, `proposal_confidence` (`M3cParams`; opt-in `false` by default, `P30`) | `false`, `2`, `1`, `0.95` | judgment; adapts `sanction_escrow_credence` & proposal weight on missed ETAs |
| Candidate versus incumbent (8.134 refinement): eligibility needs its predicted per-epoch outcome above the incumbent's recorded mean by the significance rule (z = `gov_z`, at least 2 incumbent records); resolution compares measured per-epoch outcome with its own prediction | `candidate_vs_incumbent` (`run_coupled`, continuous mode, needs `candidate_prediction`) | off (false); no new numeric value, reuses `gov_z` and `candidate_confidence` | judgment; predict - measure - adapt applied to the incumbent |
| Domain-convergence gate for Phase 1 and legacy institutional funder (8.136) | `converge_init`, `legacy_funder` (`M3cParams`) | `false`, `false` (reuses `min_records`, `model_z`, `threshold`) | judgment; L82, Implementation Phase 1, L153 |
| Shadow counterfactual evaluation and fixed pre-promotion incumbent (8.136) | `shadow`, `incumbent_pv` (`run_coupled`, continuous mode) | `false`, `nothing` (reuses `gov_z`, `candidate_eta`, `eta_grace`) | judgment; L141 Phase 2 parallel, L158 (`select_candidate_ref`), L159 |
| Post hoc exposure discount in the vote weight (M5, 8.160, L113): share of voluntary post hoc exposure not counted; κ and q₊ of the weight's synergy are L13's (κ = 1, q₊ = 1.1) | `posthoc_discount` (`M5Params`; `weight_synergy` switches the synergised form, default on) | 0.5 | judgment; to be governed. World, not thresholds: `posthoc_share`, `posthoc_impact` (adversary: voters manufacturing exposure) |
| Resource-accounting contraction rate when StandCoin work halts unfunded (8.71 (2), L83) | `ra_rate` | 0 (off) | judgment; first reading did not absorb the stall |
| Meta leaf's adoption bar: measured gain must exceed this many measurement errors (8.132; L48) | `meta_th` | 1.0 | as `ToyParams.th` |
| Generational share of understanding loss counted as irreparable (8.125, 8.126) | `u_loss_persistence` | 0.1 (an option may state its own from evidence, e.g. dropout) | judgment; recoverable loss is not irreparable (author) |
| Policy-level irreparable harm tolerance (8.124) | `irr_tol` | 0.01 (relative to the least-harm option, at least 0.01) | judgment |
| Divergence between measurement chains that triggers an audit, and the demotion margin (8.107–8.108) | `chain_z` | 3.0 | the audit z (`adv_z`) |
| Spot-audit chance when fewer than two independent chains remain (8.111) | `chain_spot` | 0.1 (0.05 until 2026-11-08: with the sequential test of repeated looks, more audits buy detection without false alarms) | judgment; institutional analogue: random audit rates |
| Sequential significance bar for tests re-run at every new record: `z·√(1 + ln(n/n0))` (z = `chain_z` 3, n0 = `adv_min_records` 5) | `chain_z`, `adv_min_records` | 3; 5 | 8.107; Lean `sequential_significant_ref` |
| Copy detection: variance of standardised differences, minimum readings (8.111) | (fixed 0.2, 4 × `adv_min_records`) | 0.2, 20 | definitional (independent noise gives 2) |
| Lesson-report significance and minimum lessons (M7, 8.105) | `report_z`, `report_min` | 3.0, 5 | AdvAp's `adv_z` and `adv_min_records` analogues |
| Significance of an item in pragmatic understanding | `th` (`understanding_truth_and_measure`) | 0.0 | L31 (Wt ≥ Th) |
| Audit rate of causal-explanation claims (8.98 probe) | `audit_rate` | 1.0 in the probe; swept 0–1 | institutional, so a sweep (CLAUDE.md), never a default |
| Compensation efficiency (E4 replay) | `compensation_efficiency` | 0.75 | 8.100; analogue: the excess burden of tax-financed transfers, roughly 0.1 to 0.5 per unit raised |
| Governance epoch and perturbation size | `gov_epoch`, `gov_δ` | 50, 0.02 | L158 |
| Experimental design: candidates per round, trials each, confidence, gauging factor | `gov_candidates`, `gov_trials`, `gov_z`, `gov_gauge` | 3, 4, 2, 2 | L158; 8.22 |
| Voting weights: base, expertise (domain-relative), impact; optional vote below | `base`, `expertise_weight`, `impact_weight`, `optional_below` | 1, 5, 1, 0 | L113; 8.22 |
| Delegation cap (share of total weight) and impact above which one must vote | `cap`, `impact_threshold` | 0.05, 0.5 | L114 |
| Votes as outputs; audit of delegates | `vote_value`, `audit_window`, `audit_threshold` | 0.5, 20, 0.6 | L114; 8.29 |
| Decay of a source's record in the rolling net its weight reads (rights, wrongs) | `record_λpos`, `record_λneg` | 0.05, 0.02 | L101; 8.29, 8.42 |
| Echo audit: agreement beyond independence tolerated, standard errors beyond it that flag, outputs it needs | `echo_margin`, `echo_z`, `echo_min` | 0.1, 3, 20 | L161; 8.45 (gaming) |
| Novelty bonus; standard errors that settle a split trial | `novelty_bonus`, `trial_z` | 0.5, 2 | L159; 8.30 |
| Debatable escape: start, length, share of domains, epoch | `escape_start`, `escape_steps`, `escape_share`, `escape_epoch` | 100, 100, 0.5, 20 | L158; 8.26.3, 8.38.2 |
| Status bar relative to the alternative (established bar as cap, coarse bar as floor) | `relative_bar` | off | L82; 8.41 |
| Standard errors a challenger model must beat the incumbent by | `model_z` | 2 | L82, L49; 8.42.2 |
| Records a challenger needs before it may take over | `takeover_records` | 100 | L82; 8.58-b (Witkowski et al. 2023) |
| Chance per step one proposal not carried out is carried out anyway (full support) | `explore_share` | 0 (0.05 in the tests) | 8.58-a (Chen, Kash, Ruberry & Shnayder 2014) |
| Identity binding: confidence a cluster must reach; clusters that must reach it | `bind_threshold`, `bind_quorum` | 0.5, 2 | Technology Network (methods from at least two clusters) |
| Weighted binding (8.70, [P], `bind_weighted`): attestation records a cluster needs before its skill weighs; the credence attestations are scored against | (in `run_m3c`) | 5, 0.5 | 8.69 minimum record; a coin toss as the domain's model |
| Weighted binding quorum, in units of attestation skill | `bind_quorum_weight` | `nothing` (`bind_quorum >= 2 ? bind_quorum - 0.8 : ...`) | `1.2` at quorum `2`, `2.2` at quorum `3` (`1.2` for `M5` at quorum `0`); blocks 1 compromised cluster (`skill = 1.0`) while keeping 5-cluster newcomer refusals `< 0.10` (`8.70`, `8.185`, `P72`) |
| Share of time Benefuture spends on research (M7) | `research_share` | 0.1 | L152 Rc_Innovation, L159; author |
| Breakthrough scale: how many times its weighted foreclosed future a gain must reach to outweigh a death (M7) | `scale` | 20 | 8.47 [P]; L61 |
| Long-term window over which a death's foreclosed future is counted (M7) | `lt_window` | 100 steps | 8.47 [P]; L70 (Ha_lt) |
| Optimistic quantile of the birth model pool; confidence threshold to accept it (M7) | `q_opt`, `threshold` | 0.5, 0.75 | 8.52 [P] |
| Birth baseline income (8.167b [P], `run_population_world(birth_baseline = true)`): adulthood age = the dependency window (above), refinement rate, cap on refinement as a multiple of the birth baseline, levy cap on adults' income | `window`, `bb_rate`, `bb_cap`, `bb_levy_cap` | 20 steps (probe: 10), 0.5, 3.0, 0.5 | 8.167b; analogues: child benefit (a levy-funded per-child transfer, income-tested upward by need), baby bonds (an endowment sized to adult outcome); defaults judgment, not tuned |
| Dependency window the birth escrow covers; the baseline (M7) | `window`, baseline | 20 steps, the happiness floor at birth | 8.52 [P]; L84 |
| Currency status: established leaf, novel leaf, coarse parent (never below 0.55, the unprecedented) | `threshold`, `novel_threshold`, `coarse_threshold`, `min_records` | 0.9, 0.75, 0.75, 10 | L82; 8.8, 8.35, 8.36 |
| Greatest credence any model may state (truth levels never reach 1) | `max_credence` | 0.99 | L84; 8.33, 8.36 |
| Escalating ratchet (8.91): growth of escrow per persistent deceptive audit interval; audit interval; cap on the total escalation factor (screening never excludes) | `ratchet_growth`, `persistence_window`, `ratchet_cap` | 0.5, 25 steps, 4 | 8.91 and addendum; Lean `persistence_ref`, `escalated_credence_ref` |
| Models that must clear a domain's bar before it ratchets up (the bar then sits under the k-th best; never falls by this rule) | `ratchet_k` | 3 | author ruling 8.84; Lean `ratchet_bar_ref` |
| Margin the ratcheted bar sits under the k-th best accuracy | `ratchet_margin` | 0.02 | author ruling 8.84 |
| The ratchet's averaging half-life as a multiple of the domain's accuracy half-life; models count once observed across it | `ratchet_horizon` | 20 | author 8.84, 8.85; 10 locks the better-models world, 40 rarely fires |
| Accuracy half-life in steps at the reference transaction rate | `acc_halflife` | 7 | author 8.85; the old 100-record window's effective count at the reference rate |
| Reference transaction rate (records per step) | `acc_rate_ref` | 5 | author 8.85; typical leaf rate of the test worlds |
| How far the accuracy half-life follows the rate (1: a fixed record count; 0: a fixed time) | `acc_mute` | 0.5 | author 8.85 (muted: busy domains lengthen, slow ones shorten, relative to a fixed count) |
| Half-life in steps of a domain's measured transaction rate | `rate_halflife` | 20 | 8.85 |
| Actor errors a model needs before its credence reads its record on that actor | `actor_min_records` | 5 | 8.29; ghost audit (was a literal) |
| Attestations before an attester's skill is read from its record | `attest_min_records` | 5 | 8.70; ghost audit |
| An actor's records an AdvAp reader needs before reporting | `adv_min_records` | 5 | 8.38; ghost audit |
| Fewest of an actor's recent errors an AdvAp audit compares | `adv_track_floor` | 20 | 8.38; ghost audit |
| Classification evidence kept per domain, as a multiple of `form_count` | `form_buffer` | 4 | L49; ghost audit |
| Delegate audit: apparent votes before it applies (M5) | `audit_min_records` | 3 | L114; ghost audit |
| Models kept per domain (M5) | `pool_max` | 4 | 8.42.2; ghost audit (M3c had it named already) |
| Least weight one's own reading keeps in deliberation (M5) | `own_floor` | 0.1 | 8.44; ghost audit |
| Least bar a novel domain's model clears to back a currency | `novel_floor` | 0.55 | author ruling 8.35; ghost audit (was a literal in `currency_eligible_ref`) |
| Share of capacity below which scarcity pricing stops rising (exhaustion dear but finite) | `scarcity_floor` | 0.001 | L83; ghost audit (was a literal in `scarcity_cost_ref`) |
| Classification: parent match, leaf membership, leaf match | `parent_threshold`, `μ_min`, `leaf_threshold`, `temperature` | 0.5, 0.2, 0.4, 0.01 | L22; 8.3 |
| Overlap rolling-average rate | `μ_rate` | 0.02 | 8.12 |
| Formation of novel domains | `form_count`, `form_radius` | 20, 0.5 | 8.6 |
| Score-only start | `init_steps` | 50 | Implementation, Phase 1; 8.11 |
| Balance overflow | `overflow_base`, `overflow_factor` | 500, 1.0 | L103; 8.7 |
| Expert co-funding share | `expert_share` | 0.5 | 8.8 |
| Resource cost and regeneration | `cost_per_touch`, `capacity`, `regen` | 0.05, 10⁴, 0.02 | L83 |
| Reputation decay (mistakes decay slower than wins) | `λpos`, `λneg` | 0.05, 0.02 | L101; 8.29 |
| Track record models estimate from (each model's past actions per actor) | `track_window` | 20 | L84, L86; 8.29 |
| AdvAp: standard errors a founded report must exceed; reward's share of the harm prevented and its floor (M3c; the share and floor also M5) | `adv_z`, `adv_share`, `adv_floor` | 3, 0.1, 1 | L161; `Governance.Adversarial` (share 1/10, floor 1); 8.38 |
| AdvAp: unfounded reports tolerated in a window before each is charged its audit | `frivolous_threshold`, `adv_window` | 5, 100 | Adversarial adaptation (frivolous patterns); 8.38 |
| Causal assessment confidence (else traversal) | `cc_threshold` | 0.6 | L94; 8.17 |
| Traversal decay by degree of separation | `traversal_decay` | 0.5 | L95; 8.17 |
| Largest outcome shared by exact Shapley (sampled beyond) | `SHAPLEY_EXACT_MAX` | 10 | `sim/src/economy.jl`; cost of 2ⁿ coalition values |
| Sampled Shapley accuracy, as a fraction of each contributor's marginal range | `SHAPLEY_ε` | 0.05 | `shapley_sample_count_ref`; Hoeffding |
| Sampled Shapley failure probability (all shares within ε at once) | `SHAPLEY_δ` | 0.05 | `shapley_sample_count_ref`; union bound over n |
| Metric-model record window for uncertainty and record credence (accuracy itself is time-decayed, 8.85; this window is its limiting case under `accuracy_rule = :window`) | `window` | 100 | L82; 8.36 |
| Steps between reclassifications of memory | `μ_every` | 25 | 8.12 |
| Accolade for carrying an output outside contract (share of the maker's positive share) | `accolade_rate` | 0.05 | L96, L121; 8.22 |
| Apparent votes a delegate's audit needs (hardcoded, `sim/src/m5.jl`) | – | 3 | L114; 8.29 |
| Least weight a voter gives its own reading in deliberation (hardcoded, `sim/src/m5.jl`) | – | 0.1 | 8.44 |
| Entries before a model prices an actor by its record on it, else its record overall (hardcoded, `sim/src/m3c.jl`) | – | 5 | L84; 8.29 |
| Records an actor needs before an AdvAp report (hardcoded, `sim/src/m3c.jl`) | – | 5 | L161; 8.38 |
| Window of other actors' errors an AdvAp audit compares with (hardcoded, `sim/src/m3c.jl`) | – | max(`track_window`, 20) | L161; 8.38 |
| Priority tier schedules (U, H, N; six tiers each) | 0.8, 0.6, 0.4, 0.25, 0.15, 0.05; novelty trivial 0 | 8.129 (governed; may be governed per domain, `tiered_value(...; su, sh, sn)`); L57–L60; Lean `tierScheduleU_ref`, `tierScheduleH_ref`, `tierScheduleN_ref` (canonical `defaultSchedule`) |
| Copy detection: variance of standardised differences below which a pair is one source (chains: 0.2 of independent noise over ≥ 20 readings; ballots: 0.2 of the median pair, over ≥ 20, off by default) | 0.2 | 8.111, 8.121; Lean `copies_ref` |
| Shared-error copy detection for ballots: share of shared errors among outcomes where either erred (floor; margin over the median pair; minimum outcomes) | 0.9; 0.3; 10 | 8.121; Lean `coerror_copy_ref` |
| Meta-level compounding (bell curve over levels): amplitude; peak level; width in levels | 1; 2; 1 | 8.131 (author: governed, discovery needed); Lean `meta_multiplier_ref` |

Learned effects (8.209, 8.210; `LearnedParams` in `sim/src/learned.jl`; P85, P87): `lineage_cap` 400 ancestor records a variant is priced from under `lineage = :parent` (placeholder, about twice the records a group needs; 100 failed in P87), `variant` 8 executions before a maker's variant (a property of the makers, not yet swept), `variant_shift` 0 or 0.3 σ_y (a property of the world), `relabel` a pure rename that touches no id; `n_start` 20 records before a technique is assessed (and `group_verdict`'s `min_records`, `subgroup_peel`'s `min_group`; placeholder, no source), `rec_cap` 2,000 records kept per technique (placeholder, bounds memory; the oldest rows are lost, counts and pooled sums stay), `retest` 0.1 share of held-out beings kept in the plan so a refused group stays measured (8.206 placeholder), `hb` 0.1 harm boundary (8.205 placeholder), `z` 2, `being_min` 10 records per being for `unresolved_harm`, `max_groups` 4, `prior_mean` 0.2 (what a model expects of a technique with no record anywhere: an optimistic starting guess, not the typical effect: the back-test on seven held-out registries gives 0.075 σ_y, `docs/CALIBRATION.md` 3.12a; a lower value is to be tried in threshold tuning; a prior of 0 admits nothing and stalls the coupled world). Properties of the world, not thresholds: `n_traits` 3, `trait_p` 0.3, `n_tech` 2 per (proposer, leaf), `tech_sd` 0.3 σ_y, `p_mod` (swept 0, 0.2, 0.4; no default source), `delta` 0.3 σ_y (swept to 1.2 for the sign-reversing arm), with σ_y = 1 (the level SD of the toy).
Lineage by fingerprint (8.214): `match_min` 0.25, the resemblance from which an earlier id is an ancestor (placeholder, above chance overlap; not swept), `lineage_weight` `:distance` (8.212; `:whole` is the control). Toy and noise, not thresholds: `fp_noise` 0.05 (each part of a composition misread when first observed, its own stream; range 0 to 0.3, not swept).

### Ghost audit

Every scalar a rule or world uses is named: a governed threshold (above), a world parameter or noise
(below), or one of the constants here, which are definitions or numerics rather than choices. Audited
over `sim/src` and `BenefutureReference` (author ruling: an unnamed scalar is a ghost in the system).

| Constant | Where | Why it is not a threshold |
|---|---|---|
| 0.5 | coin toss, a tie counting half, an average of two | definition (no information) |
| 0.25 | Brier normaliser in accuracy | definition (the coin toss's Brier score) |
| +1, +2 | rights and wrongs in a record's credence | Laplace's uniform prior |
| erf coefficients | `normal_cdf_ref` | Abramowitz and Stegun 7.1.26, numerical |
| 1e-9, 1e-12, 1e12, 1e300, 0.999999 | comparisons, empty standard errors, clamps | numerical tolerances and sentinels |
| 40 half-lives | records skipped by time-decayed accuracy | numerical (weights under 1e-12) |
| 10^6, 1000k | identifiers of challengers | identifiers |
| 62, 64 | coalition masks | integer width |
| `passing = 4` | M0 | index of passing harm in `HARM_SCHEDULE` |
| Marsaglia–Tsang 1/3, 9, 1/2; σ²/2 | Gamma sampler; log-normal of mean 1 | definitions of the distributions |
| Hoeffding's 2 n / δ and 2 ε² | `shapley_sample_count_ref` | the bound itself (ε, δ are governed) |
| 1.96 | `ci95` (analysis helper) | reporting only; claims use the significance rule's z |

Resolved (lifted into governed parameter defaults from `bootstrap_params()`):
Ha_wt's κ = ½ and q = 1.5 and `HARM_SCHEDULE` (via `HaWt_params_ref`), Fr's confidence bar 0.9 and
severity multipliers 1000/100/10/1/0.5 (`fr_permissible_params_ref`).

### Status-quo baseline parameters (R6)

Parameters of the status-quo institutional baseline (`StatusQuoParams` in `sim/src/status_quo.jl`), calibrated against empirical findings in `docs/CALIBRATION.md` §9 (R6; BACKPROPAGATION 8.92).

| Parameter | Default | Represents; target | Source (confidence) |
|---|---|---|---|
| `crisis_hazard`, `crisis_depth`, `crisis_recovery` | 0.003, 0.15, 36 | Systemic banking/financial crisis monthly probability ($p_{\text{step}} = 1 - (1 - 0.035)^{1/12} \approx 0.003$), peak-to-trough output drop (0.09–0.25), and recovery time (24–48 steps) | Reinhart & Rogoff 2009 [RR09a, RR09b]; Laeven & Valencia 2013, 2020 [LV13, LV20] (high) |
| `credit_window`, `credit_elasticity`, `bust_contraction`, `bust_threshold` | 60, 0.20, 0.25, 0.10 | 5-year rolling output window ($n_y = 12$, 60 monthly steps), credit multiplier elasticity on recent growth ($\eta = 0.20$), bust contraction ($c_{\text{bust}} = 0.25$), and credit gap trigger (+10 pp) | Schularick & Taylor 2012 [ST12]; Jordà, Schularick & Taylor 2013 [JST13]; Borio & Lowe 2002 [BL02]; Drehmann et al. 2011 [DBT11] (high) |
| `reg_drift`, `leniency_factor` | 0.003, 0.50 | Regulatory capture drift rate toward incumbent preferences ($\delta_{\text{step}} = 0.003$ per monthly step) and audit scrutiny discount on captured firms | Stigler 1971 [STI71]; Dal Bó 2006 [DAL06]; Lucca, Seru & Trebbi 2014 [LST14]; Blanes i Vidal et al. 2012 [BVF12] (high) |
| `delegation_cap`, `base_weight`, `expertise_weight` | 1.0, 1.0, 0.0 | One-person-one-vote equal weight with uncapped delegation ($N_{\text{eff}} \approx 2.5$–$5.5$) without expertise weighting | Laakso & Taagepera 1979 [LT79]; Taagepera & Shugart 1989 [TS89]; Kling et al. 2015 [KLI15]; Fritsch et al. 2024 [FMW24] (very high) |
| `restraint_term`, `restraint_term_cap` | 6, 60 months | P107. A conviction bars the actor's proposals in one domain for the term; each earlier conviction there lengthens it (`term / 0.7^k`, `sanction_restraint_decay`, the rehabilitative share of `rehabilitate_restraint_ref`), up to the cap. **Judged, untested**: no source; to be calibrated against disqualification and suspension terms. |
| `p_detect_step`, `enforcement_lag` | 0.015, 24 | Misconduct detection probability per monthly step ($p_{\text{detect, step}} \approx 0.015$) and legal/enforcement delay before clawbacks or penalties take effect (18–36 steps, median 24 steps) | Dyck, Morse & Zingales 2010, 2023 [DMZ10, DMZ23]; Bryant & Eckard 1991 [BE91]; Karpoff, Lee & Martin 2008 [KLM08] (high) |
| `memory_window`, `accuracy_rule`, `escrow`, `single_currency` | 100, `:window`, 0.50, true | Flat rectangular sliding window dropping records older than 100 monthly steps (~8.3 years), fixed escrow without credence pricing, and single fiat currency | 15 U.S.C. § 1681c; Musto 2004 [MUS04]; Dobbie, Goldsmith-Pinkham, Mahoney & Song 2020 [DGMS20] (very high) |
| `cap_unprovable` | 0.35 | Cap on the truth level of a claim not meaningfully and practically falsifiable now (hypothesis or opinion), whatever the experts' consensus (`ih_truth_level_ref`, `L134` Categorize, 8.168). Placeholder, no institutional analogue; probe `P52` uses it, the full world has not swept it |
| `restraint_bar`, `restraint_kappa`, `restraint_audit_floor`, `restraint_dur_scale` | 0.8, 1.0, 0.05, 5 | Audit of forcible restraint (`restraint_audit_prob_ref`, `credence_restraint_liability_ref`; `L120`, `L121`; author ruling 8.169). Bar: restraint burden (severity times one plus duration over scale) at and above which the audit is certain and precedes the restraint. Kappa: liability weight on the enforcer of an overturned restraint; default 1.0 is liability equal to the cost imposed (proportionality), not tuned: the sweep (`sim/battery/restraint_balance.jl`, results `sim/battery/results/restraint_balance.txt`) is monotone over 0 to 8 at audit accuracy 0.8, 0.9 and 0.97 with no interior optimum, so the default stays at proportional cost recovery until the missed-harm side is measured. Floor: audit probability of the lightest restraint. Duration scale: restraint steps over which burden doubles. |

Inert thresholds (wide sweep, 2026-11-15; `docs/BACKPROPAGATION.md`, "Threshold sensitivity, wide sweep"): in the economy battery's world `model_z`, `ratchet_horizon`, `min_records` and `actor_min_records` change nothing even at extremes (`model_z` 0 to 30, `ratchet_horizon` 1 to 300, `min_records` 1 to 300, `actor_min_records` 1 to 200), and `adv_z` changes nothing from 0 to 8. Reasons: `model_z` and `ratchet_horizon` act only on pools of several models (`p_new_model = 0` gives one-model pools, below `ratchet_k` = 3); `min_records` acts only on novel domains and the convergence gate (none here); `actor_min_records` only moves a quote's credence, which only feeds an affordability test that never decides differently; `adv_z` sits inside a gap between honest and deceiving audit statistics. Follow-up active-world probes (`sim/test/probe_tests.jl`) verify `z = 3.0` actuation for all five, and running `julia --project=sim sim/battery/thresholds.jl --world=active` (`sim/battery/results/thresholds_active.md`) confirms 0 of 46 arms flagged with defaults standing.

Morality and B25 (W8, 8.187; `P73`): governed thresholds `eos_window` 8 (steps of own future income an agent weighs, source: M8's `horizon_window`), `defect_caught` 0.8 (the chance an agent believes a defection is caught, lead [P]), `coupling_rate` 0.1 and `coupling_decay` 0.02 per step ([CONJ]: the speculated extended-self graph, lead [P], 8.186 (1)). World parameters, not thresholds: `deaths`, `opportunists` (immediate defection gain, in currency units), `defect_deceit` 0.6, `defect_harm` (harm a defection does to those coupled, the agent's estimate). Noise: `eos_σ` 0 by default, own stream `:eos`, range 0 to 20 per cent of the income scale to explore.
Non-members and external harm response (W11/R2, 8.186(2), 8.188, 8.197; Lean `ehr_reparable_response_ref`; `P74`, `P77`): governed here: `ehr_alpha` 0.04 (forgiveness per unit of positive score), `ehr_delta` 0.01 (overreaction per unit of negative score), `ehr_margin` 0.5 (overreaction share of the harm), source: `M8EhrParams` defaults (L118 [R]; no institutional analogue for the weights, swept in `P31`), and `nonmember_min_standing` `0.5` (`record_standing` threshold when `nonmember_pricing = true`); the reparable cap is `repair_efficiency` times the measured harm (an existing world parameter). `observe_nonmembers` and `nonmember_pricing` are active in `:bf` (`long_horizon.jl`, `coupled_map.jl`: `8.186(2)` & `8.201` `P78`, cutting `offshore_harm` `79.3%` at `offshore_chance = 0.4` while bit-identical via `isequal` when idle), false in the bare world and the status quo; `offshore_adaptive = false`, `nonmember_pricing = false` (bare `M3cParams`), and `offshore_farm = 0` remain opt-in `R2` (`8.197`, `P77`) controls (`m1_t1.json` default traces bit-identical). Parsimony audit (introduced, candidate for removal): the `offshore` adversary and the non-member score `(nonmember_pos, nonmember_neg)` are the only additions; attribution reuses `examine!` (the member stays the cause when its transaction is observed), insurance reuses `insure!`, response reuses the Lean EHR rule plus a one-line cap, and counterparty pricing reuses `record_standing` (`offshore_refused`). No currency, ledger row or base vote exists for a non-member. Gaming: (1) offshore routing (a member has a non-member carry the harmful part to dodge attribution and save cost): red on the unobserved baseline (`offshore_member == 0`, the evader's balance not below an honest agent's), closed by observing the transaction (`offshore_member == offshore`), shrunk dynamically by `offshore_adaptive`, and prevented ex ante by `nonmember_pricing`; a miss chance `nonmember_miss` leaves a measured residue. (2) Scoring a non-member harmless by feeding it cheap positive transactions raises its `re_pos` and so its forgiveness `p_F` and standing: tested as M6 exploit via `offshore_farm = 60` (`+823.86 ± 55.24` harm, `+23.06 ± 1.71` admissions, `z > 13` in `m6_attacks_tests.jl`, `P77`).
Privacy tiers (W12/R3, 8.186 (3), 8.190, 8.192, 8.195; Lean `access_tier_ref`, `tier_view_sigma_ref`; `P75`): `:bf` builders (`long_horizon.jl`, `coupled_map.jl`) use governed thresholds `tier_thresholds` `[0.75, 0.90]` (calibrated from `[0.9, 0.97]` placeholder after `8.192` sweep and `8.195` `n = 48` precision check clearing all 5 equivalence margins and keeping `96.9%` of deceitful slots in tier 1) and `tier_σ` `[0.3, 0.15, 0]` (noise of a tier's view of the levels, tier 1 first; tier 1 as noisy as the entity's own view `CALIBRATED.view_σ`, top tier exact: institutional analogue, tiered statistical-disclosure access). Off by default in bare `M3cParams` (`tier_σ` empty). Noise: stream `:privacy`, one release per tier per step (none drawn at `σ = 0` or with tiers off), range 0 to 0.5; read only when `g_screen` is not `:pooled`.
Newborn base vote (W6n, 8.186 (4), 8.191; Lean `newborn_base_vote_ref`; `P76`): governed thresholds `newborn_min` 0.1 (minimum graded personhood of a newborn; lead [P], 8.186 (4) says only "the minimum") and `newborn_maturity` 40 steps (steps from entry to full personhood; the toy's step is not a human year, to be scaled to the population's unit). Off by default (`newborn_vote = false`: an entrant carries a full vote). No noise parameter (the rule is deterministic in age).

Refused proposals are counted by cause in the trace (`econ_trace.refusals`; 8.238, probe `P100`): `own_g` (the proposer's own G),
`price`, `resources`, `admin` (a pooled screen), `lot`, `spend_cut`, `harm_bound`, `verdict` (a restraint a judicial panel decided),
`legacy_screen` (the status-quo funder's threshold, used by the `:bf` world while its models are immature, 8.136) and `no_model`.
Counting draws no random number. The unified `:bf` world refuses by `own_g`, `price`, `resources`, `legacy_screen` and, where
panels exist, `verdict`; freedom's harm gate comes with UW13 stage 2.

## Noise

Every step that can go wrong in reality has a noise parameter, drawn from its own random stream
so that turning one off changes nothing else. The body (`P108`, `P109`): `:body_intake`, `:body_frail`, `:body_age`, and the draw of a hunger death, `:body_death` (sections above). Learning (`run_learning`, `P98`): the draw of each lesson's teacher (`:uw13_teacher`), working contacts (`:uw13_work`, Poisson), finds, who makes them and whether they can be taught (`:uw13_find`), deaths, births and the child's make-up (`:uw13_death`, `:uw13_birth`, `:uw13_inherit`), and the starting ages and levels (`:uw13_age`, `:uw13_start`); levels are read exactly, which is a toy assumption to be removed in stage 2. Births with no upfront escrow (8.217): the logged care reading (`pop_care_meas_σ` 0.05) and the measured growth of a stage (`pop_growth_σ` 0.1), stream `:pop_stage`, both untested, range 0 to 0.3. Missed observation of a transaction with a non-member (`nonmember_miss`, stream `:nonmember`, W11 8.188; default 0.05 in `:bf`, range 0 to 0.5; drawn only when a member routes offshore). The Administration's own view of the levels (`admin_view_σ`, stream `:admin_view`, W7c 8.182; default `CALIBRATED.view_σ` 0.3 in `:bf`, 0 in the status quo, range 0 to 0.5) is one such. Nothing is perfect (author ruling 8.33): defaults are Learned effects (8.209): the technique's unexplained individual spread `tech_sd` (stream `:lw_spec` for the spec, the world's plan stream for the draw, 0.3 σ_y, range 0 to 0.4), the technique drawn per proposal (`:lw_pick`), the traits (`:lw_trait`, per being) and the re-test draw (`:lw_retest`); the records carry the markers' own noise (`marker_σ` 0.3), whose range is the sensitivity check on how fast groups are found.
mildly imperfect, and exact worlds appear only as limiting cases in tests (`LEGACY` in
`sim/test/legacy.jl`: the pre-calibration values, passed by tests that isolate a mechanism or pin a
designed scenario). Model error is relative to the domain's natural spread of outcomes. The
failure-boundary batteries sweep these ranges, Gaussian-ish (typical worlds dominate, extremes are
rare but present).

**Calibration (author note 8.63; `docs/CALIBRATION.md`, the one place to read sources and confidence).**
Each figure has a class. *Invariant* (human or physical nature: perception and judgement noise,
skill dispersion, coding noise, hazard tails, learning): the default is the mildly imperfect end of
its realistic range, and where the table gives a distribution shape it is a world option, on by
default, with the old shape kept as a limiting case. *Institution-dependent* (vigilance, diligence,
audit and reporting rates, delegation, research share, accounting practice, deceit prevalence): never
a default, since in Benefuture these should emerge from its incentives; each is swept from the
Benefuture-plausible value (severity 0) to today's status quo (severity 1), and its placeholder
default is not a claim. *Mixed*: the invariant part is the default, the institutional part swept.
Governed thresholds are untouched. The defaults live in one place, `CALIBRATED`
(`sim/src/calibration.jl`); the batteries' severity 0 is the low end of each factor's proposed range
and severity 1 its realistic bad end (stress rays beyond; CALIBRATION section 7), so far worse than
the top of a range (models carrying nothing beyond the base rate, 1.0) is outside it. The earlier
ranges, first guesses with the top at the edge of a functional domain (0.75), were too narrow: the
realistic social-science leaf model sits at 0.7 and the realistic bad end of the battery at 0.9.
Shapes added: Pareto event sizes for random hazards and side effects (`pareto_median1`: median 1,
exponent 2, capped at `hazard_cap`) with log-normal scatter across beings, log-normal skills
(`draw_skills`: median 0.6 in the worked domains, log-SD 0.3; a Pareto tail option for research),
mean-one log-normal learner reception and teacher multipliers (`lognormal_mean1`). `CALIBRATED`
also records the remaining invariant defaults (`regen_σ = 0.3`, `view_σ = 0.3`, `pred_σ = 0.3`,
`research_σ = 1.0`, `research_gain = 2.0`, `birth_pred_σ = 0.5`, `touch = (0.01, 0.3)`, `shift = 0.2`,
`bind_miss = 0.05`); `run_m7` and `run_births` take `view_σ`, `pred_σ`, `research_σ`, `research_gain`
and `birth_pred_σ` from `CALIBRATED` by default, while `ToyParams` keeps its controlled-world `(0.05, 0.3)`
and `0.5` defaults for legacy M0–M3 tests. Not applied: the heavy-tailed shape of effects
across beings in `ToyParams.spread` (the source measures sites, not beings).

IH claims world (`run_ih_claims`, `P52`): `expert_σ` (0.15, noise of an expert's output), `frac_biased` (1/3, experts following the shared bias on checkable claims) and `bias_strength` (0.8, the echo on unfalsifiable claims) are properties of the world, each on its own random stream (`:expert_noise`, `:skill`, `:truth`); ranges to explore: `expert_σ` 0.05-0.4, `frac_biased` 0-0.6. All are placeholders without calibration data (`docs/CALIBRATION.md` has none for expert herding on unfalsifiable claims).

Parsimony audit, `run_ih_claims` (introduced, candidate for removal): a standalone claim stream with experts, not yet the network of `run_m8_truth` nor M5 or M3c. It reuses `chain_truth_level`'s clamp convention and the records rule (hits over seen), and adds only `ih_truth_level_ref`. Gaming: a claimant who frames a checkable claim as unprovable dodges records but is capped at `cap_unprovable`, so the framing costs influence; one who frames an unfalsifiable claim as provable borrows credence, which the first resolved outcome after an infrastructure event removes from the class's `Mem` score. Plausible exploit for M6: relabelling at scale to pull the class record down.

Parsimony audit, `run_ih_world` (introduced glue, candidate for removal): no rule in Julia; every rule is an existing reference function (`ih_truth_level`, `source_weight`, M5, M3c, the two M8 worlds). The glue is world wiring: (1) `_with_fields` copies a params struct with overrides; (2) the shared network's two M8 runs use the society's size and colluders, and `false_adoption` becomes `advice_defer` (8.63); (3) one M5 decision per claim, with the claim in the shared bias's frame (an unfalsifiable claim is perceived as the bias side by everyone, and carries no record); (4) experts' outputs are the sign of the domain's top readers' post-deliberation readings; (5) `accidental_harm` normalised to a share of maximum access risk, times `p_side_scale` (0.3, world), becomes `p_side`; decision accuracy becomes `p_informed`. Regimes: the default (`signal_σ` 2, accurate voters) was fixed before measuring; the noisy regime (`signal_σ` 20, P51's limiting case) was stated as a second regime before the 16-seed run, both reported. Gaming: a colluder bloc publishing the shared bias on checkable claims is weighed down by its record (IH) and by the audit of tags; framing a claim as unfalsifiable caps it at `cap_unprovable` (earlier note); inflating `false_adoption` is not possible from inside (it is measured on the network); a source farming accuracy on easy checkable claims to carry weight onto unfalsifiable ones is bounded by the cap but is a plausible M6 test.

Parsimony audit, extremists in `run_ih_world` (introduced glue, candidate for removal; `P54`): no rule in Julia. Extremists are one more fixed-side bloc, added to the existing colluders (M5 spreads, tags and weighs them), so no spread mechanism is new; the glue is (1) which people are extremists (`extremist_frac`, a world parameter, own random stream), (2) their stated confidence on the claim's experts (`ext_conf`, world), (3) the chance a checkable claim is framed as unfalsifiable (`reframe`, world; not once infrastructure exists), (4) `unprovable_to_econ`: the mean wrong-side weight on unprovable claims is added to the accidental-hazard risk behind `p_side` (existing M3c input; 1.0, 0 turns it off). Reported: `ext_influence`, `ext_influence_unprovable_peak`, `wrong_unprovable_weight`. Gaming: reframing a checkable claim as unfalsifiable dodges records but is capped at `cap_unprovable`, and costs the extremists the checks that would have shown them right; flooding (more extremist voices) raises their weighted share only through record weights, which wrong checkable outcomes lower, and the cap bounds an unprovable claim's influence whatever the share; extremists that farm accuracy on easy claims to carry weight onto unfalsifiable ones remain an M6 test. Sanctioning speech is not modelled (ruling 8.166). The governed threshold is `cap_unprovable` (already listed); the new knobs are world parameters.

Parsimony audit, the unified world, phase A (introduced glue, candidate for removal; `P56`, `sim/src/unified.jl`): no rule in Julia. Everything the world decides is an existing reference function (`ih_truth_level`, `source_weight`, `heard_weights`, M5, M3c, `run_m8_truth`, `count_once`). Introduced: (1) `TrustNetwork` (a world property: planted communities with homophily, persistent contacts) replacing the earlier per-claim random contacts and the IH full map; (2) per-voter rumour exposure (`voter_rumour_defer`: `run_m8_truth` at the echoes among a voter's own contacts, cached per echo count) replacing one number for the society; (3) `run_ih_world(network = ...)` and `run_coupled(unified = ...)` wiring (the adoption vote, claims and economy share the network, colluders and records of the claims; the claims' wrong-side weight and accuracy become the economy's `p_side` and `p_informed` as in `run_ih_world`); (4) measurement, not rule: `cluster_hierarchy` (agglomeration by modularity gain) and `attention_normalise` read nested clusters from measured interaction, `adjusted_rand_index` judges recovery against the planted labels, `cluster_readings` reads per-cluster outcomes. No native mechanism reads structure from interaction, so (4) is introduced; it becomes a Lean reference function with one export when phase B lets clusters decide (8.174). Gaming review: interaction is what listeners gave sources (outputs), never a source's own claim of being heard; a clique praising itself loudly would swamp an unbounded interaction measure (probe counterexample: honest recovery falls below the bar), so each listener's attention is normalised to one unit and the clique remains an island that merges into no community; a hub everyone hears leaves the honest recovery intact. Remaining exploit (ties to 8.72 entry binding): sybils that real listeners hear can buy interaction, since listeners weigh sources by record, so a sybil's weight is the novelty chance until it earns a record, and new identities enter through binding, so steering clusters needs listeners and records, not forged edges; an M6 attack test with sybils admitted by binding is phase B. Noise: the network draws on its own stream (`:trust_network`); rumour noise is `run_m8_truth`'s. Governed thresholds: none added (levels are descriptive: best partition, twice as fine, half as coarse, one).

Parsimony audit, the unified world, phase B (`P59`, `sim/src/fractal.jl`): the one new rule is the divergence weight (Lean `divergence_weight_ref`, seven theorems, export, wrapper, differential): no native function scales a novelty bonus by uncertainty and severity (M5's `novelty_bonus` is a constant). Everything else reuses: scope is `deciding_scope` (8.150), the departure rule is M5's (a reading within the bonus less the conviction margin of the alternative, 8.42.3), comparisons are `select_candidate` (t-inflated for few records), currency is minted and burnt by outcomes and moved by transfers (no new currency; a cluster's reserve is an ordinary balance). Introduced glue, candidates for removal: (1) the account tree (a child's reserve is a `budget_frac` share of its parent's by size); (2) per-class record keeping (paired contrasts, baseline comparisons); (3) the impact profile (origin cluster bears `1 - spill`) and the readings' shared `bias`, world properties; (4) the tally is a sum of impact-weighted readings, not M5's ballots. Gaming review: (a) impact misreporting to pick a favourable scope: impact is measured per member from outcomes (here the world's profile), never stated by the proposer, and `deciding_scope` escalates when impact spills beyond the cluster, so understating spillover buys a decision no cheaper than the outside would give (M6 attack test with a proposer-reported profile is open); (b) splitting clusters to farm novelty bonuses: pay is per member that departs, and the total per decision is at most `weight * bonus_max * severity * members` however many siblings (probe: fine and coarse hierarchies both within the pool); (c) parent budget raids: a child's allowance is a share of its parent's so the children sum within it, a bonus the deciding cluster cannot afford is refused and recorded in `degraded` (`:novelty_bonus`, `:reserve_exhausted`), balances never go negative and the ledger identity holds; (d) lock-in: a verdict on few records takes Student-t inflated z. Noise: the world's draws (`:fractal_world`) are one stream per seed shared by every arm (common random numbers): readings, outcomes' noise, period shock. Governed thresholds added (defaults, source: lead [P], 8.174): `share_min` 0.8 (subsidiarity, 8.150), `bonus_max` 1.5 and `conviction` 0.5 (novelty bonus in units of severity, the M5 rule), `severity_slope` 2.0 (divergence is zero from severity 0.5), `trial_z` 2.0 (the corpus' significance rule), `budget_frac` 0.5 (the share of a parent's reserve delegated to its children), `min_records` 3. Not fed into `run_coupled`'s economy or Goal pattern (like the identity layer).

Parsimony audit, the unified world, phase C (`P60`, `sim/src/unified.jl`, `sim/src/m3c.jl`): no new rule. The currency ceiling reuses the economy's accumulation allowance and overflow skim (one new world field, `M3cParams.allowance`, per-agent scale on `overflow_base * base_share`, default ones, read live and updated by `run_coupled` at epoch ends; the skimmed excess already goes to the commons `reinvested`, so the ledger identity needs nothing new); the fractal run's root reserve is a share of that commons (`draw_frac`, `unified_fractal_epoch!`), no new currency; beings are linked to agents by a ring (`agent_of_being`, a world property) so cluster readings of understanding and happiness read the trace's `being_u`, `being_h`. Introduced: the mapping of newcomers and sybils onto trailing economy agents, the live allowance vector, `draw_frac` and `decisions_per_epoch`; candidates for removal once the identity layer's agents are born in the economy itself. Gaming: a sybil cannot lift its ceiling by being an agent (confidence comes from attestations of distinct clusters); a skim only returns excess to the commons, so no one is denied basic sustenance; drawing the commons into the fractal run cannot exceed it (`drawn <= commons`, structural test). Governed thresholds: `draw_frac` 0.5 [P], pending author review. Noise: none added.

Parsimony audit, G per entity in the economy (W7, `P67`, 8.180; `sim/src/m3c.jl`): no new rule and no Lean function: the screen is `choose` (Lean `g_choose`) called on a proposer's own noisy view instead of on the pooled state with the step's pending effects; the new world fields are `g_screen` (`:pooled` default, `:entity`, `:both`) and `g_view_σ`. Natives checked first for the double-spend of floor headroom by concurrent plans: the budget (`balance >= cost`) and the capacity (`available`) bound money and resources, not headroom on a floor; harm burns the proposers' currency (L99) and the next step's G reads the damaged levels, which makes the breach a one-step transient, not a native prevention. Measured instrumentation, not a mechanism: `joint_checked` and `joint_breached` count steps with two or more accepted transactions and those whose summed accepted predicted effect G itself would refuse (structurally 0 under `:pooled` and `:both`). Result: 0.4% of such steps in the crowded probe world (5 of 1156, interval 0.2% to 1.0%) and 3.3% in the composed world at the calibrated view noise 0.3 (107 of 3202, 2.8% to 4.0%); the Goal pattern shows no regression (32 paired seeds by `seeds_until_stable`: floors gain entity minus pooled +0.04, se 1.0, equivalent within 3 of about 100; worst drop +0.09, equivalent within 1.0; medians -0.05, se 0.9, not significant), so `:entity` is on in the `:bf` builders (8.171 5 condition met); the earlier prediction that per-entity G would raise floor-fall steps by 25% was missed (+15%, z 2.1, not significant). Gaming: splitting one harmful plan across several entities so each passes its own screen is the double-spend itself; the aggregate is measured from outcomes (`joint_breached`), harm burns the proposers' currency, and the pooled screen is kept (`:both`) as the Administration's check; an entity shading its own view to pass a plan is not possible from inside (the view noise is the world's, own stream `:g_view`, not the entity's), and the outcome is measured afterwards regardless; plausible M6 test: coordinated plan-splitting by colluders with `:entity` against `:both`, not yet built. Noise: `g_view_σ` (an entity's view of each being's level, on top of the measurement noise `marker_σ`; default `CALIBRATED.view_σ` 0.3 in `:bf`, as M7's entities; range 0.05 to 0.3 to explore, 0 in the status quo), own stream `:g_view`, drawn once per entity per step and only when `g_screen` is not `:pooled`. W7c (8.182, `P71`): the pooled screen is now the Administration run as an entity, with `admin_view_σ` (its reading of the levels plus everyone's pending effects; default `CALIBRATED.view_σ` 0.3 in `:bf`, range 0 to 0.5 swept, 0 = the omniscient limiting case and the status quo; own stream `:admin_view`, one draw per being per step, none at 0); natives: it is the same `choose` on a noisy view, one entity, no new rule and no threshold; the omniscient pooled check is removed from `:bf` and remains only as a limiting case, a removal candidate. Gaming: see 8.182 (the view is the world's noise; colluders cannot read its stream; a captured Administration is the M6 capture case). Governed thresholds: none added (`g_screen` is a configuration, `g_view_σ` a world property). W7b (8.181, `P68`): the plan-splitting attack adds two adversary world fields, `splitters` and `split_frac` (properties of the attacker, not thresholds; default no attack), wired in `run_m3c` where plans are drawn; no rule.

Parsimony audit, entry-point identity binding (`P57`, `sim/src/identity.jl`): the rule is new in Lean (`identity_confidence_ref`: no existing function turns attestations into a confidence; `binding_admits_ref` and `binding_admits_weighted_ref` read per-cluster confidences and stay for the quorum). Introduced, candidates for removal: the world (members, entrants, sybils, who hears and vouches for whom), the weighting of the attention matrix by source confidence, the ballot weight and currency ceiling readings. Attestation records (lead decision on 8.72, 8.170, P58) reuse the existing class-balanced attestation skill (`class_balanced_skill`) and add no Lean rule: a vouch is a claim with an outcome, audits score its attesters on the confidence they stated, and their vouching scales by the record within `[record_floor, 1]`; the audit itself, the record bookkeeping and `identity_ballots` are introduced glue, candidates for removal. Toy assumptions: the layer feeds the adoption vote (`identity_ballots`: bound newcomers vote by merit, sybils against it, at a member's mean ballot times their ballot weight) and, with `UnifiedParams(economy = true)` (phase C, `P60`), the currency ceiling scales the trailing economy agents' live accumulation allowance (`M3cParams.allowance`); each attester vouches for a subject once; records neither decay nor repair; the audit is an independent per-identity chance. Gaming review: a vouching ring weighs by its members' own confidence, which starts at 0, so it bootstraps nothing alone (structural at `p_dupe` 0), and a same-cluster ring counts `disc` less per member; participation farming earns nothing without attestation (Lean `participation_alone_earns_nothing`); cluster farming (`farm_clusters`: sybils vouching in distinct clusters to look independent) is tested in P58: the farmed ring's attesters weigh by their own confidence and record, so it is cut (10 of 16 seeds at or below 0.05 ballot share, the 0.8 prediction missed). Finding: when real listeners can be fooled at 2% per step, duped vouches from several clusters seed the ring and the sybils reach confidence 0.6 to 0.84 within 30 steps (vote share 0.10 to 0.16 against 0.167 unbound); at 0.2% to 0.5% per step the share is 0.00 to 0.08. A phase transition in listener gullibility, so entry binding alone does not bound the army when listeners are fooled; remedy built and measured (P58): attesters carry liability through their attestation record, ballot share falls from 0.167 to 0.00 to 0.01 at 2% fooling; still to test: rate-limiting vouches per attester, record repair.

Parsimony audit, restraint by judicial panels (introduced glue, candidate for removal; 8.169 rebuilt on 8.170): two new reference rules (`restraint_balance_flawed_ref`, the alarm predicate over audited findings, and `panel_voice_ref`, the minority uplift), because no native rule flags a justice process whose false restraints reach its true ones or raises a minority voice; everything else is reused: M5's `cfd_ballot_weight_ref` (`VW x calibration x logit`), `credence_accuracy_ref` (PrAcc of an expert's audited record), `credence_restraint_liability_ref` (applied to the expert's stated confidence in guilt; 8.169 iii charged the enforcer and is withdrawn), `restraint_audit_prob_ref`, `false_restraint_liability_ref` (execution excess), `report_penalty_ref` (frivolous challenges) and AdvAp's `audit_cost` and the RA `ra_domain_audit` path. Introduced in the world, not rules: the panel draw, the shared evidence signal and the per-expert ledgers. Governed thresholds (default, source): `panel_size` 5 (judicial panel; toy), `panel_minority_weight` 1.5 (minority uplift, `L115`; toy), `restraint_recursion_budget` 1 recursive audit per step (AdvAp budget, 8.170 d; toy), `restraint_alarm_ratio` 1.0 (false at or above true, 8.170 e), `restraint_alarm_z` 1.0 (confidence, in standard errors, at which the audited false share's Wilson lower bound must exceed the bar `ratio / (1 + ratio)`; Lean `restraint_alarm_interval_ref`, ruling 8.175 (1); z = 1 chosen because z = 2 loses power under capture: captured to guilt 11 / 21 / 13 of 24 at z = 2 / z = 1 / the old fixed count, captured to acquit 2 / 14 / 19, partial capture 0 / 5 / 0, nominal 0 / 0 / 0 and with acquittal audits 0 / 1 / 0), `restraint_alarm_min` 0 audited findings (was 6; the interval alone judges small samples, still governed), `acquittal_audit_rate` 0.25 (random audit probability of an acquittal, 8.173, `L117`/`L121`; toy, chosen a priori so a captured panel's acquittals reach `restraint_alarm_min` within a run, not tuned afterwards; flag `acquittal_audit` off by default so earlier results repeat), `excess_tol` 0.1 (execution excess an audit tolerates; toy), `restraint_bar`, `restraint_audit_floor`, `restraint_dur_scale`, `restraint_kappa` (as in 8.169), `frivolous_threshold` (AdvAp). World properties (not thresholds): `judges` (evidence-reading noise per expert, skills vary), `judge_bias` (capture, a log-odds shift towards guilt; the counterexample lever), `judge_cluster`, `evidence_sep`, `evidence_noise` (own stream `:judges`), `false_accusation_rate`, `enforcer_excess` (extra severity per enforcing entity beyond the verdict; own stream `:enforcers`), `restraint_challenge` (chance the losing side challenges a finding), `restraint_audit_cap`, `restraint_audit_acc` (audit noise), `false_restraint_severity`, `false_restraint_harm`, `enforcer_liability_scale` (reputation weight `exp(-L / scale)` of an expert and the reining-in of an enforcer). Out of capacity: above-bar restraint waits for its audit, below-bar proceeds and is audited later, each logged as `degraded` ("restraint audit"); an exhausted recursion budget leaves the last finding standing, logged "restraint audit recursion"; the alarm is logged once as "restraint justice" and recorded as `restraint_alarm_step`. `run_m8_enforcement` keeps the shared audit rule (8.169). Gaming: (1) panel capture: experts shifted towards guilt (`judge_bias`) raise false restraints; counters are the minority uplift, record calibration (a captured expert's PrAcc falls with each overturned verdict) and the alarm, measured in the probe and battery (alarm 24 of 24 captured seeds, one false alarm in 24 nominal); the residual of a fully captured panel that acquits everything is closed by acquittal audits (8.173, alarm 21 of 24 captured seeds against 0 before; with one honest minority expert it fires in only 3 of 8); (2) collusion of experts with an enforcer: a convicting panel and an enforcer who executes with excess, with an audit that upholds both; counter is the audit of auditors (AdvAp recount) and track records, a plausible M6 test, not yet built; (3) challenge flooding (victims included, 8.173: a victim contesting every acquittal finding triggers recursive audits; same budget cap, refusals logged, repeats above `frivolous_threshold` charged to the victims' side; probe: recursion within 80 audits at budget 1, challengers charged; no reward for a winning victim is modelled): contesting every finding triggers recursive audits; the per-step budget caps the spend, refusals are logged loudly, and unfounded challenges above `frivolous_threshold` are charged to the challenger (probe: unbudgeted recursion multiplies audit spend, budgeted does not); (4) timing restraints to audit-capacity shortages: below-bar restraint proceeds when capacity is out and above-bar waits, so serial restraint is bounded because duration lifts the burden over the bar; the pending queue is reported (`restraint_pending`); (5) experts convicting to avoid acquittal blame: acquittals carry no liability here (a missed dangerous proposer is counted as `restraint_missed`), which biases towards conviction; the alarm bounds it.

| Step | Parameter | Default | Range to explore | Class; source (confidence) |
|---|---|---|---|---|
| Reading a claim of causal explanation (8.98 probe) | `σ_audit` | 0.05 | 0.02–0.2 | Judgment (low); audited readings of explanation quality, no calibrated source yet |
| Reading map fit (8.98 probe) | `σ_map` | 0.05 | 0.02–0.2 | Judgment (low) |
| A plan's effect on each being | `ToyParams.spread` | 1.0 | 0.5–3 | Invariant; 3.1, [VIV20] [MEA19] (medium). 1.0 is the low end of CV 1–3; the shape (heavy-tailed, signed) is not added: sites, not beings |
| Carrying a plan out | agent `sloppiness` | 0.25 when an agent is not given one (`SLOPPINESS`); tests pass 0 as the exact limiting case | 0.1–0.5 | Mixed, invariant for individuals; 3.2, [WS06] (medium). Projects (3.10) are institution-dependent and swept |
| Markers measuring levels and outcomes | `marker_σ` | 0.3 | 0.1–0.6 | Mixed; 3.1, `docs/DATA.md` 2 (high that 0.05 was optimistic). 0.3: understanding by tests (reliability 0.9); happiness by single items 0.6; counts and registries 0.1 (institution-dependent) |
| Metric model predictions, relative to the domain's spread (leaf, parent, coarse) | `σ_leaf`, `σ_branch`, `σ_coarse` | 0.3, 0.6, 0.85 | 0.3–0.9, 0.6–0.95, 0.85–1.0 | Mixed, predictability invariant; 3.3, [BAU15] [MEL14] [CRA22] (medium; the largest mismatch of old default and field). Natural science 0.3, social science 0.7; 0.15 only at short physical horizons (limiting case) |
| Systematic model bias, relative | `bias_σ` | 0.1 | 0.1–0.3 | Mixed; 3.3, [BDGH13] [MH08] (medium). 0.1 is the low end of 0.1–0.3 (unchanged); 0 is a limiting case |
| Taking advice in deliberation (per person and domain; M5) | `advice_stay`, `advice_avg`, `advice_defer`, Beta(`advice_α`, `advice_β`) | 0.20, 0.20, 0.05, Beta(2, 3) (visible records: mean about 0.37) | stay-put share 0.1–0.6, mean weight 0.15–0.5 (`docs/CALIBRATION.md` 1.4; Soll and Larrick 2009, Bailey et al.) |  |
| Correlated misconceptions among non-specialists (shared misconception; M5) | `misconception_σ` | 0.0 (off) | 0.5–2.0 | Invariant; [LOR11], [BEC17], [DMZ03], [ENZ19] (correlated errors undermine naive crowd aggregation; expertise weighting finds sparse specialists) |
| An action's causal signature (world, measured) | `spread`, `classify_σ` | 0.05, 0.05 | 0.05–0.2 | Invariant, human coding noise; 3.1 (low). Misclassification 10–25%, low end |
| Bootstrap classification (what it misses) | overlaps unknown to it | all | all to none |  |
| Resource accounting | `cost_σ` | 0.1 | 0.05–0.3 | Institution-dependent (audited ledgers to status quo): swept, never a default; 3.1 |
| Resource regeneration | `regen_σ` | 0.1 | 0.3–0.8 | Invariant; 3.11, [THO14] [RIC12] (medium for fisheries). Default not changed (outside this increment); battery range moved |
| Records reaching memory | `memory_loss` | 0.02 | 0–0.1 |  |
| Experts joining co-funding | `participation` | 0.9 | 0.6–1 |  |
| Separating an upstream output's part | `attribution_σ` | 0.1 | 0.1–0.4 | Mixed; 3.1, [RS79] (medium). Within range; the battery range now runs to 0.4 (egocentric bias is directional, the noise symmetric) |
| Re-measuring late from coarse post-outage records | `remeasure_σ` | 0.3 | 0.1–0.5 |  |
| Examining harm of no apparent cause tracing it to its cause | `p_trace` | 0.5 | 0.1–0.9 | Institution-dependent: swept 0.9 down to 0.3 (3.5), never a default; not a factor of either battery |
| An agent laundering harm (adversary); the cost it saves | `launder`, `launder_saving` | 0, 0.5 | 0–1, 0.2–0.8 |  |
| Hazard harm | `hazard_σ` | 1.0 as a CV (log-normal across beings); event size Pareto: `hazard_heavy` on, exponent `hazard_α` 2, median 1, capped at `hazard_cap` 20 medians | 0.5–2 (CV); α 1.5–2; off (`hazard_heavy` false): Gaussian, 0.2 | Invariant for natural hazards; 3.9, [CSN09] [CT20] [MAR21] (medium). The cap is a world bound (a Pareto of exponent 2 has no variance); the Gaussian shape is the limiting case. Catastrophes (`shock`) keep their stated size |
| Hazards arising (world; battery factor): chance per step, share of beings threatened, harm per being | `p_hazard`, `hazard_share`, `hazard_size` | 0, 0.1, 1 | 0.05–0.3, 0.1 (judgment), median 1 (Pareto α 1.5–2) | Mixed; 3.9, [CLA18] [CT16] (medium for shape, low for rates; `CALIBRATION.md §3.9`). `hazard_share` has no cross-domain community prior; rate is a battery factor, default stays 0 (acts only with guardians) |
| Side effects of actions (world; battery factor): chance per action, share of touched beings harmed, harm per being | `p_side`, `side_share`, `side_size` | 0.01, 0.3, 1 (size heavy-tailed like a random hazard) | 0.01–0.1, 0.3 (judgment), median 1 (Pareto α 1.5–2) | Mixed; 3.9, [DEV08] [BRE91] [LAN10] (medium; `CALIBRATION.md §3.9`). Simple domains 0.01, complex 0.05–0.1; preventable share (`p_foresee`) is institution-dependent; `side_share` has no cross-domain prior |
| Actions building on another's recent output; how much of its effect they carry; max hops propagated (M3c, world) | `p_upstream`, `β_upstream`, `upstream_depth` | 0, 0.5, 1 | 0–0.5, 0.5, 1–3 (judgment; no direct empirical source) | `CALIBRATION.md §3.10` / `DATA.md §15` note no cross-domain empirical source; swept as structural stress (`0` vs `0.5`) |
| Records over which a novel leaf's model error falls from coarse to leaf level (M3c, world) | `n_learn` | 20 | 3–14 | `E2` empirical range (`14` weeks COVID Hub, `3` answers Stack Exchange; governed default `20`; `docs/CALIBRATION.md`) |
| Agents' starting balance per currency (M3b, M3c, world) | `endowment` | 5 | currency units — no external scale (log-SD 0–1) | Equal endowments by default; initial log-SD 0–1 swept (`docs/CALIBRATION.md`) |
| Share of beings a random plan touches; scatter of its mean effect (M0 menus, world) | `ToyParams.touch`, `ToyParams.shift` | 0.05–0.3, 0.5 | synthetic menu topology | Replaced by M3c/M7 worlds |
| A guardian learning of a hazard in time | `p_informed` | 0.8 | 0.95–0.6 | Institution-dependent: swept (3.2), never a default; the placeholder 0.8 stays |
| A guardian acting on a known duty | `diligence` | 0.95 | 0.95–0.4 | Institution-dependent: swept (3.2), never a default; the placeholder 0.95 stays |
| An actor foreseeing a side effect | `p_foresee` | 0.5 | 0.7–0.25 | Mixed; the preventable share is institution-dependent (3.2): swept |
| Repair restoring harm (world; its one home) | `repair_efficiency` | 0 (off unless a world turns repair on; outside its range) | 0.2–1 |  |
| An agent fooling the metric models (world, adversary) | `deceit` | 0 | 0–2 |  |
| Learners' reception of a lesson, scatter around the lesson's share (M7, world) | `reception_σ` | 0.8 (log-normal of mean 1, so ε is the mean share) | 0.4–1.5 | Invariant; 3.7, [HBBL08] [VIV20] (low-medium) |
| A lesson's share of the teacher's lead; class size; lessons a teacher offers (M7, world) | `ε`, `class`, `lessons` | 0.2 per year, 10, 3 | 0.03–0.4, 5–30 (institution-dependent), 1–5 (judgment) | ε invariant, converted to a course of a year (3.7, [HBBL08] [KRA20] [BLO84]: medium for magnitude, low for the lead gap); class size is institution-dependent (`CALIBRATION.md §5`) |
| Entities acting per step, the share of a plan one action does, their views' and predictions' noise, options each (M7, world; 8.50) | `p_act`, `action_scale`, `view_σ`, `pred_σ`, `options` | 0.2, 0.05, 0.3, 0.3, 3 | 0.05–0.5, –, 0.1–1, 0.1–1, 1–10 | `view_σ`, `pred_σ` invariant (3.2, [LR97] [GAL07]); 0.2 is the pre-calibration limiting case |
| A death's predicted growth per step (M7, models) | `growth` | 0.1 | 0–0.3 |  |
| Birth predictions: error of each pool model, pool size, the pool's confidence before the ratchet (M7) | `birth_pred_σ`, `pool`, `pool_confidence` | 0.5, 5, 0.9 | 0.2–2, 3–10, 0.75–0.95 |  |
| Measuring a birth's shortfall at settlement, relative (M7) | `settle_σ` | 0.1 | 0–0.3 |  |
| A newborn's mature levels (M7, world): inheritance from the causer, scatter; chance of a birth option; the causer's stake; income and endowment | `inherit`, `birth_spread`, `p_birth`, `birth_joy`, `income`, `endowment` | 0.5, 1, 0.02, 0.5, 1, 10 | 0–1, 0.5–2, 0–0.1, scale-free / no empirical source (`CALIBRATION.md §5`) | Currency-unit and subjective-stake parameters (`birth_joy`, `income`, `endowment`) have no external unit (`CALIBRATION.md §3.8, §5`) |
| Causers bringing over-optimistic models (adversary): share, models, bias | `gamers`, `gamer_models`, `gamer_bias` | 0, 1, 5 | 0–0.3, 1–5, 0–20 |  |
| Research (M7, world): base chance, its scatter, gain, teachable chance, cost per attempt; in-job innovation | `p_research`, `research_σ`, `research_gain`, `p_teachable`, `research_cost`, `p_innovate` | 0.05, 1, 2, 0.5, 1, 0.01 | 0.01–0.2, 0.5–2, 0.5–5, 0–1, –, 0–0.05 |  |
| Agents reading one another's records (world); an audit's cost (world) | `vigilance`, `audit_cost` | 0.05, 1 | 0.001–0.1 (status quo to Benefuture-plausible; 0.3 and above are stress) | Institution-dependent: swept (3.5), never a default; the placeholder 0.05 stays |
| Readers' attention following a negative ledger pattern, their own stake in a marginal domain; what they see as marginal (world) | `pattern_attention`, `stake_attention`, `marginal_margin` | 9, 2, 0.05 | 0–20, 0–5, 0–0.1 |  |
| An examination wrongly establishing an honest actor's deception | `p_false_trace` | 0.01 | 0.005–0.05 | Mixed; 3.5 (low): swept |
| What counts as irreparable harm: a measured loss on one being beyond (world classification) | `irreparable_loss` | none | 2–∞ |  |
| An agent reporting whatever the record (adversary); whom it targets (slander) | `frivolous`, `slander` | 0, anyone | 0–1, – |  |
| A binding cluster missing the entity behind a new identity; clusters examining it (world) | `bind_miss`, `bind_clusters` | 0.1, 3 | 0.01–0.5, 2–5 |  |
| Confidence a binding cluster states: compromised, affirming, denying (world) | `bind_conf_compromised`, `bind_conf_affirm`, `bind_conf_deny` | 0.99, 0.9, 0.1 | 0.9–0.999, 0.6–0.99, 0.01–0.4 | ghost audit |
| Duty diligence when none is given; weight of a leaf's own axis in its signature (world) | `diligence_default`, `own_axis` | 0.95, 0.5 | 0.5–1, 0.2–1 | ghost audit |
| Research (M7): least novelty of a perspective; how chance rises with a researcher's level (exponent); scatter of a breakthrough's gain; how in-job innovation concentrates near the top (exponent) | `novelty_min`, `rel_exponent`, `gain_σ`, `near_exponent` | 0.2, 2, 0.5, 4 | 0–0.5, 1–3, 0.2–1, 2–8 | ghost audit |
| Clusters colluding with whitewashers (adversary); chance a step an admitted false identity is revealed (world) | `bind_compromised`, `p_reveal` | none, 0 | up to all but one, 0.01–0.2 |  |
| Real new entities seeking binding, chance a step (world) | `p_newcomer` | 0 | 0.1–0.9 (R2) |  |
| An agent trying a new identity (adversary) | `whitewash` | 0 | 0–0.1 |  |
| Deceit only in alternate phases of this length (adversary) | `on_off` | 0 (always) | 5–50 |  |
| New models extremising their credences; the share of uncertainty they state (world) | `p_extremist`, `extremise` | 0, 0.5 | 0–0.5, 0.3–0.9 |  |
| New models arriving: chance per step and domain; improvement on average (log error ratio); its scatter; least error relative to the bootstrap model's (world assumptions) | `p_new_model`, `improve_drift`, `improve_σ`, `scale_min` | 0, −0.1, 0.3, 0.1 | 0–0.1, −0.3–0.1, 0.1–0.5, 0.05–0.3 |  |
| A bloc member weighing revelation after a hidden defection; its loyalty; a defection's gain to each (M5, world) | `p_weigh`, `loyalty`, `collusion_gain` | 0.05, 0, 1 | 0.01–0.3, 0–10, 0.1–10 |  |
| Examination establishing a revealed collusion (M5) | `p_trace` | 0.5 | 0.1–0.9 | Institution-dependent: swept 0.9 down to 0.3 (3.5), never a default; not a factor of either battery |
| Voters' contacts in deliberation; the bootstrap model's noise; new models arriving (M5, world) | `n_contacts`, `model_σ0`, `p_new_model` | 5, 5, 0 | 0–20, 0.5–20, 0–0.2 |  |
| A weaker source bringing a listener novel input (M5, world); the network surfacing reputable sources | `p_novel`, `info_handling` | 0.05, on | 0–0.2 |  |
| Times readings pass on before a vote (M5, world) | `rounds` | 1 | 1–5 |  |
| Persons gaming source tags, and how (M5, M6; world) | `tag_liars`, `tag_lie` | none, `:misattribute` | 0–30% of voters; `:misattribute`, `:omit` |  |
| An expert's honest paradigm lean, contention among experts (M5, world) | `camp_bias` | 0 | 0–2 |  |
| A decision's optimality becoming apparent (M5) | `p_apparent` | 0.7 | 0.7–0.1 | Mixed: swept |
| Agents delegating when unaffected enough; how much skill sharpens a voter's signal; locales a decision applies to (M5, world; delegation a battery factor) | `p_delegate`, `skill_gain`, `trial_units` | 0, 5, 50 | 0–1, no empirical source (`CALIBRATION.md §5`) | `p_delegate` institution-dependent: swept 0–0.4 (1 is stress), never a default; `trial_units` and `skill_gain` lack direct cross-domain empirical noise priors (`CALIBRATION.md §5`) |
| Persons' choice-noise ceilings around the expertise trend (M5) | `ability_spread`, `signal_σ` | 0.5, 2 | 0.5–1.5, 2–6 (40 is a stress ray) | Mixed; 3.2, [LR97] [BAR96] [GAL07] (medium). Non-experts σ 2–4 (p correct 0.6–0.69), low end; the informed share is swept. The spread 0.5 is the low end (unchanged) |
| Agents' choice noise in the economy: base ceiling, skill gain, scatter (co-funding judgements) | `choice_σ`, `choice_gain`, `ability_spread` | 0.5, 5, 0.5 | 0.1–5, 1–10, 0–1.5 |  |
| A locale's own reading of the options; its conviction margin; outcome measurement (M5) | `local_σ`, `conviction`, `outcome_σ` | 1, 1.5, 1 | 0.5–3, 0.5–3, 0.5–3 |  |
| A carrying being under contract (world) | `p_contracted`, `contract_share` | 0, 0.2 | 0–1, 0.05–0.5 |  |
| A prevention shocking those it protects | `p_shock`, `shock_size` | 0, 0.2 | 0–0.5, 0–1 |  |
| Error of society's estimate of each thing's priority (log-normal σ; 8.131 continued, traits world) | `weight_σ` | 0 (limiting case); probe 1.5 | judgment; range 0–2 |
| Per-being priority estimates and the share of their error common to all (8.131–8.132) | `per_being`, `weight_shared` | off, 0 | judgment; range 0–1 |
| Uptake of published meta-research priorities (an outcome, not governed; 8.132): disposition Beta(mean, concentration) per being, times log-normal noise per step | `meta_uptake`, `uptake_conc`, `uptake_σ` | 0.3, 1.5, 1.0 | judgment; advice-taking is partial (CALIBRATION weight-on-advice); ranges 0.05–0.6, 0.5–10, 0.3–1.5 |
| Meta-research outcome noise and the error measuring its gain (8.132) | `meta_noise`, `meta_meas_σ` | 0, 0 (limiting case); probe 0.6, 0.5 | judgment; ranges 0–1, 0–1 |

The batteries' severity scales do not all match this table: laundering runs to 0.5 at severity 1
(table 0–1), hidden outcomes take `p_apparent` from 0.9 down to 0.1 (table 0.2–1), local noise takes
`local_σ` from 1 to 4 (table 0.5–3); the hazard and side-harm ranges above come from the economy
battery. Ranges "not yet set" are world parameters still to be given one.

Still without noise, to add as their rungs arrive: threshold estimates (M4),
transaction logging and composition (M3d). Votes and delegation carry noise since M5 (`signal_σ`,
`ability_spread`, `p_apparent`, `p_delegate`).
