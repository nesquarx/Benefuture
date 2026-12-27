/-
  Benefuture.Subgoals.Justice
  Formalization of Crime (Cr ∈ T), Restorative Justice (J), and Reparations.
  Corresponds to: Bf_Pseudocode.txt L115-117, L119, and Justice.txt / Crime.txt
  "Crime«Cr» := Ha | Informed(Volition ∨ Inaction(Lw_mandate ∨ Contract));"
  "J := Repair(Ha) ∧ Prevent(Cr), Restorative;"
-/

import Mathlib.Data.Real.Basic
import Mathlib.Tactic.Linarith
import Benefuture.Ontology.Thing
import Benefuture.Ontology.Person

namespace Benefuture.Subgoals

open Benefuture.Ontology

/-- 
  Crime (Cr ∈ T): Harm caused through informed volition or culpable inaction:
  Cr := Ha | Informed(Volition ∨ Inaction(Lw_mandate ∨ Contract)).
-/
structure Crime extends Thing where
  perpetrator  : Person
  victim       : Person
  harmAmount   : Int
  isInformed   : Bool
  hasVolition  : Bool
  /-- Informed inaction against a committed action: a duty from a contract, including a law once
      communicated (author ruling, BACKPROPAGATION 8.17). -/
  breachedDuty : Bool := false
  h_harm_pos   : 0 < harmAmount
  h_culpable   : isInformed = true ∧ (hasVolition = true ∨ breachedDuty = true)
  deriving Repr

/-- Coercion: Every Crime is canonically a Thing in Reality. -/
instance : Coe Crime Thing where
  coe cr := cr.toThing


/-- 
  Restorative Package (extends Thing):
  reparationToVictim : Restitution restoring victim's baseline
  rehabilitationCost : Educational and behavioral rehabilitation of perpetrator
-/
structure RestorativePackage extends Thing where
  crime              : Crime
  reparationToVictim : Int
  rehabilitationCost : Int
  deriving Repr

/-- Coercion: Every RestorativePackage is canonically a Thing in Reality. -/
instance : Coe RestorativePackage Thing where
  coe rp := rp.toThing


/-- Helper constructor for Crimes grounded in reality. -/
def Crime.mkSimple (id : String) (perp victim : Person) (harm : Int) (h_pos : 0 < harm) : Crime :=
  { toThing := Thing.mkSimple id s!"crime_{id}" "reality_substrate" 0,
    perpetrator := perp, victim := victim, harmAmount := harm,
    isInformed := true, hasVolition := true, h_harm_pos := h_pos, h_culpable := ⟨rfl, Or.inl rfl⟩ }

/-- Helper constructor for RestorativePackages. -/
def RestorativePackage.mkSimple (id : String) (cr : Crime) (reparation rehab : Int) : RestorativePackage :=
  { toThing := Thing.mkSimple id s!"restorative_{id}" "justice_substrate" 0,
    crime := cr, reparationToVictim := reparation, rehabilitationCost := rehab }

/-- 
  Net societal residual harm after restorative justice intervention:
  ResidualHarm = OriginalHarm - ReparationPaid.
-/
def residual_societal_harm (pkg : RestorativePackage) : Int :=
  pkg.crime.harmAmount - pkg.reparationToVictim

/-- 
  THEOREM: Restorative Minimization Theorem.
  When full restitution is paid to the victim (reparation = harmAmount),
  the uncompensated residual harm drops to zero, restoring the civilizational baseline.
-/
theorem full_reparation_eliminates_residual_harm 
    (pkg : RestorativePackage) (h_full : pkg.reparationToVictim = pkg.crime.harmAmount) :
    residual_societal_harm pkg = 0 := by
  unfold residual_societal_harm
  rw [h_full]
  omega

/-- 
  Accident (extends Thing):
  When harm is caused without informed volition or culpable inaction:
  Harm occurs, but isInformed = false ∨ (hasVolition = false ∧ breachedDuty = false).
  Repair is owed either way (author ruling, BACKPROPAGATION 8.17).
  Corresponds to: Crime.txt L9.
-/
structure Accident extends Thing where
  operator    : Person
  victim      : Person
  harmAmount  : Int
  isInformed  : Bool
  hasVolition : Bool
  breachedDuty : Bool := false
  h_harm_pos  : 0 < harmAmount
  h_accidental : isInformed = false ∨ (hasVolition = false ∧ breachedDuty = false)
  deriving Repr

instance : Coe Accident Thing where
  coe acc := acc.toThing


/-- 
  Accident Resolution Package:
  Victim receives full restorative restitution, but the operator incurs 
  ZERO punitive friction or criminal sanctions.
-/
structure AccidentResolution extends Thing where
  accident           : Accident
  reparationToVictim : Int
  punitivePenalty    : Int
  deriving Repr

instance : Coe AccidentResolution Thing where
  coe ar := ar.toThing


/-- 
  Standard pure restitution resolution for an accident:
  Reparation equals harm, punitive penalty is strictly zero.
-/
def mk_accident_pure_restitution (acc : Accident) : AccidentResolution :=
  { toThing := Thing.mkSimple s!"res_{acc.id}" s!"accident_res_{acc.id}" "restorative_justice" 0,
    accident := acc, reparationToVictim := acc.harmAmount, punitivePenalty := 0 }

/-- 
  THEOREM: Pure Restitution for Accidents Invariant (Crime.txt L9 & Justice.txt).
  An accident resolved through standard restorative justice completely eliminates 
  residual victim harm while assessing zero punitive friction on the operator.
-/
theorem accident_requires_pure_restitution_without_punitive_friction (acc : Accident) :
    let res := mk_accident_pure_restitution acc
    acc.harmAmount - res.reparationToVictim = 0 ∧ res.punitivePenalty = 0 := by
  dsimp [mk_accident_pure_restitution]
  omega

/-- 
  Ontological Classification of a Harmful Action (L116: Cr := Ha | Informed(Volition ∨
  Inaction(Lw_mandate ∨ Contract))):
  A harmful event constitutes a Crime (Cr) iff it was committed with verified epistemic awareness
  (isInformed = true) and either intentional volition (hasVolition = true) or inaction against a
  law's mandate or a contract (breachedDuty = true). Otherwise, it is an Accident.
  Corresponds to: Bf_Pseudocode.txt L116 & Crime.txt L9.
