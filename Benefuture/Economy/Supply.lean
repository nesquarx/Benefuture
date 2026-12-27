/-
  Benefuture.Economy.Supply
  Everyone's basics first (pseudocode L144) and the surplus of stock and extraction capacity that resource accounting sizes
  (L83: `Surplus{Stock, Extraction}(Rc, Dn, Cause, Fractal) | MarginalΔHa↓(Held) = MarginalΔV(Used)`; 8.233, 8.234).
  Real counterparts of `BenefutureReference.Supply`.
-/

import Mathlib.Analysis.Convex.Jensen
import Benefuture.Economy.Currency

namespace Benefuture.Economy

/-- Share of basic needs met by what is available. -/
noncomputable def basics_share (available need : ℝ) : ℝ :=
  if need ≤ 0 then 1 else min 1 (available / need)

/-- Happiness lost in a month with `share` of basics unmet. -/
noncomputable def unmet_harm (share quad lin : ℝ) : ℝ :=
  quad * (max 0 (min 1 share)) ^ 2 + lin * max 0 (min 1 share)

/-- The first of the cheapest candidates: a later one replaces the choice only when strictly cheaper (`ra_pick_ref`). -/
noncomputable def ra_pick {α : Type*} (cost : α → ℝ) (start : α) (rest : List α) : α :=
  rest.foldl (fun best a => if cost a < cost best then a else best) start

theorem ra_pick_mem {α : Type*} (cost : α → ℝ) (start : α) (rest : List α) :
    ra_pick cost start rest ∈ start :: rest := by
  induction rest generalizing start with
  | nil => simp [ra_pick]
  | cons a l ih =>
    have h := ih (if cost a < cost start then a else start)
    simp only [ra_pick, List.foldl_cons] at h ⊢
    split_ifs at h ⊢ <;> simp only [List.mem_cons] at h ⊢ <;> tauto

/-- **Acceptance (8.234).** The chosen pair costs no more than any pair on the grid. -/
theorem ra_pick_le {α : Type*} (cost : α → ℝ) (start : α) (rest : List α) :
    ∀ a ∈ start :: rest, cost (ra_pick cost start rest) ≤ cost a := by
  induction rest generalizing start with
  | nil => simp [ra_pick]
  | cons b l ih =>
    intro a ha
    have h := ih (if cost b < cost start then b else start)
    have hstep : ra_pick cost start (b :: l) = ra_pick cost (if cost b < cost start then b else start) l := rfl
    rw [hstep]
    have h0 := h _ (List.mem_cons_self ..)
    rcases List.mem_cons.mp ha with rfl | ha'
    · refine le_trans h0 ?_
      split_ifs with hc
      · exact hc.le
      · exact le_rfl
    · rcases List.mem_cons.mp ha' with rfl | hl
      · refine le_trans h0 ?_
        split_ifs with hc
        · exact le_rfl
        · exact not_lt.mp hc
      · exact h a (List.mem_cons_of_mem _ hl)

/-- When nothing is strictly cheaper than the first candidate, it is kept. -/
theorem ra_pick_start {α : Type*} (cost : α → ℝ) (start : α) (rest : List α) (h : ∀ a ∈ rest, cost start ≤ cost a) :
    ra_pick cost start rest = start := by
  induction rest with
  | nil => rfl
  | cons b l ih =>
    have hb : ¬ cost b < cost start := not_lt.mpr (h b (List.mem_cons_self ..))
    have hstep : ra_pick cost start (b :: l) = ra_pick cost start l := by
      simp [ra_pick, hb]
    rw [hstep]
    exact ih (fun a ha => h a (List.mem_cons_of_mem _ ha))

/--
  **The clause `MarginalΔHa↓(Held) = MarginalΔV(Used)` on a grid.** Where cost is harm left plus the value of holding, moving
  from the chosen pair to any other on the grid prevents no more harm than it adds in holding cost. With a larger pair: one
  step more prevents no more than it costs. With a smaller one: the harm it would add is at least what it saves.
-/
theorem ra_pick_marginal {α : Type*} (harm hold : α → ℝ) (start : α) (rest : List α) (q : α) (hq : q ∈ start :: rest) :
    harm (ra_pick (fun a => harm a + hold a) start rest) - harm q ≤
      hold q - hold (ra_pick (fun a => harm a + hold a) start rest) := by
  have h := ra_pick_le (fun a => harm a + hold a) start rest q hq
  linarith

/-- Monthly cost of holding store `S` and capacity `e` over recorded losses `(share, months)` (`ra_cost_ref`), given each
    loss's harm left and store used. -/
noncomputable def ra_cost (losses : List (ℝ × ℝ)) (left used : ℝ × ℝ → ℝ → ℝ → ℝ)
    (recordMonths v upkeep idle horizon S e : ℝ) : ℝ :=
  (1 / recordMonths) * (losses.map (fun l => left l S e)).sum
    + v * (upkeep * S + (1 / recordMonths) * (losses.map (fun l => used l S e)).sum + S / horizon)
    + v * idle * e

