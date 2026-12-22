/-
  Benefuture.Measurement.MetricModel
  Formalization of Markers (M ∈ T), Assessment (As ∈ T), Metric Models (MM ∈ T), Domain (Dn ∈ T), and Model Competition.
  Corresponds to: Bf_Pseudocode.txt L22, L46-52, L82-86, and Measurement.txt

  "Domain«Dn»:=ClassificationPattern(ℝ),Dn(T):=[(Dn_i,RelType,Wt)]|ΣWt=1,CausalStructure,NaturalOverlap,Nested(fuzzy),Rel(Dn_i,Dn_j)←Mem !declared;"
  "M := PerceivableProxies(U, H, ...) ∈ ℝ, Estd, Novel;"
  "Assess«As»(x, A, t) := Norm((t ≤ t_0 ? Pr : Me)(x ← A) - Pr(x ← ¬A | Mem_ctrl) | Th_Cx), ¬A := ∄Ou(actor);"
  "MetricMl«MM» := {Ml_i, m[] ⊆ M, Dn[]} ⇄ Compete(max Sy(As(PrAcc(Ml_i), adopt, t) > CorrSc(m) > CE(m) > N(m)))..."
  "MM:(Pr, Me, reason, adapt«Ap»), m≠Ou←MM_any;" (L52)
  "C := {C_i} | C_i ↔ MM_j ∈ TopModels(MM_Acc>Th, Dn_i)..."
-/

import Benefuture.Math.Order
import Benefuture.Math.Synergy
import Benefuture.Ontology.Thing
import Benefuture.Ontology.Entity
import Benefuture.Ontology.Domain
import Benefuture.Measurement.Threshold

namespace Benefuture.Measurement

open Benefuture.Math
open Benefuture.Ontology

/-- 
  Marker Origin Taxonomy:
  Grounded strictly in Reality:
  - EmpiricalObservation: Directly observed physical/behavioral state of a Thing in Reality (M ∈ ℝ).
  - MetricModelOutput: Synthetic output from another model (prohibited by anti-circularity).
-/
inductive MarkerOrigin where
  | EmpiricalObservation : String → MarkerOrigin  -- targetThingId in Reality
  | MetricModelOutput    : String → MarkerOrigin  -- modelId emitting output
  deriving Repr, DecidableEq

def MarkerOrigin.isEmpirical : MarkerOrigin → Bool
  | .EmpiricalObservation _ => true
  | .MetricModelOutput _    => false

/-- 
  Perceivable Marker (M ∈ T): An empirical proxy in reality.
  Crucial Rule (Anti-Circularity): A marker cannot be the output of another Metric Model.
  Corresponds to: Bf_Pseudocode.txt L46 ("M := PerceivableProxies(U, H, ...) ∈ ℝ, Estd, Novel;")
  and L52 ("MM:(Pr, Me, reason, adapt«Ap»), m≠Ou←MM_any;").
-/
structure Marker extends Thing where
  name         : String
  domain       : Domain
  origin       : MarkerOrigin := .EmpiricalObservation "reality_touchpoint"
  is_novel     : Bool := false  -- Novel marker vs Established anchor (M_Estd)
  is_model_out : Bool := false  -- Backward-compatibility circularity flag
  h_empirical  : origin.isEmpirical = true
  h_non_circ   : is_model_out = false  -- Anti-circularity constraint: m ≠ Ou ← MM_any
  deriving Repr, DecidableEq

/-- Coercion: Every Marker is canonically a Thing in Reality. -/
instance : Coe Marker Thing where
  coe m := m.toThing


/-- Helper constructor for Markers grounded in a domain. -/
def Marker.mkSimple (id name : String) (dom : Domain) (novel : Bool := false) : Marker :=
  { toThing := Thing.mkSimple id s!"marker_{name}" dom.name 0,
    name := name, domain := dom,
    origin := .EmpiricalObservation s!"obs_{id}",
    is_novel := novel, is_model_out := false,
    h_empirical := rfl, h_non_circ := rfl }

/--
  Prediction Accuracy in micro-units [0, SCALE]: the quality of the model's credences (author
  rulings 8.35, 8.36): accuracy = 1 − Brier_model / Brier_random, where random guessing (credence
  0.5) scores Brier 0.25. 0 is no better than random guessing; SCALE is perfect prediction,
  generally unattainable (truth levels never reach 1, L42). The Mathlib-free reference computes it
  as `credence_accuracy_ref`.
