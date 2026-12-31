# UW17 step 6 (P129; 8.251, 8.260): harm averted wired into disaster! in :bf unified (pop = true).
using BenefutureSim, Test, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P129_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P129_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

p129_with(p::M3cParams, kw) = M3cParams((haskey(kw, f) ? kw[f] : getfield(p, f) for f in fieldnames(M3cParams))...)

function p129_run(seed; steps::Integer = 24, change = (;), kw...)
    w = Base.invokelatest((args...; k...) -> Base.invokelatest(P129_LH.world, args...; k...), seed;
                          arm = :bf, stress = :stressed, steps = steps, decisions = 12, pop = true, kw...)
    econ = isempty(change) ? w.econ : p129_with(w.econ, change)
    tr = run_coupled(econ, w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w.unified)
    w, tr
end

@timed_testset "Probe: harm averted in :bf unified (UW17 step 6, P129)" begin
    # 1. Structural defaults on :bf pop=true vs pop=false vs :status_quo
    w_uni = Base.invokelatest(P129_LH.world, 3001; arm = :bf, pop = true, steps = 24, decisions = 12)
    @test w_uni.econ.averted_params isa AvertedParams

    w_nopop = Base.invokelatest(P129_LH.world, 3001; arm = :bf, pop = false, steps = 24, decisions = 12)
    @test w_nopop.econ.averted_params === nothing

    w_sq = Base.invokelatest(P129_LH.world, 3001; arm = :status_quo, pop = true, steps = 24, decisions = 12)
    @test w_sq.econ.averted_params === nothing

    # 2. Bit-exact determinism when switched off
    w_off1, tr_off1 = p129_run(3001; steps = 24, averted = false)
    _, tr_off2 = p129_run(3001; steps = 24, averted = false)
    @test w_off1.econ.averted_params === nothing
    @test tr_off1.econ_trace.exec_agent == tr_off2.econ_trace.exec_agent
    @test tr_off1.econ_trace.balance == tr_off2.econ_trace.balance

    # 3. Negligent guardian (diligence = 0) under stress disasters triggers third-party averting & reward
    w_base = Base.invokelatest(P129_LH.world, 3001; arm = :bf, pop = true, steps = 120, decisions = 12)
    negl = (diligence = zeros(length(w_base.econ.agents)), averted_p_step_in = 1.0, pop_disasters = stress_disasters())
    _, tr_neg_off = p129_run(3001; steps = 120, averted = false, change = (diligence = negl.diligence, pop_disasters = negl.pop_disasters))
    _, tr_neg_on  = p129_run(3001; steps = 120, averted = true, change = negl)
    @test hasproperty(tr_neg_on.econ_trace, :averted)
    @test tr_neg_on.econ_trace.averted.count > 0
    @test tr_neg_on.econ_trace.averted.rewards > 0
    @test tr_neg_on.econ_trace.pop.disaster_deaths <= tr_neg_off.econ_trace.pop.disaster_deaths
end
