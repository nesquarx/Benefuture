/-
  BenefutureReference.Export
  C-callable entry points for the simulation (`sim/`, Julia `ccall`). Each export wraps one
  reference function; it adds no semantics. Lists cross the boundary as `FloatArray`s, built
  from the caller with `bf_fa_mk` and `bf_fa_push`. Array arguments are owned: each call consumes
  them, so a caller passes every array exactly once. An array returned to the caller is read with
  `bf_fa_size` and `bf_fa_get`, each consuming a reference the caller takes first, and released
  with `bf_fa_drop`.
-/

import BenefutureReference.Functions
import BenefutureReference.Goal
import BenefutureReference.Measurement
import BenefutureReference.Economy
import BenefutureReference.Domains
import BenefutureReference.Justice
import BenefutureReference.Adversarial
import BenefutureReference.Records
import BenefutureReference.Sources
import BenefutureReference.ParamSpace
import BenefutureReference.Population
import BenefutureReference.Subgroup
import BenefutureReference.Privilege
import BenefutureReference.Supply
import BenefutureReference.Learning
import BenefutureReference.Body
import BenefutureReference.Averted

namespace BenefutureReference.Export

open BenefutureReference

@[export bf_fa_mk] def faMk (capacity : USize) : FloatArray := FloatArray.emptyWithCapacity capacity.toNat
@[export bf_fa_push] def faPush (a : FloatArray) (x : Float) : FloatArray := a.push x
-- Exported functions take every argument owned (a borrow annotation is not honoured on export),
-- so reading consumes a reference: the caller takes one (`lean_inc_ref`) before each read.
@[export bf_fa_size] def faSize (a : FloatArray) : USize := a.size.toUSize
@[export bf_fa_get] def faGet (a : FloatArray) (i : USize) : Float := if h : i.toNat < a.size then a.uget i h else 0.0
/-- Releases an array returned to the caller: the argument is owned, so the call consumes it. -/
@[export bf_fa_drop] def faDrop (_ : FloatArray) : UInt8 := 0

private def nats (a : FloatArray) : Array Nat := a.data.map fun x => x.toUInt64.toNat

private def pairs (a b : FloatArray) : List (Float × Float) := a.data.toList.zip b.data.toList

@[export bf_phi] def phi (mags weights : FloatArray) (q kappa : Float) : Float :=
  phi_arr_ref mags.data weights.data q kappa

@[export bf_sy] def sy (posMags posWeights negMags negWeights : FloatArray)
    (lambda kappa qPlus qMinus : Float) : Float :=
  Sy_arr_ref posMags.data posWeights.data negMags.data negWeights.data lambda kappa qPlus qMinus

@[export bf_sy_hat] def syHat (s nu h : Float) : Float := Sy_hat_ref s nu h

@[export bf_sy_signed] def sySigned (xs gainWeights lossWeights : FloatArray)
    (lambda kappa qPlus qMinus : Float) : Float :=
  let items := (xs.data.toList.zip (gainWeights.data.toList.zip lossWeights.data.toList))
  Sy_signed_ref items lambda kappa qPlus qMinus

@[export bf_as] def assess (predicted counter measured t t0 thCx : Float) : Float :=
  As_ref predicted counter measured t t0 thCx

@[export bf_ha_wt] def haWt (severities weights : FloatArray) (lambda : Float) : Float :=
  HaWt_ref (pairs severities weights) lambda

@[export bf_v] def value (u h n alpha beta gamma haWt lambda qPlus qMinus : Float) : Float :=
  V_ref u h n alpha beta gamma haWt lambda qPlus qMinus

@[export bf_plan_value] def planValue (du dh weights : FloatArray) (th : Float) (passing : USize)
    (alpha beta gamma lambda kappa qHarm qPlus qMinus : Float) : Float :=
  plan_value_ref du.data dh.data th weights.data passing.toNat alpha beta gamma lambda kappa qHarm qPlus qMinus

@[export bf_certain_change] def certainChange (u h sizes : FloatArray) (size th : Float) (weights : FloatArray) (passing : USize)
    (alpha beta gamma lambda kappa qHarm qPlus qMinus : Float) : FloatArray :=
  .mk (certain_change_ref u.data h.data sizes.data size th weights.data passing.toNat alpha beta gamma lambda kappa qHarm qPlus qMinus)

@[export bf_tiered_value] def tieredValue (u h n : FloatArray) (alpha beta gamma haWt lambda qPlus qMinus : Float) : Float :=
  tiered_value_ref u.data.toList h.data.toList n.data.toList alpha beta gamma haWt lambda qPlus qMinus

@[export bf_tiered_value_sched] def tieredValueSched (u h n su sh sn : FloatArray)
    (alpha beta gamma haWt lambda qPlus qMinus : Float) : Float :=
  tiered_value_sched_ref u.data.toList h.data.toList n.data.toList su.data.toList sh.data.toList sn.data.toList
    alpha beta gamma haWt lambda qPlus qMinus

@[export bf_tier_schedule_at] def tierScheduleAt (which i : USize) : Float :=
  (if which == 0 then tierScheduleU_ref else if which == 1 then tierScheduleH_ref else tierScheduleN_ref).getD i.toNat 0.0

@[export bf_copies] def copies (diffs : FloatArray) (minN : USize) (below : Float) : UInt8 :=
  if copies_ref diffs.data minN.toNat below then 1 else 0

@[export bf_coerror_copy] def coerrorCopy (both either minEither medShare floorShare margin : Float) : UInt8 :=
  if coerror_copy_ref both either minEither medShare floorShare margin then 1 else 0

@[export bf_deliverable_value] def deliverableValue (supply regenRate unitValue : Float) : Float :=
  deliverable_value_ref supply regenRate unitValue

@[export bf_issuance_headroom] def issuanceHeadroom (claims deliverablePerStep horizon : Float) : Float :=
  issuance_headroom_ref claims deliverablePerStep horizon

@[export bf_prediction_on_track] def predictionOnTrack (measured predicted confidenceBand : Float) : UInt8 :=
  if prediction_on_track_ref measured predicted confidenceBand then 1 else 0

@[export bf_resolution_due] def resolutionDue (stepsSinceAdoption eta etaGrace : USize) : UInt8 :=
  if resolution_due_ref stepsSinceAdoption.toNat eta.toNat etaGrace.toNat then 1 else 0