-/
def is_crime_classification (isInformed : Bool) (hasVolition : Bool) (breachedDuty : Bool := false) : Bool :=
  isInformed && (hasVolition || breachedDuty)

/-- 
  THEOREM: Crime and Accident Invariants are Mutually Exclusive.
  No harmful event is both classified a Crime (informed, and volition or breach of a law's
  mandate or contract, L116) and meets the Accident condition (uninformed, or neither volition
  nor breached duty).
-/
theorem crime_and_accident_mutually_exclusive (isInformed hasVolition breachedDuty : Bool) :
    ¬ (is_crime_classification isInformed hasVolition breachedDuty = true ∧
        (isInformed = false ∨ (hasVolition = false ∧ breachedDuty = false))) := by
  cases isInformed <;> cases hasVolition <;> cases breachedDuty <;> simp [is_crime_classification]

/-- 
  THEOREM: Culpability Classification Invariant (Informed Volition).
  An actor who acts with verified information (isInformed = true) and deliberate volition (hasVolition = true)
  is rigorously classified as committing a Crime.
-/
theorem verified_informed_volition_is_crime :
    is_crime_classification true true = true := by
  rfl

/-- 
  THEOREM: Uninformed Action is an Accident.
  An actor operating without epistemic notice (isInformed = false) 
  cannot be classified as a Crime, regardless of volition.
-/
theorem uninformed_action_is_accident (vol : Bool) :
    is_crime_classification false vol = false := by
  cases vol <;> rfl

/-- 
  THEOREM: Involuntary Action without breached duty is an Accident.
  An actor operating without volition (hasVolition = false) and with no breached duty (the default)
  cannot be classified as a Crime, regardless of information state.
-/
theorem involuntary_action_is_accident (inf : Bool) :
    is_crime_classification inf false = false := by
  cases inf <;> rfl

/-- 
  Epistemic Notice and Volition State:
  Distinguishes genuine ignorance from culpable willful negligence.
-/
inductive EpistemicNotice where
  | WarningVerifiedLogged : EpistemicNotice  -- BTS recorded verified warning received
  | NoWarningAvailable    : EpistemicNotice  -- Information was unavailable / unknown
  deriving Repr, DecidableEq

/-- Backward-compatible bridge to EpistemicNotice. -/
def classify_harmful_action 
    (notice : EpistemicNotice) (proceeded : Bool) : Bool :=
  match notice with
  | .WarningVerifiedLogged => is_crime_classification true proceeded
  | .NoWarningAvailable    => is_crime_classification false proceeded

theorem warning_ignored_constitutes_crime :
    classify_harmful_action .WarningVerifiedLogged true = true := by
  rfl

theorem absence_of_notice_is_accident (proceeded : Bool) :
    classify_harmful_action .NoWarningAvailable proceeded = false := by
  cases proceeded <;> rfl

/--
  THEOREM: Informed inaction against a committed action is a crime (L116: Informed(Volition ∨
  Inaction)). A driver bound by traffic law who sees the pedestrian and does not brake.
-/
theorem informed_inaction_under_duty_is_crime :
    is_crime_classification true false true = true := by
  rfl

/--
  THEOREM: Inaction without a committed action is not a crime, informed or not. A bystander with
  no duty has no causal contribution to the harm (assessed against inaction, its counterfactual is
  itself), so no crime arises from it.
-/
theorem inaction_without_duty_is_not_crime (isInformed : Bool) :
    is_crime_classification isInformed false false = false := by
  cases isInformed <;> rfl

/--
  THEOREM: An uninformed breach is an accident: repair is owed, no crime.
-/
theorem uninformed_breach_is_accident (hasVolition breachedDuty : Bool) :
    is_crime_classification false hasVolition breachedDuty = false := by
  rfl

abbrev Cr := Crime
abbrev J := RestorativePackage

/-- Causal distribution penalty capacity cap for an accident (L96:
    `Accident → Penalize ≤ Capacity, Ad(rest), Mandate(Ed)`, author ruling 8.157 ii):
    the contributor's penalty share is bounded by their capacity. -/
noncomputable def accident_contributor (harm cap : ℝ) : ℝ :=
  min harm cap

/-- Remainder of an accidental harm carried by the administration (`Ad(rest)`; L96,
    author ruling 8.157 ii). -/
noncomputable def accident_admin (harm cap : ℝ) : ℝ :=
  harm - min harm cap

/-- Conservation of accidental harm across contributor and administration:
    `accident_contributor harm cap + accident_admin harm cap = harm`. -/
theorem accident_split_conserves (harm cap : ℝ) :
    accident_contributor harm cap + accident_admin harm cap = harm := by
  unfold accident_contributor accident_admin
  ring

/-- The contributor's share of an accident never exceeds their capacity `cap`. -/
theorem accident_contributor_le_cap (harm cap : ℝ) :
    accident_contributor harm cap ≤ cap := by
  unfold accident_contributor
  exact min_le_right harm cap

/-- Both shares of a non-negative accident within non-negative capacity are non-negative. -/
theorem accident_split_nonneg (harm cap : ℝ) (hh : 0 ≤ harm) (hc : 0 ≤ cap) :
    0 ≤ accident_contributor harm cap ∧ 0 ≤ accident_admin harm cap := by
  unfold accident_contributor accident_admin
  exact ⟨le_min hh hc, sub_nonneg.mpr (min_le_left harm cap)⟩

/-- When an accident fits within capacity, the contributor pays all of it and
    the administration carries zero. -/
theorem accident_within_cap (harm cap : ℝ) (hle : harm ≤ cap) :
    accident_contributor harm cap = harm ∧ accident_admin harm cap = 0 := by
  unfold accident_contributor accident_admin
  simp [min_eq_left hle]

/-- When an accident exceeds capacity, the contributor pays exactly `cap` and
    the administration carries the excess `harm - cap`. -/