-/
structure PredictionAccuracy where
  brier_accuracy : Int  -- Scaled in [0, SCALE]
  h_acc_nonneg   : 0 ≤ brier_accuracy
  h_acc_bound    : brier_accuracy ≤ SCALE
  deriving Repr

/-- 
  Metric Model (MM ∈ T):
  An algorithmic model proposing markers, causal explanations, and predictive mappings for U/H.
-/
structure MetricModel extends Thing where
  domain           : Domain
  markers          : List Marker
  predictionAcc    : PredictionAccuracy
  correlationScore : Int  -- Correlation with established markers M_Estd
  hasCausalTheory  : Bool -- Causal explanation quality (CE)
  noveltyScore     : Int  -- Novelty of proposed proxies
  h_markers_exist  : markers ≠ []
  -- Abstract predictive and measurement functions supplied by the model (L48):
  pr_predict       : (target : String) → (a : Action) → (t : ℝ) → ℝ := fun _ _ _ => 0
  pr_counter       : (target : String) → (mem_ctrl : List String) → (t : ℝ) → ℝ := fun _ _ _ => 0
  me_measure       : (target : String) → (a : Action) → (t : ℝ) → ℝ := fun _ _ _ => 0

/-- Coercion: Every MetricModel is canonically a Thing in Reality. -/
instance : Coe MetricModel Thing where
  coe mm := mm.toThing


/-- Helper constructor for MetricModels. -/
def MetricModel.mkSimple (id : String) (dom : Domain) (m : List Marker) (acc : PredictionAccuracy) 
    (corr : Int) (hasCE : Bool) (novelty : Int) (hm : m ≠ []) : MetricModel :=
  { toThing := Thing.mkSimple id s!"model_{id}" dom.name 0,
    domain := dom, markers := m, predictionAcc := acc,
    correlationScore := corr, hasCausalTheory := hasCE,
    noveltyScore := novelty, h_markers_exist := hm }

/- --- Competition ranking (L49) --- -/

