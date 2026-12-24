# 8.222 / 8.221 (UW6): renewable resources with a moving extraction rate, draws classed by output, no draw for the dead,
# admission against the whole expected draw, paired streams. Each set asserts the outcome; the baseline it is red against is the
# build before these rules (recorded per set).
using BenefutureSim, Test, Random, Statistics
using Base.ScopedValues: with
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

p93_world(; births = false, capacity = 120.0, lifespan = 0, extra...) = M3cParams(ToyParams(n = 12, steps = 120, plans = 4),
    [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for _ in 1:4], [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, init_steps = 10,
    budget = true, transactions = true, endowment = 20.0, capacity = capacity, regen = 0.05, cost_per_touch = 0.05,
    pop_coupling = true, pop_support = :priced, pop_birth_window = 200, pop_p_birth = births ? 0.2 : 0.0, pop_p_research = 0.0,
    pop_lessons = 0, pop_max_beings = 36, pop_lifespan = lifespan, extra...)
function p93_run(seed; off = Symbol[], kw...)
    tr = with(() -> run_m3c(p93_world(; kw...); seed), BenefutureSim.POP_DIAG => off)
    (refused = sum(v.count for (k, v) in tr.degraded if occursin("capacity exhausted", k); init = 0),
     born = tr.pop.births, alive = tr.pop.population_alive, adults = tr.being_u[1:12])
end
# A pre-rule world, pinned by name: fixed stock and regeneration, every covered head drawn, births admitted on care units only.
const P93_OLD = (extraction = :fixed, draw_rule = :per_head, birth_admit = :care_units)

# Red before the rules: 36 and 42 refusals whether 12 or 1 beings were alive (the dead still drew).
@timed_testset "Probe: the dead draw nothing (8.221, P93)" begin
    for seed in 1:2
        all_live = p93_run(seed; capacity = 60.0, P93_OLD...)
        died = p93_run(seed; capacity = 60.0, lifespan = 60, P93_OLD...)
        @test all_live.refused > 0 && died.alive < 12
        @test died.refused < all_live.refused
        # COUNTEREXAMPLE: restoring the draw on the dead restores the refusals.
        @test p93_run(seed; capacity = 60.0, lifespan = 60, off = [:dead], P93_OLD...).refused == all_live.refused
    end
end

# Red before the rules: 36 and 42 refusals in a 60-unit world, the stock never growing with the civilization. (Growth at the
# sourced pace alone, with every head drawn, does not reduce them: 43 and 40; the draw by output does.)
@timed_testset "Probe: a shared output draws once and supply follows the civilization (8.222, P94)" begin
    for (seed, before) in zip(1:2, (36, 42))
        now = p93_run(seed; capacity = 60.0)
        @test now.refused <= before ÷ 2
        # COUNTEREXAMPLE: elasticities of zero are the fixed rate, bit for bit.
        a = p93_run(seed; capacity = 60.0, extract_e_work = 0.0, extract_e_under = 0.0)
        b = p93_run(seed; capacity = 60.0, extraction = :fixed)
        @test a == b
    end
end

# Red before the rules: at 120 units, 14 and 9 births admitted while 137 and 63 funded actions were refused. The admission
# reads the mean draw so far, so later bursts can still be refused: 0 and 7 now (cut at least five-fold), not always none.
@timed_testset "Probe: a birth is admitted only if its whole draw fits (8.221, P95)" begin
    for seed in 1:2
        born = p93_run(seed; births = true)
        @test born.born > 0 && born.refused * 5 <= p93_run(seed; births = true, P93_OLD...).refused
        # COUNTEREXAMPLE: admitting on care units alone lets births outrun the flow.
        @test p93_run(seed; births = true, birth_admit = :care_units, extraction = :fixed, draw_rule = :per_head).refused > 0
        # Where the flow is ample, births are still admitted.
        @test p93_run(seed; births = true, capacity = 2000.0).born > 0
    end
end

# Red before the rules: with every route from a newcomer off, the founders' levels still differ (the Shapley stream was keyed on
# the being count and replaced the side-effect stream).
@timed_testset "Probe: founders keep their draws whoever else exists (8.221, P96)" begin
    routes = [:plan, :screen, :teach, :support, :care, :hazard, :gov]
    extra = (causal_distribution = true, p_side = 0.5, side_share = 0.2, p_new_model = 0.3, capacity = 1e6)
    for seed in 1:3
        none = p93_run(seed; extra...)
        born = p93_run(seed; births = true, off = routes, extra...)
        @test born.born > 0 && born.adults == none.adults
    end
end

# Red on the first build of the rate: in the 120-unit world it reached several times the founding rate within the run, a growth
# the data it was fitted from never show (world extraction about 2.3% a year, 0.0019 a month).
@timed_testset "Probe: the extraction rate moves no faster than the sourced pace (8.222, P97)" begin
    for seed in 1:2
        tr = run_m3c(p93_world(); seed)
        @test 1 < tr.extraction_rate <= (1 + 0.0019)^120 + 1e-9
        # COUNTEREXAMPLE: with no bound on the pace the rate jumps to its target.
        @test run_m3c(p93_world(; extract_speed = Inf); seed).extraction_rate > (1 + 0.0019)^120
    end
end