@[export bf_sequential_significant] def sequentialSignificant (mean sd : Float) (n n0 : USize) (z : Float) : UInt8 :=
  if sequential_significant_ref mean sd n.toNat n0.toNat z then 1 else 0

@[export bf_meta_multiplier] def metaMultiplier (level amp peak width : Float) : Float :=
  meta_multiplier_ref level amp peak width

@[export bf_fork_split] def forkSplit (amount : Float) (shares : FloatArray) : FloatArray :=
  ⟨fork_split_ref amount shares.data⟩

@[export bf_harm_schedule_len] def harmScheduleLen (_ : Unit) : USize := harmSchedule_ref.length.toUSize
@[export bf_harm_schedule_at] def harmScheduleAt (i : USize) : Float := harmSchedule_ref.getD i.toNat 0.0

@[export bf_floor_quantile] def floorQuantile (xs : FloatArray) (q : Float) : Float :=
  floor_quantile_ref xs.data q

@[export bf_g_choose] def gChoose (values dScope dMinU dMinH dMaxU : FloatArray) : UInt64 :=
  (g_choose_ref values.data dScope.data dMinU.data dMinH.data dMaxU.data).toUInt64

@[export bf_mm_score] def mmScore (pred obs : FloatArray) : Float := mm_score_ref pred.data obs.data

@[export bf_mm_adopt] def mmAdopt (scores : FloatArray) : UInt64 := (mm_adopt_ref scores.data).toUInt64

@[export bf_escrow_upfront] def escrowUpfront (nominal pWin : Float) : Float := (Escrow_split_ref nominal pWin).1
@[export bf_escrow_hold] def escrowHold (nominal pWin : Float) : Float := (Escrow_split_ref nominal pWin).2

@[export bf_rep_decay] def repDecay (score dt rate : Float) : Float := Rep_decay_ref score dt rate

/-- `Rep_decay_ref` mapped over an array of cached scores. -/
@[export bf_rep_decay_vec] def repDecayVec (scores : FloatArray) (dt rate : Float) : FloatArray :=
  ⟨scores.data.map fun x => Rep_decay_ref x dt rate⟩

@[export bf_resource_cost] def resourceCost (quantities unitCosts : FloatArray)
    (compute network time computeCost networkCost timeCost : Float) : Float :=
  resource_cost_ref (pairs quantities unitCosts) compute network time computeCost networkCost timeCost

@[export bf_transaction_price] def transactionPrice (cost credit pWin : Float) : Float :=
  transaction_price_ref cost credit pWin

@[export bf_supply_delta] def supplyDelta (good cost harm : Float) : Float := supply_delta_ref good cost harm

@[export bf_competition_efficiency] def competitionEfficiency (dV cost dt : Float) : Float :=
  competition_efficiency_ref dV cost dt

@[export bf_settlement] def settle (measured upfrontPaid : Float) : Float := settlement_ref measured upfrontPaid

@[export bf_profile_valid] def profileValid (shares : FloatArray) : UInt8 :=
  if profile_valid_ref shares.data then 1 else 0

@[export bf_attribute] def attributeShare (share cc contribution : Float) : Float := attribute_ref share cc contribution

/-- `attribute_ref` mapped over an array of shares. -/
@[export bf_attribute_vec] def attributeVec (shares : FloatArray) (cc contribution : Float) : FloatArray :=
  ⟨shares.data.map fun s => attribute_ref s cc contribution⟩

@[export bf_decay_rate_for] def decayRateFor (signed lambdaPos lambdaNeg : Float) : Float :=
  decay_rate_for_ref signed lambdaPos lambdaNeg

@[export bf_classify_at] def classifyAt (dists : FloatArray) (threshold temperature : Float) (i : USize) : Float :=
  (classify_ref dists.data threshold temperature).getD i.toNat 0.0

@[export bf_accumulation_threshold] def accumulationThreshold (base factor relevance : Float) : Float :=
  accumulation_threshold_ref base factor relevance

@[export bf_overflow] def overflowExcess (balance threshold : Float) : Float := overflow_ref balance threshold

private def bools (a : FloatArray) : Array Bool := a.data.map (· > 0.5)

@[export bf_projection_membership] def projectionMembership (sig parent : FloatArray) : Float :=
  projection_membership_ref sig.data parent.data

@[export bf_classify_network] def classifyNetwork (parentMem leafDists mu : FloatArray)
    (parentThreshold muMin leafThreshold temperature : Float) : FloatArray :=
  ⟨classify_network_ref parentMem.data leafDists.data mu.data parentThreshold muMin leafThreshold temperature⟩

@[export bf_fallback_network] def fallbackNetwork (mu leafOk parentOk shares : FloatArray) : FloatArray :=
  ⟨fallback_network_ref mu.data (bools leafOk) (bools parentOk) shares.data⟩

@[export bf_aggregate_at_parent] def aggregateAtParent (muRow leafAmounts : FloatArray) : Float :=
  aggregate_at_parent_ref muRow.data leafAmounts.data

@[export bf_subsethood] def subsethood (mx my ce : FloatArray) : Float := subsethood_ref mx.data my.data ce.data

@[export bf_membership_rolling] def membershipRolling (mu mLeaf mParent rate : Float) : Float :=
  membership_rolling_ref mu mLeaf mParent rate

@[export bf_accuracy] def accuracy (score : Float) : Float := accuracy_ref score

@[export bf_credence] def credence (predicted uncertainty cap : Float) : Float := credence_ref predicted uncertainty cap
@[export bf_record_credence] def recordCredence (predicted : Float) (errors : FloatArray) (cap : Float) : Float :=
  record_credence_ref predicted errors.data cap
@[export bf_choice_skill] def choiceSkill (credences modelCredences outcomes : FloatArray) : Float :=
  choice_skill_ref credences.data modelCredences.data outcomes.data
@[export bf_credence_accuracy] def credenceAccuracy (credences outcomes : FloatArray) : Float :=
  credence_accuracy_ref credences.data outcomes.data

@[export bf_currency_eligible] def currencyEligible (acc records minRecords : Float) (novel : UInt8)
    (threshold novelThreshold novelFloor : Float) : UInt8 :=
  if currency_eligible_ref acc records minRecords (novel == 1) threshold novelThreshold novelFloor then 1 else 0

