/-
  BenefutureReference.Domains
  Computable reference for domain profiles and attribution (L22, L101), over Float. Mirrors
  `PartitionOfUnity` (Ontology.Domain) and `compute_hPos`, `compute_hNeg`, `action_decay_rate`
  (Ontology.Reputation).
-/

import BenefutureReference.FloatDet

namespace BenefutureReference

/-- A domain profile is a partition of unity: non-negative shares summing to 1 (to 1e-9). -/
def profile_valid_ref (shares : Array Float) : Bool :=
  shares.size > 0 && shares.all (· ≥ 0.0) &&
    (let s := shares.foldl (· + ·) 0.0; (s - 1.0).abs ≤ 1e-9)

/--
  What an action attributes to one leaf domain: its share there × the entity's causal
  contribution × the contribution (positive and negative are attributed separately).
-/
def attribute_ref (share cc contribution : Float) : Float := share * (cc * contribution)

/-- Relevance decays at the rate of its sign: gains at λ₊, losses at λ₋. -/
def decay_rate_for_ref (signed lambdaPos lambdaNeg : Float) : Float :=
  if signed ≥ 0.0 then lambdaPos else lambdaNeg

/--
  An action's profile, assigned by currency metric models from its measured causal signature
  (L22: classification from measured proclivities, not declaration). `dists` are the distances
  from the action's signature to each domain's. Domains within `threshold` share the profile by
  closeness, `exp(-(d² - d_min²) / temperature)` normalised, so the nearest match anchors the scale
  and a match never underflows to none. With no match the action is new to every domain: the
  profile is all StandCoin, the unspecialized currency (the extra last entry), and the action is
  flagged for adjudication. The result has `dists.size + 1` entries and is a partition of unity.
-/
def classify_ref (dists : Array Float) (threshold temperature : Float) : Array Float :=
  let matched := dists.filter (· ≤ threshold)
  if matched.isEmpty then (dists.map fun _ => 0.0).push 1.0
  else
    let m := matched.foldl min matched[0]!
    let w := dists.map fun d => if d ≤ threshold then det_exp (-(d * d - m * m) / temperature) else 0.0
    let s := w.foldl (· + ·) 0.0
    (w.map (· / s)).push 0.0

/--
  Accumulation threshold of a balance in one domain (L103: AccumThresh(Re, ...)): a base plus a
  share of the entity's positive relevance there. Equity and goal terms come with governance.
-/
def accumulation_threshold_ref (base factor relevance : Float) : Float :=
  base + factor * max relevance 0.0

/-- Balance overflow (L103): the part of a balance above its threshold, reinvested in the domain. -/
def overflow_ref (balance threshold : Float) : Float := max (balance - threshold) 0.0

/-!
  The domain network (Ontology.Domain [R]: leaves hold shares, parents are fuzzy sets of leaves
  with degrees μ; Proposed.DomainHierarchy [P]: μ from memory as fuzzy subsethood; author rulings,
  BACKPROPAGATION 8.3, 8.4, 8.8). Parents are indexed 0..P-1 and leaves 0..L-1; `mu` is row-major,
  parents × leaves. Shares are laid out as L leaves, then P parent residuals, then the root
  (StandCoin).
-/

def mu_at (mu : Array Float) (nLeaves p l : Nat) : Float := mu.getD (p * nLeaves + l) 0.0

/-- An action's membership in a parent from causal signature overlap: its projection on the
    parent's signature, clamped to [0, 1]. -/
def projection_membership_ref (sig parent : Array Float) : Float :=
  let dot := (sig.zip parent).foldl (fun a (x, y) => a + x * y) 0.0
  let nn := parent.foldl (fun a y => a + y * y) 0.0
  if nn ≤ 0.0 then 0.0 else max 0.0 (min 1.0 (dot / nn))

/--
  Classification by descent through the network. Parents whose membership reaches
  `parentThreshold` match; the candidate leaves are their members (μ ≥ `muMin`), or, when no parent
  matches, the leaves belonging to no parent. Candidates share the action by closeness
  (`classify_ref`); what no candidate takes stays with the matched parents in proportion to
  membership (stuck at a branch), or at the root when no parent matched. A partition of unity.
