/-
  BenefutureReference.Population
  Computable reference for population change (M7): the value of a life a plan ends or saves
  (author ruling 8.47, [P] reading), and births (author ruling 8.52, [P] reading): the level a
  newborn counts at in G's floors and the escrow its causers post. The long-term window, the
  breakthrough scale, the optimistic quantile, the confidence threshold, the dependency window and
  the baseline are governed thresholds.
-/

import BenefutureReference.Goal

namespace BenefutureReference

/-- A life's foreclosed future over the long-term window (8.47 [P]; L70, the self over `Ha_lt`):
    the understanding and happiness the being holds, plus the growth its models predict for it over
    `window` steps. Levels below zero and negative growth count as nothing foreclosed. -/
def foreclosed_ref (u h growthU growthH window : Float) : Float :=
  max 0 u + max 0 h + max 0 window * (max 0 growthU + max 0 growthH)

/-- Value on a being whose life a plan ends or, against not acting, saves (8.47 [P]; L61, the
    irreparable tier; L73): its foreclosed future, weighted by the irreparable tier's priority and the
    breakthrough scale. A life saved is irreparable harm prevented and counts as much as a life ended,
    so redirecting harm so that fewer die is preferred (the standard trolley rules); ordinary gains,
    valued by V at their own size, outweigh a death only past `scale` times its weighted foreclosed
    future (a breakthrough-scale gain). -/
def life_value_ref (foreclosed tierWeight scale : Float) (saved : Bool) : Float :=
  (if saved then 1.0 else -1.0) * max 0 scale * max 0 tierWeight * max 0 foreclosed

/-- The optimistic average of a model pool's predictions (8.52 [P]): the mean of the predictions at or
    above the pool's lower q-quantile (`floor_quantile_ref`). q = 0 is the plain mean, q = 1 the most
    optimistic prediction. 0 for an empty pool. -/
def optimistic_average_ref (preds : Array Float) (q : Float) : Float :=
  if preds.size == 0 then 0.0
  else
    let cut := floor_quantile_ref preds q
    let top := preds.filter (· ≥ cut)
    top.foldl (· + ·) 0.0 / top.size.toFloat

/-- The level a newborn counts at in G's floors (8.52 [P]): the pool's optimistic average when the
    pool's confidence reaches `threshold`, else its initial level (a fresh low). -/
def birth_level_ref (preds : Array Float) (q confidence threshold initial : Float) : Float :=
  if confidence ≥ threshold then optimistic_average_ref preds q else initial

/-- Shortfall of a trajectory below a baseline: Σ max(0, baseline − level). -/
def shortfall_ref (levels : Array Float) (baseline : Float) : Float :=
  levels.foldl (fun acc x => acc + max 0 (baseline - x)) 0.0

/-- The trajectory a prediction implies over the dependency window: from the initial level, linearly,
    reaching the predicted level at step `window`; one level per step. -/
def birth_trajectory_ref (initial predicted : Float) (window : Nat) : Array Float :=
  (List.range window).toArray.map fun t =>
    initial + (predicted - initial) * (t + 1).toFloat / window.toFloat

/-- The birth escrow (8.52 [P]), posted by those causing the birth: the predicted shortfall below the
    baseline over the dependency window, along the trajectory from the initial level to the predicted
    one. It settles against the measured shortfall like any escrow (`settlement_ref`). -/
def birth_escrow_ref (initial predicted : Float) (window : Nat) (baseline : Float) : Float :=
  shortfall_ref (birth_trajectory_ref initial predicted window) baseline

/-- Per-period income a child needs to reach the average adult's understanding and happiness by the end of
    its window (author ruling 8.167b [P]): `cost` per unit of level times the projected shortfall below the
    targets (a surplus in one does not offset a shortfall in the other), spread over the `remaining`
    periods. `0` when no period remains. -/
def baseline_required_ref (cost target_u target_h proj_u proj_h : Float) (remaining : Nat) : Float :=
  if remaining == 0 then 0.0
  else cost * (max 0 (target_u - proj_u) + max 0 (target_h - proj_h)) / remaining.toFloat

/-- Baseline income at birth (8.167b [P]): the child is expected to need the full cost, so nothing is
    projected yet and the whole window remains. -/
def newborn_baseline_ref (cost target_u target_h : Float) (window : Nat) : Float :=
  baseline_required_ref cost target_u target_h 0.0 0.0 window

/-- Refinement of the baseline as the child grows (8.167b [P], predict-measure-adapt 8.134): the income
    moves by `rate` of the way to what the measured trajectory now requires (a shortfall raises it, a
    surplus lowers it), bounded to `[0, cap]`. -/
def baseline_refine_ref (current required rate cap : Float) : Float :=
  min cap (max 0 (current + rate * (required - current)))

/-- Accrued birth escrow over the first `elapsed` steps of the dependency window (8.54 [P]): the
    predicted shortfall along `birth_trajectory_ref` for steps `1..min elapsed window`. Equals `0` at
    `elapsed = 0` and equals `birth_escrow_ref` when `elapsed ≥ window`. -/
def birth_accrued_escrow_ref (initial predicted : Float) (window elapsed : Nat) (baseline : Float) : Float :=
  shortfall_ref ((birth_trajectory_ref initial predicted window).extract 0 (min elapsed window)) baseline

/-- Unsettled (pending) escrow deficit accrued during dependency (8.54 [P]): the excess of measured
    shortfall so far over the accrued escrow covering those elapsed steps. Feeds into the causer's
    ratchet ledger before settlement so over-optimistic first-window births cannot dodge the ratchet. -/