/-- **Acceptance.** No recorded loss means no reserve: holding nothing, the first candidate, is kept. -/
theorem ra_no_loss_no_reserve (left used : ℝ × ℝ → ℝ → ℝ → ℝ) (recordMonths v upkeep idle horizon : ℝ)
    (hv : 0 ≤ v) (hu : 0 ≤ upkeep) (hk : 0 ≤ idle) (hh : 0 ≤ horizon)
    (rest : List (ℝ × ℝ)) (hrest : ∀ p ∈ rest, 0 ≤ p.1 ∧ 0 ≤ p.2) :
    ra_pick (fun p => ra_cost [] left used recordMonths v upkeep idle horizon p.1 p.2) (0, 0) rest = (0, 0) := by
  apply ra_pick_start
  intro p hp
  obtain ⟨hS, he⟩ := hrest p hp
  have h1 : 0 ≤ v * (upkeep * p.1 + p.1 / horizon) :=
    mul_nonneg hv (add_nonneg (mul_nonneg hu hS) (div_nonneg hS hh))
  have h2 : 0 ≤ v * idle * p.2 := mul_nonneg (mul_nonneg hv hk) he
  simp only [ra_cost, List.map_nil, List.sum_nil, mul_zero, zero_add, add_zero, zero_div]
  linarith

/-- **Acceptance.** For a convex harm, sharing a shortage equally hurts no more in total than any other split. -/
theorem equal_shortage_least_harm {ι : Type*} (s : Finset ι) (hs : s.Nonempty) (f : ℝ → ℝ) (D : Set ℝ)
    (hf : ConvexOn ℝ D f) (m : ι → ℝ) (hm : ∀ i ∈ s, m i ∈ D) :
    (s.card : ℝ) * f ((∑ i ∈ s, m i) / s.card) ≤ ∑ i ∈ s, f (m i) := by
  have hn : (0 : ℝ) < s.card := by exact_mod_cast Finset.card_pos.mpr hs
  have h := hf.map_sum_le (t := s) (w := fun _ => (1 : ℝ) / s.card) (p := m)
    (fun _ _ => by positivity) (by simp [Finset.sum_const, hn.ne']) hm
  simp only [smul_eq_mul, ← Finset.mul_sum] at h
  rw [one_div_mul_eq_div, one_div_mul_eq_div] at h
  have := mul_le_mul_of_nonneg_left h hn.le
  rwa [mul_div_cancel₀ _ hn.ne'] at this

/-- **Counterexample (8.234).** The reserve as built (need × event rate × horizon) is smaller than one event's need whenever
    fewer than one event is expected over the horizon. -/
theorem ra_commons_reserve_below_one_event (need rate horizon : ℝ)
    (hn : 0 < need) (hr : 0 ≤ rate) (hh : 0 ≤ horizon) (hfew : rate * horizon < 1) :
    ra_commons_reserve need rate horizon < need := by
  unfold ra_commons_reserve
  rw [max_eq_right hn.le, max_eq_right hr, max_eq_right hh, mul_assoc]
  calc need * (rate * horizon) < need * 1 := mul_lt_mul_of_pos_left hfew hn
    _ = need := mul_one _

/-- What an audit shows a report left out, beyond the measurement's noise (`false_supply_ref`; 8.82). -/
noncomputable def false_supply (reported measured sigma z : ℝ) : ℝ :=
  if measured - reported > z * Real.sqrt 2 * sigma * measured then measured - reported else 0

/-- Help wrongly drawn in a month (`wrongly_drawn_ref`). -/
noncomputable def wrongly_drawn (help correction : ℝ) : ℝ := max 0 (min help correction)

/-- **Acceptance.** A report within the measurement's noise of what is measured is not a false one. -/
theorem false_supply_honest (reported measured sigma z : ℝ) (h : measured - reported ≤ z * Real.sqrt 2 * sigma * measured) :
    false_supply reported measured sigma z = 0 := by
  simp [false_supply, not_lt.mpr h]

/-- **Acceptance.** No more is charged as wrongly drawn than was drawn. -/
theorem wrongly_drawn_le_help (help correction : ℝ) (h : 0 ≤ help) : wrongly_drawn help correction ≤ help :=
  max_le h (min_le_left _ _)

/-- **Acceptance (8.76).** A false report that is found, with all it drew charged back and the audit, gains nothing. -/
theorem found_false_report_no_gain (drawn audit : ℝ) (ha : 0 ≤ audit) : drawn - (drawn + max 0 audit) ≤ 0 := by
  rw [max_eq_right ha]; linarith

/-- **Counterexample.** A false report found only with probability `a` still pays in expectation when the audit it may cost is
    small against what it draws: charging back what was drawn does not deter a lie that is rarely found. -/
theorem rarely_found_report_pays (drawn audit a : ℝ) (h : a * (drawn + audit) < drawn) : 0 < drawn - a * (drawn + audit) := by
  linarith

end Benefuture.Economy