@[export bf_relative_bar] def relativeBar (established coarse alternative : Float) : Float :=
  relative_bar_ref established coarse alternative

@[export bf_decayed_murphy] def decayedMurphy (credences outcomes ages : FloatArray) (h : Float) (bins : USize) : FloatArray :=
  ⟨decayed_murphy_ref credences.data outcomes.data ages.data h bins.toNat⟩

@[export bf_murphy_eligible] def murphyEligible (reliability resolution uncertainty records minRecords : Float) (novel : UInt8)
    (threshold novelThreshold novelFloor resMargin : Float) : UInt8 :=
  if murphy_eligible_ref reliability resolution uncertainty records minRecords (novel == 1) threshold novelThreshold novelFloor resMargin then 1 else 0

@[export bf_resolution_test] def resolutionTest (credences outcomes ages : FloatArray) (h : Float) (bins : USize) (z : Float) : FloatArray :=
  ⟨resolution_test_ref credences.data outcomes.data ages.data h bins.toNat z⟩

@[export bf_murphy_gate] def murphyGate (reliability resolution needed uncertainty margin records minRecords : Float) (novel : UInt8)
    (threshold novelThreshold novelFloor : Float) : UInt8 :=
  murphy_gate_ref reliability resolution needed uncertainty margin records minRecords (novel == 1) threshold novelThreshold novelFloor

/-- Per-domain converge gate (8.176): flags travel as 0/1 floats. -/
@[export bf_domain_open] def domainOpen (active converged : FloatArray) : FloatArray :=
  ⟨(domain_open_ref (active.data.map (· != 0.0)) (converged.data.map (· != 0.0))).map fun b => if b then 1.0 else 0.0⟩

@[export bf_economy_open] def economyOpen (opened : FloatArray) : UInt8 :=
  if economy_open_ref (opened.data.map (· != 0.0)) then 1 else 0

@[export bf_economy_open_all] def economyOpenAll (active converged : FloatArray) : UInt8 :=
  if economy_open_all_ref (active.data.map (· != 0.0)) (converged.data.map (· != 0.0)) then 1 else 0

@[export bf_cc_share] def ccShare (part sideTotal : Float) : Float := cc_share_ref part sideTotal

@[export bf_cause_settlement] def causeSettlement (cc total upfrontPaid : Float) : Float :=
  cause_settlement_ref cc total upfrontPaid

@[export bf_carry_fee] def carryFee (makerPos accoladeRate contractShare : Float) (contracted : UInt8) : Float :=
  carry_fee_ref makerPos accoladeRate contractShare (contracted != 0)

@[export bf_shapley] def shapleyShares (n : USize) (v : FloatArray) : FloatArray := ⟨shapley_ref n.toNat v.data⟩

@[export bf_cc_assessed] def ccAssessed (confidence threshold : Float) : UInt8 :=
  if cc_assessed_ref confidence threshold then 1 else 0

@[export bf_traversal_shares] def traversalShares (netC degree : FloatArray) (decay : Float) : FloatArray :=
  ⟨traversal_shares_ref netC.data degree.data decay⟩

@[export bf_is_crime] def isCrime (informed volition breached : UInt8) : UInt8 :=
  if is_crime_ref (informed == 1) (volition == 1) (breached == 1) then 1 else 0

@[export bf_advap_reward] def advapReward (gain harm share floor : Float) : Float :=
  advap_reward_ref gain harm share floor

@[export bf_advap_liability] def advapLiability (reward auditCost : Float) : Float :=
  advap_liability_ref reward auditCost

@[export bf_report_penalty] def reportPenalty (unfounded threshold auditCost : Float) : Float :=
  report_penalty_ref unfounded threshold auditCost

@[export bf_ratchet_credence] def ratchetCredence (credence negShare : Float) : Float :=
  ratchet_credence_ref credence negShare

@[export bf_fr_permissible] def frPermissible (irreparable irreversible longterm passing timeLoss confidence : Float) : UInt8 :=
  if fr_permissible_ref irreparable irreversible longterm passing timeLoss confidence then 1 else 0

@[export bf_fr_gate] def frGate (value hurt irreparable irreversible longterm passing timeLoss confidence : Float) : UInt8 :=
  if fr_gate_ref value hurt irreparable irreversible longterm passing timeLoss confidence then 1 else 0

@[export bf_vote_reputation] def voteReputation (right : UInt8) (value scale voters held total : Float) : Float :=
  vote_reputation_ref (right != 0) value scale voters held total

@[export bf_audited_out] def auditedOut (rights records minRecords threshold : Float) : UInt8 :=
  if audited_out_ref rights records minRecords threshold then 1 else 0

@[export bf_source_weight] def sourceWeight (rights wrongs : Float) : Float := source_weight_ref rights wrongs

@[export bf_heard] def heard (source own : Float) (novel : UInt8) : Float := heard_ref source own (novel != 0)

@[export bf_heard_weights] def heardWeights (sources : FloatArray) (own pNovel : Float) : FloatArray :=
  ⟨heard_weights_ref sources.data own pNovel⟩

@[export bf_neg_share] def negShare (gains losses : Float) : Float := neg_share_ref gains losses

@[export bf_credence_score] def credenceScore (credence outcome : Float) : Float := credence_score_ref credence outcome

@[export bf_param_count] def paramCount (_ : Unit) : USize := paramFields.length.toUSize
@[export bf_bootstrap_params] def bootstrapParams (_ : Unit) : FloatArray := ⟨bootstrap_params_ref⟩
@[export bf_admissible] def admissible (v : FloatArray) : UInt8 := if admissible_ref v.data then 1 else 0
@[export bf_perturb_step] def perturbStep (cur cand fields : FloatArray) (δ : Float) : FloatArray :=
  ⟨perturb_step_ref cur.data cand.data (fields.data.map fun x => x.toUInt64.toNat) δ⟩

@[export bf_select_candidate] def selectCandidate (means ses : FloatArray) (z : Float) : USize :=
  (select_candidate_ref means.data ses.data z).toUSize

@[export bf_escape_accept] def escapeAccept (means ses : FloatArray) (gains harms irreparable z : Float) : UInt8 :=
  if escape_accept_ref means.data ses.data gains harms irreparable.toUInt64.toNat z then 1 else 0

@[export bf_gauge_radius] def gaugeRadius (δ : Float) (harmed : UInt8) (factor : Float) : Float :=
  gauge_radius_ref δ (harmed != 0) factor

