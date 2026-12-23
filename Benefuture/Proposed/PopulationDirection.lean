/-
  Benefuture.Proposed.PopulationDirection
  [P] Proposed population axiology by direction rather than by world-ranking.
  Corresponds to: Bf_Pseudocode.txt L54-55 (Ha, NHa), L62 (pushDistr), L68 (Bounds_B),
  L74 (G), L136 (Fr), L151 (Harm_Intv).

  Design decisions (from discussion with the framework author):
  1. Bf ranks actions, not worlds. V is per action; a being-level value exists only as an
     expected lifetime tally over Bounds_B, computed under the best available uplift policy.
  2. Existing beings may only be uplifted: removal is dominated whenever uplift is available, and
     cannot raise the floor, which is taken over the decision-time population. Fr is a subgoal
     (a fair-weather rule for action-space maximisation), not a filter on G; in tragic choices
     (trolley problems) the priorities decide.
  3. Withholding uplift is not Ha (no ↓U, ↓H); it is only comparatively worse under argmax.
  4. pushDistr is directional and assessed counterfactually (As, L48), at absolute levels rather
     than quantile ranks: D sums each being's change through a priority-shaped transform (U slightly
     convex, H concave, harm convex), so bound shifts cannot fake progress. ¬↓(U(max, min), H(min)) is hard on G,
     held over the trajectory; inaction always satisfies it (its counterfactual is itself).
  5. ↑min may dip inside an NHa tunnel, provided the trajectory endpoint recovers within the
     prediction horizon (lt, L34). A stepwise filter would reject every such tunnel.
  6. Net-negative expected tallies never outweigh a positive population, whatever its size.
  7. Diversity counts distinct types: copies saturate, so numbers alone cannot buy it.

  IMPORTANT ARCHITECTURAL RULE:
  The core Benefuture modules MUST NOT import this file. This is a swappable proposed default.
-/

import Mathlib.Data.Real.Basic
import Mathlib.Data.Finset.Card
import Mathlib.Data.List.MinMax
import Mathlib.Data.List.FinRange
import Mathlib.Algebra.BigOperators.Group.Finset.Basic
import Mathlib.Algebra.Order.BigOperators.Group.Finset
import Mathlib.Data.Real.Sqrt
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.NormNum
import Mathlib.Tactic.IntervalCases
import Mathlib.Tactic.FinCases
import Mathlib.Tactic.Ring
import Benefuture.Ontology.Entity
import Benefuture.Axiology.Priorities
import Benefuture.Axiology.Value
import Benefuture.Subgoals.Freedom
import Benefuture.Systems.ParamSpace

namespace Benefuture.Proposed

open Benefuture.Math
open Benefuture.Ontology
open Benefuture.Axiology
open Benefuture.Subgoals
open Benefuture.Systems

/- --- 1. Harm and withholding (L54) --- -/

/--
  [P] Withholding uplift is not Ha (decision 3). Harm is measured against reference points
  (U: running maximum; H: rolling average; `u_harm`, `h_harm`). A being whose levels are
  unchanged at an unharmed state stays unharmed.
-/
theorem withholding_incurs_no_harm (history window : List ℝ) (u h : ℝ)
    (hu : ∀ x ∈ history, x ≤ u) (hh : rolling_average window ≤ h) :
    u_harm history u = 0 ∧ h_harm window h = 0 :=
  ⟨u_at_max_no_harm history u hu, h_at_or_above_average_no_harm window h hh⟩

/- --- 2. Directional pushDistr (L62) and Pareto dominance --- -/

