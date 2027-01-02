/-
  Benefuture.Subgoals.Trials
  Trials the commons funds outside a proven model (8.257, 8.258; `BenefutureReference/Trials.lean` over the reals, the
  bounds of harm and benefit given): harm is read before benefit, nothing opens until harm is shown within what the stage
  tolerates, and what one hypothesis can draw does not depend on how many proposals carry it. The counterexamples show
  what reading benefit first, and reading proposals by name, would allow.
-/

import Mathlib

namespace Benefuture.Subgoals

inductive TrialVerdict | stop | goOn | next
  deriving DecidableEq

open Classical in
/-- `harmLo`, `harmHi` and `gainLo`, `gainHi`: what the record shows at its bar; `tol` the harm tolerated, `least` the good
    worth its cost (`trial_verdict_ref` once the record has its minimum size). -/
noncomputable def trialVerdict (harmLo harmHi tol : ℝ) (askBenefit : Prop) (gainLo gainHi least : ℝ) : TrialVerdict :=
  if tol < harmLo then .stop
  else if ¬askBenefit then (if harmHi ≤ tol then .next else .goOn)
  else if gainHi < least then .stop
  else if harmHi ≤ tol ∧ least < gainLo then .next
  else .goOn

/-- THEOREM: shown harm stops a trial whatever good it does. -/
theorem trial_harm_stops {harmLo harmHi tol gainLo gainHi least : ℝ} {ask : Prop} (h : tol < harmLo) :
    trialVerdict harmLo harmHi tol ask gainLo gainHi least = .stop := by
  simp [trialVerdict, h]

/-- THEOREM: the next stage opens only when harm is shown to be within what this one tolerates. -/
theorem trial_next_needs_safety {harmLo harmHi tol gainLo gainHi least : ℝ} {ask : Prop}
    (h : trialVerdict harmLo harmHi tol ask gainLo gainHi least = .next) : harmHi ≤ tol := by
  unfold trialVerdict at h
  split_ifs at h <;> simp_all

/-- THEOREM: a stage that asks whether it works opens the next only for good shown to be worth its cost. -/
theorem trial_next_needs_benefit {harmLo harmHi tol gainLo gainHi least : ℝ}
    (h : trialVerdict harmLo harmHi tol True gainLo gainHi least = .next) : least < gainLo := by
  unfold trialVerdict at h
  split_ifs at h <;> simp_all

/-- COUNTEREXAMPLE: reading benefit first would open the next stage for something shown to harm beyond what is tolerated. -/
theorem trial_benefit_first_passes_harm : ∃ harmLo tol gainLo least : ℝ, tol < harmLo ∧ least < gainLo :=
  ⟨1 / 5, 1 / 20, 1, 0, by norm_num, by norm_num⟩

/-- What `k` proposals of one hypothesis draw under a cap read by the hypothesis, and by the proposal's name. -/
def drawnByThing (cap : ℝ) (k : ℕ) : ℝ := if k = 0 then 0 else cap
def drawnByName (cap : ℝ) (k : ℕ) : ℝ := k * cap

/-- THEOREM: with the cap read by the hypothesis, splitting it into more proposals draws no more. -/
theorem trial_split_draws_no_more {cap : ℝ} {k : ℕ} (hk : k ≠ 0) : drawnByThing cap k = drawnByThing cap 1 := by
  simp [drawnByThing, hk]

/-- COUNTEREXAMPLE: with the cap read by name, every further proposal draws another trial's worth. -/
theorem trial_names_multiply {cap : ℝ} (hc : 0 < cap) {k : ℕ} (hk : 1 < k) : drawnByName cap 1 < drawnByName cap k := by
  unfold drawnByName
  have : (1 : ℝ) < k := by exact_mod_cast hk
  simpa using lt_mul_of_one_lt_left hc this

/-- What a claim `c` leaves unmet by a commons that holds `s`. -/
noncomputable def claimGap (c s : ℝ) : ℝ := max (c - s) 0

/-- What `spend` is worth kept, for one claim on record (`commons_kept_ref`, 8.295): itself and what would go unmet without it. -/
noncomputable def commonsKept (c held spend w : ℝ) : ℝ := spend + w * (claimGap c (held - spend) - claimGap c held)

/-- THEOREM: money kept is worth at least itself. -/
theorem kept_at_least_itself {c held spend w : ℝ} (hs : 0 ≤ spend) (hw : 0 ≤ w) : spend ≤ commonsKept c held spend w := by
  have : claimGap c held ≤ claimGap c (held - spend) := max_le_max (by linarith) le_rfl
  have := mul_nonneg hw (sub_nonneg.mpr this)
  unfold commonsKept; linarith

/-- THEOREM: the less the commons holds, the more the same money is worth kept, so trials stop first as it thins. -/
theorem kept_worth_rises_as_commons_thins {c held held' spend w : ℝ} (hs : 0 ≤ spend) (hw : 0 ≤ w) (h : held' ≤ held) :
    commonsKept c held spend w ≤ commonsKept c held' spend w := by
  have : claimGap c (held - spend) - claimGap c held ≤ claimGap c (held' - spend) - claimGap c held' := by
    unfold claimGap
    rcases max_cases (c - (held - spend)) 0 with ⟨h1, _⟩ | ⟨h1, _⟩ <;> rcases max_cases (c - held) 0 with ⟨h2, _⟩ | ⟨h2, _⟩ <;>
      rcases max_cases (c - (held' - spend)) 0 with ⟨h3, _⟩ | ⟨h3, _⟩ <;> rcases max_cases (c - held') 0 with ⟨h4, _⟩ | ⟨h4, _⟩ <;>
      rw [h1, h2, h3, h4] <;> linarith
  have := mul_le_mul_of_nonneg_left this hw
  unfold commonsKept; linarith

/-- COUNTEREXAMPLE: a fixed share of income is the same whatever is claimed, so it funds a trial whose money is worth more kept. -/
theorem fixed_cap_ignores_claims : ∃ brings c held spend w : ℝ, spend < brings ∧ brings < commonsKept c held spend w :=
  ⟨2, 1, 1, 1, 10, by norm_num, by norm_num [commonsKept, claimGap]⟩

end Benefuture.Subgoals
