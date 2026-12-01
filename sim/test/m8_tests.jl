using BenefutureSim
using Test
using Statistics
isdefined(@__MODULE__, :vectors) || begin
    using JSON
    vectors(name) = JSON.parsefile(joinpath(@__DIR__, "..", "..", "spec", "vectors", name * ".json"))
end

@testset "M8 rules: extended-self feedback, propagated liability & end-of-horizon score" begin
    # 1. Extended-self feedback (`Morality.lean`, L136):
    @test extended_self_feedback(Float64[], Float64[]) == 0.0
    @test extended_self_feedback([0.0, -0.4], [-5.0, -2.0]) == 0.0
    @test extended_self_feedback([0.5, 1.5], [-4.0, -2.0]) ≈ -4.0   # 0.5*(-4) + 1.0*(-2)
    @test extended_self_feedback([0.25, 0.75], [8.0, -4.0]) ≈ -1.0
    @test_throws ArgumentError extended_self_feedback([0.5], [1.0, 2.0])
    @test_throws ArgumentError extended_self_feedback([NaN], [1.0])
    @test_throws ArgumentError extended_self_feedback([0.5], [Inf])

    # 2. Multi-hop propagated influence liability (`Entity.lean`, L8, 7.14):
    @test propagated_liability(0.0, [0.8, 0.8]) == 0.0
    @test propagated_liability(-5.0, [0.8, 0.8]) == 0.0
    @test propagated_liability(10.0, Float64[]) ≈ 10.0
    @test propagated_liability(10.0, [0.5, 0.5]) ≈ 2.5
    @test propagated_liability(10.0, [1.5, 0.4, -0.2]) == 0.0
    @test propagated_liability(10.0, [0.5, 0.6, 0.5]) < propagated_liability(10.0, [0.5, 0.6])
    @test_throws ArgumentError propagated_liability(NaN, [0.5])
    @test_throws ArgumentError propagated_liability(10.0, [0.5, Inf])

    # 3. End-of-horizon consequential score (`B25`, `7.12`):
    alive_s = end_of_horizon_score(5.0, true, [0.5], [-4.0];
                                   causal_share = 0.5, delayed_outcome = 6.0,
                                   ideological_share = 0.25, ideological_gain = 4.0)
    dead_s = end_of_horizon_score(5.0, false, [0.5], [-4.0];
                                  causal_share = 0.5, delayed_outcome = 6.0,
                                  ideological_share = 0.25, ideological_gain = 4.0)
    @test alive_s ≈ 7.0
    @test dead_s ≈ 2.0
    # After lifespan ends, direct ownRemaining cannot rescue defection harm across extended self
    @test end_of_horizon_score(999.0, false, [0.5], [-6.0];
                               causal_share = 0.5, delayed_outcome = -2.0,
                               ideological_share = 0.3, ideological_gain = -1.0) ≈ -4.3
    @test_throws ArgumentError end_of_horizon_score(NaN, true, [0.5], [1.0])
    @test_throws ArgumentError end_of_horizon_score(1.0, true, [0.5], [1.0, 2.0])

    # 4. Prediction-time horizon & extended self past predicted death (`7.12`, `B25`):
    # `immediate_own` stays at choice time; predicted `future_own` drops when `alive_at_outcome = false`,
    # while extended-self harm predicted on community after death still lowers score strictly below `immediate_own`.
    pred_dead_ext = end_of_horizon_predicted_score(2.0, 5.0, false, [0.6], [-5.0])
    pred_alive_ext = end_of_horizon_predicted_score(2.0, 5.0, true, [0.6], [-5.0])
    @test pred_dead_ext ≈ -1.0
    @test pred_dead_ext < 2.0
    @test pred_alive_ext ≈ 4.0
    @test end_of_horizon_predicted_score(2.0, 99.0, false, [0.6], [-5.0]) ≈ pred_dead_ext
    @test_throws ArgumentError end_of_horizon_predicted_score(NaN, 1.0, false, [0.5], [1.0])
    @test_throws ArgumentError end_of_horizon_predicted_score(1.0, 1.0, false, [0.5], [1.0, 2.0])

    # 5. InfoHazard access risk (`L127`, `B21`):
    @test ihz_access_risk(1.0, 1.0; potential_harm = 5.0) == 0.0
    @test ihz_access_risk(1.5, 1.0; potential_harm = 5.0) == 0.0
    @test ihz_access_risk(0.8, 1.0; potential_harm = 5.0) ≈ 5.0
    @test ihz_access_risk(0.8, 1.0; potential_harm = -2.0) == 0.0
    @test_throws ArgumentError ihz_access_risk(NaN, 1.0; potential_harm = 5.0)
    @test_throws ArgumentError ihz_access_risk(0.5, 1.0; potential_harm = Inf)

    # 6. Art reception match & surplus value (`7.13`, `L126-L127`):
    @test art_success_score([0.45, 0.10, 0.45], [0.45, 0.10, 0.45]) ≈ 1.0
    @test art_success_score([0.45, 0.10, 0.45], [0.0, 1.0, 0.0]) ≈ 0.10
    @test art_success_score([1.0, 0.0], [0.0, 1.0]) == 0.0
    @test art_surplus_value(0.8, 0.6) ≈ 1.4
    @test art_surplus_value(-0.5, 0.6) ≈ 0.6
    @test_throws ArgumentError art_success_score([0.5], [0.5, 0.5])
    @test_throws ArgumentError art_success_score([NaN], [1.0])
    @test_throws ArgumentError art_surplus_value(NaN, 0.5)

    # 7. Multi-hop chain truth level (`Tr_lvl`, `L133`):
    @test chain_truth_level(0.9, Float64[]) ≈ 0.9
    @test chain_truth_level(0.8, [0.5, 0.5]) ≈ 0.2
    @test chain_truth_level(-0.3, [0.9]) == 0.0
    @test chain_truth_level(1.8, [2.0, 0.5]) ≈ 0.5
    @test chain_truth_level(0.9, [0.8, -0.1]) == 0.0
    @test_throws ArgumentError chain_truth_level(NaN, [0.5])
    @test_throws ArgumentError chain_truth_level(0.5, [0.5, Inf])
