/-
  BenefutureReference.Subgroup
  Heterogeneous effects (author clarification 2026-11-26, BACKPROPAGATION 8.177 and 8.205): which beings an intervention helps,
  discovered from the records, and the harm clause: an intervention is useful for a group if its effect is significantly above
  zero and is refused for a group whose effect is significantly below minus the harm boundary. Only + - * / sqrt and the
  deterministic `det_log` / `det_exp`, in a fixed order; ties go to the lowest index.
-/

import BenefutureReference.FloatDet

namespace BenefutureReference

/-- Split statistics of the effects at the records `idx`, by trait `j` of `m` (records x traits, row-major, 0/1):
    #[n1, mean1, var1, n0, mean0, var0] (Welford, sample variance; the 1 side is trait = 1). -/
def split_stats_ref (effects traits : Array Float) (m j : Nat) (idx : Array Nat) : Array Float := Id.run do
  let mut n1 := 0.0
  let mut mu1 := 0.0
  let mut q1 := 0.0
  let mut n0 := 0.0
  let mut mu0 := 0.0
  let mut q0 := 0.0
  for i in idx do
    let x := effects[i]!
    if traits[i * m + j]! > 0.5 then
      n1 := n1 + 1.0
      let d := x - mu1
      mu1 := mu1 + d / n1
      q1 := q1 + d * (x - mu1)
    else
      n0 := n0 + 1.0
      let d := x - mu0
      mu0 := mu0 + d / n0
      q0 := q0 + d * (x - mu0)
  let v1 := if n1 > 1.0 then q1 / (n1 - 1.0) else 0.0
  let v0 := if n0 > 1.0 then q0 / (n0 - 1.0) else 0.0
  return #[n1, mu1, v1, n0, mu0, v0]

/-- Welch statistic of a split's effect difference (trait = 1 less trait = 0); 0 when a side has fewer than two records. The
    standard error is floored at 1e-12 so a noise-free difference is large, never undefined. -/
def split_t_ref (st : Array Float) : Float :=
  if st[0]! < 2.0 || st[3]! < 2.0 then 0.0
  else
    let se := max (Float.sqrt (st[2]! / st[0]! + st[5]! / st[3]!)) 1e-12
    (st[1]! - st[4]!) / se

/-- The bar a chosen trait must clear when `m * looks` splits were tried: z^2 + 2 ln(tries) squared, the Gaussian-tail
    (Bonferroni) correction, equal to `z` for one try. -/
def subgroup_bar_ref (z tries : Float) : Float :=
  Float.sqrt (z * z + 2.0 * det_log (max 1.0 tries))

/-- One fold of subgroup discovery: the records `sel` choose, the records `conf` confirm. Each of the `m` candidate binary traits
    splits the choosing records; a split counts only with at least `minGroup` records on each side. The trait of greatest
    |Welch t| is chosen if |t| beats `subgroup_bar_ref z (m * looks)` (corrected for the traits tried and for `looks` earlier
    rounds), and is kept only if on the confirming records, which did not choose it, the difference has the same sign, both
    sides have `minGroup` records and |t| beats `z`. Returns #[found, trait (1-based, 0 when not found), t chosen, bar,
    t confirm, mean1, mean0, n1, n0] with the means and counts over `act`. -/
def subgroup_fold_ref (effects traits : Array Float) (m : Nat) (act sel conf : Array Nat) (z minGroup looks : Float) : Array Float := Id.run do
  let mut best := m
  let mut bestAbs := 0.0
  let mut bestT := 0.0
  for j in [0:m] do
    let st := split_stats_ref effects traits m j sel
    if st[0]! ≥ minGroup && st[3]! ≥ minGroup then
      let t := split_t_ref st
      if Float.abs t > bestAbs then
        best := j
        bestAbs := Float.abs t
        bestT := t
  let bar := subgroup_bar_ref z (m.toFloat * looks)
  if best ≥ m || !(bestAbs > bar) then return #[0.0, 0.0, bestT, bar, 0.0, 0.0, 0.0, 0.0, 0.0]
  let sc := split_stats_ref effects traits m best conf
  let tc := if sc[0]! ≥ minGroup && sc[3]! ≥ minGroup then split_t_ref sc else 0.0
  let all := split_stats_ref effects traits m best act
  let ok := Float.abs tc > z && tc * bestT > 0.0
  return #[if ok then 1.0 else 0.0, if ok then (best + 1).toFloat else 0.0, bestT, bar, tc, all[1]!, all[4]!, all[0]!, all[3]!]

/-- Subgroup discovery with cross-fitted confirmation. The `active` records (flag > 0, in order) split into the even-ranked and
    the odd-ranked; `subgroup_fold_ref` runs twice, each half choosing and the other confirming, so every trait stands on records
    that did not choose it while no record is spent only on confirming. A fold that finds a trait wins; if both do, the one whose
    weaker t (chosen or confirming) is larger, the first on a tie. Returns the winning fold's result, or the first fold's
    #[0, 0, t chosen, bar, 0, ...] when neither finds one. -/
def subgroup_find_ref (effects traits : Array Float) (m : Nat) (active : Array Float) (z minGroup looks : Float) : Array Float :=
  let n := effects.size
  let act := (Array.range n).filter fun i => active.getD i 0.0 > 0.0
  let ev := (Array.range act.size).filter (fun r => r % 2 == 0) |>.map fun r => act[r]!
  let od := (Array.range act.size).filter (fun r => r % 2 == 1) |>.map fun r => act[r]!
  let a := subgroup_fold_ref effects traits m act ev od z minGroup looks
  let b := subgroup_fold_ref effects traits m act od ev z minGroup looks
  if a[0]! > 0.5 && b[0]! > 0.5 then
    if min (Float.abs b[2]!) (Float.abs b[4]!) > min (Float.abs a[2]!) (Float.abs a[4]!) then b else a
  else if b[0]! > 0.5 then b
  else a