/--
  [P] Population statistics supplied by MetricModel over lt: the bounds held by ¬↓ and N's
  deviation from the normal shape (Di's order/chaos balance).
-/
structure DistrStats where
  normDevN : ℝ  -- deviation of N from the normal shape (|skew|, excess kurtosis)
  minU     : ℝ  -- floor: a thresholded low quantile, not the literal tail (L74)
  minH     : ℝ  -- floor: a thresholded low quantile, not the literal tail (L74)
  maxU     : ℝ

/--
  [P] Progress vector from s₀ to s₁, oriented so that higher is better in every component:
  N toward normal; ↑min U, ↑min H, ↑max U. In G, s₀ is the counterfactual (after ¬A) and s₁ the
  outcome after A (As, L48).
-/
def progress (s₀ s₁ : DistrStats) : Fin 4 → ℝ :=
  ![s₀.normDevN - s₁.normDevN, s₁.minU - s₀.minU, s₁.minH - s₀.minH, s₁.maxU - s₀.maxU]

/-- [P] A step is pushDistr-aligned iff no component moves the wrong way. -/
def pushDistr_aligned (s₀ s₁ : DistrStats) : Prop :=
  ∀ i, 0 ≤ progress s₀ s₁ i

/-- [P] Pareto dominance: at least as good on every criterion, strictly better on one. -/
def pareto_dominates {k : ℕ} (p q : Fin k → ℝ) : Prop :=
  (∀ i, q i ≤ p i) ∧ ∃ i, q i < p i

theorem pareto_irrefl {k : ℕ} (p : Fin k → ℝ) : ¬ pareto_dominates p p := by
  rintro ⟨_, i, hi⟩
  exact lt_irrefl _ hi

theorem pareto_trans {k : ℕ} {p q r : Fin k → ℝ}
    (hpq : pareto_dominates p q) (hqr : pareto_dominates q r) : pareto_dominates p r := by
  obtain ⟨hle₁, _⟩ := hpq
  obtain ⟨hle₂, i, hi⟩ := hqr
  exact ⟨fun j => le_trans (hle₂ j) (hle₁ j), i, lt_of_lt_of_le hi (hle₁ i)⟩

open Classical in
/-- [P] Pareto filter: keep only candidates not dominated by another candidate. -/
noncomputable def pareto_front {k : ℕ} (ps : List (Fin k → ℝ)) : List (Fin k → ℝ) :=
  ps.filter (fun p => decide (¬ ∃ q ∈ ps, pareto_dominates q p))

theorem sum_lt_of_dominates {k : ℕ} {p q : Fin k → ℝ} (h : pareto_dominates q p) :
    ∑ i, p i < ∑ i, q i := by
  obtain ⟨hle, i, hi⟩ := h
  exact Finset.sum_lt_sum (fun j _ => hle j) ⟨i, Finset.mem_univ i, hi⟩

/--
  [P] THEOREM: The Pareto filter never empties a non-empty choice set.
  This is the "find ∧ max(⋂ ↑x)" step of Sy (L13): find the actions not dominated on the
  intersection of improvements, then maximise among them (Sy-weighted, [OPEN]).
-/
theorem pareto_front_nonempty {k : ℕ} (ps : List (Fin k → ℝ)) (hne : ps ≠ []) :
    pareto_front ps ≠ [] := by
  obtain ⟨p, hp⟩ : ∃ p, p ∈ ps.argmax (fun p => ∑ i, p i) := by
    cases h : ps.argmax (fun p => ∑ i, p i) with
    | none => exact absurd (List.argmax_eq_none.mp h) hne
    | some p => exact ⟨p, rfl⟩
  apply List.ne_nil_of_mem (a := p)
  unfold pareto_front
  rw [List.mem_filter]
  refine ⟨List.argmax_mem hp, ?_⟩
  simp only [decide_eq_true_eq]
  rintro ⟨q, hq, hdom⟩
  have h1 := List.le_of_mem_argmax hq hp
  have h2 := sum_lt_of_dominates hdom
  linarith

/- --- 2b. Skew direction computed from a population (L62) --- -/

/-- Population mean. -/
noncomputable def pop_mean (l : List ℝ) : ℝ :=
  l.sum / l.length

/-- Second central moment. -/
noncomputable def pop_m2 (l : List ℝ) : ℝ :=
  (l.map (fun x => (x - pop_mean l) ^ 2)).sum / l.length

/-- Third central moment. -/
noncomputable def pop_m3 (l : List ℝ) : ℝ :=
  (l.map (fun x => (x - pop_mean l) ^ 3)).sum / l.length

/-- Standardized skewness γ = m₃ / m₂^{3/2}. -/
noncomputable def skewness (l : List ℝ) : ℝ :=
  pop_m3 l / (pop_m2 l * Real.sqrt (pop_m2 l))

/--
  [P] Square-root-free direction key: γ·|γ| = m₃·|m₃| / m₂³.
  Because pushDistr is directional, any strictly monotone transform of γ serves.
-/
noncomputable def skew_key (l : List ℝ) : ℝ :=
  pop_m3 l * |pop_m3 l| / pop_m2 l ^ 3

theorem skew_key_eq (l : List ℝ) (h : 0 < pop_m2 l) :
    skew_key l = skewness l * |skewness l| := by
  unfold skew_key skewness
  have hs : 0 < Real.sqrt (pop_m2 l) := Real.sqrt_pos.mpr h
  have hsq : Real.sqrt (pop_m2 l) ^ 2 = pop_m2 l := Real.sq_sqrt h.le
  rw [abs_div, abs_of_pos (mul_pos h hs), div_mul_div_comm]
  have hden : (pop_m2 l * Real.sqrt (pop_m2 l)) * (pop_m2 l * Real.sqrt (pop_m2 l)) =
      pop_m2 l ^ 3 := by
    have : (pop_m2 l * Real.sqrt (pop_m2 l)) * (pop_m2 l * Real.sqrt (pop_m2 l)) =
        pop_m2 l ^ 2 * Real.sqrt (pop_m2 l) ^ 2 := by ring
    rw [this, hsq]
    ring
  rw [hden]

/-- x ↦ x·|x| is strictly monotone, so skew_key orders populations exactly as γ does. -/
theorem mul_abs_strictMono : StrictMono (fun x : ℝ => x * |x|) := by
  intro a b hab
  simp only
  rcases le_total 0 a with ha | ha <;> rcases le_total 0 b with hb | hb
  · rw [abs_of_nonneg ha, abs_of_nonneg hb]; nlinarith
  · linarith
  · rw [abs_of_nonpos ha, abs_of_nonneg hb]
    rcases hb.lt_or_eq with hb' | hb'
    · nlinarith [mul_pos hb' hb', mul_self_nonneg a]
    · subst hb'
      nlinarith [mul_pos (neg_pos.mpr hab) (neg_pos.mpr hab)]
  · rw [abs_of_nonpos ha, abs_of_nonpos hb]; nlinarith

/--
  [P] THEOREM: Skew direction alone is degenerate.
  Lowering the worst-off being from 2 to 0, bulk unchanged, moves U toward left skew
  (skew_key: -81/128 → about -1.06) while min falls. Hence ↑min must hold jointly with the skew push.
-/
theorem skew_direction_alone_permits_min_decline :
    skew_key [0, 6, 8, 9, 10] < skew_key [2, 6, 8, 9, 10] := by
  have a2 : pop_m2 [2, 6, 8, 9, 10] = 8 := by norm_num [pop_m2, pop_mean]
  have a3 : pop_m3 [2, 6, 8, 9, 10] = -18 := by norm_num [pop_m3, pop_mean]
  have b2 : pop_m2 [0, 6, 8, 9, 10] = 316 / 25 := by norm_num [pop_m2, pop_mean]
  have b3 : pop_m3 [0, 6, 8, 9, 10] = -5796 / 125 := by norm_num [pop_m3, pop_mean]
  unfold skew_key
  rw [a2, a3, b2, b3, abs_of_neg (by norm_num), abs_of_neg (by norm_num)]
  norm_num

/- --- 3. ↑min over a trajectory, with NHa tunnels (L55, L62, L151) --- -/

/-- [P] Stepwise ↑min: min never dips at any step of the horizon. -/
def stepwise_min_monotone (m : ℕ → ℝ) (h : ℕ) : Prop :=
  ∀ t < h, m t ≤ m (t + 1)

/--
  [P] ↑min over a trajectory: the endpoint recovers to at least the start, and every
  dip along the way is covered (an Fr-permitted NHa step, closed under Harm_Intv).
-/
def min_holds_over (m : ℕ → ℝ) (h : ℕ) (covered : ℕ → Prop) : Prop :=
  m 0 ≤ m h ∧ ∀ t < h, m (t + 1) < m t → covered t

theorem stepwise_endpoint (m : ℕ → ℝ) : ∀ h, stepwise_min_monotone m h → m 0 ≤ m h
  | 0, _ => le_refl _
  | n + 1, hs =>
    le_trans (stepwise_endpoint m n (fun t ht => hs t (Nat.lt_succ_of_lt ht)))
      (hs n (Nat.lt_succ_self n))

/-- [P] Stepwise monotone trajectories satisfy trajectory-level ↑min, whatever the cover. -/
theorem stepwise_implies_min_holds (m : ℕ → ℝ) (h : ℕ) (covered : ℕ → Prop)
    (hs : stepwise_min_monotone m h) : min_holds_over m h covered := by
  refine ⟨stepwise_endpoint m h hs, fun t ht hdip => ?_⟩
  exact absurd (hs t ht) (not_le.mpr hdip)

/-- A two-step NHa tunnel: min dips from 1 to 0, then recovers to 2. -/
def tunnel_example : ℕ → ℝ
  | 0 => 1
  | 1 => 0
  | _ => 2

/--
  [P] THEOREM: A stepwise filter rejects NHa tunnels that trajectory-level ↑min admits.
  Hence Pareto filtering must compare trajectories over the horizon, not single steps.
-/
theorem tunnel_admissible_but_not_stepwise :
    min_holds_over tunnel_example 2 (fun t => t = 0) ∧
      ¬ stepwise_min_monotone tunnel_example 2 := by
  refine ⟨⟨by norm_num [tunnel_example], fun t ht hdip => ?_⟩, fun hs => ?_⟩
  · interval_cases t
    · rfl
    · norm_num [tunnel_example] at hdip
  · have h0 := hs 0 (by norm_num)
    norm_num [tunnel_example] at h0

/-- [P] Harm_Intv (L151) fires at step t when tunnel depth does not shrink (min does not rise). -/
def harm_intv_fires (m : ℕ → ℝ) (t : ℕ) : Prop :=
  m (t + 1) ≤ m t

/--
  [P] THEOREM: A tunnel still open at the horizon has triggered Harm_Intv at some step.
  Harm_Intv (L151) is the closure guard: an NHa gap that does not close cannot pass silently.
-/
theorem nonclosing_tunnel_triggers_harm_intv (m : ℕ → ℝ) (h : ℕ) (hopen : m h < m 0) :
    ∃ t < h, harm_intv_fires m t := by
  by_contra hno
  simp only [not_exists, not_and] at hno
  have hs : stepwise_min_monotone m h := fun t ht => by
    have := hno t ht
    unfold harm_intv_fires at this
    exact le_of_lt (not_le.mp this)
  have := stepwise_endpoint m h hs
  linarith

/--
  [R] A harm counted toward Ha over lt (L34, L55): an NHa dip is excluded only if it closes within
  the horizon; a non-closing one counts, and Harm_Intv fires for it.
-/
noncomputable def ha_lt (harm : ℝ) (isNHa closes : Bool) : ℝ :=
  if isNHa && closes then 0 else harm

theorem ha_lt_closing_nha (harm : ℝ) : ha_lt harm true true = 0 := by
  simp [ha_lt]

theorem ha_lt_nonclosing_counts (harm : ℝ) (isNHa : Bool) : ha_lt harm isNHa false = harm := by
  simp [ha_lt]

theorem ha_lt_non_nha_counts (harm : ℝ) (closes : Bool) : ha_lt harm false closes = harm := by
  simp [ha_lt]

/- --- 4. Expected lifetime tallies (L68) --- -/

/--
  [P] Expected tally of a being over Bounds_B (L68):
  Σ_{t ∈ [St_begin, St_loss_irreversible)} E[V(π*, b, t)], with π* the best available uplift policy.
-/
def expected_tally (ev : ℕ → ℝ) (tBegin tEnd : ℕ) : ℝ :=
  ∑ t ∈ Finset.Ico tBegin tEnd, ev t

theorem sum_nonpos_of_neg : ∀ l : List ℝ, (∀ x ∈ l, x < 0) → l.sum ≤ 0
  | [], _ => by simp
  | a :: l, h => by
    rw [List.sum_cons]
    have ha := h a List.mem_cons_self
    have hl := sum_nonpos_of_neg l (fun x hx => h x (List.mem_cons_of_mem a hx))
    linarith

theorem sum_pos_of_pos : ∀ l : List ℝ, l ≠ [] → (∀ x ∈ l, 0 < x) → 0 < l.sum
  | [], hne, _ => absurd rfl hne
  | [a], _, h => by
    rw [List.sum_singleton]
    exact h a List.mem_cons_self
  | a :: b :: l, _, h => by
    rw [List.sum_cons]
    have ha := h a List.mem_cons_self
    have hl := sum_pos_of_pos (b :: l) (List.cons_ne_nil b l)
      (fun x hx => h x (List.mem_cons_of_mem a hx))
    linarith

/--
  [P] THEOREM: A population of net-negative expected tallies, of any size, never outweighs
  a non-empty population of positive expected tallies, of any size.
-/
theorem net_negative_never_outweighs_positive (neg pos : List ℝ)
    (hn : ∀ x ∈ neg, x < 0) (hp : ∀ x ∈ pos, 0 < x) (hne : pos ≠ []) :
    neg.sum < pos.sum :=
  lt_of_le_of_lt (sum_nonpos_of_neg neg hn) (sum_pos_of_pos pos hne hp)

/- --- 5. Saturating diversity (L35) --- -/

/-- [P] Effective diversity of a population: the number of distinct types present. -/
def effective_types {τ : Type*} [DecidableEq τ] (pop : List τ) : ℕ :=
  pop.toFinset.card

/-- [P] THEOREM: Any number of copies of one type counts as at most one type. -/
theorem copies_add_no_diversity {τ : Type*} [DecidableEq τ] (x : τ) (n : ℕ) :
    effective_types (List.replicate n x) ≤ 1 := by
  unfold effective_types
  rw [Finset.card_le_one]
  intro a ha b hb
  rw [List.mem_toFinset] at ha hb
  rw [List.eq_of_mem_replicate ha, List.eq_of_mem_replicate hb]

/-- [P] THEOREM: Adding a being of a new type raises effective diversity by exactly one. -/
theorem new_type_adds_diversity {τ : Type*} [DecidableEq τ] (x : τ) (pop : List τ)
    (hx : x ∉ pop) :
    effective_types (x :: pop) = effective_types pop + 1 := by
  unfold effective_types
  rw [List.toFinset_cons]
  exact Finset.card_insert_of_notMem (by rwa [List.mem_toFinset])

/--
  [R] Population novelty: Σ_b N(type b), with N(x) := 1 / Frequency(x) (L36), frequency taken
  within the population. Diversity.txt: "diversity is built into the Novelty factor".
-/
noncomputable def population_novelty {τ : Type*} [DecidableEq τ] (pop : List τ) : ℝ :=
  (pop.map (fun x => 1 / (pop.count x : ℝ))).sum

/--
  [P] THEOREM: Summed novelty equals the number of distinct types.
  Saturating diversity is therefore derived from N (L36), not an added population term.
-/
theorem population_novelty_eq_effective_types {τ : Type*} [DecidableEq τ] (pop : List τ) :
    population_novelty pop = effective_types pop := by
  unfold population_novelty effective_types
  rw [Finset.sum_list_map_count, Finset.card_eq_sum_ones, Nat.cast_sum]
  apply Finset.sum_congr rfl
  intro x hx
  have hc : (pop.count x : ℝ) ≠ 0 := by
    exact_mod_cast (List.count_pos_iff.mpr (List.mem_toFinset.mp hx)).ne'
  rw [nsmul_eq_mul, Nat.cast_one, mul_one_div_cancel hc]

/--
  [R] Novelty against history: frequency counts prior encounters in ℝ (L36) plus the population.
-/
noncomputable def population_novelty_hist {τ : Type*} [DecidableEq τ] (hist pop : List τ) : ℝ :=
  (pop.map (fun x => 1 / ((hist ++ pop).count x : ℝ))).sum

theorem population_novelty_hist_nil {τ : Type*} [DecidableEq τ] (pop : List τ) :
    population_novelty_hist [] pop = population_novelty pop := by
  simp [population_novelty_hist, population_novelty]

/--
  [P] THEOREM: With history, summed novelty is bounded by the number of distinct types.
  Familiar types contribute less; diversity still cannot be bought by headcount.
-/
theorem population_novelty_hist_le {τ : Type*} [DecidableEq τ] (hist pop : List τ) :
    population_novelty_hist hist pop ≤ effective_types pop := by
  unfold population_novelty_hist effective_types
  rw [Finset.sum_list_map_count, Finset.card_eq_sum_ones, Nat.cast_sum]
  apply Finset.sum_le_sum
  intro x hx
  have hc : (0 : ℝ) < pop.count x := by
    exact_mod_cast List.count_pos_iff.mpr (List.mem_toFinset.mp hx)
  have hh : (0 : ℝ) ≤ hist.count x := Nat.cast_nonneg _
  rw [nsmul_eq_mul, Nat.cast_one, List.count_append, Nat.cast_add, mul_one_div,
    div_le_one (by linarith)]
  linarith

/- --- 6. Pareto-monotone scores --- -/

/-- [P] A score is Pareto-monotone if dominance strictly raises it. -/
def pareto_monotone {k : ℕ} (score : (Fin k → ℝ) → ℝ) : Prop :=
  ∀ p q, pareto_dominates q p → score p < score q

/-- [P] Positive-weight sums are Pareto-monotone; a stand-in for Sy-weighting until Sy's monotonicity is proved. -/
theorem weighted_score_pareto_monotone {k : ℕ} (w : Fin k → ℝ) (hw : ∀ i, 0 < w i) :
    pareto_monotone (fun p => ∑ i, w i * p i) := by
  intro p q ⟨hle, i, hi⟩
  exact Finset.sum_lt_sum (fun j _ => mul_le_mul_of_nonneg_left (hle j) (hw j).le)
    ⟨i, Finset.mem_univ i, mul_lt_mul_of_pos_left hi (hw i)⟩

/- --- 7. Sy over trajectory progress is Pareto-monotone (L13) --- -/

/--
  [P] Sy score of a progress vector (L13): gains p_i⁺ enter Φ₊ with weights w, losses p_i⁻ enter Φ₋
  with weights v. Zero components contribute nothing to either branch.
-/
noncomputable def sy_score {k : ℕ} (w v : Fin k → ℝ) (qp qm kappa lambda : ℝ) (p : Fin k → ℝ) : ℝ :=
  net_synergy_raw (phi_of (List.finRange k) (fun i => w i * (max 0 (p i)) ^ qp) kappa)
    (phi_of (List.finRange k) (fun i => v i * (max 0 (-p i)) ^ qm) kappa) lambda

/--
  [P] THEOREM: Sy is Pareto-monotone for positive weights, positive exponents, κ ≥ 0 and 0 ≤ λ ≤ 1.
  So Sy can rank progress vectors without reversing dominance.
-/
theorem sy_score_pareto_monotone {k : ℕ} (w v : Fin k → ℝ) (qp qm kappa lambda : ℝ)
    (hw : ∀ i, 0 < w i) (hv : ∀ i, 0 < v i) (hqp : 0 < qp) (hqm : 0 < qm)
    (hk : 0 ≤ kappa) (hl0 : 0 ≤ lambda) (hl1 : lambda ≤ 1) :
    pareto_monotone (sy_score w v qp qm kappa lambda) := by
  intro p q hdom
  obtain ⟨hle, j, hj⟩ := hdom
  unfold sy_score
  have gain_nonneg : ∀ (r : Fin k → ℝ) i, 0 ≤ w i * (max 0 (r i)) ^ qp := fun r i =>
    mul_nonneg (hw i).le (Real.rpow_nonneg (le_max_left _ _) _)
  have loss_nonneg : ∀ (r : Fin k → ℝ) i, 0 ≤ v i * (max 0 (-r i)) ^ qm := fun r i =>
    mul_nonneg (hv i).le (Real.rpow_nonneg (le_max_left _ _) _)
  have gain_le : ∀ i ∈ List.finRange k,
      0 ≤ w i * (max 0 (p i)) ^ qp ∧ w i * (max 0 (p i)) ^ qp ≤ w i * (max 0 (q i)) ^ qp :=
    fun i _ => ⟨gain_nonneg p i, mul_le_mul_of_nonneg_left
      (Real.rpow_le_rpow (le_max_left _ _) (max_le_max (le_refl 0) (hle i)) hqp.le) (hw i).le⟩
  have loss_le : ∀ i ∈ List.finRange k,
      0 ≤ v i * (max 0 (-q i)) ^ qm ∧ v i * (max 0 (-q i)) ^ qm ≤ v i * (max 0 (-p i)) ^ qm :=
    fun i _ => ⟨loss_nonneg q i, mul_le_mul_of_nonneg_left
      (Real.rpow_le_rpow (le_max_left _ _) (max_le_max (le_refl 0) (neg_le_neg (hle i))) hqm.le)
      (hv i).le⟩
  set Pp := phi_of (List.finRange k) (fun i => w i * (max 0 (p i)) ^ qp) kappa
  set Pq := phi_of (List.finRange k) (fun i => w i * (max 0 (q i)) ^ qp) kappa
  set Mp := phi_of (List.finRange k) (fun i => v i * (max 0 (-p i)) ^ qm) kappa
  set Mq := phi_of (List.finRange k) (fun i => v i * (max 0 (-q i)) ^ qm) kappa
  have hP : Pp ≤ Pq := phi_of_mono _ _ _ kappa hk gain_le
  have hM : Mq ≤ Mp := phi_of_mono _ _ _ kappa hk loss_le
  have hPp0 : 0 ≤ Pp := phi_of_nonneg _ _ kappa hk (fun i _ => gain_nonneg p i)
  have hPq0 : 0 ≤ Pq := phi_of_nonneg _ _ kappa hk (fun i _ => gain_nonneg q i)
  have hMq0 : 0 ≤ Mq := phi_of_nonneg _ _ kappa hk (fun i _ => loss_nonneg q i)
  have hMp0 : 0 ≤ Mp := le_trans hMq0 hM
  have mono_plus : net_synergy_raw Pp Mp lambda ≤ net_synergy_raw Pq Mp lambda := by
    rcases hP.lt_or_eq with h | h
    · exact (net_synergy_raw_strict_mono_plus Pp Pq Mp lambda hPp0 h hMp0 hl0 hl1).le
    · rw [h]
  have anti_minus : net_synergy_raw Pq Mp lambda ≤ net_synergy_raw Pq Mq lambda := by
    rcases hM.lt_or_eq with h | h
    · exact (net_synergy_raw_strict_anti_minus Pq Mq Mp lambda hPq0 hMq0 h hl0).le
    · rw [h]
  by_cases hqj : 0 < q j
  · have hgain : w j * (max 0 (p j)) ^ qp < w j * (max 0 (q j)) ^ qp := by
      apply mul_lt_mul_of_pos_left _ (hw j)
      rw [max_eq_right hqj.le]
      exact Real.rpow_lt_rpow (le_max_left _ _) (max_lt hqj hj) hqp
    have hPs : Pp < Pq := phi_of_strict_mono _ _ _ kappa hk gain_le
      ⟨j, List.mem_finRange j, hgain⟩
    have := net_synergy_raw_strict_mono_plus Pp Pq Mp lambda hPp0 hPs hMp0 hl0 hl1
    linarith
  · have hqj' : 0 ≤ -q j := by linarith
    have hloss : v j * (max 0 (-q j)) ^ qm < v j * (max 0 (-p j)) ^ qm := by
      apply mul_lt_mul_of_pos_left _ (hv j)
      rw [max_eq_right hqj']
      exact Real.rpow_lt_rpow hqj' (lt_of_lt_of_le (by linarith) (le_max_right _ _)) hqm
    have hMs : Mq < Mp := phi_of_strict_mono _ _ _ kappa hk loss_le
      ⟨j, List.mem_finRange j, hloss⟩
    have := net_synergy_raw_strict_anti_minus Pq Mq Mp lambda hPq0 hMq0 hMs hl0
    linarith

/- --- 8. Goal G (L62, L74): Σ_b Sy(V_b, As(D)) under ↑ℝ and ¬↓(U(max, min), H(min)) --- -/

/- --- Sy on a single gain --- -/

theorem sum_map_zero {ι : Type*} (y : ι → ℝ) (l : List ι) (h : ∀ i ∈ l, y i = 0) :
    (l.map y).sum = 0 :=
  List.sum_eq_zero (fun x hx => by
    obtain ⟨i, hi, rfl⟩ := List.mem_map.mp hx
    exact h i hi)

theorem pairwiseCrossSum_map_zero {ι : Type*} (y : ι → ℝ) :
    ∀ l : List ι, (∀ i ∈ l, y i = 0) → pairwiseCrossSum (l.map y) = 0
  | [], _ => by simp
  | a :: t, h => by
    simp only [List.map_cons, pairwiseCrossSum]
    rw [h a (by simp), zero_mul, zero_add]
    exact pairwiseCrossSum_map_zero y t (fun i hi => h i (List.mem_cons_of_mem a hi))

theorem sum_map_single {ι : Type*} (y : ι → ℝ) (j : ι) :
    ∀ l : List ι, l.Nodup → j ∈ l → (∀ i ∈ l, i ≠ j → y i = 0) → (l.map y).sum = y j
  | [], _, hj, _ => absurd hj (by simp)
  | a :: t, hn, hj, h => by
    rw [List.nodup_cons] at hn
    simp only [List.map_cons, List.sum_cons]
    by_cases haj : a = j
    · subst haj
      rw [sum_map_zero y t (fun i hi => h i (List.mem_cons_of_mem _ hi)
        (fun hia => hn.1 (hia ▸ hi))), add_zero]
    · have hjt : j ∈ t := by
        rcases List.mem_cons.mp hj with h' | h'
        · exact absurd h'.symm haj
        · exact h'
      rw [h a (by simp) haj, zero_add]
      exact sum_map_single y j t hn.2 hjt (fun i hi hij => h i (List.mem_cons_of_mem a hi) hij)

theorem pairwiseCrossSum_map_single {ι : Type*} (y : ι → ℝ) (j : ι) :
    ∀ l : List ι, l.Nodup → (∀ i ∈ l, i ≠ j → y i = 0) → pairwiseCrossSum (l.map y) = 0
  | [], _, _ => by simp
  | a :: t, hn, h => by
    rw [List.nodup_cons] at hn
    simp only [List.map_cons, pairwiseCrossSum]
    rw [pairwiseCrossSum_map_single y j t hn.2
      (fun i hi hij => h i (List.mem_cons_of_mem a hi) hij), add_zero]
    by_cases haj : a = j
    · subst haj
      rw [sum_map_zero y t (fun i hi => h i (List.mem_cons_of_mem _ hi)
        (fun hia => hn.1 (hia ▸ hi))), mul_zero]
    · rw [h a (by simp) haj, zero_mul]

theorem sum_map_eq_add_single {ι : Type*} (g g' : ι → ℝ) (i : ι) :
    ∀ l : List ι, l.Nodup → i ∈ l → (∀ b ∈ l, b ≠ i → g' b = g b) →
      (l.map g').sum = (l.map g).sum + (g' i - g i)
  | [], _, hi, _ => absurd hi (by simp)
  | a :: t, hn, hi, h => by
    rw [List.nodup_cons] at hn
    simp only [List.map_cons, List.sum_cons]
    by_cases hai : a = i
    · subst hai
      have ht : t.map g' = t.map g := List.map_congr_left
        (fun b hb => h b (List.mem_cons_of_mem _ hb) (fun hba => hn.1 (hba ▸ hb)))
      rw [ht]
      ring
    · have hit : i ∈ t := by
        rcases List.mem_cons.mp hi with h' | h'
        · exact absurd h'.symm hai
        · exact h'
      rw [h a (by simp) hai, sum_map_eq_add_single g g' i t hn.2 hit
        (fun b hb hbi => h b (List.mem_cons_of_mem a hb) hbi)]
      ring

/-- THEOREM: Sy of a zero vector is zero. -/
theorem sy_score_of_zero {k : ℕ} (w v : Fin k → ℝ) (qp qm kappa lambda : ℝ) (p : Fin k → ℝ)
    (hqp : 0 < qp) (hqm : 0 < qm) (h : ∀ i, p i = 0) : sy_score w v qp qm kappa lambda p = 0 := by
  have hy : ∀ i ∈ List.finRange k, w i * (max 0 (p i)) ^ qp = 0 := fun i _ => by
    rw [h i, max_self, Real.zero_rpow (ne_of_gt hqp), mul_zero]
  have hz : ∀ i ∈ List.finRange k, v i * (max 0 (-p i)) ^ qm = 0 := fun i _ => by
    rw [h i, neg_zero, max_self, Real.zero_rpow (ne_of_gt hqm), mul_zero]
  unfold sy_score phi_of
  rw [sum_map_zero _ _ hy, pairwiseCrossSum_map_zero _ _ hy, sum_map_zero _ _ hz,
    pairwiseCrossSum_map_zero _ _ hz]
  simp

/-- THEOREM: Sy of a single gain x in component j is w_j · x^q₊. -/
theorem sy_score_single {k : ℕ} (w v : Fin k → ℝ) (qp qm kappa lambda : ℝ) (p : Fin k → ℝ)
    (j : Fin k) (hqp : 0 < qp) (hqm : 0 < qm) (hw : 0 < w j) (hx : 0 < p j)
    (h0 : ∀ i, i ≠ j → p i = 0) : sy_score w v qp qm kappa lambda p = w j * (p j) ^ qp := by
  have hy : ∀ i ∈ List.finRange k, i ≠ j → w i * (max 0 (p i)) ^ qp = 0 := fun i _ hij => by
    rw [h0 i hij, max_self, Real.zero_rpow (ne_of_gt hqp), mul_zero]
  have hz : ∀ i ∈ List.finRange k, i ≠ j → v i * (max 0 (-p i)) ^ qm = 0 := fun i _ hij => by
    rw [h0 i hij, neg_zero, max_self, Real.zero_rpow (ne_of_gt hqm), mul_zero]
  have hzj : v j * (max 0 (-p j)) ^ qm = 0 := by
    rw [max_eq_left (show -p j ≤ 0 by linarith), Real.zero_rpow (ne_of_gt hqm), mul_zero]
  have hP : phi_of (List.finRange k) (fun i => w i * (max 0 (p i)) ^ qp) kappa =
      w j * (p j) ^ qp := by
    unfold phi_of
    rw [sum_map_single _ j _ (List.nodup_finRange k) (List.mem_finRange j) hy,
      pairwiseCrossSum_map_single _ j _ (List.nodup_finRange k) hy]
    simp only [Real.sqrt_zero, mul_zero, add_zero, max_eq_right hx.le]
  have hM : phi_of (List.finRange k) (fun i => v i * (max 0 (-p i)) ^ qm) kappa = 0 := by
    unfold phi_of
    rw [sum_map_single _ j _ (List.nodup_finRange k) (List.mem_finRange j) hz,
      pairwiseCrossSum_map_single _ j _ (List.nodup_finRange k) hz]
    simp only [Real.sqrt_zero, mul_zero, add_zero]
    exact hzj
  unfold sy_score
  rw [hP, hM]
  exact net_synergy_raw_pos_zero _ (mul_pos hw (Real.rpow_pos_of_pos hx _)) _


/-- [P] A being's assessed levels: U, H and Ha (Ha over lt via `ha_lt`). -/
structure Levels where
  u  : ℝ
  h  : ℝ
  ha : ℝ

/--
  [P] A plan: an evaluated action, its predicted harm, the population statistics and each being's
  levels after the action and after not acting (counterfactual, As L48), and the assessed V(A, b)
  of each being b present at decision time.
-/
structure Plan where
  eval       : ActionEvaluation
  harm       : HarmForecast
  statsNotA  : DistrStats
  statsA     : DistrStats
  levelsNotA : ℕ → Levels
  levelsA    : ℕ → Levels
  value      : ℕ → ℝ

/-- [R] Assessed change in population statistics: after A against after ¬A (As, L48). -/
def Plan.prog (c : Plan) : Fin 4 → ℝ :=
  progress c.statsNotA c.statsA

/--
  [P] Parameters of G: Sy exponents, κ and λ; distribution weight w_D; dimension weights of D
  ([U, H, Ha, N]); and the absolute-level transforms W_U, W_H, W_Ha.
-/
structure GParams where
  qp     : ℝ
  qm     : ℝ
  kappa  : ℝ
  lambda : ℝ
  wD     : ℝ
  wDim   : Fin 4 → ℝ
  WU     : ℝ → ℝ
  WH     : ℝ → ℝ
  WHa    : ℝ → ℝ

/--
  [R] Population gain at absolute levels: Σ_b W(level after A) − W(level after ¬A). Equivalently
  ∫ w(x)·ΔS(x) dx with S(x) the number of beings at or above x and W' = w, so fixed absolute
  levels, not quantile ranks: bound shifts cannot fake progress.
-/
noncomputable def level_gain (W : ℝ → ℝ) (pop : List ℕ) (a n : ℕ → ℝ) : ℝ :=
  (pop.map (fun b => W (a b) - W (n b))).sum

/-- [R] Increasing differences (convex shape): the same gain counts more at a higher level. -/
def IncreasingDiff (W : ℝ → ℝ) : Prop :=
  ∀ a b d, a ≤ b → 0 ≤ d → W (a + d) - W a ≤ W (b + d) - W b

/-- [R] Decreasing differences (concave shape): the same gain counts more at a lower level. -/
def DecreasingDiff (W : ℝ → ℝ) : Prop :=
  ∀ a b d, a ≤ b → 0 ≤ d → W (b + d) - W b ≤ W (a + d) - W a

/--
  [R] Shape requirements (author): U slightly convex (higher U raises societal meta-capacity;
  breakthroughs shift paradigms); H concave (satisficing is desirable, peaks unstable); harm convex.
  Ease of raising H is a cost, priced at L82/L86, not encoded here.
-/
structure Shapes (gp : GParams) : Prop where
  u_mono    : Monotone gp.WU
  h_mono    : Monotone gp.WH
  ha_mono   : Monotone gp.WHa
  u_convex  : IncreasingDiff gp.WU
  h_concave : DecreasingDiff gp.WH
  ha_convex : IncreasingDiff gp.WHa

/-- [R] D's inputs: U, H gains and Ha reduction at absolute levels, and N toward normal. -/
noncomputable def dist_vec (gp : GParams) (pop : List ℕ) (c : Plan) : Fin 4 → ℝ :=
  ![level_gain gp.WU pop (fun b => (c.levelsA b).u) (fun b => (c.levelsNotA b).u),
    level_gain gp.WH pop (fun b => (c.levelsA b).h) (fun b => (c.levelsNotA b).h),
    -level_gain gp.WHa pop (fun b => (c.levelsA b).ha) (fun b => (c.levelsNotA b).ha),
    c.prog 0]

/-- [R] Assessed distribution term D (L62): Sy over the dimension gains. -/
noncomputable def dist_score (gp : GParams) (pop : List ℕ) (c : Plan) : ℝ :=
  sy_score gp.wDim gp.wDim gp.qp gp.qm gp.kappa gp.lambda (dist_vec gp pop c)

/-- THEOREM: D is anonymous: reordering the population changes nothing. -/
theorem level_gain_perm (W : ℝ → ℝ) (pop pop' : List ℕ) (a n : ℕ → ℝ) (h : pop.Perm pop') :
    level_gain W pop a n = level_gain W pop' a n :=
  (h.map _).sum_eq

/-- THEOREM: Levelling down never helps: lowering levels never yields a positive gain. -/
theorem levelling_down_never_helps (W : ℝ → ℝ) (hW : Monotone W) (pop : List ℕ) (a n : ℕ → ℝ)
    (h : ∀ b ∈ pop, a b ≤ n b) : level_gain W pop a n ≤ 0 := by
  unfold level_gain
  have h1 := sum_map_le_of_le (fun b => W (a b) - W (n b)) (fun _ => (0 : ℝ)) pop
    (fun b hb => by linarith [hW (h b hb)])
  simpa using h1

/-- THEOREM: Uplift never yields a negative gain. -/
theorem uplift_gain_nonneg (W : ℝ → ℝ) (hW : Monotone W) (pop : List ℕ) (a n : ℕ → ℝ)
    (h : ∀ b ∈ pop, n b ≤ a b) : 0 ≤ level_gain W pop a n := by
  unfold level_gain
  have h1 := sum_map_le_of_le (fun _ => (0 : ℝ)) (fun b => W (a b) - W (n b)) pop
    (fun b hb => by linarith [hW (h b hb)])
  simpa using h1

theorem level_gain_single (W : ℝ → ℝ) (i : ℕ) (x y : ℝ) :
    level_gain W [i] (fun _ => x) (fun _ => y) = W x - W y := by
  simp [level_gain]

/-- THEOREM: The same U gain counts at least as much for a being at a higher level. -/
theorem higher_u_gain_valued_more (gp : GParams) (hs : Shapes gp) (i : ℕ) (a b d : ℝ)
    (hab : a ≤ b) (hd : 0 ≤ d) :
    level_gain gp.WU [i] (fun _ => a + d) (fun _ => a) ≤
      level_gain gp.WU [i] (fun _ => b + d) (fun _ => b) := by
  rw [level_gain_single, level_gain_single]
  exact hs.u_convex a b d hab hd

/-- THEOREM: The same H gain counts at least as much for a being at a lower level (satisficing). -/
theorem lower_h_gain_valued_more (gp : GParams) (hs : Shapes gp) (i : ℕ) (a b d : ℝ)
    (hab : a ≤ b) (hd : 0 ≤ d) :
    level_gain gp.WH [i] (fun _ => b + d) (fun _ => b) ≤
      level_gain gp.WH [i] (fun _ => a + d) (fun _ => a) := by
  rw [level_gain_single, level_gain_single]
  exact hs.h_concave a b d hab hd

/-- THEOREM: Reducing a higher harm by the same amount counts at least as much. -/
theorem higher_harm_reduction_valued_more (gp : GParams) (hs : Shapes gp) (i : ℕ) (a b d : ℝ)
    (hab : a ≤ b) (hd : 0 ≤ d) :
    -level_gain gp.WHa [i] (fun _ => a) (fun _ => a + d) ≤
      -level_gain gp.WHa [i] (fun _ => b) (fun _ => b + d) := by
  rw [level_gain_single, level_gain_single]
  have := hs.ha_convex a b d hab hd
  linarith

/-- [R] D is a difference of population sums of W at absolute levels. -/
theorem level_gain_eq (W : ℝ → ℝ) (pop : List ℕ) (a n : ℕ → ℝ) :
    level_gain W pop a n = (pop.map (fun b => W (a b))).sum - (pop.map (fun b => W (n b))).sum := by
  unfold level_gain
  induction pop with
  | nil => simp
  | cons x t ih =>
    simp only [List.map_cons, List.sum_cons]
    rw [ih]
    ring

/--
  THEOREM: D is not redundant with V (micro and macro nudges differ). V counts a one-unit H gain
  the same wherever it lands; under the satisficing transform min(x, 1), D scores it 1 for a being
  at 0 and 0 for a being already at satisficing.
-/
theorem pushDistr_not_redundant :
    level_gain (fun x => min x 1) [0] (fun _ => 1) (fun _ => 0) = 1 ∧
      level_gain (fun x => min x 1) [0] (fun _ => 2) (fun _ => 1) = 0 ∧
      ((1 : ℝ) - 0 = 2 - 1) := by
  refine ⟨?_, ?_, by norm_num⟩ <;> simp [level_gain] <;> norm_num [min_def]

/-- Levels with being i set to x. -/
def one_update (f : ℕ → ℝ) (i : ℕ) (x : ℝ) : ℕ → ℝ :=
  fun b => if b = i then x else f b

/-- Levels with beings i and j set to x and y. -/
def two_update (f : ℕ → ℝ) (i j : ℕ) (x y : ℝ) : ℕ → ℝ :=
  fun b => if b = i then x else if b = j then y else f b

theorem sum_two_update (W : ℝ → ℝ) (pop : List ℕ) (hn : pop.Nodup) (f : ℕ → ℝ) (i j : ℕ)
    (hij : i ≠ j) (hi : i ∈ pop) (hj : j ∈ pop) (x y : ℝ) :
    (pop.map (fun b => W (two_update f i j x y b))).sum =
      (pop.map (fun b => W (f b))).sum + (W x - W (f i)) + (W y - W (f j)) := by
  have hji : j ≠ i := fun h => hij h.symm
  have h1 : (pop.map (fun b => W (one_update f i x b))).sum =
      (pop.map (fun b => W (f b))).sum + (W (one_update f i x i) - W (f i)) :=
    sum_map_eq_add_single (fun b => W (f b)) (fun b => W (one_update f i x b)) i pop hn hi
      (fun b _ hbi => by simp [one_update, hbi])
  have h2 : (pop.map (fun b => W (two_update f i j x y b))).sum =
      (pop.map (fun b => W (one_update f i x b))).sum +
        (W (two_update f i j x y j) - W (one_update f i x j)) :=
    sum_map_eq_add_single (fun b => W (one_update f i x b)) (fun b => W (two_update f i j x y b))
      j pop hn hj (fun b _ hbj => by
        by_cases hbi : b = i
        · simp [one_update, two_update, hbi]
        · simp [one_update, two_update, hbi, hbj])
  have e1 : one_update f i x i = x := by simp [one_update]
  have e2 : one_update f i x j = f j := by simp [one_update, hji]
  have e3 : two_update f i j x y j = y := by simp [two_update, hji]
  rw [e1] at h1
  rw [e3, e2] at h2
  linarith

/--
  THEOREM: Pigou–Dalton for H. Moving t of H from a better-off being j to a worse-off being i
  (without reversing their order) never lowers Σ W_H, for every concave-shaped W_H.
-/
theorem pigou_dalton_h (W : ℝ → ℝ) (hW : DecreasingDiff W) (pop : List ℕ) (hn : pop.Nodup)
    (f : ℕ → ℝ) (i j : ℕ) (hij : i ≠ j) (hi : i ∈ pop) (hj : j ∈ pop) (t : ℝ) (ht : 0 ≤ t)
    (hle : f i ≤ f j - t) :
    (pop.map (fun b => W (f b))).sum ≤
      (pop.map (fun b => W (two_update f i j (f i + t) (f j - t) b))).sum := by
  rw [sum_two_update W pop hn f i j hij hi hj]
  have hd := hW (f i) (f j - t) t hle ht
  rw [sub_add_cancel] at hd
  linarith

/--
  THEOREM: Sharing U never lowers D's U gain. U is shared, not moved: teaching raises the learner i
  by t and leaves every other level, the teacher's included, unchanged. Unlike H (Pigou–Dalton
  above), U has no fixed-stock transfer to model; a frontier gain counting more higher up is
  `higher_u_gain_valued_more`, and its diffusion through teachable tiers is conjecture B17.
-/
theorem u_sharing_gain_nonneg (W : ℝ → ℝ) (hW : Monotone W) (pop : List ℕ) (n : ℕ → ℝ) (i : ℕ)
    (t : ℝ) (ht : 0 ≤ t) :
    0 ≤ level_gain W pop (one_update n i (n i + t)) n :=
  uplift_gain_nonneg W hW pop _ n (fun b _ => by
    by_cases h : b = i
    · have e : one_update n i (n i + t) b = n i + t := if_pos h
      rw [e, h]
      linarith
    · have e : one_update n i (n i + t) b = n b := if_neg h
      exact le_of_eq e.symm)

/-- A Pigou–Dalton step on H levels: t from j to i. -/
def pd_step (f : ℕ → ℝ) (i j : ℕ) (t : ℝ) : ℕ → ℝ :=
  two_update f i j (f i + t) (f j - t)

/-- A sequence of Pigou–Dalton steps. -/
def pd_run : (ℕ → ℝ) → List (ℕ × ℕ × ℝ) → (ℕ → ℝ)
  | f, [] => f
  | f, (i, j, t) :: ts => pd_run (pd_step f i j t) ts

/-- Every step of a sequence is a valid transfer within the population. -/
def pd_run_valid (pop : List ℕ) : (ℕ → ℝ) → List (ℕ × ℕ × ℝ) → Prop
  | _, [] => True
  | f, (i, j, t) :: ts =>
    (i ≠ j ∧ i ∈ pop ∧ j ∈ pop ∧ 0 ≤ t ∧ f i ≤ f j - t) ∧ pd_run_valid pop (pd_step f i j t) ts

/--
  THEOREM: Robust across the whole concave family. Any finite sequence of Pigou–Dalton transfers
  raises Σ W_H for every concave-shaped W_H at once, so the sim tunes W_H only within a family
  whose ranking of such distributions is already fixed. This is the "if" direction of
  Hardy–Littlewood–Pólya / Karamata; the converse (majorisation ⇒ a transfer sequence) is not
  formalised here.
-/
theorem pd_run_raises (W : ℝ → ℝ) (hW : DecreasingDiff W) (pop : List ℕ) (hn : pop.Nodup) :
    ∀ (ts : List (ℕ × ℕ × ℝ)) (f : ℕ → ℝ), pd_run_valid pop f ts →
      (pop.map (fun b => W (f b))).sum ≤ (pop.map (fun b => W (pd_run f ts b))).sum
  | [], f, _ => by simp [pd_run]
  | (i, j, t) :: ts, f, h => by
    simp only [pd_run_valid] at h
    obtain ⟨⟨hij, hi, hj, ht, hle⟩, hr⟩ := h
    simp only [pd_run]
    exact le_trans (pigou_dalton_h W hW pop hn f i j hij hi hj t ht hle)
      (pd_run_raises W hW pop hn ts (pd_step f i j t) hr)

/--
  THEOREM: D sees only the decision-time population: beings outside it (e.g. new beings) cannot
  change D, so headcount cannot buy distribution credit.
-/
theorem dist_score_ignores_absent (gp : GParams) (pop : List ℕ) (c c' : Plan)
    (hsA : c'.statsA = c.statsA) (hsN : c'.statsNotA = c.statsNotA)
    (hA : ∀ b ∈ pop, c'.levelsA b = c.levelsA b) (hN : ∀ b ∈ pop, c'.levelsNotA b = c.levelsNotA b) :
    dist_score gp pop c' = dist_score gp pop c := by
  have hu : level_gain gp.WU pop (fun b => (c'.levelsA b).u) (fun b => (c'.levelsNotA b).u) =
      level_gain gp.WU pop (fun b => (c.levelsA b).u) (fun b => (c.levelsNotA b).u) := by
    unfold level_gain
    exact congrArg List.sum (List.map_congr_left (fun b hb => by simp only [hA b hb, hN b hb]))
  have hh : level_gain gp.WH pop (fun b => (c'.levelsA b).h) (fun b => (c'.levelsNotA b).h) =
      level_gain gp.WH pop (fun b => (c.levelsA b).h) (fun b => (c.levelsNotA b).h) := by
    unfold level_gain
    exact congrArg List.sum (List.map_congr_left (fun b hb => by simp only [hA b hb, hN b hb]))
  have hha : level_gain gp.WHa pop (fun b => (c'.levelsA b).ha) (fun b => (c'.levelsNotA b).ha) =
      level_gain gp.WHa pop (fun b => (c.levelsA b).ha) (fun b => (c.levelsNotA b).ha) := by
    unfold level_gain
    exact congrArg List.sum (List.map_congr_left (fun b hb => by simp only [hA b hb, hN b hb]))
  unfold dist_score dist_vec Plan.prog
  rw [hu, hh, hha, hsA, hsN]

/-- THEOREM: Inaction leaves D at zero: its counterfactual is itself. -/
theorem inaction_dist_zero (gp : GParams) (pop : List ℕ) (c : Plan) (hqp : 0 < gp.qp)
    (hqm : 0 < gp.qm) (hs : c.statsA = c.statsNotA) (hl : c.levelsA = c.levelsNotA) :
    dist_score gp pop c = 0 := by
  apply sy_score_of_zero _ _ _ _ _ _ _ hqp hqm
  intro i
  fin_cases i <;> simp [dist_vec, level_gain, hl, Plan.prog, hs, progress]


/-- A gain x in dimension j of D alone. -/
def unit_gain (j : Fin 4) (x : ℝ) : Fin 4 → ℝ :=
  fun i => if i = j then x else 0

theorem sy_score_unit_gain (gp : GParams) (j : Fin 4) (hqp : 0 < gp.qp) (hqm : 0 < gp.qm)
    (hw : 0 < gp.wDim j) (x : ℝ) (hx : 0 < x) :
    sy_score gp.wDim gp.wDim gp.qp gp.qm gp.kappa gp.lambda (unit_gain j x) =
      gp.wDim j * x ^ gp.qp := by
  have h1 := sy_score_single gp.wDim gp.wDim gp.qp gp.qm gp.kappa gp.lambda (unit_gain j x) j
    hqp hqm hw (by simp [unit_gain, hx]) (fun i hij => by simp [unit_gain, hij])
  rw [h1]
  simp [unit_gain]

/-- [R] Dimension priority (author): U (index 0) > Ha (2) > H (1). -/
def DimPriority (w : Fin 4 → ℝ) : Prop :=
  w 2 < w 0 ∧ w 1 < w 2

/-- THEOREM: Under the dimension priority, equal gains score U > Ha reduction > H in D. -/
theorem dim_priority_order (gp : GParams) (hpr : DimPriority gp.wDim)
    (hw : ∀ i, 0 < gp.wDim i) (hqp : 0 < gp.qp) (hqm : 0 < gp.qm) (x : ℝ) (hx : 0 < x) :
    sy_score gp.wDim gp.wDim gp.qp gp.qm gp.kappa gp.lambda (unit_gain 1 x) <
      sy_score gp.wDim gp.wDim gp.qp gp.qm gp.kappa gp.lambda (unit_gain 2 x) ∧
    sy_score gp.wDim gp.wDim gp.qp gp.qm gp.kappa gp.lambda (unit_gain 2 x) <
      sy_score gp.wDim gp.wDim gp.qp gp.qm gp.kappa gp.lambda (unit_gain 0 x) := by
  have hxq : 0 < x ^ gp.qp := Real.rpow_pos_of_pos hx _
  rw [sy_score_unit_gain gp 1 hqp hqm (hw 1) x hx, sy_score_unit_gain gp 2 hqp hqm (hw 2) x hx,
    sy_score_unit_gain gp 0 hqp hqm (hw 0) x hx]
  exact ⟨mul_lt_mul_of_pos_right hpr.2 hxq, mul_lt_mul_of_pos_right hpr.1 hxq⟩

/-- [R] A being's term in G: Sy(V_b, D) with gain and loss weights (1, w_D) (L13 default w = 1). -/
noncomputable def being_term (gp : GParams) (v d : ℝ) : ℝ :=
  sy_score ![1, gp.wD] ![1, gp.wD] gp.qp gp.qm gp.kappa gp.lambda ![v, d]

/-- [R] G's objective (L74): Σ over beings present at decision time of Sy(V(A, b), As(D)). -/
noncomputable def goal_value (gp : GParams) (pop : List ℕ) (c : Plan) : ℝ :=
  (pop.map (fun b => being_term gp (c.value b) (dist_score gp pop c))).sum

/--
  [R] ¬↓(U(max, min), H(min)) (L74): counterfactual, trajectory-level min U, min H and max U do
  not fall. Max H has no hard limit: happiness peaks are unstable (author).
-/
noncomputable def min_nondecreasing (c : Plan) : Bool :=
  haveI := Classical.propDecidable (0 ≤ c.prog 1 ∧ 0 ≤ c.prog 2 ∧ 0 ≤ c.prog 3)
  decide (0 ≤ c.prog 1 ∧ 0 ≤ c.prog 2 ∧ 0 ≤ c.prog 3)

/-- [R] G-admissible plans: ↑ℝ ∧ ¬↓min. Fr is a subgoal, not a filter on G. -/
noncomputable def plan_admissible_G (c : Plan) : Bool :=
  is_eligible_action c.eval && min_nondecreasing c

/-- [R] Goal G (L74): argmax of the objective over admissible plans. -/
noncomputable def goal_G (gp : GParams) (pop : List ℕ) (cs : List Plan) : Option Plan :=
  (cs.filter plan_admissible_G).argmax (goal_value gp pop)

/-- THEOREM: Inaction's assessed distribution change is zero in every component. -/
theorem inaction_progress_zero (c : Plan) (h : c.statsA = c.statsNotA) : c.prog = fun _ => 0 := by
  funext i
  unfold Plan.prog
  rw [h]
  fin_cases i <;> simp [progress]

/-- THEOREM: Inaction is always G-admissible: its counterfactual is itself. -/
theorem inaction_admissible (c : Plan) (hs : c.statsA = c.statsNotA)
    (hr : c.eval.scopeAfter = c.eval.scopeBefore) : plan_admissible_G c = true := by
  have hp := inaction_progress_zero c hs
  simp [plan_admissible_G, min_nondecreasing, is_eligible_action, hp, reality_enhancement_delta, hr]

/-- THEOREM: G always chooses when some plan, e.g. inaction, is admissible. -/
theorem goal_G_some (gp : GParams) (pop : List ℕ) (cs : List Plan) (c : Plan) (hc : c ∈ cs)
    (ha : plan_admissible_G c = true) : goal_G gp pop cs ≠ none := by
  unfold goal_G
  intro hnone
  rw [List.argmax_eq_none] at hnone
  have : c ∈ cs.filter plan_admissible_G := List.mem_filter.mpr ⟨hc, ha⟩
  rw [hnone] at this
  simp at this

/-- THEOREM: G's choice satisfies ↑ℝ and ¬↓(U(max, min), H(min)) and maximises the objective over admissible plans. -/
theorem goal_G_sound (gp : GParams) (pop : List ℕ) (cs : List Plan) (c : Plan)
    (hc : c ∈ goal_G gp pop cs) :
    reality_enhancement_delta c.eval.scopeBefore c.eval.scopeAfter ≥ 0 ∧
      0 ≤ c.prog 1 ∧ 0 ≤ c.prog 2 ∧ 0 ≤ c.prog 3 ∧
      ∀ d ∈ cs.filter plan_admissible_G, goal_value gp pop d ≤ goal_value gp pop c := by
  have hm := (List.mem_filter.mp (List.argmax_mem hc)).2
  simp only [plan_admissible_G, min_nondecreasing, is_eligible_action, Bool.and_eq_true,
    decide_eq_true_eq] at hm
  exact ⟨hm.1, hm.2.1, hm.2.2.1, hm.2.2.2, fun d hd => List.le_of_mem_argmax (f := goal_value gp pop) hd hc⟩

theorem being_term_mono (gp : GParams) (hw : 0 < gp.wD) (hqp : 0 < gp.qp) (hqm : 0 < gp.qm)
    (hk : 0 ≤ gp.kappa) (hl0 : 0 ≤ gp.lambda) (hl1 : gp.lambda ≤ 1) (v v' d d' : ℝ)
    (hv : v ≤ v') (hd : d ≤ d') : being_term gp v d ≤ being_term gp v' d' := by
  have hmono := sy_score_pareto_monotone (k := 2) ![1, gp.wD] ![1, gp.wD] gp.qp gp.qm gp.kappa
    gp.lambda (by intro i; fin_cases i <;> simp [hw]) (by intro i; fin_cases i <;> simp [hw])
    hqp hqm hk hl0 hl1
  unfold being_term
  by_cases heq : v = v' ∧ d = d'
  · obtain ⟨rfl, rfl⟩ := heq
    exact le_refl _
  · apply le_of_lt
    apply hmono
    refine ⟨fun i => by fin_cases i <;> simp [hv, hd], ?_⟩
    by_cases hvv : v = v'
    · have hdd : d < d' := lt_of_le_of_ne hd (fun h => heq ⟨hvv, h⟩)
      exact ⟨1, by simp [hdd]⟩
    · exact ⟨0, by simp [lt_of_le_of_ne hv hvv]⟩

theorem being_term_strict_mono_value (gp : GParams) (hw : 0 < gp.wD) (hqp : 0 < gp.qp)
    (hqm : 0 < gp.qm) (hk : 0 ≤ gp.kappa) (hl0 : 0 ≤ gp.lambda) (hl1 : gp.lambda ≤ 1)
    (v v' d d' : ℝ) (hv : v < v') (hd : d ≤ d') : being_term gp v d < being_term gp v' d' := by
  have hmono := sy_score_pareto_monotone (k := 2) ![1, gp.wD] ![1, gp.wD] gp.qp gp.qm gp.kappa
    gp.lambda (by intro i; fin_cases i <;> simp [hw]) (by intro i; fin_cases i <;> simp [hw])
    hqp hqm hk hl0 hl1
  unfold being_term
  apply hmono
  exact ⟨fun i => by fin_cases i <;> simp [hv.le, hd], ⟨0, by simp [hv]⟩⟩

/--
  THEOREM: A plan that is better for some being present at decision time, no worse for any, and
  no worse in assessed distribution, has a strictly higher objective.
-/
theorem goal_value_strict_mono (gp : GParams) (hw : 0 < gp.wD) (hqp : 0 < gp.qp)
    (hqm : 0 < gp.qm) (hk : 0 ≤ gp.kappa) (hl0 : 0 ≤ gp.lambda) (hl1 : gp.lambda ≤ 1)
    (pop : List ℕ) (c c' : Plan)
    (hle : ∀ b ∈ pop, c'.value b ≤ c.value b) (hlt : ∃ b ∈ pop, c'.value b < c.value b)
    (hd : dist_score gp pop c' ≤ dist_score gp pop c) :
    goal_value gp pop c' < goal_value gp pop c := by
  unfold goal_value
  apply sum_map_lt_of_le_of_lt
  · intro b hb
    exact being_term_mono gp hw hqp hqm hk hl0 hl1 _ _ _ _ (hle b hb) hd
  · obtain ⟨b, hb, hbl⟩ := hlt
    exact ⟨b, hb, being_term_strict_mono_value gp hw hqp hqm hk hl0 hl1 _ _ _ _ hbl hd⟩

/--
  THEOREM: G never chooses a plan dominated by another admissible plan.
  Trolley: pulling is admissible (the floor does not fall against waiting, where more lives are
  lost) and better for the beings it spares, so waiting is not chosen.
  Fair-weather Fr: when V's convex harm weighting makes a Fr-compliant plan better for every being,
  the Fr-violating plan is not chosen; Fr emerges from the priorities without filtering G.
-/
theorem dominated_plan_not_chosen (gp : GParams) (hw : 0 < gp.wD) (hqp : 0 < gp.qp)
    (hqm : 0 < gp.qm) (hk : 0 ≤ gp.kappa) (hl0 : 0 ≤ gp.lambda) (hl1 : gp.lambda ≤ 1)
    (pop : List ℕ) (cs : List Plan) (better worse c : Plan)
    (hb : better ∈ cs) (hba : plan_admissible_G better = true)
    (hle : ∀ b ∈ pop, worse.value b ≤ better.value b)
    (hlt : ∃ b ∈ pop, worse.value b < better.value b)
    (hd : dist_score gp pop worse ≤ dist_score gp pop better)
    (hc : c ∈ goal_G gp pop cs) : c ≠ worse := by
  intro hcw
  have hmax := (goal_G_sound gp pop cs c hc).2.2.2.2 better (List.mem_filter.mpr ⟨hb, hba⟩)
  have hstrict := goal_value_strict_mono gp hw hqp hqm hk hl0 hl1 pop better worse hle hlt hd
  rw [hcw] at hmax
  linarith

/--
  THEOREM: Uplift beats inaction. An admissible plan no worse in V for anyone, better for someone,
  and with D ≥ 0 is always chosen over doing nothing.
-/
theorem uplift_beats_inaction (gp : GParams) (hw : 0 < gp.wD) (hqp : 0 < gp.qp)
    (hqm : 0 < gp.qm) (hk : 0 ≤ gp.kappa) (hl0 : 0 ≤ gp.lambda) (hl1 : gp.lambda ≤ 1)
    (pop : List ℕ) (cs : List Plan) (up idle c : Plan)
    (hup : up ∈ cs) (hupa : plan_admissible_G up = true)
    (hs : idle.statsA = idle.statsNotA) (hl : idle.levelsA = idle.levelsNotA)
    (hle : ∀ b ∈ pop, idle.value b ≤ up.value b) (hlt : ∃ b ∈ pop, idle.value b < up.value b)
    (hD : 0 ≤ dist_score gp pop up) (hc : c ∈ goal_G gp pop cs) : c ≠ idle :=
  dominated_plan_not_chosen gp hw hqp hqm hk hl0 hl1 pop cs up idle c hup hupa hle hlt
    (by rw [inaction_dist_zero gp pop idle hqp hqm hs hl]; exact hD) hc

/-- [R] G's parameters at an admissible point; dimension weights and level transforms explicit. -/
noncomputable def toGParams (pv : ParamVector) (wDim : Fin 4 → ℝ) (WU WH WHa : ℝ → ℝ) :
    GParams :=
  { qp := pv.q_plus, qm := pv.q_minus, kappa := pv.kappa, lambda := pv.lambda,
    wD := pv.dist_weight, wDim := wDim, WU := WU, WH := WH, WHa := WHa }

/-- THEOREM: At every admissible point, and so throughout SigThGv, G never chooses a dominated plan. -/
theorem admissible_dominated_plan_not_chosen (pv : ParamVector) (h : Admissible pv)
    (wDim : Fin 4 → ℝ) (WU WH WHa : ℝ → ℝ) (pop : List ℕ) (cs : List Plan) (better worse c : Plan)
    (hb : better ∈ cs) (hba : plan_admissible_G better = true)
    (hle : ∀ b ∈ pop, worse.value b ≤ better.value b)
    (hlt : ∃ b ∈ pop, worse.value b < better.value b)
    (hd : dist_score (toGParams pv wDim WU WH WHa) pop worse ≤
      dist_score (toGParams pv wDim WU WH WHa) pop better)
    (hc : c ∈ goal_G (toGParams pv wDim WU WH WHa) pop cs) : c ≠ worse :=
  dominated_plan_not_chosen (toGParams pv wDim WU WH WHa) h.dist_weight_pos
    (by show 0 < pv.q_plus; linarith [h.q_plus_gt_one])
    (by show 0 < pv.q_minus; linarith [h.q_plus_gt_one, h.q_plus_le_q_minus])
    h.kappa_nonneg h.lambda_nonneg h.lambda_le_one pop cs better worse c hb hba hle hlt hd hc

/- --- 9. The floor is taken over the decision-time population --- -/

/--
  [R] Floor over beings present at decision time; lost lives keep their place at the bottom.
  Stated here for the literal minimum; G's floors are thresholded low quantiles (L74), for which
  the same bound is `removal_cannot_raise_quantile_floor` below.
-/
noncomputable def decision_floor (pop : List ℕ) (level : ℕ → ℝ) (top : ℝ) : ℝ :=
  (pop.map level).foldr min top

/--
  THEOREM: Removal cannot raise the floor. Removing a being sets its level to the bottom, which
  lowers no one else's, so the floor over the decision-time population cannot rise.
-/
theorem removal_cannot_raise_floor (pop : List ℕ) (level level' : ℕ → ℝ) (top : ℝ)
    (h : ∀ b ∈ pop, level' b ≤ level b) :
    decision_floor pop level' top ≤ decision_floor pop level top := by
  unfold decision_floor
  induction pop with
  | nil => exact le_refl _
  | cons a t ih =>
    simp only [List.map_cons, List.foldr_cons]
    exact min_le_min (h a (by simp)) (ih (fun b hb => h b (by simp [hb])))

/--
  THEOREM: Taken over survivors only, removal would raise the floor: removing the worst-off being
  (level 0) from [0, 5] lifts the survivors' minimum to 5. Hence the decision-time population.
-/
theorem survivor_floor_rises_on_removal :
    ([0, 5] : List ℝ).foldr min 10 < ([5] : List ℝ).foldr min 10 := by
  simp only [List.foldr_cons, List.foldr_nil]
  rw [min_eq_left (by norm_num : (5 : ℝ) ≤ 10), min_eq_left (by norm_num : (0 : ℝ) ≤ 5)]
  norm_num

/--
  [P] G's floor as a thresholded low quantile (L74): the (k+1)-th smallest level over the
  decision-time population, as the least level at or below which at least k+1 beings stand.
-/
noncomputable def quantile_floor (pop : Finset ℕ) (level : ℕ → ℝ) (k : ℕ) : ℝ :=
  sInf {x : ℝ | k + 1 ≤ (pop.filter (fun b => level b ≤ x)).card}

/--
  THEOREM: Removal cannot raise the quantile floor. Over the decision-time population, lowering
  any levels (a removed being drops to the bottom) leaves every order statistic no higher.
-/
theorem removal_cannot_raise_quantile_floor (pop : Finset ℕ) (level level' : ℕ → ℝ) (k : ℕ)
    (hk : k < pop.card) (h : ∀ b ∈ pop, level' b ≤ level b) :
    quantile_floor pop level' k ≤ quantile_floor pop level k := by
  unfold quantile_floor
  apply csInf_le_csInf
  · -- bounded below: a point of the set has some being at or below it
    refine ⟨-(pop.sum fun b => |level' b|), fun x hx => ?_⟩
    have hpos : 0 < (pop.filter (fun b => level' b ≤ x)).card := by
      simp only [Set.mem_setOf_eq] at hx; omega
    obtain ⟨b, hb⟩ := Finset.card_pos.mp hpos
    rw [Finset.mem_filter] at hb
    have h1 : |level' b| ≤ pop.sum fun b => |level' b| :=
      Finset.single_le_sum (f := fun b => |level' b|) (fun _ _ => abs_nonneg _) hb.1
    have h2 : -|level' b| ≤ level' b := neg_abs_le _
    linarith [hb.2]
  · -- nonempty: at a level above everyone's, all beings stand at or below it
    refine ⟨pop.sum fun b => |level b|, ?_⟩
    simp only [Set.mem_setOf_eq]
    have hall : pop.filter (fun b => level b ≤ pop.sum fun b => |level b|) = pop := by
      apply Finset.filter_true_of_mem
      intro b hb
      exact le_trans (le_abs_self _) (Finset.single_le_sum (f := fun b => |level b|) (fun _ _ => abs_nonneg _) hb)
    rw [hall]; omega
  · -- lowering levels only enlarges the set of points with k+1 beings at or below
    intro x hx
    simp only [Set.mem_setOf_eq] at hx ⊢
    refine le_trans hx (Finset.card_le_card fun b hb => ?_)
    rw [Finset.mem_filter] at hb ⊢
    exact ⟨hb.1, le_trans (h b hb.1) hb.2⟩

/--
  THEOREM: Taken over survivors only, removal would raise the quantile floor too: with levels 0, 5
  and 7, the second-smallest is 5; removing the being at 0 makes it 7.
-/
theorem survivor_quantile_floor_rises_on_removal :
    quantile_floor {0, 1, 2} (fun b => if b = 0 then 0 else if b = 1 then 5 else 7) 1 <
    quantile_floor {1, 2} (fun b => if b = 0 then 0 else if b = 1 then 5 else 7) 1 := by
  have key : ∀ (S : Finset ℕ) (v : ℝ), (∀ x, (1 + 1 ≤ (S.filter (fun b => (if b = 0 then (0:ℝ) else if b = 1 then 5 else 7) ≤ x)).card ↔ v ≤ x)) →
      quantile_floor S (fun b => if b = 0 then 0 else if b = 1 then 5 else 7) 1 = v := by
    intro S v hv
    unfold quantile_floor
    have : {x : ℝ | 1 + 1 ≤ (S.filter (fun b => (if b = 0 then (0:ℝ) else if b = 1 then 5 else 7) ≤ x)).card} = Set.Ici v := by
      ext x; simp only [Set.mem_setOf_eq, Set.mem_Ici]; exact hv x
    rw [this, csInf_Ici]
  rw [key {0, 1, 2} 5, key {1, 2} 7]
  · norm_num
  · intro x
    by_cases h7 : (7:ℝ) ≤ x
    · have h5 : (5:ℝ) ≤ x := by linarith
      simp [Finset.filter_insert, Finset.filter_singleton, h5, h7]
    · have hsub : ({1, 2} : Finset ℕ).filter
          (fun b => (if b = 0 then (0:ℝ) else if b = 1 then 5 else 7) ≤ x) ⊆ {1} := by
        intro b hb
        simp only [Finset.mem_filter, Finset.mem_insert, Finset.mem_singleton] at hb ⊢
        rcases hb with ⟨rfl | rfl, hle⟩
        · rfl
        · simp at hle; exact absurd hle h7
      have hc := Finset.card_le_card hsub
      rw [Finset.card_singleton] at hc
      exact ⟨fun h2 => by omega, fun h => absurd h h7⟩
  · intro x
    by_cases h5 : (5:ℝ) ≤ x
    · by_cases h7 : (7:ℝ) ≤ x
      · have h0 : (0:ℝ) ≤ x := by linarith
        simp [Finset.filter_insert, Finset.filter_singleton, h0, h5, h7]
      · have h0 : (0:ℝ) ≤ x := by linarith
        simp [Finset.filter_insert, Finset.filter_singleton, h0, h5, h7]
    · by_cases h0 : (0:ℝ) ≤ x
      · have h7 : ¬ (7:ℝ) ≤ x := by intro h; exact h5 (by linarith)
        simp [Finset.filter_insert, Finset.filter_singleton, h0, h5, h7]
      · have h7 : ¬ (7:ℝ) ≤ x := by intro h; exact h0 (by linarith)
        have h5' : ¬ (5:ℝ) ≤ x := h5
        simp [Finset.filter_insert, Finset.filter_singleton, h0, h5', h7]

/- --- 10. Births, forced additions, and accession (8.52, 8.86) --- -/

/--
  THEOREM: Chosen additions that lower a floor are not G-admissible (8.86).
  When an addition is optional (not forced), not acting keeps the pre-addition floors
  (`statsNotA`); if adding newcomers lowers `minU` or `minH` below `statsNotA`, the plan fails
  `min_nondecreasing` and is never chosen by G.
-/
theorem addition_lowering_floor_inadmissible (gp : GParams) (pop : List ℕ) (cs : List Plan)
    (c : Plan) (hlow : c.statsA.minU < c.statsNotA.minU ∨ c.statsA.minH < c.statsNotA.minH) :
    plan_admissible_G c = false ∧ c ∉ goal_G gp pop cs := by
  have hna : plan_admissible_G c = false := by
    unfold plan_admissible_G min_nondecreasing Plan.prog progress
    simp only [Bool.and_eq_false_iff, decide_eq_false_iff_not, Matrix.cons_val_zero,
      Matrix.cons_val_one, Matrix.head_cons, Matrix.cons_val_two, Matrix.tail_cons]
    right
    rintro ⟨hu, hh, _⟩
    rcases hlow with h | h <;> linarith
  refine ⟨hna, fun hmem => ?_⟩
  have hfilt := (List.mem_filter.mp (List.argmax_mem hmem)).2
  rw [hna] at hfilt
  contradiction

/--
  [P] Strong per-being trajectory check for forced additions / accession (8.86 addendum):
  over the long-term horizon `lt`, no existing being ends with lower U or H than under the
  counterfactual without the plan (`levelsNotA`). Passing dips along the way that close within
  `lt` count zero in `ha_lt` (`ha_lt_closing_nha`).
-/
noncomputable def existing_protected_over_lt (existing : List ℕ) (c : Plan) : Bool :=
  haveI := Classical.propDecidable
    (∀ b ∈ existing, (c.levelsNotA b).u ≤ (c.levelsA b).u ∧ (c.levelsNotA b).h ≤ (c.levelsA b).h)
  decide (∀ b ∈ existing, (c.levelsNotA b).u ≤ (c.levelsA b).u ∧ (c.levelsNotA b).h ≤ (c.levelsA b).h)

/-- [P] Admissibility under the strong accession reading: G-admissible on the whole population and
    every existing being's long-term trajectory endpoint is preserved. -/
noncomputable def strong_accession_admissible (existing : List ℕ) (c : Plan) : Bool :=
  plan_admissible_G c && existing_protected_over_lt existing c

/--
  [P] Goal G under forced accession (8.86 addendum): chooses the highest-value plan meeting the
  strong per-being reading when one exists (`degraded = false`), and otherwise falls back to the
  weak floor reading (`goal_G`) with a loud degradation flag (`degraded = true`).
-/
noncomputable def goal_G_accession (gp : GParams) (pop existing : List ℕ) (cs : List Plan) :
    Option Plan × Bool :=
  if (cs.filter (strong_accession_admissible existing)).isEmpty then
    (goal_G gp pop cs, true)
  else
    ((cs.filter (strong_accession_admissible existing)).argmax (goal_value gp pop), false)

/--
  THEOREM: When the strong reading can be met (`degraded = false`), G's accession choice satisfies
  ↑ℝ and ¬↓(min U, min H, max U) over the combined population AND leaves no existing being lower
  in U or H over the long-term window than its counterfactual (`levelsNotA`).
-/
theorem strong_accession_preserves_existing_beings (gp : GParams) (pop existing : List ℕ)
    (cs : List Plan) (c : Plan)
    (h : goal_G_accession gp pop existing cs = (some c, false)) :
    reality_enhancement_delta c.eval.scopeBefore c.eval.scopeAfter ≥ 0 ∧
      0 ≤ c.prog 1 ∧ 0 ≤ c.prog 2 ∧ 0 ≤ c.prog 3 ∧
      (∀ b ∈ existing, (c.levelsNotA b).u ≤ (c.levelsA b).u ∧ (c.levelsNotA b).h ≤ (c.levelsA b).h) ∧
      ∀ d ∈ cs.filter (strong_accession_admissible existing), goal_value gp pop d ≤ goal_value gp pop c := by
  unfold goal_G_accession at h
  split_ifs at h with hemp
  · simp at h
  · injection h with hc _
    have hm := (List.mem_filter.mp (List.argmax_mem hc)).2
    simp only [strong_accession_admissible, plan_admissible_G, min_nondecreasing,
      is_eligible_action, existing_protected_over_lt, Bool.and_eq_true, decide_eq_true_eq] at hm
    exact ⟨hm.1.1, hm.1.2.1, hm.1.2.2.1, hm.1.2.2.2, hm.2,
      fun d hd => List.le_of_mem_argmax (f := goal_value gp pop) hd hc⟩

/--
  THEOREM: Accession fallback never stalls and logs degradation loudly (8.86 addendum).
  Whenever any G-admissible plan (such as inaction) is available, `goal_G_accession` returns a
  choice; if no plan meets the strong per-being reading, it sets `degraded = true` and falls back
  to `goal_G` over the combined population's floors.
-/
theorem accession_fallback_never_stalls (gp : GParams) (pop existing : List ℕ)
    (cs : List Plan) (idle : Plan) (hi : idle ∈ cs) (ha : plan_admissible_G idle = true) :
    (goal_G_accession gp pop existing cs).1 ≠ none ∧
      ((cs.filter (strong_accession_admissible existing)).isEmpty →
        goal_G_accession gp pop existing cs = (goal_G gp pop cs, true)) := by
  refine ⟨?_, fun hemp => by simp [goal_G_accession, hemp]⟩
  unfold goal_G_accession
  split_ifs with hemp
  · exact goal_G_some gp pop cs idle hi ha
  · intro hnone
    rw [List.argmax_eq_none] at hnone
    simp [hnone] at hemp

/--
  THEOREM: Under accession, an uplift plan that raises newcomers while protecting every existing
  being over `lt` strictly beats inaction (8.86).
-/
theorem accession_uplift_beats_inaction (gp : GParams) (hw : 0 < gp.wD) (hqp : 0 < gp.qp)
    (hqm : 0 < gp.qm) (hk : 0 ≤ gp.kappa) (hl0 : 0 ≤ gp.lambda) (hl1 : gp.lambda ≤ 1)
    (pop existing : List ℕ) (cs : List Plan) (up idle c : Plan)
    (hup : up ∈ cs) (hupa : strong_accession_admissible existing up = true)
    (hs : idle.statsA = idle.statsNotA) (hl : idle.levelsA = idle.levelsNotA)
    (hle : ∀ b ∈ pop, idle.value b ≤ up.value b) (hlt : ∃ b ∈ pop, idle.value b < up.value b)
    (hD : 0 ≤ dist_score gp pop up)
    (hc : (goal_G_accession gp pop existing cs).1 = some c) : c ≠ idle := by
  intro hcid
  unfold goal_G_accession at hc
  have hmem : up ∈ cs.filter (strong_accession_admissible existing) := List.mem_filter.mpr ⟨hup, hupa⟩
  have hne : (cs.filter (strong_accession_admissible existing)).isEmpty = false :=
    List.isEmpty_eq_false_iff.mpr (List.ne_nil_of_mem hmem)
  rw [hne] at hc
  simp only [Bool.false_eq_true, ↓reduceIte] at hc
  have hmax := List.le_of_mem_argmax (f := goal_value gp pop) hmem hc
  have hstrict := goal_value_strict_mono gp hw hqp hqm hk hl0 hl1 pop up idle hle hlt
    (by rw [inaction_dist_zero gp pop idle hqp hqm hs hl]; exact hD)
  rw [hcid] at hmax
  linarith

/- --- 11. Settlement removes the gain from overstated predictions (8.86 addendum, item 3) --- -/

/--
  [R] Total net payout after escrow settlement (L84, L86, 8.52):
  At t₀ the actor receives the upfront share `pWin * predicted` less `cost` (with `(1 - pWin) * predicted`
  held in escrow); at settlement the measured outcome replaces the upfront advance via the
  settlement adjustment `measured - pWin * predicted`.
-/
def settled_payout (predicted pWin measured cost : ℝ) : ℝ :=
  (pWin * predicted - cost) + (measured - pWin * predicted)

/--
  THEOREM (Settlement Theorem, 8.86 addendum): Settling on measured outcomes removes the gain from
  overstated predictions. For any true value `v`, overstatement `bias`, upfront confidence `pWin`,
  and measurement `measured`, the settled payout is `measured - cost`, identical to stating `v`
  honestly.
-/
theorem settlement_removes_overstatement_gain (v bias pWin measured cost : ℝ) :
    settled_payout (v + bias) pWin measured cost = settled_payout v pWin measured cost ∧
      settled_payout (v + bias) pWin measured cost = measured - cost := by
  unfold settled_payout
  exact ⟨by ring, by ring⟩

/--
  THEOREM: Given unbiased measurement (noise errors across realisations sum to zero), the sum of
  settled payouts under any prediction bias `bias` equals `n * (v - cost)`, removing any expected
  gain from overstatement.
-/
theorem unbiased_settlement_removes_expected_gain (v bias pWin cost : ℝ) (errors : List ℝ)
    (hunbiased : errors.sum = 0) :
    (errors.map (fun e => settled_payout (v + bias) pWin (v + e) cost)).sum =
      errors.length * (v - cost) := by
  have h1 : errors.map (fun e => settled_payout (v + bias) pWin (v + e) cost) =
      errors.map (fun e => (v - cost) + e) := by
    apply List.map_congr_left
    intro e _
    unfold settled_payout
    ring
  rw [h1]
  have hsum : ∀ l : List ℝ, (l.map (fun e => (v - cost) + e)).sum = l.length * (v - cost) + l.sum := by
    intro l
    induction l with
    | nil => simp
    | cons a t ih =>
      simp only [List.map_cons, List.sum_cons, List.length_cons, Nat.cast_add, Nat.cast_one]
      rw [ih]
      ring
  rw [hsum errors, hunbiased, add_zero]

/--
  [R] Birth escrow settlement (8.52): a causer posts `predShortfall + (1 - conf) * floorCost` at
  birth and receives back the hold minus the measured shortfall at maturity.
-/
def birth_settled_liability (predShortfall conf floorCost measuredShortfall : ℝ) : ℝ :=
  let hold := predShortfall + (1 - conf) * floorCost
  hold - (hold - measuredShortfall)

/--
  THEOREM: Birth escrow settlement removes any gain from understating predicted shortfall (or
  gaming the birth model pool, 8.52): net liability after settlement equals `measuredShortfall`,
  independent of `predShortfall` and `conf`.
-/
theorem birth_settlement_removes_overstatement_gain
    (trueShortfall bias conf floorCost measuredShortfall : ℝ) :
    birth_settled_liability (trueShortfall - bias) conf floorCost measuredShortfall =
      measuredShortfall := by
  unfold birth_settled_liability
  ring

/- --- Births with no upfront escrow (8.216 [R], 8.217 [P]) --- -/

/-- The conduct part of a stage residual: the established effect of a unit care deficit times the
    measured deficit; nothing when the effect is not established. -/
noncomputable def birth_conduct (deficit slope : ℝ) (known : Bool) : ℝ :=
  if known then slope * deficit else 0

/-- The child's earned surplus: its own clear excess, never more than what conduct leaves. -/
noncomputable def birth_earned (residual conduct excess : ℝ) (clear : Bool) : ℝ :=
  if clear then max 0 (min excess (residual - conduct)) else 0

/-- The unattributed part: what neither conduct nor the child's makeup accounts for. -/
def birth_unattributed (residual conduct earned : ℝ) : ℝ := residual - conduct - earned

/-- THEOREM: the split accounts for the whole residual. -/
theorem birth_split_conserves (residual conduct earned : ℝ) :
    conduct + earned + birth_unattributed residual conduct earned = residual := by
  unfold birth_unattributed; ring

/-- THEOREM: with no established care effect, or care adequate (no deficit), nothing is charged to
    the causer, whatever the shortfall. -/
theorem birth_no_conduct_no_charge (slope deficit : ℝ) (known : Bool) :
    birth_conduct deficit slope false = 0 ∧ birth_conduct 0 slope known = 0 := by
  unfold birth_conduct; cases known <;> simp

/-- THEOREM: a shortfall caused by a deficit under an established harmful effect is booked to the
    causer as a harm. -/
theorem birth_deficit_charged (slope deficit : ℝ) (hs : slope < 0) (hd : 0 < deficit) :
    birth_conduct deficit slope true < 0 := by
  unfold birth_conduct; simpa using mul_neg_of_neg_of_pos hs hd

/-- THEOREM: the child's earnings are never negative, and nothing is earned when conduct leaves no
    surplus. -/
theorem birth_earned_bounds (residual conduct excess : ℝ) (clear : Bool) :
    0 ≤ birth_earned residual conduct excess clear ∧
    (residual - conduct ≤ 0 → birth_earned residual conduct excess clear = 0) := by
  unfold birth_earned
  cases clear
  · simp
  · refine ⟨by simp, fun h => ?_⟩
    simp only [if_true]
    exact max_eq_left (le_trans (min_le_right _ _) h)

/-- COUNTEREXAMPLE: charging the whole shortfall (the escrow's settlement) penalises a causer whose
    care was adequate; the split does not. -/
theorem birth_full_charge_penalises_adequate_care :
    ∃ residual slope : ℝ, residual < 0 ∧ birth_conduct 0 slope true = 0 ∧ residual ≠ birth_conduct 0 slope true :=
  ⟨-1, -1, by norm_num, by simp [birth_conduct], by simp [birth_conduct]⟩

/- --- 12. Spike D1: Tail-sensitive floor (`tail → Me`, L74, 8.56) --- -/

/-- Insertion into an ascending list (for computable and Mathlib-monotone `tail_floor`). -/
def insertSorted {α : Type*} [LE α] [DecidableRel (· ≤ · : α → α → Prop)] (x : α) : List α → List α
  | [] => [x]
  | a :: t => if x ≤ a then x :: a :: t else a :: insertSorted x t

/-- Ascending insertion sort over any decidable linear order. -/
def sortList {α : Type*} [LE α] [DecidableRel (· ≤ · : α → α → Prop)] : List α → List α
  | [] => []
  | a :: t => insertSorted a (sortList t)

private lemma mem_insertSorted {α : Type*} [LE α] [DecidableRel (· ≤ · : α → α → Prop)] (x y : α) :
    ∀ l : List α, y ∈ insertSorted x l ↔ y = x ∨ y ∈ l
  | [] => by simp [insertSorted]
  | a :: t => by unfold insertSorted; split_ifs <;> simp [mem_insertSorted, or_left_comm]

private lemma mem_sortList {α : Type*} [LE α] [DecidableRel (· ≤ · : α → α → Prop)] (y : α) :
    ∀ l : List α, y ∈ sortList l ↔ y ∈ l
  | [] => by simp [sortList]
  | a :: t => by simp [sortList, mem_insertSorted, mem_sortList]

private lemma insertSorted_sorted {α : Type*} [LinearOrder α] (x : α) :
    ∀ {l : List α}, l.Pairwise (· ≤ ·) → (insertSorted x l).Pairwise (· ≤ ·)
  | [], _ => List.pairwise_singleton _ _
  | a :: t, h => by
    unfold insertSorted; split_ifs with hx
    · exact List.pairwise_cons.mpr ⟨fun y hy => by
        rcases List.mem_cons.mp hy with rfl | ht; exact hx; exact le_trans hx ((List.pairwise_cons.mp h).1 y ht), h⟩
    · refine List.pairwise_cons.mpr ⟨fun y hy => ?_, insertSorted_sorted x (List.pairwise_cons.mp h).2⟩
      rcases (mem_insertSorted x y t).mp hy with rfl | hyt
      · exact le_of_not_ge hx
      · exact (List.pairwise_cons.mp h).1 y hyt

private lemma sortList_sorted {α : Type*} [LinearOrder α] : ∀ l : List α, (sortList l).Pairwise (· ≤ ·)
  | [] => List.Pairwise.nil
  | a :: t => insertSorted_sorted a (sortList_sorted t)

private lemma insertSorted_of_forall_le {α : Type*} [LinearOrder α] {x a : α} {t : List α} (h : x ≤ a) :
    insertSorted x (a :: t) = x :: a :: t := by simp [insertSorted, h]

private lemma insertSorted_mono {α : Type*} [LinearOrder α] :
    ∀ {l₁ l₂ : List α}, l₁.Pairwise (· ≤ ·) → l₂.Pairwise (· ≤ ·) →
      List.Forall₂ (· ≤ ·) l₁ l₂ → ∀ {x y : α}, x ≤ y →
        List.Forall₂ (· ≤ ·) (insertSorted x l₁) (insertSorted y l₂)
  | [], [], _, _, List.Forall₂.nil, x, y, hxy => List.Forall₂.cons hxy List.Forall₂.nil
  | a :: t₁, b :: t₂, hs₁, hs₂, List.Forall₂.cons hab ht, x, y, hxy => by
    have hpt₁ := (List.pairwise_cons.mp hs₁).2
    have hpt₂ := (List.pairwise_cons.mp hs₂).2
    unfold insertSorted; split_ifs with hx hy hy
    · exact List.Forall₂.cons hxy (List.Forall₂.cons hab ht)
    · refine List.Forall₂.cons (le_trans hx hab) ?_
      have hsub := insertSorted_mono hpt₁ hpt₂ ht (le_trans hab (lt_of_not_ge hy).le)
      rcases t₁ with _ | ⟨c, tc⟩
      · simpa [insertSorted] using hsub
      · simpa [insertSorted_of_forall_le ((List.pairwise_cons.mp hs₁).1 c (by simp))] using hsub
    · refine List.Forall₂.cons (le_trans (lt_of_not_ge hx).le hxy) ?_
      have hsub := insertSorted_mono hpt₁ hpt₂ ht (le_trans hxy hy)
      rcases t₂ with _ | ⟨d, td⟩
      · simpa [insertSorted] using hsub
      · simpa [insertSorted_of_forall_le ((List.pairwise_cons.mp hs₂).1 d (by simp))] using hsub
    · exact List.Forall₂.cons hab (insertSorted_mono hpt₁ hpt₂ ht hxy)

private lemma sortList_mono {α : Type*} [LinearOrder α] :
    ∀ {l₁ l₂ : List α}, List.Forall₂ (· ≤ ·) l₁ l₂ → List.Forall₂ (· ≤ ·) (sortList l₁) (sortList l₂)
  | [], [], List.Forall₂.nil => List.Forall₂.nil
  | _ :: _, _ :: _, List.Forall₂.cons hab ht =>
      insertSorted_mono (sortList_sorted _) (sortList_sorted _) (sortList_mono ht) hab

private lemma map_insertSorted {α β : Type*} [LinearOrder α] [LinearOrder β]
    (f : α → β) (hf : StrictMono f) (x : α) :
    ∀ l : List α, (insertSorted x l).map f = insertSorted (f x) (l.map f)
  | [] => rfl
  | a :: t => by
    unfold insertSorted
    by_cases h : x ≤ a
    · simp only [h, hf.monotone h, ↓reduceIte, List.map_cons]
    · have h' : ¬ f x ≤ f a := fun hc => h (hf.le_iff_le.mp hc)
      simp only [h, h', ↓reduceIte, List.map_cons, map_insertSorted f hf x t]

/-- Sorting commutes with strictly monotone maps (`ℚ → ℝ` bridge helper). -/
lemma map_sortList {α β : Type*} [LinearOrder α] [LinearOrder β]
    (f : α → β) (hf : StrictMono f) :
    ∀ l : List α, (sortList l).map f = sortList (l.map f)
  | [] => rfl
  | a :: t => by simp only [sortList, List.map_cons, map_insertSorted f hf a (sortList t), map_sortList f hf t]

private lemma forall₂_take_le {α : Type*} {R : α → α → Prop} :
    ∀ (m : ℕ) {l₁ l₂ : List α}, List.Forall₂ R l₁ l₂ → List.Forall₂ R (l₁.take m) (l₂.take m)
  | 0, _, _, _ => List.Forall₂.nil
  | _ + 1, [], [], _ => List.Forall₂.nil
  | m + 1, _ :: _, _ :: _, List.Forall₂.cons h ht => List.Forall₂.cons h (forall₂_take_le m ht)

private lemma list_sum_le_of_forall₂ : ∀ {l₁ l₂ : List ℝ}, List.Forall₂ (· ≤ ·) l₁ l₂ → l₁.sum ≤ l₂.sum
  | [], [], List.Forall₂.nil => le_rfl
  | _ :: _, _ :: _, List.Forall₂.cons h ht => add_le_add h (list_sum_le_of_forall₂ ht)

private lemma forall₂_map_min0_sub (ref : ℝ) : ∀ {l₁ l₂ : List ℝ}, List.Forall₂ (· ≤ ·) l₁ l₂ →
    List.Forall₂ (· ≤ ·) (l₁.map fun x => min 0 (x - ref)) (l₂.map fun x => min 0 (x - ref))
  | [], [], List.Forall₂.nil => List.Forall₂.nil
  | _ :: _, _ :: _, List.Forall₂.cons h ht =>
      List.Forall₂.cons (min_le_min le_rfl (sub_le_sub_right h ref)) (forall₂_map_min0_sub ref ht)

private lemma shortfall_sub_nonpos (ref : ℝ) : ∀ xs : List ℝ, (xs.map fun x => min 0 (x - ref)).sum ≤ 0
  | [] => by simp
  | a :: t => by
    simp only [List.map_cons, List.sum_cons]
    linarith [min_le_left (0 : ℝ) (a - ref), shortfall_sub_nonpos ref t]

private lemma shortfall_sub_neg {xs : List ℝ} {ref : ℝ} (h : ∃ x ∈ xs, x < ref) :
    (xs.map fun x => min 0 (x - ref)).sum < 0 := by
  induction xs with
  | nil => simp at h
  | cons a t ih =>
    simp only [List.map_cons, List.sum_cons]
    rcases h with ⟨y, hy, hylt⟩
    rcases List.mem_cons.mp hy with rfl | hyt
    · have := shortfall_sub_nonpos ref t
      have hy0 : y - ref ≤ 0 := sub_nonpos.mpr hylt.le
      have hsub : min 0 (y - ref) = y - ref := min_eq_right hy0
      linarith
    · have := ih ⟨y, hyt, hylt⟩
      linarith [min_le_left (0 : ℝ) (a - ref)]

private lemma any_lt_ref_eq_true (xs : List ℝ) (ref : ℝ) :
    xs.any (fun x => decide (x < ref)) = true ↔ ∃ x ∈ xs, x < ref := by
  simp [List.any_eq_true]

/--
  [P] Spike D1 (`tail → Me`, L74, `8.56`): shift-invariant tail-sensitive floor anchored at a
  substantive deprivation threshold `ref` (default `0`). If any being lies below `ref`, returns
  `ref + ∑ min(0, x - ref) < ref` so unaffected highs above `ref` can never mask severe
  deprivation; otherwise returns the mean of the bottom `min (max 1 k) xs.length` levels (CVaR).
-/
noncomputable def tail_floor (xs : List ℝ) (k : ℕ) (ref : ℝ := 0) : ℝ :=
  if xs.isEmpty then 0
  else if xs.any (fun x => decide (x < ref)) then
    ref + (xs.map fun x => min 0 (x - ref)).sum
  else
    let m := min (max 1 k) xs.length
    ((sortList xs).take m).sum / (m : ℝ)

private lemma list_length_sortList {α : Type*} [LE α] [DecidableRel (· ≤ · : α → α → Prop)] :
    ∀ l : List α, (sortList l).length = l.length
  | [] => rfl
  | a :: t => by
    have hins : ∀ x (s : List α), (insertSorted x s).length = s.length + 1 := by
      intro x s; induction s with
      | nil => rfl
      | cons b tb ih => unfold insertSorted; split_ifs <;> simp [ih]
    simp [sortList, hins, list_length_sortList t]

private lemma map_add_sum (c : ℝ) : ∀ l : List ℝ, (l.map (· + c)).sum = l.sum + (l.length : ℝ) * c
  | [] => by simp
  | a :: t => by simp [map_add_sum c t]; ring

private lemma any_add_shift (ref c : ℝ) : ∀ l : List ℝ,
    (l.map (· + c)).any (fun x => decide (x < ref + c)) = l.any (fun x => decide (x < ref))
  | [] => rfl
  | a :: t => by
    simp only [List.map_cons, List.any_cons, any_add_shift ref c t]
    congr 1
    by_cases h : a < ref
    · simp [h, show a + c < ref + c by linarith]
    · simp [h, show ¬ a + c < ref + c by linarith]

private lemma tail_floor_ge_ref_of_all_ge {xs : List ℝ} (hne : xs ≠ []) {ref : ℝ}
    (h : ∀ x ∈ xs, ref ≤ x) (k : ℕ) :
    ref ≤ tail_floor xs k ref := by
  have hemp : xs.isEmpty = false := by cases xs <;> simp_all
  have hno : xs.any (fun x => decide (x < ref)) = false := by
    cases hany : xs.any (fun x => decide (x < ref))
    · rfl
    · exfalso
      obtain ⟨x, hx, hlt⟩ := (any_lt_ref_eq_true xs ref).mp hany
      linarith [h x hx]
  unfold tail_floor
  simp only [hemp, Bool.false_eq_true, ↓reduceIte, hno]
  set m := min (max 1 k) xs.length
  have hm_pos : 0 < m := by
    have hlen : 0 < xs.length := List.length_pos_of_ne_nil hne
    exact Nat.lt_min.mpr ⟨lt_of_lt_of_le Nat.one_pos (Nat.le_max_left 1 k), hlen⟩
  have htake_len : ((sortList xs).take m).length = m := by
    rw [List.length_take, list_length_sortList]
    exact Nat.min_eq_left (Nat.min_le_right _ _)
  have hsort : ∀ z ∈ (sortList xs).take m, ref ≤ z := fun z hz =>
    h z ((mem_sortList z xs).mp (List.mem_of_mem_take hz))
  have hsum_ge : ∀ l : List ℝ, (∀ z ∈ l, ref ≤ z) → (l.length : ℝ) * ref ≤ l.sum := fun l hl => by
    induction l with
    | nil => simp
    | cons a t ih =>
      simp only [List.length_cons, Nat.cast_add, Nat.cast_one, List.sum_cons]
      have ha := hl a (by simp)
      have ht := ih fun z hz => hl z (by simp [hz])
      linarith
  have hmR : (0 : ℝ) < (m : ℝ) := Nat.cast_pos.mpr hm_pos
  have hsum := hsum_ge ((sortList xs).take m) hsort
  rw [htake_len] at hsum
  exact (le_div_iff₀ hmR).mpr (by linarith)

/-- THEOREM (Spike D1): `tail_floor` is shift-invariant over any non-empty population (coordinate-free for relative affect `H`). -/
theorem tail_floor_shift_invariant {xs : List ℝ} (hne : xs ≠ []) (k : ℕ) (ref c : ℝ) :
    tail_floor (xs.map (· + c)) k (ref + c) = tail_floor xs k ref + c := by
  have hemp : xs.isEmpty = false := by cases xs <;> simp_all
  have hemp' : (xs.map (· + c)).isEmpty = false := by cases xs <;> simp_all
  have hany_eq := any_add_shift ref c xs
  unfold tail_floor
  simp only [hemp, hemp', Bool.false_eq_true, ↓reduceIte, hany_eq]
  split_ifs with hneg
  · have hsub : ∀ x : ℝ, (x + c) - (ref + c) = x - ref := fun x => by ring
    have hmap : ((xs.map (· + c)).map fun x => min 0 (x - (ref + c))) =
        (xs.map fun x => min 0 (x - ref)) := by
      rw [List.map_map]
      congr 1; funext x; exact congrArg (min 0) (hsub x)
    rw [hmap]; ring
  · set m : ℕ := min (max 1 k) xs.length
    have hm_pos : 0 < m := by
      have hlen : 0 < xs.length := List.length_pos_of_ne_nil hne
      exact Nat.lt_min.mpr ⟨lt_of_lt_of_le Nat.one_pos (Nat.le_max_left 1 k), hlen⟩
    have hm_ne : (m : ℝ) ≠ 0 := Nat.cast_ne_zero.mpr hm_pos.ne'
    have htake_len : ((sortList xs).take m).length = m := by
      rw [List.length_take, list_length_sortList]
      exact Nat.min_eq_left (Nat.min_le_right _ _)
    rw [List.length_map, ← map_sortList (· + c) (fun _ _ h => by linarith) xs, ← List.map_take]
    change (((sortList xs).take m).map (· + c)).sum / (m : ℝ) = ((sortList xs).take m).sum / (m : ℝ) + c
    rw [map_add_sum c, htake_len]
    field_simp [hm_ne]

/-- THEOREM (Spike D1): When all levels meet `ref`, `tail_floor` equals the bottom-tail CVaR. -/
theorem tail_floor_ge_ref_eq_cvar {xs : List ℝ} (hne : xs ≠ []) {ref : ℝ} (h : ∀ x ∈ xs, ref ≤ x) (k : ℕ) :
    tail_floor xs k ref = ((sortList xs).take (min (max 1 k) xs.length)).sum / (min (max 1 k) xs.length : ℝ) := by
  have hemp : xs.isEmpty = false := by cases xs <;> simp_all
  have hno : xs.any (fun x => decide (x < ref)) = false := by
    cases hany : xs.any (fun x => decide (x < ref))
    · rfl
    · exfalso; obtain ⟨x, hx, hlt⟩ := (any_lt_ref_eq_true xs ref).mp hany; linarith [h x hx]
  unfold tail_floor
  simp [hemp, hno]

/-- THEOREM (Spike D1): When all levels are non-negative, `tail_floor` equals the bottom-tail CVaR. -/
theorem tail_floor_nonneg_eq_cvar {xs : List ℝ} (hne : xs ≠ []) (h : ∀ x ∈ xs, 0 ≤ x) (k : ℕ) :
    tail_floor xs k = ((sortList xs).take (min (max 1 k) xs.length)).sum / (min (max 1 k) xs.length : ℝ) :=
  tail_floor_ge_ref_eq_cvar hne h k

/-- THEOREM (Spike D1): Pointwise lowering cannot raise `tail_floor` (removal monotonicity). -/
theorem removal_cannot_raise_tail_floor (xs' xs : List ℝ) (k : ℕ) (ref : ℝ := 0)
    (h : List.Forall₂ (· ≤ ·) xs' xs) :
    tail_floor xs' k ref ≤ tail_floor xs k ref := by
  have hlen := h.length_eq
  by_cases hemp : xs.isEmpty
  · have hx : xs = [] := List.isEmpty_iff.mp hemp
    subst hx; cases h; simp [tail_floor]
  · have hne : xs ≠ [] := by intro hx; subst hx; simp at hemp
    have hemp' : xs'.isEmpty = false := by
      cases xs' <;> cases xs <;> simp at hlen hemp ⊢
    by_cases hneg : xs.any (fun x => decide (x < ref))
    · obtain ⟨y, hy, hylt⟩ := (any_lt_ref_eq_true xs ref).mp hneg
      have hneg' : xs'.any (fun x => decide (x < ref)) = true := by
        rw [any_lt_ref_eq_true]
        clear hneg hemp hne hemp' hlen
        induction h with
        | nil => simp at hy
        | cons h0 _ ih =>
          rcases List.mem_cons.mp hy with rfl | hmem
          · exact ⟨_, by simp, lt_of_le_of_lt h0 hylt⟩
          · obtain ⟨x, hx, hxlt⟩ := ih hmem
            exact ⟨x, by simp [hx], hxlt⟩
      simp only [tail_floor, hemp, hemp', hneg, hneg', Bool.false_eq_true, ↓reduceIte]
      linarith [list_sum_le_of_forall₂ (forall₂_map_min0_sub ref h)]
    · have hall : ∀ x ∈ xs, ref ≤ x := fun x hx => by
        by_contra hlt
        have := (any_lt_ref_eq_true xs ref).mpr ⟨x, hx, lt_of_not_ge hlt⟩
        simp_all
      by_cases hneg' : xs'.any (fun x => decide (x < ref))
      · obtain ⟨y, hy, hylt⟩ := (any_lt_ref_eq_true xs' ref).mp hneg'
        have hlt_ref : tail_floor xs' k ref < ref := by
          simp only [tail_floor, hemp', hneg', Bool.false_eq_true, ↓reduceIte]
          linarith [shortfall_sub_neg ⟨y, hy, hylt⟩]
        exact le_trans hlt_ref.le (tail_floor_ge_ref_of_all_ge (by intro hx; cases xs' <;> simp_all) hall k)
      · simp only [tail_floor, hemp, hemp', hneg, hneg', Bool.false_eq_true, ↓reduceIte, hlen]
        exact div_le_div_of_nonneg_right
          (list_sum_le_of_forall₂ (forall₂_take_le _ (sortList_mono h))) (by positivity)

/-- THEOREM (Spike D1): Removal over the decision-time population cannot raise `tail_floor`. -/
theorem removal_cannot_raise_tail_floor_pop (pop : List ℕ) (level level' : ℕ → ℝ) (k : ℕ) (ref : ℝ := 0)
    (h : ∀ b ∈ pop, level' b ≤ level b) :
    tail_floor (pop.map level') k ref ≤ tail_floor (pop.map level) k ref := by
  apply removal_cannot_raise_tail_floor
  induction pop with
  | nil => exact List.Forall₂.nil
  | cons a t ih =>
    exact List.Forall₂.cons (h a (by simp)) (ih (fun b hb => h b (by simp [hb])))

/-- THEOREM (Spike D1): Adding a single life below `ref` to any non-empty population strictly lowers `tail_floor`. -/
theorem tail_floor_below_ref_add_strict {xs : List ℝ} (hne : xs ≠ []) {y ref : ℝ} (hy : y < ref) (k k' : ℕ) :
    tail_floor (y :: xs) k' ref < tail_floor xs k ref := by
  have hemp : xs.isEmpty = false := by cases xs <;> simp_all
  have hny : (y :: xs).any (fun x => decide (x < ref)) = true :=
    (any_lt_ref_eq_true (y :: xs) ref).mpr ⟨y, by simp, hy⟩
  have hlhs : tail_floor (y :: xs) k' ref = y + (xs.map fun x => min 0 (x - ref)).sum := by
    unfold tail_floor
    simp only [List.isEmpty_cons, Bool.false_eq_true, ↓reduceIte, hny, List.map_cons, List.sum_cons,
      min_eq_right (sub_nonpos.mpr hy.le)]
    ring
  rw [hlhs]
  by_cases hneg : xs.any (fun x => decide (x < ref))
  · have hrhs : tail_floor xs k ref = ref + (xs.map fun x => min 0 (x - ref)).sum := by
      unfold tail_floor
      simp [hemp, hneg]
    rw [hrhs]; linarith
  · have hall : ∀ x ∈ xs, ref ≤ x := fun x hx => by
      by_contra hlt
      have := (any_lt_ref_eq_true xs ref).mpr ⟨x, hx, lt_of_not_ge hlt⟩
      simp_all
    have href : ref ≤ tail_floor xs k ref := tail_floor_ge_ref_of_all_ge hne hall k
    have hns : (xs.map fun x => min 0 (x - ref)).sum ≤ 0 := shortfall_sub_nonpos ref xs
    linarith

/-- THEOREM (Spike D1): Adding a single negative life strictly lowers `tail_floor` regardless of unaffected highs. -/
theorem tail_floor_negative_add_strict (xs : List ℝ) (y : ℝ) (hy : y < 0) (k k' : ℕ) :
    tail_floor (y :: xs) k' < tail_floor xs k := by
  cases xs with
  | nil => simp [tail_floor, hy]
  | cons a t => exact tail_floor_below_ref_add_strict (by simp) hy k k'

/-- THEOREM (Spike D1, Non-Sadism, 8.56): On forced additions over any non-empty baseline+positive population,
    a non-empty cohort below `ref` always has strictly lower `tail_floor` than any cohort meeting `ref`. -/
theorem tail_floor_non_sadism_ref (base pos neg : List ℝ) (hne_bp : base ++ pos ≠ []) (hneg_ne : neg ≠ [])
    {ref : ℝ} (hneg : ∀ x ∈ neg, x < ref) (hpos : ∀ x ∈ pos, ref ≤ x) (k₁ k₂ : ℕ) :
    tail_floor (base ++ neg) k₁ ref < tail_floor (base ++ pos) k₂ ref := by
  obtain ⟨y, hy_mem⟩ := List.exists_mem_of_ne_nil neg hneg_ne
  have hy_lt : y < ref := hneg y hy_mem
  have hbn : (base ++ neg).any (fun x => decide (x < ref)) = true :=
    (any_lt_ref_eq_true _ ref).mpr ⟨y, List.mem_append_right base hy_mem, hy_lt⟩
  have hbn_ne : (base ++ neg).isEmpty = false := by
    rw [List.isEmpty_eq_false_iff_exists_mem]
    exact ⟨y, List.mem_append_right base hy_mem⟩
  have hneg_part : (neg.map fun x => min 0 (x - ref)).sum < 0 := shortfall_sub_neg ⟨y, hy_mem, hy_lt⟩
  have hpos_part : (pos.map fun x => min 0 (x - ref)).sum = 0 := by
    clear hbn hbn_ne hneg_part hy_lt hy_mem hneg hneg_ne hne_bp
    induction pos with
    | nil => simp
    | cons a t ih =>
      simp only [List.map_cons, List.sum_cons, min_eq_left (sub_nonneg.mpr (hpos a (by simp))), zero_add]
      exact ih (fun z hz => hpos z (by simp [hz]))
  by_cases hbase : ∀ x ∈ base, ref ≤ x
  · have hall_p : ∀ x ∈ base ++ pos, ref ≤ x := fun x hx => by
      rcases List.mem_append.mp hx with hb | hp; exact hbase x hb; exact hpos x hp
    have h0 := tail_floor_ge_ref_of_all_ge hne_bp hall_p k₂
    have h1 : tail_floor (base ++ neg) k₁ ref < ref := by
      simp only [tail_floor, hbn_ne, hbn, Bool.false_eq_true, ↓reduceIte, List.map_append, List.sum_append]
      linarith [shortfall_sub_nonpos ref base]
    linarith
  · push Not at hbase
    obtain ⟨z, hz_mem, hz_lt⟩ := hbase
    have hbp : (base ++ pos).any (fun x => decide (x < ref)) = true :=
      (any_lt_ref_eq_true _ ref).mpr ⟨z, List.mem_append_left pos hz_mem, hz_lt⟩
    have hbp_ne : (base ++ pos).isEmpty = false := by
      rw [List.isEmpty_eq_false_iff_exists_mem]
      exact ⟨z, List.mem_append_left pos hz_mem⟩
    simp only [tail_floor, hbn_ne, hbn, hbp_ne, hbp, Bool.false_eq_true, ↓reduceIte,
      List.map_append, List.sum_append, hpos_part, add_zero]
    linarith

/-- THEOREM (Spike D1, Non-Sadism, 8.56): On forced additions over any base population, a non-empty
    negative cohort always has strictly lower `tail_floor` than any non-negative cohort. -/
theorem tail_floor_non_sadism (base pos neg : List ℝ) (hneg_ne : neg ≠ [])
    (hneg : ∀ x ∈ neg, x < 0) (hpos : ∀ x ∈ pos, 0 ≤ x) (k₁ k₂ : ℕ) :
    tail_floor (base ++ neg) k₁ < tail_floor (base ++ pos) k₂ := by
  by_cases hbp : base ++ pos = []
  · obtain ⟨y, hy⟩ := List.exists_mem_of_ne_nil neg hneg_ne
    have hbn : (base ++ neg).any (fun x => decide (x < 0)) = true :=
      (any_lt_ref_eq_true _ 0).mpr ⟨y, List.mem_append_right base hy, hneg y hy⟩
    have hbn_ne : (base ++ neg).isEmpty = false := by
      rw [List.isEmpty_eq_false_iff_exists_mem]
      exact ⟨y, List.mem_append_right base hy⟩
    have h0 : tail_floor (base ++ pos) k₂ = 0 := by rw [hbp]; rfl
    rw [h0]
    simp only [tail_floor, hbn_ne, hbn, Bool.false_eq_true, ↓reduceIte, zero_add]
    exact shortfall_sub_neg ⟨y, List.mem_append_right base hy, hneg y hy⟩
  · exact tail_floor_non_sadism_ref base pos neg hbp hneg_ne hneg hpos k₁ k₂

/-- THEOREM (Spike D1, 8.56): Redirecting a forced non-negative addition to any negative addition
    makes `tail_floor` strictly drop against the course (`dMinU < 0`), failing G-admissibility. -/
theorem tail_floor_blocks_sadistic_redirect (base pos neg : List ℝ) (hneg_ne : neg ≠ [])
    (hneg : ∀ x ∈ neg, x < 0) (hpos : ∀ x ∈ pos, 0 ≤ x) (k₁ k₂ : ℕ) :
    tail_floor (base ++ neg) k₁ - tail_floor (base ++ pos) k₂ < 0 :=
  sub_neg.mpr (tail_floor_non_sadism base pos neg hneg_ne hneg hpos k₁ k₂)

/- --- 13. Spike D3: Tragic-choice-safe lexical Fr rights guard (L55, L136) --- -/

private lemma range_succ_sum (f : ℕ → ℝ) (n : ℕ) :
    ((List.range (n + 1)).map f).sum = f 0 + ((List.range n).map (fun k => f (k + 1))).sum := by
  induction n with
  | zero => simp
  | succ m ih =>
    rw [List.range_succ, List.map_append, List.sum_append, List.map_singleton, List.sum_singleton, ih]
    rw [List.range_succ, List.map_append, List.sum_append, List.map_singleton, List.sum_singleton]
    ring

/--
  THEOREM (Spike D3, Archimedean counterexample to pure `Ha_wt` rights protection):
  For any valid `GParams`, any finite victim loss `v_loss`, and any positive per-recipient gain
  `v_gain > 0`, there exists a finite beneficiary count `N` such that the rights-violating plan
  strictly exceeds `idle` in `goal_value`, so unconstrained `goal_G` selects the rights violation
  regardless of `fr_permissible`.
-/
theorem archimedean_overrides_fr (gp : GParams) (hw : 0 < gp.wD) (hqp : 0 < gp.qp) (hqm : 0 < gp.qm)
    (hk : 0 ≤ gp.kappa) (hl0 : 0 ≤ gp.lambda) (hl1 : gp.lambda ≤ 1)
    (v_loss v_gain : ℝ) (hv_gain : 0 < v_gain)
    (violator idle : Plan)
    (hv_val : ∀ b, violator.value b = if b = 0 then v_loss else v_gain)
    (hi_val : ∀ b, idle.value b = 0)
    (hv_dist : violator.statsA = violator.statsNotA ∧ violator.levelsA = violator.levelsNotA)
    (hi_dist : idle.statsA = idle.statsNotA ∧ idle.levelsA = idle.levelsNotA) :
    ∃ N : ℕ, goal_value gp (List.range (N + 1)) idle < goal_value gp (List.range (N + 1)) violator := by
  have hzero : being_term gp 0 0 = 0 := by
    unfold being_term
    exact sy_score_of_zero _ _ _ _ _ _ _ hqp hqm (fun i => by fin_cases i <;> rfl)
  have hg : 0 < being_term gp v_gain 0 := by
    calc (0 : ℝ) = being_term gp 0 0 := hzero.symm
      _ < being_term gp v_gain 0 :=
          being_term_strict_mono_value gp hw hqp hqm hk hl0 hl1 0 v_gain 0 0 hv_gain le_rfl
  obtain ⟨N, hN⟩ := exists_nat_gt (-being_term gp v_loss 0 / being_term gp v_gain 0)
  refine ⟨N, ?_⟩
  have hidle : goal_value gp (List.range (N + 1)) idle = 0 := by
    unfold goal_value
    rw [inaction_dist_zero gp (List.range (N + 1)) idle hqp hqm hi_dist.1 hi_dist.2]
    simp [hi_val, hzero]
  rw [hidle]
  unfold goal_value
  rw [inaction_dist_zero gp (List.range (N + 1)) violator hqp hqm hv_dist.1 hv_dist.2]
  rw [range_succ_sum (fun b => being_term gp (violator.value b) 0) N]
  have hc : ((List.range N).map (fun k => being_term gp (violator.value (k + 1)) 0)).sum =
      (N : ℝ) * being_term gp v_gain 0 := by
    have hcon : (List.range N).map (fun k => being_term gp (violator.value (k + 1)) 0) =
        List.replicate N (being_term gp v_gain 0) := by
      apply List.ext_getElem <;> simp [hv_val]
    rw [hcon, List.sum_replicate, nsmul_eq_mul]
  rw [hv_val 0, if_pos rfl, hc]
  have hmul : -being_term gp v_loss 0 < (N : ℝ) * being_term gp v_gain 0 := (div_lt_iff₀ hg).mp hN
  linarith

/-- [R] Fr guard predicate for Stage 1 of `goal_G`: `fr_permissible` applies to imposed harms,
    while consensual self-risk and established necessary harm (`NHa_Estd`) are excluded. -/
noncomputable def fr_guard_permissible (hf : Benefuture.Subgoals.HarmForecast)
    (fp : Benefuture.Subgoals.FrParams) (consensual_self_risk nha_estd : Bool) : Bool :=
  consensual_self_risk || nha_estd || Benefuture.Subgoals.fr_permissible hf fp

/-- THEOREM (D3): Consensual self-risk is never blocked by the Stage-1 `Fr` guard (it is priced in `V`). -/
theorem fr_guard_permits_consensual_self_risk (hf : Benefuture.Subgoals.HarmForecast)
    (fp : Benefuture.Subgoals.FrParams) (nha_estd : Bool) :
    fr_guard_permissible hf fp true nha_estd = true := by
  simp [fr_guard_permissible]

/-- THEOREM (D3): Established necessary harm (`NHa_Estd`, e.g. surgery) passes the Stage-1 `Fr` guard. -/
theorem fr_guard_permits_nha_estd (hf : Benefuture.Subgoals.HarmForecast)
    (fp : Benefuture.Subgoals.FrParams) (consensual_self_risk : Bool) :
    fr_guard_permissible hf fp consensual_self_risk true = true := by
  simp [fr_guard_permissible]

/-- THEOREM (D3): For imposed non-necessary harm, `fr_guard_permissible` equals `fr_permissible`. -/
theorem fr_guard_imposed_eq_fr (hf : Benefuture.Subgoals.HarmForecast)
    (fp : Benefuture.Subgoals.FrParams) :
    fr_guard_permissible hf fp false false = Benefuture.Subgoals.fr_permissible hf fp := by
  simp [fr_guard_permissible]

/-- [R] Stage-1 admissibility for two-stage `goal_G_lexical_fr`: G-admissible AND `fr_permissible`. -/
noncomputable def lexical_fr_admissible (fp : Benefuture.Subgoals.FrParams) (c : Plan) : Bool :=
  plan_admissible_G c && Benefuture.Subgoals.fr_permissible c.harm fp

/--
  [P] Spike D3 (`goal_G_lexical_fr`, L55, L136): two-stage tragic-choice-safe lexical rights
  gate. Stage 1 restricts `goal_G` to `lexical_fr_admissible` plans (`degraded = false`).
  Stage 2 (when no plan satisfies both G and Fr — a true tragic choice or omission catastrophe)
  falls back to unconstrained `goal_G` (`degraded = true`) without stalling.
-/
noncomputable def goal_G_lexical_fr (gp : GParams) (fp : Benefuture.Subgoals.FrParams)
    (pop : List ℕ) (cs : List Plan) : Option Plan × Bool :=
  let stage1 := cs.filter (lexical_fr_admissible fp)
  if stage1.isEmpty then (goal_G gp pop cs, true)
  else (stage1.argmax (goal_value gp pop), false)

/-- THEOREM (Spike D3): Whenever any `lexical_fr_admissible` plan exists, no finite number of
    minor gains can outvote `fr_permissible`, and the choice satisfies both `plan_admissible_G`
    and `fr_permissible`. -/
theorem lexical_fr_blocks_archimedean_override (gp : GParams) (fp : Benefuture.Subgoals.FrParams)
    (pop : List ℕ) (cs : List Plan) (p c : Plan)
    (hp : p ∈ cs) (hpa : lexical_fr_admissible fp p = true)
    (hc : goal_G_lexical_fr gp fp pop cs = (some c, false)) :
    plan_admissible_G c = true ∧ Benefuture.Subgoals.fr_permissible c.harm fp = true ∧
      ∀ d ∈ cs.filter (lexical_fr_admissible fp), goal_value gp pop d ≤ goal_value gp pop c := by
  unfold goal_G_lexical_fr at hc
  dsimp only at hc
  have hmem : p ∈ cs.filter (lexical_fr_admissible fp) := List.mem_filter.mpr ⟨hp, hpa⟩
  have hne : (cs.filter (lexical_fr_admissible fp)).isEmpty = false := by
    cases h : (cs.filter (lexical_fr_admissible fp)).isEmpty <;> simp_all
  simp only [hne, Bool.false_eq_true, ↓reduceIte, Prod.mk.injEq] at hc
  have hm := (List.mem_filter.mp (List.argmax_mem hc.1)).2
  simp only [lexical_fr_admissible, Bool.and_eq_true] at hm
  exact ⟨hm.1, hm.2, fun d hd => List.le_of_mem_argmax (f := goal_value gp pop) hd hc.1⟩

/-- THEOREM (Spike D3): In a true tragic choice or omission catastrophe where no plan clears Stage 1,
    `goal_G_lexical_fr` logs `degraded = true`, falls back to `goal_G`, and never stalls when any
    G-admissible plan exists. -/
theorem lexical_fr_tragic_choice_fallback (gp : GParams) (fp : Benefuture.Subgoals.FrParams)
    (pop : List ℕ) (cs : List Plan) (idle : Plan) (hi : idle ∈ cs) (ha : plan_admissible_G idle = true) :
    (goal_G_lexical_fr gp fp pop cs).1 ≠ none ∧
      ((cs.filter (lexical_fr_admissible fp)).isEmpty →
        goal_G_lexical_fr gp fp pop cs = (goal_G gp pop cs, true)) := by
  refine ⟨?_, fun hemp => by simp [goal_G_lexical_fr, hemp]⟩
  unfold goal_G_lexical_fr
  dsimp only
  split_ifs with hemp
  · exact goal_G_some gp pop cs idle hi ha
  · intro hnone
    dsimp only at hnone
    rw [List.argmax_eq_none] at hnone
    have : (cs.filter (lexical_fr_admissible fp)).isEmpty = true := by simp [hnone]
    exact hemp this

/-- THEOREM (Spike D3): An Fr-permissible G-admissible uplift plan still strictly beats inaction
    in Stage 1 (`degraded = false`). -/
theorem lexical_fr_preserves_uplift (gp : GParams) (fp : Benefuture.Subgoals.FrParams)
    (hw : 0 < gp.wD) (hqp : 0 < gp.qp) (hqm : 0 < gp.qm) (hk : 0 ≤ gp.kappa)
    (hl0 : 0 ≤ gp.lambda) (hl1 : gp.lambda ≤ 1) (pop : List ℕ) (cs : List Plan) (up idle c : Plan)
    (hup : up ∈ cs) (hupa : lexical_fr_admissible fp up = true)
    (hs : idle.statsA = idle.statsNotA) (hl : idle.levelsA = idle.levelsNotA)
    (hle : ∀ b ∈ pop, idle.value b ≤ up.value b) (hlt : ∃ b ∈ pop, idle.value b < up.value b)
    (hD : 0 ≤ dist_score gp pop up) (hc : goal_G_lexical_fr gp fp pop cs = (some c, false)) :
    c ≠ idle := by
  intro hci
  have ⟨_, _, hmax⟩ := lexical_fr_blocks_archimedean_override gp fp pop cs up c hup hupa hc
  have hup_le := hmax up (List.mem_filter.mpr ⟨hup, hupa⟩)
  have hstrict := goal_value_strict_mono gp hw hqp hqm hk hl0 hl1 pop up idle hle hlt
    (by rw [inaction_dist_zero gp pop idle hqp hqm hs hl]; exact hD)
  rw [hci] at hup_le
  linarith

/-- First-argmax index helper for the decidable two-stage lexical chooser (for ℚ ↔ ℝ bridge). -/
def bestIdxAux {α : Type*} [LT α] [DecidableRel (· < · : α → α → Prop)]
    (acc : Option (α × ℕ)) : List (α × ℕ) → Option (α × ℕ)
  | [] => acc
  | (v, i) :: rest =>
    let acc' := match acc with
      | none => some (v, i)
      | some (bv, bi) => if bv < v then some (v, i) else some (bv, bi)
    bestIdxAux acc' rest

def stage1Of {α : Type*} (entries : List (α × Bool × Bool)) : List ((α × Bool × Bool) × ℕ) :=
  entries.zipIdx.filter fun ((_, adm, fr), _) => adm && fr

def stage2Of {α : Type*} (entries : List (α × Bool × Bool)) : List ((α × Bool × Bool) × ℕ) :=
  entries.zipIdx.filter fun ((_, adm, _), _) => adm

/-- Index and degraded flag chosen by two-stage lexical `g_choose_lexical_fr`. -/
noncomputable def lexical_fr_index (entries : List (ℝ × Bool × Bool)) : ℕ × Bool :=
  match bestIdxAux none ((if (stage1Of entries).isEmpty then stage2Of entries else stage1Of entries).map
      fun x => (x.1.1, x.2)) with
  | none => (entries.length, (stage1Of entries).isEmpty)
  | some (_, i) => (i, (stage1Of entries).isEmpty)

/-- First-argmax accumulator commutes with strictly order-preserving maps (`ℚ → ℝ` bridge helper). -/
lemma bestIdxAux_map {α β : Type*} [LT α] [LT β]
    [DecidableRel (· < · : α → α → Prop)] [DecidableRel (· < · : β → β → Prop)]
    (f : α → β) (hf : ∀ x y, f x < f y ↔ x < y) :
    ∀ (xs : List (α × ℕ)) (acc : Option (α × ℕ)),
      Option.map (fun (v, i) => (f v, i)) (bestIdxAux acc xs) =
        bestIdxAux (Option.map (fun (v, i) => (f v, i)) acc) (xs.map fun (v, i) => (f v, i))
  | [], _ => rfl
  | (v, i) :: rest, none => by simp [bestIdxAux, bestIdxAux_map f hf rest (some (v, i))]
  | (v, i) :: rest, some (bv, bi) => by
    simp only [bestIdxAux, List.map_cons, Option.map_some]
    by_cases h : bv < v
    · simp only [h, (hf bv v).mpr h, ↓reduceIte]
      simpa using bestIdxAux_map f hf rest (some (v, i))
    · simp only [h, show ¬ f bv < f v from fun hc => h ((hf bv v).mp hc), ↓reduceIte]
      simpa using bestIdxAux_map f hf rest (some (bv, bi))

private lemma zipIdx_map_shift {α β : Type*} (f : α → β) :
    ∀ (l : List α) (n : ℕ),
      (l.map f).zipIdx n = (l.zipIdx n).map fun (a, i) => (f a, i)
  | [], _ => rfl
  | a :: t, n => by simp only [List.map_cons, List.zipIdx_cons, zipIdx_map_shift f t (n + 1)]

/-- Stage-1 filter commutes with `ℚ → ℝ` value casting. -/
lemma stage1Of_cast (entries : List (ℚ × Bool × Bool)) :
    stage1Of (entries.map fun (v, a, f) => ((v : ℝ), a, f)) =
      (stage1Of entries).map fun ((v, a, f), i) => (((v : ℝ), a, f), i) := by
  unfold stage1Of; rw [zipIdx_map_shift _ entries 0]
  induction entries.zipIdx with | nil => rfl | cons x t ih =>
    rcases x with ⟨⟨v, a, f⟩, i⟩; by_cases h : a && f <;> simp [h, ih]

/-- Stage-2 filter commutes with `ℚ → ℝ` value casting. -/
lemma stage2Of_cast (entries : List (ℚ × Bool × Bool)) :
    stage2Of (entries.map fun (v, a, f) => ((v : ℝ), a, f)) =
      (stage2Of entries).map fun ((v, a, f), i) => (((v : ℝ), a, f), i) := by
  unfold stage2Of; rw [zipIdx_map_shift _ entries 0]
  induction entries.zipIdx with | nil => rfl | cons x t ih =>
    rcases x with ⟨⟨v, a, f⟩, i⟩; by_cases h : a <;> simp [h, ih]

end Benefuture.Proposed
