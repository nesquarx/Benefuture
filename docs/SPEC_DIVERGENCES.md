# Benefuture Specification Divergences

This document records every place where the Lean 4 formal specification diverges from, chooses between interpretations of, or extends `spec/Bf_Pseudocode.txt` and the background articles (`docs/articles/*.txt`).

Per the Ground Rules:
- Sources of truth: `spec/Bf_Pseudocode.txt`, then `docs/articles/*.txt`.
- Every definition cites its pseudocode line.
- Where Lean deviates or chooses, a `-- SPEC-CHOICE:` comment is placed in the code and recorded here.
- Status tags: `[R]` ratified by the author; `[P]` proposed default; `[OPEN]` unresolved.

---

## 1. Phase 1 Divergences (Honesty and Cleanup)

### 1.1 Repugnant Conclusion ([OPEN])
- **Source**: `Philosophy.txt` mentions Parfit's Repugnant Conclusion. `Bf_Pseudocode.txt` does not specify a baseline flourishing floor.
- **Divergence**: Previous formalizations introduced an ad hoc `FLOURISHING_BASELINE_FLOOR := 100000` (0.10) and claimed "structural dissolution" of the Repugnant Conclusion.
- **Lean Spec Choice**: Removed `FLOURISHING_BASELINE_FLOOR` and the dissolution claims. Added an `[OPEN]` note and formal lemma `floor_shifts_repugnant_conclusion`: for any non-zero floor $f > 0$, a sufficiently large population $n$ at wellbeing $f$ exceeds any fixed finite flourishing population. The floor relocates the threshold rather than solving the paradox.

### 1.2 Anti-Corruption Choice Architecture (AC) ([P])
- **Source**: `Bf_Pseudocode.txt` L159 (worded then `AntiCorruption := ChoiceArchitecture(Effort(Good) < Effort(Bad));`, now `AntiCorruption«AC» := (Easier(Gd) > Easier(Bd), DistributedPo) -> ↓Cr(Po_e ⊆ E);`).
- **Divergence**: Previously framed as a mathematical theorem that $a < a + b + c$ from definition.
- **Lean Spec Choice**: Recast as `AntiCorruptionDesignRequirement`: a design parameter assumption requiring restorative friction to be strictly positive (`ac_friction_pos_assumption : 0 < restorativeFriction`).

### 1.3 Anti-Cobra Vulnerability Clawbacks (AdvAp) ([P])
- **Source**: `Bf_Pseudocode.txt` L160; `Adversarial adaptation.txt` §Nuance 1.
- **Divergence**: Previously claimed a theorem eliminating bounty farming.
- **Lean Spec Choice**: Recast as `AntiCobraDesignRequirement`: clawback $\ge$ bounty is guaranteed by construction in the reward formula (`creator_liability := bounty + overhead`), but preventing bounty farming critically assumes that causal attribution successfully detects who planted the flaw (`flaw_planter_attribution_assumption`).

### 1.4 Non-Circularity and Goodhart's Law ([P])
- **Source**: `Bf_Pseudocode.txt` L46-50.
- **Divergence**: Previously claimed a theorem that metric models prevent Goodhart gaming via `m.origin.isEmpirical = true`.
- **Lean Spec Choice**: Recast as `EmpiricalMarkerRequirement`: markers are empirical by construction, which prevents syntactic self-reference, but does NOT solve Goodhart's Law. Addressing Goodhart requires latent vs observed model competition.

### 1.5 Domain Causal Grounding ([P])
- **Source**: `Bf_Pseudocode.txt` L22.
- **Divergence**: Theorem `anti_gerrymandering_causal_grounding` was a definitional tautology returning the structure field `h_causal_nonempty`.
- **Lean Spec Choice**: Retained `h_causal_nonempty` as an explicit structure field / design requirement on `Domain`.

### 1.6 Deletion of Tautological and Overclaimed Theorems
- **Tautological subtyping theorems**: Removed 93 theorems of the form `foo_is_thing : (x : Thing).id = x.id := rfl`. Coercion instances (`Coe`) are preserved.
- **Legacy Risk Claims**: Removed `CivilizationalConcern`, `BenefutureSystemMitigation`, `calculate_systemic_mitigation`, `residual_risk`, and associated theorems asserting elimination of legacy civilizational risk via arbitrary linear coefficients.
- **Constant Yield Claims**: Removed `progressive_goal_yield` (which hardcoded a constant 1000) and `progressive_preserves_core_goal_under_all_contexts`.
- **Definitional Good/Bad Theorems**: Removed `good_action_*` and `harm_causing_action_*` which merely restated `decide (delta_v > 0)`.
- **Non-Spec Synergy Additions**: Removed `net_synergy_balance`, `synergy_pair_gains`, and `synergy_superadditive` (not part of L13 pseudocode formula).
- **Epistemic Dominance of Wireheading**: Dropped integer toy versions `epistemic_dominates_wireheading` and `epistemic_dominates_saturated_wireheading` pending faithful real formulation in Phase 2.

---

## 2. Phase 2 Divergences (Faithful Core Mathematics)

### 2.1 Unified Parameter Governance (GovParams & ParamSchedule) ([R], [P])
- **Source**: `Bf_Pseudocode.txt` L11-14, L25, L101, L157.
- **Specification**: All governed parameters ($\alpha, \beta, \gamma, \delta, \kappa, q_+, q_-, \lambda, \nu, h, \lambda_+, \lambda_-, Th_{sig}, Th_{gov}$) are unified into one record `GovParams` subject to Significant Threshold Governance (`SigThGv`).
- **Priority Schedule**: Instead of hardcoding ad-hoc integer multipliers (100, 60, 40), tiered priorities take weights from a general strictly decreasing `ParamSchedule` over $\mathbb{R}$.

### 2.2 Faithful Synergy Operator ($Sy$ and $\hat{Sy}$) over $\mathbb{R}$ ([R])
- **Source**: `Bf_Pseudocode.txt` L13-14.
- **Specification**: Formalized exactly per pseudocode:
  $$\Phi_s := \sum_i w_{s,i} a_{s,i}^{q_s} + \kappa \sqrt{\sum_{i<j} w_{s,i} w_{s,j} (a_{s,i} a_{s,j})^{q_s}}$$
  $$Sy := \Phi_+ - \Phi_- - \lambda \frac{\Phi_+ \Phi_-}{\Phi_+ + \Phi_-} \quad (0 \text{ when } \Phi_+ + \Phi_- = 0)$$
  $$\hat{Sy}(s) := \operatorname{sgn}(s) \frac{|s|^\nu}{|s|^\nu + h^\nu}$$
- **Proved Lemmas**:
  - `equal_gains_and_losses_are_negative`: for equal potentials $v > 0$ and $\lambda > 0$, $Sy(v, v) = -\lambda v / 2 < 0$.
  - `squashed_synergy_odd`: $\hat{Sy}(-s) = -\hat{Sy}(s)$.
  - `squashed_synergy_bounds`: $\hat{Sy}(s) \in (-1, 1)$ for $h > 0, \nu > 0$.
  - `squashed_synergy_strictly_monotone_nu_one`: strictly monotone for canonical $\nu = 1$.
  - `net_synergy_single_positive` & `net_synergy_single_negative`: strictly positive/negative for single positive/negative items.

### 2.3 Loss Aversion Scale Inversion below 1.0 ([OPEN] → resolved in §7.2, [R])
- **Source**: `Bf_Pseudocode.txt` L13: $q_+ = 1.1, q_- = 1.5$.
- **Finding**: With $q_- > q_+ > 1$, loss aversion behaves correctly for magnitudes $m > 1$ (`loss_aversion_holds_above_one`), but inverts for $0 < m < 1$ (`loss_aversion_fails_below_one`):
  $$\forall m \in (0, 1), \quad m^{q_-} < m^{q_+}$$
- **Spec Implication**: Because exponents $> 1$ compress sub-unitary quantities, higher penalty powers perversely attenuate micro-harms unless input variables are explicitly normalized against a unit scale threshold. Tagged `[OPEN]`.

### 2.4 Harm Tiers: Weighted vs Lexical Readings ([OPEN] → resolved in §7.3, [P])
- **Source**: `Bf_Pseudocode.txt` L61-63; `Benefuture goals.txt` #Harm.
- **Finding**:
  - Under a weighted reading (`HarmWeights`), $\mathbb{R}$ is Archimedean, so `finite_exchange_rate_weighted` proves $\exists n : \mathbb{N}, n \cdot w_{pass} \ge w_{irrep}$ (aggregation dilemma).
  - Under a lexical reading (`LexicalHarmLt`), `no_finite_exchange_rate_lexical` proves $\forall n : \mathbb{N}, (0, n) <_{lex} (1, 0)$ (no quantity of minor harms compensates one catastrophic harm).