end

@testset "M8 world invariants: B25 zero financial inheritance, posthumous attribution & power dispersion" begin
    # Exact zero property inheritance even across 200 steps (5 generations per slot)
    tr = run_m8(M8Params(steps = 200, lifespan = 30, mode = :bf, seed = 42))
    @test tr.inherited_wealth == 0.0
    @test tr.posthumous_cd_events > 20
    @test tr.posthumous_re_updates == tr.posthumous_cd_events
    @test tr.overflow_total > 0.0

    # Pure structural response to coupling removal & finite-horizon truncation
    one_shot = run_m8(M8Params(mode = :one_shot, seed = 7))
    ext_only = run_m8(M8Params(mode = :extended_only, seed = 7))
    finite = run_m8(M8Params(mode = :finite_no_legacy, seed = 7))
    bf = run_m8(M8Params(mode = :bf, seed = 7))
    @test one_shot.defect_rate > bf.defect_rate
    @test finite.eol_excess > bf.eol_excess
    @test finite.eol_excess > ext_only.eol_excess

    # IHz gating eliminates uninoculated exposure risk without censoring legitimate research
    gated = run_m8_ihz(M8IhzParams(mode = :gated_ihz, seed = 7))
    open_u = run_m8_ihz(M8IhzParams(mode = :open_ungated, seed = 7))
    cens = run_m8_ihz(M8IhzParams(mode = :censored, seed = 7))
    @test gated.accidental_harm == 0.0
    @test open_u.accidental_harm > 0.0
    @test cens.useful_access == 0.0
    @test gated.useful_access > cens.useful_access

    # Art spread separation & Di_N cultural monoculture escape
    art = run_m8_art(M8ArtParams(seed = 7))
    @test art.dist_open > art.dist_blank
    @test art.orig_surplus > art.prop_surplus
    @test art.orig_surplus > art.forg_surplus
    c_mono = run_m8_culture(M8CultureParams(mode = :no_diversity_bonus, seed = 7))
    c_div = run_m8_culture(M8CultureParams(mode = :bf_culture, seed = 7))
    @test c_div.monoculture_share < c_mono.monoculture_share
    @test c_div.mean_culture_value > c_mono.mean_culture_value

    # Multi-hop truth propagation + art confounder deconvolution
    tr_bf = run_m8_truth(M8TruthParams(mode = :bf_truth, seed = 7))
    tr_nv = run_m8_truth(M8TruthParams(mode = :untagged_naive, seed = 7))
    @test tr_bf.false_adoption < tr_nv.false_adoption
    @test tr_bf.belief_error < tr_nv.belief_error
    ac = run_m8_art_confounders(M8ArtConfoundParams(seed = 7))
    @test ac.deconv_error < ac.naive_error
    @test ac.deconv_rank_acc > ac.naive_rank_acc

    # EHR external aggressor world + Law/Enforcement/Continuity world
    ehr_bf = run_m8_ehr(M8EhrParams(mode = :bf_ehr, seed = 7))
    ehr_ap = run_m8_ehr(M8EhrParams(mode = :naive_appease, seed = 7))
    ehr_bl = run_m8_ehr(M8EhrParams(mode = :blind_retaliate, seed = 7))
    @test ehr_bf.novel_tit_for_tat_err == 0.0
    @test ehr_bf.hostile_attack_rate < ehr_ap.hostile_attack_rate
    @test ehr_bf.ally_cooperation_rate > ehr_bl.ally_cooperation_rate
    @test ehr_bf.irreparable_retaliations == 0 && ehr_bl.irreparable_retaliations > 0

    enf_bf = run_m8_enforcement(M8EnforcementParams(mode = :bf_enforcement, seed = 7))
    enf_un = run_m8_enforcement(M8EnforcementParams(mode = :unaudited_coercion, seed = 7))
    enf_no = run_m8_enforcement(M8EnforcementParams(mode = :unenforced, seed = 7))
    @test enf_bf.continuity_preserved && !enf_no.continuity_preserved
    @test enf_bf.unaudited_force_abuses < enf_un.unaudited_force_abuses && enf_un.unaudited_force_abuses > 0  # 8.169: audited restraint no longer abuse-free by construction
    @test enf_bf.residual_harm < enf_un.residual_harm < enf_no.residual_harm
end


@testset "W8 rules: speculated harm coupling [CONJ] and the death rule (spec/vectors/morality.json)" begin
    v = vectors("morality")
    @test harm_coupling_update(0.0, 2.0; rate = 0.1, decay = 0.05) ≈ v["coupling_grow_from_zero_h2_r0_1_d0_05"]
    @test harm_coupling_update(0.5, 0.0; rate = 0.1, decay = 0.2) ≈ v["coupling_decay_no_harm_c0_5_d0_2"]
    @test harm_coupling_update(0.9, 50.0; rate = 0.1, decay = 0.0) ≈ v["coupling_capped_at_one"]
    @test harm_coupling_update(0.3, -4.0; rate = 0.1, decay = 0.0) ≈ v["coupling_negative_harm_ignored"]
    @test posthumous_commons_share(7.5, false) ≈ v["posthumous_dead_share_to_commons"]
    @test posthumous_commons_share(7.5, true) ≈ v["posthumous_living_keeps_share"]
    @test posthumous_commons_share(-2.0, false) ≈ v["posthumous_dead_penalty_borne_by_commons"]
    @test_throws ArgumentError harm_coupling_update(NaN, 1.0; rate = 0.1, decay = 0.0)
end
