# S15, 8.261 (P113; UW16 step 3.1): work in all four domains. The outcome this probe was red on, measured before the change:
# every domain had a guardian and hazards, yet the `:bf` world held no act at all in domains 2 and 4 (acts by domain 21, 0, 34, 0 over two years).
# Read over ten years: with work spread over four domains the score-only start lasts longer (no act in the first two years).
using BenefutureSim, Test
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P113_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P113_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

p113_world(seed; kw...) = Base.invokelatest((args...; k...) -> Base.invokelatest(P113_LH.world, args...; k...), seed;
                                            arm = :bf, steps = 120, decisions = 12, pop = true, kw...)

function p113_acts(w, seed)
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w.unified)
    [count(==(l), tr.econ_trace.true_leaf) for l in 1:4]
end

@timed_testset "Probe: every domain with hazards has work (S15, 8.261, P113)" begin
    w = p113_world(1301)
    acts = p113_acts(w, 1301)
    @test all(>(0), acts)
    @test all(a -> all(>(0), a.skills) && a.focus == fill(0.25, 4), w.econ.agents)
    off = p113_world(1301; four_domains = false)                    # counterexample: the world before
    @test p113_acts(off, 1301)[[2, 4]] == [0, 0]
    on_skills, off_skills = [a.skills for a in w.econ.agents], [a.skills for a in off.econ.agents]
    @test all(x[[1, 3]] == y[[1, 3]] for (x, y) in zip(on_skills, off_skills))   # domains 1 and 3 draw as before
end