theorem accident_over_cap (harm cap : ℝ) (hge : cap ≤ harm) :
    accident_contributor harm cap = cap ∧ accident_admin harm cap = harm - cap := by
  unfold accident_contributor accident_admin
  simp [min_eq_right hge]

/-- Recorded exposure from mandated education after an accident (`Mandate(Ed)`, L96;
    `Informed := ∃ I ∈ Mem | I ∈ U(Ha(Outcome))`, L116, author rulings 8.157 iv, 8.159). -/
def post_education_informed (wasInformed mandatedEd : Bool) : Bool :=
  wasInformed || mandatedEd

/-- Mandating education after an accident makes any repeat breach (`hasVolition` or
    `breachedDuty`) informed and therefore classified as a crime (8.157 iv, 8.159). -/
theorem mandated_education_informs_repeat (wasInformed hasVolition breachedDuty : Bool)
    (h_breach : hasVolition = true ∨ breachedDuty = true) :
    is_crime_classification (post_education_informed wasInformed true) hasVolition breachedDuty = true := by
  unfold is_crime_classification post_education_informed
  rcases h_breach with h | h <;> simp [h]

/-- Repeated-pattern escalation count from negative domain reputation events (`pattern(Re_-ve(Dn))`;
    L117 `Rehabilitate(Escalate ← pattern(Re_-ve(Dn)))`, author ruling 8.157 i).
    An isolated lapse (`domNegEvents < patternMin`) triggers zero escalation (`0`), while once the
    pattern threshold `patternMin > 0` is reached the escalation count steps `1, 2, ...`. -/
def pattern_escalation_repeats (domNegEvents patternMin : Nat) : Nat :=
  if patternMin = 0 ∨ domNegEvents < patternMin then 0 else domNegEvents - patternMin + 1

/-- Isolated or below-threshold negative events cause zero sanction escalation (8.157 i). -/
theorem isolated_lapse_zero_escalation (domNegEvents patternMin : Nat)
    (h_lt : domNegEvents < patternMin) :
    pattern_escalation_repeats domNegEvents patternMin = 0 := by
  unfold pattern_escalation_repeats
  simp [h_lt]

/-- Once negative domain events reach a positive pattern threshold, escalation triggers strictly. -/
theorem repeated_pattern_escalates (domNegEvents patternMin : Nat)
    (h_pos : 0 < patternMin) (h_ge : patternMin ≤ domNegEvents) :
    0 < pattern_escalation_repeats domNegEvents patternMin := by
  unfold pattern_escalation_repeats
  have hne : patternMin ≠ 0 := Nat.ne_of_gt h_pos
  have hnotlt : ¬ domNegEvents < patternMin := Nat.not_lt.mpr h_ge
  simp [hne, hnotlt]

/-- Pattern escalation count is monotone non-decreasing in negative domain event count. -/
theorem pattern_escalation_monotone (a b patternMin : Nat) (hle : a ≤ b) :
    pattern_escalation_repeats a patternMin ≤ pattern_escalation_repeats b patternMin := by
  unfold pattern_escalation_repeats
  by_cases hp : patternMin = 0
  · simp [hp]
  · by_cases ha : a < patternMin
    · simp [hp, ha]
    · have hb : ¬ b < patternMin := fun h => ha (Nat.lt_of_le_of_lt hle h)
      simp only [hp, ha, hb, false_or, ↓reduceIte]
      omega

/-- Graduated sanction escrow credence from permanent deception count plus repeated domain negative
    pattern (`8.157 i`, `8.157 iii`: escrow ratcheting is the graduated sanction, while reputation
    penalties remain proportional to assessed harm). Floored at `floorC` so honest future work is
    never excluded (`< patternMin` matches baseline `repeat_escrow_credence`). -/
noncomputable def sanction_escrow_credence (cred negShare : ℝ)
    (deceptions domNegEvents patternMin : Nat) (growth floorC : ℝ) : ℝ :=
  let esc := deceptions + pattern_escalation_repeats domNegEvents patternMin
  max floorC ((1 / 2 + (cred - 1 / 2) * (1 - negShare)) * (1 / (1 + growth)) ^ esc)

/-- Domain-scoped rehabilitative restraint (`Prevent(Cr)` / L117; Justice §Rehabilitation): isolated
    crime/negative events keep full participation (`baseShare`), while repeated criminal patterns
    scale proposal weight by `stepDecay ^ esc` down to a positive floor `minShare` so actors can
    still contribute honestly. -/
noncomputable def rehabilitate_restraint (baseShare : ℝ) (crimeEvents patternMin : Nat)
    (stepDecay minShare : ℝ) : ℝ :=
  let esc := pattern_escalation_repeats crimeEvents patternMin
  if esc = 0 then baseShare else max minShare (baseShare * stepDecay ^ esc)

theorem isolated_lapse_no_restraint (baseShare : ℝ) (crimeEvents patternMin : Nat)
    (stepDecay minShare : ℝ) (h_lt : crimeEvents < patternMin) :
    rehabilitate_restraint baseShare crimeEvents patternMin stepDecay minShare = baseShare := by
  unfold rehabilitate_restraint
  simp [isolated_lapse_zero_escalation crimeEvents patternMin h_lt]

theorem sanction_escrow_ge_floor (cred negShare : ℝ) (deceptions domNegEvents patternMin : Nat)
    (growth floorC : ℝ) :
    floorC ≤ sanction_escrow_credence cred negShare deceptions domNegEvents patternMin growth floorC := by
  unfold sanction_escrow_credence
  exact le_max_left _ _

theorem sanction_escrow_monotone_in_pattern (cred negShare : ℝ)
    (deceptions a b patternMin : Nat) (growth floorC : ℝ)
    (hcred0 : 0 ≤ cred) (hns0 : 0 ≤ negShare) (hns1 : negShare ≤ 1)
    (hg : 0 ≤ growth) (hle : a ≤ b) :
    sanction_escrow_credence cred negShare deceptions b patternMin growth floorC ≤
      sanction_escrow_credence cred negShare deceptions a patternMin growth floorC := by
  unfold sanction_escrow_credence
  apply max_le_max_left floorC
  have hbase : 0 ≤ 1 / 2 + (cred - 1 / 2) * (1 - negShare) := by nlinarith
  apply mul_le_mul_of_nonneg_left _ hbase
  have hdiv_nonneg : 0 ≤ 1 / (1 + growth) := by positivity
  have hdiv_le_one : 1 / (1 + growth) ≤ 1 := by
    rw [div_le_one (by linarith)]
    linarith
  exact pow_le_pow_of_le_one hdiv_nonneg hdiv_le_one
    (Nat.add_le_add_left (pattern_escalation_monotone a b patternMin hle) deceptions)

