# UW17 step 3 (P126; 8.107): measurement chains wired into :bf unified (pop = true).
using BenefutureSim, Test, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P126_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P126_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

function p126_run(seed; steps::Integer = 24, kw...)
    w = Base.invokelatest((args...; k...) -> Base.invokelatest(P126_LH.world, args...; k...), seed;
                          arm = :bf, stress = :stressed, steps = steps, decisions = 12, pop = true, kw...)
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w.unified)
    w, tr
end

@timed_testset "Probe: measurement chains in :bf unified (UW17 step 3, P126)" begin
    # 1. Structural defaults on :bf pop=true vs pop=false
    w_uni = Base.invokelatest(P126_LH.world, 2701; arm = :bf, pop = true)
    @test w_uni.econ.chain_mode == :domain
    @test w_uni.econ.chain_attrib == [0.5, 1.0]

    w_nopop = Base.invokelatest(P126_LH.world, 2701; arm = :bf, pop = false)
    @test w_nopop.econ.chain_mode == :single
    @test w_nopop.econ.chain_attrib == [1.0]

    # 2. Bit-exact determinism when switched off
    w_off1, tr_off1 = p126_run(2701; steps = 24, chains = false)
    _, tr_off2 = p126_run(2701; steps = 24, chains = false)
    @test w_off1.econ.chain_mode == :single && w_off1.econ.chain_attrib == [1.0]
    @test tr_off1.econ_trace.exec_agent == tr_off2.econ_trace.exec_agent
    @test tr_off1.econ_trace.balance == tr_off2.econ_trace.balance

    # 3. On-arm runs cleanly at 120 steps with two chains and finite bias
    w_on, tr_on = p126_run(2701; steps = 120, chains = true)
    @test w_on.econ.chain_mode == :domain && w_on.econ.chain_attrib == [0.5, 1.0]
    @test length(tr_on.econ_trace.chain_demoted) == 2
    @test tr_on.econ_trace.chain_audits >= 0
    @test all(isfinite, tr_on.econ_trace.chain_bias)
end