def pending_escrow_loss_ref (measuredSoFar accruedEscrow : Float) : Float :=
  max 0.0 (measuredSoFar - accruedEscrow)

def accession_admissible_ref (dScope dMinU dMinH dMaxU : Float) (existingDeltaU existingDeltaH : Array Float) : Bool :=
  dScope >= 0.0 && dMinU >= 0.0 && dMinH >= 0.0 && dMaxU >= 0.0 && (List.range (min existingDeltaU.size existingDeltaH.size)).all (fun i => existingDeltaU[i]! >= 0.0 && existingDeltaH[i]! >= 0.0)

/-- Graded personhood across cognitive & social capacity dimensions (L71; `PersonhoodCapacities`),
    each clamped to `[0, 1]`. Returns their mean in `[0, 1]`, or `0.0` when no capacities exist
    (e.g., non-sophont sentient beings). -/
def personhood_ref (capacities : Array Float) : Float :=
  if capacities.size == 0 then 0.0
  else
    let clamp01 (x : Float) : Float := if x <= 0.0 then 0.0 else if x >= 1.0 then 1.0 else x
    let total := capacities.foldl (fun acc x => acc + clamp01 x) 0.0
    total / capacities.size.toFloat

/-- Base vote weight for a sentient being (ruling 8.35.5; 8.34): non-sophonts hold moral
    standing in U/H/harm (`G`, `V`) but zero base vote; sophonts scale linearly with graded
    personhood and are divided by `forkShare` across identity forks (`fork_split_ref`). -/
def base_vote_ref (baseVote personhood : Float) (sophont : Bool) (forkShare : Float) : Float :=
  if !sophont then 0.0
  else
    let clamp01 (x : Float) : Float := if x <= 0.0 then 0.0 else if x >= 1.0 then 1.0 else x
    let b := if baseVote > 0.0 then baseVote else 0.0
    b * clamp01 personhood * clamp01 forkShare

/-- Personhood of a being `age` steps after its birth (8.186 (4) [R]): it starts at the minimum `minP`
    and rises linearly to full personhood at `maturity`; from then on (or with no maturation) it is 1.
    A graded value in `[0, 1]`, the argument `base_vote_ref` scales a sophont's base vote by. -/
def newborn_personhood_ref (minP : Float) (age maturity : Nat) : Float :=
  let m := if minP <= 0.0 then 0.0 else if minP >= 1.0 then 1.0 else minP
  if maturity == 0 || age >= maturity then 1.0
  else m + (1.0 - m) * age.toFloat / maturity.toFloat

/-- Base vote of a newborn sophont `age` steps old: `base_vote_ref` at its graded newborn personhood. -/
def newborn_base_vote_ref (baseVote minP : Float) (age maturity : Nat) (forkShare : Float) : Float :=
  base_vote_ref baseVote (newborn_personhood_ref minP age maturity) true forkShare

/-- Standing of a record in `[0, 1]` (privacy tiers, 8.186 (3) [R]): its gains over its gains and losses
    (relevance-weighted, never negative); a record with nothing in it stands at 0, the lowest tier. -/
def record_standing_ref (gain loss : Float) : Float :=
  let g := if gain <= 0.0 then 0.0 else gain
  let l := if loss <= 0.0 then 0.0 else loss
  if g + l <= 0.0 then 0.0 else g / (g + l)

/-- Access tier of a reader to measurements (privacy as access tiers, 8.186 (3) [R]): `1 +` the longest
    prefix of the ascending governed `thresholds` its `standing` reaches, so tier 1 is the lowest.
    Standing comes from the reader's own measured record, never from currency or payment: access cannot
    be bought, only earned and lost. -/
def access_tier_ref (standing : Float) (thresholds : Array Float) : Nat :=
  1 + (thresholds.foldl (fun (acc : Nat × Bool) th =>
        if acc.2 && standing >= th then (acc.1 + 1, true) else (acc.1, false)) (0, true)).1

/-- Standard deviation of the noise a tier-`tier` reader's view of measurements carries (tier 1 first;
    a tier past the list takes the last, a negative entry reads as 0, an empty list as exact). -/
def tier_view_sigma_ref (sigmas : Array Float) (tier : Nat) : Float :=
  if sigmas.size == 0 then 0.0
  else
    let v := sigmas[(if tier == 0 then 0 else min (tier - 1) (sigmas.size - 1))]!
    if v <= 0.0 then 0.0 else v

/-- Split of a dependency stage's measured residual, realised less predicted growth (8.216 [R],
    8.217 [P]), with gains and harms never netted across parts (8.215): the causer's conduct is the
    estimated effect of a unit care deficit (`slope`, non-positive where care matters) times the
    measured `deficit` (negative where care exceeded the need), counted only when the effect is
    established (`slopeKnown`); the child's makeup earns a surplus only when its own excess is clear
    (`excessClear`), never more than what conduct leaves; the rest is unattributed, charged to nobody
    and minted to nobody. Returns `#[conduct, earned, unattributed]`, summing to `residual`. -/
def birth_split_ref (residual deficit slope excess : Float) (slopeKnown excessClear : Bool) : Array Float :=
  let conduct := if slopeKnown then slope * deficit else 0.0
  let rest := residual - conduct
  let earned := if excessClear then max 0.0 (min excess rest) else 0.0
  #[conduct, earned, rest - earned]

end BenefutureReference