theorem rehabilitate_restraint_ge_min (baseShare : ℝ) (crimeEvents patternMin : Nat)
    (stepDecay minShare : ℝ) (hmin : minShare ≤ baseShare) :
    minShare ≤ rehabilitate_restraint baseShare crimeEvents patternMin stepDecay minShare := by
  unfold rehabilitate_restraint
  by_cases h0 : pattern_escalation_repeats crimeEvents patternMin = 0
  · simp [h0, hmin]
  · simp [h0]

/-- Four-factor responsibility weight for causal distribution (`L96`, author rulings 8.152 & 8.159):
    `Responsibility(Informed, Counterfactual, Severity, Duty)`. Doing (`isAct = true`) and allowing
    (`isAct = false`) share parity when informed under a duty (`isInformed && hasDuty`); omissions
    by an un-obligated bystander (`!isAct && !hasDuty`) carry zero responsibility (minimal duties,
    8.46); uninformed accidents scale by attenuated `accidentFactor ∈ [0, 1]`. -/
noncomputable def responsibility_factor (isAct isInformed hasDuty : Bool)
    (counterfactualRatio severityScale accidentFactor : ℝ) : ℝ :=
  let roleWeight : ℝ :=
    if !isAct && !hasDuty then 0
    else if isInformed then 1
    else min 1 (max 0 accidentFactor)
  roleWeight * min 1 (max 0 counterfactualRatio) * max 0 severityScale

/-- Doing and allowing parity (author ruling 8.152): for an informed actor under a duty, causing
    a harm actively and failing to prevent it carry identical responsibility. -/
theorem doing_allowing_parity_when_informed_duty
    (cf sev acc : ℝ) :
    responsibility_factor true true true cf sev acc =
      responsibility_factor false true true cf sev acc := by
  unfold responsibility_factor
  simp

/-- Minimal-duty bystander safeguard (8.46, 8.152): an un-obligated bystander's omission carries
    zero responsibility regardless of awareness or severity. -/
theorem bystander_omission_zero_responsibility
    (inf : Bool) (cf sev acc : ℝ) :
    responsibility_factor false inf false cf sev acc = 0 := by
  unfold responsibility_factor
  simp

/-- Zero counterfactual effect incurs zero responsibility (harm that would have happened anyway). -/
theorem zero_counterfactual_zero_responsibility
    (isAct isInformed hasDuty : Bool) {cf : ℝ} (hcf : cf ≤ 0) (sev acc : ℝ) :
    responsibility_factor isAct isInformed hasDuty cf sev acc = 0 := by
  unfold responsibility_factor
  have hm : max 0 cf = 0 := max_eq_left hcf
  simp [hm]

/-- Responsibility factor is always non-negative. -/
theorem responsibility_nonneg
    (isAct isInformed hasDuty : Bool) (cf sev acc : ℝ) :
    0 ≤ responsibility_factor isAct isInformed hasDuty cf sev acc := by
  unfold responsibility_factor
  refine mul_nonneg (mul_nonneg ?_ (le_min zero_le_one (le_max_left _ _))) (le_max_left _ _)
  cases isAct <;> cases isInformed <;> cases hasDuty <;> simp [le_min zero_le_one (le_max_left _ _)]

/-- Responsibility is monotonically non-decreasing in severity. -/
theorem responsibility_monotone_in_severity
    (isAct isInformed hasDuty : Bool) (cf acc : ℝ) {sev₁ sev₂ : ℝ} (hsev : sev₁ ≤ sev₂) :
    responsibility_factor isAct isInformed hasDuty cf sev₁ acc ≤
      responsibility_factor isAct isInformed hasDuty cf sev₂ acc := by
  unfold responsibility_factor
  refine mul_le_mul_of_nonneg_left (max_le_max_left 0 hsev) ?_
  refine mul_nonneg ?_ (le_min zero_le_one (le_max_left _ _))
  cases isAct <;> cases isInformed <;> cases hasDuty <;> simp [le_min zero_le_one (le_max_left _ _)]

/-- Being informed never carries less responsibility than being uninformed (`!Ig_pays`, 8.152 / 8.159). -/
theorem informed_ge_uninformed_responsibility
    (isAct hasDuty : Bool) (cf sev acc : ℝ) :
    responsibility_factor isAct false hasDuty cf sev acc ≤
      responsibility_factor isAct true hasDuty cf sev acc := by
  unfold responsibility_factor
  refine mul_le_mul_of_nonneg_right
    (mul_le_mul_of_nonneg_right ?_ (le_min zero_le_one (le_max_left _ _))) (le_max_left _ _)
  cases isAct <;> cases hasDuty <;> simp

/-- Restraint burden (`L121` Proportional; author ruling 8.169): the severity of a forcible
    restraint grows with its duration, `sev * (1 + dur / durScale)`. -/
noncomputable def restraint_burden (sev dur durScale : ℝ) : ℝ := sev * (1 + dur / durScale)

/-- Probability that a forcible restraint by the Administration is audited (`L121` DueProcess; AdvAp,
    funded from the commons; author ruling 8.169 option c): a floor plus a share rising with the
    burden, reaching 1 at the governed severity bar `bar`. -/
noncomputable def restraint_audit_prob (sev dur durScale bar floorP : ℝ) : ℝ :=
  min 1 (floorP + (1 - floorP) * (restraint_burden sev dur durScale / bar))

/-- Liability of the enforcing entity for a restraint (`L120` liability order; ruling 8.169): zero
    when the audit upholds the restraint, otherwise the weight `kappa` times the cost it imposed.
    The commons carries the audit cost; the enforcer carries this. -/
