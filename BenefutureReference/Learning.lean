/-
  BenefutureReference.Learning
  One rule for every kind of learning (author rulings, BACKPROPAGATION 8.232, 8.235; pseudocode Education, L131): a being closes a
  share of the gap between its level and the lower of what it can reach itself and what the source can teach, never below zero.
  School, adult classes, work and reading records differ only in the source and the share. Only research moves what there is to
  teach. Only + - * / and comparisons, in a fixed order.
-/

namespace BenefutureReference

/-- What a being gains from one source: `share` of `min reach source - level` when that cap is above the level, else 0. `source` is
    the *teachable* level of a teacher or of the records; `reach` is how far this being can go in what is known (infinity: no own
    limit). The source loses nothing. -/
def learning_gain_ref (level reach source share : Float) : Float :=
  let cap := if source < reach then source else reach
  if cap > level then share * (cap - level) else 0.0

/-- How much more a change that lasts counts than one that keeps only `keep` of itself each step: `steps` over
    `1 + keep + keep^2 + ...` (`steps` terms, summed in order). 1 when `keep = 1`. -/
def lasting_weight_ref (keep : Float) (steps : Nat) : Float := Id.run do
  let mut term := 1.0
  let mut total := 0.0
  for _ in [0:steps] do
    total := total + term
    term := term * keep
  return steps.toFloat / total

end BenefutureReference