@[export bf_voting_weight] def votingWeight (base expertiseWeight : Float) (shares reps : FloatArray)
    (impactWeight impact thOptional : Float) : Float :=
  (Voting_weight_ref base expertiseWeight (pairs shares reps) impactWeight impact thOptional).1

@[export bf_vote_optional] def voteOptional (base expertiseWeight : Float) (shares reps : FloatArray)
    (impactWeight impact thOptional : Float) : UInt8 :=
  if (Voting_weight_ref base expertiseWeight (pairs shares reps) impactWeight impact thOptional).2 then 1 else 0

@[export bf_voting_weight_sy] def votingWeightSy (base expertiseWeight : Float) (shares reps : FloatArray)
    (impactWeight impact voluntary discount thOptional kappa qPlus : Float) : Float :=
  (Voting_weight_sy_ref base expertiseWeight (pairs shares reps) impactWeight impact voluntary discount thOptional kappa qPlus).1

@[export bf_vote_optional_sy] def voteOptionalSy (base expertiseWeight : Float) (shares reps : FloatArray)
    (impactWeight impact voluntary discount thOptional kappa qPlus : Float) : UInt8 :=
  if (Voting_weight_sy_ref base expertiseWeight (pairs shares reps) impactWeight impact voluntary discount thOptional kappa qPlus).2 then 1 else 0

@[export bf_counted_impact] def countedImpact (impact voluntary discount : Float) : Float :=
  Counted_impact_ref impact voluntary discount

@[export bf_accumulate_capped] def accumulateCapped (cap cur : Float) (ws : FloatArray) : Float :=
  accumulate_capped_ref cap cur ws.data.toList

@[export bf_relative_reputation] def relativeReputation (reps : FloatArray) : FloatArray := ⟨relative_reputation_ref reps.data⟩

@[export bf_extraction_multiplier] def extractionMultiplier (workers workers0 under under0 eWork eUnder ceiling : Float) : Float :=
  extraction_multiplier_ref workers workers0 under under0 eWork eUnder ceiling

@[export bf_extraction_step] def extractionStep (rate target speed : Float) : Float :=
  extraction_step_ref rate target speed

@[export bf_draw_units] def drawUnits (uPos hAbs heads : Float) : Float :=
  draw_units_ref uPos hAbs heads

@[export bf_birth_admit] def birthAdmit (flow stock care dependants buffer : Float) : UInt8 :=
  if birth_admit_ref flow stock care dependants buffer then 1 else 0

@[export bf_scarcity_cost] def scarcityCost (base available capacity floorShare : Float) : Float :=
  scarcity_cost_ref base available capacity floorShare

-- M7 births and deaths
@[export bf_foreclosed] def foreclosed (u h growthU growthH window : Float) : Float :=
  foreclosed_ref u h growthU growthH window

@[export bf_life_value] def lifeValue (foreclosed tierWeight scale : Float) (saved : UInt8) : Float :=
  life_value_ref foreclosed tierWeight scale (saved != 0)

@[export bf_optimistic_average] def optimisticAverage (preds : FloatArray) (q : Float) : Float :=
  optimistic_average_ref preds.data q

@[export bf_birth_level] def birthLevel (preds : FloatArray) (q confidence threshold initial : Float) : Float :=
  birth_level_ref preds.data q confidence threshold initial

@[export bf_shortfall] def shortfall (levels : FloatArray) (baseline : Float) : Float :=
  shortfall_ref levels.data baseline

@[export bf_birth_escrow] def birthEscrow (initial predicted : Float) (window : USize) (baseline : Float) : Float :=
  birth_escrow_ref initial predicted window.toNat baseline

@[export bf_baseline_required] def baselineRequired (cost targetU targetH projU projH : Float) (remaining : USize) : Float :=
  baseline_required_ref cost targetU targetH projU projH remaining.toNat

@[export bf_newborn_baseline] def newbornBaseline (cost targetU targetH : Float) (window : USize) : Float :=
  newborn_baseline_ref cost targetU targetH window.toNat

@[export bf_baseline_refine] def baselineRefine (current required rate cap : Float) : Float :=
  baseline_refine_ref current required rate cap

@[export bf_birth_accrued_escrow] def birthAccruedEscrow (initial predicted : Float) (window elapsed : USize) (baseline : Float) : Float :=
  birth_accrued_escrow_ref initial predicted window.toNat elapsed.toNat baseline

@[export bf_pending_escrow_loss] def pendingEscrowLoss (measuredSoFar accruedEscrow : Float) : Float :=
  pending_escrow_loss_ref measuredSoFar accruedEscrow

@[export bf_birth_split] def birthSplit (residual deficit slope excess : Float) (slopeKnown excessClear : UInt8) : FloatArray :=
  ⟨birth_split_ref residual deficit slope excess (slopeKnown != 0) (excessClear != 0)⟩

@[export bf_personhood] def personhoodExport (capacities : FloatArray) : Float :=
  personhood_ref capacities.data

@[export bf_base_vote] def baseVoteExport (baseVote personhood : Float) (sophont : UInt8) (forkShare : Float) : Float :=
  base_vote_ref baseVote personhood (sophont != 0) forkShare

-- Shapley sampling
@[export bf_shapley_sampled] def shapleySampled (n m : USize) (perms vals : FloatArray) : FloatArray :=
  ⟨shapley_sampled_ref n.toNat m.toNat perms.data vals.data⟩

@[export bf_shapley_sample_count] def shapleySampleCount (n : USize) (eps delta : Float) : USize :=
  (shapley_sample_count_ref n.toNat eps delta).toUSize

-- M3c decision market and attacks
@[export bf_explore_pick] def explorePick (u share : Float) (n : USize) : USize :=
  (explore_pick_ref u share n.toNat).toUSize

@[export bf_binding_admits] def bindingAdmits (confidences : FloatArray) (threshold : Float) (quorum : USize) : UInt8 :=
  if binding_admits_ref confidences.data threshold quorum.toNat then 1 else 0

-- M5 source tags
@[export bf_count_once] def countOnce (ids ws : FloatArray) : FloatArray := ⟨count_once_ref ids.data ws.data⟩

@[export bf_tagged_reading] def taggedReading (self own ownSide : Float) (ids sides ws : FloatArray) : Float :=
  tagged_reading_ref self own ownSide ids.data sides.data ws.data

