import BenefutureReference.Domains
import BenefutureReference.FloatDet

/-
  BenefutureReference.Records
  Computable reference for rules that read or write records: the reputation a vote earns, the
  delegate audit, a source's weight in deliberation, trickle-down of understanding, the ledgers'
  negative share and one record's credence score.
-/

namespace BenefutureReference

/-- The reputation a vote earns once its decision's optimality is apparent (author rulings 8.29,
    8.48): ±`value` × the domain's scale × voters × the weight share it cast (its causal contribution
    to the decision). -/
def vote_reputation_ref (right : Bool) (value scale voters held total : Float) : Float :=
  (if right then 1.0 else -1.0) * value * scale * voters * held / total

/-- The delegate audit (L114): a delegate is passed over once its record holds at least
    `minRecords` apparent votes and the share right falls below `threshold`. -/
def audited_out_ref (rights records minRecords threshold : Float) : Bool :=
  records ≥ minRecords && rights / records < threshold

/-- A source's weight in deliberation (8.43, 8.44): log-odds of its record's accuracy over the rolling
    net of rights and wrongs, smoothed (Nitzan and Paroush, 1982); no better than chance, no weight. -/
def source_weight_ref (rights wrongs : Float) : Float :=
  let q := (rights + 1.0) / (rights + wrongs + 2.0)
  max 0.0 (det_log (q / (1.0 - q)))

/-- An event's probability from an as-of record of `k` occurrences in `n` trials, smoothed by
    Laplace's rule of succession ((k + 1) / (n + 2)): no record gives a coin toss, and no finite record
    gives certainty (8.33). Used by the decision replay (8.87) to price options' scenarios. -/
def event_rate_ref (k n : Float) : Float := (k + 1.0) / (n + 2.0)

/-- Sources' probabilities for one event pooled by their record weights (`source_weight_ref`); with no
    weight anywhere, the plain mean. -/
def pooled_probability_ref (probs weights : Array Float) : Float := Id.run do
  let n := min probs.size weights.size
  if n == 0 then return 0.5
  let mut sw := 0.0
  let mut sp := 0.0
  for i in [0:n] do
    sw := sw + weights[i]!
    sp := sp + weights[i]! * probs[i]!
  if sw ≤ 0.0 then return (probs.foldl (· + ·) 0.0) / n.toFloat
  return sp / sw

/-- An option's expected effect over its scenarios: Σ probability × effect. -/
def expected_effect_ref (probs effects : Array Float) : Float := Id.run do
  let mut e := 0.0
  for i in [0:min probs.size effects.size] do
    e := e + probs[i]! * effects[i]!
  return e

/-- Strong per-being reading over the long-term projection, with understanding offsetting happiness
    (author ruling 8.116). `du`, `dh`: a being's (or group's) change against inaction; projected long
    term, happiness adapts (× `retention`) and understanding compounds (× `compounding`). An
    understanding loss is never offset. A happiness loss is admissible if the projected understanding
    gain covers it with a premium that grows with its size (need = loss × (1 + relative loss /
    `offset_scale`)), and only while the relative loss (over the baseline `base_h`) stays within the
    soft bar `soft_bar`, unless the drop is necessary harm (`nha`). -/
def lt_offset_admissible_ref (du dh base_h : Float) (nha : Bool) (retention compounding offset_scale soft_bar : Float) : Bool :=
  let duL := du * compounding
  let dhL := dh * retention
  if duL < -1e-9 then false
  else if dhL >= -1e-9 then true
  else
    let loss := -dhL
    let rel := if base_h > 0.0 then loss / base_h else loss
    if rel > soft_bar && !nha then false
    else duL >= loss * (1.0 + rel / offset_scale)

/-- Irreparable harm in death-equivalents (author, on 8.124 and 8.126): a group's expected deaths plus the generational
    share of its long-term understanding loss (never regained, or too late for later synergistic breakthroughs:
    the loss × compounding × `persistence`; a recoverable loss is not irreparable), counted as the share of a life's understanding and happiness it
    takes (a death takes both to zero), over the group's population (`pop` in irreparable units). -/
def irreparable_equivalent_ref (deaths du pop base_u base_h compounding persistence : Float) : Float :=
  let loss := if du < 0.0 then -du * compounding * persistence else 0.0
  let life := base_u + base_h
  deaths + (if life > 0.0 then pop * loss / life else 0.0)