-/
def classify_network_ref (parentMem leafDists mu : Array Float)
    (parentThreshold muMin leafThreshold temperature : Float) : Array Float :=
  let np := parentMem.size
  let nl := leafDists.size
  let matched := (List.range np).filter fun p => parentMem.getD p 0.0 ≥ parentThreshold
  let candidate (l : Nat) : Bool :=
    if matched.isEmpty then (List.range np).all fun p => mu_at mu nl p l < muMin
    else matched.any fun p => mu_at mu nl p l ≥ muMin
  let cands := ((List.range nl).filter candidate).toArray
  let w := if cands.isEmpty then #[1.0]
    else classify_ref (cands.map fun l => leafDists.getD l 0.0) leafThreshold temperature
  let out := (List.range cands.size).foldl (fun o k => o.set! (cands.getD k 0) (w.getD k 0.0))
    (Array.replicate (nl + np + 1) 0.0)
  let resid := w.getD cands.size 0.0
  if matched.isEmpty then out.modify (nl + np) (· + resid)
  else
    let tot := matched.foldl (fun a p => a + parentMem.getD p 0.0) 0.0
    matched.foldl (fun o p => o.modify (nl + p) (· + resid * parentMem.getD p 0.0 / tot)) out

/--
  Pricing by fallback (L82: a currency exists in a domain only while a model there qualifies). An
  ineligible leaf's share moves to its eligible parents in proportion to μ, or to the root when it
  has none; an ineligible parent's residual moves to the root. The root, StandCoin, predicts no
  value: what reaches it is charged resource cost only.
-/
def fallback_network_ref (mu : Array Float) (leafOk parentOk : Array Bool) (shares : Array Float) :
    Array Float :=
  let nl := leafOk.size
  let np := parentOk.size
  let root := nl + np
  let out := (List.range nl).foldl (fun o l =>
    let s := shares.getD l 0.0
    if leafOk.getD l false then o.modify l (· + s)
    else
      let ps := (List.range np).filter fun p => parentOk.getD p false && mu_at mu nl p l > 0.0
      let tot := ps.foldl (fun a p => a + mu_at mu nl p l) 0.0
      if tot ≤ 0.0 then o.modify root (· + s)
      else ps.foldl (fun o p => o.modify (nl + p) (· + s * mu_at mu nl p l / tot)) o)
    (Array.replicate (nl + np + 1) 0.0)
  let out := (List.range np).foldl
    (fun o p => o.modify (if parentOk.getD p false then nl + p else root) (· + shares.getD (nl + p) 0.0)) out
  out.modify root (· + shares.getD root 0.0)

/-- Aggregate at a parent (Ontology.Domain `aggregate_at_parent`): Σ_leaf μ_p(leaf) · amount(leaf). -/
def aggregate_at_parent_ref (muRow leafAmounts : Array Float) : Float :=
  (muRow.zip leafAmounts).foldl (fun a (m, x) => a + m * x) 0.0

/-- Fuzzy subsethood of x in y over remembered actions (Proposed.DomainHierarchy [P]):
    Σ min(m_x, m_y)·CE / Σ m_x·CE, zero without evidence. -/
def subsethood_ref (mx my ce : Array Float) : Float :=
  let den := (mx.zip ce).foldl (fun a (m, c) => a + m * c) 0.0
  let num := ((mx.zip my).zip ce).foldl (fun a ((x, y), c) => a + min x y * c) 0.0
  if den ≤ 0.0 then 0.0 else num / den

/-- An overlap degree as a long-term rolling average of memberships (author ruling,
    BACKPROPAGATION 8.12): each logged action moves μ_p(leaf) toward its share of the action that
    also lies in p, by `rate` × its membership in the leaf, μ + rate · (min(m_leaf, m_p) − m_leaf · μ).
    Averaged over many actions this is the subsethood above; an action outside the leaf leaves μ
    untouched, so domains never fade, and overlaps shift only as reality does. -/