@[export bf_tags_falsified] def tagsFalsified (claimed logged : FloatArray) : USize :=
  (tags_falsified_ref claimed.data logged.data).toUSize

@[export bf_undisclosed_echo] def undisclosedEcho (agree n aSelf aSrc margin z : Float) : UInt8 :=
  if undisclosed_echo_ref agree n aSelf aSrc margin z then 1 else 0

-- B2 identity binding weighted by attestation record
@[export bf_binding_admits_weighted] def bindingAdmitsWeighted (confidences weights : FloatArray) (threshold quorumWeight : Float) : UInt8 :=
  if binding_admits_weighted_ref confidences.data weights.data threshold quorumWeight then 1 else 0

@[export bf_identity_confidence] def identityConfidence (start : Float) (clusters weights : FloatArray) (rate disc participation partCap half : Float) : Float :=
  identity_confidence_ref start clusters.data weights.data rate disc participation partCap half

@[export bf_class_balanced_skill] def classBalancedSkill (credences outcomes : FloatArray) : Float :=
  class_balanced_skill_ref credences.data outcomes.data

-- EHR (L118): the expected response to an external harm h
@[export bf_ehr_expected_response] def ehrExpectedResponse (alpha delta margin h rePos reNeg : Float) : Float :=
  ehr_expected_response_ref alpha delta margin h rePos reNeg

@[export bf_ehr_reparable_response] def ehrReparableResponse (alpha delta margin h rePos reNeg reparable : Float) : Float :=
  ehr_reparable_response_ref alpha delta margin h rePos reNeg reparable

-- 8.76 the reporter's schedule
@[export bf_self_report_payout] def selfReportPayout (n e bonus : Float) : Float := self_report_payout_ref n e bonus
@[export bf_caught_charge] def caughtCharge (clawback bonus auditCost : Float) : Float := caught_charge_ref clawback bonus auditCost
@[export bf_caught_reward] def caughtReward (clawback n bonus : Float) : Float := caught_reward_ref clawback n bonus

@[export bf_false_report_charge] def falseReportCharge (harm reward auditCost : Float) : Float := false_report_charge_ref harm reward auditCost

-- 8.84 the ratchet on status bars
@[export bf_ratchet_bar] def ratchetBar (accuracies : FloatArray) (bar : Float) (k : USize) (margin : Float) : Float :=
  ratchet_bar_ref accuracies.data bar k.toNat margin

-- 8.85 time-decayed accuracy
@[export bf_decay_halflife] def decayHalflife (rate refRate refHalflife mute : Float) : Float :=
  decay_halflife_ref rate refRate refHalflife mute
@[export bf_decayed_accuracy] def decayedAccuracy (credences outcomes ages : FloatArray) (h : Float) : Float :=
  decayed_accuracy_ref credences.data outcomes.data ages.data h
@[export bf_decayed_mean_se] def decayedMeanSe (xs ages : FloatArray) (h : Float) : FloatArray :=
  ⟨decayed_mean_se_ref xs.data ages.data h⟩

@[export bf_decayed_record_credence] def decayedRecordCredence (predicted : Float) (errors ages : FloatArray) (h cap : Float) : Float :=
  decayed_record_credence_ref predicted errors.data ages.data h cap

@[export bf_decayed_rms] def decayedRms (errors ages : FloatArray) (halflife : Float) : Float :=
  decayed_rms_ref errors.data ages.data halflife

@[export bf_accession_admissible] def accessionAdmissible (dScope dMinU dMinH dMaxU : Float) (existingDeltaU existingDeltaH : FloatArray) : UInt8 :=
  if accession_admissible_ref dScope dMinU dMinH dMaxU existingDeltaU.data existingDeltaH.data then 1 else 0

@[export bf_ha_wt_params] def haWtParams (severities weights : FloatArray) (lambda kappa qHarm : Float) : Float :=
  HaWt_params_arr_ref severities.data weights.data lambda kappa qHarm

@[export bf_fr_permissible_params] def frPermissibleParams (irreparable irreversible longterm passing timeLoss confidence thConf thHigh sIrr sIrv sLt sPass sTime : Float) : UInt8 :=
  if fr_permissible_params_ref irreparable irreversible longterm passing timeLoss confidence thConf thHigh sIrr sIrv sLt sPass sTime then 1 else 0

@[export bf_pinball_loss] def pinballLoss (q predicted outcome : Float) : Float :=
  pinball_loss_ref q predicted outcome

@[export bf_quantile_score] def quantileScore (quantiles predictions outcomes : FloatArray) (scale : Float) : Float :=
  quantile_score_ref quantiles.data predictions.data outcomes.data scale

@[export bf_persistence] def persistence (significance : FloatArray) (z : Float) : UInt32 :=
  (persistence_ref significance.data z).toUInt32

@[export bf_escalated_credence] def escalatedCredence (credence negShare persistence growth cap : Float) : Float :=
  escalated_credence_ref credence negShare persistence.toUInt64.toNat growth cap

-- 8.87 decision replay: scenario pricing from as-of records
@[export bf_event_rate] def eventRate (k n : Float) : Float := event_rate_ref k n
@[export bf_pooled_probability] def pooledProbability (probs weights : FloatArray) : Float :=
  pooled_probability_ref probs.data weights.data
@[export bf_lt_offset_admissible] def ltOffsetAdmissible (du dh base_h : Float) (nha : UInt8) (retention compounding offset_scale soft_bar : Float) : UInt8 :=
  if lt_offset_admissible_ref du dh base_h (nha != 0) retention compounding offset_scale soft_bar then 1 else 0

@[export bf_irreparable_equivalent] def irreparableEquivalent (deaths du pop base_u base_h compounding persistence : Float) : Float :=
  irreparable_equivalent_ref deaths du pop base_u base_h compounding persistence

@[export bf_irreparable_blocked] def irreparableBlocked (harm least tol : Float) (nha : UInt8) : UInt8 :=
  if irreparable_blocked_ref harm least tol (nha != 0) then 1 else 0

@[export bf_cfd_ballot_weight] def cfdBallotWeight (vw calibration logodds cap : Float) : Float :=
  cfd_ballot_weight_ref vw calibration logodds cap

@[export bf_env_health_blocked] def envHealthBlocked (harm least tol : Float) (nha : UInt8) : UInt8 :=
  if env_health_blocked_ref harm least tol (nha != 0) then 1 else 0

