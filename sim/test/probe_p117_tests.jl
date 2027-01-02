# 8.72, 8.186, 8.257, 8.261 (P117; UW16 step 3.5): everyone grown can act. The outcome this probe was red on, measured before the
# change: a grown person outside the twelve never acted and never had a child.
using BenefutureSim, Test
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P117_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P117_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

function p117_run(seed; kw...)
    w = Base.invokelatest((args...; k...) -> Base.invokelatest(P117_LH.world, args...; k...), seed;
                          arm = :bf, steps = 120, decisions = 12, pop = true, kw...)
    Base.ScopedValues.with(BenefutureSim.POP_DIAG => [:work_log]) do
        run_coupled(w.econ, w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w.unified).econ_trace
    end
end

@timed_testset "Probe: every grown person can act and have a child (8.261, P117)" begin
    e = p117_run(1301)
    @test length(unique(e.exec_agent)) > 12            # more than the twelve carry out acts
    @test length(unique(x.parent for x in e.pop.parents)) > 12     # and more than twelve cause a birth
    @test e.actor_person.unrostered == 0
    @test e.actor_person.phantom == 0
    @test e.actor_person.minted_joining == 0.0
end