noncomputable def false_restraint_liability (upheld : Bool) (kappa cost : ℝ) : ℝ :=
  if upheld then 0 else max 0 kappa * max 0 cost

theorem restraint_audit_prob_certain_above_bar (sev dur durScale bar floorP : ℝ)
    (hbar : 0 < bar) (hf : floorP ≤ 1)
    (h : bar ≤ restraint_burden sev dur durScale) :
    restraint_audit_prob sev dur durScale bar floorP = 1 := by
  unfold restraint_audit_prob
  apply min_eq_left
  have h1 : 1 ≤ restraint_burden sev dur durScale / bar := by
    rw [le_div_iff₀ hbar]; linarith
  nlinarith

theorem restraint_audit_prob_below_one_below_bar (sev dur durScale bar floorP : ℝ)
    (hbar : 0 < bar) (hf : floorP < 1)
    (h : restraint_burden sev dur durScale < bar) :
    restraint_audit_prob sev dur durScale bar floorP < 1 := by
  unfold restraint_audit_prob
  apply lt_of_le_of_lt (min_le_right _ _)
  have h1 : restraint_burden sev dur durScale / bar < 1 := by
    rw [div_lt_iff₀ hbar]; linarith
  nlinarith

theorem restraint_audit_prob_mono_in_burden (b1 b2 bar floorP : ℝ)
    (hbar : 0 < bar) (hf : floorP ≤ 1) (hle : b1 ≤ b2) :
    min 1 (floorP + (1 - floorP) * (b1 / bar)) ≤ min 1 (floorP + (1 - floorP) * (b2 / bar)) := by
  apply min_le_min_left
  have : b1 / bar ≤ b2 / bar := div_le_div_of_nonneg_right hle hbar.le
  nlinarith

/-- Monotone in severity at fixed duration. -/
theorem restraint_audit_prob_mono_severity (s1 s2 dur durScale bar floorP : ℝ)
    (hbar : 0 < bar) (hf : floorP ≤ 1) (hd : 0 ≤ dur) (hds : 0 < durScale) (hle : s1 ≤ s2) :
    restraint_audit_prob s1 dur durScale bar floorP ≤ restraint_audit_prob s2 dur durScale bar floorP := by
  unfold restraint_audit_prob
  apply restraint_audit_prob_mono_in_burden _ _ bar floorP hbar hf
  unfold restraint_burden
  have : 0 ≤ 1 + dur / durScale := by positivity
  exact mul_le_mul_of_nonneg_right hle this

/-- Monotone in duration at fixed non-negative severity. -/
theorem restraint_audit_prob_mono_duration (sev d1 d2 durScale bar floorP : ℝ)
    (hbar : 0 < bar) (hf : floorP ≤ 1) (hs : 0 ≤ sev) (hds : 0 < durScale) (hle : d1 ≤ d2) :
    restraint_audit_prob sev d1 durScale bar floorP ≤ restraint_audit_prob sev d2 durScale bar floorP := by
  unfold restraint_audit_prob
  apply restraint_audit_prob_mono_in_burden _ _ bar floorP hbar hf
  unfold restraint_burden
  have : d1 / durScale ≤ d2 / durScale := div_le_div_of_nonneg_right hle hds.le
  exact mul_le_mul_of_nonneg_left (by linarith) hs

theorem false_restraint_liability_zero_when_upheld (kappa cost : ℝ) :
    false_restraint_liability true kappa cost = 0 := by
  simp [false_restraint_liability]

/-- Counterexample guard: an overturned restraint at positive weight and cost is never free for the
    enforcer (the unaudited, costless restraint of the toy enforcement world is exactly zero). -/
theorem false_restraint_liability_positive_when_overturned (kappa cost : ℝ)
    (hk : 0 < kappa) (hc : 0 < cost) :
    0 < false_restraint_liability false kappa cost := by
  simp only [false_restraint_liability, Bool.false_eq_true, if_false]
  rw [max_eq_right hk.le, max_eq_right hc.le]
  exact mul_pos hk hc

theorem false_restraint_liability_mono_kappa (k1 k2 cost : ℝ) (hle : k1 ≤ k2) :
    false_restraint_liability false k1 cost ≤ false_restraint_liability false k2 cost := by
  simp only [false_restraint_liability, Bool.false_eq_true, if_false]
  exact mul_le_mul_of_nonneg_right (max_le_max_left 0 hle) (le_max_left 0 cost)

/-- Weight of an audit's credence `conf` that the restraint was false (ruling 8.169 iii, a lead
    decision pending author review; precedent `sanction_escrow_credence`): truth levels never reach 1,
    so the audit speaks in credence, not verdict. Zero at and below one half (no better than a coin),
    rising linearly to 1 at certainty. -/
noncomputable def restraint_audit_weight (conf : ℝ) : ℝ := min 1 (max 0 (2 * conf - 1))

/-- Credence-scaled liability of the enforcing entity: the weighted share of the cost the audit
    believes was imposed falsely, `kappa * cost * weight(conf)`. At certainty it is the binary
    `false_restraint_liability false`. -/
noncomputable def credence_restraint_liability (conf kappa cost : ℝ) : ℝ :=
  max 0 kappa * max 0 cost * restraint_audit_weight conf

theorem restraint_audit_weight_zero_at_or_below_half (conf : ℝ) (h : conf ≤ 1 / 2) :
    restraint_audit_weight conf = 0 := by
  unfold restraint_audit_weight
  have : max 0 (2 * conf - 1) = 0 := max_eq_left (by linarith)
  rw [this]; norm_num

theorem restraint_audit_weight_mono (c1 c2 : ℝ) (hle : c1 ≤ c2) :
    restraint_audit_weight c1 ≤ restraint_audit_weight c2 := by
  unfold restraint_audit_weight
  exact min_le_min_left 1 (max_le_max_left 0 (by linarith))

theorem restraint_audit_weight_nonneg (conf : ℝ) : 0 ≤ restraint_audit_weight conf := by
  unfold restraint_audit_weight
  exact le_min zero_le_one (le_max_left _ _)

theorem restraint_audit_weight_le_one (conf : ℝ) : restraint_audit_weight conf ≤ 1 :=
  min_le_left _ _