def membership_rolling_ref (mu mLeaf mParent rate : Float) : Float :=
  max 0.0 (min 1.0 (mu + rate * (min mLeaf mParent - mLeaf * mu)))

/-- A model's accuracy in [0, 1] from its score (negative mean squared error): 1 / (1 + RMSE). It is
    also the confidence that splits escrow. -/
def accuracy_ref (score : Float) : Float := 1.0 / (1.0 + Float.sqrt (max (-score) 0.0))

/-- The standard normal distribution function, by Abramowitz and Stegun 7.1.26 for erf (absolute
    error below 1.5e-7). -/
def normal_cdf_ref (x : Float) : Float :=
  let z := x.abs / Float.sqrt 2.0
  let t := 1.0 / (1.0 + 0.3275911 * z)
  let poly := t * (0.254829592 + t * (-0.284496736 + t * (1.421413741 + t * (-1.453152027 + t * 1.061405429))))
  let erf := 1.0 - poly * det_exp (-(z * z))
  if x ≥ 0.0 then 0.5 * (1.0 + erf) else 0.5 * (1.0 - erf)

/-- A model's credence that an action's assessed value is positive (L84: P(As(V, A, t0) > 0);
    author rulings 8.35, 8.36): its predicted value over its own uncertainty, through the normal
    distribution function. No uncertainty is the greatest credence allowed in the predicted sign;
    infinite uncertainty is a coin toss. Truth levels never reach 1 (author ruling 8.33): credence
    stays within [1 − cap, cap]. -/
def credence_ref (predicted uncertainty cap : Float) : Float :=
  let c := if uncertainty == 0.0 then (if predicted > 0.0 then 1.0 else if predicted < 0.0 then 0.0 else 0.5)
           else normal_cdf_ref (predicted / uncertainty)
  max (1.0 - cap) (min cap c)

/-- A model's credence from its record ([P], finding 8.58-c): the share of its past value errors
    (predicted less measured) below its prediction, since the true value is the prediction less the
    error; a tie counts half. Distribution-free, so calibrated by its own record: one heavy-tailed
    error moves it by at most 1 / n, where the root mean square that `credence_ref` reads can turn
    every credence into a coin toss. With normal errors it tends to `credence_ref` over their
    spread, its limiting case. No record is a coin toss; within [1 − cap, cap] (8.33). -/
def record_credence_ref (predicted : Float) (errors : Array Float) (cap : Float) : Float := Id.run do
  if errors.size == 0 then return max (1.0 - cap) (min cap 0.5)
  let mut below := 0.0
  for e in errors do
    if e < predicted then below := below + 1.0
    else if e == predicted then below := below + 0.5
  return max (1.0 - cap) (min cap (below / errors.size.toFloat))

/-- A chooser's prediction skill over the domain's model ([P], 8.69): every choice (proposing,
    funding, delegating, voting, accepting a quote) is a prediction that its outcome is good, with
    the chooser's credence beside the model's credence on the same choice. Skill is
    1 − Brier(chooser) / Brier(model): 0 where the chooser only follows the model (so safe choices
    the model already called earn nothing), positive where it beats it, negative where it does
    worse, never above 1. A model that scored perfectly leaves nothing to beat: skill 0. No choices:
    no skill. -/
def choice_skill_ref (credences modelCredences outcomes : Array Float) : Float := Id.run do
  let n := min credences.size (min modelCredences.size outcomes.size)
  if n == 0 then return 0.0
  let mut bc := 0.0
  let mut bm := 0.0
  for i in [0:n] do
    let ec := credences[i]! - outcomes[i]!
    let em := modelCredences[i]! - outcomes[i]!
    bc := bc + ec * ec
    bm := bm + em * em
  if bm == 0.0 then return 0.0
  return 1.0 - bc / bm

