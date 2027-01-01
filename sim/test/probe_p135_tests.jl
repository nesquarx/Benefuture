# REAL-SQ v2 (P135): full current-society Status Quo (`g_screen = :profit`, `market_basics_share = 0.10`,
# empirical log-normal wealth, `misconception_σ = 1.5`) vs `:bf` unified, with IDENTICAL sourced catastrophes
# (`pop_disasters`), correlated media misconception, and full adversarial pressure across BOTH arms.
using BenefutureSim, Test, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P135_RSQ = Module()
Base.eval(P135_RSQ, :(include(p) = Base.include(@__MODULE__, p)))
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P135_RSQ, normpath(joinpath(@__DIR__, "..", "battery", "real_sq_comparison.jl")))
end

@timed_testset "Probe: REAL-SQ v2 symmetric catastrophes, adversaries, and SQ levers (P135)" begin
    steps, decs, seed = 72, 12, 3601
    w_bf = Base.invokelatest(P135_RSQ.real_bf_world, seed; steps = steps, decisions = decs, stress = :stressed)
    w_sq = Base.invokelatest(P135_RSQ.real_sq_world, seed; steps = steps, decisions = decs, stress = :stressed)

    # 1. IDENTICAL sourced catastrophes & full adversarial pressure on BOTH arms
    #    (diligence is institutional guardian preparedness, varied in REAL-SQ v3)
    for f in fieldnames(DisasterParams)
        f === :diligence && continue
        @test getfield(w_bf.econ.pop_disasters, f) == getfield(w_sq.econ.pop_disasters, f)
    end
    for f in (:model_collude, :model_collude_bias, :collude_actors,
              :supply_cartel, :supply_share, :withhold, :offshore, :launder,
              :splitters, :split_frac, :nonmembers, :deceit, :frivolous)
        @test getfield(w_bf.econ, f) == getfield(w_sq.econ, f)
    end
    @test w_bf.econ.model_collude == 0.25
    @test w_bf.econ.withhold == 0.25
    @test length(w_bf.econ.splitters) == 10

    # 2. Institutional differences only (profit-only screening, market basics, empirical wealth inequality)
    @test w_sq.econ.g_screen == :profit && w_bf.econ.g_screen == :entity
    @test w_sq.econ.market_basics_share == 0.10 && w_bf.econ.market_basics_share == 0.0
    @test isempty(w_bf.econ.init_endowment) && length(w_sq.econ.init_endowment) == length(w_sq.econ.agents)
    @test isapprox(mean(w_sq.econ.init_endowment), w_bf.econ.endowment; rtol = 1e-10)
    @test Base.invokelatest(P135_RSQ.real_sq_gini, w_sq.econ.init_endowment) > 0.60
    @test w_sq.econ.pop_learning.teach_top == 1.0 && w_bf.econ.pop_learning.teach_top == 1 / 3
    @test w_sq.econ.accuracy_rule == :window && w_sq.econ.window == 84
    @test w_sq.econ.p_trace == 0.15
    @test !w_sq.econ.advap && w_bf.econ.advap
    @test !w_sq.econ.currencies_apart && w_bf.econ.currencies_apart
    @test !w_sq.econ.observe_nonmembers && w_bf.econ.observe_nonmembers
    @test w_sq.econ.overflow_base == 1e9
    @test w_sq.unified == false

    # 3. Run both arms + repeat :real_sq for bit-exact determinism
    tr_bf  = run_coupled(w_bf.econ, w_bf.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = decs, continuous = true, unified = w_bf.unified)
    tr_sq1 = run_coupled(w_sq.econ, w_sq.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = decs, continuous = true, unified = false)
    tr_sq2 = run_coupled(w_sq.econ, w_sq.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = decs, continuous = true, unified = false)

    # Identical M5 colluders & correlated media misconception (1.5)
    m5_bf = w_bf.gov(tr_bf.econ_trace)
    m5_sq = w_sq.gov(tr_sq1.econ_trace)
    @test m5_bf.colluders == m5_sq.colluders
    @test m5_bf.misconception_σ == 1.5 && m5_sq.misconception_σ == 1.5
    @test m5_sq.cap == 1.0 && m5_bf.cap < 1.0
    @test m5_sq.relative_expertise == false && m5_bf.relative_expertise == true

    # 4. Shared initial population / sd_u0 & bit-exact determinism
    @test tr_bf.econ_trace.pop.levels[1].sd_u == tr_sq1.econ_trace.pop.levels[1].sd_u
    @test tr_sq1.econ_trace.balance == tr_sq2.econ_trace.balance
    @test tr_sq1.econ_trace.exec_agent == tr_sq2.econ_trace.exec_agent
    @test tr_sq1.gov_acc == tr_sq2.gov_acc

    # 5. Finite outputs (no NaNs/stalls)
    zb, zs = tr_bf.econ_trace.pop.levels[end], tr_sq1.econ_trace.pop.levels[end]
    for v in (zb.floor_u, zb.median_u, zb.floor_h, zb.median_h, tr_bf.gov_acc,
              zs.floor_u, zs.median_u, zs.floor_h, zs.median_h, tr_sq1.gov_acc)
        @test isfinite(v)
    end
end
