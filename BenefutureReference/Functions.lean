/-
  BenefutureReference.Functions
  Computable Float-based reference implementation of Benefuture core operators.
  MANDATORY REQUIREMENT: ZERO imports from Mathlib, ZERO imports from Benefuture spec library.
  Only Lean 4 core language and standard library.
-/

import BenefutureReference.FloatDet

namespace BenefutureReference

/-- Sum of list of Floats. -/
def sumFloat (xs : List Float) : Float :=
  xs.foldl (· + ·) 0.0

/-- Helper to compute cross pairs (i < j) from a list. -/
def crossPairs {α : Type} : List α → List (α × α)
  | [] => []
  | x :: xs => (xs.map (fun y => (x, y))) ++ crossPairs xs

/--
  Reference calculation of synergy potential Φ_s for a branch (positive or negative).
  Corresponds to: Bf_Pseudocode.txt L13.
  items: list of (magnitude a_i, weight w_i).
-/
def phi_arr_ref (mags weights : Array Float) (q : Float) (kappa : Float) : Float := Id.run do
  let n := min mags.size weights.size
  let mut linearSum := 0.0
  for i in [0:n] do
    linearSum := linearSum + weights[i]! * (det_pow mags[i]! q)
  let mut crossSum := 0.0
  for i in [0:n] do
    for j in [i + 1:n] do
      crossSum := crossSum + weights[i]! * weights[j]! * (det_pow (mags[i]! * mags[j]!) q)
  return linearSum + kappa * (crossSum.sqrt)

/-- The list form of `phi_ref`: the same rule over `(magnitude, weight)` pairs (`phi_arr_ref`, in order
    of the pairs `i < j`, summed in that order). -/
def phi_ref (items : List (Float × Float)) (q : Float) (kappa : Float) : Float :=
  phi_arr_ref (items.toArray.map (·.1)) (items.toArray.map (·.2)) q kappa

/--
  Reference calculation of net synergy Sy.
  Corresponds to: Bf_Pseudocode.txt L13.
-/
def Sy_arr_ref (posMags posWeights negMags negWeights : Array Float)
    (lambda : Float) (kappa : Float) (qPlus : Float) (qMinus : Float) : Float :=
  let phiPlus := phi_arr_ref posMags posWeights qPlus kappa
  let phiMinus := phi_arr_ref negMags negWeights qMinus kappa
  let denom := phiPlus + phiMinus
  if denom == 0.0 then
    0.0
  else
    phiPlus - phiMinus - lambda * ((phiPlus * phiMinus) / denom)

def Sy_ref (posItems : List (Float × Float)) (negItems : List (Float × Float))
    (lambda : Float) (kappa : Float) (qPlus : Float) (qMinus : Float) : Float :=
  Sy_arr_ref (posItems.toArray.map (·.1)) (posItems.toArray.map (·.2))
    (negItems.toArray.map (·.1)) (negItems.toArray.map (·.2)) lambda kappa qPlus qMinus

/--
  Reference calculation of squashed synergy Ŝy.
  Corresponds to: Bf_Pseudocode.txt L14.
-/
def Sy_hat_ref (s : Float) (nu : Float) (h : Float) : Float :=
  if s == 0.0 then
    0.0
  else
    let sign := if s > 0.0 then 1.0 else -1.0
    let absS := if s < 0.0 then -s else s
    let num := det_pow absS nu
    let den := num + (det_pow h nu)
    if den == 0.0 then
      0.0
    else
      sign * (num / den)

/--
  Reference calculation of Dynamic Assessment As.
  Corresponds to: Bf_Pseudocode.txt L48:
  As(x, A, t) := Norm((t ≤ t_0 ? Pr : Me)(x ← A) - Pr(x ← ¬A | Mem_ctrl) | Th_Cx).
  Ex-ante (t ≤ t0) uses the prediction, ex-post the measurement; the counterfactual prediction
  is subtracted in both cases, and the difference is normalised by the context threshold.
  Matches `dynamic_assessment_real` in the spec.