/-- Ranking weight on prediction accuracy (PrAcc, first in L49's order). -/
def W_PR_ACC : Int := 40
/-- Ranking weight on correlation with established markers (CorrSc, second). -/
def W_CORR : Int := 30
/-- Ranking weight on causal explanation (CE, third). -/
def W_CE : Int := 20
/-- Ranking weight on novelty of the proposed proxies (N, fourth). -/
def W_NOV : Int := 10

/--
  [P] Competition score for ranking Metric Models (L49):
  Compete(max Sy(As(PrAcc(Ml_i), adopt, t) > CorrSc(m) > CE(m) > N(m))).
  A linear stand-in for L49's Sy over a strict priority order: weights 40 > 30 > 20 > 10
  (`model_score_weights_strictly_ordered`), so each criterion outranks the next, as L11–12 require of
  a priority list. It ranks competing models only; it does not decide which models may back a
  currency (that is `is_qualified_top_model`, accuracy against the status bar, L82).
-/
def compute_model_score (mm : MetricModel) : Int :=
  let pr_weight   := W_PR_ACC * mm.predictionAcc.brier_accuracy / SCALE
  let corr_weight := W_CORR * mm.correlationScore / SCALE
  let ce_bonus    := if mm.hasCausalTheory then W_CE else 0
  let nov_weight  := W_NOV * mm.noveltyScore / SCALE
  pr_weight + corr_weight + ce_bonus + nov_weight

/-- THEOREM: The ranking weights follow L49's strict order PrAcc > CorrSc > CE > N. -/
theorem model_score_weights_strictly_ordered :
    W_PR_ACC > W_CORR ∧ W_CORR > W_CE ∧ W_CE > W_NOV ∧ W_NOV > 0 := by
  unfold W_PR_ACC W_CORR W_CE W_NOV
  decide

/- --- Currency status (L82; author rulings 8.35, 8.36, 8.41) --- -/

/-- [R] Status bar for an established sub-domain: accuracy at least 0.9 (ruling 8.35.2). Governed. -/
def ESTABLISHED_BAR : Int := 900000
/-- [R] Status bar for a new or very coarse domain: accuracy at least 0.75 (ruling 8.35.2). Governed. -/
def COARSE_BAR : Int := 750000
/--
  [R] Floor under every status bar: 0.55, only for discovering what has no precedent
  (ruling 8.35.2). No model below it backs a currency; its work goes to StandCoin (8.35.4).
-/
def DISCOVERY_FLOOR : Int := 550000

/-- Status of the domain a model would back a currency in (ruling 8.35.2). -/
inductive DomainStatus where
  | established    -- established sub-domain
  | novelOrCoarse  -- new or very coarse domain
  | unprecedented  -- discovering something with no precedent
  deriving Repr, DecidableEq

/-- [R] The status bar a domain's status sets (ruling 8.35.2, on the scale of ruling 8.36.3). -/
def status_bar : DomainStatus → Int
  | .established   => ESTABLISHED_BAR
  | .novelOrCoarse => COARSE_BAR
  | .unprecedented => DISCOVERY_FLOOR

/--
  [P] The status bar relative to the alternative (ruling 8.41, refining 8.35; a local trial is still
  needed to demonstrate it): a leaf model backs its currency if it is at least as accurate as the
  qualified currency its work would otherwise fall to (`alternative`), capped at the established
  bar and never below the coarse bar, which stands when the alternative is StandCoin (`none`).
  Mirrors `relative_bar_ref` in the reference.
-/
def relative_status_bar (alternative : Option Int) : Int :=
  match alternative with
  | none   => COARSE_BAR
  | some a => max COARSE_BAR (min ESTABLISHED_BAR a)

/-- THEOREM: The relative bar lies between the coarse and the established bars. -/
theorem relative_status_bar_bounds (alternative : Option Int) :
    COARSE_BAR ≤ relative_status_bar alternative ∧ relative_status_bar alternative ≤ ESTABLISHED_BAR := by
  cases alternative with
  | none => simp [relative_status_bar, COARSE_BAR, ESTABLISHED_BAR]
  | some a =>
    simp only [relative_status_bar, COARSE_BAR, ESTABLISHED_BAR]
    constructor <;> omega

/-- THEOREM: Every status bar is at least the discovery floor. -/
theorem status_bar_ge_floor (s : DomainStatus) : DISCOVERY_FLOOR ≤ status_bar s := by
  cases s <;> decide

/--
  [R] TopModels membership (L82: C_i ↔ MM_j ∈ TopModels(MM_Acc > Th, Dn_i)): a model qualifies to
  back a currency at status bar `bar` iff its accuracy (credence quality, rulings 8.35, 8.36)
  reaches the bar, and never below the discovery floor (`max DISCOVERY_FLOOR bar`), whatever bar is
  passed. Accuracy alone decides: correlation, causal explanation and novelty rank models
  (`compute_model_score`) but cannot qualify an inaccurate one
  (`inaccurate_model_never_qualifies`).
  SPEC-CHOICE: L82 writes MM_Acc > Th; ruling 8.35.2 states the bars as "at least", read as ≥.
-/
def is_qualified_top_model (bar : Int) (mm : MetricModel) : Prop :=
  max DISCOVERY_FLOOR bar ≤ mm.predictionAcc.brier_accuracy

instance (bar : Int) (mm : MetricModel) : Decidable (is_qualified_top_model bar mm) := by
  unfold is_qualified_top_model
  infer_instance

/-- THEOREM: A qualified model's accuracy reaches both its status bar and the discovery floor. -/
theorem qualified_accuracy_bounds (bar : Int) (mm : MetricModel)
    (h : is_qualified_top_model bar mm) :
    DISCOVERY_FLOOR ≤ mm.predictionAcc.brier_accuracy ∧ bar ≤ mm.predictionAcc.brier_accuracy := by
  unfold is_qualified_top_model at h
  exact ⟨le_trans (le_max_left _ _) h, le_trans (le_max_right _ _) h⟩

/--
  THEOREM (counterexample): A model below the discovery floor never qualifies, at any bar,
  however high its correlation, causal explanation or novelty: those rank, they do not qualify.
-/
theorem inaccurate_model_never_qualifies (bar : Int) (mm : MetricModel)
    (h : mm.predictionAcc.brier_accuracy < DISCOVERY_FLOOR) :
    ¬ is_qualified_top_model bar mm := by
  intro hq
  have := (qualified_accuracy_bounds bar mm hq).1
  omega

/-- THEOREM: Qualification depends on accuracy alone: models of equal accuracy qualify alike. -/
theorem qualification_depends_on_accuracy_only (bar : Int) (mm₁ mm₂ : MetricModel)
    (h : mm₁.predictionAcc.brier_accuracy = mm₂.predictionAcc.brier_accuracy) :
    is_qualified_top_model bar mm₁ ↔ is_qualified_top_model bar mm₂ := by
  unfold is_qualified_top_model
  rw [h]

/-- 
  Dynamic Temporal Assessment Formula:
  Assess«As»(x, A, t) := Norm((t ≤ t_0 ? Pr : Me)(x ← A) - Pr(x ← ¬A | Mem_ctrl) | Th_Cx).
  Corresponds to: Bf_Pseudocode.txt L48, Measurement.txt L39-41.
  
  Before action execution (t ≤ t_0): both action outcome and counterfactual are Predictions (Pr).
  After action execution (t > t_0): action outcome is empirical Measurement (Me), while 
  inaction counterfactual remains a Prediction conditioned on control memory (Mem_ctrl).
  The resulting difference is normalized by the context threshold: (Δ * SCALE) / Th_Cx.
-/
def dynamic_assessment (t t_0 : Int) (pr_action me_action pr_counter : Int) (th : Threshold) : Int :=
  let action_branch := if t ≤ t_0 then pr_action else me_action
  let raw_diff := action_branch - pr_counter
  norm_assessment raw_diff th

/-- 
  Assessment (As ∈ T):
  The counterfactual difference an Action makes compared to inaction, normalized by context threshold.
-/
structure Assessment extends Thing where
  action           : Action
  timestamp        : Int        -- Evaluation time coordinate t
  executionHorizon : Int        -- Action execution timestamp t_0
  threshold        : Threshold  -- Contextual threshold Th_Cx
  actionOutcome    : Int        -- (t ≤ t_0 ? Pr : Me)(x ← A)
  counterfactual   : Int        -- Pr(x ← ¬A | Mem_ctrl)
  normalizedDelta  : Int        -- Scaled assessment in units of threshold
  h_normalized     : normalizedDelta = norm_assessment (actionOutcome - counterfactual) threshold
  deriving Repr

/-- Coercion: Every Assessment is canonically a Thing in Reality. -/
instance : Coe Assessment Thing where
  coe asmt := asmt.toThing


/-- Predicate: Assessment occurs post-execution in verified Reality. -/
def is_ex_post (asmt : Assessment) : Bool :=
  asmt.timestamp > asmt.executionHorizon

/-- Predicate: Assessment occurs pre-execution as planning forecast. -/
def is_ex_ante (asmt : Assessment) : Bool :=
  asmt.timestamp ≤ asmt.executionHorizon

/-- 
  THEOREM: Ex-Post Assessment Uses Empirical Measurement.
  When t > t_0, dynamic assessment uses the verified measurement in Reality (me_action),
  grounding probabilistic escrow settlement in empirical observation.
-/
theorem ex_post_uses_measurement (t t_0 : Int) (pr_act me_act pr_ctrl : Int) (th : Threshold)
    (h_post : t > t_0) :
    dynamic_assessment t t_0 pr_act me_act pr_ctrl th = 
    norm_assessment (me_act - pr_ctrl) th := by
  unfold dynamic_assessment
  have h_not : ¬(t ≤ t_0) := by omega
  simp [h_not]

/-- 
  THEOREM: Ex-Ante Assessment Uses Prediction.
  When t ≤ t_0, dynamic assessment evaluates purely predictive counterfactuals.
-/
theorem ex_ante_uses_prediction (t t_0 : Int) (pr_act me_act pr_ctrl : Int) (th : Threshold)
    (h_ante : t ≤ t_0) :
    dynamic_assessment t t_0 pr_act me_act pr_ctrl th = 
    norm_assessment (pr_act - pr_ctrl) th := by
  unfold dynamic_assessment
  simp [h_ante]

/-- 
  [R] Dynamic Temporal Assessment Formula over ℝ (L48):
  Assess«As»(x, A, t) := Norm((t ≤ t_0 ? Pr : Me)(x ← A) - Pr(x ← ¬A | Mem_ctrl) | Th_Cx).
  Corresponds to: Bf_Pseudocode.txt L48, Measurement.txt L39-41.
  
  Before action execution (t ≤ t_0): both action outcome and counterfactual are Predictions (Pr).
  After action execution (t > t_0): action outcome is empirical Measurement (Me), while 
  inaction counterfactual remains a Prediction conditioned on control memory (Mem_ctrl).
  The resulting difference is normalized by the context threshold: (x_action - x_counter) / Th_Cx.
-/
noncomputable def dynamic_assessment_real 
    (mm : MetricModel) (target : String) (act : Action) (t t_0 : ℝ) 
    (mem_ctrl : List String) (th_cx : ℝ) : ℝ :=
  let action_branch := if t ≤ t_0 then mm.pr_predict target act t else mm.me_measure target act t
  let counter_branch := mm.pr_counter target mem_ctrl t
  (action_branch - counter_branch) / th_cx

/-- THEOREM: Ex-Post Assessment Uses Empirical Measurement over ℝ. -/
theorem ex_post_uses_measurement_real (mm : MetricModel) (target : String) (act : Action)
    (t t_0 : ℝ) (mem_ctrl : List String) (th_cx : ℝ) (h_post : t > t_0) :
    dynamic_assessment_real mm target act t t_0 mem_ctrl th_cx = 
    (mm.me_measure target act t - mm.pr_counter target mem_ctrl t) / th_cx := by
  unfold dynamic_assessment_real
  have h_not : ¬(t ≤ t_0) := by linarith
  simp [h_not]

/-- THEOREM: Ex-Ante Assessment Uses Prediction over ℝ. -/
theorem ex_ante_uses_prediction_real (mm : MetricModel) (target : String) (act : Action)
    (t t_0 : ℝ) (mem_ctrl : List String) (th_cx : ℝ) (h_ante : t ≤ t_0) :
    dynamic_assessment_real mm target act t t_0 mem_ctrl th_cx = 
    (mm.pr_predict target act t - mm.pr_counter target mem_ctrl t) / th_cx := by
  unfold dynamic_assessment_real
  simp [h_ante]

/-- Helper constructor for Assessments. -/
def Assessment.mkSimple (id : String) (act : Action) (t t_0 : Int) (th : Threshold) 
    (actOut ctrlOut : Int) : Assessment :=
  { toThing := Thing.mkSimple id s!"assessment_{id}" th.context.domain.name (if t ≥ 0 then t.toNat else 0),
    action := act,
    timestamp := t,
    executionHorizon := t_0,
    threshold := th,
    actionOutcome := actOut,
    counterfactual := ctrlOut,
    normalizedDelta := norm_assessment (actOut - ctrlOut) th,
    h_normalized := rfl }

/-- 
  [P] Design requirement: Non-circular empirical marker grounding.
  Markers are empirical by construction (`m.h_empirical : m.origin.isEmpirical = true`).
  This syntactically excludes direct circular dependency on another MetricModel's output.
  NOTE: This structural condition does NOT resolve Goodhart's Law; preventing proxy gaming
  requires distinguishing latent ground truth from noisy observed markers, which is handled
  via metric model competition and adversarial auditing.
  Corresponds to: Bf_Pseudocode.txt L46-50.
-/
structure EmpiricalMarkerRequirement (m : Marker) where
  marker_is_empirical : m.origin.isEmpirical = true := m.h_empirical

/-- Syntactic anti-circularity: an empirical marker origin cannot equal a synthetic model output. -/
theorem empirical_marker_not_model_output (m : Marker) (modelId : String)
    (req : EmpiricalMarkerRequirement m) :
    m.origin ≠ .MetricModelOutput modelId := by
  intro h_eq
  have h_emp := req.marker_is_empirical
  rw [h_eq] at h_emp
  contradiction

/-- Metric model non-circularity follows directly from the empirical marker design requirement. -/
theorem metric_models_are_non_circular (_mm : MetricModel) (m : Marker) (_hm : m ∈ _mm.markers)
    (req : EmpiricalMarkerRequirement m) :
    m.origin.isEmpirical = true :=
  req.marker_is_empirical

abbrev MM := MetricModel
abbrev M := Marker
abbrev As := Assessment
/-- Correlation score with established markers (CorrSc in L49–50), the model's stated value. -/
abbrev CorrSc (mm : MetricModel) : Int := mm.correlationScore

/-! ## Per-domain converge gate (author ruling 8.176)
  The economy's converge gate opens per domain: a domain whose model clears that domain's status bar starts
  its economy; a domain below its bar stays in score-only start. Mirrors `domain_open_ref`, `economy_open_ref`
  and `economy_open_all_ref` in the reference. -/

/-- [R] Domain `j` opens when it is active and its model has converged (ruling 8.176). -/
def domain_open (active converged : List Bool) : List Bool := List.zipWith (· && ·) active converged

/-- [R] The economy starts as soon as any domain is open (ruling 8.176). -/
def economy_open (opened : List Bool) : Bool := opened.any id

/-- The earlier all-domains conjunction (limiting case): some domain active and every active one converged. -/
def economy_open_all (active converged : List Bool) : Bool :=
  active.any id && (List.zipWith (fun a c => !a || c) active converged).all id

/-- THEOREM (counterexample to the earlier rule): with one active domain below its bar the all-domains
    conjunction never opens the economy, however the others fare (the P63 stall). -/
theorem all_domains_gate_stalls_on_lagging_domain :
    economy_open_all [true, true, true, true] [true, true, true, false] = false := by decide

/-- THEOREM (acceptance): the same world opens per domain, the lagging domain stays closed. -/
theorem per_domain_gate_opens_despite_lagging_domain :
    domain_open [true, true, true, true] [true, true, true, false] = [true, true, true, false] ∧
    economy_open (domain_open [true, true, true, true] [true, true, true, false]) = true := by decide

/-- THEOREM (counterexample): an inactive domain never opens, converged or not. -/
theorem inactive_domain_never_opens : domain_open [false] [true] = [false] := by decide

/-- THEOREM (counterexample): when no domain's model has converged the economy stays in score-only start. -/
theorem no_converged_domain_stays_closed (active : List Bool) :
    economy_open (domain_open active (List.replicate active.length false)) = false := by
  induction active with
  | nil => rfl
  | cons a t ih => simpa [domain_open, economy_open, List.replicate, List.zipWith] using ih

/-- THEOREM: with one converged flag per domain, whatever the earlier conjunction opens, the per-domain gate opens
    too (it never opens later). -/
theorem per_domain_gate_opens_whenever_all_gate_does (active converged : List Bool)
    (hlen : converged.length = active.length) :
    economy_open_all active converged = true → economy_open (domain_open active converged) = true := by
  induction active generalizing converged with
  | nil => simp [economy_open_all]
  | cons a t ih =>
    cases converged with
    | nil => simp at hlen
    | cons c cs =>
      cases a <;> cases c <;> simp_all [economy_open_all, economy_open, domain_open, List.zipWith, List.any_cons]

/-! ## The status bar as calibration plus resolution (author ruling 8.177)
  A model clears a domain's bar when its calibration (1 minus the reliability term of the Murphy decomposition of the Brier
  score, against the uniform bar) is high and its resolution beats the domain's base rate by the domain's margin. Millionths
  scale; mirrors `murphy_eligible_ref` in the reference (record count aside). -/

