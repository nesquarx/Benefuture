/-
  Benefuture.Subgoals.Education
  One rule for every kind of learning (pseudocode Education, L131; author rulings, BACKPROPAGATION 8.232, 8.235): a being closes a
  share of the gap between its level and the lower of its own reach and what the source can teach. The same rule as
  `BenefutureReference.learning_gain_ref`, over the reals. Teaching raises the learner and never the peak; research can.
-/

import Mathlib

namespace Benefuture.Subgoals

/-- The learning rule over the reals. -/
noncomputable def learningGain (level reach source share : ℝ) : ℝ :=
  if level < min reach source then share * (min reach source - level) else 0

/-- The level after learning from one source. -/
noncomputable def levelAfter (level reach source share : ℝ) : ℝ := level + learningGain level reach source share

/-- How much more a lasting change counts than one that keeps `keep` of itself each step, over `steps` steps. -/
noncomputable def lastingWeight (keep : ℝ) (steps : ℕ) : ℝ := steps / ∑ i ∈ Finset.range steps, keep ^ i

/-- THEOREM: learning never takes understanding away. -/
theorem learning_gain_nonneg (level reach source share : ℝ) (hs : 0 ≤ share) : 0 ≤ learningGain level reach source share := by
  unfold learningGain
  split
  · exact mul_nonneg hs (by linarith)
  · exact le_refl 0

/-- THEOREM: a pupil ends no higher than the higher of its own level and what the source can teach: capped by the teacher. -/
theorem learning_capped_by_source (level reach source share : ℝ) (hs1 : share ≤ 1) :
    levelAfter level reach source share ≤ max level source := by
  unfold levelAfter learningGain
  split
  · rename_i h
    have h1 : share * (min reach source - level) ≤ 1 * (min reach source - level) :=
      mul_le_mul_of_nonneg_right hs1 (by linarith)
    have h2 := min_le_right reach source
    have h3 := le_max_right level source
    linarith
  · simp

/-- THEOREM: a pupil ends no higher than the higher of its own level and its own reach. -/
theorem learning_capped_by_reach (level reach source share : ℝ) (hs1 : share ≤ 1) :
    levelAfter level reach source share ≤ max level reach := by
  unfold levelAfter learningGain
  split
  · rename_i h
    have h1 : share * (min reach source - level) ≤ 1 * (min reach source - level) :=
      mul_le_mul_of_nonneg_right hs1 (by linarith)
    have h2 := min_le_left reach source
    have h3 := le_max_right level reach
    linarith
  · simp

/-- THEOREM: teaching never moves the peak: if every level and every source is at most `P`, so is every level afterwards,
    whatever each being's reach and share. -/
theorem teaching_never_passes_peak {ι : Type*} (level reach source share : ι → ℝ) (P : ℝ)
    (hl : ∀ i, level i ≤ P) (hsrc : ∀ i, source i ≤ P) (hs1 : ∀ i, share i ≤ 1) :
    ∀ i, levelAfter (level i) (reach i) (source i) (share i) ≤ P := fun i =>
  le_trans (learning_capped_by_source _ _ _ _ (hs1 i)) (max_le (hl i) (hsrc i))

/-- THEOREM: a pupil below both its reach and its source strictly gains from any positive share. -/
theorem learning_strict_gain (level reach source share : ℝ) (hs : 0 < share) (hr : level < reach) (hsrc : level < source) :
    level < levelAfter level reach source share := by
  have h : level < min reach source := lt_min hr hsrc
  unfold levelAfter learningGain
  rw [if_pos h]
  have := mul_pos hs (sub_pos.mpr h)
  linarith

/-- THEOREM: understanding is shared, not moved: a lesson changes the pupil and leaves the teacher as it was. -/
theorem teacher_unchanged {ι : Type*} [DecidableEq ι] (level : ι → ℝ) (pupil teacher : ι) (h : teacher ≠ pupil) (reach share : ℝ) :
    Function.update level pupil (levelAfter (level pupil) reach (level teacher) share) teacher = level teacher :=
  Function.update_of_ne h _ _

/-- THEOREM: if no holder that continues loses understanding, the records do not fall, and a new peak is read over the holders
    after, a fall of the peak means a holder who was above the new peak has left. `before` and `after` are levels, `stays` the
    holders who continue; the peak is the higher of the best holder and the records. -/
theorem peak_falls_only_if_holder_left {ι : Type*} (before after : ι → ℝ) (stays : ι → Prop) (recB recA P Q : ℝ)
    (_hP : ∀ i, before i ≤ P) (hPat : (∃ i, before i = P) ∨ recB = P) (hQ : ∀ i, stays i → after i ≤ Q) (hrQ : recA ≤ Q)
    (hkeep : ∀ i, stays i → before i ≤ after i) (hrec : recB ≤ recA) (hfall : Q < P) :
    ∃ i, before i = P ∧ ¬ stays i := by
  rcases hPat with ⟨i, hi⟩ | hr
  · refine ⟨i, hi, fun hs => ?_⟩
    have h1 := hkeep i hs
    have h2 := hQ i hs
    linarith
  · linarith

/-- THEOREM: no loss, no fall: if the records do not fall and every holder continues without loss, the peak does not fall. -/
theorem no_loss_no_peak_fall {ι : Type*} (before after : ι → ℝ) (recB recA P Q : ℝ)
    (hPat : (∃ i, before i = P) ∨ recB = P) (hQ : ∀ i, after i ≤ Q) (hrQ : recA ≤ Q)
    (hkeep : ∀ i, before i ≤ after i) (hrec : recB ≤ recA) : P ≤ Q := by
  rcases hPat with ⟨i, hi⟩ | hr
  · have h1 := hkeep i
    have h2 := hQ i
    linarith
  · linarith

/-- THEOREM: a change that lasts counts at least as much as one that fades. -/
theorem lasting_weight_ge_one (keep : ℝ) (steps : ℕ) (hk : 0 ≤ keep) (hk1 : keep ≤ 1) (hn : 1 ≤ steps) :
    1 ≤ lastingWeight keep steps := by
  have hpos : 0 < ∑ i ∈ Finset.range steps, keep ^ i := by
    have h0 : (0 : ℕ) ∈ Finset.range steps := Finset.mem_range.mpr (by omega)
    have := Finset.single_le_sum (f := fun i => keep ^ i) (fun i _ => pow_nonneg hk i) h0
    simp only [pow_zero] at this
    linarith
  have hle : ∑ i ∈ Finset.range steps, keep ^ i ≤ steps := by
    calc ∑ i ∈ Finset.range steps, keep ^ i ≤ ∑ _i ∈ Finset.range steps, (1 : ℝ) :=
          Finset.sum_le_sum (fun i _ => pow_le_one₀ hk hk1)
      _ = steps := by simp
  unfold lastingWeight
  rw [le_div_iff₀ hpos]
  linarith

/-- COUNTEREXAMPLE: research is not capped. A find added to the records passes the old peak. -/
theorem research_find_passes_peak (P find : ℝ) (hf : 0 < find) : P < max P (P + find) := by
  rw [max_eq_right (by linarith)]
  linarith

/-- COUNTEREXAMPLE: a rule with the same gain whatever the level (today's ordinary work) moves the peak with nobody
    researching: the best holder gains as much as anyone. -/
theorem fixed_gain_moves_peak {ι : Type*} (level : ι → ℝ) (gain P : ℝ) (best : ι) (hb : level best = P) (hg : 0 < gain) :
    ∃ i, P < level i + gain := ⟨best, by linarith⟩

end Benefuture.Subgoals