/-- Liability is monotone in the audit's confidence. -/
theorem credence_restraint_liability_mono_conf (c1 c2 kappa cost : ℝ) (hle : c1 ≤ c2) :
    credence_restraint_liability c1 kappa cost ≤ credence_restraint_liability c2 kappa cost := by
  unfold credence_restraint_liability
  have h0 : 0 ≤ max 0 kappa * max 0 cost := mul_nonneg (le_max_left _ _) (le_max_left _ _)
  exact mul_le_mul_of_nonneg_left (restraint_audit_weight_mono c1 c2 hle) h0

/-- No liability when the audit is no better than a coin. -/
theorem credence_restraint_liability_zero_at_or_below_half (conf kappa cost : ℝ) (h : conf ≤ 1 / 2) :
    credence_restraint_liability conf kappa cost = 0 := by
  unfold credence_restraint_liability
  rw [restraint_audit_weight_zero_at_or_below_half conf h]; simp

/-- At certainty it is the binary liability. -/
theorem credence_restraint_liability_certain (kappa cost : ℝ) :
    credence_restraint_liability 1 kappa cost = false_restraint_liability false kappa cost := by
  unfold credence_restraint_liability restraint_audit_weight
  have : min (1:ℝ) (max 0 (2 * 1 - 1)) = 1 := by norm_num
  rw [this, false_restraint_liability]
  simp

/-- Never above the binary liability (doubt only lightens it). -/
theorem credence_restraint_liability_le_binary (conf kappa cost : ℝ) :
    credence_restraint_liability conf kappa cost ≤ false_restraint_liability false kappa cost := by
  have h := credence_restraint_liability_mono_conf conf (max conf 1) kappa cost (le_max_left _ _)
  have h2 : credence_restraint_liability (max conf 1) kappa cost = credence_restraint_liability 1 kappa cost := by
    unfold credence_restraint_liability restraint_audit_weight
    have a : min 1 (max 0 (2 * max conf 1 - 1)) = 1 :=
      min_eq_left (le_max_of_le_right (by nlinarith [le_max_right conf 1]))
    have b : min 1 (max 0 (2 * (1:ℝ) - 1)) = 1 := by norm_num
    rw [a, b]
  rw [h2, credence_restraint_liability_certain] at h
  exact h

/-- Restraint-balance alarm (ruling 8.170 e; `L115`, `L117` J): the justice process is flagged flawed
    when, over at least `minAudits` audited verdicts, the findings of false restraint reach `ratio`
    times the findings of true restraint (default `ratio = 1`: false restraints must stay below true
    ones). It reads audited outputs only; no hidden confidence enters. -/
def restraint_balance_flawed (minAudits falseN trueN : ℕ) (ratio : ℝ) : Prop :=
  minAudits ≤ falseN + trueN ∧ ratio * (trueN : ℝ) ≤ (falseN : ℝ)

/-- With the default ratio, false restraints at or above true ones raise the alarm. -/
theorem restraint_balance_flawed_of_false_ge_true (minAudits falseN trueN : ℕ) (ratio : ℝ)
    (hr : ratio ≤ 1) (hn : minAudits ≤ falseN + trueN) (h : trueN ≤ falseN) :
    restraint_balance_flawed minAudits falseN trueN ratio := by
  refine ⟨hn, ?_⟩
  have ht : (0:ℝ) ≤ trueN := Nat.cast_nonneg _
  have hf : (trueN : ℝ) ≤ falseN := by exact_mod_cast h
  nlinarith

/-- Counterexample guard: a nominal process (false below true, ratio at least 1) is not flagged. -/
theorem restraint_balance_not_flawed_when_false_lt_true (minAudits falseN trueN : ℕ) (ratio : ℝ)
    (hr : 1 ≤ ratio) (h : falseN < trueN) :
    ¬ restraint_balance_flawed minAudits falseN trueN ratio := by
  rintro ⟨_, h2⟩
  have hf : (falseN : ℝ) + 1 ≤ trueN := by exact_mod_cast h
  have ht : (0:ℝ) ≤ trueN := Nat.cast_nonneg _
  nlinarith

/-- Too few audits to judge: no alarm. -/
theorem restraint_balance_not_flawed_below_min_audits (minAudits falseN trueN : ℕ) (ratio : ℝ)
    (h : falseN + trueN < minAudits) :
    ¬ restraint_balance_flawed minAudits falseN trueN ratio := by
  rintro ⟨h1, _⟩
  omega

/-- More false findings never lower the alarm. -/
theorem restraint_balance_flawed_mono (minAudits f1 f2 trueN : ℕ) (ratio : ℝ) (hle : f1 ≤ f2)
    (h : restraint_balance_flawed minAudits f1 trueN ratio) :
    restraint_balance_flawed minAudits f2 trueN ratio := by
  obtain ⟨h1, h2⟩ := h
  refine ⟨by omega, ?_⟩
  have : (f1 : ℝ) ≤ f2 := by exact_mod_cast hle
  linarith

/-- Interval alarm of the justice process (ruling 8.175 (1); `L115`, `L117` J): the audited false
    share exceeds the share the bar `ratio` allows (`ratio / (1 + ratio)`) with its Wilson lower
    bound at `z` standard errors, over at least `minAudits` audited verdicts. The Wilson interval
    inverts the score test, so "the lower bound exceeds the bar" is, without a square root or a
    division, `ratio * trueN < falseN` and `z^2 * ratio * (falseN + trueN) < (falseN - ratio * trueN)^2`.
    It reads audited outputs only. At `z = 0` it is the point rule with a strict bar. -/
def restraint_alarm_interval (minAudits falseN trueN : ℕ) (ratio z : ℝ) : Prop :=
  minAudits ≤ falseN + trueN ∧ ratio * (trueN : ℝ) < (falseN : ℝ) ∧
    z ^ 2 * ratio * ((falseN : ℝ) + trueN) < ((falseN : ℝ) - ratio * trueN) ^ 2

