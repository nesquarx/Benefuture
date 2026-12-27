/-
  Benefuture.Subgoals.Averted
  Harm averted (UW16 stage 2h; 8.251, 8.255, 8.260; `BenefutureReference/Averted.lean` and the rules it names, over the
  reals): the averter of a real hazard is paid in full, the responsible pays less than the harm would have cost, one
  signed balance a domain meets what is owed first, found staging loses, and the reward read when the averter first knew
  pays no more for waiting. The counterexamples mark the limits: paying by the size at the act, a broke stager found
  less than half the time, a ring with an accomplice, and hazards that would be averted without the reward.
-/

import Mathlib

namespace Benefuture.Subgoals

/-- The reward: a share of the expected liability (chance times harm) read when first known, less the averter's own
    causal share (`averted_reward_ref`, given the responsible is liable, no duty of the averter's own and the expected
    liability is above the significance threshold). -/
def avertedReward (share chance harm own : ℝ) : ℝ := share * (chance * harm) * (1 - own)

/-- The reward as read from the series of records, at the record of first knowledge. -/
def avertedFromRecords (chances harms : ℕ → ℝ) (known : ℕ) (share own : ℝ) : ℝ :=
  avertedReward share (chances known) (harms known) own

/-- What a being can spend of its one signed balance in a domain. -/
def avertedSpendable (balance : ℝ) : ℝ := max balance 0

/-- The part the responsible's positive balance covers, and the part the commons advances
    (`accident_contributor_ref`, `accident_admin_ref` against `avertedSpendable`). -/
def avertedCollected (reward balance : ℝ) : ℝ := min reward (avertedSpendable balance)
def avertedAdvance (reward balance : ℝ) : ℝ := reward - avertedCollected reward balance

/-- The revealer's reward (`advap_reward_ref` with no further harm prevented), less its own part of the hazard when that is
    traced (`cause_settlement_ref`), and the averter's charge on found staging (`caught_charge_ref`). -/
def stagingRevealer (reward floor : ℝ) : ℝ := reward + floor
def stagingTracedRevealer (reward floor part : ℝ) : ℝ := (1 - part) * stagingRevealer reward floor
def stagingCharge (received reward floor audit : ℝ) : ℝ := received + stagingRevealer reward floor + audit

/-- THEOREM: the averter of a real hazard is owed the whole reward, whatever the responsible can pay. -/
theorem averted_paid_in_full (reward balance : ℝ) :
    avertedCollected reward balance + avertedAdvance reward balance = reward := by
  unfold avertedAdvance; ring

/-- THEOREM: with a share below 1 the responsible pays less than the harm would have cost it. -/
theorem averted_costs_less_than_harm {share chance harm own : ℝ} (hs0 : 0 ≤ share) (hs : share < 1) (hc0 : 0 ≤ chance)
    (hc : chance ≤ 1) (hh : 0 < harm) (ho : 0 ≤ own) : avertedReward share chance harm own < harm := by
  have h1 : chance * harm ≤ harm := mul_le_of_le_one_left hh.le hc
  have h2 : share * (chance * harm) ≤ share * harm := mul_le_mul_of_nonneg_left h1 hs0
  have h3 : share * harm < harm := mul_lt_of_lt_one_left hh hs
  have h4 : avertedReward share chance harm own ≤ share * (chance * harm) :=
    mul_le_of_le_one_right (mul_nonneg hs0 (mul_nonneg hc0 hh.le)) (by linarith)
  linarith

/-- THEOREM: averting a hazard wholly one's own nets no reward. -/
theorem averted_own_hazard_nets_nothing (share chance harm : ℝ) : avertedReward share chance harm 1 = 0 := by
  simp [avertedReward]

/-- THEOREM: the reward depends only on the record of first knowledge, so what the hazard grows to later pays nothing. -/
theorem averted_waiting_pays_no_more (chances harms chances' harms' : ℕ → ℝ) (known : ℕ) (share own : ℝ)
    (hc : chances' known = chances known) (hh : harms' known = harms known) :
    avertedFromRecords chances' harms' known share own = avertedFromRecords chances harms known share own := by
  simp [avertedFromRecords, hc, hh]

/-- COUNTEREXAMPLE: paying by the hazard's size when the averter acted, rather than when it first knew, rewards
    waiting: a hazard that grows pays more to the one who watches it grow. -/
theorem averted_size_at_act_rewards_waiting :
    ∃ chances harms : ℕ → ℝ, ∃ known acted : ℕ, known < acted ∧
      avertedFromRecords chances harms known (1 / 2) 0 < avertedFromRecords chances harms acted (1 / 2) 0 := by
  refine ⟨fun _ => 1 / 2, fun n => (n : ℝ) + 1, 0, 3, by norm_num, ?_⟩
  norm_num [avertedFromRecords, avertedReward]

/-- THEOREM: a responsible that owes pays nothing now: what it owes already comes first. -/
theorem averted_owing_responsible_collects_nothing {reward balance : ℝ} (hr : 0 ≤ reward) (hb : balance ≤ 0) :
    avertedCollected reward balance = 0 := by
  unfold avertedCollected avertedSpendable
  rw [max_eq_right hb, min_eq_right hr]

/-- THEOREM: an averter that owes at least the reward has nothing to spend for it, whatever it is then charged. -/
theorem averted_owing_averter_cannot_spend {balance reward charge : ℝ} (h : balance + reward ≤ 0) (hc : 0 ≤ charge) :
    avertedSpendable (balance + reward - charge) = 0 := by
  unfold avertedSpendable
  exact max_eq_right (by linarith)