-/
def As_ref (predicted : Float) (counter : Float) (measured : Float) (t : Float) (t0 : Float)
    (thCx : Float) : Float :=
  let actionBranch := if t > t0 then measured else predicted
  (actionBranch - counter) / thCx

/--
  Reference signed-weight synergy (L13): Sy([(x, w_+ = 1, w_- = w_+)]).
  items: list of (x, w₊, w₋). Gains enter Φ₊ with w₊, losses enter Φ₋ with |x| and w₋.
  Matches `net_synergy_signed` in the spec.
-/
def Sy_signed_ref (items : List (Float × Float × Float))
    (lambda : Float) (kappa : Float) (qPlus : Float) (qMinus : Float) : Float :=
  let posItems := items.filterMap (fun (x, wp, _) => if x > 0.0 then some (x, wp) else none)
  let negItems := items.filterMap (fun (x, _, wn) => if x < 0.0 then some (-x, wn) else none)
  Sy_ref posItems negItems lambda kappa qPlus qMinus

/--
  Reference calculation of the harm weight Ha_wt (L61): 1 + Sy_{½,1.5}(tiers).
  tiers: list of (severity magnitude ≥ 0, priority weight), highest tier first.
  κ = ½, q₊ = 1.5 per the Sy_{κ,q₊} signature (L13). Matches `compute_harm_weight`.
-/
def HaWt_ref (tiers : List (Float × Float)) (lambda : Float) : Float :=
  1.0 + Sy_ref tiers [] lambda 0.5 1.5 1.5

def HaWt_params_ref (tiers : List (Float × Float)) (lambda kappa qHarm : Float) : Float :=
  1.0 + Sy_ref tiers [] lambda kappa qHarm qHarm

/-- `HaWt_params_ref` over parallel arrays of severities and priority weights. -/
def HaWt_params_arr_ref (severities weights : Array Float) (lambda kappa qHarm : Float) : Float :=
  1.0 + Sy_arr_ref severities weights #[] #[] lambda kappa qHarm qHarm

/--
  Reference calculation of Value V (L73):
  V := Sy_{2}(As[(U, α, Ha_wt), (H, β, α·Ha_wt), (N, γ)]), items as (x, w₊, w₋), κ = 2.
  u, h, n are assessed (threshold-normalised) changes. Matches `value_on_being`.
-/
def V_ref (u : Float) (h : Float) (n : Float)
    (alpha : Float) (beta : Float) (gamma : Float) (haWt : Float)
    (lambda : Float) (qPlus : Float) (qMinus : Float) : Float :=
  Sy_signed_ref [(u, alpha, haWt), (h, beta, alpha * haWt), (n, gamma, gamma)]
    lambda 2.0 qPlus qMinus

/-- `0.0` as a constant evaluated once: a literal inside a loop or closure is rebuilt through
    `Float.ofScientific` (bignum arithmetic) at every pass. -/
private def czero : Float := Float.ofBits 0

/--
  V on one being of assessed changes `du`, `dh` when every loss is passing harm (the toy worlds'
  `being_value`): the harm tiers carry severity `|min du 0| + |min dh 0|` at index `passing` and none
  elsewhere, `weights` are the tiers' priority weights, and `V = V_ref du dh 0 α β γ Ha_wt λ q₊ q₋`.
-/
def being_value_ref (du dh : Float) (weights : Array Float) (passing : Nat)
    (alpha beta gamma lambda kappa qHarm qPlus qMinus : Float) : Float :=
  let loss := (if du < czero then -du else czero) + (if dh < czero then -dh else czero)
  let severities := (Array.range weights.size).map fun i => if i == passing then loss else czero
  let haWt := HaWt_params_arr_ref severities weights lambda kappa qHarm
  V_ref du dh czero alpha beta gamma haWt lambda qPlus qMinus