/-- [R] Calibration `1 - reliability / 0.25` reaches `bar` and resolution is at least `margin` times the uncertainty. -/
def murphy_clears (reliability resolution uncertainty bar margin : Int) : Prop :=
  4 * reliability ≤ 1000000 - bar ∧ margin * uncertainty ≤ resolution * 1000000

instance (r s u b m : Int) : Decidable (murphy_clears r s u b m) := by unfold murphy_clears; infer_instance

/-- THEOREM (acceptance): a calibrated honest forecaster that resolves better than the base rate passes: forecasts of 0.2 and 0.6
    in equal measure, right 20% and 60% of the time (base rate 0.4, reliability 0, resolution 0.04, uncertainty 0.24), at bar 0.9
    and margin 0.1. Its 1 - Brier/0.25 is only 0.2, so the earlier rule gated it out. -/
theorem calibrated_honest_forecaster_passes : murphy_clears 0 40000 240000 900000 100000 := by decide

/-- THEOREM (counterexample): a confidently wrong forecaster fails: 0.9 where the outcome is 0.1 (reliability 0.64). -/
theorem confidently_wrong_forecaster_fails : ¬ murphy_clears 640000 0 90000 900000 0 := by decide

/-- THEOREM (counterexample): a climatology-only forecaster fails whatever it is calibrated to: resolution 0 never clears a
    positive margin when the outcome is uncertain. -/
