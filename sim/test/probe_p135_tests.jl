# REAL-SQ (P135): empirically-grounded Status Quo (`CALIBRATION.md` §3.7.1 & §9) vs `:bf` unified.
using BenefutureSim, Test, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P135_RSQ = Module()
Base.eval(P135_RSQ, :(include(p) = Base.include(@__MODULE__, p)))
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P135_RSQ, normpath(joinpath(@__DIR__, "..", "battery", "real_sq_comparison.jl")))
end

@timed_testset "Probe: empirically-grounded :real_sq setup and determinism (P135)" begin
    steps, decs, seed = 72, 12, 3501
    w_bf = Base.invokelatest(P135_RSQ.world, seed; arm = :bf, stress = :stressed, steps = steps, decisions = decs, pop = true)
    w_sq = Base.invokelatest(P135_RSQ.real_sq_world, seed; steps = steps, decisions = decs, stress = :stressed)

    # 1. Calibrated SQ institutional levers
    @test w_sq.econ.pop_learning.teach_top == 1.0
    @test w_bf.econ.pop_learning.teach_top == 1 / 3
    @test w_sq.econ.accuracy_rule == :window
    @test w_sq.econ.window == 84
    @test w_sq.econ.p_trace == 0.15
    @test w_sq.econ.model_collude == 0.25
    @test w_sq.econ.withhold == 0.25
    @test !w_sq.econ.advap
    @test !w_sq.econ.currencies_apart
    @test !w_sq.econ.observe_nonmembers
    @test w_sq.econ.overflow_base == 1e9
    @test w_sq.unified == false

    # 2. Run both arms + repeat :real_sq for bit-exact determinism
    tr_bf  = run_coupled(w_bf.econ, w_bf.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = decs, continuous = true, unified = w_bf.unified)
    tr_sq1 = run_coupled(w_sq.econ, w_sq.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = decs, continuous = true, unified = false)
    tr_sq2 = run_coupled(w_sq.econ, w_sq.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = decs, continuous = true, unified = false)

    # Check M5Params cap & relative_expertise on :real_sq governance builder
    m5_sq = w_sq.gov(tr_sq1.econ_trace)
    @test m5_sq.cap == 1.0
    @test m5_sq.relative_expertise == false
    @test m5_sq.misconception_σ == 0.5
    @test m5_sq.p_delegate == 0.35

    # 3. Shared initial population / sd_u0 & bit-exact determinism
    @test tr_bf.econ_trace.pop.levels[1].sd_u == tr_sq1.econ_trace.pop.levels[1].sd_u
    @test tr_sq1.econ_trace.balance == tr_sq2.econ_trace.balance
    @test tr_sq1.econ_trace.exec_agent == tr_sq2.econ_trace.exec_agent
    @test tr_sq1.gov_acc == tr_sq2.gov_acc

    # 4. Finite outputs (no NaNs/stalls)
    zb, zs = tr_bf.econ_trace.pop.levels[end], tr_sq1.econ_trace.pop.levels[end]
    for v in (zb.floor_u, zb.median_u, zb.floor_h, zb.median_h, tr_bf.gov_acc,
              zs.floor_u, zs.median_u, zs.floor_h, zs.median_h, tr_sq1.gov_acc)
        @test isfinite(v)
    end
end