/-- Policy-level irreparable harm (author ruling 8.124): among a decision's options, one whose expected
    irreparable harm (aggregate, net of survival it adds elsewhere) exceeds the least such harm by more than
    `tol` is blocked, unless the excess is necessary harm. Individual risk-taking stays under the per-being
    freedom gate. -/
def irreparable_blocked_ref (harm least tol : Float) (nha : Bool) : Bool :=
  harm > least + tol && !nha

/-- A confidence ballot's weight (LqCfdBfDm, author ruling 8.121): the voter's weight × the calibration of its
    confidence record (PrAcc of its past confidences, as a slope in [0, 2]) × its stated log-odds, capped at
    ±`cap`. Stated confidence counts only as far as it has proved calibrated. -/
def cfd_ballot_weight_ref (vw calibration logodds cap : Float) : Float :=
  let l := if logodds > cap then cap else if logodds < -cap then -cap else logodds
  let c := if calibration < 0.0 then 0.0 else if calibration > 2.0 then 2.0 else calibration
  vw * c * l

/-- Environmental health harm (author ruling 8.118): an option, inaction included, is blocked when its
    projected health harm through environmental pathways exceeds the least such harm among the options
    available by more than `tol`, unless that excess is necessary harm. -/
def env_health_blocked_ref (harm least tol : Float) (nha : Bool) : Bool :=
  harm > least + tol && !nha

/-- Measurement chains (8.107): the dependency graph of readings must be acyclic. `adj` is an n × n
    row-major matrix, `adj[i*n+j] > 0` meaning reading i takes reading j as input. Kahn's algorithm:
    true when every node can be removed in some order with no remaining inputs. -/
def acyclic_ref (adj : Array Float) (n : Nat) : Bool := Id.run do
  let mut indeg : Array Nat := Array.replicate n 0
  for i in [0:n] do
    for j in [0:n] do
      if adj[i * n + j]! > 0.0 then indeg := indeg.set! i (indeg[i]! + 1)
  let mut removed : Array Bool := Array.replicate n false
  let mut count := 0
  for _ in [0:n] do
    let mut found := n
    for k in [0:n] do
      if found == n && !removed[k]! && indeg[k]! == 0 then found := k
    if found == n then break
    removed := removed.set! found true
    count := count + 1
    for i in [0:n] do
      if adj[i * n + found]! > 0.0 then indeg := indeg.set! i (indeg[i]! - 1)
  return count == n

/-- Overlap-discounted pooling of readings of one quantity (8.107): each reading's credence is divided
    by its total marker overlap with all readings (`overlap` row-major n × n, diagonal 1), so readings
    that share their markers count once between them. Returns [pooled value, total effective credence]. -/
def pooled_reading_ref (values credences overlap : Array Float) : Array Float := Id.run do
  let n := min values.size credences.size
  let mut num := 0.0
  let mut den := 0.0
  for i in [0:n] do
    let mut o := 0.0
    for j in [0:n] do
      o := o + overlap[i * n + j]!
    let w := if o > 0.0 then credences[i]! / o else 0.0
    num := num + w * values[i]!
    den := den + w
  return #[if den > 0.0 then num / den else 0.0, den]

/-- Divergence between chains (8.107): true when some pair of readings differs by more than `z`
    combined standard errors; an automatic audit trigger, and reportable under AdvAp. -/
def chains_diverge_ref (values ses : Array Float) (z : Float) : Bool := Id.run do
  let n := min values.size ses.size
  let mut d := false
  for i in [0:n] do
    for j in [i+1:n] do
      let se := Float.sqrt (sq ses[i]! + sq ses[j]!)
      if se > 0.0 && Float.abs (values[i]! - values[j]!) / se > z then d := true
  return d

/-- Prediction accuracy net of irreducible uncertainty (author ruling 8.103, on 8.102), for an item whose
    outcomes share one probability: 1 − (Brier − ō(1−ō)) / 0.25, clamped to [0, 1]. The Brier score less
    the record's uncertainty term (Murphy 1973) leaves the forecaster's own error, so exact knowledge of a
    fair coin scores 1 rather than 0. Raw accuracy (`credence_accuracy_ref`) still backs currency. -/