/-- Peeling: repeat `subgroup_find_ref` on the records not yet peeled, up to `maxGroups` rounds, removing the smaller side of each
    found split as a group (label 1, 2, ...; label 0 is the remainder). Returns the `n` labels followed by `maxGroups` entries
    naming the trait of each round (1-based, negative when the peeled side is trait = 0; 0 when no round). -/
def subgroup_peel_ref (effects traits : Array Float) (m : Nat) (z minGroup : Float) (maxGroups : Nat) : Array Float := Id.run do
  let n := effects.size
  let mut active := Array.replicate n 1.0
  let mut labels := Array.replicate n 0.0
  let mut used := Array.replicate maxGroups 0.0
  for r in [0:maxGroups] do
    let res := subgroup_find_ref effects traits m active z minGroup (r + 1).toFloat
    if res[0]! > 0.5 then
      let j := res[1]!.toUInt64.toNat - 1
      let peelOne := res[7]! ≤ res[8]!
      for i in [0:n] do
        if active[i]! > 0.0 && (traits[i * m + j]! > 0.5) == peelOne then
          labels := labels.set! i (r + 1).toFloat
          active := active.set! i 0.0
      used := used.set! r (if peelOne then (j + 1).toFloat else -((j + 1).toFloat))
    else break
  return labels ++ used

/-- The usefulness and harm clause per group (records labelled `0 .. groups-1`; a being with repeated records is a group of its
    own). Per group returns #[code, n, mean, se]. Codes: -2 under-measured (fewer than `minN` records: never proven safe, never
    useful), -1 refused (mean below minus the harm boundary `hb` by more than `z` standard errors), 1 useful (mean above zero by
    more than `z` standard errors), 0 neither shown. -/
def group_verdict_ref (effects labels : Array Float) (groups : Nat) (hb z minN : Float) : Array Float := Id.run do
  let mut cnt := Array.replicate groups 0.0
  let mut mu := Array.replicate groups 0.0
  let mut q := Array.replicate groups 0.0
  for i in [0:effects.size] do
    let g := labels[i]!.toUInt64.toNat
    if g < groups then
      let x := effects[i]!
      let c := cnt[g]! + 1.0
      let d := x - mu[g]!
      let m' := mu[g]! + d / c
      cnt := cnt.set! g c
      mu := mu.set! g m'
      q := q.set! g (q[g]! + d * (x - m'))
  let mut out : Array Float := #[]
  for g in [0:groups] do
    let n := cnt[g]!
    let se := if n > 1.0 then Float.sqrt (q[g]! / (n - 1.0) / n) else 0.0
    let code :=
      if n < max minN 2.0 then -2.0
      else if mu[g]! < -hb - z * se then -1.0
      else if mu[g]! > z * se then 1.0
      else 0.0
    out := out ++ #[code, n, mu[g]!, se]
  return out

/-- Unresolved harm: harm no recorded trait separates. Given each being's verdict code (`group_verdict_ref` with a being as a
    group) and the group it belongs to, a group has unresolved harm when more of its measured beings are individually refused
    than chance allows: the null rate is the Gaussian tail bound `0.5 exp(-z^2/2)` (an upper bound, so the test is conservative)
    and the bar is the expected count plus `z` binomial standard deviations. Per group returns
    #[flagged, measured, expected, bar, unresolved]. Beings under-measured (code -2) are counted in neither. -/
def unresolved_harm_ref (beingCodes beingGroup : Array Float) (groups : Nat) (z : Float) : Array Float := Id.run do
  let mut flagged := Array.replicate groups 0.0
  let mut measured := Array.replicate groups 0.0
  for b in [0:beingCodes.size] do
    let g := beingGroup[b]!.toUInt64.toNat
    if g < groups && beingCodes[b]! > -1.5 then
      measured := measured.set! g (measured[g]! + 1.0)
      if beingCodes[b]! < -0.5 then flagged := flagged.set! g (flagged[g]! + 1.0)
  let p0 := 0.5 * det_exp (-(z * z) / 2.0)
  let mut out : Array Float := #[]
  for g in [0:groups] do
    let n := measured[g]!
    let ex := n * p0
    let bar := ex + z * Float.sqrt (n * p0 * (1.0 - p0))
    out := out ++ #[flagged[g]!, n, ex, bar, if flagged[g]! > bar && flagged[g]! ≥ 1.0 then 1.0 else 0.0]
  return out

/-- The final clearance per group: a group's verdict stands, except a group shown useful that carries unresolved harm is not
    cleared (code 3: unresolved harm), since the harmed beings inside it cannot be told apart. `verdicts` is
    `group_verdict_ref`'s output, `unres` is `unresolved_harm_ref`'s. Codes: 1 cleared, 0 not shown, -1 refused, -2 under-measured,
    3 unresolved harm. -/
def clearance_ref (verdicts unres : Array Float) (groups : Nat) : Array Float :=
  (Array.range groups).map fun g =>
    let c := verdicts[g * 4]!
    if c > 0.5 && unres[g * 5 + 4]! > 0.5 then 3.0 else c

end BenefutureReference
