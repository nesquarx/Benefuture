/-
  BenefutureReference.Supply
  Everyone's basics first (pseudocode L144), and the surplus of stock and extraction capacity that resource accounting sizes
  (L83, L152, L155; BACKPROPAGATION 8.233, 8.234). Unit: one adult's normal month of use of the resource is 1.
-/

import BenefutureReference.FloatDet
import BenefutureReference.Functions

namespace BenefutureReference

/-- Share of basic needs met by what is available: 1 when nothing is needed. -/
def basics_share_ref (available need : Float) : Float :=
  if need ≤ 0.0 then 1.0 else
    let s := available / need
    if s < 1.0 then s else 1.0

/-- Happiness lost in a month with `share` of basic needs unmet: `quad share² + lin share`, `share` clamped to [0, 1]. -/
def unmet_harm_ref (share quad lin : Float) : Float :=
  let m := if share < 0.0 then 0.0 else if share > 1.0 then 1.0 else share
  quad * m * m + lin * m

/--
  Value lost in a month with `c` of normal use. Basics (`basics`) are served first. The unmet share is turned into happiness
  lost and valued as any person's loss of happiness (`being_value_ref`, one threshold of significance = one unit). Ordinary
  use lost is worth `valueUse o0 ln(o0 / o)`, with `o0 = 1 - basics` and `o` no lower than 2% of `o0`.
-/
def month_harm_ref (c basics valueUse quad lin : Float) (weights : Array Float) (passing : Nat)
    (alpha beta gamma lambda kappa qHarm qPlus qMinus : Float) : Float :=
  if c ≥ 1.0 then 0.0 else
    let have_ := if c > 0.0 then c else 0.0
    let d := unmet_harm_ref (1.0 - basics_share_ref have_ basics) quad lin
    let hurt := if d > 0.0 then
        0.0 - being_value_ref 0.0 (0.0 - d) weights passing alpha beta gamma lambda kappa qHarm qPlus qMinus
      else 0.0
    let o0 := 1.0 - basics
    if o0 ≤ 0.0 then hurt else
      let o := have_ - basics
      let o := if o < o0 then o else o0
      let low := 0.02 * o0
      let o := if o > low then o else low
      hurt + valueUse * o0 * det_log (o0 / o)

/--
  A place's report of what it can supply is a claim (8.82). What an audit's measurement shows it left out: the difference,
  where it is beyond `z` standard errors of two readings with relative error `sigma` each, and nothing otherwise.
-/
def false_supply_ref (reported measured sigma z : Float) : Float :=
  let gap := measured - reported
  if gap > z * Float.sqrt 2.0 * sigma * measured then gap else 0.0

/-- What the record was short of a month's supply, when the audit found supply `ratio` times the report: use is at most 1. -/
def supply_correction_ref (reported ratio : Float) : Float :=
  let truly := reported * (if ratio > 1.0 then ratio else 1.0)
  let a := if truly < 1.0 then truly else 1.0
  let b := if reported < 1.0 then reported else 1.0
  if a > b then a - b else 0.0

/-- Help wrongly drawn in a month: the help received, up to what the correction shows was not needed. -/
def wrongly_drawn_ref (help correction : Float) : Float :=
  let d := if help < correction then help else correction
  if d > 0.0 then d else 0.0

/--
  What one recorded loss (share `x` of supply lost for `w` months) leaves, with a store `S` and spare extraction capacity `e`:
  (harm left, store used). The first month runs at `1 - x`, later months at `min ((1 - x)(1 + e)) 1`; the store covers the
  same share of every month's gap.
-/
def ra_loss_ref (x w S e : Float) (harm : Float → Float) : Float × Float :=
  let f1 := 1.0 - x
  let f2 := f1 * (1.0 + e)
  let f2 := if f2 < 1.0 then f2 else 1.0
  let later := if w > 1.0 then w - 1.0 else 0.0
  let need := (1.0 - f1) + later * (1.0 - f2)
  let used := if S < need then S else need
  if need ≤ 0.0 then (0.0, 0.0)
  else if S ≥ need then (0.0, used)
  else
    let cover := S / need
    (harm (f1 + cover * (1.0 - f1)) + later * harm (f2 + cover * (1.0 - f2)), used)

/--
  Monthly cost of holding `S` and `e` over a record of losses seen in `recordMonths` months: harm left, plus the value in use
  of what upkeep, refills and first filling take (`upkeep S`, the store used, `S / horizon`), plus idle capacity `idleCost e`.
-/
def ra_cost_ref (lossShare lossMonths : Array Float) (recordMonths valueUse upkeep idleCost horizon S e : Float)
    (harm : Float → Float) : Float := Id.run do
  let mut left := 0.0
  let mut used := 0.0
  for i in [0:min lossShare.size lossMonths.size] do
    let r := ra_loss_ref lossShare[i]! lossMonths[i]! S e harm
    left := left + r.1
    used := used + r.2
  let perMonth := if recordMonths > 0.0 then 1.0 / recordMonths else 0.0
  let first := if horizon > 0.0 then S / horizon else 0.0
  return perMonth * left + valueUse * (upkeep * S + perMonth * used + first) + valueUse * idleCost * e

/-- The first of the cheapest candidates: a later one replaces the choice only when strictly cheaper. -/
def ra_pick_ref {α : Type} (cost : α → Float) (start : α) (rest : List α) : α × Float :=
  rest.foldl (fun best a => let c := cost a; if c < best.2 then (a, c) else best) (start, cost start)

/--
  Resource accounting's surplus (L83): over every pair of store (0 to `maxStock` by `stockStep`) and spare capacity (0 to 1 by
  `spareStep`) the cheapest (`ra_cost_ref`), the smaller store and then the smaller capacity on a tie. Returns
  `#[store, capacity, its cost, the cost of holding nothing]`.
-/
def ra_surplus_ref (lossShare lossMonths : Array Float)
    (recordMonths basics valueUse upkeep idleCost horizon maxStock stockStep spareStep quad lin : Float)
    (weights : Array Float) (passing : Nat) (alpha beta gamma lambda kappa qHarm qPlus qMinus : Float) : Array Float :=
  let harm := fun c => month_harm_ref c basics valueUse quad lin weights passing alpha beta gamma lambda kappa qHarm qPlus qMinus
  let nS := if stockStep > 0.0 then (maxStock / stockStep + 0.5).toUInt64.toNat else 0
  let nE := if spareStep > 0.0 then (1.0 / spareStep + 0.5).toUInt64.toNat else 0
  let pairs := (List.range (nS + 1)).flatMap fun i => (List.range (nE + 1)).map fun j => (i, j)
  let cost := fun (p : Nat × Nat) =>
    ra_cost_ref lossShare lossMonths recordMonths valueUse upkeep idleCost horizon
      (p.1.toFloat * stockStep) (p.2.toFloat * spareStep) harm
  let best := ra_pick_ref cost (0, 0) (pairs.drop 1)
  #[best.1.1.toFloat * stockStep, best.1.2.toFloat * spareStep, best.2, cost (0, 0)]

end BenefutureReference
