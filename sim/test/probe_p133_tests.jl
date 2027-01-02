# P133 (UW17 trials, living; 8.277, 8.278): acts no model covers arrive in the living world, and the commons funds trials on them in
# stages. Off by default. What they do to the world is measured in `sim/battery/uw19_trials.jl`; here, that they run and keep their rules.

const P133_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P133_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

function p133_run(seed; steps = 36, kw...)
    w = Base.invokelatest(P133_LH.world, seed; arm = :bf, steps, decisions = 12, kw...)
    w, run_coupled(w.econ, w.gov; seed, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w.unified).econ_trace
end

@testset "P133 acts no model covers, tried in stages in the living world" begin
    w, e = p133_run(3965)
    @test w.econ.trial_arrivals === nothing && w.econ.trials_params === nothing && !hasproperty(e, :uncovered)   # off by default
    sq = Base.invokelatest(P133_LH.world, 3965; arm = :status_quo, steps = 36, decisions = 12, uncovered = true)
    @test sq.econ.trial_arrivals !== nothing && sq.econ.trials_params === nothing    # the acts are the world's, the trials a mechanism

    _, broke = p133_run(3965; uncovered = true)                                      # nothing has been paid into this commons yet
    @test sum(broke.costs) + sum(broke.lane_costs) == 0 && broke.uncovered.commons == 0 && broke.uncovered.short > 0
    # seven years: the legacy funder carries the first months, until models have a record of their own (8.294), and pays nothing into the commons
    _, alone = p133_run(3967; steps = 84, uncovered = true, trials = false)
    w, paid = p133_run(3967; steps = 84, uncovered = true)
    _, flood = p133_run(3967; steps = 84, uncovered = true, flood = 5)
    a, c, f = alone.uncovered, paid.uncovered, flood.uncovered
    hidden(x) = [(y.lift, y.harm, y.born) for y in x.acts if (y.lift, y.harm) != (0.0, 0.0)]
    @test a.commons == 0 && a.short > 0                                              # the gap: proposers too poor to try theirs
    @test c.commons > 0 && c.trial_months > a.trial_months                           # the commons closes it
    @test 0 < c.most <= w.econ.trials_params.all_cap && all(y -> y.drawn <= w.econ.trials_params.one_cap, c.acts)
    @test c.commons <= paid.commons_spent + 1e-9       # every draw is on the commons' books
    @test length(f.acts) > length(c.acts) + 100 && f.most <= w.econ.trials_params.all_cap
    @test hidden(a) == hidden(c) == hidden(f)                                        # the same acts arrive whoever pays
end