- **Spec Implication**: Left unresolved as an open ethical parameterization choice between utilitarian optimization and deontological thresholds.

### 2.5 Freedom vs Necessary Harm Tension (Fr vs NHa) ([OPEN] → resolved in §6.1, [P]; §8.8 filter removal superseded by D3 tragic-choice-safe lexical guard [R])
- **Source**: `Bf_Pseudocode.txt` L55 ($NHa := Ha : Ha \to \uparrow V > Ha$) vs L135 ($Fr := f_{max}(\dots) \mid \neg Ha_{irreversible}$).
- **Finding**: Theorem `freedom_excludes_irreversible_necessary_harm` constructs an action causing irreversible harm where value yield exceeds harm ($\Delta V > Ha$). It satisfies $NHa$ (value-positive) but is categorically rejected by $Fr$ (deontological non-harm constraint).
- **Spec Implication**: Fundamental structural tension between global optimization and rights constraints; tagged `[OPEN]`.
- **Status**: §6.1 resolved it lexically (`Fr` filtering `G`'s candidates); §8.8 temporarily removed that filter because a rigid filter fails tragic choices; **2026-11-19 author ruling (`D3`) supersedes §8.8's filter removal** with the two-stage tragic-choice-safe lexical guard (`G` at `L74` with `fallbk: tragic`, and `Fr` at `L136` `¬Ha_imposed(..., ¬NHa_Estd)`, Lean `goal_G_lexical_fr` / `fr_guard_permissible`): `Fr` governs lexicographically whenever a permissible alternative exists and falls back to least net expected harm only in tragic choices (`BACKPROPAGATION` 8.47 & 2026-11-19).

### 2.6 Dynamic Assessment $As$ (L48) ([R])
- **Source**: `Bf_Pseudocode.txt` L48.
- **Specification**: Formalized `dynamic_assessment_real` over $\mathbb{R}$ with abstract functions `pr_predict`, `pr_counter`, and `me_measure` supplied by `MetricModel`. Proved `ex_post_uses_measurement_real` ($t > t_0$) and `ex_ante_uses_prediction_real` ($t \le t_0$).

### 2.7 Value $V$ and Goal $G$ Bugfix (SPEC-CHOICE)
- **Source**: `Bf_Pseudocode.txt` L73-74.
- **Value Function Simplification**: Removed early draft ad-hoc $\delta$ penalty and sentience multiplier `experienceLevel` from $V(A, b)$ (sentience multiplier tagged `[OPEN]`). $V$ computes $Sy_2$ directly over assessed inputs $[(U, \alpha \cdot Ha\_wt), (H, \beta \cdot \alpha \cdot Ha\_wt), (N, \gamma)]$.
- **Goal G Contracting Action Bugfix**: Previously, `goal_G` assigned value 0 to contracting actions, allowing an illegal contracting action (value 0) to outrank an eligible expanding action with negative value (e.g. -5).
  - Fixed by defining `is_eligible_action` and `eligible_actions` filtering candidates by reality enhancement.
  - **SPEC-CHOICE**: Adopted non-decreasing reality scope ($\Delta \ge 0$) as the eligibility baseline for $\uparrow \mathbb{R}$. A strictly positive requirement ($\Delta > 0$) would disqualify routine flourishing-preserving maintenance actions.
- **Distributional Push (`pushDistr`, L62)**: Marked `[OPEN]` and left unformalized in the core spec; requires formal population quantile distribution mechanics deferred to simulation.

---

## 3. Phase 3 Divergences (Ontology, Domains, and Reputation)

### 3.1 Pattern / Thing and RealityState Duality ([R], [P])
- **Source**: `Bf_Pseudocode.txt` L21-22, L132; `Architecture.txt` §Ontology.
- **Specification**: In `Reality.lean` and `Thing.lean`, `Thing` is an entity grounded in spacetime (`SpacetimeGrounding`), while `Pattern` is an abstraction with an evaluation predicate `«matches» : Thing → Bool`.
- **Extension & Predicates**:
  - `ext p R := R.things.filter (fun t => p.«matches» t)`
  - `IsIdentity p R :↔ (ext p R).card = 1`
  - `IsDomainPattern p R :↔ 1 < (ext p R).card`
- **Identity Disambiguation**: To distinguish identical twins, digital clones, or behavioral mimics from the underlying individual, identity resolution requires history worldline / spacetime grounding (`thing_identity_pattern`).
- **Identity Binding (`can_bind_id`, L132)**: An entity can only bind an identity pattern if confidence exceeds threshold and zero collision exists in the observed reality state.

### 3.2 Share-Based Partition of Unity vs Independent Weights ([P], [R] 8.156)
- **Source**: `Bf_Pseudocode.txt` L21-22, L113.
- **Finding & Divergence**: If domains are assigned unconstrained independent weights in $[0, 1]$, an action spanning multiple overlapping domain labels can multiply its influence, reputation rewards, and voting weight without bound (domain gerrymandering / double-counting vulnerability).
- **Lean Spec Choice**: Formulated `PartitionOfUnity` over `LeafDomain` where weights sum to 1 ($\sum_{l \in leaves} w_l = 1$). Proved `aggregate_no_double_count` and `aggregate_monotonicity` for parent domains.
- **Status ([R], ruling 8.156)**: the partition of unity is per relation type (causal, structural, communicative): memberships sum to 1 within each type. `RelationType`, `RelationPartitionOfUnity`, `relation_partition_sums_to_one`, `aggregate_no_double_count_per_relation`, and `relation_conservation_per_type` (`Benefuture/Ontology/Domain.lean`), plus `compute_hPos_rel`, `compute_hNeg_rel`, `conservation_positive_per_relation`, `conservation_negative_per_relation`, and `aggregate_hPos_per_relation_no_double_count` (`Benefuture/Ontology/Reputation.lean`), close the Lean build debt for per-type shares across domain aggregation and reputation history while keeping legacy `AttributedAction.leafShares` callers intact.

### 3.3 Domain Hierarchy Knaster-Tarski Fixed Point ([P])
- **Source**: `Bf_Pseudocode.txt` L21-22.
- **Specification**: In `Benefuture.Proposed.DomainHierarchy`, fuzzy subsethood $S(x, y)$ over action relevance is modeled as a monotonic operator on a complete lattice. Theorem `hierarchy_fixed_point_exists` proves existence of a fixed-point hierarchy via Knaster-Tarski, resolving circularity in mutually interdependent domains without ad-hoc cutoffs.

### 3.4 4-Component Reputation Architecture ([R], [P]; fourth component 8.149)
- **Source**: `Bf_Pseudocode.txt` L101 ("!halo, !horn, !transfer"), L113 ("VW_expert"), L118 ("EHR").
- **Specification**: Separated reputation into distinct state stores and views in `Benefuture/Ontology/Reputation.lean`:
  - `ReHistory`: Monotonic, append-only historical record ($hPos \ge 0, hNeg \ge 0$). Non-cancelling ledger.
  - `ReRelevance`: Current time-decayed domain competence ($rel \in [0, 1]$).
  - `RePredictionAccuracy`: Prediction accuracy (`prAcc : ℝ`, `PrAcc`, ruling 8.149).
  - `Re`: Transparent query view (`re_view`, theorem `re_view_prAcc_eq`) synthesizing history, relevance, prediction accuracy, and retracted items.
- **Anti-Halo Domain Isolation**: Proved theorem `anti_halo_domain_isolation` on `DecisionProfile` and `VW_expert`: a voter with zero relevance across a decision's leaf domain support receives exactly 0 expert voting weight, preventing cross-domain halo/horn leakage.
- **Fork / Merge Conservation**: In `Benefuture/Ontology/Entity.lean`, proved `fork_conserves_per_domain_*` and `merge_conserves_per_domain_*`, ensuring splitting or merging entities cannot manufacture or destroy reputation history or currency.
- **Prediction accuracy ([R], 8.149)**: ruled a fourth reputation component (L101, L113); `RePredictionAccuracy` (`prAcc`) is now present in `Re` and exposed via `re_view` (`re_view_prAcc_eq`) alongside `choice_skill_ref` in the reference/simulation.
- **Exponential vs Subtractive Decay ([R] exponential, 5.6)**: Provided both continuous exponential decay ($rel_0 \cdot \exp(-\lambda \Delta t)$) and linear bounded subtractive decay ($rel_0 - \lambda \Delta t$). Left open as a governance schedule decision. The lazy cache of §4.3 ([R]) and the reference and simulation (`Rep_decay_ref`) use the exponential form; the sources still name neither (BACKPROPAGATION 5.6).

---

## 4. Phase 4 Divergences (State, Step, Invariants, Governance & Incentives)

### 4.1 Ground Truth vs Measurement (Latent vs Observed) ([R], [P])
- **Source**: `Bf_Pseudocode.txt` L48-50; `Architecture.txt` §Measurement.
- **Specification**: In `Benefuture.Systems.State`, true flourishing variables ($U, H, N$) are latent world model properties (`LatentFlourishing`), distinct from noisy empirical observations (`ObservedMeasurement`).
- **Measurement Gap**: Defined `LatentObsGap(actual, observed) := |actual - observed|`.
- **Goodhart Resistance**: Incentives must strictly reward latent improvement, not purely observed proxies (`GoodhartResistantIncentive`).

### 4.2 Operational Semantics (State, Event, Step) ([R])
- **Source**: `Bf_Pseudocode.txt` L25, L26, L101, L113, L132, L157, L160.
- **Specification**: Small-step transition semantics `Step : State → Event → State → Prop` over 12 operational events (`mint`, `spend`, `escrow_lock`, `escrow_release`, `escrow_forfeit`, `bounty_post`, `bounty_claim`, `bounty_clawback`, `vote_cast`, `entity_fork`, `entity_merge`, `time_advance`).

### 4.3 RepCache & Lazy Continuous Decay ([R])
- **Source**: `Bf_Pseudocode.txt` L101 ("continuous decay").
- **Specification**: Defined `RepCache` storing `(lastUpdateTime, cachedScore, decayRate)`. Reads compute lazy decay $s \cdot e^{-\lambda \Delta t}$ on demand, avoiding continuous chain-wide writes.
- **Theorems Proved**:
  - `cache_correct`: Exponential decay commutes with summation over disjoint score components.
  - `decay_transitive`: Multi-checkpoint decay composition is transitive.
  - `checkpoint_sound`: Updating a cache at time $t$ preserves identical readings for all future queries $t' \ge t$.
- **Recount Triggers**: Formalized predicate `RecountNeeded` triggered by elapsed time $\Delta t > \Delta t_{\max}$, uncheckpointed events $N > N_{\max}$, or formal dispute.

### 4.4 System Invariant Preservation ([R])
- **Source**: `Bf_Pseudocode.txt` L26, L132, L157.
- **Theorems Proved over `Step`**:
  - `step_preserves_mem`: Append-only memory ledger. Past records are immutable (`Invariant_Mem`).
  - `step_preserves_id`: Active identity injectivity / uniqueness (`Invariant_Id`).
  - `SupplyAccountingIdentity`: Exact supply conservation ($\Delta \text{Supply} = \sum \text{Mint} - \sum \text{Burn} - \sum \text{Lost}$).
  - `step_preserves_escrow_soundness`: Escrow nominal equals upfront plus ongoing hold (`Invariant_EscrowSoundness`).
  - `auto_spill_enforces_ceiling`: Automatic balance spill to community treasury enforces $balance(E) \le Th_{bal}$ (`Invariant_BalOvflw`).

### 4.5 Governance & Incentives ([R], [P], [OPEN])
- **Source**: `Bf_Pseudocode.txt` L34, L114, L117, L160.
- **Liquid Democracy Acyclicity**: Defined `DelegationGraph` with well-founded acyclicity condition. Proved `delegation_no_trivial_cycles`.
- **Delegation Cap & Power Concentration ([OPEN] → resolved in §7.4, [R])**: Theorem `star_topology_power_concentration` proves that without a cap, a star delegation graph allows a single entity to concentrate 100% of voting weight. Proposed `SatisfiesDelegationCap` (e.g. 5% max weight).
- **Strict Propriety of Brier Score**: In `Benefuture.Governance.Incentives`, proved `brier_score_strictly_proper` via algebraic decomposition $\mathbb{E}[L(p)] = (p - q)^2 + q(1-q)$. Reporting truth $p = q$ is the unique global minimizer.
- **Anti-Cobra Incentive Compatibility**: Proved `bounty_incentive_compatible`: under clawback $C \ge B + D$, expected farming payoff is strictly negative whenever detection probability $p_{detect} > B / C$.
- **Uncollateralized Exploit Vulnerability ([OPEN])**: Documented `UncollateralizedExploitVulnerability`: if market short gains exceed $C$, or attacker wealth $W < C$, clawbacks cannot deter exploit planting.
- **Anti-Collusion EHR Attenuation**: Proved `complete_cyclic_attenuation` for mutual review pairs $(A \to B, B \to A)$, and noted limitation for cycles of length $\ge 3$ requiring global eigenvector centrality (`SybilCycleDetectionRequirement`).

---

## 5. Phase 5 Divergences (Reference Implementation & Test Vectors)

### 5.1 Decoupled Float Reference Architecture ([R], [P])
- **Source**: `Bf_Pseudocode.txt` L13-14, L21-22, L26, L48, L73, L101, L113, L117, L157.
- **Specification Architecture**:
  - The specification (`Benefuture`, over $\mathbb{R}$) uses Mathlib real numbers to prove axiomatic properties and structural invariants without floating-point rounding artifacts.
  - The reference implementation (`BenefutureReference`, over `Float`) is completely decoupled from Mathlib and from the specification library.
  - `Main.lean` (the executable `benefuture`) imports only `BenefutureReference`.
- **Test Vectors**: Emits canonical test vectors (`spec/vectors/*.json`) for $Sy, \hat{Sy}, As, V$, escrow splits, continuous lazy decay, and voting weights to guide downstream simulation implementations (e.g., in Julia).




---

## 6. Phase 6 Divergences (Population Direction)

### 6.1 Population Axiology by Direction ([R] decisions, [P] formalization)
- **Source**: `Bf_Pseudocode.txt` L54-55 ($Ha$, $NHa$), L62 (`pushDistr`), L68 ($Bounds_B$), L74 ($G$), L135 ($Fr$), L150 ($Harm\_Intv$).
- **Decisions ratified by the author**:
  - Bf ranks actions, not worlds. $V$ is per action; a being-level value is only an expected (speculated) lifetime tally over $Bounds_B$.
  - Existing beings may only be uplifted; removal via irreparable harm is never an option.
  - Withholding available uplift is not $Ha$, but is always comparatively worse than providing it under argmax.
  - `pushDistr` skew is a direction, not a target shape. The skew directions set the exchange rate between max and min.
  - Net-negative expected tallies never outweigh a smaller positive population.
  - $\uparrow$min may dip through an $NHa$ gap; priorities resolve which gaps to tunnel through.
- **Lean Spec Choice** (`Benefuture.Proposed.PopulationDirection`, not imported by core):
  - `choose_action`: $Fr$ filters candidates, then argmax over value. `chosen_action_fr_sound` proves the chosen action passes Fr (§7.8); `removal_never_chosen`: removing an existing being (irreparable harm known to occur) is never chosen. *(Superseded in §8.8; restored in tragic-choice-safe two-stage form via `D3` `goal_G_lexical_fr` / `lexical_fr_blocks_archimedean_override`.)*
  - `progress`, `pushDistr_aligned`, `pareto_dominates` (strict partial order: `pareto_irrefl`, `pareto_trans`), `pareto_front`. `pareto_front_nonempty` proves the filter never empties a non-empty choice set. Pareto-first is grounded in Sy's `find ∧ max(⋂ ↑x)` (L13).
  - Skew from populations: `pop_mean`, `pop_m2`, `pop_m3`, `skewness`, and the square-root-free direction key `skew_key` (`skew_key_eq`: key = γ·|γ|; `mul_abs_strictMono`: the key orders populations exactly as γ does). Direction-only `pushDistr` needs only a strictly monotone transform of γ.
  - `skew_direction_alone_permits_min_decline`: lowering the worst-off being ([2,6,8,9,10] → [0,6,8,9,10]) moves U toward left skew while min falls. Hence ↑min must hold jointly with the skew push.
  - `min_holds_over`: $\uparrow$min holds at the trajectory endpoint, with every dip covered by $NHa$. `tunnel_admissible_but_not_stepwise` proves that a stepwise filter rejects tunnels the trajectory criterion admits, so Pareto filtering must compare trajectories over the prediction horizon (L34).
  - `harm_intv_fires`; `nonclosing_tunnel_triggers_harm_intv`: a tunnel still open at the horizon has triggered $Harm\_Intv$ (L150) at some step.
  - `expected_tally`; `net_negative_never_outweighs_positive`.
  - `effective_types`; `copies_add_no_diversity`, `new_type_adds_diversity`. `population_novelty_eq_effective_types`: summing $N(x) := 1/Frequency(x)$ (L36) over a population gives the number of distinct types, so saturating diversity is derived from $N$, not added as a population term. Grounded in `Diversity.txt`: "diversity is built into the Novelty factor".
- **Arbitration note**: `Benefuture goals.txt` speaks of "target distribution shapes"; the author specified "more direction than shape". Reconciled through the pseudocode's `pushDistr` (L62): the push is toward a skew class (left, right, normal), not toward a parametrised target shape.
- **Resolves**: §2.5 ($Fr$ vs $NHa$) as a lexical ordering — $Fr$ filters the action set before $NHa$ can justify a harm, mirroring `eligible_actions` for $\uparrow\mathbb{R}$ (§2.7). Also resolves where diversity enters (through $N$).
- **Partially addresses**: §1.1 (Repugnant Conclusion) and the `pushDistr` note in §2.7. `floor_shifts_repugnant_conclusion` remains true, but its premise (ranking worlds by summed value) is not Bf's mechanism under this proposal.
  - `population_novelty_hist`; `population_novelty_hist_le`: with frequency counted against history in ℝ (L36), summed novelty is at most the number of distinct types (equality with empty history, `population_novelty_hist_nil`).
  - Choice pipeline: `Plan`, `plan_admissible` ($Fr$ ∧ `is_eligible_action`), `choose_plan`. `choose_plan_sound`: for any Pareto-monotone score, the chosen plan carries no irreparable or irreversible harm, does not contract ℝ, and is not Pareto-dominated by any admissible plan. `weighted_score_pareto_monotone`: positive-weight sums qualify. *(Replaced in §8.8; restored in `D3`'s two-stage `G` gate at `L74` with `Fr` at `L136` and tragic-choice fallback.)*
- **[OPEN]**:
  - Whether Sy (L13) over trajectory progress is Pareto-monotone. Progress components can be negative, and Sy's cross term $-\lambda\Phi_+\Phi_-/(\Phi_++\Phi_-)$ couples gains and losses; until proved, `choose_plan_sound` is stated for any Pareto-monotone score, with positive-weight sums as the proved instance.
  - Estimating `prog` (trajectory-level progress over the horizon) from MetricModel predictions.

### 6.2 Build Coverage of Proposed Modules (SPEC-CHOICE)
- **Finding**: The `Benefuture` library built only modules reachable from `Benefuture.lean`. `Proposed/` modules are deliberately not imported by core, so they were never compiled in CI.
- **Fix**: `lakefile.toml` globs `Benefuture.+`, so every module under `Benefuture/` is compiled without core importing `Proposed/`.

---

## 7. Phase 7 Divergences (Coherence and Simulation Readiness)

### 7.1 Sy Signature, Value and Harm Weight (SPEC-CHOICE, from L13)
- **Source**: `Bf_Pseudocode.txt` L13 (`Sy_{κ,q₊}([(x, w_+ = 1, w_- = w_+)])`), L61 (`Ha_wt: 1 + Sy_{½,1.5}(…)`), L73 (`V := Sy_{2}(As([(U, α, Ha_wt), (H, β, α·Ha_wt), (N, γ)]))`); `Benefuture goals.txt` (V uses "κ = 2"; harm is "counted as a weight on losses"; Ha_wt is "a convex synergy score").
- **Divergences fixed**:
  - V applied α·Ha_wt to U gains as well as losses, and used the default κ. Now `net_synergy_signed` takes items (x, w₊, w₋); V uses U: (α, Ha_wt), H: (β, α·Ha_wt), N: (γ, γ), with κ = 2.
  - Ha_wt read `Sy_{½,1.5}` as q₊ = 0.5, q₋ = 1.5, making it concave in severity. Read through the L13 signature it is κ = ½, q₊ = 1.5 (convex). `harm_tier_superlinear` proves doubling a tier more than doubles its contribution.
  - The reference `V_ref` treated H as harm and swapped λ and κ in its test vector. Rewritten to match the spec.
- **Proved**: `net_synergy_signed_single_gain`, `net_synergy_signed_single_loss`, `net_synergy_signed_gain_ignores_loss_weight` (harm weight never touches a gain).

### 7.2 Loss-Aversion Inversion Resolved by Significance (resolves §2.3, [R])
- **Source**: L25 (`(Pm_i ≥ Th_Cx) ⇒ Sig`), L48 (`As := Norm(… | Th_Cx)`).
- **Resolution**: Sy's inputs are As outputs in threshold units. `significant_assessment_preserves_loss_aversion`: every significant input has magnitude ≥ 1, where $m^{q_+} \le m^{q_-}$. The inversion lives only below the significance threshold.

### 7.3 Weighted vs Lexical Harm Resolved by Fr (resolves §2.4, [P])
- **Source**: L61 (Ha_wt is a Sy-weighted sum), L136 (Fr excludes irreversible harm).
- **Resolution**: Both readings hold, at different layers. Fr removes imposed irreversible and irreparable harm lexically before any weighting whenever a permissible alternative exists (`choose_plan_sound` §6.1, restored tragic-choice-safe by `D3` `goal_G_lexical_fr`, excluding consensual self-risk and `NHa_Estd` on `L136`, superseding §8.8's withdrawal); `Ha_wt` weights the remaining tiers and governs tragic fallbacks. No finite quantity of passing harm is ever traded against an imposed irreversible harm when a permissible option exists.

### 7.4 Delegation Cap from L114 (resolves §4.5 cap, [R])
- **Source**: L114 (`DelegateDnVote(S_i → S_j) if … CumulativeVoteWeight(S_j) < Th_k …`).
- **Resolution**: The cap is in the pseudocode. `accumulate_capped_bound`: under sequential delegation, a delegate's weight never exceeds Th_k + M, where M bounds a single delegator's weight. The star topology cannot form.

### 7.5 Reference Library Fidelity (simulation readiness)
- `As_ref` returned the raw measurement ex post and never normalised. Now `((t > t₀ ? Me : Pr) − Pr_counter) / Th_Cx`, matching `dynamic_assessment_real`.
- Added `Sy_signed_ref`, `HaWt_ref`, and population operators matching `Benefuture.Proposed.PopulationDirection`: `skew_key_ref`, `population_novelty_ref`, `effective_types_ref`, `pareto_front_ref`, `accumulate_capped_ref`.
- `Escrow_split_ref` took a protocol overhead that L84 does not specify; removed (upfront = nominal·P, hold = nominal·(1 − P)).
- `Voting_weight_ref` now takes the decision profile (Σŵ·Re, L113), the Government.txt coefficients (base, expertise, impact weights) and returns whether the vote is optional (VW < Th, L113). The base weight came from Government.txt, L113 then being silent on it; L113 now carries `Base_VW` and the domain-relative expertise term Re/ΣRe (BACKPROPAGATION 5.3, 8.22.1; `relative_reputation_ref`).
- `EHR_attenuate_ref` was misnamed: it implements cyclic-review attenuation (`attenuate_cyclic_reviews`), not EHR (L118). Renamed `cyclic_review_attenuate_ref`.
- Vectors: `assessment.json` and `value.json` regenerated with `defaultGovParams`; new `population.json`. Values agree with the Lean theorems (e.g. skew key −81/128 → −1.0646; novelty of 5 copies = 1).

### 7.6 Pseudocode Copies
- The root `Bf_Pseudocode.txt` (2026-10-16) predated the decisions recorded in `spec/Bf_Pseudocode.txt` (2026-10-19). The root copy is now identical to `spec/`, the recorded source of truth.

### 7.7 Open Findings
- **Harm schedule ([P], resolved)**: `compute_harm_weight` used the generic 6-weight schedule against 8 tiers, silently dropping Culture_offence and NHa_Estd. It now uses `harmSchedule`, one weight per tier: 0.9 > 0.7 > 0.45 > 0.15 > 0.08 > 0.04 > 0.01 (NHa_Estd = 0 omitted).
- **Di in H ([P])**: L37 defines `H(t) := ∫Positive(Se) + BiasMitigation + Di`. Di is read as experiential variety within one life (`experiential_variety` = distinct experiences / total; `repetitive_experience_variety`, `experiential_variety_le_one`), distinct from N, which scores outcomes against ℝ. See §7.9 for the H score.

- **EHR**: resolved in §8.7.

### 7.8 Fr per the Author's Reading of L136 ([R] reading, [P] parameters)
- **Source**: L136 `Fr := f_max(∃A, Imp, N, Po) | ¬Ha_(Estd ∨ Pr(P·severity>Th_high) ∨ irreversible)`. Author: Fr blocks established (not speculative) harm at long-term severity or worse, at high enough confidence; a mild chance of passing or time-loss harm does not block. Parameters chosen to match longtermist common sense.
- **Divergence fixed**: the previous Fr blocked any non-zero irreversible harm at any probability, which would block nearly every action.
- **Lean Spec Choice**: `HarmForecast` (profile + confidence), `FrParams`, `severity_score`, `established_severe`, `fr_permissible` (now `Fr`). Defaults: established at confidence 0.9; expected-severity ceiling 1; severities 1000 / 100 / 10 / 1 / 0.5 (irreparable / irreversible / long-term / passing / time loss).
- **Proved**: `fr_permissible_spec`, `established_severe_blocks`, `probable_severe_harm_blocks`; with defaults, `mild_passing_chance_permitted` (50% passing harm), `speculative_catastrophe_blocks` (1% irreparable), `remote_irreversible_chance_permitted` (0.1% irreversible), `certain_longterm_harm_blocks`.
- The certain-harm boundary `is_action_freedom_permissible` is kept as the special case used by the freedom metric.

### 7.9 Harm Reference Points and the H Score ([R])
- **Source**: L54 `Ha(t) := ↓U(t) ∨ ↓H(t)`, L37 `H := ∫Positive(Se) + BiasMitigation + Di`. Author: the H score is a positive structure; H-harm is a drop below the rolling average; U-harm is a drop below the being's running maximum. Coming down from a giddy rush is not harm; forgetting understood relationships is. Bias mitigation is done by MMs. Consistent with `Happiness.txt` ("rewarding boosts … leveling back to the optimal state") and `Harm.txt` ("reduces … over time").
- **Bias as a graded, separate claim (decision)**: bias covers malice, but also doom-scrolling dopamine and drug-induced stupor. MMs attach to each source a `BiasClaim` (degree b, confidence c, both in [0, 1]); measured intensity stays raw and `bias_mitigation` = −Σ c·b·intensity is a separate term, as L37 writes it. Reasons: measurement (Me, L48) and model claims are different kinds; a separate claim can be audited, contested by competing MMs and revised (L49–52) without touching what was measured; graded claims fit graded bias. Bias is claimed independently of tier: peak-tier sources are already down-weighted by L59, and are not discounted again for being peaks.
- **Lean Spec Choice**: `BiasClaim`, `HappinessSource`, `positive_integral`, `bias_mitigation`, `happiness_score`; `rolling_average`, `h_harm`, `u_harm`.
- **Proved**: `happiness_score_eq` (each source counts (1 − c·b)), `happiness_score_nonneg`, `unclaimed_source_counts_fully`, `fully_biased_contributes_nothing` (malice with full confidence adds nothing; the victim's Ha still counts, so harm for pleasure is net negative), `more_bias_less_happiness`; `forgetting_is_harm`, `u_at_max_no_harm`, `h_at_or_above_average_no_harm`, `coming_down_not_harm` (window [1,1,1,5], H 5 → 2). `withholding_incurs_no_harm` (Proposed) uses these reference points.
- **Parameters, not open questions ([R])**: the rolling-window length and the weights that aggregate competing MMs' bias claims (from MM competition results, L49) are parameters. They start from bootstrap defaults (Bf system-design bootstrap) and are then governed by SigThGv (L158). The spec defines the space; simulation explores values.

---

## 8. Phase 8 Divergences (Meta Space, Integration, Simulation Readiness)

### 8.1 Sy is Pareto-Monotone ([R])
- **Source**: L13.
- **Proved**: `net_synergy_raw_strict_mono_plus` (strictly increasing in Φ₊ for 0 ≤ λ ≤ 1: the change is (P′ − P)(1 − λM²/((P + M)(P′ + M))) > 0), `net_synergy_raw_strict_anti_minus` (strictly decreasing in Φ₋ for λ ≥ 0), `phi_of_mono`, `phi_of_strict_mono`. `sy_score_pareto_monotone`: Sy over trajectory progress is Pareto-monotone for positive weights and exponents, κ ≥ 0, 0 ≤ λ ≤ 1. Sy itself can therefore rank progress vectors (used by G, §8.8).
- **Consequence**: λ ≤ 1 is a structural requirement, recorded in `Admissible` (§8.2). Above 1, a mixed gain/loss profile could rank below a dominated one.

### 8.2 Parameter Space and SigThGv ([R] structure, [P] bootstrap values)
- **Source**: L11, L13–14, L25, L54, L61, L73, L101, L114, L135, L157.
- **Lean Spec Choice** (`Benefuture.Systems.ParamSpace`): `ParamVector` (every governed parameter), `Admissible` (ranges and joint constraints: L11 order; q₊ > 1; q₋ ≥ q₊; 0 ≤ λ ≤ 1; Fr confidence in (0, 1]; ordered severities; window ≥ 1; delegation cap in (0, 1]), `bootstrapParams`, `toGovParams`, `toFrParams`, `GovMode`, `gov_step`/`gov_run` (proposals adopted only if admissible), `perturb_step`/`perturb_run` (controlled perturbation within δ).
- **Proved**: `bootstrap_admissible`, `governed_params_admissible` (every point SigThGv can reach is admissible), `perturb_run_drift` (n perturbation steps move each field by at most n·δ; large moves need debate), `admissible_loss_aversion`, `admissible_dominated_plan_not_chosen` (§8.8). `dist_weight` (w_D, bootstrap 1, admissible > 0) is G's distribution weight.

### 8.3 Goal G Staged; No Sentience Multiplier; Kind-Labelled Tiers ([R] decisions, [P] formalization)
- **6a (G, L62 vs L74)**: superseded by §8.8.
- **6b (sentience)**: V has no sentience multiplier (L73). Capacity enters through absolute magnitudes of U and H; saturation (Ŝy) stays available if simulation shows utility-monster behaviour.
- **6c (L37 → L59)**: MMs label happiness sources (`HappinessKind`) and understanding changes (`UnderstandingKind`) by kind; `happiness_tiers_of` / `understanding_tiers_of` fill kind tiers from labelled items and take distributional tiers (baseline, median, floor) from the population. `kind_tiers_partition_happiness`: the kind tiers sum exactly to the bias-corrected H score. Di joins the eudaimonic tier ([P]).

### 8.4 Behavioural Conjectures ([CONJ])
- `Benefuture.Systems.Conjectures`: `SimTrace` (observables per step) and `Conj_MMCompetitionConverges`, `Conj_GoodhartReduction`, `Conj_GamingResistance`, `Conj_AdversarialRobustness`, `Conj_MinTracksPrediction`, `Conj_FloorsRise`, `Conj_NoRepugnantDrift`, `Conj_ParamStability`, `Conj_DelegationDispersed`. Definitions only: neither assumed nor proved.

### 8.5 Legacy Fixed-Point Modules ([R])
- About 25 modules still encode quantities as `Int` at SCALE = 10⁶. Full migration to ℝ is deferred; `Benefuture.Systems.FixedPoint` proves the key operations are within one micro-unit of their ℝ counterparts: `int_ediv_approx`, `escrow_fixed_point` (L84), `norm_assessment_fixed_point` (L48), `novelty_fixed_point` (L36). Simulations implement the ℝ / Float definitions.

### 8.6 Transaction Pricing and Infrastructure Cost ([R])
- **Source**: L82, L83, L84, L86, L96, L99; `Benefuture currency.txt` (Resource Accounting, Pricing, endogenous supply).
- **Finding**: the reference escrow split had taken a 5% "protocol overhead" with no source (removed in §7.5). If it was meant to price MM/TN infrastructure, it had the wrong base (predicted value, not resources consumed), the wrong destination (a rent, where L99 burns resource use and L96 pays contributors) and the wrong timing (taxing uncertainty held in escrow).
- **Lean Spec Choice** (`Benefuture.Economy.Pricing`, ℝ): `ResourceUse` (physical, compute, network, time), `ResourcePrices`, `resource_cost`, `transaction_price` = resource cost − credit + credit·(1 − P), `supply_delta` (measured good − resource cost − harm; no protocol term), `competition_efficiency` = ΔV / (ΔRc + Δt).
- **Proved**: `transaction_price_eq` (price = cost − P·credit), `price_strictly_increases_with_compute`, `price_strictly_increases_with_network`, `unmodelled_action_pays_resource_cost`, `price_negative_when_value_exceeds_cost`, `resource_use_without_good_burns`, `heavier_model_less_efficient` (a compute-heavy MM lowers its currency's efficiency and loses competition).

### 8.7 External Harm Response ([R] reading, [P] margin)
- **Source**: L117; `Life in benefuture.txt` (External Harm Response Protocol); `Critique addressal.txt`. Author: irreversible harm can be reparable, so "reparable only" excludes irreparable harm alone.
- **Lean Spec Choice** (`Benefuture.Governance.ExternalHarm`): `domain_ledger` (Σŵ·ΣRe± over the harm's domains: accumulated, un-decayed ledgers, L101), `p_forgive` = min(1, α·Re₊), `p_overreact` = min(1 − p_F, δ·Re₋), `ehr_expected_response` = h·(1 − p_F + margin·p_O), `ReparableResponse` (irreparable component = 0). `ehr_margin` added to the parameter space.
- **Proved**: `probabilities_sum_le_one`, `novel_entity_pure_tit_for_tat`, `cooperation_met_with_cooperation`, `ehr_response_bounds` (0 ≤ response ≤ (1 + margin)·h), `more_positive_reputation_lowers_response`, `forgiveness_bias` and `admissible_forgiveness_bias` (δ < α from L11 makes forgiveness strictly more likely than overreaction for equal ledgers: the "bias toward forgiveness" of Critique addressal.txt follows from the priority order).
- **[OPEN]**: whether existential threats lift the reparable cap inside EHR, or are decided by G.
- **Metadata**: bias claims and kind labels on measurements are model output metadata; H's definition (L37) consumes them without referring to MMs.

### 8.8 Goal G Restructured: Fr Two-Stage Gate (`D3`), Tail-Sensitive Floor (`D1`), EB Credence (`D2`), Assessed Distribution ([R] decisions; updated 2026-11-19)
- **Source**: L48, L62, L74, L84, L135–136; author rulings (prior §8.8 superseded on `Fr` filter, raw quantile floor, and prior-free `credence_ref` by 2026-11-19 rulings D1–D3).
- **Findings**: (1) Fr as a filter on G fails tragic choices: in a trolley problem every option carries established severe harm, so Fr empties the set or forbids the better option. Fr is a subgoal, a fair-weather rule for action-space maximisation; the priorities should produce it. (2) ↑min read on absolute trajectories also misfires on trolley problems; read counterfactually (A against ¬A, As L48), pulling the lever does not lower the floor. (3) The floor must be taken over the decision-time population: over survivors only, removing the worst-off raises it.
- **Lean Spec Choice** (`Benefuture.Proposed.PopulationDirection` §8–9): `Plan` carries stats and per-being levels after A and after ¬A, and assessed V(A, b) per being. `dist_score`: Sy over [U gain, H gain, Ha reduction, N toward normal], the first three at absolute levels: `level_gain W` = Σ_b W(after A) − W(after ¬A), equal to ∫ w·ΔS over fixed levels (S = number at or above). Shapes (`Shapes`): W_U slightly convex (meta-capacity, paradigm shifts), W_H concave (satisficing; unstable peaks), W_Ha convex. Dimension priority U > Ha > H (`DimPriority`). Ease of raising H is a cost (L82, L86), not a shape. V keeps its distributional tiers; D covers the population level (author). Replaces an intermediate design (range terms, moment skew and a significance gate), dropped because skewness penalises floor lifts mechanically and quantile ranks move with the bounds. `goal_value` = Σ_b Sy(V(A, b), D) with weights (1, w_D). `goal_G` = argmax over ↑ℝ ∧ ¬↓(U(max, min), H(min)) (counterfactually). Max H has no hard limit: happiness peaks are unstable. N has no range bounds: its floor is a proton's pattern and its peak any ID_t; novelty counts through its effects in V. L62's `↑(U, N, H)` becomes `↑(U, H)`. Ha levels are counted over lt, excluding NHa dips that close within it (`ha_lt`, `ha_lt_nonclosing_counts`). Diversity: Σ N over the population equals the number of distinct types (`population_novelty_eq_effective_types`), so variety enters G through ΣV given N is ℝ-relative (L36), not within-life N(Se); N's normal-shape skew term stays in D as the order/chaos balance (Σ N alone is maximised by noise). Fr stays defined (`Subgoals.Freedom`) and is reported per plan.
- **Proved**: `inaction_admissible` (so G always chooses, `goal_G_some`), `goal_G_sound`, `goal_value_strict_mono`, `dominated_plan_not_chosen` (trolley; Fr emergence when V's convex harm weights make the Fr-compliant plan better for every being), `admissible_dominated_plan_not_chosen`, `level_gain_perm` (anonymity), `levelling_down_never_helps`, `uplift_gain_nonneg`, `higher_u_gain_valued_more`, `lower_h_gain_valued_more`, `higher_harm_reduction_valued_more`, `inaction_dist_zero`, `dim_priority_order`, `sy_score_single`, `pushDistr_not_redundant` (V and D differ: the same H unit scores differently in D by level), `pigou_dalton_h`, `pd_run_raises` (any Pigou–Dalton sequence raises Σ W_H for every concave-shaped W_H: the "if" direction of Hardy–Littlewood–Pólya/Karamata), `u_sharing_gain_nonneg` (U is shared, not moved: teaching raises the learner and leaves the teacher's level intact, so U has no Pigou–Dalton dual), `dist_score_ignores_absent` (new beings cannot buy D), `uplift_beats_inaction`, `removal_cannot_raise_floor`, `survivor_floor_rises_on_removal`.
- **Removed**: `choose_action`, `chosen_action_fr_sound`, `removal_never_chosen`, `plan_admissible`, `choose_plan`, `choose_plan_sound`, `choose_plan_sy_sound`, `governed_choose_plan_sy_sound`, `plan_front`.
- **Open**: the W family (e.g. x^{1+ε} for U, satisficing-saturating for H) is a parameter for SigThGv and sim; robustness across whole families (second-order dominance for concave W, increasing convex order for convex W) is a candidate proof.
- **Simulation**: follows this section as updated by **2026-11-19 author rulings D1–D3**: **D3** promotes the two-stage tragic-choice-safe lexical Freedom guard (`G` at `L74` with `fallbk: tragic`, `Fr` at `L136` `¬Ha_imposed(..., ¬NHa_Estd)` excluding consensual self-risk and `NHa_Estd`, Lean `goal_G_lexical_fr` / `fr_guard_permissible`, `g_choose_lexical_fr`, optional `fr_ok` in `pop_choose`), superseding §8.8's removal of `Fr` from `G` without stalling tragic choices; **D1** promotes `use_tail_floor = true` (`G` at `L74` `tail(H < Th_H) → Me`, shift-invariant `tail_floor`: bottom-`q` CVaR on positive `U`, deprivation shortfall sum in `Me` for `H < h_ref`); in M7 a death is valued by its foreclosed future over the long-term window in the irreparable tier, inside ΣV (`life_value_ref`, BACKPROPAGATION 8.47 [P]), so the small sacrifice that lifts everyone else is blocked by both `Fr` and convex `Ha_wt` while lawful trolley redirects (`NHa_Estd` / tragic fallback) remain admissible. Newborns count in the floors at their predicted level and stay outside ΣV (B(t); `birth_level_ref`, 8.52 [P]). G runs per entity, each on its own noisy view (BACKPROPAGATION 8.50).

### 8.9 Domain Overlaps as Long-Term Rolling Averages ([R] ruling, [P] formalization; simulation)
- **Source**: L22 (`Rel ← Mem !declared`); Domain.txt (weights do not decay temporally; initial structure bootstrapped from established classifications); author ruling BACKPROPAGATION 8.12; `Benefuture.Proposed.DomainHierarchy` (`S_with_confidence` = S·n/(n+k)).
- **Lean Spec Choice** (`BenefutureReference.Domains`): `membership_rolling_ref` μ ← μ + r·(min(m_leaf, m_p) − m_leaf·μ), clamped to [0, 1], applied per logged action (executed or blocked). Its long-run average is the subsethood S(leaf, p); an action outside the leaf leaves μ unchanged, so domains never fade. Diverges from `S_with_confidence`, whose damping toward zero would fade sparsely used leaves.
- **Also**: `classify_network_ref` (descent from parents matched by signature membership to their member leaves, μ ≥ μ_min; remainder stuck at parents or the root), `fallback_network_ref` (ineligible leaves to eligible parents by μ, else StandCoin), `currency_eligible_ref` (novel threshold floored at 0.55, after a score-only phase; BACKPROPAGATION 8.35), `accuracy_ref` (1 / (1 + RMSE); no longer the escrow confidence).
- **Credence and accuracy ([R] 8.36 & 8.71 & D2, [P] formalization)**: `eb_credence` (`credence_rule = :eb`, promoted default under D2, `L84` `| Mem` domain prior) shrinks predicted value toward the `Mem` domain prior weighted by calibrated error variance, retiring prior-free `credence_ref` (`:normal`) as default while keeping empirical `record_credence_ref` (`:record`) available; `credence_accuracy_ref` (1 − Brier / 0.25, random guessing 0). Status thresholds 0.9 established, 0.75 novel or coarse, never below 0.55 (L82; 8.35–8.36).
- **Relative status bar ([R] 8.41, [P] formalization)**: `relative_bar_ref`: a leaf model backs its currency if it matches the accuracy of the qualified currency its work would otherwise fall to, capped at the established bar and floored at the coarse bar (L82).
- **Debatable escape ([R] 8.26.3, 8.38.2, [P] formalization)**: `escape_accept_ref`: a proposal tried locally is adopted only if it beats the incumbent by the significance rule, its gains exceed its harms and it caused no irreparable harm (L157); with `select_candidate_ref` and `gauge_radius_ref` (8.22.3).
- **Adversarial adaptation ([R] 8.38, 8.42, [P] formalization)**: `advap_reward_ref` (a share of the overstatement repaired, at least a floor), `advap_liability_ref` (reward plus audit, charged to the deceiver), `report_penalty_ref` (audits charged past a frivolous pattern), `ratchet_credence_ref` (escrow credence pulled towards a coin toss by the negative share of the actor's ledgers) (L160, L84).
- **Freedom**: `fr_permissible_ref` exports §7.8's `Fr` with its defaults; under **D3 (`L74`, `L136`, ruled 2026-11-19)** `goal_G_lexical_fr` / `fr_guard_permissible` operates as a tragic-choice-safe two-stage lexical guard on `G` (`Fr (fallbk: tragic)`), excluding consensual self-risk and `NHa_Estd`, superseding §8.8's report-only restriction.

### 8.10 Causal Distribution by Assessed Parts ([R] ruling, [P] formalization; simulation)
- **Source**: L94–96; author ruling BACKPROPAGATION 8.14; `Benefuture.Systems.Substrate` (`causal_contribution_ratio`, `causal_distribution_settlement`; counterexample `cc_clamped_overdistributes`).
- **Lean Spec Choice** (`BenefutureReference.Economy`): `cc_share_ref` (a part over its side's total, clamped to [0, 1]) and `cause_settlement_ref` (contribution × side total − escrow paid). The simulation splits an outcome into parts per being and contributor (gains valued together, losses together; side by assessment, `As_ref`), pays positive parts and penalises negative parts. The spec's clamped value-added ratio over the net outcome is not used.
- **Open** (when written): the undistributed remainder of mixed outcomes; deeper chains with degree of separation (L95 fallback).
- **Superseded** by outcome-first distribution (BACKPROPAGATION 8.16–8.18): Shapley shares over each outcome (`shapley_ref`, exact up to 10 contributors in the simulation), gated by the causal assessment's confidence (`cc_assessed_ref`), else the L95 traversal by degree of separation (`traversal_shares_ref`); nothing is left undistributed. Lean: `Benefuture.Proposed.OutcomeDistribution` (`shapley_null`, `sides_sum`, `paid_share_in_unit`, `breached_duty_assessed_negative`, `inaction_without_duty_assessed_zero`). Deeper chains remain one link deep in the simulation.

### 8.11 Sampled Shapley, the Delegation Cap's Bound, and the Revelation Game ([P] formalization)
- **Sampled Shapley** (`BenefutureReference.shapley_sampled_ref`, `shapley_sample_count_ref`; spec `Benefuture.Proposed.ShapleySampling`): beyond `SHAPLEY_EXACT_MAX` contributors (10) the simulation estimates Shapley shares from ⌈ln(2n/δ)/(2ε²)⌉ sampled orderings instead of the 2ⁿ coalition values of `shapley`. The shares are estimates: efficient and null-respecting on every sample (proved), within ε × each contributor's marginal range with probability 1 − δ (Hoeffding, cited). Outcomes with more than 62 contributors still fall to the L95 traversal (mask width).
- **Delegation cap** (`Benefuture.Proposed.DelegationWisdom`): the ratified L114 rule (accept while under the cap) bounds a delegate by cap + M, not by the cap; `accumulate_capped_strict` (accept only if the result stays within the cap) is the variant that gives max weight ≤ cap. The simulation and `accumulate_capped_ref` keep the ratified rule.
- **Revelation game** (`Benefuture.Proposed.RevelationGame`): simultaneous reporters split the bounty equally, and any other agent's report exposes an exploiter to full clawback plus restitution. Neither is stated in L160 or the Adversarial adaptation article (which give the reward and the retroactive clawback); both are modelling choices, the split being the worst case for a reporter.
- **Differential checks** (`BenefutureTest.Differential`): `advap_reward_ref` at share 1/10 and floor 1 matches `bounty_reward` only where the prevented harm is a multiple of 10 (the spec floors harm / 10 over ℤ); `Escrow_split_ref` matches `upfront_payment` within one unit (the spec floors parts per million). Both are recorded divergences of rounding, tested at build time.

### 8.12 Rulings 8.133–8.160: where the Lean and the simulation read the pseudocode (sweep 2026-11-15)
- **L83 resource accounting ([R], 8.133, 8.142, 8.145, 8.155)**: gain per cost with the audit inside the cost, `Δ↑(U, H) / ↓(Cost + Audit)`. Formalized in Lean (`Benefuture.Economy.Currency`: `ra_value_per_cost`, `ra_commons_reserve`, `ra_contraction_factor` + 6 proofs), Reference (`issuance_headroom_ref`, `deliverable_value_ref`, `ra_value_per_cost_ref`, `ra_commons_reserve_ref`, `ra_contraction_factor_ref`), exported (`bf_ra_value_per_cost`, `bf_ra_commons_reserve`, `bf_ra_contraction_factor`, `400/400` `ℚ` differential checks), and wired into M3c (`ra_domain`, `ra_alloc_weight`, `ra_reserve_horizon`, `ra_spend_contract`, `ra_audit_per_step`, `ra_horizon`, `ra_rate`). **Divergence**: opt-in in `M3cParams` (`ra_domain = false`, `ra_horizon = 0.0`, `ra_rate = 0.0`) so existing world baselines stay unchanged; resource capacity remains one global pool with per-domain `ra_unit_value` yield/audit estimation. RA must also size surpluses of stock and extraction capacity at every scale (8.234 [R]: `∧ Surplus{Stock, Extraction}(Rc, Dn, Cause, Fractal) | MarginalΔHa↓(Held) = MarginalΔV(Used)`, in the pseudocode since 2026-12-24 and not yet in Lean, whose docstrings quote the line without it, nor in the simulation: UW14); `ra_commons_reserve` does not do so, since it multiplies an average that already counts quiet months by the event rate again.
- **L113 vote weight ([R], 8.158, 8.160)**: `Base_VW + Sy(Expert VW, Impacted VW)` through the shared synergy function (κ = 1, q₊ = 1.1); `Voting_weight_sy_ref`, `Counted_impact_ref`. **Divergence**: the M5 switch `weight_synergy` is off by default (the earlier rule exactly) until a probe at z ≥ 3 supports turning it on; the post hoc discount (0.5) is a governed judgment value.
- **L116–L117 informed, responsibility factor & sanction escalation ([R], 8.152, 8.157, 8.159)**: `Informed := ∃ I ∈ Mem | I ∈ U(Ha(Outcome)), !Ig_pays`, `Responsibility(Informed, Counterfactual, Severity, Duty)` (L96), and `Rehabilitate(Escalate ← pattern(Re_-ve(Dn)))`. Built in Lean (`accident_split_conserves`, `accident_contributor_le_cap`, `mandated_education_informs_repeat`, `isolated_lapse_zero_escalation`, `repeated_pattern_escalates`, `pattern_escalation_monotone`, `isolated_lapse_no_restraint`, `sanction_escrow_ge_floor`, `sanction_escrow_monotone_in_pattern`, `rehabilitate_restraint_ge_min`, `doing_allowing_parity_when_informed_duty`, `bystander_omission_zero_responsibility`, `zero_counterfactual_zero_responsibility`, `responsibility_nonneg`, `responsibility_monotone_in_severity`, `informed_ge_uninformed_responsibility` in `Benefuture.Subgoals.Justice`; `accident_contributor_ref`, `accident_admin_ref`, `pattern_escalation_repeats_ref`, `sanction_escrow_credence_ref`, `rehabilitate_restraint_ref`, `responsibility_factor_ref` in `BenefutureReference.Justice`), exported (`bf_accident_contributor`, `bf_accident_admin`, `bf_sanction_escrow_credence`, `bf_rehabilitate_restraint`, `bf_responsibility_factor`, Julia `accident_split`, `sanction_escrow_credence`, `rehabilitate_restraint`, `responsibility_factor`), and wired into M3c (`accident_cap = true`, `mandate_education = true`, `sanction_escalate = true`; opt-in `responsibility_reading = false` with `responsibility_counterfactual`, `responsibility_severity`, `responsibility_accident_factor` so existing M3c/calibrated/battery baselines remain comparable until governed).
- **L18 identity binding & Technology Network weighted attestation ([P], 8.70, 8.149)**: Formalized in Lean (`Benefuture.Systems.TechnologyNetwork`: `weighted_attestation_say`, `binding_admits_weighted_spec` + 6 proofs including `compromised_nonpos_cannot_force_quorum`), `ℚ_spec` bridge (`bindingAdmitsWeightedQ_spec`, `400/400`), Reference/C-export (`binding_admits_weighted_ref`, `class_balanced_skill_ref`), and wired into both M3c (`bind_weighted`) and M5 (`bind_weighted` gating `:per_identity` sybil/fork extra votes in `M5Params`). **Divergence**: opt-in in M5 (`bind_weighted = false, bind_quorum = 0` by default) so legacy `fork_rule = :per_identity` baselines (`m6_tests.jl`) stay intact unless cluster binding is enabled.
- **8.134 / 8.136 predict-measure-adapt and score-only until converged ([R])**: Lean `prediction_on_track_ref`, `resolution_due_ref`; M3c `converge_init`, `legacy_funder`, `run_coupled` `shadow`. **Divergence**: all off by default so earlier readings stay comparable; a convergence test reuses `sequential_significant_ref` and adds no rule; no bootstrap leniency for young currencies (8.135), and the accuracy bar never falls (8.84).
- **Partition of unity per relation type ([R], 8.156)** and **fourth reputation component, prediction accuracy ([R], 8.149)**: closed in Lean (`Benefuture.Ontology.Domain` per-relation partition & `Benefuture.Ontology.Reputation` `RePredictionAccuracy` / `re_view_prAcc_eq`).
- **Scoped thresholds & subsidiarity by impact ([R], 8.150, 8.53-f/g)**: Formalized `deciding_scope_from`/`deciding_scope` + 6 theorems in `Benefuture.Systems.ParamSpace`, `deciding_scope_ref` (`bf_deciding_scope` in `BenefutureReference`), `decidingScopeQ_spec` (`400/400` in `BenefutureTest/Differential.lean`), and opt-in `nested_scopes` subsidiarity routing in `sim/src/m5.jl` (`P17` probe at `z = 3.0`). **Divergence**: opt-in (`nested_scopes = false` by default) so existing M5 baselines remain unchanged until nested scope networks are composed in M8.
- **Pseudocode checks**: `tools/check_pseudocode.py` blocks on copy identity and line citations; 261 undefined symbols are report-only until the author rules.

### 8.13 M8 network rules, `8.134` non-candidate PMA, External Harm Response & `SimTrace` (sweep 2026-11-18)
- **Extended-self morality & end-of-horizon `B25` (`7.12`, [R]/[P])**: Formalized `extended_self_feedback`, `end_of_horizon_score`, and choice-time `end_of_horizon_predicted_score` (`Benefuture.Subgoals.Morality`, separating choice-time `immediateOwn` from survival-gated `futureOwn`), exported as `bf_extended_self_feedback`, `bf_end_of_horizon_score`, `bf_end_of_horizon_predicted_score` (`BenefutureReference.Export`), differential-checked (`400/400` in `BenefutureTest.Differential`), and exercised in `run_m8` (`sim/src/m8.jl`, `P22`, `P24`). **Divergence**: financial property inheritance stays strictly zero (`inherited_wealth == 0.0`) while ideological and causal legacy (`Self«Sl»`, posthumous CD, recounted Re) persist past death.
- **Multi-hop influence liability (`7.14`, L8/L114, [P])**: Formalized `propagated_control` and `propagated_liability` (`Benefuture.Ontology.Entity`, 5 theorems, `bf_propagated_liability`, `400/400` `ℚ_spec`) paired with capped delegation, overflow, and AdvAp in `run_m8` (`P23`).
- **InfoHazard gating without censorship (`L127`, `B21`, [R])**: Formalized `ihz_access_risk_real` (`Benefuture.Epistemology.InfoHandling`, 3 theorems, `bf_ihz_access_risk`, `400/400` `ℚ_spec`) and exercised in `run_m8_ihz` (`P25`), pairing an open educational path (`clearance >= req_ed`) with `Informed` notice logged into `responsibility_factor`.
- **Art reception distribution & culture diversity (`7.13`, `L125–127`, `L158–159`, [P])**: Formalized `art_distribution_l1_loss`, `art_success_score`, and `art_surplus_value` (`Benefuture.Subgoals.Art`, 5 theorems, `bf_art_*`, `400/400` `ℚ_spec`) and exercised in `run_m8_art`, two-context confounder deconvolution `run_m8_art_confounders`, and `run_m8_culture` (`P26–P27`, `P29`).
- **Multi-hop truth propagation (`L133–134`, [P])**: Formalized `chain_truth_level` (`Benefuture.Epistemology.Truth`, 4 theorems, `bf_chain_truth_level`, `400/400` `ℚ_spec`) composed with `count_once` origin deduplication (`Sources.lean`) in `run_m8_truth` (`P28`).
- **External harm response & Law/Enforcement/Continuity (`L118`, `Ontology.Law`, `Systems.Enforcement`, `Subgoals.Continuity`, [P])**: Added multi-actor dynamic worlds `run_m8_ehr` (`P31`) and `run_m8_enforcement` (`P32`, three-tier enforcement hierarchy and `CvCnt` continuity).
- **`8.134` predict–measure–adapt on non-candidate proposals (`sim/src/m3c.jl`, [R])**: Added `proposal_pma`, `proposal_eta`, `proposal_eta_grace`, and `proposal_confidence` to `M3cParams`, resolving executed proposals against `resolution_due` / `prediction_on_track` (`P30`). **Divergence**: `proposal_pma = false` by default so baseline `M3c` suites stay comparable; empty `proposal_pma_calibration` defaults to `0.0` (never `NaN`) so `tr == run_m3c(...)` deterministic snapshot equality holds.
- **Composed `SimTrace` (`Benefuture.Systems.Conjectures`, `analysis.jl`, [CONJ])**: Added `build_sim_trace(rc)` mapping `run_coupled(..., continuous = true)` (`econ_trace`, `gov_trace`, `thresholds`) into `SimTrace` so the `Conj_*` checks run on composed simulations (`P33`). All nine read measured quantities (`P123`, 8.240). Four hold in 8 of 8 seeds of `P33` (floors rise, no repugnant drift, settings settle, adversaries below half); five do not and are marked broken there.

### 8.14 Rulings 8.212 to 8.220: where the sources, Lean and simulation differ (sweep 2026-12-23)
- **Births (8.216, [R])**: no upfront escrow. `birth_escrow_ref`, the birth-escrow theorems, the M7 rungs and the opt-in `pop_support = :escrow` still model the 8.52 escrow reading; the `M3cParams` default is `:priced` (8.223; the living population is itself off), with `birth_split_ref` (8.217, [P]).
- **Privilege (8.220, [R])**: in the Law article and in Lean (`privilege_ref`, 8.228); no pseudocode line. Floors by privilege group (8.218, 8.219) are evaluation output with provisional groups [P]; no rule reads them.
- **Ids as fingerprints (8.212, [R])**: the simulation follows it only in the opt-in learned-effects world (8.210, 8.214); there the inherited weight is a share of records, which loses a found group below its discovery floor (8.214, open).
- **Subgroup harm clause (8.205)**: rules in the reference with integer-verdict theorems, opt-in; the harm boundary (0.1 in effect units) is a placeholder with no source.