@[export bf_acyclic] def acyclicE (adj : FloatArray) (n : USize) : UInt8 := if acyclic_ref adj.data n.toNat then 1 else 0

@[export bf_pooled_reading] def pooledReading (values credences overlap : FloatArray) : FloatArray :=
  ⟨pooled_reading_ref values.data credences.data overlap.data⟩

@[export bf_chains_diverge] def chainsDiverge (values ses : FloatArray) (z : Float) : UInt8 :=
  if chains_diverge_ref values.data ses.data z then 1 else 0

@[export bf_relative_accuracy] def relativeAccuracy (credences outcomes : FloatArray) : Float :=
  relative_accuracy_ref credences.data outcomes.data

@[export bf_pragmatic_understanding] def pragmaticUnderstanding (mapFit : Float) (wt ce acc cy : FloatArray) (th : Float) : Float :=
  pragmatic_understanding_ref mapFit wt.data ce.data acc.data cy.data th

@[export bf_expected_effect] def expectedEffect (probs effects : FloatArray) : Float :=
  expected_effect_ref probs.data effects.data

-- 8.91 ruling: escrow exponential in discovered repeats
@[export bf_repeat_escrow_credence] def repeatEscrowCredence (credence negShare : Float) (repeats : USize) (growth floorC : Float) : Float :=
  repeat_escrow_credence_ref credence negShare repeats.toNat growth floorC

-- 8.133 ruling: artificial-scarcity supply withholding charge and AdvAp/cartel reward
@[export bf_withhold_charge] def withholdCharge (marketPremium reward auditCost : Float) : Float :=
  withhold_charge_ref marketPremium reward auditCost

@[export bf_withhold_reward] def withholdReward (ownLiability remainingPremium advShare advFloor : Float)
    (hasCoconspirators selfReport : UInt8) : Float :=
  withhold_reward_ref ownLiability remainingPremium advShare advFloor (hasCoconspirators != 0) (selfReport != 0)

-- 8.139 / 8.146 / L162: effective independent judges and trust cascade
@[export bf_effective_independent_judges] def effectiveIndependentJudges
    (both either priorSim : FloatArray) (n : USize) (minEither baseline : Float) : Float :=
  effective_independent_judges_ref both.data either.data priorSim.data n.toNat minEither baseline

@[export bf_trust_cascade] def trustCascade (sharedFloor unmitigated effClusters : Float) : Float :=
  trust_cascade_ref sharedFloor unmitigated effClusters

-- 8.157 (ii) / L96: accident contributor penalty capped at capacity; administration carries rest
@[export bf_accident_contributor] def accidentContributor (harm cap : Float) : Float :=
  accident_contributor_ref harm cap

@[export bf_accident_admin] def accidentAdmin (harm cap : Float) : Float :=
  accident_admin_ref harm cap

-- 8.157 (i) / L117: sanction escrow escalation & rehabilitative restraint by repeated negative/crime pattern
@[export bf_sanction_escrow_credence] def sanctionEscrowCredence
    (cred negShare deceptions domNegEvents patternMin growth floorC : Float) : Float :=
  sanction_escrow_credence_ref cred negShare deceptions.toUInt64.toNat
    domNegEvents.toUInt64.toNat patternMin.toUInt64.toNat growth floorC

@[export bf_rehabilitate_restraint] def rehabilitateRestraint
    (baseShare crimeEvents patternMin stepDecay minShare : Float) : Float :=
  rehabilitate_restraint_ref baseShare crimeEvents.toUInt64.toNat
    patternMin.toUInt64.toNat stepDecay minShare

-- 8.169 / L120, L121: audit probability of forcible restraint; liability of the enforcing entity
@[export bf_restraint_audit_prob] def restraintAuditProb (sev dur durScale bar floorP : Float) : Float :=
  restraint_audit_prob_ref sev dur durScale bar floorP

@[export bf_false_restraint_liability] def falseRestraintLiability (upheld : UInt8) (kappa cost : Float) : Float :=
  false_restraint_liability_ref (upheld != 0) kappa cost

@[export bf_credence_restraint_liability] def credenceRestraintLiability (conf kappa cost : Float) : Float :=
  credence_restraint_liability_ref conf kappa cost

-- 8.170 / L115, L117: restraint-balance alarm over audited findings; minority uplift of panel voices
@[export bf_restraint_balance_flawed] def restraintBalanceFlawed (minAudits falseN trueN ratio : Float) : UInt8 :=
  if restraint_balance_flawed_ref minAudits.toUInt64.toNat falseN.toUInt64.toNat trueN.toUInt64.toNat ratio then 1 else 0
@[export bf_restraint_alarm_interval] def restraintAlarmInterval (minAudits falseN trueN ratio z : Float) : UInt8 :=
  if restraint_alarm_interval_ref minAudits.toUInt64.toNat falseN.toUInt64.toNat trueN.toUInt64.toNat ratio z then 1 else 0

@[export bf_panel_voice] def panelVoice (vw uplift : Float) (minority : UInt8) : Float :=
  panel_voice_ref vw uplift (minority != 0)

-- 8.133 & 8.155 / L83: RA estimating domain value per (cost + audit), commons reserve, contraction factor
@[export bf_ra_value_per_cost] def raValuePerCost (measuredGain resourceCost auditCost fallback : Float) : Float :=
  ra_value_per_cost_ref measuredGain resourceCost auditCost fallback

@[export bf_ra_commons_reserve] def raCommonsReserve (expectedNeed fallbackRate horizon : Float) : Float :=
  ra_commons_reserve_ref expectedNeed fallbackRate horizon

@[export bf_ra_contraction_factor] def raContractionFactor (claims deliverableCap rate minScale : Float) : Float :=
  ra_contraction_factor_ref claims deliverableCap rate minScale

-- 8.152 / 8.159 / L96: four-factor responsibility reading (Informed, Counterfactual, Severity, Duty)
@[export bf_responsibility_factor] def responsibilityFactor
    (isAct isInformed hasDuty : UInt8) (counterfactualRatio severityScale accidentFactor : Float) : Float :=
  responsibility_factor_ref (isAct != 0) (isInformed != 0) (hasDuty != 0)
    counterfactualRatio severityScale accidentFactor

