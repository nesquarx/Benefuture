/-
  BenefutureReference.Privilege
  Privilege by measured prevalence (author ruling 8.220, BACKPROPAGATION 8.228): a circumstance that lowers an event's novelty
  (`1 / Frequency`, pseudocode L36) against its prevalence under otherwise similar circumstances is a privilege, counted once
  significant. Measurement only: no price, choice or allocation reads it. Only + - * / sqrt and `det_log`, in a fixed order.
-/

import BenefutureReference.Subgroup
import BenefutureReference.Goal

namespace BenefutureReference

/-- The pattern of a record's circumstances (records x `m`, row-major, 0/1) as a number, circumstance `skip` left out
    (`skip ≥ m`: none left out). -/
def circumstance_key_ref (circ : Array Float) (m i skip : Nat) : Nat := Id.run do
  let mut k := 0
  for j in [0:m] do
    k := 2 * k
    if j != skip && circ[i * m + j]! > 0.5 then k := k + 1
  return k

/-- A stratum's contribution to the standardised prevalences: #[weight, weight x prevalence with, weight x prevalence without],
    all zero unless it holds at least two records on each side (`n1` with total `t1`, `n0` with total `t0`). -/
def stratum_share_ref (n1 t1 n0 t0 : Float) : Float × Float × Float :=
  if n0 ≥ 2.0 && n1 ≥ 2.0 then
    let w := n1 * n0 / (n1 + n0)
    (w, w * (t1 / n1), w * (t0 / n0))
  else (0.0, 0.0, 0.0)

/-- For each of the `m` circumstances, the event's prevalence with and without it among records sharing every other circumstance.
    A stratum counts with at least two records on each side, weighted `n1 n0 / (n1 + n0)`. One being's records are not
    independent, so the standard error of the difference is the jackknife over beings (`cluster`, labels below `groups`): the
    difference recomputed without each being in turn. Counted when |difference / se| beats `subgroup_bar_ref z tries` (`tries`:
    comparisons made) with at least `minBeings` beings on each side; a comparison that rests on one being is never counted. Per
    circumstance returns #[counted, log ratio (ln of novelty without less ln of novelty with), t, bar, prevalence with,
    prevalence without, beings with, beings without, share of records matched]; all zero but the bar when nothing matches (a
    circumstance copied by another is confounded, never priced). -/
def privilege_ref (events circ cluster : Array Float) (m groups : Nat) (z tries minBeings : Float) : Array Float := Id.run do
  let n := events.size
  let bar := subgroup_bar_ref z tries
  let mut own : Array (Array Nat) := Array.replicate groups #[]
  for i in [0:n] do
    let g := cluster[i]!.toUInt64.toNat
    if g < groups then own := own.modify g (·.push i)
  let mut out : Array Float := #[]
  for j in [0:m] do
    let keys := (Array.range n).map fun i => circumstance_key_ref circ m i j
    let cell := (Array.range n).map fun i => 2 * keys[i]! + (if circ[i * m + j]! > 0.5 then 1 else 0)
    let mut cnt := Array.replicate (2 ^ m * 2) 0.0
    let mut tot := Array.replicate (2 ^ m * 2) 0.0
    for i in [0:n] do
      let c := cell[i]!
      cnt := cnt.set! c (cnt[c]! + 1.0)
      tot := tot.set! c (tot[c]! + events[i]!)
    let mut wsum := 0.0
    let mut s1 := 0.0
    let mut s0 := 0.0
    let mut matched := 0.0
    let mut m1 := 0.0
    let mut m0 := 0.0
    for k in [0:2 ^ m] do
      let (w, a, b) := stratum_share_ref cnt[2 * k + 1]! tot[2 * k + 1]! cnt[2 * k]! tot[2 * k]!
      if w > 0.0 then
        wsum := wsum + w
        s1 := s1 + a
        s0 := s0 + b
        matched := matched + cnt[2 * k + 1]! + cnt[2 * k]!
        m1 := m1 + cnt[2 * k + 1]!
        m0 := m0 + cnt[2 * k]!
    if !(wsum > 0.0) then
      out := out ++ #[0.0, 0.0, 0.0, bar, 0.0, 0.0, 0.0, 0.0, 0.0]
    else
      let p1 := s1 / wsum
      let p0 := s0 / wsum
      -- leave each being out in turn: only the strata it has records in change
      let mut oc := Array.replicate (2 ^ m * 2) 0.0
      let mut ot := Array.replicate (2 ^ m * 2) 0.0
      let mut left : Array Float := #[]
      let mut lone := false
      let mut b1 := 0.0
      let mut b0 := 0.0
      for g in [0:groups] do
        let mut touched : Array Nat := #[]
        for i in own[g]! do
          let k := keys[i]!
          let c := cell[i]!
          if oc[2 * k]! == 0.0 && oc[2 * k + 1]! == 0.0 then touched := touched.push k
          oc := oc.set! c (oc[c]! + 1.0)
          ot := ot.set! c (ot[c]! + events[i]!)
        let mut w := wsum
        let mut a := s1
        let mut b := s0
        let mut used := false
        let mut on1 := false
        let mut on0 := false
        for k in touched do
          let (w0, a0, c0) := stratum_share_ref cnt[2 * k + 1]! tot[2 * k + 1]! cnt[2 * k]! tot[2 * k]!
          let (w1, a1, c1) := stratum_share_ref (cnt[2 * k + 1]! - oc[2 * k + 1]!) (tot[2 * k + 1]! - ot[2 * k + 1]!)
            (cnt[2 * k]! - oc[2 * k]!) (tot[2 * k]! - ot[2 * k]!)
          w := w - w0 + w1
          a := a - a0 + a1
          b := b - c0 + c1
          if w0 > 0.0 then
            used := true
            if oc[2 * k + 1]! > 0.0 then on1 := true
            if oc[2 * k]! > 0.0 then on0 := true
          oc := (oc.set! (2 * k) 0.0).set! (2 * k + 1) 0.0
          ot := (ot.set! (2 * k) 0.0).set! (2 * k + 1) 0.0
        if on1 then b1 := b1 + 1.0
        if on0 then b0 := b0 + 1.0
        if used then
          if w > 1e-9 then left := left.push ((a - b) / w) else lone := true
      let k := left.size.toFloat
      let mut mean := 0.0
      for d in left do mean := mean + d
      mean := if k > 0.0 then mean / k else 0.0
      let mut ss := 0.0
      for d in left do ss := ss + (d - mean) * (d - mean)
      let se := max (Float.sqrt (if k > 1.0 then ss * (k - 1.0) / k else 0.0)) 1e-12
      let t := (p1 - p0) / se
      let lr := det_log (max p1 (0.5 / m1)) - det_log (max p0 (0.5 / m0))
      let ok := !lone && k > 1.0 && Float.abs t > bar && b1 ≥ minBeings && b0 ≥ minBeings
      out := out ++ #[if ok then 1.0 else 0.0, lr, t, bar, p1, p0, b1, b0, matched / n.toFloat]
  return out

