# Claims record

<!-- Moved from README.md (2026-11-06) to keep the README short; links and claims unchanged. -->

## 2. Verified claims at a glance

Each row pairs the result with the preconditions it needs. "Proved" means checked by Lean in CI. The
simulation column cites the build recorded with each reading (the latest symmetric `L3.1` batteries: `9b12bc4` `long_horizon` & `b2748e5` `coupled_map` on deterministic `8.178` with shared resource bounds + `W8`/`W9`/`W11`/`W6n`/`R1`/`R3` [`8.198`], alongside asymmetric `89d4a35`/`1bad6f6`, unbounded `2a12ac4`/`d95a683`, and `3fe3331`/`70052b6` thresholds), with readings restated under author ruling 8.85
(time-decayed accuracy) and the portable-probe restatement (BACKPROPAGATION, "Portable probes", 2026-11-14) where they changed. Full statements and links are in
[§4](#4-claims-record).

| Invariant / mechanism | Lean 4 proof and module | Julia simulation (current build) | Explicit preconditions |
| :--- | :--- | :--- | :--- |
| Goal G is sound and never picks a dominated plan | [`goal_G_sound`](../Benefuture/Proposed/PopulationDirection.lean), [`dominated_plan_not_chosen`](../Benefuture/Proposed/PopulationDirection.lean), [`admissible_dominated_plan_not_chosen`](../Benefuture/Proposed/PopulationDirection.lean) | With perfect measurement the floors and peak of understanding never fall ([m0_tests](../sim/test/m0_tests.jl)); with noise the guarantee is only as good as measurement | [P] design; positive weights and exponents, κ ≥ 0, λ ∈ [0, 1]; dominance over beings present at decision time |
| The floor cannot be gamed by removing beings; tail floor preserves Non-Sadism | [`removal_cannot_raise_floor`](../Benefuture/Proposed/PopulationDirection.lean), [`removal_cannot_raise_quantile_floor`](../Benefuture/Proposed/PopulationDirection.lean), [`removal_cannot_raise_tail_floor`](../Benefuture/Proposed/PopulationDirection.lean), [`tail_floor_shift_invariant`](../Benefuture/Proposed/PopulationDirection.lean), [`tail_floor_non_sadism_ref`](../Benefuture/Proposed/PopulationDirection.lean), [`tail_floor_blocks_sadistic_redirect`](../Benefuture/Proposed/PopulationDirection.lean); counterexample [`survivor_floor_rises_on_removal`](../Benefuture/Proposed/PopulationDirection.lean) | M7 (`use_tail_floor = true` default): removing the two worst-off for +3 to everyone else is not chosen, and `tail(H < Th_H) → Me` (`P48`) blocks the `8.56` Sadistic Conclusion on forced additions | Floor taken over the decision-time population, not survivors; bottom-`q` CVaR on `U` (`> 0`) and shift-invariant deprivation shortfall `ref` (`h_ref`) on `H` (`[R]` D1 default) |
| Information handling in the composed world resists a lying source that sways unhandled hearing | simulation only (no Lean theorem; weights are `source_weight_ref`, `heard_weights_ref`) | In a 48-voter, four-domain M5 probe with half the voters colluding liars who falsify tags and voters deferring to what they hear (the limiting case, 8.63), hearing without handling decides worse than voting alone (z 5.6) and IH (record-weighted sources, tags once, tag audit) decides better than both (+0.019 vs alone z 3.2, +0.045 vs unhandled z 7.3, 8 seeds); with realistic advice taking IH is equivalent to voting alone within 0.03; carrying records across epochs does not lift early accuracy in this world: the lift is unsupported (not detected, 8.81), and the claim kept is no material effect, informed less blind early accuracy equivalent to zero within 0.02 (+0.0044 ± 0.0050, 39 paired seeds added by precision to se·t ≤ 0.005; blind sources catch up within 150 decisions because top stealth liars stay positive at λpos > λneg), with the records' ordering (honest weighed above liars) checked structurally (`P51`, `probe_tests.jl`). In the composed run (`ih = true` in `:bf`, 6 seeds, hard decisions) the Goal pattern is identical by construction (the M5 side-run feeds only `gov_acc`) and the `gov_acc` change under misinformation is not detected (-0.004 ± 0.011). With `ih_vote` the adoption vote reads through the deliberation: against a harmful candidate and half the voters colluding liars, adoption per epoch falls 1.00 to 0.65 (-0.35 ± 0.04, 8 paired seeds on Linux, z > 5) and the Goal pattern is not worse (+2.8 ± 1.2 over the same 8 seeds, loss below 3 shown one-sided; per-seed differences run from -1.5 to +7, so at 4 seeds the interval is too wide to show it, and the probe takes at least 8) (`Probe: IH in the adoption vote`, `probe_heavy1_tests.jl`; smoke version in `probe_tests.jl`) | Toy: lies and colluders are scripted, truth is a world property (no truth-level classifier exists, 8.167a open), candidate-adoption votes deliberate only when `ih_vote` is on (on in `:bf`; the harm a vote reads is a stated world property, `candidate_merit`, not measured before adoption) |
| The dormant economy flags (RA estimating domain, budget-bound issuance, commons reserve, converge gate with legacy funder, responsibility reading, repair credit, accolade counterfactual, proposal predict-measure-adapt) run together in the coupled world without a stall, keep the currency identity, and cost no Goal-pattern floor beyond the resource bound itself | simulation only (identity by construction; no Lean theorem for the composition) | 3 epochs, 8 agents, 40 beings: no stall in every seed (`lane_halted = 0`, gate opens within two epochs); `balance + reinvested - endowed = supply + lane_supply - ra_withheld` to 1e-6 in 3 seeds (RA's bound claws back claims after `supply` logs them); under scarce regeneration the bound alone lowers `floor_u` against an unbounded world and the other flags add no loss beyond it (floors and medians of understanding and happiness, harm's peak; z = 3 one-sided, 6 paired seeds); with ample regeneration the set loses nothing against flags off (`P55`, `probe_tests.jl`) | Toy: probe-scale world (capacity 400, regeneration 5%), scripted deceit and hazards; shadow governance not in the combination; off by default in `:bf` (`dormant = true` switches it on) |
| A newborn's baseline income, sized to reach the average adult's understanding and happiness and refined by its measured trajectory, closes its shortfall at adulthood | Reference functions only (no theorem): [`baseline_required_ref`, `newborn_baseline_ref`, `baseline_refine_ref`](../BenefutureReference/Population.lean), vectors in `spec/vectors/births.json` | In the population world with births (`birth_baseline = true`, window 10, income 1.0), children of below-median households reach adulthood 1.2 to 1.6 levels below the adult average without it and 0.1 to 0.4 with it (3 seeds); heavy check, 16 seeds: shortfall falls by 1.33 ± 0.10 (z > 2), the Goal pattern's floors and medians lose less than 3 (one-sided) and harm's peak is within 3; currency is conserved (`Probe: birth baseline income...`, `probe_tests.jl`; heavy version in `probe_heavy1_tests.jl`) | Toy: the unit cost (income per level) and the levy on adults' income are introduced (`sim/README.md`), the child's measured trajectory is the world's level plus noise (not read from outputs), not in the coupled world, default off; gaming bounded by the refinement cap, collusion with the measurer untested |
| A truth level that never reaches 1 is capped for claims not falsifiable now, whatever the expert consensus; record weighting of experts raises decision accuracy on checkable claims when the expert pool is partly captured | simulation only (probe `P52`, claim-stream toy world, no network, M5 or M3c yet; Lean reference `ih_truth_level_ref`, no theorem); accuracy gain +0.39 over 3 seeds at half the experts biased, +0.20 at a third; harm on unfalsifiable claims cut 11.5 +- 1.0 over 8 seeds | 
| Composed on one network (the M5 society, rumours of `run_m8_truth`, hazard access of `run_m8_ihz`, the M3c economy), information handling raises decision accuracy where noisy voters defer to what they hear and costs nothing where voters are accurate | simulation only (probes `P53` fast smoke and full-tier heavy; toy world: M8 worlds feed one number each, advice-taking is a world parameter, no theorem); accuracy +0.22 +- 0.02 over 16 seeds (z 9) with noisy voters, +0.003 +- 0.003 with accurate ones (ceiling, no loss within 0.05); payoff, economy floor and harm peak lose less than 3 one-sided |
| With ideological extremists on that network (publishing the ideology at full confidence whatever the evidence, framing claims as unfalsifiable), information handling keeps their influence on the decision below the unprovable cap, lowers the minds swayed and the weight acted on the wrong side of unprovable claims, without sanctioning speech | simulation only (probes `P54` fast smoke and full-tier heavy; toy world: extremists are one more fixed-side bloc, recruitment is the network's measured echo adoption not persuasion data, no liability priced; two regimes, 5 seeds each by precision, z = 2); extremist influence -0.13 (default voters) and -0.08 (noisy), minds swayed -0.09 and -0.21; cap bound holds in every seed; Goal pattern loses less than 3 one-sided (16 seeds); extremists add no measurable sway beside the existing liar bloc |
| On one trust network (the IH network is the trust network: voters' contacts, per-voter rumour exposure, claims, the adoption vote, the economy's hazard inputs), clusters emerge from measured interaction alone, nested and recorded per epoch, recovering the planted communities; the lie's reach follows the contacts only on one network; forged interaction cannot take the honest structure; the world runs without stall and keeps the currency identity | simulation only (`P56`, `probe_tests.jl` fast, heavy in `probe_heavy1_tests.jl`; phase A of the unified world, 8.174; clustering is a measurement in Julia, not yet a Lean rule) | 10 seeds by precision (z = 2, paired): cluster recovery (adjusted Rand index above 0.6 at the last epoch) in 10 of 10 seeds (interval 0.71 to 1.0); the lie's reach (correlation of led-astray rate with liar contacts) +0.21 +- 0.08 above the separate worlds; Goal pattern difference (unified minus coupled alone) -0.5 +- 0.8 at 10 seeds, but -1.16 +- 0.29 of floor_u + floor_h at 32 seeds (u -0.63 +- 0.21, h -0.53 +- 0.26: a real cost of about 1, not runner noise; mechanism untested, candidate: the claims stream replacing the economy's p_informed and p_side), one-sided loss below 3 still shown (upper bound about 1.7; heavy guard now 16 to 32 seeds); fast probe: nested levels, nobody hears off the network and the ledger identity in every seed; a loud clique praising itself swamps raw interaction (counterexample) but not attention-normalised interaction; the first epoch, before any source has a record, degrades loudly to one cluster | Toy: planted communities by index, hazard access network-wide, economy not attributed to clusters (no cluster u/h), interaction from deliberation only; phase B (governance and economy per cluster) not started |
| Fractal governance and economy per emergent cluster (8.174, 8.150, 8.42.3, 8.50): each cluster decides what lies within its impact, spends from a reserve bounded by its parent, and its siblings are offered novelty bonuses to try the other option when impact is uncertain and not severe | Proved over the reals: `divergence_weight_nonneg`, `divergence_weight_le_uncertainty`, `divergence_weight_le_one`, `divergence_weight_mono_uncertainty`, `divergence_weight_anti_severity`, `divergence_weight_zero_when_severe`, `divergence_weight_zero_when_certain` (`Benefuture/Systems/ParamSpace.lean`), with the Float reference `divergence_weight_ref` agreeing in the differential test; scope selection is `deciding_scope_monotone_in_share_min` and its companions | simulation only, toy assumptions named (`P59`, `probe_tests.jl` fast, heavy in `probe_heavy3_tests.jl`; hard partitions, common period shock, shared misconception, fixed mint rate) | Structural in every seed: local decisions decided locally, spillover escalates, children's allowances within the parent, ledger identity, no overspend, a reserve raid refused loudly, bonus bounded per decision however many siblings. Effects: divergent trials beat one society-wide choice under a wrong consensus, +0.013 +- 0.003 welfare a decision (z = 2.6, 6 seeds; heavy 10 seeds +0.008 +- 0.002), below the declared smallest effect 0.05; severe decisions get no divergence (harm peak identical in 8 of 8 seeds) and without the severity shape the same experiment raises the peak by 1.92 in every seed. Not shown: the Goal pattern floor loses nothing against the single choice (+0.18 +- 0.38 over 24 seeds, too noisy for margin 0.5); median +0.56 +- 0.13. Not yet fed into the unified world's Goal pattern |
| Lexical rights guard blocks Archimedean overrides without stalling tragic choices | [`archimedean_overrides_fr`](../Benefuture/Proposed/PopulationDirection.lean), [`lexical_fr_blocks_archimedean_override`](../Benefuture/Proposed/PopulationDirection.lean), [`lexical_fr_tragic_choice_fallback`](../Benefuture/Proposed/PopulationDirection.lean), [`lexical_fr_preserves_uplift`](../Benefuture/Proposed/PopulationDirection.lean), [`fr_guard_permits_consensual_self_risk`](../Benefuture/Proposed/PopulationDirection.lean), [`fr_guard_permits_nha_estd`](../Benefuture/Proposed/PopulationDirection.lean) | `g_choose_lexical_fr` / `pop_choose(..., fr_ok)` blocks arbitrary minor-gain overrides of `Fr` while excluding consensual self-risk & `NHa_Estd` and falling back to least net expected harm in tragic choices (`P50`, `goal_tests.jl`, `m7_tests.jl`) | Two-stage lexical guard promoted to `[R]` (`L74`/`L136`, D3) |
| Reporting a flaw dominates exploiting it | [`revelation_dominant`](../Benefuture/Proposed/RevelationGame.lean), [`exploit_not_equilibrium`](../Benefuture/Proposed/RevelationGame.lean); counterexample [`revelation_needs_clawback`](../Benefuture/Proposed/RevelationGame.lean) | A caught deceiver ends behind its honest self (−267 ± 174, 12 seeds) ([m6_tests](../sim/test/m6_tests.jl)) | Full clawback plus restitution once anyone else reports; bounty split among reporters |
| Bounty farming is unprofitable | [`bounty_incentive_compatible`](../Benefuture/Governance/Incentives.lean) | Frivolous reporters pay for their audits | Clawback ≥ bounty + damage; detection probability > bounty ÷ clawback |
| Capped delegation bounds concentration | [`accumulate_capped_bound`](../Benefuture/Governance/Incentives.lean), [`capped_influence_vanishes`](../Benefuture/Proposed/DelegationWisdom.lean); counterexample [`uncapped_star_no_wisdom`](../Benefuture/Proposed/DelegationWisdom.lean) | Pathologies bounded: 96.8 / 95.9 / 96.3% against 85.6 / 77.6 / 65.2% uncapped, 6 seeds ([m5_tests](../sim/test/m5_tests.jl)) | One round, independent signals; repeated rounds are a conjecture |
| Sampling error never mints or destroys currency | [`shapley_sampled_efficient`](../Benefuture/Proposed/ShapleySampling.lean), [`hoeffding_count_suffices`](../Benefuture/Proposed/ShapleySampling.lean) | Sampled shares within ε × marginal range of the exact ones ([shapley_sampling_tests](../sim/test/shapley_sampling_tests.jl)) | Hoeffding's inequality cited, not proved |
| Reputation is conserved and local | [`conservation_positive`](../Benefuture/Ontology/Reputation.lean), [`reputation_locality`](../Benefuture/Ontology/Reputation.lean) | Payments and reputation never leak across domains ([m3_tests](../sim/test/m3_tests.jl)) | Every action's shares sum to 1 |
| Credence from the record is robust to outliers; Empirical-Bayes prior (`credence_rule = :eb`) closes extremiser takeovers | [`recordCredence_one_error`](../Benefuture/Proposed/RecordCredence.lean), [`recordCredence_bounds`](../Benefuture/Proposed/RecordCredence.lean), [`eb_shrink_weight_bounds`](../Benefuture/Proposed/RecordCredence.lean), [`eb_posterior_mean_between`](../Benefuture/Proposed/RecordCredence.lean), [`eb_posterior_var_strict_lt_errVar`](../Benefuture/Proposed/RecordCredence.lean) | Under heavy-tailed side harm: runs without halts 4 of 12 against 0 of 12; floor growth +51 ± 16 ([calibrated_tests](../sim/test/calibrated_tests.jl)); promoted default `credence_rule = :eb` (`P49`, D2) reduces `ext_world` extremist takeover (`6/14` vs `14/18` over 64 seeds; reduced, not eliminated) & avoids stalls (`32` seeds, `z = 3.0`) | Realistic world, 250 steps / `ht_world` 300 steps, 8.85 accuracy; `credence_rule = :eb` promoted default (D2, ruled 2026-11-19) |
| Strictly proper scoring | [`brier_score_strictly_proper`](../Benefuture/Governance/Incentives.lean) | Biased-but-precise models lose to unbiased ones ([m1_tests](../sim/test/m1_tests.jl)) | Binary outcomes |
| Identity binding against whitewashing | (rule in `BenefutureReference/Records.lean`; no ℝ theorem) | Binding leaves model accuracy equivalent to no whitewashing (−0.003 ± 0.002, margin 0.02, 10 seeds) ([m6_attacks_tests](../sim/test/m6_attacks_tests.jl)) | Technology Network clusters attest; weighted by attestation record (8.70) |
| Identity confidence by independent attestation (8.72, 8.167c) | Proved over the reals: `attest_step_ge`, `attest_step_lt_one`, `attest_step_mono_gain`, `attest_step_mono_conf`, `same_cluster_attestation_counts_less`, `attest_fold_bounds`, `participation_alone_earns_nothing` ([TechnologyNetwork](../Benefuture/Systems/TechnologyNetwork.lean)); Float reference `identity_confidence_ref` differential-tested (400 cases, guards agree) | Confidence only rises, stays below 1, same-cluster attestations count less, participation alone earns nothing. Simulation (P57, 3 seeds, smoke): with no real listener fooled, 12 sybils heard by half the members reach confidence 0 and hold no ballot or attention (against 16.7% of ballots and 12.5% of attention unbound); honest newcomers reach confidence 0.78 to 0.79 within 30 steps. Without attester records, listeners fooled at 2% per step let the sybils reach confidence 0.6 to 0.99 (ballot share 0.10 to 0.16 against 0.167): binding alone does not bound an army that fools listeners. With attestation as a claim with an outcome (lead decision on 8.72, 8.170; audits at 5% per step read the truth at 90%, scoring attesters with the existing class-balanced attestation skill and scaling their later vouching by it, floored at 0.25): sybil ballot share falls from 0.167 to 0.00 to 0.01 (P58 fast, 3 seeds; heavy, 16 seeds, paired effect below -0.10 at z = 2), sybil confidence 0.03 to 0.18, honest newcomers still reach 0.5 or more (16 of 16 seeds), fooled honest attesters fall to the floor and keep it (never excluded). Farmed clusters (sybils vouching in 6 distinct clusters) are cut but not always to the bound: 10 of 16 seeds at or below 0.05 ballot share (prediction of 0.8 missed, recorded `@test_broken`). In the coupled world with a harmful candidate on offer, 36 unbound sybils raise its adoption and bound sybils leave every adoption and floor equal to the clean world's (16 of 16 seeds) | The currency ceiling now acts on the economy's real accumulation allowance when the sybils are economy agents (phase C row below); audit rate (5% per step), audit accuracy and attester record rule are uncalibrated; records neither decay nor repair; sybils vote against merit by construction |
| One world: the identity currency ceiling on real balances, fractal budgets from the commons, cluster readings (8.174, 8.172, 8.72; phase C) | Simulation only (`P60`, `probe_tests.jl` fast, `probe_heavy3_tests.jl` heavy); the rules are the existing Lean ones (`identity_confidence_ref`, `deciding_scope`, `divergence_weight_ref`), the economy's own overflow skim carries the ceiling | Structural in every seed (4 fast, 24 heavy): ledger identity across the fractal's levels (`sum(balances) = reserve + minted - burnt`), the fractal's draws never above the economy's commons, the ceiling never takes an identity below basic sustenance relative to a bound member (allowance at least 0.32), no stall, every cluster at every level has understanding and happiness readings. Effects: with 12 deceitful sybil agents and 6 newcomers among 48, binding's effect on the sybils' share of the currency is NOT DETECTED: the paired difference (off minus on) is positive on average but varies by seed and platform (heavy, 24 seeds, not stable: +0.132 +- 0.075 se on Linux; earlier +0.034 +- 0.020), never significant at z = 2 with the smallest effect 0.02; recorded as a verdict (`@info`), not asserted, and the fast probe no longer asserts a four-seed sign; the Goal pattern of the one world loses 0.22 +- 0.22 of floor_u + floor_h against phase A (8 seeds, one-sided equivalence within 3 at z = 2 holds in the heavy probe; the fast probe's single-seed threshold was seed-fragile, single seeds lost 3.8 and 5.4, and was removed). The baseline outcome did not appear: with binding off the sybil agents hold about their head share 0.25 of the currency in most seeds (single seeds are heavy-tailed, one at 2.42; the mean-above-0.30 hypothesis is recorded as missed, not asserted), because the economy's own accounting already leaves deceit no drain in this world, so the cut is measured against a small baseline | Toy assumptions: sybils and newcomers are the economy's trailing agents (provisioned by the caller), beings are linked to agents on a ring, the ceiling needs a skim to bite (`overflow_base` 10 in the probe, 500 by default where it never binds); the fractal run does not feed minted or burnt currency or its decisions back into the economy, so it drives budgets only as a draw on the commons; the `:bf` composed builders are not switched to unified mode |
| The economy's converge gate opens per domain, and a model clears a domain's status bar by calibration plus detectable resolution, or as the base-rate forecast where the outcome is almost deterministic (8.176, 8.177, 8.179) | **That the all-domains gate stalls in a majority of seeds is not shown on fresh seeds (8.225: 33 of 48, interval 0.47 to 0.84, `z` = 3).** Proved as rule properties: [`all_domains_gate_stalls_on_lagging_domain`](../Benefuture/Measurement/MetricModel.lean), [`per_domain_gate_opens_despite_lagging_domain`](../Benefuture/Measurement/MetricModel.lean), [`per_domain_gate_opens_whenever_all_gate_does`](../Benefuture/Measurement/MetricModel.lean), [`calibrated_honest_forecaster_passes`](../Benefuture/Measurement/MetricModel.lean), [`confidently_wrong_forecaster_fails`](../Benefuture/Measurement/MetricModel.lean), [`climatology_only_fails`](../Benefuture/Measurement/MetricModel.lean), and for the detectability floor [`base_rate_forecaster_passes`](../Benefuture/Measurement/MetricModel.lean), [`resolving_forecaster_passes`](../Benefuture/Measurement/MetricModel.lean), [`no_skill_at_even_odds_fails`](../Benefuture/Measurement/MetricModel.lean), [`uncalibrated_forecaster_fails`](../Benefuture/Measurement/MetricModel.lean), [`base_rate_arm_ratchets`](../Benefuture/Measurement/MetricModel.lean); simulation for the rest (`P63`, `P64`, `P65`, `P66`) | Composed world (48 agents, four domains, identity and fractal layers): the earlier all-domains gate gave no supply in 20 of 24 seeds (interval 0.64 to 0.93, z = 2); the per-domain gate stalled in 0 of 24 under both bar rules (interval upper bound 0.14), median opening step 34 (1 - Brier) and 29.5 (calibration plus resolution). Battery world (`world`, 300 steps, `dormant = true`, `bf_unified()`, 64 seeds): with the fixed resolution margin (8.177, `fd1523f`) `:murphy` stalled `1/64` (seed `10`, where `base_rate >= 0.99` collapsed binned `resolution`); with the detectability floor (8.179: resolution beyond z standard errors, or the base-rate forecast when uncertainty is within the smallest resolution detectable at the sample size, flagged `base_rate`) `:brier` and `:murphy` both stalled `0/64` (interval `[0.000, 0.059]`), stalls replicate on fresh seeds (`:murphy` 0/128, interval `[0.000, 0.030]`) and governance accuracy is equivalent within 0.01, but the pre-registered equivalence of floors and medians (margin 2.0) did not replicate: on 128 fresh seeds `:murphy` is higher by about 1.4 to 1.5 (significant, upper bounds 2.5 to 2.6), and harm's peak is undetectable at margin 0.5 (`P66`, `docs/BACKPROPAGATION.md` 8.179, pre-registered replication). An honest forecaster resolving better than the base rate is gated out by 1 - Brier/0.25 in 12 of 12 seeds and passes the new bar in 12 of 12; a confidently wrong, a climatology-only and a population-average forecaster fail. Caution: the margins are half the best published skill at low to medium confidence (three families uncalibrated), a domain whose records are all successes clears any margin, binned reliability is noisy at 20 to 40 records, outcomes in the toy world are effects of the plan (counterfactual by construction, no untreated arm), and the detectable margin shrinks as 1/n (the bar ratchets with evidence) but a per-domain refinement ratchet beyond that is not built; a no-skill forecaster clears only where the outcome is almost deterministic (flagged `base_rate`), and splitting a domain to reach that arm is an open M6 test. |
| Subgroup effects and the harm clause: which beings an intervention helps is found from the records, and a group it harms is refused alone (8.205, author clarification 2026-11-26; `P82`, opt-in, not wired into the worlds) | Proved as rule logic over integers: [`positive_mean_not_useful_for_all`](../Benefuture/Measurement/MetricModel.lean), [`refused_group_not_useful`](../Benefuture/Measurement/MetricModel.lean), [`under_measured_not_useful`](../Benefuture/Measurement/MetricModel.lean), [`useful_group_positive`](../Benefuture/Measurement/MetricModel.lean), [`unresolved_harm_not_cleared`](../Benefuture/Measurement/MetricModel.lean), [`cleared_was_useful`](../Benefuture/Measurement/MetricModel.lean), [`fished_split_not_confirmed`](../Benefuture/Measurement/MetricModel.lean), [`real_split_confirmed`](../Benefuture/Measurement/MetricModel.lean), [`confirmed_beyond_z`](../Benefuture/Measurement/MetricModel.lean); discovery power and false discovery are measured, not proved | Toy world, noise 1.5, 8 candidate traits, 300 seeds each: a true 30% subgroup found in 295/300 fresh seeds at 400 records (first design, one half choosing and one confirming, 264/300 = 0.88, below the 0.90 predicted; changed to cross-fitting and confirmed on fresh seeds); false discovery 0/300 at 8 and at 100 candidates; resolution on fresh records higher than the population average's (+0.011, se 0.0005, z = 3); an intervention +1 for 30% and -0.5 for 10% (mean +0.25, accepted by the existing rule in 300/300) has the helped group kept in 300/300 and the harmed group refused alone in 171/300 at 2000 records (predicted 0.75, missed; 294/300 at 4000, after the fact; when missed it is left "not shown useful", cleared in 0/300 from 1000 records and 3/300 at 400); hidden harm to 15% of beings reported unresolved in 97/100, none flagged without harm 0/100; thin groups never proven safe | Toy assumptions: Gaussian effect noise, binary traits recorded without error, constant effect within a group, harm boundary 0.1 a placeholder. The aware model clears the detectability bar in only 31/300 seeds at 400 records; harm to 5% of beings with no separating trait is not flagged (0/100); the discovered groups feed G only in a toy stream world (8.206) and in the opt-in learned-effects world (8.209), not by default. The effects are larger than most reported ones: at realistic sizes, with everyone else gaining, a harmed 10% is cleared as useful inside their group in 166/200 seeds at 400 records and 0/200 only from 4,000 (8.207), so a clearance speaks for the group's mean, not for each member |
| Subgroup findings feed G's choice: per discovered group, an intervention is given to groups not refused and measured by a small re-test share elsewhere (8.206, `P83`, opt-in, not wired into the worlds) | No new rule: reuses the proved rules of the row above and `g_choose_dist`; the world and arms are simulation only | Toy stream world, 200 beings, 30 steps, paired seeds, interventions that help 30% and harm 10% with a positive mean. With a group whose effect is not yet proven scored at its estimate, against the population average (40 seeds, z > 17): harm's peak 0.04 against 9.15, floor growth of U +4.92 against -8.51, median growth 5.01 against 1.02; harm's peak stays as low when the harmed trait is hidden and when nothing on offer helps everyone (0.05 against 10.53; there the median is unchanged). Scored at zero instead (the first build, 400 seeds) the gain is small (8.13 against 9.22), the median falls (0.44 against 0.94) and a hidden trait makes harm worse than the average does (12.4 against 8.96). Under both: with no heterogeneity nothing is lost; a declared group of 5 stops the whole intervention if under-measured groups block everyone and only itself otherwise; a wrongly refused group returns through the re-test share and never without it | Toy assumptions: constant effects within a group applied without saturation, binary traits recorded without error, a volunteer panel that harms no one, one intervention per step, harm boundary 0.1 and re-test share 0.1 placeholders. The gain comes mostly from G not choosing harming interventions while others are on offer; saturation, several choosers at once and an uncapped re-test share are untested here (in the coupled economy see the records row below); the reading of under-measured groups awaits the author |
| A technique's records follow what it resembles, not what is declared (8.212, 8.214, `P89`, opt-in) | No new rule: the degree is the repo's `subsethood_ref` over an observed composition; the world and arms are simulation only | In the 10-year coupled world, 60 paired seeds, a cosmetic change stays within 10% of keeping the id (`4.7%` more holder harm; at 20 years `10.1%`, not shown within 10%) and hiding the parent changes nothing, since nothing declared is read ([lineage.md](../sim/battery/results/lineage.md)) | Toy composition of equally visible parts. **A change of the composition that keeps the effect sheds the records** (priced as new: `11%` and `43%` more holder harm). Where the change moves the harm, inherited records protect nobody; where it does not, weighting them by resemblance (as ruled) protects less than taking them whole (`10.6%` against `1.7%` more harm) |
| Where models learn what a technique does only from its past records (8.208 to 8.210, `P84`, `P85`, `P87`, opt-in), `:bf` keeps its lead over `:status_quo` on the floor of understanding, provided individuals differ in response no more than the calibrated amount | Simulation only: [learned_effects.md](../sim/battery/results/learned_effects.md), [learned_horizon.md](../sim/battery/results/learned_horizon.md), [foresight.md](../sim/battery/results/foresight.md); no new Lean rule (the group rules above) | Stressed coupled world, 10 years, 100 paired seeds: with both arms learning the floor lead is `+14.19 ± 0.81`; learning costs `:bf` `0.5` of 51 (not significant) and `:status_quo` `1.9` of 39; at individual spread 1.0 `:bf` loses `4.7`. The group rule is equivalent to the technique's average at calibrated sizes (it holds out 0.08% of touched beings); at large sign-reversing modifiers it gains `+1.0` at 10 years and `+5.0` at 20 (60 seeds), unresolved at 50 (12 seeds). A rename sheds nothing; a real change priced cold admits `+13%` to `+41%` more harm to the holders, and pricing from lineage removes it | Toy assumptions: binary traits recorded without error, techniques recurring 10 to 25 times a run, lineage known in 8.210 (found by resemblance in 8.214), calibrated spread 0 to 0.4 σ_y with low confidence; a century and a harmed 10% are untested |
| One world, phase D: fractal cluster decisions set the economy's scoped status bars (finer scope wins, a coarser later decision sets only undecided domains, the bar only rises, 8.84) and the clusters' reserves settle into purses, commons and supply (8.174, 8.150; `P61`) | Simulation only (`P61`, `probe_tests.jl` fast, `probe_heavy3_tests.jl` heavy); rules are existing Lean ones, settlement and scoping are Julia glue | Structural in every seed (3 fast, 8 x 3 arms heavy): fractal ledger identity across levels, settlement equals what the tree holds (`settle_gap` < 1e-6), the economy's identity `sum(balance) + sum(reinvested) - endowed = sum(supply) + sum(lane_supply)` holds with settlements in, bars never below the economy's own. Effect: planted heterogeneity (only the deceit domain wants a higher bar) NOT detected: scoped vs no-raise arms are equivalent within 0.5 of floor_u + floor_h (8 seeds, interval (0, 0), shown by equivalence not exact zeros); scoped vs uniform is -0.144 +- 0.288 (se) at 24 seeds, so neither an effect nor equivalence within 0.5 is shown at that precision (prediction 0.6 missed twice; the economy's welfare barely moves with the status bar in this world) | Toy assumptions: the economy's bar is per domain, not per cluster, so same-domain decisions of different clusters at one level overwrite each other; the bar is clamped at 1; sybils and newcomers as in P60; the `:bf` builders are not switched |
| Every entity screens its own work by G on its own noisy view, concurrently, in the economy (8.50, 8.171 5, 8.180) | Demonstrated in simulation (`P67`, `probe_tests.jl`, `probe_heavy3_tests.jl`; `g_screen = :entity`, no new Lean rule: the screen is `choose` on the entity's view): the concurrent double-spend of floor headroom is real but rare: a step's summed accepted effect that G itself would refuse in 5 of 1156 multi-transaction steps (0.4%, interval 0.2% to 1.0%) in a crowded probe world, and 107 of 3202 (3.3%, 2.8% to 4.0%) in the composed `:bf` world at view noise 0.3; structurally 0 under the pooled screen and under `:both` | Composed `:bf` world, 120 steps, 32 paired seeds (1 to 32; `tools/battery/w7b_composed.jl`, recomputed in 8.181 with margins stated before computing, 2.0 on floors and medians, 1.0 on harm's peak, z = 2 t-inflated), entity minus pooled: floors +0.13 and +0.21 (understanding, happiness; interval -0.9 to 1.2), medians -0.01 and +0.03 (interval -1.1 to 1.2), worst drop -0.14 (interval -0.7 to 0.4): all equivalent within their margins; entity minus `:both`: floors and medians equivalent within 2.0, worst drop +0.34 (interval 0.11 to 0.57, significant and under the margin 1.0). The earlier readings (medians -0.05 with se 0.9, "no effect shown") are superseded by this equivalence result; an earlier prediction that floor-fall steps would rise 25% was missed (+15%, z 2.1, not significant) | Toy assumptions: proposals are mostly good, so G rarely refuses; the view noise is a world property, not measured from data; the plan-splitting attack is built (8.181, `P68`: 8 of 12 colluding agents, pieces of 0.4 of one victim's headroom over the floor group, in the 12-agent toy world, not the composed `:bf` world): under `:entity` harm's peak is higher than under the pooled screen by +1.53 (se 0.35, 14 paired seeds, z 2.2) and than under `:both` by +1.41, joint breaches rise from 0.2% to 2.1% of multi-transaction steps (1.6% to 2.9%, 40 seeds), floors do not fall (+0.01, se 1.0, against pooled), and pooled and `:both` are structurally 0; the attack is limited, not stopped, by `:entity` and costs the attackers via L99 only after measurement; the pooled screen remains as the status-quo arm and `:both`. The `:bf` builders use `:both` with the Administration as an entity on its own noisy view (author ruling 8.180, W7c, 8.182, `P71`, `tools/battery/w7c_admin.jl`, `w7c_composed.jl`): split attack's harm peak under `:both` at administration noise 0.1, 0.3, 0.5 is lower than `:entity`'s by 1.66, 1.66, 1.65 (se about 0.37, n 26, 24, 15) and no loss against the omniscient `:both` is shown (+0.01, se 0.34, n 14 at 0.3; under about 0.7 not excluded); joint breaches under attack 0.4% (0.2% to 0.8%) at 0.3 against 2.1% under `:entity` and 0 omniscient; composed `:bf`, 32 paired seeds, `:both` at 0.3 equivalent to `:entity` within 2.0 on floors and medians and 1.0 on worst drop (floors +0.28, +0.25; worst drop -0.03). Caution: in the clean toy world `:both` costs 4.8 to 6.7 floors and medians against `:entity` (more with noise, 40 seeds, not equivalent within 2.0), not seen in the composed world; the attack is toy (one victim, exact attacker knowledge) |
| Identity forks and merges in economy & governance conserve ledgers/votes and block whitewashing via TN binding (`W9` & `W9b`, 8.34, 8.70, 8.183, 8.185) | Simulation + existing Lean rules (`binding_admits_weighted_ref` / `binding_admits_ref`, `fork_rule`); `P69`, `P72` in [`probe_tests.jl`](../sim/test/probe_tests.jl) & [`probe_heavy3_tests.jl`](../sim/test/probe_heavy3_tests.jl), red M6 test in [`m6_attacks_tests.jl`](../sim/test/m6_attacks_tests.jl) | Across `24` seeds with open-escrow splits/merges (`escrow_delay > 0`), ledger balances + overflow + settled escrows conserve exactly (max ledger gap `9.09e-13`, `open_escrow_splits` up to 6, `open_escrow_merges` up to 2), and `vote_base_total == n_init` with `0.0` weight on merged/dormant slots in `24/24` composed seeds; with `fork_bind = true` and `bind_weighted = true` (`5` clusters, `1` compromised, `bind_quorum = 3`), the safe `bind_quorum_weight = nothing` default (`bind_quorum - 0.8` = `2.2`) links whitewash forks in `23/24` seeds (`lo = 0.7929 > 0.75`, `z = 3.0`) and keeps `+190.98` total wealth vs unbound (`P72`, `z = 3.0`), while blocking 1 compromised cluster (`16` seeds, `linked_gain +11.5625`, `admitted_cut +11.5625`, `z = 3.0` vs explicit `1.0`). Honest mid-run fork+merge in composed `:bf` (`120` steps, `24` seeds) measures `-2.68 ± 1.13` (`P69`) on `floor_u + floor_h`; one-at-a-time ablation on W7c `:both` (`tools/battery/w9b_ablation.jl`, `24` seeds) shows `base_shares_only` `+0.00 ± 0.00`, `escrow_only` `+0.45 ± 0.88`, `fork_no_escrow` `-0.16 ± 0.78`, `fork_plus_escrow` `-1.74 ± 1.09` (`d(exec) = -11.83`), and `fork_plus_bind` `-1.31 ± 1.00`, identifying the `fork × escrow_delay` interaction under `budget = true` rather than `base_shares` or `fork_bind` as the driver | Opt-in fork/merge hooks (`escrow_delay`, `fork_bind`, `base_shares`); default `:bf` / `m1_t1.json` runs are bit-identical (`0/249` `lean_sweep` diffs); `bind_quorum_weight = nothing` resolves to `bind_quorum >= 2 ? bind_quorum - 0.8 : ...` (`1.2` for quorum `2`, `2.2` for quorum `3`; `1.2` for `M5` at `quorum = 0 && bind_weighted = true`), keeping 5-cluster honest newcomer refusals `< 0.10` |
| Non-members (external actors) hold an identity and a measured score, no currency or vote; transactions with them are observed, so offshore routing cannot launder gaming; the response to external harm is proportional and reparable-only (`W11`, 8.186(2), 8.188) | Simulation + a new Lean reference rule (`ehr_reparable_response_ref`, export `bf_ehr_reparable_response`, over the ratified `ehr_expected_response_ref`); `P74` in [`probe_tests.jl`](../sim/test/probe_tests.jl); composed battery [`w11_composed.jl`](../tools/battery/w11_composed.jl) | `P74` (4 seeds, `p_trace = 1`, one launderer at `0.5`): unobserved, every offshore harm goes to the external actor only (`offshore_member = 0`, `offshore_external = offshore`) and the evader's balance is not below an honest agent's; observed (miss `0`), `offshore_member = offshore`; at miss `0.3` some harm stays external; non-members add no ledger row and conservation holds; `ext_response <= repair_efficiency * harm` with the excess refused. Composed `:bf` (12 paired seeds, `120` steps, `z = 2`): two idle non-members are bit-identical to the world before on the success pattern; one member routing offshore (chance `0.3`) lowers `floor_u` `-4.20 ± 1.80` observed and `-3.69 ± 1.23` unobserved, `floor_h` `-4.44 ± 1.77` and `-3.14 ± 1.35` against no attack, observed minus unobserved `floor_u -0.52 ± 1.84` (not separable); the pre-registered `±2.0` equivalence of the attacked world to the clean one is missed | Toy: externals are scripted actors; non-members hold a score but nothing yet reads it to refuse transactions; the response is accounted (`ext_response`) and realised through existing repair, not a separate retaliation channel; attribution rests on the observation being truthful (`nonmember_miss` models misses, not forged records); the attacker's own cost-saving incentive is a world parameter |
| Art surplus/deconvolution in the economy and `Di_N` culture diversity in M5 & composed `:bf` (`W10`, L125–127, L159, 8.184) | [`art_success_score_exact_match`](../Benefuture/Subgoals/Art.lean), [`art_success_score_bounds`](../Benefuture/Subgoals/Art.lean), [`art_surplus_value_nonneg`](../Benefuture/Subgoals/Art.lean) + simulation (`P70` in [`probe_tests.jl`](../sim/test/probe_tests.jl) & [`probe_heavy3_tests.jl`](../sim/test/probe_heavy3_tests.jl)) | Over `24` seeds (`P70`): M3c art domain (`art_domains = [4]`, `art_confound = 0.62`, `causal_distribution = true`) conserves ledger `< 1e-9` (`24/24`) and keeps non-art leaf balances (`1..3`) equivalent within `(-0.0034, +0.0012)` (bound `±2.0`); naive reception lets showcase hype invert ranking (`+0.2994`, `z = 3.0`), while two-context deconvolution restores honest lead (`+0.5724`, `z = 3.0`) and shifts art wealth (`+68.17` honest, `-27.14` hype, `z = 3.0`). In M5 (`culture_di_n = true`, `24` seeds), monoculture (`culture_init_mono = true`) triggers `Di_N_Balance` in `24/24` (`chosen_share +0.0136`, `correct_after_hidden +0.0761`, `correct_after +0.0408`, monoculture `1.0 -> 0.789`, `z = 3.0`), while uniform calm control (`culture_init_mono = false`) fires `0/24` with identical accuracy `(0.0, 0.0)`. Clean `run_coupled` conserves ledger `< 1e-9` (`24/24`), and composed `:bf` (`120` steps, `art_domains = [3]`) converges `24/24`, separates honest vs hype (`+0.5732`, `z = 3.0`), and holds non-regression (`+1.47 ± 0.75`, loss upper bound `0.11 < 3.0`) | Opt-in (`art_domains = Int[]`, `culture_di_n = false` by default; `0/249` `lean_sweep` diffs on `m1_t1.json`); requires inverse-frequency `Di_N` (`1.6 / (1 + 4 * share)`) active during diversity-enabled style updates so calm cultures resist conformity collapse; `long_horizon.jl` `:bf` uses `art_domains = [3]` matching its `[0.5, 0, 0.5, 0]` focus and omits pure ledger-gap equality because hazards/AdvAp/admin payments move balances independently. **8.225:** the within-2.0 equivalence does not hold in the mean since the draw by output (8.223); restated as a share of seeds: non-art balances move by more than 2.0 in 0 of 48 (upper bound 0.16, `z` = 3). |
| Deaths route a dead agent's own currency to the commons while its record and others' downstream credit continue; a speculated harm-coupling graph [CONJ] curbs end-of-horizon defection (`W8`, B25, L137, 8.186, 8.187) | Simulation + Lean reference rules (`posthumous_commons_share_ref`, `harm_coupling_update_ref`, `end_of_horizon_predicted_score_ref` in [`Records.lean`](../BenefutureReference/Records.lean); vectors `spec/vectors/morality.json`); `P73` in [`probe_tests.jl`](../sim/test/probe_tests.jl) | Structural in every seed (`P73`, 2 seeds): the dead hold no positive balance, never act after death, ledger identity holds (`< 1e-6`), the record keeps updating after death. Finite-horizon defection returns once deaths exist: near the end opportunists defect at rate 1.00 against 0.34 mid-life (3 seeds); with the graph on, near-end defection falls to 0.03 (mid-life 0.30). Composed `:bf`, 120 steps, 24 paired seeds (on minus off, z = 2 intervals): floor_u +0.86 (-0.53, +2.26), floor_h +0.96 (-0.64, +2.56), median_u +0.66 (equivalent within 2.0), median_h +0.49 (equivalent), worst drop -0.21 (-0.55, +0.14; equivalent within 1.0); no floor or median is lower beyond the margin (lower bounds above -2.0), but two-sided equivalence of the floors is not shown (upper bounds exceed 2.0, an improvement we cannot call noise). In that world the near-end defection rate is 0.35 against 0.30 mid-life, i.e. the graph holds the excess to about 0.05 | Toy assumptions: deaths are a world schedule, not hazards; agents know their remaining horizon; income is the agent's own net wealth change; dead agents keep other roles (guardian, judge, supplier); sheltering currency before death is not modelled (no transfers). The graph is a speculated structure [CONJ] (8.186 (1)), never measured and never used for liability |
| A newborn's base vote starts at the minimum graded personhood and rises to full at maturity (`W6n`, 8.186 (4), 8.191) | Simulation + Lean reference rule (`newborn_base_vote_ref`, `newborn_personhood_ref` in [`Population.lean`](../BenefutureReference/Population.lean)); `P76` in [`probe_tests.jl`](../sim/test/probe_tests.jl) | On the code before, an admitted entrant carries a full vote (`born_share == 1`); with the rule it enters at 0.1 (0.4 of 4 votes created by four births), never falls and follows the Lean rule by age; off is bit-identical. Composed `:bf`, 120 steps, four entrant slots, 19 paired seeds by precision (on minus off, z = 2 intervals): floor_u -0.55 (-1.33, +0.23), floor_h +0.02 (-0.47, +0.52), median_u -0.49 (-1.47, +0.50), median_h -0.28 (-0.81, +0.25), worst drop 0.00; all equivalent within 2.0 (1.0 for the drop) | Toy assumptions: births are entrants admitted by open entry and binding; M7's population births carry no vote; minimum 0.1 and maturity 40 steps are placeholders; age-only (no capacity claim). Gaming: births to buy votes are bounded by the minimum per birth and priced by binding, escrow and baseline income; timing a full-vote cohort before a decision is an open M6 test |
| With a living population on the monthly clock the composed `:bf` world does **not** yet meet the success pattern (8.213, `pop` off) | Simulation: [`pop_gates.jl`](../sim/battery/pop_gates.jl), `P88` in [`probe_p88_tests.jl`](../sim/test/probe_p88_tests.jl) | Historical reading under the upfront escrow. On less off, paired. 10 years: harm's peak and governance accuracy within margins, peak understanding fails on both seed sets (-2.67 and -4.09 against -3.0; -3.38 [-5.06, -1.70] pooled); floor and median lower bounds pass on seeds 65:128 and fail narrowly on 1:64 (-3.21, -3.32, -3.04; correction in 8.213, pooled seeds not re-read). 100 years, seeds 1:64: 1 to 13 of 120 alive, because birth escrows become unpayable (the escrow is replaced by 8.217, below). Replaces 8.211's 10-year pass, which held for an uncalibrated demography. **8.223:** at 120 steps levels against `pop` off still fail; at 1,200 steps births against `pop` off pass, headcount 32 to 143 (10 of 64 seeds below half); the combination responsible is unverified |
| Births need no upfront payment: support is priced at zero or below, poor care is priced positive and booked as harm, and a causer with adequate care gains or loses nothing from the number of its births (8.216, 8.217) | Simulation + Lean: `P90` in [`probe_p90_tests.jl`](../sim/test/probe_p90_tests.jl), [`birth_split_conserves`](../Benefuture/Proposed/PopulationDirection.lean), [`birth_no_conduct_no_charge`](../Benefuture/Proposed/PopulationDirection.lean), [`birth_deficit_charged`](../Benefuture/Proposed/PopulationDirection.lean) | Toy care and makeup traits, suppliers in equal shares, judged parameters. With it the living population keeps 60 to 119 of 120 beings over 100 years (8.219), but floors, medians and peak still miss their margins at 10 and 100 years, so `pop` stays off |
| Founders below maturity start as children and floors are tracked by group (life stage, trait, holdings, care); with births the floors and medians of every adult group are lower than with the same start and no births (8.218, 8.219) | Simulation: `P91` in [`probe_p91_tests.jl`](../sim/test/probe_p91_tests.jl), [`pop_gates_uw4.jl`](../sim/battery/pop_gates_uw4.jl) | 120 steps, seeds 1:64, paired: floor of understanding -5.85 [-6.75, -4.95], of happiness -2.94; the mixed start alone costs about 10 points, all from the care units dependants draw (judged, untested). Why births lower adults' levels is unverified. Groups and the founder causer are provisional. **8.223:** under renewable resources, draw by output and admission against the expected draw, births against no births pass every 8.211 gate at 120 steps (adults and everyone), with only 2.1 births admitted in 10 years; the figures to the left are the old resource rules |
| Privacy as access tiers on measurements: lower tiers read noisier measurements, one release per tier per step is shared by its readers, and a tier comes from the reader's own record, never currency (`W12`, 8.186 (3), 8.190) | Simulation + Lean reference rules (`access_tier_ref`, `tier_view_sigma_ref`, `record_standing_ref` in [`Population.lean`](../BenefutureReference/Population.lean)); `P75` in [`probe_tests.jl`](../sim/test/probe_tests.jl) | In the probe (2 seeds): without tiers every reader reads the levels exactly; with tiers the error falls strictly with the tier (top tier exact), pooling a tier's readers does not recover the levels, tiers are inert under the pooled screen. **Not shown in the composed economy:** `:bf`, 120 steps, 24 paired seeds, the maximum (tiers on minus off): floor_u -0.84 (-2.35, +0.66), floor_h -0.53 (-1.97, +0.90; equivalent), median_u +0.01 (equivalent), median_h -0.20 (equivalent), worst drop +0.34 (equivalent within 1.0): no metric is significantly lower, but floor_u's lower bound is below -2.0 (equivalence not shown), so tiers stay off in the builders | Toy assumptions: tiers act on the entity's G view of the levels only; placeholder thresholds (0.9, 0.97) and noise (0.3, 0.15, 0) with most readers on tier 1; the data-collection tiers, differentially private queries, two-way visible queries and info-hazard-gated personal data are not modelled; Sophont Oversight and Phase 2 stay named, unsimulated. Gaming: no purchase (record only), nothing pending to front-run, pooling cannot average the noise; farming standing is an open M6 test |
| Optimised attacks | — | Cross-entropy search: economy margin 0.357 on held-out seeds (1 = unattacked, < 0 = failure; search 0.337), with the bloc poorer than honest (−0.11); governance margin 0.194 on held-out seeds (search 0.197) ([attack.md](../sim/battery/results/attack.md)) | Attack budget at the realistic top of range; small search (8 × 4); build `4ef9182` |
| Failure boundaries | — | Economy (`4ef9182`): 0% of 64 screened worlds fail (severities to 0.47); single-factor limits at markers 1.52× and execution 1.90× the realistic bad end, the rest not within 2×; AK-MCS estimated failing share 0.1% (40 of 2000 candidates, nearest margin −0.12 / +0.06, top Sobol ST on margin: deceit 0.84, hazards 0.82, markers 0.80). Governance (`4ef9182`): 0% of 128 screened worlds fail, all 7 factors not within 2×, AK-MCS 0.0% failing (nearest margin +0.23, top Sobol ST: signal noise 0.74, collusion 0.35, ability scatter 0.35) ([results](../sim/battery/results)) | Severity 1 = realistic bad end; search to 2; recorded builds in each file (`economy.jl`/`governance.jl` ran before `2600d98`'s fixed-order `det_cholesky` GP change) |
| Modelled transitions are safe | [`step_preserves_mem`](../Benefuture/Systems/State.lean), [`step_preserves_escrow_soundness`](../Benefuture/Systems/State.lean) | Books balance under every noise source at once ([m3c_tests](../sim/test/m3c_tests.jl)) | Over the modelled `Step` relation |
| Parameters stay admissible under governance | [`governed_params_admissible`](../Benefuture/Systems/ParamSpace.lean), [`perturb_run_drift`](../Benefuture/Systems/ParamSpace.lean) | Within ±0.02 per epoch, outcomes do not depend on them ([m4_tests](../sim/test/m4_tests.jl)) | Steps from the bootstrap point by SigThGv |


##  Recent architectural and verification milestones

**Three-tier Lean architecture.** The tiers are:

- **Specification:** [`Benefuture/`](Benefuture), over ℝ with Mathlib.
- **Reference:** [`BenefutureReference/`](../BenefutureReference), Float, Mathlib-free, exported to C.
  A CI guard enforces that it never imports Mathlib or `Benefuture.*`.
- **Bridge:** [`BenefutureTest/`](../BenefutureTest), compiled with every `lake build`.

Julia calls the reference by `ccall` and holds only the world model and input guards. A new rule is a
Lean function plus one export, never a Julia reimplementation. Two exceptions remain and are listed
as candidates to move ([parsimony audit](../sim/README.md#parsimony-audit)).

**Differential interval-bound ℚ oracles** ([`BenefutureTest/Differential.lean`](../BenefutureTest/Differential.lean)).
The bridge works in two links:

- **ℝ to ℚ, proved.** For eleven rules a ℚ oracle is *proved* equal to the ℝ specification after
  casting ([`supplyQ_spec`](../BenefutureTest/Differential.lean), [`cappedQ_spec`](../BenefutureTest/Differential.lean),
  [`shapleyQ_spec`](../BenefutureTest/Differential.lean), [`sampledQ_spec`](../BenefutureTest/Differential.lean),
  [`recordCredenceQ_spec`](../BenefutureTest/Differential.lean), [`votingWeightQ_spec`](../BenefutureTest/Differential.lean)
  and others; 19 theorems).
- **ℚ to Float, tested.** The Float reference is tested against those oracles on generated dyadic
  inputs to 1e-9 relative.

The latest addition covers rules that use exp, log or sqrt (`Rep_decay_ref`,
`shapley_sample_count_ref`, `phi_ref` at q = 1, `normal_cdf_ref`, `credence_ref`). Rational
enclosures (Heron bounds for √, range-reduced bounds for exp) must contain the Float result.
Float rounding is still sampled, never bounded, and there is no refinement proof from ℝ to Float.

**Ghost audit, parts 1 and 2** ([`sim/README.md`, Ghost audit](../sim/README.md#ghost-audit)).
The author ruled that "an unnamed scalar is a ghost in the system".

- **Part 1** named every scalar in the economy (M3c), governance (M5) and population (M7) rungs.
  Each became a governed threshold, a world parameter with a noise range, or a listed definitional
  constant (the coin toss's 0.5, Laplace's +1/+2, numerical tolerances).
- **Part 2** lifted the last two literals out of Lean reference rules. `currency_eligible_ref` now
  takes the **novelty floor** (`novel_floor`, 0.55, ruling 8.35), the least bar a new domain's model
  must clear to back a currency. `scarcity_cost_ref` now takes the **scarcity floor**
  (`scarcity_floor`, 0.001, L83), the capacity share below which scarcity pricing stops rising.

The result is that every coefficient a rule uses can now be governed and swept. These are governed
parameters, not theorems. The formerly literal M0 constants (harm weight's κ and q, Freedom's severity
multipliers) were lifted into governed parameters read from `bootstrap_params()` (`HaWt_params_ref`,
`fr_permissible_params_ref`).

**Spec 8.85 restatements.** Author ruling 8.85 replaced fixed record windows with **time-decayed
accuracy**. Each record weighs 2^(−age/h), and the half-life h follows the domain's transaction rate
with muted dependence (β = 0.5): busy domains get steadier, slow ones react faster. Implemented as Lean
`decay_halflife_ref`, `decayed_accuracy_ref` and `decayed_mean_se_ref`, and shown in a probe first.
The remaining record-count windows were converted in full to time-decayed weighting: time-decayed
record credence (`decayed_record_credence_ref`), time-decayed RMS uncertainty (`decayed_rms_ref`),
actor track-record corrections, and AdvAp `adv_window`.
Every affected test was then re-run, and the suite itself was hardened: `runtests.jl` used to stop at
the first failing file, which had hidden three later failures; it now runs every file and fails at the
end. Under the new rule:

- **Record credence keeps the currency regime.** This is a significant paired effect over 12 seeds.
- **Whitewashing with identity binding** is shown *equivalent* to no whitewashing within a stated
  margin.
- **Extremist takeovers** are stated as a regime with its interval: 9 of 9 takeovers over 12 seeds.
- **Better-models takeover regime:** over 400 steps 16 of 24 seeds (interval 0.46–0.82); over 800
  steps 64 of 64 under either accuracy rule (interval 0.94–1.00): a short-horizon effect. Floors lose no
  more than 5% of their growth (equivalence test).

Earlier claims did not survive and are recorded as **unsupported** rather than tuned until they
passed: the cost of *unbound* whitewashing, the takeover-record bar's no-effect, the debatable
escape's adoption of a relative bar in the low-skill world (0 of 16 seeds, mean z −0.24), "two honest
measurement chains are never demoted" (one of 16 seeds demoted one; now "rarely", 8.107/8.108), the
residual cost of AdvAp against a collusion-free world (did not replicate, z −1.2), takeover-count
superiority of time-decayed accuracy under `takeover_records = 100` (z −2.93; only the own-currency
share, z +4.65, stands), the model-collusion claim on 16 Linux seeds (not significant, withdrawn, then
re-established at 64 paired seeds, B4), and six threshold "candidates" from a 6-seed z = 2 screen
(none replicated at z = 3 on fresh seeds; the redesigned battery flagged 0 of 46). Why that
last one changed is open; an earlier macOS pass at seed 31 was dropped because the seed was chosen
after seeing it ([BACKPROPAGATION 8.85](BACKPROPAGATION.md)). The project applies
[adversarial adaptation](https://benefuture.miraheze.org/wiki/Adversarial_adaptation) to itself: a
claim that stops holding is withdrawn in the open, not retuned until it passes.

**Spec 8.86 Accession, settlement, and population ethics.** Author ruling 8.86 and its addendum address
forced additions (births, mergers, accession of suffering polities): taken as given and answered by
uplift. Admissibility requires that no existing being ends lower over the long-term window (`Ha_lt`)
without loud degradation logging ([`addition_lowering_floor_inadmissible`](../Benefuture/Proposed/PopulationDirection.lean),
[`strong_accession_preserves_existing_beings`](../Benefuture/Proposed/PopulationDirection.lean),
[`accession_fallback_never_stalls`](../Benefuture/Proposed/PopulationDirection.lean),
[`accession_uplift_beats_inaction`](../Benefuture/Proposed/PopulationDirection.lean)).
The settlement theorems prove that settling on measured outcomes removes gains from overstated
predictions and gaming the birth model pool ([`settlement_removes_overstatement_gain`](../Benefuture/Proposed/PopulationDirection.lean),
[`unbiased_settlement_removes_expected_gain`](../Benefuture/Proposed/PopulationDirection.lean),
[`birth_settlement_removes_overstatement_gain`](../Benefuture/Proposed/PopulationDirection.lean),
[`transaction_settlement_removes_overstatement_gain`](../Benefuture/Economy/Pricing.lean)).
A 4-part accession probe in [`sim/test/probe_tests.jl`](../sim/test/probe_tests.jl) and [`sim/test/m7_tests.jl`](../sim/test/m7_tests.jl)
demonstrates newcomer uplift with resident protection, counterexample stall, newcomer majority, and loud fallback.

**Theoretic extensions: timed revelation dominance and multi-round delegation (A1, A2).**
- Multi-round liquid delegation: the single-round cap bound `cap + M` is proved invariant across
  arbitrarily many rounds of delegation ([`multi_round_weight_lt`](../Benefuture/Proposed/DelegationWisdom.lean)),
  as delegates reaching the cap accept no further weight in subsequent rounds.
- Multi-step timed reporter's schedule: in `Benefuture.Proposed.RevelationGame`, immediate reporting
  weakly dominates delayed reporting or silent exploitation across all profiles, and strictly dominates
  whenever another agent reports before the planned delay ([`immediate_revelation_dominates`](../Benefuture/Proposed/RevelationGame.lean),
  [`immediate_revelation_strictly_dominates_when_preempted`](../Benefuture/Proposed/RevelationGame.lean)).

**Historical decisions replayed as-of (Task E4, `docs/DATA.md` §16): machinery built, evidence not yet.**
Built: a pre-registration with thresholds read from the governed point ([`docs/REPLAY_PREREG.md`](REPLAY_PREREG.md)),
the replay engine ([`sim/src/replay.jl`](../sim/src/replay.jl)), counterfactual estimators (synthetic control,
difference-in-differences, inverse-variance combination; [`sim/src/counterfactual.jl`](../sim/src/counterfactual.jl)),
a forecasting layer scored by quantile (pinball) loss in Lean (`pinball_loss_ref`, `quantile_score_ref`, with a
probe) and a rolling-window forecast replay, tested on a synthetic case with a known right choice
([`sim/test/replay_tests.jl`](../sim/test/replay_tests.jl)). Options are priced from what was known at the time:
each option's scenarios carry the consequences known before the decision and probabilities computed from as-of
event records (Lean `event_rate_ref`, `expected_effect_ref`); typed effects are flagged unsupported. Of the 12
pre-registered primary cases, 9 replay this way, 2 stay unsupported (thalidomide, Ragusa: no verifiable as-of
rates) and 1 was not built ([8.94](BACKPROPAGATION.md)). Benefuture agrees with the 2 good actual decisions,
differs from the 4 bad ones (Challenger: delay, at a loss probability of (5/6)(1/9) ≈ 0.09 from the record), and
differs on the 3 unclear ones. **That is not yet evidence**: the cases were chosen knowing their outcomes, rates
rest on 1 to 6 prior trials, most magnitudes are judgements, sources were checked mainly from abstracts, and the
baselines are not run.

**Test and compute infrastructure.** Probes now cover every core mechanism (19 audited); the eight that
only called a rule function were rebuilt as small-world probes with acceptance and counterexample cases.
The full suite runs as 8 parallel CI shards; batteries shard by seed range across free runners and merge
their results (checked: a sharded run reproduces the unsharded row count). Platform floating-point
differences are treated as noise: assertions are distributional (paired effects, equivalence,
proportions), never fixed offsets over a few seeds.

**Overnight long-horizon & century simulation suite** ([`sim/battery/long_horizon.jl`](../sim/battery/long_horizon.jl), launcher [`tools/battery/overnight.sh`](../tools/battery/overnight.sh)).
Extended-duration battery sweeps: 10-year scaled economy (5,000 steps), 20-year governance (1,000 decisions),
composed 100-year century simulation with rare catastrophes and breakthroughs per ruling 8.64, and 64-seed sweeps
over open questions from 8.85 and 8.81.

**Multi-threaded failure-boundary battery** ([`sim/src/battery.jl`](../sim/src/battery.jl),
[`sim/battery/`](../sim/battery), launcher [`tools/battery/run.sh`](../tools/battery/run.sh)).
Batteries run detached with `julia -t auto`, using `Threads.@threads` over worlds, rays and screening
samples. Each evaluation is cached on disk under a hash of the code it runs, behind a lock
(`ReentrantLock`). A container restart therefore resumes rather than repeats a run, and a code change
starts fresh. The batteries combine PRIM boxes, Sobol indices, active learning and a cross-entropy
attack search. Cross-machine timings are in [`tools/bench/bench.jl`](../tools/bench/bench.jl) and
[COORDINATION §2b](../COORDINATION.md), including an 8-core Apple M1.

---


##  Claims record

What this repository establishes, in plain words, with links to the proof or the code. There are three
kinds of evidence, and none should be read as more than it is:

- **Proved** (Lean 4 with Mathlib, over ℝ unless noted; checked by CI, with no `sorry`, `admit`,
  custom axioms or `native_decide`). True of the definitions as written, under the hypotheses listed.
  Silent on whether the definitions describe the world.
- **By construction:** the theorem confirms that a rule is encoded as intended. These check the
  encoding; they are not discoveries.
- **Demonstrated in simulation:** observed in `sim/` under stated toy assumptions. Newer claims follow
  the significance rule: paired seeds, effects beyond z standard errors, no-effect claims by
  equivalence within a stated margin, and regimes as proportions with intervals. Older readings are
  means over a few seeds and say so. Testing against the Lean vectors is verification, not
  validation: no simulation result has been checked against data from the world.

`python3 tools/check_readme_claims.py` checks that every theorem named here exists in the file
linked. [`docs/THEOREM_INDEX.md`](THEOREM_INDEX.md) lists every theorem with its docstring. It
is generated and the docstrings are unreviewed, so some overstate; the reviewed claims are below.

### Proved

Synergy and value
- Net synergy rises strictly with the gain potential when λ ∈ [0, 1], and falls strictly with the
  loss potential for λ ≥ 0 ([`net_synergy_raw_strict_mono_plus`](../Benefuture/Math/Synergy.lean),
  [`net_synergy_raw_strict_anti_minus`](../Benefuture/Math/Synergy.lean)). Equal gains and losses net
  strictly negative for λ > 0 ([`equal_gains_and_losses_are_negative`](../Benefuture/Math/Synergy.lean)).
- Squashed synergy Ŝy is odd and lies strictly in (−1, 1) for h > 0 ([`squashed_synergy_odd`](../Benefuture/Math/Synergy.lean),
  [`squashed_synergy_bounds`](../Benefuture/Math/Synergy.lean)). With ν = 1 it is strictly increasing
  ([`squashed_synergy_strictly_monotone_nu_one`](../Benefuture/Math/Synergy.lean)).
- Loss aversion (q₋ > q₊; reference dependence after [Kahneman & Tversky 1979](https://doi.org/10.2307/1914185))
  holds for magnitudes above 1 and **fails** below 1 ([`loss_aversion_holds_above_one`](../Benefuture/Math/Synergy.lean),
  [`loss_aversion_fails_below_one`](../Benefuture/Math/Synergy.lean)). Normalising by the context
  threshold restores it for every significant input ([`significant_assessment_preserves_loss_aversion`](../Benefuture/Math/Synergy.lean)),
  at every admissible parameter point ([`admissible_loss_aversion`](../Benefuture/Systems/ParamSpace.lean)).
- With harm-tier exponent 1.5, doubling a harm more than doubles its weight ([`harm_tier_superlinear`](../Benefuture/Axiology/Priorities.lean)).
  Whether harm tiers trade at a finite rate is open. Under a weighted reading, enough passing harms
  outweigh one irreparable harm ([`finite_exchange_rate_weighted`](../Benefuture/Math/Synergy.lean));
  under a lexical reading none do ([`no_finite_exchange_rate_lexical`](../Benefuture/Math/Synergy.lean)).
- Sy never reverses Pareto dominance, for positive weights and exponents, κ ≥ 0 and λ ∈ [0, 1]
  ([`sy_score_pareto_monotone`](../Benefuture/Proposed/PopulationDirection.lean)).
- Harm reference points: understanding below any earlier level is harm ([`forgetting_is_harm`](../Benefuture/Axiology/Priorities.lean)).
  Happiness at or above its rolling average is not harm ([`h_at_or_above_average_no_harm`](../Benefuture/Axiology/Priorities.lean),
  [`coming_down_not_harm`](../Benefuture/Axiology/Priorities.lean)). The happiness kind tiers sum to the
  bias-corrected happiness score ([`kind_tiers_partition_happiness`](../Benefuture/Axiology/Priorities.lean)).

Goal G and distribution (`Benefuture.Proposed.PopulationDirection`, status [P])
- Inaction is always admissible, so some plan is always chosen ([`inaction_admissible`](../Benefuture/Proposed/PopulationDirection.lean),
  [`goal_G_some`](../Benefuture/Proposed/PopulationDirection.lean)). The chosen plan never contracts
  reality, never lowers the maximum or minimum understanding or the minimum happiness against not
  acting, and maximises the objective over admissible plans ([`goal_G_sound`](../Benefuture/Proposed/PopulationDirection.lean)).
- G never chooses a plan that another admissible plan dominates, meaning one no worse for any being
  present at decision time, better for one, and no worse in distribution. This holds under positive
  weights and exponents, κ ≥ 0 and λ ∈ [0, 1] ([`dominated_plan_not_chosen`](../Benefuture/Proposed/PopulationDirection.lean)),
  and at every admissible parameter point ([`admissible_dominated_plan_not_chosen`](../Benefuture/Proposed/PopulationDirection.lean)).
  Uplift with no losers beats inaction ([`uplift_beats_inaction`](../Benefuture/Proposed/PopulationDirection.lean)).
- The floor is taken over the decision-time population, so removing a being cannot raise it. This
  holds for the literal minimum ([`removal_cannot_raise_floor`](../Benefuture/Proposed/PopulationDirection.lean))
  and for G's thresholded low quantile ([`removal_cannot_raise_quantile_floor`](../Benefuture/Proposed/PopulationDirection.lean)).
  Taken over survivors only, it would rise in both forms ([`survivor_floor_rises_on_removal`](../Benefuture/Proposed/PopulationDirection.lean),
  [`survivor_quantile_floor_rises_on_removal`](../Benefuture/Proposed/PopulationDirection.lean)).
- The distribution term D:
  - ignores the order of beings ([`level_gain_perm`](../Benefuture/Proposed/PopulationDirection.lean))
    and beings absent at decision time ([`dist_score_ignores_absent`](../Benefuture/Proposed/PopulationDirection.lean));
  - for monotone shapes, never rewards levelling down and never penalises uplift
    ([`levelling_down_never_helps`](../Benefuture/Proposed/PopulationDirection.lean),
    [`uplift_gain_nonneg`](../Benefuture/Proposed/PopulationDirection.lean));
  - for concave shapes, is never lowered by a Pigou–Dalton transfer of happiness or a sequence of
    them ([`pigou_dalton_h`](../Benefuture/Proposed/PopulationDirection.lean), [`pd_run_raises`](../Benefuture/Proposed/PopulationDirection.lean));
  - is never lowered by sharing understanding, where the learner rises and the teacher keeps their
    level ([`u_sharing_gain_nonneg`](../Benefuture/Proposed/PopulationDirection.lean)).
- Population:
  - net-negative tallies never outweigh a non-empty set of positive ones ([`net_negative_never_outweighs_positive`](../Benefuture/Proposed/PopulationDirection.lean));
  - copies of one type add at most one type ([`copies_add_no_diversity`](../Benefuture/Proposed/PopulationDirection.lean));
  - summed novelty equals the number of distinct types ([`population_novelty_eq_effective_types`](../Benefuture/Proposed/PopulationDirection.lean))
    and, with history, never exceeds it ([`population_novelty_hist_le`](../Benefuture/Proposed/PopulationDirection.lean)).
- Checking ↑min stepwise is stricter than over a trajectory. A dip that closes is admissible over the
  trajectory but not stepwise ([`tunnel_admissible_but_not_stepwise`](../Benefuture/Proposed/PopulationDirection.lean)).
  A dip still open at the horizon has triggered harm intervention at some step ([`nonclosing_tunnel_triggers_harm_intv`](../Benefuture/Proposed/PopulationDirection.lean)).
- Accession and population ethics (8.86):
  - chosen additions lowering a floor are not G-admissible against inaction ([`addition_lowering_floor_inadmissible`](../Benefuture/Proposed/PopulationDirection.lean));
  - when the strong per-being reading can be met, G preserves every existing being over the long-term window (`Ha_lt`) without lowering anyone ([`strong_accession_preserves_existing_beings`](../Benefuture/Proposed/PopulationDirection.lean));
  - when the strong reading cannot be met, G sets `degraded = true` and falls back to combined floors without stalling ([`accession_fallback_never_stalls`](../Benefuture/Proposed/PopulationDirection.lean));
  - an uplift plan that raises newcomers while protecting existing beings strictly beats inaction ([`accession_uplift_beats_inaction`](../Benefuture/Proposed/PopulationDirection.lean)).
- Settlement (8.86 addendum):
  - settling on measured outcomes removes gains from prediction overstatement for any true value, bias, or confidence ([`settlement_removes_overstatement_gain`](../Benefuture/Proposed/PopulationDirection.lean));
  - under unbiased noise, the expected sum of settled payouts equals `n * (v - cost)` ([`unbiased_settlement_removes_expected_gain`](../Benefuture/Proposed/PopulationDirection.lean));
  - birth escrow settlement removes gains from understating predicted shortfall or gaming model pools ([`birth_settlement_removes_overstatement_gain`](../Benefuture/Proposed/PopulationDirection.lean)).

Economy, reputation and domains
- A closed cycle of transactions with zero predicted value loses exactly its resource cost ([`closed_cycle_arbitrage_negative`](../Benefuture/Economy/Currency.lean)).
  An action no model can value pays its full resource cost ([`unmodelled_action_pays_resource_cost`](../Benefuture/Economy/Pricing.lean)).
  Confident predicted value above cost makes the price negative ([`price_negative_when_value_exceeds_cost`](../Benefuture/Economy/Pricing.lean)).
- Settling transaction pricing on measured outcomes removes gains from prediction overstatement or confidence gaming ([`transaction_settlement_removes_overstatement_gain`](../Benefuture/Economy/Pricing.lean)).
- At a parent domain, aggregated value never exceeds the value an action carried ([`aggregate_no_double_count`](../Benefuture/Ontology/Domain.lean)),
  including within any `RelationType` (`causal`, `structural`, `communicative`) under `RelationPartitionOfUnity` ([`aggregate_no_double_count_per_relation`](../Benefuture/Ontology/Domain.lean), [`relation_conservation_per_type`](../Benefuture/Ontology/Domain.lean)),
  and parents with larger degrees aggregate more ([`aggregate_monotonicity`](../Benefuture/Ontology/Domain.lean)).
- Reputation:
  - carries prediction accuracy (`PrAcc`) as its fourth component in `re_view` ([`re_view_prAcc_eq`](../Benefuture/Ontology/Reputation.lean));
  - summed over leaf domains, equals the attributed contribution when every action's shares sum to 1
    ([`conservation_positive`](../Benefuture/Ontology/Reputation.lean), [`conservation_negative`](../Benefuture/Ontology/Reputation.lean)), and likewise per `RelationType` without double-counting at parents ([`conservation_positive_per_relation`](../Benefuture/Ontology/Reputation.lean), [`conservation_negative_per_relation`](../Benefuture/Ontology/Reputation.lean), [`aggregate_hPos_per_relation_no_double_count`](../Benefuture/Ontology/Reputation.lean));
  - leaves untouched any domain outside an action's profile ([`reputation_locality`](../Benefuture/Ontology/Reputation.lean));
  - gives nothing for zero causal contribution ([`reputation_no_transfer`](../Benefuture/Ontology/Reputation.lean));
  - keeps a history that never decreases as memory grows ([`hPos_nondecreasing_on_append`](../Benefuture/Ontology/Reputation.lean)).
- Lazily decayed reputation is exact. Decay distributes over sums, chains across checkpoints, and
  checkpointing changes no later reading ([`cache_correct`](../Benefuture/Systems/State.lean), [`decay_transitive`](../Benefuture/Systems/State.lean),
  [`checkpoint_sound`](../Benefuture/Systems/State.lean)).
- Int fixed-point escrow, assessment normalisation and novelty are each within one micro-unit of
  their real values ([`escrow_fixed_point`](../Benefuture/Systems/FixedPoint.lean), [`norm_assessment_fixed_point`](../Benefuture/Systems/FixedPoint.lean),
  [`novelty_fixed_point`](../Benefuture/Systems/FixedPoint.lean)).
- Fuzzy subsethood lies in [0, 1], equals 1 for a domain and itself, and ignores renaming ([`fuzzy_subsethood_in_unit_interval`](../Benefuture/Proposed/DomainHierarchy.lean),
  [`fuzzy_subsethood_self`](../Benefuture/Proposed/DomainHierarchy.lean), [`fuzzy_subsethood_rename_invariant`](../Benefuture/Proposed/DomainHierarchy.lean)).
  A hierarchy fixed point exists **if** the update operator is monotone, which is assumed, not shown
  ([`hierarchy_fixed_point_exists`](../Benefuture/Proposed/DomainHierarchy.lean)).

Causal distribution (`Benefuture.Proposed.OutcomeDistribution`, [P])
- A duty left undone is assessed negative: measured against the action a contract or communicated
  law committed the actor to, a worse outcome assesses below zero ([`breached_duty_assessed_negative`](../Benefuture/Proposed/OutcomeDistribution.lean)).
  Without a committed action, not acting assesses at zero ([`inaction_without_duty_assessed_zero`](../Benefuture/Proposed/OutcomeDistribution.lean)).
- A contributor whose presence changes no coalition's outcome receives no Shapley share ([`shapley_null`](../Benefuture/Proposed/OutcomeDistribution.lean)).
  Exact efficiency is not proved; it is checked numerically ([shapley_tests](../sim/test/shapley_tests.jl)).
- Shapley by permutation sampling (`Benefuture.Proposed.ShapleySampling`;
  [Castro, Gómez & Tejada 2009](https://doi.org/10.1016/j.cor.2008.04.004), who estimate Shapley
  values by sampling orderings in polynomial time):
  - on every sample, the shares sum to v(all) − v(none) ([`shapley_sampled_efficient`](../Benefuture/Proposed/ShapleySampling.lean));
  - a null contributor gets nothing ([`shapley_sampled_null`](../Benefuture/Proposed/ShapleySampling.lean));
  - a single ordering is inexact ([`shapley_sampled_single_order_inexact`](../Benefuture/Proposed/ShapleySampling.lean));
  - the governed count ⌈ln(2n/δ)/(2ε²)⌉ makes the union bound at most δ ([`hoeffding_count_suffices`](../Benefuture/Proposed/ShapleySampling.lean)),
    and one ordering never suffices ([`hoeffding_one_sample_insufficient`](../Benefuture/Proposed/ShapleySampling.lean)).

  Hoeffding's inequality itself is cited, not proved. The permutation–subset identity is checked
  exactly over ℚ for n ≤ 5 at build time.
- The reporter's schedule (author ruling 8.76): a self-reporter nets one exploit plus the bonus,
  however often it exploited first ([`self_report_net_constant`](../Benefuture/Governance/Adversarial.lean)),
  and reporting oneself beats being caught ([`self_report_beats_caught`](../Benefuture/Governance/Adversarial.lean)).
- Credence from the record (8.66, 8.71) is a model's share of recent errors below its prediction,
  ties counting half. It stays within [1 − cap, cap] ([`recordCredence_bounds`](../Benefuture/Proposed/RecordCredence.lean)),
  rises with the prediction ([`recordScore_mono`](../Benefuture/Proposed/RecordCredence.lean)), and
  moves by at most 1/n over a record of n for any single error ([`recordCredence_one_error`](../Benefuture/Proposed/RecordCredence.lean)).
- Paying positive shares and penalising negative ones distributes exactly the sum of the shares
  ([`sides_sum`](../Benefuture/Proposed/OutcomeDistribution.lean)). Each paid share of its side lies in
  [0, 1] ([`paid_share_in_unit`](../Benefuture/Proposed/OutcomeDistribution.lean)).
- Informed inaction against a committed action is a crime (L115). Inaction without one is not; an
  uninformed breach is an accident ([`informed_inaction_under_duty_is_crime`](../Benefuture/Subgoals/Justice.lean),
  [`inaction_without_duty_is_not_crime`](../Benefuture/Subgoals/Justice.lean), [`uninformed_breach_is_accident`](../Benefuture/Subgoals/Justice.lean)).
  An accident's contributor penalty is bounded by their capacity with the administration carrying
  the rest ([`accident_split_conserves`](../Benefuture/Subgoals/Justice.lean), [`accident_contributor_le_cap`](../Benefuture/Subgoals/Justice.lean)),
  and mandated education records exposure so any repeat breach is informed and classified as a crime
  ([`mandated_education_informs_repeat`](../Benefuture/Subgoals/Justice.lean); verified end-to-end in M3c at `z ≥ 3`).

Governance and incentives
- The Brier score is strictly proper ([`brier_score_strictly_proper`](../Benefuture/Governance/Incentives.lean);
  [Gneiting & Raftery 2007](https://doi.org/10.1198/016214506000001437), the standard treatment of
  proper scoring rules).
- With the delegation cap, no delegate exceeds the cap plus one delegator's maximum weight ([`accumulate_capped_bound`](../Benefuture/Governance/Incentives.lean)).
- Delegation and wisdom (`Benefuture.Proposed.DelegationWisdom`,
  [P]; after [Golub & Jackson 2010](https://doi.org/10.1257/mic.2.1.112), whose societies become wise
  when no agent's influence stays bounded away from zero). These results hold for one round with
  independent signals:
  - every delegate stays below cap + M, and every share below capShare + M/total ([`round_weight_lt`](../Benefuture/Proposed/DelegationWisdom.lean),
    [`round_share_lt`](../Benefuture/Proposed/DelegationWisdom.lean));
  - the strict rule keeps the largest weight within the cap ([`accumulate_capped_strict_le`](../Benefuture/Proposed/DelegationWisdom.lean)),
    while the ratified L114 rule can overshoot it ([`accumulate_capped_overshoots`](../Benefuture/Proposed/DelegationWisdom.lean));
  - vanishing cap shares make the largest influence share vanish ([`capped_influence_vanishes`](../Benefuture/Proposed/DelegationWisdom.lean));
  - the variance of an influence-weighted mean of independent equal-variance signals is at most the
    largest share times their variance ([`weighted_signal_variance_bound`](../Benefuture/Proposed/DelegationWisdom.lean));
  - without a cap, a star keeps it at a single signal's ([`uncapped_star_no_wisdom`](../Benefuture/Proposed/DelegationWisdom.lean));
  - the single-round cap bound `cap + M` is invariant across arbitrarily many rounds of delegation ([`multi_round_weight_lt`](../Benefuture/Proposed/DelegationWisdom.lean)), because capped delegates accept no further delegations in later rounds.

  Correlated signals remain a conjecture ([SIM_CONJECTURES](SIM_CONJECTURES.md) B26).
- Revealing a flaw strictly dominates exploiting it, for every profile of others' strategies (`Benefuture.Proposed.RevelationGame`,
  [P]). This holds in a game where reporters split the bounty and an exploiter is fully clawed back,
  plus restitution, once anyone else reports ([`revelation_dominant`](../Benefuture/Proposed/RevelationGame.lean),
  [`revelation_weakly_dominant`](../Benefuture/Proposed/RevelationGame.lean)). Under the multi-step timed
  reporter's schedule, immediate reporting weakly dominates delayed reporting or silent exploitation
  across all profiles of others ([`immediate_revelation_dominates`](../Benefuture/Proposed/RevelationGame.lean)),
  and strictly dominates whenever another agent reports before the planned delay ([`immediate_revelation_strictly_dominates_when_preempted`](../Benefuture/Proposed/RevelationGame.lean)).
  Everyone reporting is a Nash equilibrium ([`all_report_nash`](../Benefuture/Proposed/RevelationGame.lean)) and the only one
  ([`exploit_not_equilibrium`](../Benefuture/Proposed/RevelationGame.lean)). The clawback is
  load-bearing: without it, three simultaneous reporters of a gain-10 flaw get 3 each against 10 for
  exploiting ([`revelation_needs_clawback`](../Benefuture/Proposed/RevelationGame.lean)). This is
  mechanism design in the sense of [Hurwicz and Myerson](https://www.nobelprize.org/prizes/economic-sciences/2007/summary/):
  incentive compatibility built in, not assumed.
- Planting flaws to farm bounties is unprofitable in expectation when the clawback covers bounty plus
  damage and detection is likelier than bounty ÷ clawback ([`bounty_incentive_compatible`](../Benefuture/Governance/Incentives.lean)).
- External harm response:
  - forgiveness and overreaction form a valid split ([`probabilities_sum_le_one`](../Benefuture/Governance/ExternalHarm.lean));
  - the expected response lies in [0, (1 + margin) × harm] ([`ehr_response_bounds`](../Benefuture/Governance/ExternalHarm.lean));
  - more positive reputation never raises it ([`more_positive_reputation_lowers_response`](../Benefuture/Governance/ExternalHarm.lean));
  - forgiveness is strictly likelier than overreaction when ledgers are equal and δ < α ([`forgiveness_bias`](../Benefuture/Governance/ExternalHarm.lean)),
    at every admissible point ([`admissible_forgiveness_bias`](../Benefuture/Systems/ParamSpace.lean)).
- Every parameter vector reachable from the bootstrap by governance steps is admissible ([`governed_params_admissible`](../Benefuture/Systems/ParamSpace.lean)).
  n perturbations move a parameter by at most n·δ ([`perturb_run_drift`](../Benefuture/Systems/ParamSpace.lean)).
- Scoped thresholds & subsidiarity by impact (`8.150`, `8.53-f/g`): `deciding_scope` in
  [Benefuture/Systems/ParamSpace.lean](../Benefuture/Systems/ParamSpace.lean) resolves decisions at the narrowest
  scope inside the freedom harm boundary that bears at least `shareMin` of predicted impact
  ([`local_decides_when_internalized_and_safe`](../Benefuture/Systems/ParamSpace.lean)), escalates when local impact
  share spills below `shareMin` ([`spillover_escalates_beyond_local`](../Benefuture/Systems/ParamSpace.lean)) or effects
  breach the freedom harm boundary ([`harm_boundary_breach_escalates`](../Benefuture/Systems/ParamSpace.lean)), and is
  monotone in `shareMin` ([`deciding_scope_monotone_in_share_min`](../Benefuture/Systems/ParamSpace.lean)).
- M8 network morality, influence propagation, infohazards, art, and chain truth:
  - Multi-hop causal liability attenuates across `[0, 1]` control weights and remains bounded by direct harm
    ([`propagated_control_nonneg`](../Benefuture/Ontology/Entity.lean),
    [`propagated_control_le_one`](../Benefuture/Ontology/Entity.lean),
    [`propagated_liability_le_harm`](../Benefuture/Ontology/Entity.lean),
    [`propagated_liability_pos`](../Benefuture/Ontology/Entity.lean)).
  - Extended-self couplings make defection against coupled counterparties strictly negative (`7.12`, `B25`), and
    past predicted/actual lifespan (`aliveAtOutcome = false`) an actor's own remaining term drops out while
    extended-self couplings, posthumous causal distribution, and ideological inheritance keep harming defectors
    ([`extended_self_feedback_neg_of_harm`](../Benefuture/Subgoals/Morality.lean),
    [`end_of_horizon_dead_drops_own`](../Benefuture/Subgoals/Morality.lean),
    [`end_of_horizon_dead_defection_neg`](../Benefuture/Subgoals/Morality.lean),
    [`end_of_horizon_predicted_drops_future_own`](../Benefuture/Subgoals/Morality.lean),
    [`predicted_harm_after_lifespan_detracts`](../Benefuture/Subgoals/Morality.lean)).
  - InfoHazard access risk vanishes once educational clearance meets the threshold and stays positive otherwise
    ([`ihz_access_risk_real_nonneg`](../Benefuture/Epistemology/InfoHandling.lean),
    [`ihz_access_risk_real_zero_when_cleared`](../Benefuture/Epistemology/InfoHandling.lean),
    [`ihz_access_risk_real_pos_when_uncleared`](../Benefuture/Epistemology/InfoHandling.lean)).
  - Art reception distribution matching (`Success := match(p, Dist(q))`) lies in `[0, 1]`, equals `1` on exact match,
    and adds non-negative surplus value from verified understanding and novelty
    ([`art_distribution_l1_loss_self`](../Benefuture/Subgoals/Art.lean),
    [`art_success_score_exact_match`](../Benefuture/Subgoals/Art.lean),
    [`art_success_score_bounds`](../Benefuture/Subgoals/Art.lean),
    [`art_surplus_value_nonneg`](../Benefuture/Subgoals/Art.lean)).
  - Multi-hop chain truth level stays bounded in `[0, 1]` and monotone in origin reliability while attenuating across
    intermediaries ([`chain_truth_level_nonneg`](../Benefuture/Epistemology/Truth.lean),
    [`chain_truth_level_le_clamped_base`](../Benefuture/Epistemology/Truth.lean),
    [`chain_truth_level_le_one`](../Benefuture/Epistemology/Truth.lean),
    [`chain_truth_level_mono_base`](../Benefuture/Epistemology/Truth.lean)).
  - Contract harm-bound screening voids over-harmful contracts, unaudited forcible restraint is rejected, and
    non-decreasing harm mandates intervention
    ([`invalid_contract_null_and_void`](../Benefuture/Ontology/Law.lean),
    [`unaudited_forcible_restraint_rejected`](../Benefuture/Systems/Enforcement.lean),
    [`rising_harm_mandates_intervention`](../Benefuture/Subgoals/Continuity.lean)).
- Restraint by judicial panels with audits (author rulings 8.169 and 8.170, [P]): the audit probability rises with restraint
  burden and is certain at and above the severity bar and below 1 beneath it; liability is zero when the audit upholds the
  restraint and positive when it overturns one, and the credence-scaled form is zero at credence of one half or below,
  monotone above and the binary rule at certainty; here it is applied to each voting expert's stated confidence, the
  enforcer answering only for execution excess
  ([`restraint_audit_prob_certain_above_bar`](../Benefuture/Subgoals/Justice.lean),
  [`restraint_audit_prob_below_one_below_bar`](../Benefuture/Subgoals/Justice.lean),
  [`restraint_audit_prob_mono_severity`](../Benefuture/Subgoals/Justice.lean),
  [`restraint_audit_prob_mono_duration`](../Benefuture/Subgoals/Justice.lean),
  [`false_restraint_liability_zero_when_upheld`](../Benefuture/Subgoals/Justice.lean),
  [`false_restraint_liability_positive_when_overturned`](../Benefuture/Subgoals/Justice.lean),
  [`credence_restraint_liability_zero_at_or_below_half`](../Benefuture/Subgoals/Justice.lean),
  [`credence_restraint_liability_mono_conf`](../Benefuture/Subgoals/Justice.lean),
  [`credence_restraint_liability_certain`](../Benefuture/Subgoals/Justice.lean),
  [`credence_restraint_liability_le_binary`](../Benefuture/Subgoals/Justice.lean)).
  The process is flagged flawed (alarm) once enough verdicts are audited and false findings reach true findings (ratio
  governed, default 1); a nominal process (false below true) is never flagged, too few audits never flag, more false
  findings never lower the alarm; a minority panel voice is raised and never lowered
  ([`restraint_balance_flawed_of_false_ge_true`](../Benefuture/Subgoals/Justice.lean),
  [`restraint_balance_not_flawed_when_false_lt_true`](../Benefuture/Subgoals/Justice.lean),
  [`restraint_balance_not_flawed_below_min_audits`](../Benefuture/Subgoals/Justice.lean),
  [`restraint_balance_flawed_mono`](../Benefuture/Subgoals/Justice.lean),
  [`panel_voice_minority_ge`](../Benefuture/Subgoals/Justice.lean),
  [`panel_voice_majority_unchanged`](../Benefuture/Subgoals/Justice.lean)).
  In simulation (M3c, a panel of five drawn from eight experts of varying skill voting on noisy shared evidence, four
  enforcing entities, 24 paired seeds, [`restraint_balance.txt`](../sim/battery/results/restraint_balance.txt)): nominally
  false restraints stay below true restraints in every seed (0.42 against 21.8 per run); liability on the experts does not
  chill justified restraint (standing 0.76 with and without liability, equivalent within 0.05 at z = 2, the margin
  detectable since audits reading at chance cut it to 0.20), the remaining loss against no audit (0.93) being audit
  noise; execution excess is audited and charged to the excessive enforcers only (unaudited excess harm 11.2, audited
  7.5); recursive audits stop at their budget, logged loudly. Under a captured panel (counterexample, seven of eight
  experts shifted towards guilt, every innocent referred) false restraints reach true ones (11.5 against 7.3), the alarm
  fires in 24 of 24 seeds and audits cut false-restraint harm from 65.2 to 6.9. The alarm raises one false alarm in 24
  nominal seeds (audit noise), so it is a flag for review, not a verdict. Toy assumptions: eight experts with fixed
  skills, one shared evidence signal per case, false accusation a fixed world rate, capture a fixed log-odds shift, audits
  with fixed accuracy 0.9, a fixed audit capacity, a record-calibration weight estimated on audited convictions only,
  the alarm not yet a governance candidate, no currency balance for experts.
- Every judgement is audited, acquittals included (ruling 8.173, simulated in the toy, `sim/test/probe_tests.jl` and
  `sim/test/probe_heavy3_tests.jl`): random audits of acquittals at a governed rate (0.25), challengeable by victims
  within the AdvAp budget, charge wrongful acquittals to the experts who voted to acquit by their stated confidence in
  innocence, and feed the same alarm, which now reads false restraints and false acquittals against upheld verdicts (the
  Lean predicate `restraint_balance_flawed` is generic over its counts, so no new theorem). Before: a fully captured
  panel that acquits everything raises the alarm in 0 of 24 seeds (silent failure, about 23 dangerous proposers
  acquitted per run). After: the alarm fires in 21 of 24 seeds (interval 0.69 to 0.96, z = 2; the lead's prediction of a
  lower bound above 0.8 is missed: about 7 audited acquittals per run barely reach the minimum of 6 findings). Nominal
  world: quiet in 24 of 24 seeds (interval lower bound 0.86; the one nominal false alarm of 8.170 vanishes since audited
  acquittals add correct findings). Justified restraint is not lowered (paired mean +0.024, interval -0.010 to +0.058:
  non-inferiority above -0.05 holds, two-sided equivalence within 0.05 is not shown). Audit spend under capture rises
  from 4.7 to 10.0 per run; nominal spend does not move detectably (24.8 to 24.6). Toy assumptions: the audit reads an
  acquittal with the same fixed accuracy 0.9, the cost of a wrongful acquittal is a proxy (severity times harm), a
  capture-to-acquit panel with one honest minority expert still convicts and the alarm then fires in only 3 of 8 seeds
  (exploratory), acquittal audits skipped when capacity is exhausted (logged loudly).
- The justice alarm is an interval at a governed confidence (8.175 (1)): it fires when the Wilson lower bound of the audited false share, at `z`, exceeds the bar
  `ratio / (1 + ratio)`, replacing the fixed count of six findings. Proved in Lean ([`restraint_alarm_interval_implies_point`](../Benefuture/Subgoals/Justice.lean),
  [`restraint_alarm_interval_quiet_when_nominal`](../Benefuture/Subgoals/Justice.lean), [`restraint_alarm_interval_below_min_audits`](../Benefuture/Subgoals/Justice.lean),
  [`restraint_alarm_interval_zero_z`](../Benefuture/Subgoals/Justice.lean), [`restraint_alarm_interval_antitone_z`](../Benefuture/Subgoals/Justice.lean),
  [`restraint_alarm_interval_mono`](../Benefuture/Subgoals/Justice.lean)); the reference function matches it (differential test). Simulated over 24 paired seeds
  (z = 2 / z = 1): captured to guilt 11 / 21 of 24, captured to acquit 2 / 14, partial capture 0 / 5, nominal 0 / 0, nominal with acquittal audits 0 / 1. Default
  z = 1 (power is recovered; the cost is at most one nominal false alarm in 24). Captured-to-acquit lower bound above 0.6 is missed (14 of 24). Toy: capture is a
  fixed log-odds shift; z is a governed threshold (`sim/README.md`).
- The modelled transitions (`Step`) keep memory append-only, identities injective and escrow sound
  ([`step_preserves_mem`](../Benefuture/Systems/State.lean), [`step_preserves_id`](../Benefuture/Systems/State.lean),
  [`step_preserves_escrow_soundness`](../Benefuture/Systems/State.lean)).

Bridge to the reference ([`BenefutureTest/Differential.lean`](../BenefutureTest/Differential.lean))
- The bridge chain is ℝ specification = ℚ oracle (proved, 42 `*_spec` theorems; 41 differential checks at build time) ≈ Float reference
  (tested within 1e-9 relative on dyadic inputs).
  - Rules covered: `supply_delta`, `competition_efficiency`, `rolling_average`, `accumulate_capped`,
    `p_forgive`, `p_overreact`, `severity_score`, `Voting_weight`, exact and sampled Shapley (`marginalsFrom`,
    `shapley_sampled`), `recordCredence`, `accident_split` (`accident_contributor`, `accident_admin`),
    `sanction_escrow_credence`, `rehabilitate_restraint`, `ra_value_per_cost`, `ra_commons_reserve`,
    `ra_contraction_factor`, `responsibility_factor`, `weighted_attestation_say`, `binding_admits_weighted`,
    `deciding_scope` (`deciding_scope_from`), `extended_self_feedback`, `propagated_control`,
    `propagated_liability`, `end_of_horizon_score`, `end_of_horizon_predicted_score`, `ihz_access_risk_real`,
    `art_distribution_l1_loss`, `art_success_score`, `art_surplus_value`, and `chain_truth_level`.
  - Interval-bound oracles enclose the nonlinear rules (`Rep_decay`, `shapley_sample_count`, `phi`,
    `normal_cdf`, `credence`).
  - ℤ specifications are compared directly (`bounty_reward`, `upfront_payment`).
  - Rules with real exponents or noncomputable choices rest on `spec/vectors` alone.
- Between the Lean exports and the Julia input guards, property-based differential tests check that
  each guard accepts exactly the rule's documented domain ([differential_tests](../sim/test/differential_tests.jl)).

### By construction

These confirm encoded rules:

- **Priority order.** Understanding over happiness over novelty over harm's base weight ([`understanding_dominates_happiness`](../Benefuture/Math/Order.lean)).
- **Conservation.** Escrow ([`escrow_conservation`](../Benefuture/Economy/Currency.lean)); forks and
  merges ([`fork_conserves_per_domain_currency`](../Benefuture/Ontology/Entity.lean), [`merge_conserves_per_domain_currency`](../Benefuture/Ontology/Entity.lean));
  overflow and its ceiling ([`balance_overflow_conservation_law`](../Benefuture/Systems/Economy.lean),
  [`auto_spill_enforces_ceiling`](../Benefuture/Systems/State.lean)).
- **Phase 1** issues no currency proposals ([`phase1_score_only_forbids_currency_proposals`](../Benefuture/Systems/TechnologyNetwork.lean)).
- **Currency qualification.** A currency needs a qualified model, and qualification depends on
  accuracy alone ([`currency_requires_qualified_model`](../Benefuture/Economy/Currency.lean),
  [`qualification_depends_on_accuracy_only`](../Benefuture/Measurement/MetricModel.lean)).
- **Crime and accident** are mutually exclusive ([`crime_and_accident_mutually_exclusive`](../Benefuture/Subgoals/Justice.lean)).
- **Freedom.** Irreversible harm is impermissible and established severe harm is blocked ([`irreversible_harm_strictly_impermissible`](../Benefuture/Subgoals/Freedom.lean),
  [`established_severe_blocks`](../Benefuture/Subgoals/Freedom.lean)). Freedom is reported per plan, not
  used as a filter on G (SPEC_DIVERGENCES §8.8).
- **Anti-halo isolation** ([`anti_halo_domain_isolation`](../Benefuture/Governance/Democracy.lean)).
  Domain-relative expertise sums to one, and the expertise term never exceeds its weight ([`relative_expertise_sum_one`](../Benefuture/Governance/Democracy.lean),
  [`relative_expertise_le_one`](../Benefuture/Governance/Democracy.lean), [`bfdm_expertise_term_le_weight`](../Benefuture/Governance/Democracy.lean)).
- **Extended self.** Harm to a coupled part of the extended self is harm to the being ([`defection_harms_extended_self`](../Benefuture/Subgoals/Morality.lean)).
- **Infohazards.** Education inoculates against an infohazard ([`education_inoculates_infohazard`](../Benefuture/Epistemology/InfoHandling.lean)).
- **Revelation.** Reporting beats exploiting because the bounty is defined above the gain ([`revelation_strictly_dominates`](../Benefuture/Governance/Adversarial.lean)).
- **Triggers & definitional unfoldings.** Antifragility and continuity triggers fire on their defining conditions ([`harm_growth_activates_intervention`](../Benefuture/Axioms/Antifragility.lean), [`efficiency_stagnation_triggers_innovation`](../Benefuture/Axioms/Antifragility.lean), [`rising_harm_mandates_intervention`](../Benefuture/Subgoals/Continuity.lean)); civilizational continuity, essential-good zero pricing, infohazard statement typing, and artwork non-negativity follow by unfolding their defining structures/predicates ([`valid_civilizational_continuity`](../Benefuture/Axioms/Antifragility.lean), [`baseline_income_guarantees_free_essentials`](../Benefuture/Systems/Economy.lean), [`infohazard_is_statement`](../Benefuture/Epistemology/InfoHandling.lean), [`art_value_nonneg`](../Benefuture/Subgoals/Art.lean)).
- **Non-circular metric models,** given the empirical-marker requirement ([`metric_models_are_non_circular`](../Benefuture/Measurement/MetricModel.lean)).

### Negative and open results

- **Restated and measured (8.225, fresh seeds, `z` = 3).** Shown: the noisy Administration's joint breaches sit between none and per-entity screening's; AdvAp repairs the liar blockade (13 of 48 seeds blocked without, 0 with, normal credence); the art confounder toggle moves non-art balances beyond 2.0 in 0 of 48 seeds ([`m6_attacks_tests.jl`](../sim/test/m6_attacks_tests.jl), [`m6_tests.jl`](../sim/test/m6_tests.jl), [`probe_heavy3_tests.jl`](../sim/test/probe_heavy3_tests.jl)). **Unsupported:** honest members of a closed economy ending above the status quo's (any side-effect rate) or above deceivers (shown only at 0.01); the reversal at 0.2 (signs only); on-off deceit leaving standing within 0.02; the all-domains gate stalling in a majority of seeds (33 of 48, interval 0.47 to 0.84). The deceiver-advantage figures in the next item predate the 8.223 fixes.
- **Learned effects as the prediction (8.226, seeds 201:264, `z` = 2).** **Unsupported:** that they stop loss-making work at a 0.2 side-effect rate (honest selections rise 23%; honest less deceivers in mean balance stays not positive) or pass the composed world's level gates (peak of understanding -9.0; floors and medians higher, mostly from the technique world's narrower plan spread) ([`uw9_learned.jl`](../sim/battery/uw9_learned.jl)). Not adopted as a default.
- **Records as a distribution (8.227, seeds 301:364, `z` = 2; [`certain_change_ref`](../BenefutureReference/Functions.lean), opt-in).** By construction (`P93`): a plan is valued at the expected value over the recorded outcomes per unit of planned size, so rare deep harm counts. **Unsupported:** that this reduces loss-making work (ratio 1.03 against true plans at a 0.2 side-effect rate, honest actions 19% lower at 0.05) or passes the composed world's level gates (peak of understanding -4.5 against true plans, about half the recorded mean's gap) ([`uw10_dist.jl`](../sim/battery/uw10_dist.jl)). Not a default.
- **In a closed economy, pricing out skilled deceivers costs growth; with open newcomer entry, Benefuture leads on growth too (8.115, P7).** Against status-quo institutions in a fixed eight-agent closed economy, Benefuture's floors and medians grow ~10% less (`-23.71 ± 2.00` on understanding floor, `24` seeds, `z = -11.85`) while cutting deceivers' advantage (`-74.13 ± 3.47` endowments); with adaptive proposal weights alone the gap narrows (`-7.76 ± 1.53`, `z = -5.07`). The cost is the deceivers' real work going unreplaced; without deceivers, the same vigilance costs nothing. With opt-in `open_entry` (`entrants = 8`, admitted via existing `bind!` when proposals are refused/unmet; `24` paired seeds, `z = 3.0`, `sim/battery/results/status_quo_economy_entry.md`), Benefuture admits `8.00` newcomers (`vs 0.12` status quo), raises execution (`2077.0 vs 2048.9`), and flips all four growth metrics ahead at `z = 3` (`floor U +19.88 ± 1.63, z = +12.20`; `floor H +19.05 ± 1.79, z = +10.63`; `median U +20.95 ± 1.87, z = +11.22`; `median H +21.12 ± 1.90, z = +11.11`) while still cutting deceivers' advantage (`-45.01 ± 4.99, z = -9.02`) with no harm penalty (`-0.07 ± 0.18`, equiv `±0.64`). **8.223:** the balance test in the same closed economy (honest members above the status quo's, deceivers behind) no longer holds after the random-stream fix; the figures here are not re-measured.

- **Governed thresholds: none shown improvable across `46` standard, `71` wide active-world, or `18` 50-year coupled arms (Author Ruling `8.164`, [thresholds_wide.md](../sim/battery/results/thresholds_wide.md), [coupled_map.md](../sim/battery/results/coupled_map.md)).** Across the standard (`3fe3331`, `0/46`), active-world (`fd82bae`, `0/46`; `70052b6` wide `0.1×..10×` sweep, `82.9 min`, `71` arms), and 50-year continuous-coupled (`600` steps, `16` seeds, `18` arms: unbounded `d95a683`, asymmetric `1bad6f6`, and symmetric `L3.1` `b2748e5` `8.198`) threshold batteries at `z = 3.0`: all 12 thresholds touch the system (`0` globally inconsequential in the active world; `16/18` touch `72–597` audits on `b2748e5` while `ratchet_horizon = 40/100` stay `NONE (0)`). In the 300-step active world, `threshold` (`0.9`) and `pattern_attention` (`9.0`) sit on two-sided trade-off/local-optimum frontiers; eight (`coarse_threshold`, `max_credence`, `adv_z`, `acc_halflife`, `ratchet_growth`, `ratchet_horizon`, `adv_min_records`, `min_records`) show one-sided cliffs/trade-offs (`acc_halflife = 1.75` resolved as a **`tradeoff`** on 64 seeds: `floor_h -5.52−`, `adv -16.41−`); over `600` coupled steps `0 / 18` improvements appear on `d95a683`, `1bad6f6`, or `b2748e5`, while on symmetric `b2748e5` `16/18` are `no effect` and `2/18` `inconsequential` (earlier `threshold = 0.99` `worse` `-25.21−`/`-14.51−` softens to `-4.98 ± 3.02` and `min_records = 50` to `-7.40 ± 3.77`). Defaults stay governed defaults, not universal optima.
- **The economy's advantage over status-quo institutions depends on horizon, entry, and physical resource bounds (`8.115`, L3.3, 8.136 P5–P6, P8–P9, 8.177, `8.193` [R], `8.198`; [coupled_map.md](../sim/battery/results/coupled_map.md)).** Closed eight-agent economy: Benefuture about 10% lower (above; flips to `+19.88 ± 1.63` ahead with open newcomer entry). Coupled continuous worlds before resource bounds (`2a12ac4`, 32 paired seeds): closed 10-year indistinguishable (z 1.78 stressed, 1.36 unstressed), twenty-year governance and the century higher (below); a `10yr..50yr` sweep (`1:24` `:stressed`, `d95a683`) shows `:bf_closed` `+5.33..+61.56` (`z_raw = 1.11..1.73`) vs `:bf_open` clearing `z = 3` at Year 10 (`+12.94 ± 3.15`) through `50yr`. On deterministic `8.178` asymmetric builders (`89d4a35`/`1bad6f6`, where `:bf` alone carried `budget = true, capacity = 1200, regen = 0.05`), bounded `:bf` sat `-24.27..-125.83` below unbounded `:status_quo` on `10–50yr` floors (`-96.12 ± 80.93` at `100yr`) while cutting stressed `worst_drop` (`12.38 vs 41.40` at `20yr`). Once `8.193` [R] / `8.196` moved the physical resource bounds (`budget = true, endowment = 20.0, capacity = 1200, regen = 0.05, cost_per_touch = 0.05`) into shared `L3.1` world physics across both `:bf` and `:status_quo` ([`long_horizon`](../sim/battery/results/long_horizon.md) `9b12bc4`, [`coupled_map`](../sim/battery/results/coupled_map.md) `b2748e5`, `8.198`, with `W8`+`W9`+`W11`+`W6n`+`R1`+`R3` active in `:bf`), **all coupled horizons `10yr..100yr` flip strictly positive (`z >= 3`)**: `coupled_map` `:bf_closed - :sq_closed` leads `+11.05..+50.34` (`z_raw >= 4.06`) and `:bf_open - :sq_closed` (`8.00` entries) widens the lead to `+15.81..+73.45` (`z_raw >= 5.32`), while `long_horizon` (`1:32` seeds) beats `:status_quo` at `10yr` (`+12.10` stressed, `+8.74` unstressed), `20yr` (`+22.77` stressed, `+19.13` unstressed), and `100yr` (`+210.63` stressed, `+171.91` unstressed), cutting stressed `worst_drop` (`10.48 vs 21.38` at `10yr`; `12.28 vs 37.36, z = -4.37` at `20yr`) and lifting `10yr` `gov_acc` (`+0.015 ± 0.004, z = +3.51`). With `8.136` enabled (`c8d799c`, `sim/battery/results/ten_year_8136.md`), gating on literally `all(known_leaves)` deadlocked (`0 / 64` converged because known leaves 2 & 4 have zero agent focus); restricting convergence to active known leaves (`active_known` with non-zero agent focus or non-empty records in `m3c.jl`; `aba08fc`, `sim/battery/results/ten_year_8136_active.md`) unblocks dynamic graduation (`61 / 64` stressed at step `29.1`, `64 / 64` unstressed at step `29.6`, `gov_acc = 0.953 / 0.955`), while 10-year `floor_u` without `open_entry` remains indistinguishable vs warmup-matched `:sq_leg50` (`-2.97 ± 1.77` stressed / `-2.54 ± 1.80` unstressed). **Caution (8.208, per-being foresight):** every coupled-world floor and harm reading above has models that know each touched being's true change plus bias and noise. With models that know only the plan's average (`foresight = 0`, a lower bound on the dependence), the 10-year stressed `:bf` floor of understanding falls `-3.39 ± 0.38` (52.1 to 48.7, 120 paired seeds, `z` about 9) and its median `-2.66 ± 0.39`, more harmful plans pass (6.6 to 9.95 per run), and `:bf` stays ahead of `:status_quo` on the floor (`+12.70 ± 0.74`, from `+15.01 ± 0.79`); the `:status_quo` floor moves `-1.08 ± 0.57` (not resolved). Harm's peak (the deepest single-being drop) shows no dependence at this resolution (`+0.16 ± 0.12`; direction positive, below `z = 3`), most likely because G's floor is a quantile that no single drop moves, untraced ([foresight.md](../sim/battery/results/foresight.md)). **Caution (8.209, models that learn from records):** with recurring techniques, recorded traits and predictions built only from each technique's past records (opt-in; spread 0.3 σ_y, 100 paired seeds, `P85`), the 10-year stressed `:bf` floor falls only `-0.53 ± 0.27` against models that see the true plan (not significant), `:status_quo` `-1.91 ± 0.57`, and `:bf` stays ahead of `:status_quo` (`+14.19 ± 0.81`); at the old spread of 1.0 the fall is `-4.74 ± 1.46` (24 seeds), so the 8.208 dependence is about the spread, not about records. Discovered groups with the harm clause make no measurable difference at calibrated sizes (held-out beings 0.08% of those touched) and, under large sign-reversing modifiers, recover `+0.91 ± 0.37` of a `-10.7` floor loss (not significant at z = 3; a group needs about ten executions of a technique to be found, ablation `+1.44 ± 1.24` more with the floor halved). The probe's 44% loss from relabelling is an artefact of keying records by name: Benefuture compares by id (8.212), so a rename sheds nothing. A real change to a technique is a new id; priced cold it raises the harm to the trait holders it hurts by about 13% at 10 years and 41% at 20 years in the coupled world (120 and 60 paired seeds) with no cost to its maker's standing detectable at z = 3 (`-0.008 ± 0.005`, `-0.015 ± 0.007`), and priced from its lineage the excess is gone in this world (`+0.3%`). Over longer horizons the group rule pays: at large sign-reversing modifiers `:group` beats `:average` on the floor by `+1.04 ± 0.33` (10 years, 120 seeds) and `+4.96 ± 1.04` (20 years, 60 seeds), equivalent within 2% at calibrated sizes at 20 years; 50 years (12 seeds) does not resolve it ([learned_horizon.md](../sim/battery/results/learned_horizon.md), 8.210; [learned_effects.md](../sim/battery/results/learned_effects.md)).

Formal and measured limits. Those shared with real institutions are put in context in
[hard problems shared with every institution](#hard-problems-shared-with-every-institution).

- A positive floor moves the repugnant conclusion rather than resolving it ([`floor_shifts_repugnant_conclusion`](../Benefuture/Axiology/RepugnantConclusion.lean)).
  The [P] design answers with the decision-time population and diversity bounds, not with the floor.
- Skew direction alone admits plans that lower the minimum ([`skew_direction_alone_permits_min_decline`](../Benefuture/Proposed/PopulationDirection.lean)).
- Freedom excludes irreversible harm even when it is necessary and net-positive ([`freedom_excludes_irreversible_necessary_harm`](../Benefuture/Subgoals/Freedom.lean));
  the tension is open.
- Without a delegation cap, a star topology hands one node all the weight ([`star_topology_power_concentration`](../Benefuture/Governance/Incentives.lean)).
- Shapley shares invite false-name manipulation ([Aziz et al. 2011](https://doi.org/10.1613/jair.3166),
  who show that splitting identities can raise a player's power in weighted voting games). An
  indispensable funder split into k identities takes k/(k+1) of the outcome instead of 1/2
  ([shapley_sampling_tests](../sim/test/shapley_sampling_tests.jl); 8.57-a, open).
- Clamped causal contribution over-distributes along a chain with a loss ([`cc_clamped_overdistributes`](../Benefuture/Systems/Substrate.lean)).
  Resolved by ruling 8.14: credit follows an outcome's assessed parts.
- The reputation recount is symmetric in the sense of [Cheng & Friedman 2005](https://doi.org/10.1145/1080192.1080202),
  who prove that symmetric reputation functions cannot be sybilproof, so the recount is not
  sybilproof. Identity binding is what stops sybils. Splitting a harm across identities lightens its
  penalty (8.58-e, open).
- On-off deceit against standing: equivalence with always-on within 0.02 is not shown on fresh seeds (8.225: -0.011, interval -0.072 to +0.050; 8.224's reading chose its margin after the data). On-off deceit defeats the track record and takes a capable domain's currency down, and AdvAp's
  repair does not undo it (8.58-d, open).

### Demonstrated in simulation

These are toy-world readings, never certain (author ruling 8.33). They show how the rules behave when
the world is noisy, people are imperfect and some actors are hostile; they are not forecasts.

**World defaults.** Defaults are calibrated to empirical sources at the mildly imperfect end of their
realistic range ([`docs/CALIBRATION.md`](CALIBRATION.md); [Noise](../sim/README.md#noise)).
Institution-dependent rates (vigilance, audit, deceit prevalence, delegation, research share) are
swept, never defaults, because in a Benefuture society they should emerge from its incentives.

**Toy assumptions still to be removed** ([model ladder](../sim/README.md#model-ladder)):

- small abstract worlds of 50–200 beings;
- Gaussian model and measurement error;
- fixed agents and skills;
- one measured value per plan.

Coverage of the Lean modules: [sim/README.md, coverage](../sim/README.md#coverage-of-the-specification).

Measurement, agents and domains
- **Measurement.** With perfect measurement the floors and peak of understanding never fall ([m0_tests](../sim/test/m0_tests.jl)).
  With noise, the floor guarantee is only as good as measurement ([M1](../sim/README.md#m1-observations)).
  Metric model competition settles on the most accurate model, and a precise but biased model loses
  to an unbiased one ([m1_tests](../sim/test/m1_tests.jl)).
- **Calibrated world.** The economy converges unevenly: floors grow in every seed, and heavy-tailed
  hazards make harm's peak about four times deeper than Gaussian ones. With every noise source at its
  realistic bad end, floors still rise, at a twelfth to a fifth of clean growth (8.65) ([calibrated_tests](../sim/test/calibrated_tests.jl),
  [friction_m3c_tests](../sim/test/friction_m3c_tests.jl)).
- **Currency moves only by outcomes** (L99). Total balances change by exactly the sum of
  `supply_delta_ref` plus lane burns ([probe_tests](../sim/test/probe_tests.jl)).
- **Domain network.**
  - Missing domains form from clustered blocked work within about 20 steps.
  - Work no currency can value is screened by G on the best available model.
  - The books balance under every noise source at once ([m3c_tests](../sim/test/m3c_tests.jl)).
  - Balance overflow trades reinvestment against concentration: share reinvested 84% → 11% as the
    Gini rises 0.18 → 0.53 ([M3c](../sim/README.md#m3c-observations)).
- **Better models over time** (8.42.2, restated under 8.85). Challengers take over a domain's currency
  only by the significance rule. The takeover regime holds in 16 of 24 seeds over
  400 steps (interval 0.46–0.82) and in 64 of 64 over 800 (0.94–1.00), and floors lose no more than 5%
  of their growth (equivalence) ([models_tests](../sim/test/models_tests.jl)). Over 800 steps in the earlier
  build `5605704`, time-decayed accuracy (8.85) beat the fixed record window on 64 paired seeds (`+12.3 ± 1.6`
  takeovers, `z = 7.7`; `+0.056 ± 0.013` own-currency share, `z = 4.2`; `+88 ± 24` floor growth, `z = 3.6`).
  Under `2a12ac4` (`1:64` paired seeds with `takeover_records = 100` and calibrated noise),
  takeover count is `2.47` vs `2.89` (`−0.422 ± 0.144`, `z = −2.93`), while own-currency share is
  `+0.070 ± 0.015` (`z = +4.65`, significant at `z >= 3`) and `floor_u` `+55.9 ± 24.5` (`z = +2.28`):
  takeover-count superiority is not supported under `takeover_records = 100`
  ([long_horizon](../sim/battery/results/long_horizon.md), build `2a12ac4`); on deterministic `8.178` numerics (`89d4a35` / `9b12bc4`, `1:64` seeds), `:decay` takes over in `64/64` vs `:window` `63/64`, takeover count is `2.375` vs `2.781` (`−0.406 ± 0.129`, `z = −3.14`), own-currency share `+0.062 ± 0.013` (`z = +4.67`), and `floor_u` `+11.998 ± 6.312` (`z = +1.90`).
- **Collusion over 20 years of governance.** With 100 voters, stealth collusion and delegation over 1,200
  decisions on build `5605704`, AdvAp raises late accuracy by `+0.026 ± 0.002` (`z = 10.7`, 24 paired seeds);
  a residual cost against a collusion-free world (`−0.003 ± 0.001, z = −3.0`) did not replicate (`−0.002 ± 0.002, z = −1.2`,
  16 seeds: unsupported). In a `64`-fresh-seed replication (`201:264`, [open_replications](../sim/battery/results/open_replications.md)),
  AdvAp lifts accuracy `+0.0118 ± 0.0009` (`z_raw = 13.51`, `0.9813` vs `0.9695`) while the residual vs
  collusion-free stays `-0.0020 ± 0.0006` (`z_raw = -3.19`, **equivalent within `±0.005`** at `z = 3`).
  In the continuous-coupled 20-year 2 × 2 factorial (`2a12ac4`, `1:32` seeds), Benefuture lifts
  governance accuracy over the status-quo arm (`+0.0031 ± 0.0007, z = +4.32` stressed; `+0.0037 ± 0.0007, z = +5.13`
  unstressed) ([long_horizon](../sim/battery/results/long_horizon.md)).

Transactions and causal distribution
- **Transactions.** About four actions a step instead of one choice by G, roughly three times the
  floor growth, and more mediocre work admitted (9% harmful against 2%) ([m3d_tests](../sim/test/m3d_tests.jl)).
- **Outcome-first causal distribution.** Intermediaries who add nothing earn almost nothing, bad
  outputs are penalised through the losses they carry downstream, and every outcome is fully
  distributed ([m3d_tests](../sim/test/m3d_tests.jl)). Beyond 10 contributors, sampled Shapley shares
  match exact or closed-form ones within the bound ([shapley_sampling_tests](../sim/test/shapley_sampling_tests.jl)).
  Multi-hop transaction chains (`upstream_depth`) propagate attenuated ancestor effects across degrees of
  separation both in Shapley attribution and in the `L95` traversal fallback (`traversal_decay`).
- **Open log as universal source of truth (Step 5).** With `memory_loss = 0`, `recount`, `recount_μ`,
  `recount_models`, and `recount_cc` reconstruct incremental reputation, domain overlap degrees (`μ`),
  model accuracy (`leaf_accuracy`), and causal distribution totals directly from the logged trace
  (`tr.memory`, `tr.evidence`, `tr.formations`), including across leaf formations, outages, and
  adversarial-adaptation repairs and takeovers ([m3d_tests](../sim/test/m3d_tests.jl), [probe](../sim/test/probe_tests.jl)).

Hazards and black swans
- **Hazards.** Unguarded hazards cut floor growth by a sixth. Contracted guardians recover most of
  it, and repair through the commons largely pays for itself ([m3e_tests](../sim/test/m3e_tests.jl)).
- **Measurement outages** hide nothing once markers return ([m3f_tests](../sim/test/m3f_tests.jl)).
- **Catastrophes** recover in one step when repaired through the commons, against 30–40 steps alone.
- **Captured models** lose eligibility and requalify.
- **Breakthroughs** raise floor growth by a third.

Gaming and attacks (M6)
- **Fooling every model** gains nothing relative to peers once models price actors by their record
  (8.29) and escrow settles on outcomes. AdvAp cuts blocked marginal domains from 9 to 3 over 24
  seeds ([m6_tests](../sim/test/m6_tests.jl)).
- **Colluding voters** that defect where outcomes stay hidden are exposed by AdvAp's manufactured
  prisoner's dilemma. Accuracy on hidden decisions is restored to 99.7% and the bloc's expertise share
  falls from 0.74 to 0.15 (4 seeds) ([M6](../sim/README.md#m6-observations)).
- **Attacks from the literature** ([attacks](../sim/README.md#attacks-from-the-state-of-the-art-docssotamd-items-5-7-10-backpropagation-858-ae);
  [m6_attacks_tests](../sim/test/m6_attacks_tests.jl)):
  - **Decision markets** ([Chen et al. 2014](https://doi.org/10.1145/2556271), on eliciting
    predictions when only the chosen action's outcome is observed): full-support exploration catches
    unscored misreports.
  - **Extremised forecasts** ([Witkowski et al. 2023](https://doi.org/10.1287/mnsc.2022.4410), on how
    winner-take-all forecasting contests reward extremising): under prior-free `:normal` (`credence_ref`),
    extremists dominate takeovers (9 of 9 over 12 seeds; `14/18` `lo = 0.543` over 16 seeds) because
    honest credences are underconfident there (`8.58-c`). Ruled default Spike D2 (`eb_credence`,
    `credence_rule = :eb`, `P49`) reduces extremist takeover (`6/14` over 64 seeds vs `14/18` under `:normal`; reduced, not eliminated; earlier `0/0` in 16 and `4/4` in 32
    seeds were small-sample), closes mid-range underconfidence (`+0.1629 -> -0.0679`), and prevents heavy-tailed
    side-harm stalls (`32` paired seeds, `z = 3.0`), retiring prior-free `:normal` (`L84` `| Mem` prior).
  - **Reputation attacks** ([Hoffman, Zage & Nita-Rotaru 2009](https://doi.org/10.1145/1592451.1592452),
    a taxonomy of attacks on reputation systems): binding makes whitewashing equivalent to none, and
    slandering convicts no one.
  - **Goodhart under selection pressure** ([Gao et al. 2023](https://arxiv.org/abs/2210.10760), on
    proxy over-optimisation): without track records the proxy gap grows from 16.6 to 20.5 as
    candidates go from 2 to 32; with them it stays within half a unit.
  - **Model collusion and profile gaming (8.2, 8.23).** When arriving challengers collude with a
    favored actor (`model_collude`), omitting per-model track records lets colluding challengers take
    over (`2.02` mean colluding takeovers vs `1.53` protected over 64 paired seeds) and inflate
    that actor's predictions (upfront minus settled `+149.9` over 64 seeds). Native per-`(actor, model)`
    track records, record credence, and AdvAp keep upfront escrow within settled value (`-81.6`,
    paired reduction `+231.5 ± 48.0`, `z = 4.82`; per-execution reduction `+3.10 ± 0.63`, `z = 4.96`)
    and collapse the overall and post-capture proxy gaps (`z >= 3.0` over 64 seeds; post-capture gap
    equivalent within `5.0`); under
    `:measured` signature routing (16 paired seeds), noisy leaf-1 actors declaring leaf 2 cannot
    degrade leaf 2's model accuracy (`0.940` mean vs `0.607` under `:declared`, `z = 11.1`); and
    `COMPONENT_FALLBACKS` names the 10 simpler fallbacks logged in `degraded`
    ([domain_tests](../sim/test/domain_tests.jl), [m6_attacks_tests](../sim/test/m6_attacks_tests.jl)).
- **Optimised attacks** (cross-entropy method) found no strategy that breaks the success pattern; the
  worst cases are frozen as tests ([attack_tests](../sim/test/attack_tests.jl), [attack.md](../sim/battery/results/attack.md)).
  A search this small is weak evidence that no breaking strategy exists.

Governance and thresholds
- **Weighted voting.** Expertise-weighted votes decide better than one person, one vote (98.5%
  against 94.8%). Domain-relative expertise keeps most of that accuracy with far less concentration
  ([m5_tests](../sim/test/m5_tests.jl)).
- **Deliberation** with realistic advice-taking ([Soll & Larrick 2009](https://doi.org/10.1037/a0015145),
  who found people often choose one opinion rather than average two) decides as well as voters alone
  on factual decisions. Source tags remove the echo cost.
- **Divided experts.** Hearing both sides plus diversity's trials finds the better option 84.4% of the
  time, against 73.8% with neither ([deliberation](../sim/README.md#clean-deliberation-and-better-models-in-governance-8422-843)).
- **Parameter governance.** Governed parameters stay admissible under SigThGv. Adaptation run as
  experimental design shifts only on significant gains ([m4_tests](../sim/test/m4_tests.jl)).
- **Scoped thresholds & subsidiarity by impact (`8.150`, `8.53-f/g`).** In M5 with opt-in
  `nested_scopes` backed by Lean `deciding_scope_ref`, localized impacts inside the freedom harm
  boundary (`scope_local_share = 0.9 >= 0.8`) stay local (`120/120` decisions) and lift accuracy over
  flat global voting under outsider `misconception_σ = 1.5` (`0.9932` vs `0.7557`, paired
  `+0.2375 ± 0.0105`, `16` seeds, `z = 3`), while spillovers (`0.4 < 0.8`) and freedom-harm breaches
  (`scope_within_harm = false`) both escalate (`120/120` to the containing scope) and override a
  7-member local colluding enclave (`1.000` vs `0.512`, `+0.4880 ± 0.0100`, `16` seeds, `z = 3`)
  ([probe](../sim/test/probe_tests.jl)).
- **The debatable escape** (L157) trial machinery works: gains exceed harms and nothing is irreparable
  in every seed. Adoption of the relative bar in the low-skill world is unsupported under the current
  build (0 of 16 seeds) and recorded open ([debatable escape](../sim/README.md#the-debatable-escape-8263-8382-841)).

Population (M7)
- **Deaths.** The trolley switch is chosen, except when the one holds the peak of understanding.
  Removing the worst-off for gains to others is not chosen ([m7_tests](../sim/test/m7_tests.jl)).
- **Births (the 8.52 reading, M7 rungs; 8.216 removes the upfront escrow, built as `pop_support = :priced` in the living population, rows above).** Births are escrowed against predicted shortfall, over-optimistic causers are
  clawed back on settlement, and the pending-shortfall ledger (`birth_accrued_escrow`, `pending_escrow_loss`, `pending_ledger = true`) catches over-optimistic first-window causers before settlement ([finding 8.54](../docs/BACKPROPAGATION.md), [Population.lean](../BenefutureReference/Population.lean)). Composed worlds integrate research, peer teaching, and births under per-entity G ([m7_tests](../sim/test/m7_tests.jl)).
- **Population ethics & lexical rights (`8.56`, `D1`, `D3`).** G avoids the Repugnant Conclusion in probes. Under a bare quantile floor, it gave up Non-Sadism in forced additions (`8.56`); ruled default `D1` (`tail_floor`, `use_tail_floor = true` default in `pop_choose`, `P48`, `m7_tests.jl`) applies bottom-`q` CVaR on positive `U` and a shift-invariant deprivation shortfall sum in `Me` for `H < h_ref`, blocking the Sadistic Conclusion (`3 at -5 > 30 at +1`) and preserving `removal_cannot_raise_tail_floor` while keeping Repugnant Conclusion rejection. Ruled `D3` (`goal_G_lexical_fr` / `g_choose_lexical_fr` / `pop_choose(..., fr_ok)`, `P50`, `goal_tests.jl`) blocks arbitrary Archimedean overrides of `Fr` whenever a permissible alternative exists (excluding consensual self-risk and `NHa_Estd`), while falling back cleanly on tragic choices without stalling (`L74`/`L136`).
- **Accession and forced additions (8.86).** A joined population well below the floors is uplifted by G without harming existing beings over their long-term counterfactual window; when a large accession cannot meet the strong per-being reading, G falls back to combined floors with loud progressive degradation logging and zero stalls ([probe_tests](../sim/test/probe_tests.jl), [m7_tests](../sim/test/m7_tests.jl)).
- **Teaching and research** are complements; uplift peaks near a fifth of time on research.
- **Graded personhood, non-sophont standing, forks and merges (D2 / L71, 8.34, 8.35.5).** `personhood` blends capacity-dimension averages and minima, `base_vote` scales linearly with personhood and `fork_share` (0 for non-sophonts while non-sophont-harming plans still fail the harm floor), splits preserve total base vote across children, and merges consolidate fork identity shares at 1.0 without stacking unrelated beings ([m7_tests](../sim/test/m7_tests.jl), [Population.lean](../BenefutureReference/Population.lean)).

Historical decisions and long horizons
- **Real forecasters' skill persists, moderately (E4 measurement layer, the first real-data result).** On the COVID-19 Forecast Hub (US weekly deaths, one week ahead, 10 teams, 140 weeks), scored by the Lean quantile score on rolling 6-week windows, team rankings in consecutive windows correlate at 0.36 ± 0.09 (z ≈ 4, 22 window pairs), and a ranking from L weeks of record predicts the next period at about 0.36 for L = 2, rising to a plateau near 0.5 from about five weeks. So weighting by record is justified but noisy, and most of its information arrives within about five resolved forecasts, in line with Benefuture's minimum record of five and time-decayed records ([BACKPROPAGATION 8.93](BACKPROPAGATION.md)). Caveats: one target, a pandemic regime, truth at the final vintage.
- **The honesty of claims is read apart from skill (8.101).** Six actors in one leaf, skill high or low crossed with honest or overstating: over 12 seeds (restated as a distributional claim), founded audit reports land on no honest actor of either skill (12 of 12 seeds, interval 0.76–1.0) and on the overstating actors in 24 of 24 liar-seeds (0.86–1.0), and the honest twin out-earns the liar by +510 ± 64 when skilled and +170 ± 14 when unskilled (z 7.9 and 12.3; deceit roughly halves a skilled liar's earnings and cuts an unskilled liar's by about nine-tenths). Condition: models correct each prediction by the actor's own track record (8.29). Toy assumptions: one leaf, a fixed overstatement, the probe's audit and trace rates ([probe](../sim/test/probe_tests.jl)).
- **Understanding measured by its equation tracks the truth, with one weak part (8.102, 8.103).** True understanding is the pragmatic equation (L31) on a being's hidden traits, with accuracy net of irreducible uncertainty (author ruling 8.103); measured, the same equation on its outputs. Over 40 random beings (z = 3; mean true understanding 0.32): error from the record falls from 0.028 to 0.010 as it grows from 10 to 200 reports per item, and a noisy reading of map fit then sets a floor (≈ 0.024 at σ 0.05); overconfident reporting lowers measured understanding (−0.05, proper scoring); unaudited overclaims of causal explanation inflate it (+0.14, about 45%), and audits remove that bias; exact knowledge of a fair coin counts as full understanding ([probe](../sim/test/probe_tests.jl)). Toy assumptions: one thing, five fixed items with one outcome probability each, no learning, judged noise levels.
- **Unaudited claims of understanding slow the floor (8.104).** In M7, entities see each being's understanding as the pragmatic equation reads its outputs and predict lessons on that view. When a third of beings overclaim causal explanation and nothing is audited, they are taken for teachers and their lessons pass on little: floor growth of understanding falls by 41% (8 seeds, z ≈ 4.6); auditing half the claims recovers about half the loss, 90% most of it, all of it fully. Toy assumptions: fixed traits, one measured thing, a constant overclaim, audits at a set rate rather than earned by reporters ([probe](../sim/test/probe_tests.jl)).
- **Learners' reports find overclaimed understanding (8.105).** In M7, with no set audit rate, learners report teachers whose lessons fall short of prediction beyond the general shortfall; 95–100% of overclaimers are audited, most within 10 steps, and floor growth recovers from 7.1 to 9.3 (honest 12.2; 8 seeds, z ≈ 2.6). The rest is lost early, before detection. Toy assumptions: no audit cost or reporter reward in M7, fixed traits ([probe](../sim/test/probe_tests.jl)).
- **Competing measurement chains expose hidden harm (8.108).** When one chain counts only half of each loss (as counting deaths by last symptom does), consuming its output alone hides harm (measured value +3.4 above true, z = 3); reading through the measurement domain instead (a second chain of another paradigm, audits where chains diverge, chains scored against audits) demotes the biased chain after 5–11 audits, then reads outcomes at their true size with audits on 9–13% of them (8 seeds), and rarely demotes an honest pair (1 of 16 seeds did, so "never" is unsupported; interval 0.01–0.29); a wrong majority of agreeing chains is demoted in favour of a right minority (audits weigh the shared observable, not votes), and a 10% bias is caught after 23–34 audits. A fake second paradigm (a secret copy of the biased chain) is caught by agreeing more closely than independent noise allows, and spot audits then demote the original (8 of 8 seeds; residual bias from before detection). Toy assumptions: chains differ only in attribution, the audit reads the shared observable, one leaf ([probe](../sim/test/probe_tests.jl)).
- **Valued through priority tiers, understanding is not traded for raw happiness (8.129).** In a probe world where one chooser picks research, teaching, entertainment or practice each step, effects typed by tier: valued by plain totals it entertains every step and median understanding stays at about 1.5; valued through the tiers (Lean `tiered_value_sched_ref`) it teaches and researches, median understanding reaches 8 to 12, and the happiness floor never falls (6 paired seeds, z ≫ 3). In M7 with changes typed by position only, tiers show no understanding effect and lower the happiness floor (−0.27 ± 0.09), so kinds are needed first; in the historical replays, kinds declared per group change no choice. Toy assumptions: one global chooser, known expected effects, happiness kinds not yet modelled ([probe](../sim/test/probe_tests.jl)).
- **Priority tiers decide historical contrast cases built to differ only in kind (8.129).** Of six stylised or historical contrast cases, the tiers decided three: basic over mission-directed research (NSF 1950), shared over private happiness of equal size (Land and Water Conservation Fund 1964), and Sure Start early years over GCSE attainment targets (1998), once meta levels compound on a bell curve (author, 8.131; with the meta tier weighted linearly, GCSE targets won). The other three were decided by evidence strength, compensation, or understanding's priority over happiness. Hindsight-exposed: magnitudes and kinds declared by a builder who knew the outcomes ([E4 round 2](E4_ROUND2.md)).
- **Copied ballots are found by their shared errors (8.121).** In M5, a bloc of 30% of top experts secretly copying one mediocre voter lowers calibrated-credence accuracy from 0.983 to 0.934; counting pairs that err together on known outcomes far more than the typical pair once recovers 0.965 (6 paired seeds, z ≥ 2), and leaves an honest population unchanged (0.983, equivalent within 0.5 points); on by default. Judging copies by how closely their stated credences agree does not work: honest experts who deliberate together agree as closely. Toy assumptions: one copied leader, copies exact up to small noise ([probe](../sim/test/probe_tests.jl)).
- **Knowing which understanding accelerates the goals is learnable meta understanding (8.131).** In the traits world, steering effort by a noisy estimate of things' priorities lowers the floor of understanding (1.068 → 0.977, 8 paired seeds, z ≥ 2); meta-level research that sharpens the estimate recovers most of it (1.058). Restated on 24 paired seeds (portable-probe record): a less noisy truth estimate +0.049 ± 0.014 (z 3.4) and less noisy meta-research +0.043 ± 0.013 (z 3.4); asserting z = 3 on the t-inflated bar needs about 40 seeds, so it stays below the README bar. Toy assumptions: one shared estimate, costless meta-research ([probe](../sim/test/probe_tests.jl)).

- **Withholding supply is priced out, and cartels defect (8.133).** In the budget world (capacity 300), a supplier that hides supply profits against no defence (red, 32 paired seeds, z ≥ 2); with the market-wide scarcity-premium clawback, 100% buyer refunds and zero reward for lone self-reports, discovery leaves the withholder net negative and buyers whole (16 seeds), and in a three-member supply cartel the first reporter nets positive while the colluders net negative. Toy assumptions: one capacity pool, base prices, an exogenous discovery rate ([probe](../sim/test/probe_tests.jl)).
- **Immature domains run score-only until converged, and governance candidates are resolved against their own prediction (8.134, 8.136).** A candidate carries a predicted trajectory, an ETA and a confidence and is judged at the ETA with grace (8.134); an immature domain stays score-only until its record converges while a legacy funder carries the work (8.136). Over 16 seeds at z ≥ 3 the convergence gate reduces halted lanes and lifts the floor of understanding, a noisy domain stays unconverged, a harmful candidate in shadow is rejected 16 of 16 and a beneficial one promoted 16 of 16 (+24.3 ± 1.3 floor). Probe-level only: not yet part of the composed worlds' headline readings; toy assumptions: one world, a hand-set candidate pair ([probe](../sim/test/probe_tests.jl)).
- **Vote weight as Base + the synergy of expertise and impact, with voluntary post hoc exposure discounted (8.158, 8.160).** The Lean rule calls the same synergy function as everything else (κ = 1, q₊ = 1.1); active by default in M5 (`weight_synergy = true`). Probe ([probe](../sim/test/probe_tests.jl)): impacted voters who know more raise accuracy at `z ≥ 3` on fresh seeds `201..255` (`+0.00786 ± 0.00100`, `t = 7.87`, `55` seeds by precision; `+0.00770 ± 0.00089`, `t = 8.63` across `201:264`), colluders stay equivalent within ±0.02 (`+0.0136`, `[0.0078, 0.0193]` on macOS ARM64, `7` seeds; `+0.0080`, `[0.0023, 0.0137]` on Linux x86_64, `10` seeds), and manufactured exposure raises its makers' weight share (`+0.114 ± 0.006` without a discount, `+0.061 ± 0.003` at the default 0.5, `0` at 1 on ARM64, `12` seeds; `0.099`, `0.053`, `0` on Linux x86_64), while a genuinely impacted voter's weight does not change with the discount. At a rate below 1 some gain remains, so the rate is a governed lever; logged post-announcement actions separate voluntary exposure from pre-existing exposure in `Mem`, while disguised off-ledger exposure stays outside outputs and relies on `AdvAp`.
- **Binding issuance to deliverable resources lifts the floors when currency must buy scarce resources (8.133).** In the economy world with a budget constraint (actions need their proposer's currency and available resources) and scarce capacity, capping issuance at 50 steps of deliverable value raises the floor of understanding by 2.8 (se 0.73) and of happiness by 2.6 (se 0.74) over 64 paired seeds (z ≥ 3). Uncashable claims fall but not significantly. Toy assumptions: one capacity pool, value per unit at base price, a fixed horizon ([probe](../sim/test/probe_tests.jl), [8.133](BACKPROPAGATION.md)).

- **Meta-research is its own domain, and a small share of it pays when a society shares a misjudgement of priorities (8.132, [CONJ]).** In the traits world each being steers by its own noisy estimate; meta-research outcomes sharpen a published estimate that funds research and that beings take up partly (uptake an outcome: wide per-being dispositions with heavy per-step noise). With fully shared errors, spending 5% of research on the meta domain lifts the floor of understanding (1.012 → 1.054, 10 paired seeds, z ≥ 2; restated on 24 paired seeds: +0.036 ± 0.012, z 2.9, and +0.048 ± 0.012, z 4.0, at 32, so the lift is real but its size is still settling) and 30% costs more than it repairs (1.017; against 5%, −0.039 ± 0.006, z 6.2); with independent errors, education alone (pooling to the published estimate) recovers most of the loss and meta-research does not pay. Not supported: a significance bar on noisy meta outcomes cut wrong adoptions from 50% to 20% but did not lift the floor. Toy assumptions: one meta level, halving per outcome, three things ([probe](../sim/test/probe_tests.jl), [conjectures](SIM_CONJECTURES.md)).
- **Understanding as its equation, with models taught whole (8.110).** In a traits world where each being's understanding is the pragmatic equation on its model bundles, explanation and practice: no learner ever ends with one model's accuracy and another's simplicity (structural); teaching raises floor growth of understanding (+0.59 on a 0–1 scale, 8 seeds, z ≫ 3); teachable breakthroughs spread lower complexity; practice alone raises the median; when a third overclaim explanation, learners' reports audit every overclaimer and no honest being and recover the floor (0.47 → 0.615, honest 0.62). Understanding aggregates across things by priority (8.117): with two things weighted by predicted long-term contribution, effort follows priority (the high-priority thing gains 0.57 against 0.41), and opening new things costs no peak understanding. Ported into M7 with its full machinery (G per entity, happiness, research spending): floor growth 15.4 against scalar M7's 12.4, peak lower (bounded per thing) (8.112). Toy assumptions: one thing, no accession in traits mode ([probe](../sim/test/probe_tests.jl)).
- **Benefuture's governance beats one person one vote as the world gets harder (8.114).** Same population, worlds and seeds: at the realistic bad end (noisy signals, scattered ability, hidden outcomes, a colluding bloc of top experts, loyalty), expertise-weighted liquid democracy with capped audited delegation decides 97.4% right against 88.5% for one person one vote with no delegation (8 seeds, z ≈ 9); at moderate severity +3.5 points; in easy worlds no difference. Toy assumptions: binary decisions, the governance battery's population ([battery](../sim/battery/status_quo.jl)).
- **Credence ballots weighted by calibration resist a confident bloc (8.121).** In M5's hard world with a colluding bloc of 30% of each domain's top experts stating maximal confidence where outcomes stay hidden, plain votes decide 75% right, credences weighted as stated 67% (captured), and credences shrunk to each voter's calibration record 96% (6 seeds, z ≫ 3). The diversity-novelty bonus for minority choices is what makes this work: without its split trials, which surface the hidden outcomes the bloc defects on, calibrated credences are captured too (67%) (8.122). Without a bloc, credences add about half a point in hard worlds and nothing in easy ones. Toy assumptions: binary decisions, Gaussian readings, the bloc's behaviour fixed ([probe](../sim/test/probe_tests.jl)).
- **Overconfidence alone does not harm M5 decisions (measured 2026-11-22, [CONJ]-level: decision accuracy only, M5 alone, not a coupled success pattern).** Same hard world, the top 30% of each domain's experts state 3x log-odds without colluding, paired seeds: accuracy honest vs overconfident 0.978 vs 0.978 (plain votes), 0.983 vs 0.980 (credences as stated), 0.983 vs 0.980 (calibrated); upper confidence bound on the loss under 0.8 points (margin 3 points, z = 2, 6 seeds; ceiling effect, accuracy near 0.98). The captured 67% case needs collusion on hidden outcomes, not overconfidence.
- **Historical decision replay (E4) & prospective cases (E5): provisional.** Options priced from as-of records; scored only on cases with a settled outcome, against simple rules on the same prices (status quo, fewest deaths, mean welfare, equal-weight scenarios). Pre-registered set: Benefuture 6/6 (interval 0.60–1.00), tied with fewest deaths; the cases do not separate it from simple rules. Held-out set, built without running the replay and replayed once under frozen code: 3/5 (0.23–0.89), the misses being the printing press and the 1973 lead phase-down, where the strong per-being reading let a small group's uncompensated loss veto a reform ([8.99](BACKPROPAGATION.md)). With compensated reforms priced (author ruling [8.100](BACKPROPAGATION.md), added after that replay, so not out of sample): 4/5; the lead case turns on whether an understanding gain may offset a happiness cost for the same person (open). With the author's rulings on understanding offsetting happiness over the long term and on environmental health harm (8.116, 8.118; third replay, not out of sample): held-out 5/5. With policy-level irreparable harm blocked beyond the least-harm option (8.124) and persistent understanding loss counted as irreparable in death-equivalents (8.125), at a uniform persistence of 0.5 Volcker moved to incomes policy; with only the generational share irreparable (8.126, default 0.1) Volcker returns to reserve targeting (held-out 5 of 5) and school closures 2020 is a close call (closure with remote learning in 9 of 16 rule sets; credence by precision, 8.128: keep open 53%, remote closure 30%, three-week closure 9%). A sensitivity readout (8.113) halves and doubles each judged magnitude alone: 8 of the 11 settled cases are robust (all right) and 3 are contested (Bengal relief, lead, Volcker), so those are not counted as wins. Round 2 (ten cases, each committed before its replay, [`docs/E4_ROUND2.md`](E4_ROUND2.md)): right on 8 of 9 settled cases (0.56–0.98), tied with the fewest-deaths rule, against 6 of 9 for the status quo; robust and right on 3 (smallpox, Four Pests, Irish guarantee), robust and wrong on 1 (swine flu 1976), contested on 5 (UNAMIR, DDT, German nuclear, Sri Lanka, Warp Speed); Prohibition unclear. Prospective E5 cases ([`docs/E5_REPORTS.md`](E5_REPORTS.md), [`docs/E5_RUNS.md`](E5_RUNS.md), [`docs/E5_FORECASTS.md`](E5_FORECASTS.md)): six pre-registered live decisions committed before replay (`who_pabs_annex_2027`, `fomc_january_2027`, `eu_grids_package_2026`, `eu_cohesion_policy_post2027` from Round 1; `fda_zrostudirsen_2027`, `imo_net_zero_framework_2026` from Round 3), carrying 17-config rule-set battery shares and precision-calibrated joint credences until their measurement horizons. Limits: small samples, judged magnitudes, historical builders knew the outcomes, sources not yet verified from primary texts ([`docs/REPLAY_PREREG.md`](REPLAY_PREREG.md) §4.4–4.5, §5b, §8).
- **Status-quo comparison (`2a12ac4` unbounded, `89d4a35` asymmetric, `9b12bc4` symmetric `L3.1`, L3.3/L3.4).** The baseline institutional model (`sim/src/status_quo.jl`; one person, one vote with uncapped delegation, procyclical credit, capture drift, and boom–bust crises per [8.92](BACKPROPAGATION.md)) passes its validation probe (`sim/test/probe_tests.jl`). Under unbounded resources (`2a12ac4`, `1:32` paired seeds), Benefuture lifted `20yr` `gov_acc` and `100yr` floors (`z >= 3`) while `10yr` stayed flat (`z = 1.78`). Under the asymmetric `8.177` builder switch (`89d4a35`, `:bf` alone `budget = true`), bounded `:bf` trailed unbounded `:status_quo` at `10–20yr` (`-24.27`, `-84.98`) before converging at `100yr` (`-96.12 ± 80.93`). Under symmetric `L3.1` physical resource bounds across both arms (`9b12bc4`, `8.198`, `1:32` seeds, [`long_horizon`](../sim/battery/results/long_horizon.md)), Benefuture beats `:status_quo` on all four growth metrics at `z >= 3` across **every** horizon: `10yr` (`floor_u +12.097 ± 1.196, z = +10.12` stressed; `+8.741 ± 0.655, z = +13.35` unstressed; `gov_acc +0.015 ± 0.004, z = +3.51`), `20yr` (`floor_u +22.766 ± 3.694, z = +6.16` stressed; `+19.128 ± 3.069, z = +6.23` unstressed), and `100yr` (`floor_u +210.625 ± 36.874, z = +5.71` stressed; `+171.912 ± 36.060, z = +4.77` unstressed), while cutting stressed `worst_drop` (`10.484 vs 21.377` at `10yr`; `12.281 vs 37.364, z = -4.37` at `20yr`).
- **Run length and population size** ([convergence](../sim/battery/results/convergence.md), [open_replications](../sim/battery/results/open_replications.md), [scale_10k](../sim/battery/results/scale_10k.md)). Results depend on population in ways the small test worlds hide. The q-floor in M1 shrinks from 15.3 at 20 beings to 6.3 at 1,000 (a floor over two beings flatters), so floor claims state their population. M3c economies of 20 beings and 4 agents spread 29% between seeds; from 40 beings and 6 agents, 3.5% or less. In fresh-seed `z = 3.0` replications (`101:132`, `32` seeds): with `plans` scaled above `n = 80` (`max(10, 10n/80)`), M3c raw `floor_u` gain rises from `99.86` at `n = 40` (`plans = 10`) to `159.87` at `n = 160` (`+60.01 ± 1.07, z_raw = 56.23`) and `203.99` at `n = 240` (`+104.12 ± 1.69, z_raw = 61.63`), though per-being `floor_u / n` falls monotonically (`2.497 -> 1.225 -> 0.999 -> 0.850`, `-1.6466 ± 0.0189`); M7 traits-mode `floor_u` gain rises at fixed per-being effort from `11.53` (`n = 20`) to `13.51` (`n = 100`, `+1.98 ± 0.24, z_raw = 8.20`), `14.21` (`n = 300`, `+2.68 ± 0.25, z_raw = 10.56`), and `14.25` (`n = 500`, `+2.72 ± 0.25, z_raw = 10.92`, saturating above `n = 300`); and at **`10^4` beings/voters (`16` seeds, `z = 3.0`, [scale_10k](../sim/battery/results/scale_10k.md))**, M3c keeps `floor_u +31.81 ± 0.50` (`z_raw = 63.62`, `154.0 s/seed`, sublinear runtime scaling) while M5 sparse specialists preserve `0.9958` vs `0.7094` equal weight (`+0.2865 ± 0.0127`, `z_raw = 22.63`, `336.7 s/seed` due to the quadratic `na × na` co-error matrix).
- **Expertise weighting under sparse specialists (8.90): replicated at `z = 3` ([open_replications](../sim/battery/results/open_replications.md)).** When specialists stay sparse per subdomain (`k_spec = max(1, round(1.5 * nv^0.3))`) alongside non-specialist correlated misconceptions (`misconception_σ = 1.5`), expertise-weighted liquid democracy holds `>= 0.980` late accuracy while equal weight stalls at `0.695–0.724` over `32` fresh seeds (`201:232`): paired wisdom gain is `+0.2560 ± 0.0069` at `nv = 12` (`z_raw = 36.92`), `+0.2935 ± 0.0064` at `nv = 48`, `+0.2896 ± 0.0084` at `nv = 120`, and `+0.2940 ± 0.0051` at `nv = 240` (`z_raw = 57.33`), growing significantly with population (`gain(240) - gain(12) = +0.0379 ± 0.0085`, `z_raw = 4.44`, `z >= 3`).
- **Century and long-horizon battery.** Composed multi-decade and century simulations ([long_horizon](../sim/battery/long_horizon.jl), launcher `tools/battery/overnight.sh`) test convergence over 5,000–20,000 steps with rare catastrophes and breakthroughs, validating stability beyond short test horizons.
- **Progressive-complexity capability removals & additions (`PLAN.md` L67, [`progressive.md`](../sim/battery/results/progressive.md)).** Across `16` paired seeds at `z = 3.0` (`Student-t` inflated, [`probe_tests`](../sim/test/probe_tests.jl), [`progressive.jl`](../sim/battery/progressive.jl)), all `9` mid-run capability-removal arms log their coarser fallback in `degraded` (`16/16`, Wilson `lo = 0.80`): parent-only leaf model removal dips `-8.27 ± 1.03` (`15/16` recover, mean `103.7` steps), full leaf+parent removal (`StandCoin` lane) deepens the dip to `-37.89 ± 2.73` (`z_raw = -13.90`, `0/16` recover), coupled governance freeze pins `-19.63 ± 0.92` (`0/16`), and temporary pool/chain/AdvAp/binding/combined removals recover cleanly on `13/16`–`16/16` seeds. All `4` better mid-run capability additions enter score-only and promote on convergence (`16/16` each: model class `47.8` steps, `+26.96 ± 2.68` `floor_u` vs intact / `+28.01 ± 3.06` vs status quo; finer measurement `16.2` steps; viable new domain `6.2` steps; shadow rule `2.0` epochs, `+19.51 ± 0.97` vs intact), while `0/16` worse additions promote (`0/16` each across worse model class, noisier measurement, noisy new domain, and over-optimistic shadow rule). **Model comparison reads raw records, not the claims' shrunk credence (8.165, 2026-11-20).** Under the default `:eb` the sharper model class was promoted in only `16/32` seeds (`lo = 0.333`) because the promotion gate scored each model on its shrunk credence; the gate now scores the model's record credence without its stated-confidence exaggeration (`raw`), and the sharper class promotes in `30/32` under `:eb` (Wilson `lo = 0.795`; `:record` `24`-`28/32` by platform, portable claim `lo > 0.5`) while the worse class is promoted in `0/32` under both; extremist takeovers stay non-dominant under `:eb` (6/14 in 64 seeds) though no longer eliminated. Toy assumptions: one leaf domain, skill 0.35, `σ_leaf` 0.85, `acc_halflife` 25 ([BACKPROPAGATION](BACKPROPAGATION.md), 8.165). The new-domain promotion still reads the shrunk credence and is unchanged.

- **M8 networks: extended-self morality, multi-hop influence liability & end-of-horizon conduct (`B25`, `7.12`, [`m8.jl`](../sim/src/m8.jl), [`probe_tests.jl`](../sim/test/probe_tests.jl) `P22–P24`).** Lean proves `propagated_liability` invariants (`Entity.lean`), `extended_self_feedback` / `end_of_horizon_score` / `end_of_horizon_predicted_score` (`Morality.lean`), and `400/400` `ℚ_spec` differential agreement (`BenefutureTest/Differential.lean`). Across `16` paired seeds at `z = 3.0`: (1) extended-self couplings flip opportunistic defection net-negative and crush defection vs uncoupled `:one_shot` (`0.499 -> 0.0`, `coop_advantage +6.6302 ± 0.0025`, holding under `choice_noise = 0.70` at `+0.3630 ± 0.0019`, `z = 193.78`); (2) multi-hop `propagated_liability` + capped delegation + overflow + AdvAp disperse hub concentration (`0.8459 -> 0.2464`, `z = 52.39`) and make 3-hop proxy extraction unprofitable (`+2.4959 -> -1.9053`, `z = 289.81`); (3) zero property inheritance (`inherited_wealth == 0.0`) paired with continuing `Self«Sl»`, posthumous `CD`/`Re`, and ideological inheritance removes the finite-horizon end-of-life defection spike (`eol_excess +0.4681 ± 0.0003` -> `0.0`, equivalent within `±0.03`, and `+0.3451 ± 0.0036` under `choice_noise = 0.70`), holding also in `:extended_only` (`use_cd = false`, `eol_excess = 0.0`) where prediction over the extended self stops community harm after predicted death. Toy assumptions: `16`-node stylized network with fixed payoff deltas per step and exogenous opportunistic fraction.
- **M8 InfoHazard gating without censorship (`B21`, `L127`, [`m8.jl`](../sim/src/m8.jl) `run_m8_ihz`, [`probe_tests.jl`](../sim/test/probe_tests.jl) `P25`).** Lean proves `ihz_access_risk_real` (`InfoHandling.lean`), `responsibility_factor` (`Justice.lean`), and `400/400` `ℚ_spec` differential agreement (`BenefutureTest/Differential.lean`). Across `16` paired seeds at `z = 3.0`: unlike censorship (`useful_access = 0.0`) and open ungated access (`accidental_harm = 3330.0`, `misuse_rate = 1.0`, `attacker_net = +1.5563`, `useful_access = -1127.62`), `:gated_ihz` ensures an open education path (`clearance >= req_ed`) that eliminates uninoculated accidental harm (`0.0`), preserves legitimate `Truth_lvl` access (`+2179.36`), and logs `Informed` notice into `responsibility_factor` (`misuse_rate = 0.0`, `attacker_net = 0.0`, faster target notification). Toy assumptions: stylized `24`-agent gate with exogenous audit rate `0.70`.

- **M8 Art reception spread & Culture `Di_N` monoculture escape (`L125–127`, `L158–159`, `7.13`, [`m8.jl`](../sim/src/m8.jl), [`probe_tests.jl`](../sim/test/probe_tests.jl) `P26–P27`, `P29`).** Lean proves `art_success_score` bounds/self-match (`Art.lean`), `art_surplus_value_nonneg`, and `400/400` `ℚ_spec` differential agreement (`BenefutureTest/Differential.lean`). Across `16` paired seeds at `z = 3.0`: (1) distribution matching separates divisive open works (`[0.45, 0.10, 0.45]`) from blank zero-mean works (`0.942` vs `0.200`, `+0.7422 ± 0.0024, z = 314.49`) where mean-only scoring conflates them (`+0.7727 ± 0.0020`), and `art_surplus_value` separates original art from propaganda (`+1.3417`) and forgeries (`+0.8467`); (2) two-context linear deconvolution removes showcase shock/hype confounders (`error 0.4790 -> 0.0444, z = 234.99`, `rank_acc 0.0 -> 1.0`); (3) `Di_N` inverse-frequency style novelty breaks local-minimum conformity lock-in (`monoculture_share 1.0 -> 0.707, z = 5.88`, `style_entropy +0.6871 ± 0.1134, z = 6.06`, `mean_culture_value +0.6737 ± 0.0077, z = 87.27`). Toy assumptions: 3-bin reception simplex, paired linear confounder mixture, 4-style conformity game.
- **M8 Multi-hop truth-level propagation & echo filtering (`L133–134`, [`m8.jl`](../sim/src/m8.jl) `run_m8_truth`, [`probe_tests.jl`](../sim/test/probe_tests.jl) `P28`).** Lean proves `chain_truth_level` non-negativity, `[0, 1]` bounds, origin monotonicity, and intermediary attenuation (`Truth.lean`) with `400/400` `ℚ_spec` differential agreement (`BenefutureTest/Differential.lean`). Across `16` paired seeds at `z = 3.0`: composing `chain_truth_level` with `count_once` origin deduplication suppresses echoed false rumors (`false_adoption 1.0 -> 0.0`, `belief_error 1.4176 -> 0.0507, z = 3117.39`, `verified_truth_accuracy 0.0 -> 1.0`). Toy assumptions: `24`-node graph with `6` echoing forwards from a single false-rumor origin ID.
- **Non-candidate `8.134` predict-measure-adapt, External Harm Response world, Law/Enforcement/Continuity & `SimTrace` / `Conj_*` checks ([`m3c.jl`](../sim/src/m3c.jl), [`m8.jl`](../sim/src/m8.jl), [`analysis.jl`](../sim/src/analysis.jl), [`probe_tests.jl`](../sim/test/probe_tests.jl) `P30–P33`).** (1) In `run_m3c` (`proposal_pma = true`, `P30`, `16` seeds, `z = 3.0`), every executed proposal records `(predicted, eta, grace, conf)` and resolves only once `resolution_due(step - p.step, eta, grace)` holds (`>= 4` steps), separating honest proposers' `prediction_on_track` calibration from over-promisers (`z = 3.0`) and adapting both `sanction_escrow_credence` (`upfront[4]` reduced at `z = 3.0`) and proposal weight (`exec4` share reduced at `z = 3.0`). (2) In `run_m8_ehr` (`P31`, `16` seeds, `z = 3.0`), `ehr_expected_response` (`L118`) gives exact tit-for-tat on novel actors (`0.0` error), preserves cooperative allies (`re_pos` forgiveness vs `:blind_retaliate`, `z = 3.0`), deters hostile repeat aggressors (`re_neg` overreaction vs `:naive_appease`, `z = 3.0`), and keeps `irreparable_retaliations == 0`. (3) In `run_m8_enforcement` (`P32`, `16` seeds, `z = 3.0`), contract harm-bound screening (`is_valid_contract`), three-tier enforcement (`DesignAutomated` restorative debits, `Persuasive`, audited-only `ForcibleRestraint`), and `CvCnt` / `Harm_Intv` preserve civilizational continuity (`16/16`) and cut residual harm vs `:unaudited_coercion` and `:unenforced` (`z = 3.0`). (4) `SimTrace`, `build_sim_trace(rc)` over composed continuous-coupled runs (`run_coupled(..., continuous = true)`), and all 9 `Conj_*` checks (`conj_mm_competition_converges` .. `conj_delegation_dispersed`) are implemented in `analysis.jl` and verified in `analysis_tests.jl` and `probe_tests.jl` (`P33`).

Not yet demonstrated: field-pilot validation of whether people take the advice, whether markers track welfare, and whether score-only adoption spreads voluntarily (see Epistemic scope `(c)` below).

---

##  Epistemic scope: what is proved, what is simulated, what is open

**(a) Deductive guarantees (Lean 4).** The 587 theorems in [`Benefuture/`](Benefuture) and the 42
bridge theorems (`41` differential checks) in [`BenefutureTest/`](../BenefutureTest) hold for the definitions as written. Designs
tagged [P] live in `Benefuture/Proposed/`. Behavioural claims are stated as `Conj_*` in
[Benefuture/Systems/Conjectures.lean](../Benefuture/Systems/Conjectures.lean) and are unproved. No
theorem shows the definitions describe people, and no proof links the Float reference to ℝ.

**(b) Synthetic multi-agent dynamics (Julia, spec 8.85).** Agents, models and measurements are noisy
at empirically adapted levels, and adversaries search for the worst strategy. The results are
distributional claims under the stated toy assumptions, tested by the significance rule. Only
distributional claims are portable across platforms: floating point moves single seeds.

**(c) Open for field pilots.** Whether people take the advice, whether markers track welfare, whether
domain currencies hold value, and whether score-only adoption spreads voluntarily are empirical
questions. They belong to the phased, score-only pilots of the
[Implementation prototype](https://benefuture.miraheze.org/wiki/Implementation_prototype), running in
parallel with existing institutions and issuing no currency in Phase 1. The first planned contact with real data is not an attempt to fit history. For documented good and
bad decisions (pandemic interventions, monetary policy, the Challenger launch, the Montreal
Protocol), it asks what Benefuture would have chosen on the information then available, whether that
differs from what was chosen, and how the outcome would likely have differed. The counterfactuals are
estimated by competing methods with intervals. Cases are chosen by criteria written beforehand, so
that a sound decision with bad luck is not scored as an error. Forecasters' records, replayed on
rolling windows, supply the credences ([`docs/DATA.md` §16](DATA.md)). Real-world data plans are in
[`docs/DATA.md`](DATA.md); the model description follows ODD ([`docs/ODD.md`](ODD.md)).

Records that keep the layers honest with each other:

- [`docs/BACKPROPAGATION.md`](BACKPROPAGATION.md): findings and author rulings flowing back to
  the sources.
- [`docs/SPEC_DIVERGENCES.md`](SPEC_DIVERGENCES.md): where the Lean chooses between readings.
- [`docs/SIM_CONJECTURES.md`](SIM_CONJECTURES.md): behavioural claims in measurable form.
- [`docs/SOTA.md`](SOTA.md): state of the art per mechanism.

Status tags: `[R]` ratified, `[P]` proposed, `[OPEN]`, `[CONJ]`.

---