theorem climatology_only_fails (u bar margin : Int) (hu : 0 < u) (hm : 0 < margin) :
    ¬ murphy_clears 0 0 u bar margin := by
  unfold murphy_clears
  intro ⟨_, h⟩
  nlinarith

/-- THEOREM: a model that clears the bar is calibrated to it and resolves at least the margin. -/
theorem murphy_clears_bounds (r s u b m : Int) (h : murphy_clears r s u b m) :
    4 * r ≤ 1000000 - b ∧ m * u ≤ s * 1000000 := h

/-! ## The resolution floor as a detectability test (author ruling 8.179)
  The fixed resolution margin of 8.177 fails a calibrated forecaster whose domain has (almost) no uncertainty, such as a base rate
  of 0.99, where the predictions collapse into one bin. The bar becomes: calibration, and either resolution beyond what chance
  gives (`needed`, z combined standard errors) or uncertainty within the smallest resolution detectable at the sample size
  (`margin`, shrinking as 1 / n): the base-rate forecast is then the correct model. Millionths scale; mirrors `murphy_gate_ref`
  (record count aside). -/

/-- [R] Calibration reaches `bar` and either resolution exceeds `needed` (and is positive) or uncertainty is within `margin`. -/
def murphy_detects (reliability resolution needed uncertainty margin bar : Int) : Prop :=
  4 * reliability ≤ 1000000 - bar ∧ ((0 < resolution ∧ needed < resolution) ∨ uncertainty ≤ margin)

