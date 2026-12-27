/-
  BenefutureReference.Averted
  Computable reference for harm averted (UW16 stage 2h; BACKPROPAGATION 8.251, 8.255, 8.256, 8.257; L96
  `Averted(Ha) → Rw(Averter) = Penalize(Responsible) = share<1 · E[Lia | Mem(t_known)], Ad(advance)`).
  Every amount is in the one currency of the hazard's domain: no rule here reads or writes another, grows with time
  or moves an obligation from one being to another. The shortfall the commons advances is `accident_admin_ref` of the
  reward against what the responsible has; the split is `escrow_upfront_ref`/`escrow_hold_ref`; justice after a
  pattern is `sanction_escrow_credence_ref` and `rehabilitate_restraint_ref`.
-/

import BenefutureReference.Adversarial
import BenefutureReference.Justice

namespace BenefutureReference

/-- The reward for averting a hazard: a share of the liability expected (chance times harm) as recorded when the
    averter first knew (entry `known` of the series of records, 0-based), less the share of the hazard the averter
    caused itself (`own`). Nothing where the averter only did its own duty, where the responsible would not be liable
    (neither informed nor under a duty), or where the expected liability is not above the threshold of significance
    `sig`. Entries after `known` are not read, so waiting for the hazard to grow pays no more. -/
def averted_reward_ref (chances harms : Array Float) (known : Nat) (share own sig : Float)
    (informed underDuty averterDuty : Bool) : Float :=
  let clamp01 (x : Float) : Float := if x > 0.0 then (if x < 1.0 then x else 1.0) else 0.0
  let h := harms.getD known 0.0
  let expected := clamp01 (chances.getD known 0.0) * (if h > 0.0 then h else 0.0)
  if averterDuty || !(informed || underDuty) || !(expected > sig) then 0.0
  else clamp01 share * expected * (1.0 - clamp01 own)

/-- What a being has for a new claim in a domain once its obligations for harm already done there are met. -/
def averted_available_ref (balance owed : Float) : Float :=
  let b := if balance > 0.0 then balance else 0.0
  let o := if owed > 0.0 then owed else 0.0
  if b > o then b - o else 0.0

/-- Balance after a claim of `due`: standing obligations are paid first, then the claim from what is left. -/
def averted_balance_ref (balance owed due : Float) : Float :=
  let a := averted_available_ref balance owed
  a - (if due <= a then (if due > 0.0 then due else 0.0) else a)

/-- Obligations after a claim of `due`: what the balance met is gone, what it could not meet of `due` is owed. -/
def averted_owed_ref (balance owed due : Float) : Float :=
  let b := if balance > 0.0 then balance else 0.0
  let o := if owed > 0.0 then owed else 0.0
  let d := if due > 0.0 then due else 0.0
  let a := averted_available_ref balance owed
  (if b > o then 0.0 else o - b) + (if d <= a then 0.0 else d - a)

/-- The held part of an advance once the hazard's causes are examined: released unless staging is shown. -/
def averted_release_ref (held : Float) (staged : Bool) : Float :=
  if staged then 0.0 else held

/-- Staging shown: the averter returns what it received and is charged the revealer's reward (`advap_reward_ref` on the
    reward as the exploit's gain, so revealing pays more than staging) and the audit (`caught_charge_ref`). -/
def averted_charge_ref (received reward advShare advFloor auditCost : Float) : Float :=
  caught_charge_ref received (advap_reward_ref reward 0.0 advShare advFloor) auditCost

/-- Of what an averter paid of a staging charge, what goes back to the commons: first what it advanced upfront, then the
    revealer's reward and the audit it paid at once. -/
def averted_commons_back_ref (paid upfront revealer auditCost : Float) : Float :=
  accident_contributor_ref paid (upfront + revealer + auditCost)

/-- What goes back to the responsible: of the rest, no more than it paid. -/
def averted_responsible_back_ref (paid upfront revealer auditCost collected : Float) : Float :=
  accident_contributor_ref (paid - averted_commons_back_ref paid upfront revealer auditCost) collected

/-- The responsible's obligation once staging is shown: less what was held back and what of the commons' advance came
    back. What was advanced and not returned it still owes; nothing moves to another being. -/
def averted_cancel_ref (owed held paid upfront : Float) : Float :=
  let cut := held + accident_contributor_ref paid upfront
  if owed > cut then owed - cut else 0.0

end BenefutureReference