/-- The half-life over which a domain's accuracy is averaged (author ruling 8.85): `refHalflife` steps at
    the reference transaction rate `refRate`, scaled by `(refRate / rate) ^ mute`. With `mute` = 1 every
    domain averages over the same effective number of records; with 0, over the same time. Between them
    (muted), a very busy domain keeps a longer horizon than a fixed record count would give it (less
    volatile) and a very slow one a shorter one (it pivots faster). No transactions yet: the reference. -/
def decay_halflife_ref (rate refRate refHalflife mute : Float) : Float :=
  if rate ≤ 0.0 || refRate ≤ 0.0 then refHalflife else refHalflife * det_pow (refRate / rate) mute

/-- A record's weight at `age` steps under half-life `h`: 2^(−age / h). -/
def decay_weight_ref (age h : Float) : Float := det_pow 2.0 (-(max age 0.0) / h)

/-- Accuracy as the quality of credences (`credence_accuracy_ref`), each record weighted by its age
    under half-life `h` (author ruling 8.85): 1 − weighted Brier / 0.25, floored at 0; no record, 0. -/
def decayed_accuracy_ref (credences outcomes ages : Array Float) (h : Float) : Float := Id.run do
  let n := min credences.size (min outcomes.size ages.size)
  let mut sw := 0.0
  let mut sb := 0.0
  for i in [0:n] do
    let w := decay_weight_ref ages[i]! h
    let e := credences[i]! - outcomes[i]!
    sw := sw + w
    sb := sb + w * e * e
  if sw ≤ 0.0 then return 0.0
  return max 0.0 (1.0 - (sb / sw) / 0.25)

/-- The age-weighted mean of `xs` and its standard error over the effective number of records
    (Σw)² / Σw² (Kish), returned as #[mean, se]; fewer than two effective records give an infinite
    standard error. For comparing models whose records are weighted by age (8.85). -/
def decayed_mean_se_ref (xs ages : Array Float) (h : Float) : Array Float := Id.run do
  let n := min xs.size ages.size
  let mut sw := 0.0
  let mut sw2 := 0.0
  let mut sx := 0.0
  for i in [0:n] do
    let w := decay_weight_ref ages[i]! h
    sw := sw + w
    sw2 := sw2 + w * w
    sx := sx + w * xs[i]!
  if sw ≤ 0.0 then return #[0.0, 1.0e300]
  let m := sx / sw
  let mut sv := 0.0
  for i in [0:n] do
    let w := decay_weight_ref ages[i]! h
    sv := sv + w * sq (xs[i]! - m)
  let neff := sw * sw / sw2
  if neff < 2.0 then return #[m, 1.0e300]
  return #[m, Float.sqrt (sv / sw * neff / (neff - 1.0) / neff)]

/-- The ratchet on a domain's status bar (author ruling 8.84): when at least `k` models have accuracy at
    or above the bar, it rises to the `k`-th best accuracy less `margin`, so `k` models still clear it;
    otherwise it holds. It never falls by this rule. -/
def ratchet_bar_ref (accuracies : Array Float) (bar : Float) (k : Nat) (margin : Float) : Float := Id.run do
  if k == 0 then return bar
  let above := (accuracies.filter (fun a => a ≥ bar)).qsort (fun a b => a > b)
  if above.size < k then return bar
  return max bar (above[k - 1]! - margin)

/-- Accuracy as the quality of credences (author rulings 8.35, 8.36): 1 − Brier / 0.25, the Brier
    score of random guessing (credence 0.5); 0 is random, 1 perfect (generally unattainable); worse
    than random scores 0; no record, no accuracy. -/
def credence_accuracy_ref (credences outcomes : Array Float) : Float := Id.run do
  let n := min credences.size outcomes.size
  if n == 0 then return 0.0
  let mut b := 0.0
  for i in [0:n] do
    let e := credences[i]! - outcomes[i]!
    b := b + e * e
  return max 0.0 (1.0 - (b / n.toFloat) / 0.25)