/-- How surprising each being's count of an event is, given the prevalence among *other* beings' records with the same full
    pattern of circumstances (pseudo-counts half an event in one record, so no variance is zero). Beings differ beyond their
    circumstances and one being's records move together, so every z is divided by the root of the median squared z over its
    median under chance (0.4549, one degree of freedom; genomic control, Devlin and Roeder 1999) when that exceeds one.
    Records whose pattern has fewer than two records of others are skipped. Per being returns
    #[z, observed, expected, records compared]. -/
def surprise_ref (events circ cluster : Array Float) (m groups : Nat) : Array Float := Id.run do
  let n := events.size
  let w := 2 ^ m
  let mut cnt := Array.replicate w 0.0
  let mut tot := Array.replicate w 0.0
  let mut own := Array.replicate (groups * w) 0.0
  let mut ownTot := Array.replicate (groups * w) 0.0
  let keys := (Array.range n).map fun i => circumstance_key_ref circ m i m
  for i in [0:n] do
    let k := keys[i]!
    let g := cluster[i]!.toUInt64.toNat
    cnt := cnt.set! k (cnt[k]! + 1.0)
    tot := tot.set! k (tot[k]! + events[i]!)
    if g < groups then
      own := own.set! (g * w + k) (own[g * w + k]! + 1.0)
      ownTot := ownTot.set! (g * w + k) (ownTot[g * w + k]! + events[i]!)
  let mut obs := Array.replicate groups 0.0
  let mut ex := Array.replicate groups 0.0
  let mut va := Array.replicate groups 0.0
  let mut used := Array.replicate groups 0.0
  for i in [0:n] do
    let k := keys[i]!
    let g := cluster[i]!.toUInt64.toNat
    if g < groups then
      let c := cnt[k]! - own[g * w + k]!
      if c ≥ 2.0 then
        let p := (tot[k]! - ownTot[g * w + k]! + 0.5) / (c + 1.0)
        obs := obs.set! g (obs[g]! + events[i]!)
        ex := ex.set! g (ex[g]! + p)
        va := va.set! g (va[g]! + p * (1.0 - p))
        used := used.set! g (used[g]! + 1.0)
  let zs := (Array.range groups).map fun g => if va[g]! > 0.0 then (obs[g]! - ex[g]!) / Float.sqrt va[g]! else 0.0
  let sq := (Array.range groups).filter (fun g => va[g]! > 0.0) |>.map fun g => zs[g]! * zs[g]!
  let scale := Float.sqrt (max 1.0 (floor_quantile_ref sq 0.5 / 0.4549364231195727))
  let mut out : Array Float := #[]
  for g in [0:groups] do
    out := out ++ #[zs[g]! / scale, obs[g]!, ex[g]!, used[g]!]
  return out

end BenefutureReference