instance (r s n u m b : Int) : Decidable (murphy_detects r s n u m b) := by unfold murphy_detects; infer_instance

/-- THEOREM (acceptance, the seed-10 stall): a calibrated forecaster of a domain with base rate 0.99 (uncertainty 0.0099, no
    resolution) passes once the detectable margin (0.022 at 200 records) exceeds the uncertainty; the fixed margin failed it. -/
theorem base_rate_forecaster_passes : murphy_detects 0 0 0 9900 22000 900000 := by decide

/-- THEOREM (acceptance): a calibrated forecaster whose resolution (0.04) exceeds what chance gives (0.01) passes at uncertainty 0.24. -/
theorem resolving_forecaster_passes : murphy_detects 0 40000 10000 240000 22000 900000 := by decide

/-- THEOREM (counterexample): a no-skill forecaster at base rate 0.5 (uncertainty 0.25) fails: resolution 0 and uncertainty
    above the detectable margin. -/
theorem no_skill_at_even_odds_fails : ¬ murphy_detects 0 0 0 250000 22000 900000 := by decide

/-- THEOREM (counterexample): an uncalibrated forecaster fails whatever its resolution and uncertainty. -/
theorem uncalibrated_forecaster_fails (s n u m : Int) : ¬ murphy_detects 640000 s n u m 900000 := by
  unfold murphy_detects; omega

