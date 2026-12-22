# P88 (UW2, 8.213): the living population does not empty. The demography of the unified `:bf` world (every `pop_` field of
# `world(1; pop = true)`) in a small world: 12 agents, 60 beings, 480 steps (40 years at one step a month). Twice the old
# 240-step lifespan, so a demography that is off the clock shows as an empty world.
@testset "Probe P88: the living population holds its headcount over 40 years (UW2, 8.213)" begin
    lh = Module()
    withenv("BF_WORLD_ONLY" => "1") do
        Base.include(lh, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
    end
    econ = Base.invokelatest((args...; kw...) -> Base.invokelatest(lh.world, args...; kw...), 1; arm = :bf, steps = 120, decisions = 60, pop = true).econ
    demography = (; (f => getfield(econ, f) for f in fieldnames(M3cParams) if startswith(string(f), "pop_"))...)
    ag = [DomainAgent([0.6, 0.4, 0.5], [0.4, 0.3, 0.3], 0.1) for _ in 1:12]
    rs = [run_m3c(M3cParams(ToyParams(n = 60, steps = 480, plans = 8), ag, [1, 1, 2], trues(3); λpos = 0.05, λneg = 0.02,
                            transactions = true, causal_distribution = true, endowment = 20.0, demography...); seed = s) for s in 1:1]   # one seed: the old demography emptied all of seeds 1:3
    alive = [r.pop.population_alive for r in rs]
    @info "P88 beings alive at step 480 (start 60)" alive births = [r.pop.births for r in rs] deaths = [r.pop.deaths for r in rs]
    @test all(30 .<= alive .<= 120)
end

# A plan drawn before a birth reaches only those then alive: the composed world runs through births with plans still queued
# (seed 120 stopped at step 44 with a length mismatch).
@testset "Probe P88: a birth does not strand a queued plan (UW2, 8.213)" begin
    lh = Module()
    withenv("BF_WORLD_ONLY" => "1") do
        Base.include(lh, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
    end
    w = Base.invokelatest((args...; kw...) -> Base.invokelatest(lh.world, args...; kw...), 120; arm = :bf, steps = 120, decisions = 60, pop = true)
    r = try
        run_coupled(w.econ, w.gov; seed = 120, epoch = 24, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
    catch e
        e
    end
    @test !(r isa Exception)
end