/--
  Σ V over the beings a plan touches (`being_value_ref` on `du / th`, `dh / th`; beings whose scaled
  changes are both zero are skipped), summed in index order.
-/
def plan_value_ref (du dh : Array Float) (th : Float) (weights : Array Float) (passing : Nat)
    (alpha beta gamma lambda kappa qHarm qPlus qMinus : Float) : Float := Id.run do
  let n := min du.size dh.size
  let mut total := czero
  for b in [0:n] do
    let u := du[b]! / th
    let h := dh[b]! / th
    if !(u == czero && h == czero) then
      total := total + being_value_ref u h weights passing alpha beta gamma lambda kappa qHarm qPlus qMinus
  return total

/--
  The knowable change of one being under a plan of planned magnitude `size`, from records that keep each row's measured change
  `u`, `h` and the planned magnitude `sizes` of the plan it came from (8.227). The outcomes are the records per unit of planned
  magnitude, times `size`; the value of a plan is the sum over beings (`plan_value_ref`), so its expectation over the recorded
  outcomes is the mean `being_value_ref` over them, per being touched. Returns `#[du, dh, ev, atMean]`: the recorded mean change
  plus one shift on both currencies such that `being_value_ref (du, dh) = ev` (found by bisection, 80 fixed halvings, between
  shifts that put the mean change below every outcome and above every outcome), that expectation, and the value at the mean.
  Rows of non-positive size are skipped; no usable row gives zeros. Sums run in index order.
-/
def certain_change_ref (u h sizes : Array Float) (size th : Float) (weights : Array Float) (passing : Nat)
    (alpha beta gamma lambda kappa qHarm qPlus qMinus : Float) : Array Float := Id.run do
  let value := fun (du dh : Float) =>
    let a := du / th
    let b := dh / th
    if a == czero && b == czero then czero
    else being_value_ref a b weights passing alpha beta gamma lambda kappa qHarm qPlus qMinus
  let n := min u.size (min h.size sizes.size)
  let mut k := czero
  let mut su := czero
  let mut sh := czero
  let mut sv := czero
  let mut low := czero
  let mut high := czero
  for i in [0:n] do
    if sizes[i]! > czero then
      let s := size / sizes[i]!
      let du := u[i]! * s
      let dh := h[i]! * s
      let small := if du < dh then du else dh
      let big := if du < dh then dh else du
      low := if k == czero || small < low then small else low
      high := if k == czero || big > high then big else high
      k := k + 1.0
      su := su + du
      sh := sh + dh
      sv := sv + value du dh
  if k == czero then return #[czero, czero, czero, czero]
  let mu := su / k
  let mh := sh / k
  let ev := sv / k
  let atMean := value mu mh
  if ev == atMean then return #[mu, mh, ev, atMean]
  let mut lo := low - (if mu < mh then mh else mu)
  let mut hi := high - (if mu < mh then mu else mh)
  for _ in [0:80] do
    let mid := 0.5 * (lo + hi)
    if value (mu + mid) (mh + mid) < ev then lo := mid else hi := mid
  let d := 0.5 * (lo + hi)
  return #[mu + d, mh + d, ev, atMean]

/--
  Reference calculation of Probabilistic Escrow splitting (L84):
  PE := Pay_t0(P(As(V, A, t_0) > 0)), hold(1 − P). Returns (upfrontPayout, ongoingHold).
  No protocol overhead: none is specified in L84. Matches `upfront_payment` / `escrow_hold`.
-/
def Escrow_split_ref (nominal : Float) (pWin : Float) : Float × Float :=
  (nominal * pWin, nominal * (1.0 - pWin))

/--
  Reference calculation of continuous lazy reputation decay.
  Corresponds to: Bf_Pseudocode.txt L101.
-/
def Rep_decay_ref (cachedScore : Float) (dt : Float) (lambdaDecay : Float) : Float :=
  if dt <= 0.0 then
    cachedScore
  else
    cachedScore * (det_exp (-lambdaDecay * dt))