def relative_accuracy_ref (credences outcomes : Array Float) : Float := Id.run do
  let n := min credences.size outcomes.size
  if n == 0 then return 0.0
  let mut b := 0.0
  let mut o := 0.0
  for i in [0:n] do
    b := b + sq (credences[i]! - outcomes[i]!)
    o := o + outcomes[i]!
  let nf := n.toFloat
  let ob := o / nf
  let r := 1.0 - (b / nf - ob * (1.0 - ob)) / 0.25
  return if r < 0.0 then 0.0 else if r > 1.0 then 1.0 else r

/-- Pragmatic understanding of a thing by a model (L31; proposal 8.98): the model's map fit to the thing
    times the weighted mean, over the situations and outcomes that matter, of causal explanation ×
    prediction accuracy × (1 − complexity). Weights are P(X|T)·P(i|T,X)·Impact(i); items below the
    significance threshold `th` are left out. No item at or above it: no understanding (0). -/
def pragmatic_understanding_ref (mapFit : Float) (wt ce acc cy : Array Float) (th : Float) : Float := Id.run do
  let n := min (min wt.size ce.size) (min acc.size cy.size)
  let mut num := 0.0
  let mut den := 0.0
  for i in [0:n] do
    if wt[i]! ≥ th then
      num := num + wt[i]! * ce[i]! * acc[i]! * (1.0 - cy[i]!)
      den := den + wt[i]!
  return if den > 0.0 then mapFit * num / den else 0.0

/-- Understanding trickles down and across (author ruling 8.44): a listener weighs a source only if
    the source's weight is at least its own, or, rarely, for novel input. -/
def heard_ref (source own : Float) (novel : Bool) : Float :=
  if source ≥ own || novel then source else 0.0

/-- Heard weights over many sources at once (8.44; the full ContentionMap, author on 8.45): each
    source at or above the listener's own weight counts in full; each weaker one at the novelty
    chance, the expected value of a rare novel input (a mean-field shortcut for a draw per source). -/
def heard_weights_ref (sources : Array Float) (own pNovel : Float) : Array Float :=
  sources.map fun s => if s ≥ own then s else pNovel * s

/-- The ledgers' negative share (8.42.1): losses over gains plus losses, over entries that never
    decay; zero for an empty ledger. -/
def neg_share_ref (gains losses : Float) : Float :=
  if gains + losses > 0.0 then max 0.0 (min 1.0 (losses / (gains + losses))) else 0.0

/-- One record's credence score (8.36): 1 − (credence − outcome)² / 0.25, unclipped; its mean over a
    window, floored at zero, is `credence_accuracy_ref`. -/
def credence_score_ref (credence outcome : Float) : Float :=
  1.0 - sq (credence - outcome) / 0.25

/-- Full support where predictions are scored (Chen, Kash, Ruberry & Shnayder 2014; 8.58-a): when
    predictions select which plans are carried out and only what is carried out is scored, a model
    can misreport unseen on the plans its predictions keep out. Given a uniform draw `u` in [0, 1),
    the governed exploration share and the `n` proposals not carried out, returns the 1-based index of
    the one carried out anyway, or 0 for none: each is explored with chance share / n. -/
def explore_pick_ref (u share : Float) (n : Nat) : Nat :=
  if n == 0 || !(u < share) then 0
  else min n ((u / share * n.toFloat).floor.toUInt64.toNat + 1)

/-- Identity binding (Technology Network): an identity is admitted as bound one-to-one to a distinct
    entity only when at least `quorum` clusters' binding confidences reach the governed threshold
    (methods from at least two clusters); a quorum of zero admits every identity (no binding). -/
def binding_admits_ref (confidences : Array Float) (threshold : Float) (quorum : Nat) : Bool :=
  (confidences.filter (fun c => c ≥ threshold)).size ≥ quorum

/-- Identity binding weighted by attestation record ([P], B2): an attestation is a choice scored
    like any other (8.69), so each cluster's say in the quorum is its attestation skill, clipped to
    [0, 1]: a cluster whose attested identities were revealed as sybils scores below its domain's
    model and loses its say. Admitted when the weights of the clusters reaching the threshold sum
    to `quorumWeight`. With every weight 1 it is `binding_admits_ref` at quorum `quorumWeight`. -/