/-- The interval alarm is stricter than the point alarm: whenever it fires, the point alarm fires. -/
theorem restraint_alarm_interval_implies_point (minAudits falseN trueN : ℕ) (ratio z : ℝ)
    (h : restraint_alarm_interval minAudits falseN trueN ratio z) :
    restraint_balance_flawed minAudits falseN trueN ratio :=
  ⟨h.1, le_of_lt h.2.1⟩

/-- Counterexample guard: a nominal process (false findings at or below `ratio` times the true ones)
    is never flagged, at any confidence. -/
theorem restraint_alarm_interval_quiet_when_nominal (minAudits falseN trueN : ℕ) (ratio z : ℝ)
    (h : (falseN : ℝ) ≤ ratio * trueN) :
    ¬ restraint_alarm_interval minAudits falseN trueN ratio z := by
  rintro ⟨_, h2, _⟩
  linarith

/-- Too few audits to judge: no alarm. -/
theorem restraint_alarm_interval_below_min_audits (minAudits falseN trueN : ℕ) (ratio z : ℝ)
    (h : falseN + trueN < minAudits) :
    ¬ restraint_alarm_interval minAudits falseN trueN ratio z := by
  rintro ⟨h1, _⟩
  omega

/-- At `z = 0` the interval alarm is the point rule with a strict bar. -/
theorem restraint_alarm_interval_zero_z (minAudits falseN trueN : ℕ) (ratio : ℝ) :
    restraint_alarm_interval minAudits falseN trueN ratio 0 ↔
      minAudits ≤ falseN + trueN ∧ ratio * (trueN : ℝ) < (falseN : ℝ) := by
  constructor
  · rintro ⟨h1, h2, _⟩
    exact ⟨h1, h2⟩
  · rintro ⟨h1, h2⟩
    refine ⟨h1, h2, ?_⟩
    have : 0 < ((falseN : ℝ) - ratio * trueN) := by linarith
    simpa using pow_pos this 2

/-- A higher confidence level never makes the alarm easier to raise: an alarm at `z2` stands at every
    smaller `z1 ≥ 0`. -/
theorem restraint_alarm_interval_antitone_z (minAudits falseN trueN : ℕ) (ratio z1 z2 : ℝ)
    (hr : 0 ≤ ratio) (hz : 0 ≤ z1) (hle : z1 ≤ z2)
    (h : restraint_alarm_interval minAudits falseN trueN ratio z2) :
    restraint_alarm_interval minAudits falseN trueN ratio z1 := by
  obtain ⟨h1, h2, h3⟩ := h
  refine ⟨h1, h2, ?_⟩
  have hn : (0:ℝ) ≤ ratio * ((falseN : ℝ) + trueN) := by positivity
  have hz2 : z1 ^ 2 ≤ z2 ^ 2 := by nlinarith
  nlinarith [mul_le_mul_of_nonneg_right hz2 hn]

/-- More false findings never lower the interval alarm (given a non-negative bar). -/
theorem restraint_alarm_interval_mono (minAudits f1 f2 trueN : ℕ) (ratio z : ℝ)
    (hr : 0 ≤ ratio) (hle : f1 ≤ f2)
    (h : restraint_alarm_interval minAudits f1 trueN ratio z) :
    restraint_alarm_interval minAudits f2 trueN ratio z := by
  obtain ⟨h1, h2, h3⟩ := h
  have hf : (f1 : ℝ) ≤ f2 := by exact_mod_cast hle
  refine ⟨by omega, by linarith, ?_⟩
  set d1 : ℝ := (f1 : ℝ) - ratio * trueN with hd1
  set k : ℝ := z ^ 2 * ratio with hk
  have hk0 : 0 ≤ k := by positivity
  have hd1pos : 0 < d1 := by linarith
  have hsum : d1 ≤ (f1 : ℝ) + trueN := by
    have : 0 ≤ ratio * (trueN : ℝ) := by positivity
    have : (0:ℝ) ≤ trueN := Nat.cast_nonneg _
    linarith
  -- d1^2 > k (f1 + T) >= k d1, so d1 > k
  have hdk : k < d1 := by
    by_contra hcon
    have hcon := not_lt.mp hcon
    nlinarith [mul_le_mul_of_nonneg_right hsum hk0]
  set δ : ℝ := (f2 : ℝ) - f1 with hδ
  have hδ0 : 0 ≤ δ := by linarith
  have e1 : ((f2 : ℝ) - ratio * trueN) = d1 + δ := by rw [hd1, hδ]; ring
  have e2 : z ^ 2 * ratio * ((f2 : ℝ) + trueN) = k * ((f1 : ℝ) + trueN) + k * δ := by rw [hk, hδ]; ring
  rw [e1, e2]
  nlinarith [mul_nonneg hδ0 hδ0, mul_nonneg hδ0 hd1pos.le, mul_le_mul_of_nonneg_left hdk.le hδ0]

/- ### Debts bind, with rehabilitation (8.133, 8.193; L117) -/

/-- What an act costs beyond its own upfront is paid from what its payer can spend (never below 0). -/
def may_spend (cost upfront spendable : ℝ) : Prop := cost - upfront ≤ max spendable 0

/-- An act whose own upfront pays its price is open to any debtor, however deep the debt. -/
theorem self_paying_act_always_open (cost upfront spendable : ℝ) (h : cost ≤ upfront) :
    may_spend cost upfront spendable := by
  unfold may_spend; exact le_trans (by linarith) (le_max_right _ _)

/-- Counterexample: holding 10 in one currency buys nothing when the balance over all is -5. -/
theorem a_positive_currency_does_not_pay_in_net_debt :
    (1 : ℝ) ≤ 10 ∧ ¬ may_spend 1 0 (-5) := by
  unfold may_spend; norm_num

/-- Scarcity and debt show as price and ability to pay: more to spend never closes an act. -/
theorem may_spend_mono (cost upfront a b : ℝ) (hab : a ≤ b) (h : may_spend cost upfront a) :
    may_spend cost upfront b := le_trans h (max_le_max hab le_rfl)

/-- What goes to the debt out of a month's net earnings. -/
noncomputable def debt_paid (owed earned share : ℝ) : ℝ := min (share * max earned 0) owed

/-- What a month's charge leaves uncovered by the debtor's own holding, which becomes debt. -/
noncomputable def debt_charged (owed kept earned share : ℝ) : ℝ := max (-(kept + earned - debt_paid owed earned share)) 0

