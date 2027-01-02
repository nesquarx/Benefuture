# UW17 step 2 (P125; 8.41, 8.115): relative_bar and adaptive_proposals wired into :bf unified (pop = true).
using BenefutureSim, Test, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P125_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P125_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

function p125_run(seed; steps::Integer = 24, kw...)
    w = Base.invokelatest((args...; k...) -> Base.invokelatest(P125_LH.world, args...; k...), seed;
                          arm = :bf, stress = :stressed, steps = steps, decisions = 12, pop = true, kw...)
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w.unified)
    w, tr
end

@timed_testset "Probe: relative_bar and adaptive_proposals in :bf unified (UW17 step 2, P125)" begin
    # 1. Structural defaults on :bf pop=true vs pop=false
    w_uni = Base.invokelatest(P125_LH.world, 2601; arm = :bf, pop = true)
    @test w_uni.econ.relative_bar
    @test w_uni.econ.adaptive_proposals

    w_nopop = Base.invokelatest(P125_LH.world, 2601; arm = :bf, pop = false)
    @test !w_nopop.econ.relative_bar
    @test !w_nopop.econ.adaptive_proposals

    # 2. Bit-exact determinism when switched off
    w_off1, tr_off1 = p125_run(2601; steps = 24, relative_bar = false, adaptive_proposals = false)
    _, tr_off2 = p125_run(2601; steps = 24, relative_bar = false, adaptive_proposals = false)
    @test !w_off1.econ.relative_bar && !w_off1.econ.adaptive_proposals
    @test tr_off1.econ_trace.exec_agent == tr_off2.econ_trace.exec_agent
    @test tr_off1.econ_trace.balance == tr_off2.econ_trace.balance

    # 3. On-arm runs cleanly with finite bar_trace above coarse_threshold
    w_on, tr_on = p125_run(2601; steps = 24, relative_bar = true, adaptive_proposals = true)
    @test w_on.econ.relative_bar && w_on.econ.adaptive_proposals
    @test !isempty(tr_on.econ_trace.bar_trace)
    @test all(isfinite, tr_on.econ_trace.bar_trace)
    @test mean(tr_on.econ_trace.bar_trace) >= w_on.econ.coarse_threshold - 1e-9

    # 4. Standalone M3c unit check: adaptive_proposals lowers proposed_by share of a deceitful/refused actor
    agents = [DomainAgent([0.7, 0.7], [0.5, 0.5], 0.05) for _ in 1:4]
    deceit = [0.0, 0.0, 0.0, 1.0]
    p_off = M3cParams(ToyParams(n = 24, steps = 80, plans = 6), agents, [1, 1], trues(2);
                      init_steps = 15, λpos = 0.05, λneg = 0.02, deceit = deceit, adaptive_proposals = false, relative_bar = false)
    p_on = M3cParams(ToyParams(n = 24, steps = 80, plans = 6), agents, [1, 1], trues(2);
                     init_steps = 15, λpos = 0.05, λneg = 0.02, deceit = deceit, adaptive_proposals = true, relative_bar = true)
    t_off = run_m3c(p_off; seed = 2601)
    t_on = run_m3c(p_on; seed = 2601)
    @test !isempty(t_on.bar_trace)
    @test all(isfinite, t_on.bar_trace)
    @test mean(t_on.bar_trace) >= p_on.coarse_threshold - 1e-9
    share_off = count(==(4), t_off.exec_agent) / max(length(t_off.exec_agent), 1)
    share_on = count(==(4), t_on.exec_agent) / max(length(t_on.exec_agent), 1)
    @test share_on <= share_off
end
