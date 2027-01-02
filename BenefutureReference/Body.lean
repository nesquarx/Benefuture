/-
  BenefutureReference.Body
  The body by the month (UW16 stage 1; `sim/src/body.jl`, probe `P108`): body weight under a shortfall of food, the extra chance
  of death it brings, the understanding age takes, and the fading of learning that is not used. None of these reads or writes a
  record: what was teachable can be learned again. Figures and sources: `docs/CALIBRATION.md` section 14.
-/

import BenefutureReference.FloatDet

namespace BenefutureReference

/-- Body weight as a share of a being's usual weight, a month on. With a share `intake` of the food needed, weight closes on
    `1 - (1 - intake) / sens` (spending falls as weight does); fed in full it closes on 1. `keep` of the distance is left. -/
def body_weight_ref (weight intake sens keep : Float) : Float :=
  let target := if intake < 1.0 then 1.0 - (1.0 - intake) / sens else 1.0
  target + (weight - target) * keep

/-- How many times an adult's hunger hazard a being of `years` has: `young` below `youngUntil`, 1 up to `from`, then rising
    in proportion (log-linear) to `old` at `to` and staying there. -/
def hunger_age_ref (years young youngUntil old frm to : Float) : Float :=
  if years < youngUntil then young
  else if years <= frm then 1.0
  else
    let t := if years >= to then 1.0 else (years - frm) / (to - frm)
    det_exp (det_log old * t)

/-- The extra chance of dying this month from hunger: none while weight lost is at or below `onset`; above it, a hazard
    `scale * mult * (loss - onset)^2`. -/
def hunger_risk_ref (loss onset scale mult : Float) : Float :=
  let over := loss - onset
  if over > 0.0 then 1.0 - det_exp (-(scale * mult * over * over)) else 0.0

/-- The chance of death with the life table's `q` and an independent extra chance; with no extra it is `q` itself. -/
def death_chance_ref (q extra : Float) : Float := q + extra * (1.0 - q)

/-- Understanding lost to age in one month, in standard deviations of adults: a yearly rate that is `rate` per decade at `ref`
    years and grows by `accel` per decade, never below zero. -/
def ageing_loss_ref (years rate accel ref : Float) : Float :=
  let r := rate + accel * (years - ref) / 10.0
  if r > 0.0 then r / 120.0 else 0.0

/-- Learning lost this month from the part still open to forgetting (`fragile`): what is used (`use` in [0, 1]) is held;
    of the rest a share `1 - keep` goes. -/
def fade_ref (fragile keep use : Float) : Float := (1.0 - use) * (1.0 - keep) * fragile

/-- The share of a loss that falls on a part of a whole (the unteachable part of a being's understanding). -/
def part_ref (loss part whole : Float) : Float := if whole > 0.0 then loss * part / whole else 0.0

/-- Lasting loss of reach, in standard deviations, from hunger in infancy: `size` for a being under `before` years whose
    weight loss reaches `onset`, else none. Charged once by the caller. -/
def infant_harm_ref (years loss before onset size : Float) : Float :=
  if years < before then (if loss >= onset then size else 0.0) else 0.0

end BenefutureReference
