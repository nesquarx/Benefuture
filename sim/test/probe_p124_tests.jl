# PAR1/2/4/6 (P124): shared restraint helper, >64 cluster cap fix, declared thresholds, and opt-in flags.
using BenefutureSim, Test
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

@timed_testset "Probe: parsimony cleanups PAR1/2/4/6 (P124)" begin
    # 1. Shared restraint_term_months matches averted_justice and grows monotonically up to cap
    t3 = restraint_term_months(3, 3, 6, 60, 0.7)
    t4 = restraint_term_months(4, 3, 6, 60, 0.7)
    t20 = restraint_term_months(20, 3, 6, 60, 0.7)
    @test t3 == averted_justice(3, 5).months
    @test t3 <= t4 <= t20 <= 60
    @test t20 == 60

    # 2. fractal_world supports > 64 clusters without BoundsError
    fw = fractal_world(100, FractalParams(); seed = 1)
    @test length(fw.order[1]) == 100
    @test sort(fw.order[1]) == 1:100

    # 3. Declared WorkTimeParams & LearningParams happiness defaults
    wt = WorkTimeParams()
    @test wt.margin_cost_scale == 0.65 && wt.use_acted == 0.90 && wt.use_idle == 0.15
    lp = LearningParams()
    @test lp.h_bottom == 24.0 && lp.h_shortage_rate == 0.04 && lp.h_drop == 8.4 && lp.h_ceiling == 7.0 && lp.h_max_weight == 1.5

    # 4. Declared M3cParams & M5Params fields with bit-exact defaults
    tp = ToyParams(n = 20, steps = 10, plans = 2)
    ag = [DomainAgent([0.6, 0.6], [0.5, 0.5], 0.25) for _ in 1:4]
    m3 = M3cParams(tp, ag, [1, 1], trues(2); λpos = 0.05, λneg = 0.02, judge_decay = 0.98, ra_ema = 0.9, ra_commons_fallback = false, fractal_purse_root = true)
    @test m3.judge_decay == 0.98 && m3.judge_rec_cap == 40 && m3.judge_cal_min == 3
    @test m3.ra_ema == 0.9 && m3.ra_reserve_cap_share == 0.4 && m3.major_fallback_share == 0.35
    @test m3.leg_th_drift == 0.003 && m3.leg_th_floor == 0.5
    @test !m3.ra_commons_fallback && m3.fractal_purse_root
    stub = (agents = ag, relevance_leaf = ones(4, 2))
    m5 = M5Params(stub, 1:2; decisions = 10, weight_synergy = true)
    @test m5.cal_min_records == 5 && m5.cal_prior == 0.5 && m5.cal_cap == 2.0 && m5.log_odds_cap == 10.0
    @test m5.weight_synergy
end