def binding_admits_weighted_ref (confidences weights : Array Float) (threshold quorumWeight : Float) : Bool := Id.run do
  let n := min confidences.size weights.size
  let mut w := 0.0
  for i in [0:n] do
    if confidences[i]! ≥ threshold then w := w + max 0.0 (min 1.0 weights[i]!)
  return w ≥ quorumWeight

/-- Identity confidence from attestations ([P], 8.72, 8.167c): a preliminary identity bound at a port of entry starts at
    `start` (0 for one bound off an entry point, which is flagged) and gains confidence by independent attestation. The
    attestations arrive in order, each from a cluster (`clusters`, labels as floats) with the attester's own confidence
    (`weights`, clipped to [0, 1]); an attestation from a cluster that already attested counts `disc` times less for each
    earlier one (`disc` in [0, 1]), so a ring inside one cluster adds little and independent clusters add the most. Each adds
    the share `rate` (below 1) of the remaining distance to 1, so the confidence only rises and stays below 1. Participation
    then amplifies what attestation earned and never replaces it: `part = partCap * p / (p + half)`, confidence
    `att + (1 - att) * part * att`, so participation without attestation earns nothing. -/
def identity_confidence_ref (start : Float) (clusters weights : Array Float) (rate disc participation partCap half : Float) : Float := Id.run do
  let n := min clusters.size weights.size
  let mut c := start
  for i in [0:n] do
    let mut k := 0
    for j in [0:i] do
      if clusters[j]! == clusters[i]! then k := k + 1
    let w := max 0.0 (min 1.0 weights[i]!) * det_pow disc k.toFloat
    c := c + (1.0 - c) * rate * w
  let part := partCap * participation / (participation + half)
  return c + (1.0 - c) * part * c

/-- Attestation skill read on each side ([P], B2): skill against a coin toss (`choice_skill_ref`
    with model credence 1/2) over the attestations of real entities and, separately, over those of
    false identities; the worse side counts. Pooled skill lets a cluster that vouches for everyone
    buy its say by being right about the easy majority while wrong on every sybil; read by side, it
    fails on the sybils. One side only: that side's skill. No attestations: 0. -/
def class_balanced_skill_ref (credences outcomes : Array Float) : Float := Id.run do
  let n := min credences.size outcomes.size
  let mut cp : Array Float := #[]
  let mut op : Array Float := #[]
  let mut cn : Array Float := #[]
  let mut on : Array Float := #[]
  for i in [0:n] do
    if outcomes[i]! == 1.0 then
      cp := cp.push credences[i]!; op := op.push 1.0
    else
      cn := cn.push credences[i]!; on := on.push 0.0
  let half (k : Nat) : Array Float := Array.mk (List.replicate k 0.5)
  let sp := choice_skill_ref cp (half cp.size) op
  let sn := choice_skill_ref cn (half cn.size) on
  if cp.size == 0 && cn.size == 0 then return 0.0
  if cp.size == 0 then return sn
  if cn.size == 0 then return sp
  return min sp sn

/-- Repeated deception (author 8.91 and its addendum). `significance` holds, per audit interval
    (oldest first), the actor's overstatement in standard errors (t-inflated): the mean of its signed
    errors, quoted minus measured, over their standard error. An interval is deceptive only if that
    exceeds `z`; the persistence is the number of consecutive trailing deceptive intervals, so any
    non-deceptive interval resets it to 0. -/
def persistence_ref (significance : Array Float) (z : Float) : Nat := Id.run do
  let mut n := 0
  for i in [0:significance.size] do
    if significance[significance.size - 1 - i]! > z then n := n + 1 else break
  return n

/-- Escalating ratchet: `ratchet_credence_ref` with the distance from a coin toss shrunk by a further
    factor `(1 + growth)` per persistent interval, persistence capped so the factor is at most
    `cap` (`log cap / log (1 + growth)` intervals). With persistence 0 it is `ratchet_credence_ref`.
    The credence only approaches 0.5, never crosses it, and it screens nobody out. -/
def escalated_credence_ref (credence negShare : Float) (persistence : Nat) (growth cap : Float) : Float :=
  let maxP := det_log cap / det_log (1.0 + growth)
  let p := min persistence.toFloat maxP
  0.5 + (credence - 0.5) * (1.0 - negShare) * det_pow (1.0 + growth) (-p)

