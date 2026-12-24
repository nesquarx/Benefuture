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
    endowment = 1000.0, capacity = capacity, regen = regen, regen_σ = 0.0, cost_per_touch = 0.05, scarcity_floor = 1.0,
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

# COUNTEREXAMPLE: a flow of two units carries two dependants and no more, whatever is in stock.
@timed_testset "Probe: a birth is refused when care truly does not fit (8.231, P95)" begin
    for seed in 1:3
        r = run_m3c(p95_world(; steps = 40, plans = 0, capacity = 10.0, regen = 0.2, extraction = :fixed, pop_p_birth = 0.5,
                              pop_birth_window = 200); seed)
        @test r.pop.support.refused_capacity > 0
        @test r.pop.births == 2
    end
end

# The composed world's demography alone: no actions, resources ample.
p95_demography(; steps) = M3cParams(ToyParams(n = 120, steps = steps, plans = 0), P95_AGENTS, [1, 1, 2, 2], trues(4);
    λpos = 0.05, λneg = 0.02, budget = true, endowment = 20.0, capacity = 1e6, regen = 0.05, P95Demography.pop_demography(true)...)

@timed_testset "Probe: the founding population can grow (8.231, P95)" begin
    rs = [run_m3c(p95_demography(; steps = 600); seed) for seed in 1:4]
    # Over 50 years, 4 seeds together (on the replacement start: 270 births, 330 deaths, 105 alive of 120).
    @test sum(r.pop.births for r in rs) > sum(r.pop.deaths for r in rs)
    @test sum(r.pop.population_alive for r in rs) > 4 * 120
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

# Forty founders of world ages and four agents: who is a parent.
p95_parents(seed) = run_m3c(M3cParams(ToyParams(n = 40, steps = 120, plans = 4), P95_AGENTS, [1, 1, 2, 2], trues(4); λpos = 0.05,
    λneg = 0.02, budget = true, endowment = 20.0, capacity = 1e6, regen = 0.05,
    merge(P95Demography.pop_demography(true), (pop_birth_per_being = 0.02,))...); seed)

@timed_testset "Probe: parents are grown people of childbearing age, not the first few (8.231, P95)" begin
    for seed in 1:3
        r = p95_parents(seed)
        @test r.pop.births > 8
        @test length(unique(x.parent for x in r.pop.parents)) > 8        # not only as many as there are agents, or a few more
        @test all(18 * 12 <= x.age < 50 * 12 for x in r.pop.parents)
    end
end

# COUNTEREXAMPLE: with nobody of childbearing age there is no birth.
@timed_testset "Probe: no parent, no birth (8.231, P95)" begin
    r = run_m3c(p95_world(; steps = 20, pop_p_birth = 0.5, pop_year = 1, pop_birth_window = 1, pop_lifespan = 200, pop_fertile_end = 0), seed = 1)
    old = run_m3c(p95_world(; steps = 20, pop_p_birth = 0.5, pop_year = 1, pop_birth_window = 1000, pop_lifespan = 200, pop_mixed_start = true), seed = 1)
    @test r.pop.births > 0
    @test old.pop.births == 0   # every founder is a child
end

# A birth buffer: actions would use everything, yet the reserve is kept and births go on.
p95_busy(; kw...) = p95_world(; steps = 60, plans = 12, capacity = 100.0, regen = 0.16, extraction = :fixed, draw_rule = :per_head,
    pop_p_birth = 0.3, pop_birth_window = 200, pop_max_beings = 36, kw...)

@timed_testset "Probe: the reserve is kept from the actions, so births go on (8.232, P95)" begin
    for seed in 1:3
        r = run_m3c(p95_busy(); seed)
        @test sum((v.count for (k, v) in r.degraded if occursin("capacity exhausted", k)); init = 0) > 0   # actions want more than is left
        @test r.pop.births >= 8        # a flow of 16 with nothing held back would carry at most 4 dependants with 2.1 months over
        @test r.pop.births <= 16       # care of them all within the flow
    end
end

# An empty stock and a flow of 1.5: one dependant's care fits the flow at once, 2.1 months of it are in stock only after two.
@timed_testset "Probe: a birth waits for the reserve and is admitted once it has filled (8.232, P95)" begin
    w(steps; kw...) = p95_world(; steps, plans = 0, capacity = 100.0, regen = 0.015, stock0 = 0.0, extraction = :fixed, pop_p_birth = 1.0,
        pop_birth_window = 200, kw...)
    for seed in 1:3
        early, late = run_m3c(w(1); seed), run_m3c(w(2); seed)
        @test early.pop.births == 0 && early.pop.support.refused_capacity > 0
        @test late.pop.births == 1
        @test run_m3c(w(1; pop_birth_buffer = 0.0); seed).pop.births == 1     # limiting case: care fits this month, no reserve asked
    end
end

# 8.239: what a child takes. The composed world's founders and flow (60 units a month for 120 people), no actions.
p95_children(; steps = 12, kw...) = M3cParams(ToyParams(n = 120, steps = steps, plans = 0), P95_AGENTS, [1, 1, 2, 2], trues(4); λpos = 0.05,
    λneg = 0.02, budget = true, endowment = 20.0, capacity = 1200.0, regen = 0.05, regen_σ = 0.0, extraction = :fixed, cost_per_touch = 0.05,
    scarcity_floor = 1.0, merge(P95Demography.pop_demography(true), (; kw...))...)
p95_taken(r, steps) = r.pop.support.support / 0.05 / steps          # units of care a month

@timed_testset "Probe: children take a child's share of what people use, not most of it (8.239, P95)" begin
    share = mean(p95_taken(run_m3c(p95_children(); seed), 12) for seed in 1:8) / 60
    @test 0.15 <= share <= 0.25                                     # a fifth: 30% of people, each at 0.4 to 0.9 of an adult's use
end

# Everyone a child of one age, for one month.
@timed_testset "Probe: a child takes more as it grows, and never more than an adult (8.239, P95)" begin
    at(age) = p95_taken(run_m3c(p95_children(; steps = 1, pop_founder_ages = [zeros(age); 1.0], pop_birth_per_being = 0.0); seed = 1), 1) / 120
    infant, pupil, youth = at.((1, 8, 16))
    @test infant < pupil < youth
    @test infant < 0.5                                              # less than the average person's 0.5 units a month
    @test youth <= 0.6                                              # an adult's month in this world is 0.57 units
end

# The scale is checked on figures it was not taken from: the share of a couple's spending that goes to one, two and three children
# (USDA, Expenditures on Children by Families 2015, table 9: its own 26, 39, 49%; six other estimates 21-32, 31-47, 38-57%).
@timed_testset "Probe: the child's share agrees with what families spend (8.239, P95)" begin
    c = mean(P95Demography.NTA_CHILD_SHARE)
    for (kids, own, lo, hi) in ((1, 0.26, 0.21, 0.32), (2, 0.39, 0.31, 0.47), (3, 0.49, 0.38, 0.57))
        x = kids * c / (2 + kids * c)
        @test lo <= x <= hi
        @test abs(x - own) <= 0.04
    end
end