/--
  Reference calculation of Parent Domain Aggregation.
  Corresponds to: Bf_Pseudocode.txt L21-22.
  Computes weighted dot product: ∑ w_i * v_i.
-/
def Parent_aggregate_ref (leafValues : List Float) (weights : List Float) : Float :=
  let pairs := leafValues.zip weights
  sumFloat (pairs.map (fun (v, w) => v * w))

/--
  Reference calculation of anti-collusion attenuation of cyclic review pairs (A → B, B → A).
  Matches `attenuate_cyclic_reviews` (Governance.Incentives). Not EHR (L118, External Harm Response).
-/
def cyclic_review_attenuate_ref (rawWeight : Float) (attenuation : Float) : Float :=
  let a := if attenuation < 0.0 then 0.0 else if attenuation > 1.0 then 1.0 else attenuation
  rawWeight * (1.0 - a)

/--
  Reference calculation of Weighted Democratic Voting Weight (L113; Government.txt):
  VW = BaseWeight + ExpertiseWeight · Σ ŵ_i·Re(Dn_i) + ImpactWeight · Impact, Σ ŵ = 1.
  profile: decision-profile leaves (ŵ_i, Re(Dn_i)). Returns (weight, voteOptional) with
  voteOptional = weight < thOptional (L113: VW < Th ⇒ VoteOptional).
-/
def Voting_weight_ref (base : Float) (expertiseWeight : Float) (profile : List (Float × Float))
    (impactWeight : Float) (impact : Float) (thOptional : Float) : Float × Bool :=
  let expertise := sumFloat (profile.map (fun (w, r) => w * r))
  let vw := base + expertiseWeight * expertise + impactWeight * impact
  (vw, vw < thOptional)

