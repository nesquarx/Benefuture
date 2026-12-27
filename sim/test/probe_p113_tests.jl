# S15, 8.261 (P113; UW16 step 3.1): work in all four domains. The outcome this probe was red on, measured before the change:
# every domain had a guardian and hazards, yet two years of the `:bf` world held no act at all in domains 2 and 4.
using BenefutureSim, Test
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P113_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P113_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

p113_world(seed; kw...) = Base.invokelatest((args...; k...) -> Base.invokelatest(P113_LH.world, args...; k...), seed;
                                            arm = :bf, steps = 24, decisions = 12, pop = true, kw...)

function p113_acts(w, seed)
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w.unified)
    [count(==(l), tr.econ_trace.true_leaf) for l in 1:4]
end

@timed_testset "Probe: every domain with hazards has work (S15, 8.261, P113)" begin
    acts = p113_acts(p113_world(1301), 1301)
    @test all(>(0), acts)
end
