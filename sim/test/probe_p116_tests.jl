# 8.253 item 2, 8.254, 8.261 (P116; UW16 step 3.4): own work teaches and keeps. The outcome this probe was red on, measured before
# the change: of what was still open to forgetting, a person in a month with no act and no lesson lost the same share as one who
# acted, taught or was taught, for half of everyone's learning counted as in use whatever they did.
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

"Share of the learning open to forgetting that the grown lost, in the months the records show them idle, and in the others."
function p116_lost(e)
    u = e.work_log.use
    (idle = u.forgot[1] / u.open[1], busy = u.forgot[2] / u.open[2], idle_months = u.months[1], busy_months = u.months[2])
end

@timed_testset "Probe: an idle person forgets more than one who works (8.253, 8.261, P116)" begin
    r = p116_lost(p116_run(1301))
    @test r.idle_months > 0 && r.busy_months > 0
    @test r.idle > 0 && r.busy < r.idle / 2      # what is used is held: the idle lose, those at work or taught do not
end

@timed_testset "Probe: the actor learns from those it works with, and no work raises the peak (8.261, P116)" begin
    log = p116_run(1301).work_log
    @test log.own_gain > 0 && log.own_above == 0 && log.peak_raised == 0
    @test sum(x.above for x in log.acts) == 0
    off = p116_run(1301; own_work = false).work_log         # counterexample: half of everyone's learning in use, no own learning
    @test off.own_gain == 0 && off.use.forgot[2] / off.use.open[2] > 0.5 * off.use.forgot[1] / off.use.open[1]
end