/--
  Impact counted in a vote's weight (8.160; L113 `voluntary post hoc ⇒ ↓`): the impact less the discounted share
  that arose from voluntary post hoc exposure (moving into a decision's path after its announcement).
  `voluntary` is clipped to [0, impact], `discount` to [0, 1]; impact that already existed and is only discovered
  later is not part of `voluntary` and counts in full.
-/
def Counted_impact_ref (impact voluntary discount : Float) : Float :=
  let v := if voluntary < 0.0 then 0.0 else if voluntary > impact then impact else voluntary
  let d := if discount < 0.0 then 0.0 else if discount > 1.0 then 1.0 else discount
  impact - d * v

/--
  Synergised voting weight (L113, 8.158, 8.160): Base + Sy([Expert, Impacted]) with both components positive,
  by the L13 synergy function (`Sy_ref`, κ and q₊ governed there: κ = 1, q₊ = 1.1), so Φ₊ = w_E E^q + w_I I^q
  + κ√(w_E w_I (E I)^q); the impact enters discounted for voluntary post hoc exposure (`Counted_impact_ref`).
  Returns (weight, voteOptional).
-/
def Voting_weight_sy_ref (base expertiseWeight : Float) (profile : List (Float × Float))
    (impactWeight impact voluntary discount thOptional kappa qPlus : Float) : Float × Bool :=
  let expertise := sumFloat (profile.map (fun (w, r) => w * r))
  let counted := Counted_impact_ref impact voluntary discount
  let vw := base + Sy_ref [(expertise, expertiseWeight), (counted, impactWeight)] [] 0.5 kappa qPlus qPlus
  (vw, vw < thOptional)

/--
  [P] Domain-relative expertise (Government, discussion; PLAN: carry into L113 or reject): each
  voter's reputation in a domain as a share of the domain's total, so expertise weights sum to 1.
-/
def relative_reputation_ref (reps : Array Float) : Array Float :=
  let total := reps.foldl (· + ·) 0.0
  if total ≤ 0.0 then reps.map fun _ => 0.0 else reps.map (· / total)

/- --- Population direction (Benefuture.Proposed.PopulationDirection) --- -/

def mean_ref (xs : List Float) : Float :=
  if xs.isEmpty then 0.0 else sumFloat xs / xs.length.toFloat

def central_moment_ref (xs : List Float) (k : Float) : Float :=
  let m := mean_ref xs
  if xs.isEmpty then 0.0 else sumFloat (xs.map (fun x => det_pow (x - m) k)) / xs.length.toFloat

/-- Third central moment with sign preserved (Float.pow is undefined for negative bases). -/
def m3_ref (xs : List Float) : Float :=
  let m := mean_ref xs
  if xs.isEmpty then 0.0 else sumFloat (xs.map (fun x => (x - m) * (x - m) * (x - m))) / xs.length.toFloat

/-- Square-root-free skew direction key γ·|γ| = m₃·|m₃| / m₂³. Matches `skew_key`. -/
def skew_key_ref (xs : List Float) : Float :=
  let m2 := central_moment_ref xs 2.0
  let m3 := m3_ref xs
  if m2 == 0.0 then 0.0 else m3 * m3.abs / (m2 * m2 * m2)

/-- Σ_b 1 / Frequency(type b), frequency within history ++ population. Matches `population_novelty_hist`. -/
def population_novelty_ref (hist pop : List Nat) : Float :=
  let all := hist ++ pop
  sumFloat (pop.map (fun x => 1.0 / (all.count x).toFloat))

/-- Number of distinct types. Matches `effective_types`. -/
def effective_types_ref (pop : List Nat) : Nat :=
  pop.eraseDups.length

/-- q Pareto-dominates p: at least as good everywhere, strictly better somewhere. -/
def pareto_dominates_ref (q p : List Float) : Bool :=
  (q.zip p).all (fun (a, b) => b ≤ a) && (q.zip p).any (fun (a, b) => b < a)

/-- Indices of non-dominated progress vectors. Matches `pareto_front`. -/
def pareto_front_ref (ps : List (List Float)) : List Nat :=
  (List.range ps.length).filter (fun i =>
    match ps[i]? with
    | some p => !(ps.any (fun q => pareto_dominates_ref q p))
    | none => false)

/-- Sequential capped delegation (L114). Matches `accumulate_capped`. -/
def accumulate_capped_ref (cap : Float) : Float → List Float → Float
  | cur, [] => cur
  | cur, w :: ws => accumulate_capped_ref cap (if cur < cap then cur + w else cur) ws

/- --- Freedom (L136, author's reading) --- -/

/-- Harm schedule weights for Ha_wt (L61). Matches `harmSchedule`. -/
def harmSchedule_ref : List Float := [0.9, 0.7, 0.45, 0.15, 0.08, 0.04, 0.01]

/-- Fr severity score with longtermist multipliers 1000 / 100 / 10 / 1 / 0.5. Matches `severity_score`. -/
def severity_score_ref (irreparable irreversible longterm passing timeLoss : Float) : Float :=
  1000.0 * irreparable + 100.0 * irreversible + 10.0 * longterm + 1.0 * passing + 0.5 * timeLoss

/--
  Fr with defaults (thConf = 0.9, thHigh = 1). Blocks established harm at long-term severity
  or worse, and any harm with confidence · severity above 1. Matches `fr_permissible`.
-/
def fr_permissible_ref (irreparable irreversible longterm passing timeLoss confidence : Float) : Bool :=
  let established := confidence ≥ 0.9 && (irreparable > 0.0 || irreversible > 0.0 || longterm > 0.0)
  let expected := confidence * severity_score_ref irreparable irreversible longterm passing timeLoss
  !established && expected ≤ 1.0

/--
  Freedom's gate on a proposal (L136, L74; 8.238): harm imposed on others passes when it is necessary (L55 `NHa`: the plan
  raises value by more than it hurts), and otherwise when `fr_permissible_ref` allows it by kind.
  Specification and theorems: `fr_guard_permissible` (`Proposed/PopulationDirection.lean`); necessity is read off the prediction.
-/
def fr_gate_ref (value hurt irreparable irreversible longterm passing timeLoss confidence : Float) : Bool :=
  (hurt > 0.0 && value > hurt) || fr_permissible_ref irreparable irreversible longterm passing timeLoss confidence

def fr_permissible_params_ref (irreparable irreversible longterm passing timeLoss confidence thConf thHigh sIrr sIrv sLt sPass sTime : Float) : Bool :=
  let established := confidence ≥ thConf && (irreparable > 0.0 || irreversible > 0.0 || longterm > 0.0)
  let expected := confidence * (sIrr * irreparable + sIrv * irreversible + sLt * longterm + sPass * passing + sTime * timeLoss)
  !established && expected ≤ thHigh

/-- Distinct experiences / total. Matches `experiential_variety`. -/
def experiential_variety_ref (stream : List Nat) : Float :=
  if stream.isEmpty then 0.0 else stream.eraseDups.length.toFloat / stream.length.toFloat

/- --- Harm reference points (L54, author's reading) --- -/

/-- Rolling average of the preceding window. Matches `rolling_average`. -/
def rolling_average_ref (window : List Float) : Float :=
  if window.isEmpty then 0.0 else sumFloat window / window.length.toFloat

/-- H falls below its rolling average. Matches `h_harm`. -/
def h_harm_ref (window : List Float) (hNow : Float) : Float :=
  let d := rolling_average_ref window - hNow
  if d > 0.0 then d else 0.0

/-- U falls below its running maximum. Matches `u_harm`. -/
def u_harm_ref (history : List Float) (uNow : Float) : Float :=
  let m := history.foldr (fun a b => if a > b then a else b) uNow
  let d := m - uNow
  if d > 0.0 then d else 0.0

/--
  H := ∫Positive + BiasMitigation + Di (L37). sources: (intensity, bias degree, MM confidence).
  Each source counts (1 − c·b) of its non-negative intensity. Matches `happiness_score`.
-/
def happiness_score_ref (sources : List (Float × Float × Float)) (di : Float) : Float :=
  let pos := sources.map (fun (i, b, c) => (1.0 - c * b) * (if i > 0.0 then i else 0.0))
  sumFloat pos + (if di > 0.0 then di else 0.0)

/- --- Transaction pricing (L82, L83, L86, L99) --- -/

/--
  Resource cost: Σ quantity·unit cost + compute·c + network·n + time·t. Matches `resource_cost`.
  Infrastructure (MM compute, TN bandwidth) is a resource of the action, not a protocol fee.
-/
def resource_cost_ref (physical : List (Float × Float)) (compute network time : Float)
    (computeCost networkCost timeCost : Float) : Float :=
  sumFloat (physical.map (fun (q, c) => q * c)) + computeCost * compute + networkCost * network +
    timeCost * time

/-- L86 price = resource cost − credit + credit·(1 − P) = cost − P·credit. Matches `transaction_price`. -/
def transaction_price_ref (cost credit pWin : Float) : Float :=
  cost - credit + credit * (1.0 - pWin)

/-- L99 supply change = measured good − resource cost − harm. Matches `supply_delta`. -/
def supply_delta_ref (good cost harm : Float) : Float :=
  good - cost - harm

/-- L82 currency efficiency ΔV / (ΔRc + Δt). Matches `competition_efficiency`. -/
def competition_efficiency_ref (dV cost dt : Float) : Float :=
  dV / (cost + dt)

/- --- External Harm Response (L118) --- -/

/-- p_F = min(1, α·Re₊). Matches `p_forgive`. -/
def p_forgive_ref (alpha rePos : Float) : Float :=
  let x := alpha * rePos
  if x < 1.0 then x else 1.0

/-- p_O = min(1 − p_F, δ·Re₋). Matches `p_overreact`. -/
def p_overreact_ref (alpha delta rePos reNeg : Float) : Float :=
  let cap := 1.0 - p_forgive_ref alpha rePos
  let x := delta * reNeg
  if x < cap then x else cap

/-- Expected response h·(1 − p_F + margin·p_O). Matches `ehr_expected_response`. -/
def ehr_expected_response_ref (alpha delta margin h rePos reNeg : Float) : Float :=
  h * (1.0 - p_forgive_ref alpha rePos + margin * p_overreact_ref alpha delta rePos reNeg)

/-- Reparable-only response (L118, `ReparableResponse.h_reparable`; author ruling 8.186(2)): the proportional response,
  never above what can be repaired. Matches `ehr_reparable_response`. -/
def ehr_reparable_response_ref (alpha delta margin h rePos reNeg reparable : Float) : Float :=
  let r := ehr_expected_response_ref alpha delta margin h rePos reNeg
  if r < reparable then r else reparable

/--
  Priority tier schedules (L57–L60, author ruling 8.129): each of understanding, happiness and novelty is split
  across six tiers in priority order and recombined by synergy, so high tiers moving together outclass a larger
  amount in low tiers. Understanding: peak > teachable > meta > median > floor > undirected. Happiness:
  eudaimonic > shareable > satisficing > baseline > median > peak. Novelty: paradigm > point of view > chaotic >
  incremental > perilous > trivial (≈ 0). Weights follow the canonical schedule (`defaultSchedule`, governed);
  novelty's trivial tier is 0 per L60.
-/
def tierScheduleU_ref : List Float := [0.8, 0.6, 0.4, 0.25, 0.15, 0.05]
def tierScheduleH_ref : List Float := [0.8, 0.6, 0.4, 0.25, 0.15, 0.05]
def tierScheduleN_ref : List Float := [0.8, 0.6, 0.4, 0.25, 0.15, 0.0]

/-- One quantity through its tiers: Sy([(x_i, w_i, w_i)]) with gains and losses weighted alike (L13, w₋ = w₊). -/
def tiered_ref (xs sched : List Float) (lambda kappa qPlus qMinus : Float) : Float :=
  Sy_signed_ref (xs.zip (sched.zip sched)) lambda kappa qPlus qMinus

/-- V over tier vectors with given schedules (author, 2026-11-08: each tier's coefficients are governed, and may
  be governed per domain): each quantity synthesised through its own schedule, then V as before. -/
def tiered_value_sched_ref (u h n su sh sn : List Float) (alpha beta gamma haWt lambda qPlus qMinus : Float) : Float :=
  V_ref (tiered_ref u su lambda 1.0 qPlus qMinus) (tiered_ref h sh lambda 1.0 qPlus qMinus)
        (tiered_ref n sn lambda 1.0 qPlus qMinus) alpha beta gamma haWt lambda qPlus qMinus

/-- V over tier vectors (L63 with L57–L60) at the default schedules. -/
def tiered_value_ref (u h n : List Float) (alpha beta gamma haWt lambda qPlus qMinus : Float) : Float :=
  V_ref (tiered_ref u tierScheduleU_ref lambda 1.0 qPlus qMinus)
        (tiered_ref h tierScheduleH_ref lambda 1.0 qPlus qMinus)
        (tiered_ref n tierScheduleN_ref lambda 1.0 qPlus qMinus)
        alpha beta gamma haWt lambda qPlus qMinus
/-- Meta levels compound on a bell curve (author, 2026-11-08, on 8.131): the meta tier's weight is multiplied by
  `1 + amp * exp(-(level - peak)^2 / (2 * width^2))`; practical meta levels (learning to learn, teaching how to learn)
  accelerate understanding's acquisition and transmission, deeper levels grow esoteric and the boost fades. `amp`,
  `peak` and `width` are governed, to be discovered. -/
def meta_multiplier_ref (level amp peak width : Float) : Float :=
  if width <= 0.0 then 1.0
  else 1.0 + amp * det_exp (-((level - peak) * (level - peak)) / (2.0 * width * width))

end BenefutureReference