/-- Repeated discovered deception (author ruling on 8.91, 2026-11-06): each deception established by an
    audit adds to the actor's permanent deception record, and escrow rises exponentially with the count:
    the upfront credence is the ledger ratchet's (`ratchet_credence_ref`) times (1 + growth)^(-repeats),
    floored at `floorC` (never zero: the actor is not excluded, and settlement still pays what it delivers).
    Only established deception counts, so bad luck and honest mistakes never raise it. -/
def repeat_escrow_credence_ref (credence negShare : Float) (repeats : Nat) (growth floorC : Float) : Float :=
  max floorC ((0.5 + (credence - 0.5) * (1.0 - negShare)) * det_pow (1.0 + growth) (-(repeats.toFloat)))

/-- Undeclared copying (8.111; correlated ballots, 8.121): two independent sources' standardised differences have
  variance near the sum of their noise variances (about 1 or 2 by construction); a pair whose standardised
  differences, over at least `minN` readings, have variance below `below` is one source counted twice. -/
def copies_ref (diffs : Array Float) (minN : Nat) (below : Float) : Bool := Id.run do
  let n := diffs.size
  if n < minN || n < 2 then return false
  let mean := diffs.foldl (· + ·) 0.0 / n.toFloat
  let ss := diffs.foldl (fun a x => a + (x - mean) * (x - mean)) 0.0
  return ss / (n.toFloat - 1.0) < below

/-- Copied judgments err together (8.121): of the known outcomes where either of a pair erred (`either`, at least
  `minEither`), the share where both erred (`both`) is near one for a copy; honest voters, even deliberating together,
  share errors far less often. A pair is one judgment counted twice when its share is at least `floorShare` and
  exceeds the typical pair's share (`medShare`) by `margin`. -/
def coerror_copy_ref (both either minEither medShare floorShare margin : Float) : Bool :=
  either >= minEither && either > 0.0 && both / either >= floorShare && both / either >= medShare + margin

/-- Effective number of independent judges (8.139, 8.146): pairwise shared errors on settled outcomes
  (`both` / `either`, once `either >= minEither`) lower independence above `baseline`, while agreement
  on correct outcomes (`either` small or zero, or `both / either <= baseline`) never does. Before a
  record exists (`either < minEither`), declared source and method priors (`priorSim` in [0, 1]) fill
  the gap, ignored once outcomes accrue. Each judge `j` contributes `1 / (1 + ∑_{i ≠ j} sim(i, j))`,
  so `k` exact error-copies collapse to `1` and `n` judges using different methods on the same sources
  with independent errors stay at `n`. -/
def effective_independent_judges_ref (both either priorSim : Array Float) (n : Nat)
    (minEither baseline : Float) : Float := Id.run do
  if n == 0 then return 0.0
  let mut neff := 0.0
  for i in [0:n] do
    let mut sumSim := 0.0
    for j in [0:n] do
      if i != j then
        let idx := i * n + j
        let b := both.getD idx 0.0
        let e := either.getD idx 0.0
        let p := priorSim.getD idx 0.0
        let sim :=
          if e >= minEither && e > 0.0 then
            let share := b / e
            if share <= baseline || baseline >= 1.0 then 0.0
            else min 1.0 ((share - baseline) / (1.0 - baseline))
          else
            max 0.0 (min 1.0 p)
        sumSim := sumSim + sim
    neff := neff + 1.0 / (1.0 + sumSim)
  return neff

/-- Trust cascade (L162 TrustMin, 8.139): required trust halves per effectively independent cluster
  and floors at `sharedFloor` (shared/reality error floor, `reqTt(ℝ)`), never below it. -/
def trust_cascade_ref (sharedFloor unmitigated effClusters : Float) : Float :=
  let nEff := if effClusters > 0.0 then effClusters else 0.0
  sharedFloor + unmitigated * det_pow 2.0 (-nEff)

/-- A test re-run at every new record (repeated looks) must not fire by chance as the record grows: a signed error's
  mean is significant only beyond `z * sqrt(1 + ln(n / n0))` standard errors, a bar that equals `z` at the minimum
  record `n0` and grows slowly with each look (an iterated-logarithm-style boundary), so a genuine bias, whose
  evidence grows like `sqrt n`, still crosses it (8.107, lone-chain spot audits). -/