-- 8.150 / 8.53-f/g: scoped thresholds & subsidiarity by impact
@[export bf_deciding_scope] def decidingScope
    (shares withinHarm : FloatArray) (shareMin : Float) : UInt64 :=
  (deciding_scope_ref shares.data withinHarm.data shareMin).toUInt64

-- 8.174 / 8.42.3: divergence weight of novelty-bonused parallel trials
@[export bf_divergence_weight] def divergenceWeight (u s c : Float) : Float :=
  divergence_weight_ref u s c

-- M8 (`7.12`, `7.14`, `B25`): extended-self feedback, multi-hop influence liability, end-of-horizon score
@[export bf_extended_self_feedback] def extendedSelfFeedback
    (couplings deltas : FloatArray) : Float :=
  extended_self_feedback_ref couplings.data deltas.data

@[export bf_propagated_liability] def propagatedLiability
    (directHarm : Float) (controls : FloatArray) : Float :=
  propagated_liability_ref directHarm controls.data

@[export bf_end_of_horizon_score] def endOfHorizonScore
    (ownRemaining : Float) (alive : UInt8) (couplings deltas : FloatArray)
    (causalShare delayedOutcome ideologicalShare ideologicalGain : Float) : Float :=
  end_of_horizon_score_ref ownRemaining (alive != 0) couplings.data deltas.data
    causalShare delayedOutcome ideologicalShare ideologicalGain

@[export bf_end_of_horizon_predicted_score] def endOfHorizonPredictedScore
    (immediateOwn futureOwn : Float) (aliveAtOutcome : UInt8) (couplings deltas : FloatArray)
    (causalShare delayedOutcome ideologicalShare ideologicalGain : Float) : Float :=
  end_of_horizon_predicted_score_ref immediateOwn futureOwn (aliveAtOutcome != 0)
    couplings.data deltas.data causalShare delayedOutcome ideologicalShare ideologicalGain

@[export bf_ihz_access_risk] def ihzAccessRisk
    (clearance reqEd potentialHarm : Float) : Float :=
  ihz_access_risk_ref clearance reqEd potentialHarm

@[export bf_art_success_score] def artSuccessScore
    (intent reception : FloatArray) : Float :=
  art_success_score_ref intent.data reception.data

@[export bf_art_surplus_value] def artSurplusValue
    (truthDeltaU novelty : Float) : Float :=
  art_surplus_value_ref truthDeltaU novelty

@[export bf_chain_truth_level] def chainTruthLevel
    (baseLevel : Float) (hops : FloatArray) : Float :=
  chain_truth_level_ref baseLevel hops.data

@[export bf_ih_truth_level] def ihTruthLevel
    (outputs weights : FloatArray) (memScore : Float) (provable : UInt8) (capUnprovable : Float) : Float :=
  ih_truth_level_ref outputs.data weights.data memScore (provable != 0) capUnprovable

-- Parsimony cleanup (`sim/README.md` L1322-1324): ContentionMap & AdvAp governance recount
@[export bf_contention_map] def contentionMap
    (reputations : FloatArray) (selfIdx : USize) : FloatArray :=
  ⟨contention_map_ref reputations.data selfIdx.toNat⟩

@[export bf_advap_recount_correct] def advapRecountCorrect
    (held votes active : FloatArray) (truth : Float) : UInt8 :=
  if advap_recount_correct_ref held.data votes.data active.data truth then 1 else 0

-- Ruled Spikes D1–D3 (tail_floor, eb_credence, goal_G_lexical_fr)
@[export bf_tail_floor] def tailFloor (xs : FloatArray) (q ref : Float) : Float :=
  tail_floor_ref xs.data q ref

@[export bf_eb_credence] def ebCredence
    (predicted errVar priorMean priorVar cap : Float) : Float :=
  eb_credence_ref predicted errVar priorMean priorVar cap

@[export bf_g_choose_lexical_fr] def gChooseLexicalFr
    (values dScope dMinU dMinH dMaxU frOk : FloatArray) : FloatArray :=
  let (idx, deg) := g_choose_lexical_fr_ref values.data dScope.data dMinU.data dMinH.data dMaxU.data (bools frOk)
  ⟨#[idx.toFloat, if deg then 1.0 else 0.0]⟩

@[export bf_det_exp] def detExpExport (x : Float) : Float := det_exp x
@[export bf_det_log] def detLogExport (x : Float) : Float := det_log x
@[export bf_det_log1p] def detLog1pExport (x : Float) : Float := det_log1p x
@[export bf_det_pow] def detPowExport (x y : Float) : Float := det_pow x y


-- W8 (step 8, 8.186 (1)(5), 8.187): speculated harm-coupling graph `[CONJ]` and the death rule
@[export bf_harm_coupling_update] def harmCouplingUpdate
    (c observedHarm rate decay : Float) : Float :=
  harm_coupling_update_ref c observedHarm rate decay

@[export bf_posthumous_commons_share] def posthumousCommonsShare
    (share : Float) (alive : UInt8) : Float :=
  posthumous_commons_share_ref share (alive != 0)

-- W12 (step 12, 8.186 (3), 8.190) privacy tiers and W6n (8.186 (4), 8.191) newborn base vote
@[export bf_newborn_base_vote] def newbornBaseVote (baseVote minP : Float) (age maturity : USize) (forkShare : Float) : Float :=
  newborn_base_vote_ref baseVote minP age.toNat maturity.toNat forkShare

@[export bf_record_standing] def recordStanding (gain loss : Float) : Float :=
  record_standing_ref gain loss

@[export bf_access_tier] def accessTier (standing : Float) (thresholds : FloatArray) : UInt64 :=
  (access_tier_ref standing thresholds.data).toUInt64

@[export bf_tier_view_sigma] def tierViewSigma (sigmas : FloatArray) (tier : USize) : Float :=
  tier_view_sigma_ref sigmas.data tier.toNat

-- Heterogeneous effects and the harm clause (author clarification 2026-11-26, 8.205). Traits travel row-major (records x traits) as 0/1 floats.
@[export bf_subgroup_find] def subgroupFind (effects traits active : FloatArray) (m : USize) (z minGroup looks : Float) : FloatArray :=
  ⟨subgroup_find_ref effects.data traits.data m.toNat active.data z minGroup looks⟩

