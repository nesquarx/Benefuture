/-
  BenefutureReference.Averted
  Computable reference for harm averted (UW16 stage 2h; BACKPROPAGATION 8.251, 8.255, 8.259, 8.260; L96
  `Averted(Ha) → Rw(Averter) = Penalize(Responsible) = share<1 · E[Lia | Mem(t_known)], Ad(advance)`).
  The reward is the one rule of its own. Each being holds one signed balance a domain, so paying and owing are
  addition; the commons' shortfall is `accident_admin_ref` of the reward against the responsible's positive balance,
  its split in time `Escrow_split_ref`, its settlement `settlement_ref`, a found staging `caught_charge_ref` of
  `advap_reward_ref`, and a part taken in the staging `cause_settlement_ref`.
-/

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

end BenefutureReference