/-- Currency eligibility (L82, author ruling): an established domain's model qualifies at
    `threshold`; a novel domain's, after its score-only phase of `minRecords` scored predictions,
    at `novelThreshold`, never below 0.55 (author ruling 8.35: that floor is for discovering what has
    no precedent; established sub-domains need 0.9 or more, new or coarse ones 0.75 or more). -/
def currency_eligible_ref (accuracy records minRecords : Float) (novel : Bool)
    (threshold novelThreshold novelFloor : Float) : Bool :=
  if novel then records ≥ minRecords && accuracy ≥ max novelThreshold novelFloor else accuracy ≥ threshold

/-- The status bar relative to the alternative (author ruling 8.41, refining 8.35): a leaf model
    backs its currency if it is at least as accurate as the qualified currency its work would
    otherwise fall to (`alternative`; the coarse bar when none, StandCoin pricing no value), up to
    the established bar, and never below the coarse bar. -/
def relative_bar_ref (established coarse alternative : Float) : Float :=
  max coarse (min established alternative)

/-- Murphy decomposition of the Brier score of credences against outcomes (author ruling 8.177), each record weighted by its age
    under half-life `h` (the decayed weighting of 8.85) and credences binned into `bins` equal bins on [0, 1]. Returns
    #[reliability, resolution, uncertainty, base rate]: reliability is the weighted mean squared gap between a bin's mean credence
    and its mean outcome (0 when calibrated), resolution the weighted spread of the bins' mean outcomes around the base rate (0 for a
    climatology-only forecaster), uncertainty the weighted variance of the outcomes. No weight gives all zeros. -/
def decayed_murphy_ref (credences outcomes ages : Array Float) (h : Float) (bins : Nat) : Array Float := Id.run do
  let n := min credences.size (min outcomes.size ages.size)
  let nb := max bins 1
  let mut sw := 0.0
  let mut so := 0.0
  let mut bw := Array.replicate nb 0.0
  let mut bf := Array.replicate nb 0.0
  let mut bo := Array.replicate nb 0.0
  for i in [0:n] do
    let w := decay_weight_ref ages[i]! h
    let f := min 1.0 (max 0.0 credences[i]!)
    let k := min (nb - 1) (Float.floor (f * nb.toFloat)).toUInt64.toNat
    sw := sw + w
    so := so + w * outcomes[i]!
    bw := bw.set! k (bw[k]! + w)
    bf := bf.set! k (bf[k]! + w * f)
    bo := bo.set! k (bo[k]! + w * outcomes[i]!)
  if sw ≤ 0.0 then return #[0.0, 0.0, 0.0, 0.0]
  let base := so / sw
  let mut rel := 0.0
  let mut res := 0.0
  for k in [0:nb] do
    if bw[k]! > 0.0 then
      let gap := bf[k]! / bw[k]! - bo[k]! / bw[k]!
      let spread := bo[k]! / bw[k]! - base
      rel := rel + bw[k]! * gap * gap / sw
      res := res + bw[k]! * spread * spread / sw
  let mut unc := 0.0
  for i in [0:n] do
    let w := decay_weight_ref ages[i]! h
    let d := outcomes[i]! - base
    unc := unc + w * d * d / sw
  return #[rel, res, unc, base]

/-- The status bar as calibration plus resolution (author ruling 8.177, replacing 1 - Brier): a model clears the bar when it has at
    least `minRecords` records (and one), its calibration `1 - reliability / 0.25` reaches the bar (`threshold`, or a novel domain's
    `max novelThreshold novelFloor`), and its resolution beats the domain's base rate by the domain's margin: resolution at least
    `resMargin` times the uncertainty (a climatology-only forecaster has resolution 0 and never clears a positive margin). -/
def murphy_eligible_ref (reliability resolution uncertainty records minRecords : Float) (novel : Bool)
    (threshold novelThreshold novelFloor resMargin : Float) : Bool :=
  let bar := if novel then max novelThreshold novelFloor else threshold
  records ≥ max minRecords 1.0 && 1.0 - reliability / 0.25 ≥ bar && resolution ≥ resMargin * uncertainty