noncomputable def debt_after (owed kept earned share : ℝ) : ℝ :=
  owed - debt_paid owed earned share + debt_charged owed kept earned share

noncomputable def kept_after (owed kept earned share : ℝ) : ℝ :=
  max (kept + earned - debt_paid owed earned share) 0

/-- Conservation of what is owed: paid plus still owed is what was owed plus what was charged. -/
theorem debt_conservation (owed kept earned share : ℝ) :
    debt_paid owed earned share + debt_after owed kept earned share
      = owed + debt_charged owed kept earned share := by
  unfold debt_after; ring

/-- Rehabilitation moves no balance: what is held less what is owed changes by what was earned. -/
theorem debt_month_balance (owed kept earned share : ℝ) :
    kept_after owed kept earned share - debt_after owed kept earned share = kept + earned - owed := by
  unfold kept_after debt_after debt_charged
  have h : ∀ x : ℝ, max x 0 - max (-x) 0 = x := by
    intro x
    rcases le_total 0 x with hx | hx
    · rw [max_eq_left hx, max_eq_right (by linarith)]; ring
    · rw [max_eq_right hx, max_eq_left (by linarith)]; ring
  have := h (kept + earned - debt_paid owed earned share)
  linarith

/-- A debt is never written off: a month with no earnings leaves at least what was owed. -/
theorem debt_never_written_off (owed kept earned share : ℝ) (ho : 0 ≤ owed) (hs : 0 ≤ share) (he : earned ≤ 0) :
    owed ≤ debt_after owed kept earned share := by
  have hp : debt_paid owed earned share = 0 := by
    unfold debt_paid; rw [max_eq_right he, mul_zero]; exact min_eq_left ho
  unfold debt_after debt_charged; rw [hp]
  have := le_max_right (-(kept + earned - 0)) 0
  linarith

/-- The debtor keeps at least `1 - share` of what it earns, so it still has a reason to work. -/
theorem debtor_keeps_its_share (owed kept earned share : ℝ) (hk : 0 ≤ kept) (he : 0 ≤ earned) :
    kept + (1 - share) * earned ≤ kept_after owed kept earned share := by
  have hp : debt_paid owed earned share ≤ share * earned := by
    unfold debt_paid; rw [max_eq_left he]; exact min_le_left _ _
  unfold kept_after
  exact le_trans (by linarith) (le_max_left _ _)

/-- Staying in debt never pays: a debtor keeps no more than one who owes nothing. -/
theorem owing_never_pays (owed kept earned share : ℝ) (ho : 0 ≤ owed) (hs : 0 ≤ share) (hk : 0 ≤ kept + earned) :
    kept_after owed kept earned share ≤ kept + earned := by
  have : 0 ≤ debt_paid owed earned share := le_min (mul_nonneg hs (le_max_right _ _)) ho
  unfold kept_after; exact max_le (by linarith) hk

/-- Counterexample: if all of it went to the debt, a deep debtor would gain nothing by working. -/
theorem full_garnishment_leaves_nothing (owed earned : ℝ) (he : 0 ≤ earned) (h : earned ≤ owed) :
    kept_after owed 0 earned 1 = 0 := by
  unfold kept_after debt_paid
  rw [max_eq_left he, one_mul, min_eq_left h]
  simp

/-- One account over many months, each `(earned, share)`: the debt and holding after them, and the sums paid
    and charged. -/
noncomputable def debt_run : ℝ × ℝ → List (ℝ × ℝ) → (ℝ × ℝ) × (ℝ × ℝ)
  | s, [] => (s, (0, 0))
  | (owed, kept), (earned, share) :: rest =>
    let r := debt_run (debt_after owed kept earned share, kept_after owed kept earned share) rest
    (r.1, (debt_paid owed earned share + r.2.1, debt_charged owed kept earned share + r.2.2))

/-- Over any history, every unit owed is paid or still owed (at death, the part still owed is what is
    recorded as unpaid): paid + owed = owed at the start + charged. -/
theorem debt_run_conservation (months : List (ℝ × ℝ)) : ∀ owed kept : ℝ,
    (debt_run (owed, kept) months).2.1 + (debt_run (owed, kept) months).1.1
      = owed + (debt_run (owed, kept) months).2.2 := by
  induction months with
  | nil => intro owed kept; simp [debt_run]
  | cons m rest ih =>
    intro owed kept
    obtain ⟨earned, share⟩ := m
    have h := ih (debt_after owed kept earned share) (kept_after owed kept earned share)
    have h1 := debt_conservation owed kept earned share
    simp only [debt_run]
    linarith

/-- The part of a permanent count still relevant for pricing, before rounding. -/
noncomputable def relevant_part (count relevant total : ℝ) : ℝ := count * min 1 (max 0 (relevant / total))

/-- Fading only fades: the relevant part never exceeds the record. -/
theorem relevant_part_le_count (count relevant total : ℝ) (h : 0 ≤ count) :
    relevant_part count relevant total ≤ count :=
  mul_le_of_le_one_right h (min_le_left _ _)

/-- A record with nothing faded is read whole. -/
theorem relevant_part_unfaded (count total : ℝ) (h : 0 < total) : relevant_part count total total = count := by
  unfold relevant_part; rw [div_self h.ne']; norm_num

/-- Voice of a panel expert (`L115` `LqCfdBfDm`, minority clusters get `VW↑`): a minority-cluster
    expert's vote weight is raised by `uplift` (never lowered), a majority expert's is unchanged. -/
noncomputable def panel_voice (vw uplift : ℝ) (minority : Bool) : ℝ :=
  if minority then vw * max 1 uplift else vw

theorem panel_voice_minority_ge (vw uplift : ℝ) (h : 0 ≤ vw) : vw ≤ panel_voice vw uplift true := by
  unfold panel_voice
  simp only [if_true]
  nlinarith [le_max_left 1 uplift]

theorem panel_voice_majority_unchanged (vw uplift : ℝ) : panel_voice vw uplift false = vw := by
  simp [panel_voice]

end Benefuture.Subgoals
