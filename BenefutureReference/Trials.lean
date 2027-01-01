/-
  BenefutureReference.Trials
  Computable reference for trials the commons funds outside a proven model (BACKPROPAGATION 8.257, 8.258): what a
  hypothesis's pooled record allows next. Harm is read before benefit, and a stage opens only when the one before has
  answered its question.
-/
import BenefutureReference.Records

namespace BenefutureReference

/-- The bar for a record read again and again (`sequential_significant_ref`'s own): `z` at the minimum record `n0`, rising
    slowly with each look. -/
def sequential_bar_ref (n n0 : Nat) (z : Float) : Float :=
  if n <= n0 || n0 == 0 then z else z * Float.sqrt (1.0 + det_log (n.toFloat / n0.toFloat))

/-- Wilson bounds of a proportion `k` of `n` at `z` standard errors; (0, 1) with no record. -/
def proportion_bounds_ref (k n : Nat) (z : Float) : Float × Float :=
  if n == 0 then (0.0, 1.0)
  else
    let m := n.toFloat
    let q := k.toFloat / m
    let d := 1.0 + z * z / m
    let c := (q + z * z / (2.0 * m)) / d
    let w := z * Float.sqrt (q * (1.0 - q) / m + z * z / (4.0 * m * m)) / d
    (if c > w then c - w else 0.0, if c + w < 1.0 then c + w else 1.0)

/-- What the record of one hypothesis allows (8.258): 0 stop, 1 go on in this stage, 2 open the next.
    `harmed` of `n` exposed came to serious harm; `tol` is the harm this stage tolerates; `askBenefit` whether the stage
    also asks if it works: `gain` is the measured good over not doing it, `se` its standard error, `least` the good that
    would be worth its cost. Harm is read first: shown above `tol` it stops whatever the good; until shown within `tol`
    nothing opens. -/
def trial_verdict_ref (harmed n n0 : Nat) (tol : Float) (askBenefit : Bool) (gain se least z : Float) : Nat :=
  let bar := sequential_bar_ref n n0 z
  let (lo, hi) := proportion_bounds_ref harmed n bar
  if lo > tol then 0
  else if n < n0 then 1
  else if !askBenefit then (if hi <= tol then 2 else 1)
  else if gain + bar * se < least then 0
  else if hi <= tol && gain - bar * se > least then 2
  else 1

end BenefutureReference
