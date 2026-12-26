/-
  Benefuture.Subgoals.Body
  The body by the month (UW16 stage 1; `BenefutureReference/Body.lean`, over the reals): no deaths from hunger while food is met,
  loss and risk that rise with the depth and length of a shortfall, forgetting that leaves what is in use, and learning lost to
  age or disuse that can be won again up to what is recorded. No rule here takes a record as an argument to change it.
-/

import Mathlib
import Benefuture.Subgoals.Education

namespace Benefuture.Subgoals

/-- Body weight as a share of usual weight, a month on (`body_weight_ref`). -/
noncomputable def bodyWeight (weight intake sens keep : ℝ) : ℝ :=
  let target := if intake < 1 then 1 - (1 - intake) / sens else 1
  target + (weight - target) * keep

/-- The extra chance of death from weight lost (`hunger_risk_ref`). -/
noncomputable def hungerRisk (loss onset scale mult : ℝ) : ℝ :=
  if onset < loss then 1 - Real.exp (-(scale * mult * (loss - onset) ^ 2)) else 0

/-- Learning lost in a month from the part open to forgetting (`fade_ref`). -/
def fade (fragile keep use : ℝ) : ℝ := (1 - use) * (1 - keep) * fragile

/-- THEOREM: fed in full at its usual weight, a being stays at it. -/
theorem fed_stays (intake sens keep : ℝ) (h : 1 ≤ intake) : bodyWeight 1 intake sens keep = 1 := by
  unfold bodyWeight
  have : ¬ intake < 1 := not_lt.mpr h
  simp [this]

/-- THEOREM: with no weight lost there is no extra chance of death. -/
theorem fed_adds_no_risk (onset scale mult : ℝ) (h : 0 ≤ onset) : hungerRisk (1 - 1) onset scale mult = 0 := by
  unfold hungerRisk
  rw [if_neg (by linarith)]

/-- THEOREM: the deeper the loss of weight, the higher the chance of death. -/
theorem risk_rises_with_loss {a b onset scale mult : ℝ} (hs : 0 ≤ scale) (hm : 0 ≤ mult) (hab : a ≤ b) :
    hungerRisk a onset scale mult ≤ hungerRisk b onset scale mult := by
  unfold hungerRisk
  by_cases ha : onset < a
  · have hb : onset < b := lt_of_lt_of_le ha hab
    rw [if_pos ha, if_pos hb]
    have h2 : (a - onset) ^ 2 ≤ (b - onset) ^ 2 := pow_le_pow_left₀ (by linarith) (by linarith) 2
    have h3 := mul_le_mul_of_nonneg_left h2 (mul_nonneg hs hm)
    have h4 := Real.exp_le_exp.mpr (neg_le_neg h3)
    linarith
  · rw [if_neg ha]
    split
    · have : -(scale * mult * (b - onset) ^ 2) ≤ 0 := neg_nonpos.mpr (mul_nonneg (mul_nonneg hs hm) (sq_nonneg _))
      have h5 := Real.exp_le_one_iff.mpr this
      linarith
    · exact le_refl 0

/-- THEOREM: while a shortfall lasts, weight never comes back up: a longer shortfall loses no less. -/
theorem weight_falls_while_short {w intake sens keep : ℝ} (hk : keep ≤ 1) (hi : intake < 1)
    (hw : 1 - (1 - intake) / sens ≤ w) : bodyWeight w intake sens keep ≤ w := by
  unfold bodyWeight
  simp only [if_pos hi]
  nlinarith [mul_le_mul_of_nonneg_left hk (sub_nonneg.mpr hw)]

/-- COUNTEREXAMPLE: a mild shortfall never kills, however long it lasts: while the share of food is at least
    `1 - sens * onset` and weight started at or above the level it settles on, no extra chance of death arises. -/
theorem mild_shortfall_never_kills {w intake sens keep onset scale mult : ℝ} (hsens : 0 < sens) (hk0 : 0 ≤ keep)
    (hi : intake < 1) (hmild : 1 - sens * onset ≤ intake) (hw : 1 - (1 - intake) / sens ≤ w) :
    hungerRisk (1 - bodyWeight w intake sens keep) onset scale mult = 0 := by
  have htarget : 1 - onset ≤ 1 - (1 - intake) / sens := by
    have : (1 - intake) / sens ≤ onset := by
      rw [div_le_iff₀ hsens]; linarith
    linarith
  have hb : 1 - (1 - intake) / sens ≤ bodyWeight w intake sens keep := by
    unfold bodyWeight
    simp only [if_pos hi]
    nlinarith [mul_nonneg (sub_nonneg.mpr hw) hk0]
  unfold hungerRisk
  rw [if_neg (by linarith)]

/-- THEOREM: what is in use is not forgotten. -/
theorem used_is_held (fragile keep : ℝ) : fade fragile keep 1 = 0 := by simp [fade]

/-- THEOREM: forgetting takes no more than what is open to it, and never adds. -/
theorem fade_bounded {fragile keep use : ℝ} (hf : 0 ≤ fragile) (hk0 : 0 ≤ keep) (hk1 : keep ≤ 1) (hu0 : 0 ≤ use)
    (hu1 : use ≤ 1) : 0 ≤ fade fragile keep use ∧ fade fragile keep use ≤ fragile := by
  unfold fade
  have a : 0 ≤ (1 - use) * (1 - keep) := mul_nonneg (by linarith) (by linarith)
  have b : (1 - use) * (1 - keep) ≤ 1 := mul_le_one₀ (by linarith) (by linarith) (by linarith)
  exact ⟨mul_nonneg a hf, by simpa using mul_le_mul_of_nonneg_right b hf⟩

/-- THEOREM: whatever age or disuse took, teaching from the record can give back: from any lower level a being learns up to
    the lower of its reach and the record, which the loss left unchanged. -/
theorem relearn_to_record {level lost reach record : ℝ} (hlost : 0 ≤ lost) (h : level ≤ min reach record) :
    levelAfter (level - lost) reach record 1 = min reach record := by
  unfold levelAfter learningGain
  split
  · ring
  · rename_i hn
    have := not_lt.mp hn
    linarith

end Benefuture.Subgoals