/-- THEOREM (ratchet): a shrinking margin only removes the base-rate arm: a model that clears with its uncertainty above the
    smaller margin cleared by resolution alone. -/
theorem base_rate_arm_ratchets (r s n u m m' b : Int) (hm : m' ≤ m) (hu : m' < u) (h : murphy_detects r s n u m' b) :
    murphy_detects r s n u m b ∧ 0 < s ∧ n < s := by
  unfold murphy_detects at *
  omega

/-! ## Heterogeneous effects and the harm clause (author clarification 2026-11-26, 8.205)
  A model is scored on the counterfactual effect; an intervention is useful for a group when its effect is significantly above
  zero, and refused for a group whose effect is significantly below minus the harm boundary. A positive mean over everyone is
  therefore not usefulness: one group can be refused while another is useful. Millionths scale; `zse` is `z` standard errors of the
  group's mean, `hb` the harm boundary; mirrors `group_verdict_ref` and `clearance_ref` in the reference. Codes: 1 useful,
  0 neither shown, -1 refused, -2 under-measured. -/

/-- The verdict on one group of `n` records (at least `minN` needed) with mean effect `mean`. -/
def group_verdict (n minN mean zse hb : Int) : Int :=
  if n < minN then -2 else if mean + hb + zse < 0 then -1 else if zse < mean then 1 else 0