/-- Resolution detectability test (author ruling 8.179, replacing the fixed resolution margin of 8.177). Credences are cut into
    `bins` quantile bins by rank (ties stay together, so a forecaster that repeats one value occupies one bin), each record weighted
    by its age under half-life `h`. Returns #[resolution, needed, uncertainty, margin, base rate]:
    * resolution: the weighted spread of the occupied bins' mean outcomes around the base rate;
    * needed: the resolution that beats chance at `z` combined standard errors: the null bias (occupied bins - 1) * uncertainty / n_eff
      (the resolution a no-skill forecaster shows by chance) plus `z` times the square root of the delta-method variance
      sum_k 4 (w_k / W)^2 (o_k - base)^2 o_k (1 - o_k) / n_k plus the null variance 2 (K - 1) (uncertainty / n_eff)^2 (the delta
      term vanishes at no skill, so the null term keeps the test honest there); n_eff = (sum w)^2 / sum w^2 is the effective count;
    * uncertainty: the weighted variance of the outcomes;
    * margin: the smallest resolution detectable at this sample size, (K - 1 + z sqrt (2 (K - 1))) * 0.25 / n_eff over the nominal
      bins K = min bins (floor n_eff), at the worst-case outcome variance 0.25. It shrinks as 1 / n_eff, so the bar ratchets with
      evidence (8.84).
    Closed-form delta method over a deterministic bootstrap: no resampling stream to pin, and only + - * / sqrt in fixed order. -/
def resolution_test_ref (credences outcomes ages : Array Float) (h : Float) (bins : Nat) (z : Float) : Array Float := Id.run do
  let n := min credences.size (min outcomes.size ages.size)
  let nb := max bins 1
  let w := (Array.range n).map fun i => decay_weight_ref ages[i]! h
  let f := (Array.range n).map fun i => min 1.0 (max 0.0 credences[i]!)
  let sw := w.foldl (· + ·) 0.0
  let sw2 := w.foldl (fun a x => a + x * x) 0.0
  if sw ≤ 0.0 || sw2 ≤ 0.0 then return #[0.0, 0.0, 0.0, 0.0, 0.0]
  let order := (Array.range n).qsort fun a b => f[a]! < f[b]! || (f[a]! == f[b]! && a < b)
  let mut bw := Array.replicate nb 0.0
  let mut bw2 := Array.replicate nb 0.0
  let mut bo := Array.replicate nb 0.0
  let mut start := 0
  for r in [0:n] do
    let i := order[r]!
    if r > 0 && f[i]! != f[order[r - 1]!]! then start := r
    let k := min (nb - 1) (start * nb / n)
    bw := bw.set! k (bw[k]! + w[i]!)
    bw2 := bw2.set! k (bw2[k]! + w[i]! * w[i]!)
    bo := bo.set! k (bo[k]! + w[i]! * outcomes[i]!)
  let mut so := 0.0
  for i in [0:n] do so := so + w[i]! * outcomes[i]!
  let base := so / sw
  let mut unc := 0.0
  for i in [0:n] do
    let d := outcomes[i]! - base
    unc := unc + w[i]! * d * d / sw
  let neff := sw * sw / sw2
  let mut res := 0.0
  let mut vd := 0.0
  let mut occ := 0.0
  for k in [0:nb] do
    if bw[k]! > 0.0 then
      occ := occ + 1.0
      let ok := bo[k]! / bw[k]!
      let d := ok - base
      let share := bw[k]! / sw
      let nk := bw[k]! * bw[k]! / bw2[k]!
      res := res + share * d * d
      vd := vd + 4.0 * share * share * d * d * ok * (1.0 - ok) / nk
  let unit := unc / neff
  let needed := (occ - 1.0) * unit + z * Float.sqrt (vd + 2.0 * (occ - 1.0) * unit * unit)
  let kNom := max 1.0 (min nb.toFloat (Float.floor neff))
  let margin := (kNom - 1.0 + z * Float.sqrt (2.0 * (kNom - 1.0))) * 0.25 / neff
  return #[res, needed, unc, margin, base]

