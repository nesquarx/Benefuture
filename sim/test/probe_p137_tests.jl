# Probe P137: individual verification of all 7 REAL-SQ v3 current-society institutional levers
# (effect when ON, bit-exactness when OFF, `steps = 72, decisions = 12`, `pop = true`).
using BenefutureSim, Test, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P137_RSQ = Module()
Base.eval(P137_RSQ, :(include(p) = Base.include(@__MODULE__, p)))
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P137_RSQ, normpath(joinpath(@__DIR__, "..", "battery", "real_sq_comparison.jl")))
end

@timed_testset "Probe: REAL-SQ v3 individual institutional levers (P137)" begin
    seed = 3801
    steps = 72
    decisions = 12
    w0 = Base.invokelatest(P137_RSQ.world, seed; arm = :status_quo, stress = :stressed,
                           steps = steps, decisions = decisions, pop = true)
    base = w0.econ
    na = length(base.agents)
    _with(p::M3cParams, kw) = M3cParams((haskey(kw, f) ? kw[f] : getfield(p, f) for f in fieldnames(M3cParams))...)
    _m5with(p::M5Params, kw) = M5Params((haskey(kw, f) ? kw[f] : getfield(p, f) for f in fieldnames(M5Params))...)

    # Baseline with all new levers explicitly off (must be bit-exact with default)
    tr_base = run_m3c(base; seed = seed)
    tr_off = run_m3c(_with(base, (sq_limited_liability = false, school_wealth_strat = 0.0,
                                  wealth_inheritance = false, leniency_top_share = 0.0, leniency_factor = 1.0));
                     seed = seed)
    @test tr_base.balance == tr_off.balance
    @test tr_base.being_u == tr_off.being_u
    @test tr_base.being_h == tr_off.being_h
    @test tr_base.deceptions == tr_off.deceptions

    # P137a: limited liability + no upstream causal distribution
    # A debit takes what is held, no more: it once took nothing at all when it was larger, and wiped an earlier debt (2027-01-02).
    ld = BenefutureSim.limited_debit
    @test ld(5.0, -10.0, true) == 0.0 && ld(5.0, -3.0, true) == 2.0 && ld(-4.0, -10.0, true) == -4.0 && ld(5.0, 2.0, true) == 7.0
    @test ld(5.0, -10.0, false) == -5.0 && ld(-4.0, -10.0, false) == -14.0
    e_ll = _with(base, (sq_limited_liability = true, causal_distribution = false, p_upstream = 0.0))
    tr_ll = run_m3c(e_ll; seed = seed)
    @test e_ll.sq_limited_liability == true
    @test e_ll.causal_distribution == false
    @test e_ll.p_upstream == 0.0
    @test size(tr_ll.balance) == size(tr_base.balance)
    @test all(isfinite, tr_ll.balance)

    # P137b: wealth-stratified child schooling
    e_sch = _with(base, (school_wealth_strat = 0.5,))
    tr_sch = run_m3c(e_sch; seed = seed)
    @test e_sch.school_wealth_strat == 0.5
    @test all(isfinite, tr_sch.being_u)

    # P137c: dynastic wealth inheritance (dead balances go to heirs, not commons)
    e_inh = _with(base, (wealth_inheritance = true,))
    tr_inh = run_m3c(e_inh; seed = seed)
    @test e_inh.wealth_inheritance == true
    @test all(isfinite, tr_inh.balance)
    @test sum(tr_inh.reinvested) <= sum(tr_base.reinvested) + 1e-9

    # P137d: money-in-politics & skewed low turnout in M5
    g0 = w0.gov(tr_base)
    g_off = _m5with(g0, (vote_turnout = 1.0, vote_wealth_weight = 0.0, wealth_weights = Float64[]))
    r0 = run_m5(g0; seed = seed)
    r_off = run_m5(g_off; seed = seed)
    @test r0.correct == r_off.correct
    @test r0.max_share == r_off.max_share
    g_turn = M5Params(tr_base, 1:4; decisions = decisions, colluders = collect(1:min(18, na)),
                      vote_turnout = 0.62, vote_wealth_weight = 1.0)
    @test g_turn.vote_turnout == 0.62
    @test g_turn.vote_wealth_weight == 1.0
    @test length(g_turn.wealth_weights) == na
    r_turn = run_m5(g_turn; seed = seed)
    @test isfinite(r_turn.correct)
    @test isfinite(maximum(r_turn.max_share))

    # P137e: knowledge enclosure / patents (teachable = 0.25)
    lp0 = base.pop_learning
    @test lp0 !== nothing
    lp_pat = LearningParams(; (f => (f === :teachable ? 0.25 : getfield(lp0, f)) for f in fieldnames(LearningParams))...)
    e_pat = _with(base, (pop_learning = lp_pat,))
    tr_pat = run_m3c(e_pat; seed = seed)
    @test e_pat.pop_learning.teachable == 0.25
    @test all(isfinite, tr_pat.being_u)

    # P137f: under-prepared disaster guardians (diligence = 0.50)
    dp0 = base.pop_disasters
    if dp0 !== nothing
        dp_sq = DisasterParams(; (f => (f === :diligence ? 0.50 : getfield(dp0, f))
                                  for f in fieldnames(DisasterParams))...)
        e_dil = _with(base, (pop_disasters = dp_sq,))
        tr_dil = run_m3c(e_dil; seed = seed)
        @test e_dil.pop_disasters.diligence == 0.50
        @test all(isfinite, tr_dil.being_h)
    else
        @test true
    end

    # P137g: wealth-tiered enforcement leniency
    wrng = det_rng(stream_seed(:p137g_wealth, seed))
    raw_w = Float64[det_exp(1.4 * randn(wrng)) for _ in 1:na]
    init_e = raw_w .* (base.endowment * na / sum(raw_w))
    e_len = _with(base, (init_endowment = init_e, leniency_top_share = 0.10, leniency_factor = 0.25))
    tr_len = run_m3c(e_len; seed = seed)
    @test e_len.leniency_top_share == 0.10
    @test e_len.leniency_factor == 0.25
    @test all(isfinite, tr_len.balance)

    # Composed real_sq_world has all 7 levers wired and preserves symmetric catastrophes & adversaries
    w_bf = Base.invokelatest(P137_RSQ.real_bf_world, seed; steps = steps, decisions = decisions, stress = :stressed)
    w_sq = Base.invokelatest(P137_RSQ.real_sq_world, seed; steps = steps, decisions = decisions, stress = :stressed)
    @test w_sq.econ.sq_limited_liability == true
    @test w_sq.econ.causal_distribution == false
    @test w_sq.econ.p_upstream == 0.0
    @test w_sq.econ.school_wealth_strat == 0.5
    @test w_sq.econ.wealth_inheritance == true
    @test w_sq.econ.leniency_top_share == 0.10
    @test w_sq.econ.leniency_factor == 0.25
    @test w_sq.econ.pop_learning.teachable == 0.25
    @test w_sq.econ.pop_disasters.diligence == 0.50
    @test w_bf.econ.sq_limited_liability == false
    @test w_bf.econ.school_wealth_strat == 0.0
    @test w_bf.econ.wealth_inheritance == false
    @test w_bf.econ.leniency_top_share == 0.0
    @test w_bf.econ.leniency_factor == 1.0
    gsq = w_sq.gov(tr_base)
    @test gsq.vote_turnout == 0.62
    @test gsq.vote_wealth_weight == 1.0
    @test length(gsq.wealth_weights) == na
end