/-- The final clearance: a useful group carrying unresolved harm (`u = 1`) is not cleared (code 3). -/
def clearance (v u : Int) : Int := if v = 1 ∧ u = 1 then 3 else v

/-- THEOREM (counterexample): a positive mean over everyone does not make an intervention useful for everyone. A group of 300
    gains 1.0 and a group of 100 loses 0.5: the pooled mean is positive (0.625), the second group is refused and the first
    is useful (standard errors 0.1, harm boundary 0.1). -/
theorem positive_mean_not_useful_for_all :
    0 < (300 * 1000000 + 100 * (-500000)) / 400 ∧
    group_verdict 100 20 (-500000) 100000 100000 = -1 ∧ group_verdict 300 20 1000000 100000 100000 = 1 := by decide

/-- THEOREM: a refused group is never counted useful (nor cleared). -/
theorem refused_group_not_useful (n minN mean zse hb : Int) (hn : minN ≤ n) (h : mean + hb + zse < 0) :
    group_verdict n minN mean zse hb = -1 ∧ group_verdict n minN mean zse hb ≠ 1 := by
  unfold group_verdict
  have : ¬ n < minN := by omega
  simp [this, h]

/-- THEOREM: an under-measured group is never proven useful or safe, whatever its mean. -/
theorem under_measured_not_useful (n minN mean zse hb : Int) (hn : n < minN) :
    group_verdict n minN mean zse hb = -2 := by
  unfold group_verdict; simp [hn]

/-- THEOREM (acceptance): a group shown useful has a positive mean effect, and one that is not under-measured (with a
    non-negative standard error) is not harmed. -/
theorem useful_group_positive (n minN mean zse hb : Int) (hzse : 0 ≤ zse)
    (h : group_verdict n minN mean zse hb = 1) : 0 < mean ∧ 0 ≤ mean + hb + zse := by
  unfold group_verdict at h
  split_ifs at h with h1 h2 h3 <;> omega

/-- THEOREM (counterexample): a useful group with unresolved harm is not cleared; every cleared group was shown useful and
    had no unresolved harm. -/
theorem unresolved_harm_not_cleared (v : Int) : clearance v 1 ≠ 1 := by
  unfold clearance; split_ifs <;> omega

theorem cleared_was_useful (v u : Int) (h : clearance v u = 1) : v = 1 ∧ u ≠ 1 := by
  unfold clearance at h
  split_ifs at h with h1
  · omega
  · refine ⟨h, ?_⟩; intro hu; exact h1 ⟨h, hu⟩

/-- A discovered subgroup stands when the trait chosen from many tried (`bar`, corrected for the number tried) is significant on
    the records that chose it, and again at `z` on records that did not, with the same sign. -/
def subgroup_confirmed (tsel tconf bar z : Int) : Prop := bar < |tsel| ∧ z < |tconf| ∧ 0 < tsel * tconf

instance (a b c d : Int) : Decidable (subgroup_confirmed a b c d) := by unfold subgroup_confirmed; infer_instance

/-- THEOREM (counterexample, fishing): a split that tops many tried (t = 3.1 against the corrected bar 2.9) but does not hold on
    fresh records (t = 0.4 against z = 2) is not a subgroup. -/
theorem fished_split_not_confirmed : ¬ subgroup_confirmed 3100000 400000 2900000 2000000 := by decide

/-- THEOREM (acceptance): a split significant at the corrected bar on the choosing records and at z on the confirming ones, with the
    same sign, is a subgroup. -/
theorem real_split_confirmed : subgroup_confirmed 4300000 3900000 2900000 2000000 := by decide

/-- THEOREM: a confirmed subgroup was significant beyond the plain `z` on both halves, whatever the correction. -/
theorem confirmed_beyond_z (tsel tconf bar z : Int) (hb : z ≤ bar) (h : subgroup_confirmed tsel tconf bar z) :
    z < |tsel| ∧ z < |tconf| := by
  obtain ⟨h1, h2, _⟩ := h
  exact ⟨by omega, h2⟩

end Benefuture.Measurement
