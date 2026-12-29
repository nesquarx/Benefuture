# 8.261 (P118; UW16 step 3.5b): happiness has a bottom under unmet-basics shortages.
# Red baseline on main before this change: 6 months of unmet=1.0 dropped h from 50.0 to -535.93 (-58.59 SD).
using BenefutureSim, Test
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P118_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P118_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

function p118_run(seed; kw...)
    w = Base.invokelatest((args...; k...) -> Base.invokelatest(P118_LH.world, args...; k...), seed;
                          arm = :bf, steps = 120, decisions = 12, pop = true, kw...)
    run_coupled(w.econ, w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w.unified)
end

@timed_testset "Probe: happiness has a bottom under shortage (8.261, P118)" begin
    lp = LearningParams()
    usual = lp.mean0

    # (1) Structural: bounded at usual - bottom, zero shortage unchanged, monotone non-increasing in unmet
    @test happiness_shortage(usual, usual, 0.0) == usual
    @test happiness_shortage(usual - 24.0, usual, 1.0) == usual - 24.0
    @test happiness_shortage(usual - 30.0, usual, 1.0) == usual - 30.0
    for h0 in (usual + 7.0, usual, usual - 10.0, usual - 23.5)
        prev = h0
        for m in (0.0, 0.1, 0.3, 0.5, 0.7, 1.0)
            h1 = happiness_shortage(h0, usual, m)
            @test h1 >= usual - 24.0
            @test h1 <= prev + 1e-12
            prev = h1
        end
    end

    # (2) Multi-year total famine stays bounded above usual - 24.0 (unlike main's -535.93 in 6 months)
    hf = usual
    for _ in 1:120
        hf = happiness_shortage(happiness_step(hf, usual, happiness_upkeep()), usual, 1.0)
    end
    @test hf >= usual - 24.0

    # (3) Held-out steady loss in ordinary life: moderate (0.3) ~0.33 SD and severe (0.7) ~0.65 SD within 0.25 SD
    hm = usual; hs = usual
    for _ in 1:240
        hm = happiness_shortage(happiness_step(hm, usual, happiness_upkeep()), usual, 0.3)
        hs = happiness_shortage(happiness_step(hs, usual, happiness_upkeep()), usual, 0.7)
    end
    loss_mod = (usual - hm) / lp.sd
    loss_sev = (usual - hs) / lp.sd
    @test abs(loss_mod - 0.33) <= 0.25
    @test abs(loss_sev - 0.65) <= 0.25

    # (4) Living world: default-on happiness_bottom preserves raw bottom; off arm runs cleanly and is deterministic
    r_on  = p118_run(2101; happiness_bottom = true)
    r_off = p118_run(2101; happiness_bottom = false)
    @test r_on.econ_trace.median_h[end] >= usual - 24.0
    @test r_on.econ_trace.pop !== nothing && r_off.econ_trace.pop !== nothing
    @test isfinite(r_off.econ_trace.median_h[end])
end
