# 8.240 (P123; UW17 step 1): build_sim_trace reports measured trace quantities, not self-reading fabricated values.
using BenefutureSim, Test
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

@timed_testset "Probe: build_sim_trace uses measured quantities and can fail (8.240, P123)" begin
    pv = bootstrap_params()
    # Degraded synthetic run: falling floors, rising prediction error, AdvAp off, over-cap delegation
    bad_rc = (
        floor_u = [50.0, 48.0, 44.0],
        floor_h = [50.0, 47.0, 42.0],
        median_u = [50.0, 49.0, 45.0],
        median_h = [50.0, 48.0, 44.0],
        epoch_outcomes = [(floor_u = -2.0,), (floor_u = -4.0,)],
        params = [pv, pv, pv],
        gov_trace = (max_share = [0.40, 0.55],),
        econ_trace = (
            μ = zeros(4, 4),
            formations = NamedTuple[],
            acc_trace = [[0.5, 0.9], [0.4, 0.95]],
            exec_step = [1, 2],
            exec_pred = [10.0, 20.0],
            exec_true = [9.0, 5.0],
            advap_rewards = 0.0,
            convictions = NamedTuple[],
            valued_measured = [1.0, 1.0],
        ),
    )
    tr = build_sim_trace(bad_rc)
    # 1. Negative aggregate value is preserved (no max(1e-6, ...) clamp)
    @test all(<(0), tr.aggregate_value)
    # 2. Reality scope stays flat at 4.0 when no leaves formed (no +0.01 * (e - 1))
    @test tr.reality_scope == [4.0, 4.0, 4.0]
    # 3. best_mm_accuracy equals actual maximum of acc_trace, not adopted + 0.02/e
    @test tr.best_mm_accuracy == [0.9, 0.95]
    # 4. latent_obs_gap can RISE (no /sqrt(e) or forced monotone envelope)
    @test tr.latent_obs_gap[2] > tr.latent_obs_gap[1]
    @test !conj_goodhart_reduction(tr)
    # 5. AdvAp off -> reveal_payoff == 0.0 < exploit_payoff
    @test all(==(0.0), tr.reveal_payoff)
    @test tr.exploit_payoff[2] > tr.reveal_payoff[2]
    @test !conj_gaming_resistance(tr)
    # 6. max_delegate_share reports actual measured 0.55 from gov_trace, NOT deleg_cap
    @test all(==(0.55), tr.max_delegate_share)
    @test !conj_delegation_dispersed(tr; margin = 0.0)
    # 7. predicted vs realised gain reports actual exec_pred / exec_true
    @test tr.predicted_min_u_gain == [10.0, 20.0]
    @test tr.realised_min_u_gain == [9.0, 5.0]
end
