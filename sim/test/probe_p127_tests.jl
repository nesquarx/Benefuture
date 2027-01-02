# UW17 step 4 (P127; 8.184): art & culture wired into :bf unified (pop = true).
using BenefutureSim, Test, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P127_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P127_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

function p127_run(seed; steps::Integer = 24, kw...)
    w = Base.invokelatest((args...; k...) -> Base.invokelatest(P127_LH.world, args...; k...), seed;
                          arm = :bf, stress = :stressed, steps = steps, decisions = 12, pop = true, kw...)
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w.unified)
    w, tr
end

@timed_testset "Probe: art & culture in :bf unified (UW17 step 4, P127)" begin
    # 1. Structural defaults on :bf pop=true vs pop=false
    w_uni = Base.invokelatest(P127_LH.world, 2801; arm = :bf, pop = true, steps = 24, decisions = 12)
    @test w_uni.econ.art_domains == [3]
    @test w_uni.econ.art_confound == 0.25
    @test w_uni.econ.art_deconvolve
    g_uni = w_uni.gov(run_coupled(w_uni.econ, w_uni.gov; seed = 2801, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w_uni.unified).econ_trace)
    @test g_uni.culture_di_n && !g_uni.culture_init_mono

    w_nopop = Base.invokelatest(P127_LH.world, 2801; arm = :bf, pop = false, steps = 24, decisions = 12)
    @test isempty(w_nopop.econ.art_domains)
    @test w_nopop.econ.art_confound == 0.0
    g_nopop = w_nopop.gov(run_coupled(w_nopop.econ, w_nopop.gov; seed = 2801, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w_nopop.unified).econ_trace)
    @test !g_nopop.culture_di_n

    # 2. Bit-exact determinism when switched off
    w_off1, tr_off1 = p127_run(2801; steps = 24, art = false, culture = false)
    _, tr_off2 = p127_run(2801; steps = 24, art = false, culture = false)
    @test isempty(w_off1.econ.art_domains)
    @test tr_off1.econ_trace.exec_agent == tr_off2.econ_trace.exec_agent
    @test tr_off1.econ_trace.balance == tr_off2.econ_trace.balance

    # 3. On-arm runs cleanly at 120 steps with non-nothing art and culture
    w_on, tr_on = p127_run(2801; steps = 120, art = true, culture = true)
    @test tr_on.art !== nothing
    @test tr_on.art.works > 0
    @test tr_on.art.match_honest > 0.5
    @test tr_on.culture !== nothing
    @test isfinite(tr_on.culture.entropy)
    @test tr_on.culture.monoculture_share < 0.75
end
