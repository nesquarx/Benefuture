# 8.231 (P95; UW12): the dead are left out; a birth is refused only when care truly does not fit, care being drawn before
# actions; births at the world's rate, ages from the world's age structure, deaths at every age; real falls of the peak are
# recorded with their cause. `BenefutureSim.POP_DIAG => [:dead_seen]` counts the dead as before (diagnosis only).
using BenefutureSim, Test, Random, Statistics
using Base.ScopedValues: with
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

module P95Demography
include(joinpath(@__DIR__, "..", "battery", "demography.jl"))
end

const P95_AGENTS = [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for _ in 1:4]
p95_world(; n = 12, steps = 40, plans = 4, capacity = 1e6, regen = 1.0, kw...) = M3cParams(ToyParams(n = n, steps = steps, plans = plans),
    P95_AGENTS, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, init_steps = 10, transactions = true, budget = true,
    endowment = 1000.0, capacity = capacity, regen = regen, cost_per_touch = 0.05, scarcity_floor = 1.0,
    pop_coupling = true, pop_support = :priced, pop_p_birth = 0.0, pop_p_research = 0.0, pop_lessons = 0, kw...)

# Everyone's lifespan is two steps, so from step 2 on one being is alive (the last is kept).
p95_mortal(steps; kw...) = p95_world(; steps, pop_life_table = [0.0, 1.0], pop_year = 1, pop_birth_window = 1,
    p_hazard = 1.0, hazard_share = 0.5, p_side = 0.5, kw...)

@timed_testset "Probe: the dead are not touched, harmed or credited (8.231, P95)" begin
    for seed in 1:3
        a, b = run_m3c(p95_mortal(3); seed), run_m3c(p95_mortal(40); seed)
        @test b.pop.population_alive == 1
        @test count(i -> a.being_u[i] != b.being_u[i] || a.being_h[i] != b.being_h[i], 1:12) <= 1   # only the living one moves
        late = [b.touched[k] for k in eachindex(b.touched) if b.chosen_step[k] > 2]
        @test maximum(late; init = 0) <= 1                                                          # no work reaches the dead
    end
end

# A flow of 14 a month into a buffer of 100; at most 24 beings ever live (12 dependants), so everyone's care always fits.
p95_covered(; kw...) = p95_world(; steps = 60, plans = 12, capacity = 100.0, regen = 0.14, extraction = :fixed, draw_rule = :per_head, pop_p_birth = 0.3,
    pop_birth_window = 200, pop_max_beings = 24, kw...)

@timed_testset "Probe: no birth is refused while every dependant's care fits (8.231, P95)" begin
    born = 0
    for seed in 1:3
        r = run_m3c(p95_covered(); seed)
        born += r.pop.births
        @test r.pop.support.refused_capacity == 0
    end
    @test born > 0
end

# Twelve dependants, a flow of exactly their care: care comes first and the actions get what is left.
@timed_testset "Probe: care is drawn before actions (8.231, P95)" begin
    for seed in 1:3
        r = run_m3c(p95_world(; steps = 30, capacity = 12.0, extraction = :fixed, pop_lifespan = 100, pop_birth_window = 1000,
                              pop_mixed_start = true); seed)
        @test r.pop.support.support / 0.05 ≈ 12 * 30 rtol = 1e-9   # every unit of care is delivered
        @test isempty(r.chosen_step)                                # nothing is left for actions
    end
end

# COUNTEREXAMPLE: a flow of two units carries two dependants and no more.
@timed_testset "Probe: a birth is refused when care truly does not fit (8.231, P95)" begin
    for seed in 1:3
        r = run_m3c(p95_world(; steps = 40, capacity = 2.0, pop_p_birth = 0.5, pop_birth_window = 200); seed)
        @test r.pop.support.refused_capacity > 0
        @test r.pop.births == 2
    end
end

# The composed world's demography alone: no actions, resources ample.
p95_demography(; steps) = M3cParams(ToyParams(n = 120, steps = steps, plans = 0), P95_AGENTS, [1, 1, 2, 2], trues(4);
    λpos = 0.05, λneg = 0.02, budget = true, endowment = 20.0, capacity = 1e6, regen = 0.05, P95Demography.pop_demography(true)...)

@timed_testset "Probe: the founding population can grow (8.231, P95)" begin
    rs = [run_m3c(p95_demography(; steps = 600); seed) for seed in 1:4]
    @test all(r.pop.population_alive > 144 for r in rs)          # 0.87% a year is about 1.5 times in 50 years
    children = [only(filter(g -> g.grouping == :life_stage && g.group == :child, r.pop.groups[1])).n for r in rs]
    @test 0.24 <= sum(children) / (4 * 120) <= 0.36              # the world's share under 18 is 0.2985
end

# Half of all deaths in the first year of life; founders are dependants (window 100 steps).
p95_frail(; window = 100) = p95_world(; steps = 60, pop_life_table = [10.0; zeros(window); ones(10)], pop_year = 1,
    pop_birth_window = window, pop_mixed_start = true, pop_p_birth = 0.3, pop_max_beings = 48)

@timed_testset "Probe: children die, and their support ends (8.231, P95)" begin
    deaths = 0
    for seed in 1:3
        r = run_m3c(p95_frail(); seed)
        deaths += r.pop.deaths
        x = r.pop.support
        @test x.support / 0.05 <= (12 + r.pop.births) * 60 - r.pop.deaths   # no care is drawn for the dead
        @test x.causer_paid >= -1e-9
    end
    @test deaths > 0
end
