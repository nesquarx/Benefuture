# 8.254, 8.261 (P116; UW16 step 3.4b): the actor learns from those it works with. The outcome this probe was red on, measured
# before the change: an actor who had worked with those who know more learned nothing from it.
using BenefutureSim, Test
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P116_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P116_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

function p116_run(seed; kw...)
    w = Base.invokelatest((args...; k...) -> Base.invokelatest(P116_LH.world, args...; k...), seed;
                          arm = :bf, steps = 120, decisions = 12, pop = true, kw...)
    Base.ScopedValues.with(BenefutureSim.POP_DIAG => [:work_log]) do
        run_coupled(w.econ, w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w.unified).econ_trace
    end
end

@timed_testset "Probe: an actor learns from those it worked with, never above them (8.261, P116)" begin
    w = p116_run(1301).work_log.worked
    @test w.acts > 0 && w.learned > 0     # worked with those who know more, it picks some of it up
    @test w.above == 0                    # and nothing beyond them
    off = p116_run(1301; own_work = false).work_log.worked       # counterexample: the world before
    @test off.acts > 0 && off.learned == 0
end