/-- The status bar as calibration plus detectable resolution (author ruling 8.179, replacing `murphy_eligible_ref`'s fixed margin):
    returns 0 when the model fails, 1 when it clears, 2 when it clears as the base-rate forecast. It needs at least `minRecords`
    records (and one) and calibration `1 - reliability / 0.25` at the bar (`threshold`, or a novel domain's
    `max novelThreshold novelFloor`), and then either (1) resolution exceeds `needed` (z combined standard errors), or (2) the
    uncertainty is within the smallest resolution detectable at the sample size (`margin`): the base-rate forecast is the correct
    model and the domain opens flagged. A resolution of zero never clears by (1). -/
def murphy_gate_ref (reliability resolution needed uncertainty margin records minRecords : Float) (novel : Bool)
    (threshold novelThreshold novelFloor : Float) : UInt8 :=
  let bar := if novel then max novelThreshold novelFloor else threshold
  if records ≥ max minRecords 1.0 && 1.0 - reliability / 0.25 ≥ bar then
    if resolution > 0.0 && resolution > needed then 1 else if uncertainty ≤ margin then 2 else 0
  else 0

/-- Per-domain converge gate (author ruling 8.176): a domain's economy starts when that domain is active
    and its model has converged (cleared that domain's status bar with significance); a domain below its
    bar stays in score-only start. Flags are read pairwise; a missing `converged` entry counts as not converged. -/
def domain_open_ref (active converged : Array Bool) : Array Bool :=
  (Array.range active.size).map fun j => active[j]! && converged.getD j false

/-- The economy starts as soon as any domain's gate is open (ruling 8.176). -/
def economy_open_ref (opened : Array Bool) : Bool := opened.any id

/-- The earlier all-domains conjunction (limiting case, kept as the counterexample): the economy starts only
    when some domain is active and every active domain has converged. -/
def economy_open_all_ref (active converged : Array Bool) : Bool :=
  active.any id && (Array.range active.size).all fun j => !active[j]! || converged.getD j false

/--
  Extraction rate of renewable resources relative to the founding state (8.222): the product of a term in the working
  population and one in mean understanding, each linear at the founding state with its own elasticity and floored at zero,
  saturating above 1 at `1 + ceiling`. Moves up and down; no workers extract nothing when `eWork = 1`.
-/
def extraction_multiplier_ref (workers workers0 under under0 eWork eUnder ceiling : Float) : Float :=
  let rw := if workers0 > 0 then workers / workers0 else 1
  let ru := if under0 > 0 then under / under0 else 1
  let raw := max 0 (1 + eWork * (rw - 1)) * max 0 (1 + eUnder * (ru - 1))
  if raw ≤ 1 then raw else
    let d := raw - 1
    if ceiling > 0 then 1 + d * ceiling / (ceiling + d) else 1

/--
  The extraction rate is a state of the civilization (8.222): each step it moves towards its target by at most `speed` times
  itself, up or down, since extraction capacity is built and lost gradually.
-/
def extraction_step_ref (rate target speed : Float) : Float :=
  let most := speed * rate
  if target - rate > most then rate + most else if rate - target > most then rate - most else target

/--
  Physical units an action draws and is priced for (8.221, 8.222), classed by output: understanding is shared, not moved, so
  it draws once; happiness is rival and draws per head. `uPos` is the sum of positive understanding effects, `hAbs` the sum of
  happiness effects in absolute value; a plan with no positive understanding draws by the head.
-/
def draw_units_ref (uPos hAbs heads : Float) : Float :=
  if heads ≤ 0 then 0 else
    let t := uPos + hAbs
    let w := if t > 0 then uPos / t else 0
    w + (1 - w) * heads

/--
  Whether a birth's care is assured (8.216, 8.229, 8.232): the care of every living dependant with the newcomer fits the
  expected monthly flow (`care` is one full share; `dependants` counts each at its age's share of it, the newcomer at a full
  one, 8.239), and the stock held at the start of the month, after the care of those there are, still covers
  `buffer` months of care for all of them with the newcomer. `buffer` is the first instance of resource accounting's
  surplus (8.233); at 0 only "care fits this month" is left.
-/
def birth_admit_ref (flow stock care dependants buffer : Float) : Bool :=
  decide (care * (dependants + 1) ≤ flow) && decide (buffer * care * (dependants + 1) ≤ stock - care * dependants)

/--
  Resource cost by availability (L83, StandCoin: charges resource cost as per availability): the
  base rate scaled by capacity over what remains, with what remains floored at a thousandth of
  capacity so exhaustion is dear but finite.
-/
def scarcity_cost_ref (base available capacity floorShare : Float) : Float :=
  base * capacity / max available (capacity * floorShare)

/-- Time-decayed record credence (8.85, 8.58-c): age-weighted share of past value errors (`predicted - measured`)
    below `predicted` (ties count half), under half-life `h`, clamped to `[1 - cap, cap]`. -/
def decayed_record_credence_ref (predicted : Float) (errors ages : Array Float) (h cap : Float) : Float := Id.run do
  let n := min errors.size ages.size
  if n == 0 then return max (1.0 - cap) (min cap 0.5)
  let mut below := 0.0
  let mut sw := 0.0
  for i in [0:n] do
    let w := decay_weight_ref ages[i]! h
    let e := errors[i]!
    if e < predicted then below := below + w
    else if e == predicted then below := below + 0.5 * w
    sw := sw + w
  if sw ≤ 0.0 then return max (1.0 - cap) (min cap 0.5)
  return max (1.0 - cap) (min cap (below / sw))

/-- Time-decayed root mean square of `errors` under half-life `h` (8.85). -/
def decayed_rms_ref (errors ages : Array Float) (h : Float) : Float := Id.run do
  let n := min errors.size ages.size
  let mut wSum := 0.0
  let mut wSq := 0.0
  for i in [0:n] do
    let w := decay_weight_ref ages[i]! h
    wSum := wSum + w
    wSq := wSq + w * errors[i]! * errors[i]!
  if wSum <= 0.0 then return 0.0
  else return Float.sqrt (wSq / wSum)

/-- Pinball loss for quantile `q` in (0, 1): (y - y_hat) * (q - I(y < y_hat)) (Koenker & Bassett 1978; DATA §16b). -/
def pinball_loss_ref (q predicted outcome : Float) : Float :=
  let diff := outcome - predicted
  if diff ≥ 0.0 then q * diff else (q - 1.0) * diff

/-- Quantile score across multiple evaluated forecasts: 1 / (1 + mean pinball loss / scale), in [0, 1]. -/
def quantile_score_ref (quantiles predictions outcomes : Array Float) (scale : Float) : Float := Id.run do
  let n := min quantiles.size (min predictions.size outcomes.size)
  if n == 0 || scale ≤ 0.0 then return 0.0
  let mut tot := 0.0
  for i in [0:n] do
    let q := quantiles[i]!
    let p := predictions[i]!
    let y := outcomes[i]!
    tot := tot + pinball_loss_ref q p y
  let mean_loss := tot / n.toFloat
  return 1.0 / (1.0 + mean_loss / scale)

/--
  Empirical-Bayes calibrated credence (Spike D2, L84, `8.58-c`): shrinks `predicted` toward
  the domain's empirical outcome prior `(priorMean, priorVar)` given model error variance `errVar`
  before evaluating normal CDF credence within `[1 - cap, cap]`.
-/
def eb_credence_ref (predicted errVar priorMean priorVar cap : Float) : Float :=
  let w :=
    if priorVar ≤ 0.0 then 0.0
    else if errVar ≤ 0.0 then 1.0
    else priorVar / (priorVar + errVar)
  let postMean := w * predicted + (1.0 - w) * priorMean
  let postVar :=
    if priorVar ≤ 0.0 || errVar ≤ 0.0 then 0.0
    else priorVar * errVar / (priorVar + errVar)
  credence_ref postMean (Float.sqrt postVar) cap

end BenefutureReference
