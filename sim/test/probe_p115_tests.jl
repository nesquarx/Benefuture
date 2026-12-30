# 8.261 (P115; UW16 step 3.3, S6): what an act teaches comes from the one who does it. The outcome this probe was red on, measured
# before the change: the actors who knew least taught as much an act as those who knew most, and people were lifted above the
# actor, for each learned a random colleague's lead whoever acted.
using BenefutureSim, Test
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P115_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P115_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

function p115_run(seed; everyone::Bool = false, kw...)
    w = Base.invokelatest((args...; k...) -> Base.invokelatest(P115_LH.world, args...; k...), seed;
                          arm = :bf, steps = 120, decisions = 12, pop = true, everyone = everyone, kw...)
    Base.ScopedValues.with(BenefutureSim.POP_DIAG => [:work_log]) do
        run_coupled(w.econ, w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w.unified).econ_trace
    end
end

"Mean understanding given an act by the third of actors who know least, over that of the third who know most; breaches."
function p115_thirds(e)
    log = e.work_log.acts
    actors = sort!(unique([x.actor for x in log]))
    mean_(v) = sum(v) / length(v)
    knows = [mean_([x.known for x in log if x.actor == a]) for a in actors]
    order = actors[sortperm(knows)]
    k = max(1, length(order) ÷ 3)
    given(set) = mean_([x.gain for x in log if x.actor in set])
    (least_over_most = given(order[1:k]) / given(order[(end - k + 1):end]), breaches = sum(x.above for x in log))
end

@timed_testset "Probe: an act teaches what its actor knows (8.261, P115)" begin
    e = p115_run(1301)
    r = p115_thirds(e)
    @test r.breaches == 0                 # no act lifts anyone above what its actor knows
    @test r.least_over_most < 0.5         # an actor who knows least teaches far less than one who knows most
    # what an actor sees when it chooses, votes or reports follows its person, the median actor starting at 1
    @test length(e.actor_scale) == 12 && all(>(0), e.actor_scale) && !allequal(e.actor_scale)
    off = p115_run(1301; actor_skill = false)                    # counterexample: a random colleague's lead
    was = p115_thirds(off)
    @test !hasproperty(off, :actor_scale) && was.breaches > 0 && was.least_over_most > 0.5
    # work teaches whom it taught before, the grown: a child gets what an act builds on, as before, and no new lead of its own
    @test e.work_log.to_children < 1.5 * off.work_log.to_children
end