/-- THEOREM: a reward adds to what can be spent no more than itself: what is owed is met first. -/
theorem averted_reward_met_debt_first {balance reward : ℝ} (hr : 0 ≤ reward) :
    avertedSpendable (balance + reward) - avertedSpendable balance ≤ reward := by
  unfold avertedSpendable
  have : max (balance + reward) 0 ≤ max balance 0 + reward :=
    max_le (by linarith [le_max_left balance 0]) (by linarith [le_max_right balance (0 : ℝ)])
  linarith

/-- THEOREM: a pair that stages, both solvent, nets when found the loss of the revealer's reward and the audit (the
    reward is a transfer within it). -/
theorem averted_found_solvent_pair_loses {reward floor audit : ℝ} (hr : 0 ≤ reward) (hf : 0 < floor) (ha : 0 ≤ audit) :
    reward - stagingCharge reward reward floor audit < 0 := by
  unfold stagingCharge stagingRevealer; linarith

/-- THEOREM: a broke stager's pair, found with chance `p`, expects a gain exactly below `R / (2R + floor + audit)`. -/
theorem averted_broke_stager_break_even {reward floor audit p : ℝ} (hr : 0 < reward) (hf : 0 ≤ floor) (ha : 0 ≤ audit) :
    0 < (1 - p) * reward + p * (reward - stagingCharge reward reward floor audit) ↔
      p < reward / (2 * reward + floor + audit) := by
  have hd : 0 < 2 * reward + floor + audit := by linarith
  rw [lt_div_iff₀ hd]
  unfold stagingCharge stagingRevealer
  constructor <;> intro h <;> nlinarith

/-- COUNTEREXAMPLE: that bound is below one half, so staging with a broke stager stops paying before half is found out;
    just under half it already loses. -/
theorem averted_staging_stops_below_half {reward floor audit : ℝ} (hr : 0 < reward) (hfa : 0 < floor + audit) :
    reward / (2 * reward + floor + audit) < 1 / 2 := by
  have hd : 0 < 2 * reward + floor + audit := by linarith
  rw [div_lt_iff₀ hd]; linarith

/-- THEOREM: a traced part lowers the revealer's reward, and the whole part leaves nothing. -/
theorem averted_traced_revealer_paid_less {reward floor part : ℝ} (h : 0 ≤ reward + floor) (hp : 0 ≤ part) :
    stagingTracedRevealer reward floor part ≤ stagingRevealer reward floor ∧ stagingTracedRevealer reward floor 1 = 0 := by
  unfold stagingTracedRevealer stagingRevealer
  constructor
  · nlinarith [mul_nonneg hp h]
  · ring

/-- COUNTEREXAMPLE: a ring still gains from the commons: with a broke pair that returns nothing, an accomplice untraced, or
    traced but less than the whole cause, is paid something to spend. -/
theorem averted_ring_accomplice_gains {reward floor part balance : ℝ} (hr : 0 < reward) (hf : 0 ≤ floor) (hp : part < 1)
    (hb : 0 ≤ balance) : avertedSpendable balance < avertedSpendable (balance + stagingRevealer reward floor) ∧
      avertedSpendable balance < avertedSpendable (balance + stagingTracedRevealer reward floor part) := by
  have h1 : 0 < stagingRevealer reward floor := by unfold stagingRevealer; linarith
  have h2 : 0 < stagingTracedRevealer reward floor part := by
    unfold stagingTracedRevealer; exact mul_pos (by linarith) h1
  unfold avertedSpendable
  rw [max_eq_left hb, max_eq_left (by linarith), max_eq_left (by linarith)]
  constructor <;> linarith

/-- THEOREM: a hazard averted only because of the reward costs the commons no more than repairing it would have: the
    advance is at most the expected shortfall of the repair. -/
theorem averted_advance_le_repair {share chance harm balance : ℝ} (hs : share ≤ 1) (hc0 : 0 ≤ chance) (hc : chance ≤ 1)
    (hh : 0 ≤ harm) : avertedAdvance (avertedReward share chance harm 0) balance ≤
      chance * max (harm - avertedSpendable balance) 0 := by
  have hr : avertedReward share chance harm 0 = share * (chance * harm) := by simp [avertedReward]
  have ha : 0 ≤ avertedSpendable balance := le_max_right _ _
  have hrhs : 0 ≤ chance * max (harm - avertedSpendable balance) 0 := mul_nonneg hc0 (le_max_right _ _)
  unfold avertedAdvance avertedCollected
  rw [hr]
  by_cases h : share * (chance * harm) ≤ avertedSpendable balance
  · rw [min_eq_left h]; linarith
  · rw [min_eq_right (le_of_not_ge h)]
    have h1 : share * (chance * harm) ≤ chance * harm := mul_le_of_le_one_left (mul_nonneg hc0 hh) hs
    have h2 : chance * (harm - avertedSpendable balance) ≤ chance * max (harm - avertedSpendable balance) 0 :=
      mul_le_mul_of_nonneg_left (le_max_left _ _) hc0
    have h3 : chance * avertedSpendable balance ≤ avertedSpendable balance := mul_le_of_le_one_left ha hc
    nlinarith

/-- COUNTEREXAMPLE: where the hazard would be averted anyway as often, the reward costs the commons more than it saves. -/
theorem averted_commons_pays_more_if_averted_anyway :
    ∃ q₀ q₁ share chance harm : ℝ, q₀ = q₁ ∧ (1 - q₀) * (chance * harm) <
      q₁ * avertedAdvance (avertedReward share chance harm 0) 0 + (1 - q₁) * (chance * harm) := by
  refine ⟨1 / 2, 1 / 2, 1 / 2, 1 / 2, 100, rfl, ?_⟩
  norm_num [avertedAdvance, avertedCollected, avertedSpendable, avertedReward]

end Benefuture.Subgoals