@[export bf_subgroup_peel] def subgroupPeel (effects traits : FloatArray) (m : USize) (z minGroup : Float) (maxGroups : USize) : FloatArray :=
  ⟨subgroup_peel_ref effects.data traits.data m.toNat z minGroup maxGroups.toNat⟩

@[export bf_privilege] def privilege (events circ cluster : FloatArray) (m groups : USize) (z tries minBeings : Float) : FloatArray :=
  ⟨privilege_ref events.data circ.data cluster.data m.toNat groups.toNat z tries minBeings⟩
@[export bf_surprise] def surprise (events circ cluster : FloatArray) (m groups : USize) : FloatArray :=
  ⟨surprise_ref events.data circ.data cluster.data m.toNat groups.toNat⟩
@[export bf_group_verdict] def groupVerdict (effects labels : FloatArray) (groups : USize) (hb z minN : Float) : FloatArray :=
  ⟨group_verdict_ref effects.data labels.data groups.toNat hb z minN⟩

@[export bf_unresolved_harm] def unresolvedHarm (beingCodes beingGroup : FloatArray) (groups : USize) (z : Float) : FloatArray :=
  ⟨unresolved_harm_ref beingCodes.data beingGroup.data groups.toNat z⟩

@[export bf_clearance] def clearance (verdicts unres : FloatArray) (groups : USize) : FloatArray :=
  ⟨clearance_ref verdicts.data unres.data groups.toNat⟩

/- Supply (L83, L144; 8.234). `v` is `#[α, β, γ, λ, κ, qHarm, q₊, q₋]`, `w` the world's figures in the order named. -/
@[export bf_basics_share] def basicsShare (available need : Float) : Float := basics_share_ref available need

@[export bf_false_supply] def falseSupply (reported measured sigma z : Float) : Float := false_supply_ref reported measured sigma z

@[export bf_supply_correction] def supplyCorrection (reported ratio : Float) : Float := supply_correction_ref reported ratio

@[export bf_wrongly_drawn] def wronglyDrawn (help correction : Float) : Float := wrongly_drawn_ref help correction

@[export bf_unmet_harm] def unmetHarm (share quad lin : Float) : Float := unmet_harm_ref share quad lin

/-- `w = #[basics, valueUse, quad, lin]`. -/
@[export bf_month_harm] def monthHarm (c : Float) (w weights : FloatArray) (passing : USize) (v : FloatArray) : Float :=
  month_harm_ref c (w.get! 0) (w.get! 1) (w.get! 2) (w.get! 3) weights.data passing.toNat
    (v.get! 0) (v.get! 1) (v.get! 2) (v.get! 3) (v.get! 4) (v.get! 5) (v.get! 6) (v.get! 7)

/-- `w = #[recordMonths, basics, valueUse, upkeep, idleCost, horizon, maxStock, stockStep, spareStep, quad, lin]`. -/
@[export bf_ra_surplus] def raSurplus (lossShare lossMonths w weights : FloatArray) (passing : USize) (v : FloatArray) : FloatArray :=
  FloatArray.mk (ra_surplus_ref lossShare.data lossMonths.data
    (w.get! 0) (w.get! 1) (w.get! 2) (w.get! 3) (w.get! 4) (w.get! 5) (w.get! 6) (w.get! 7) (w.get! 8) (w.get! 9) (w.get! 10)
    weights.data passing.toNat (v.get! 0) (v.get! 1) (v.get! 2) (v.get! 3) (v.get! 4) (v.get! 5) (v.get! 6) (v.get! 7))
-- Learning (8.232, 8.235; UW13): one rule for every kind of learning.
@[export bf_learning_gain] def learningGain (level reach source share : Float) : Float :=
  learning_gain_ref level reach source share
@[export bf_lasting_weight] def lastingWeight (keep : Float) (steps : USize) : Float :=
  lasting_weight_ref keep steps.toNat

-- The body (UW16 stage 1): weight under hunger, the deaths it brings, ageing and forgetting.
@[export bf_body_weight] def bodyWeight (weight intake sens keep : Float) : Float := body_weight_ref weight intake sens keep
@[export bf_hunger_age] def hungerAge (years young youngUntil old frm to : Float) : Float :=
  hunger_age_ref years young youngUntil old frm to
@[export bf_hunger_risk] def hungerRisk (loss onset scale mult : Float) : Float := hunger_risk_ref loss onset scale mult
@[export bf_death_chance] def deathChance (q extra : Float) : Float := death_chance_ref q extra
@[export bf_ageing_loss] def ageingLoss (years rate accel ref : Float) : Float := ageing_loss_ref years rate accel ref
@[export bf_fade] def fade (fragile keep use : Float) : Float := fade_ref fragile keep use
@[export bf_part] def part (loss part whole : Float) : Float := part_ref loss part whole
@[export bf_infant_harm] def infantHarm (years loss before onset size : Float) : Float :=
  infant_harm_ref years loss before onset size

-- Harm averted (UW16 stage 2h; 8.251, 8.255).
@[export bf_averted_reward] def avertedReward (chances harms : FloatArray) (known : USize) (share own sig : Float)
    (informed underDuty averterDuty : UInt8) : Float :=
  averted_reward_ref chances.data harms.data known.toNat share own sig (informed != 0) (underDuty != 0) (averterDuty != 0)
@[export bf_averted_available] def avertedAvailable (balance owed : Float) : Float := averted_available_ref balance owed
@[export bf_averted_balance] def avertedBalance (balance owed due : Float) : Float := averted_balance_ref balance owed due
@[export bf_averted_owed] def avertedOwed (balance owed due : Float) : Float := averted_owed_ref balance owed due
@[export bf_averted_release] def avertedRelease (held : Float) (staged : UInt8) : Float := averted_release_ref held (staged != 0)
@[export bf_averted_charge] def avertedCharge (received reward advShare advFloor auditCost : Float) : Float :=
  averted_charge_ref received reward advShare advFloor auditCost
@[export bf_averted_commons_back] def avertedCommonsBack (paid upfront revealer auditCost : Float) : Float :=
  averted_commons_back_ref paid upfront revealer auditCost
@[export bf_averted_responsible_back] def avertedResponsibleBack (paid upfront revealer auditCost collected : Float) : Float :=
  averted_responsible_back_ref paid upfront revealer auditCost collected
@[export bf_averted_cancel] def avertedCancel (owed held paid upfront : Float) : Float := averted_cancel_ref owed held paid upfront

end BenefutureReference.Export