def sequential_significant_ref (mean sd : Float) (n n0 : Nat) (z : Float) : Bool :=
  if n < n0 || n < 2 || sd <= 0.0 then false
  else
    let se := sd / Float.sqrt n.toFloat
    let bar := z * Float.sqrt (1.0 + det_log (n.toFloat / n0.toFloat))
    Float.abs mean > bar * se

/-- A fork divides an identity's standing (L123, 8.34): each new identity takes `shares[k]` (non-negative, summing to
  one) of the parent's balance, liability, reputation and base vote, so the family's totals are conserved and no fork
  escapes a liability or doubles a reputation; a liability a fork cannot cover overflows to the family through causal
  distribution (`overflow_ref`'s job elsewhere). Returns each fork's part of `amount`. -/
def fork_split_ref (amount : Float) (shares : Array Float) : Array Float := Id.run do
  let tot := shares.foldl (fun a x => a + (if x > 0.0 then x else 0.0)) 0.0
  if tot <= 0.0 then return shares.map (fun _ => amount / shares.size.toFloat)
  return shares.map (fun x => amount * (if x > 0.0 then x else 0.0) / tot)

end BenefutureReference

/-- Issuance headroom (resource accounting, L83; author ruling 8.133): currency outstanding stays within what resources
    can deliver over a governed horizon. Given the claims outstanding, resource accounting's estimate of value deliverable
    per step, and the horizon in steps, the new issuance allowed is the gap, never negative. -/
def issuance_headroom_ref (claims deliverablePerStep horizon : Float) : Float :=
  let cap := horizon * deliverablePerStep
  if cap - claims > 0.0 then cap - claims else 0.0

/-- Prediction on track (predict - measure - adapt; author ruling 8.134): a measured outcome is on track when it reaches
    the predicted one less the stated confidence band; a result inside the band counts as on track. -/
def prediction_on_track_ref (measured predicted confidenceBand : Float) : Bool :=
  measured >= predicted - confidenceBand

/-- Resolution due (8.134): a decision is judged when its stated ETA, plus the grace its ETA allows, has been reached
    (steps or epochs since adoption, one unit throughout); not before. -/
def resolution_due_ref (stepsSinceAdoption eta etaGrace : Nat) : Bool :=
  stepsSinceAdoption >= eta + etaGrace

/-- Deliverable value per step (resource accounting's capacity estimate, L83; 8.133): a resource's supply, the share of
    it that regenerates each step, and the value one unit delivers (from measured outcomes; at first its base price). -/
def deliverable_value_ref (supply regenRate unitValue : Float) : Float :=
  supply * regenRate * unitValue

/-- Resource accounting's estimated value per unit of `(Cost + Audit)` (L83, author rulings 8.133 & 8.155):
    measured `U`/`H` value gain divided by `resourceCost + max 0 auditCost`, with `fallback` when non-positive. -/
def ra_value_per_cost_ref (measuredGain resourceCost auditCost fallback : Float) : Float :=
  let totalCost := resourceCost + (if auditCost > 0.0 then auditCost else 0.0)
  if totalCost > 0.0 then measuredGain / totalCost else fallback

/-- Commons reserve target estimated by resource accounting for progressive-complexity fallbacks (8.133):
    expected fallback repair need times fallback occurrence rate over the reserve horizon. -/
def ra_commons_reserve_ref (expectedNeed fallbackRate horizon : Float) : Float :=
  let n := if expectedNeed > 0.0 then expectedNeed else 0.0
  let r := if fallbackRate > 0.0 then fallbackRate else 0.0
  let h := if horizon > 0.0 then horizon else 0.0
  n * r * h

/-- Resource-accounting contraction multiplier (8.71 / 8.133): `1.0` inside deliverable capacity, otherwise
    contracts toward `minScale` proportionally to overshoot above `deliverableCap`. -/
def ra_contraction_factor_ref (claims deliverableCap rate minScale : Float) : Float :=
  if claims <= deliverableCap || deliverableCap <= 0.0 then 1.0
  else
    let frac := (claims - deliverableCap) / deliverableCap
    let clampedFrac := if frac < 1.0 then frac else 1.0
    let scaled := 1.0 - rate * clampedFrac
    if scaled > minScale then scaled else minScale

/-- Nested threshold scopes & subsidiarity by impact (`8.150`, `8.53-f/g`): returns the narrowest
    0-based scope index `i` where `withinHarm[i]` is true (`≥ 0.5`) and `shares[i] ≥ shareMin`,
    escalating to `n - 1` (last available outer scope) if all inner scopes fail either condition. -/
def deciding_scope_ref (shares withinHarm : Array Float) (shareMin : Float) : Nat := Id.run do
  let n := min shares.size withinHarm.size
  if n <= 1 then return 0
  for i in [0 : n - 1] do
    if withinHarm[i]! >= 0.5 && shares[i]! >= shareMin then
      return i
  return n - 1

/-- Divergence weight (`8.174`, `8.42.3`): uncertainty `u` times the severity discount `max 0 (1 - s * c)`; rises with uncertainty, falls with
    severity, zero once `s * c >= 1`. Inputs are clamped to `u` in `[0, 1]`, `s` and `c` non-negative. -/
def divergence_weight_ref (u s c : Float) : Float :=
  let u := if u < 0.0 then 0.0 else if u > 1.0 then 1.0 else u
  let s := if s < 0.0 then 0.0 else s
  let c := if c < 0.0 then 0.0 else c
  let d := 1.0 - s * c
  u * (if d > 0.0 then d else 0.0)

/-- Net extended-self feedback across coupled network targets (`L136`, `7.12`, M8):
    sums `max 0 (min 1 c_k) * delta_k` across paired entries. -/
def extended_self_feedback_ref (couplings deltas : Array Float) : Float := Id.run do
  let n := min couplings.size deltas.size
  let mut acc := 0.0
  for i in [0 : n] do
    let c0 := couplings[i]!
    let c := if c0 > 1.0 then 1.0 else if c0 < 0.0 then 0.0 else c0
    acc := acc + c * deltas[i]!
  return acc

/-- Multi-hop upstream causal liability (`L8`, `7.14`, M8):
    returns `directHarm * Π_j clamp₀₁(c_j)` when `directHarm > 0`, else `0.0`. -/
def propagated_liability_ref (directHarm : Float) (controls : Array Float) : Float := Id.run do
  if directHarm <= 0.0 then return 0.0
  let mut ctrl := 1.0
  for i in [0 : controls.size] do
    let c0 := controls[i]!
    let c := if c0 > 1.0 then 1.0 else if c0 < 0.0 then 0.0 else c0
    ctrl := ctrl * c
  return directHarm * ctrl

/-- End-of-horizon consequential score (`7.12`, `B25`, M8):
    direct experienced `ownRemaining` only while `alive`, plus continuing extended-self feedback,
    posthumous causal distribution share, and ideological legacy share. -/
def end_of_horizon_score_ref
    (ownRemaining : Float) (alive : Bool) (couplings deltas : Array Float)
    (causalShare delayedOutcome ideologicalShare ideologicalGain : Float) : Float :=
  let own := if alive then ownRemaining else 0.0
  let cs := if causalShare > 0.0 then causalShare else 0.0
  let is_ := if ideologicalShare > 0.0 then ideologicalShare else 0.0
  own + extended_self_feedback_ref couplings deltas + cs * delayedOutcome + is_ * ideologicalGain

/-- Decision-time prediction across an action's horizon (`7.12`, `B25`, M8):
    `immediateOwn` always counts while choosing; `futureOwn` is gated on `aliveAtOutcome`;
    `extended_self_feedback_ref`, posthumous CD, and ideological legacy remain active. -/
def end_of_horizon_predicted_score_ref
    (immediateOwn futureOwn : Float) (aliveAtOutcome : Bool)
    (couplings deltas : Array Float)
    (causalShare delayedOutcome ideologicalShare ideologicalGain : Float) : Float :=
  let fut := if aliveAtOutcome then futureOwn else 0.0
  let cs := if causalShare > 0.0 then causalShare else 0.0
  let is_ := if ideologicalShare > 0.0 then ideologicalShare else 0.0
  immediateOwn + fut + extended_self_feedback_ref couplings deltas + cs * delayedOutcome + is_ * ideologicalGain

/-- Speculated harm-coupling update `[CONJ]` (8.186 (1), step 8): the extended-self coupling from one
    being to another that builds on its output is a best guess from observed harm. The link decays by
    `decay` and grows by `rate * observedHarm` (observed harm below zero counts as none), clamped to
    `[0, 1]`. The graph is a speculated structure, never a measured one. -/
def harm_coupling_update_ref (c observedHarm rate decay : Float) : Float :=
  let c0 := if c > 1.0 then 1.0 else if c < 0.0 then 0.0 else c
  let k := if decay > 1.0 then 1.0 else if decay < 0.0 then 0.0 else decay
  let r := if rate > 0.0 then rate else 0.0
  let h := if observedHarm > 0.0 then observedHarm else 0.0
  let v := c0 * (1.0 - k) + r * h
  if v > 1.0 then 1.0 else if v < 0.0 then 0.0 else v

/-- Posthumous share (`B25`, 8.186 (5), step 6 death rule): a share of currency a dead being would have
    held goes to the commons (zero property inheritance); a living being keeps its share. The dead being
    still generates downstream contribution credit to others through causal distribution, so only its own
    share is routed. Returns the commons' part of `share`. -/
def posthumous_commons_share_ref (share : Float) (alive : Bool) : Float :=
  if alive then 0.0 else share

/-- Residual InfoHazard exposure risk (`L127`, `B21`, M8):
    `0.0` once `clearance ≥ reqEd`, else `max 0.0 potentialHarm`. -/
def ihz_access_risk_ref (clearance reqEd potentialHarm : Float) : Float :=
  if clearance >= reqEd then 0.0
  else if potentialHarm > 0.0 then potentialHarm else 0.0

/-- Art success from matching intended spread `intent` against realised reception spread
    `reception` (`Success := match(p, Dist(q))`, `L126`, `7.13`, M8): `max 0 (1 - Σ |p_k - q_k| / 2)`. -/
def art_success_score_ref (intent reception : Array Float) : Float := Id.run do
  let n := min intent.size reception.size
  let mut l1 := 0.0
  for i in [0 : n] do
    l1 := l1 + Float.abs (intent[i]! - reception[i]!)
  let s := 1.0 - l1 / 2.0
  return (if s > 0.0 then s else 0.0)

/-- Art surplus value beyond feeling in V (`V_a = Tr_lvl(ΔU) + N`, `L127`, `7.13`, M8). -/
def art_surplus_value_ref (truthDeltaU novelty : Float) : Float :=
  let u := if truthDeltaU > 0.0 then truthDeltaU else 0.0
  let n := if novelty > 0.0 then novelty else 0.0
  u + n

/-- Multi-hop propagated truth level (`Tr_lvl`, `L133`, M8):
    `clamp01(baseLevel) * Π clamp01(hops[j])`. -/
def chain_truth_level_ref (baseLevel : Float) (hops : Array Float) : Float :=
  let b := if baseLevel > 1.0 then 1.0 else if baseLevel < 0.0 then 0.0 else baseLevel
  if b <= 0.0 then 0.0 else propagated_liability_ref b hops

/-- Truth level from the information-handling categoriser (`L134` `Categorize`, author rulings 8.167a, 8.168).
    `outputs[e]` is expert `e`'s output, the probability it gives the claim being true; `weights[e]` its
    record weight. The consensus `c = |2m - 1|` (m the weighted mean) is scaled by `memScore`, the agreement
    of past predictions with outcomes for this class of claim. A provable claim (meaningfully and practically
    falsifiable now) takes that level; an unprovable one is a hypothesis or opinion and is capped at
    `capUnprovable` whatever the consensus. The result lies in `[0.01, 0.99]`: a truth level never reaches 0 or 1. -/
def ih_truth_level_ref (outputs weights : Array Float) (memScore : Float) (provable : Bool)
    (capUnprovable : Float) : Float := Id.run do
  let cl (x : Float) : Float := if x > 1.0 then 1.0 else if x < 0.0 then 0.0 else x
  let mut sw := 0.0
  let mut sm := 0.0
  for i in [0 : outputs.size] do
    let w0 := if i < weights.size then weights[i]! else 0.0
    let w := if w0 > 0.0 then w0 else 0.0
    sw := sw + w
    sm := sm + w * cl outputs[i]!
  let m := if sw > 0.0 then sm / sw else 0.5
  let c := Float.abs (2.0 * m - 1.0)
  let raw := c * cl memScore
  let capped := if provable then raw else (if raw < cl capUnprovable then raw else cl capUnprovable)
  let lv := 0.99 * capped
  return (if lv < 0.01 then 0.01 else lv)
