# 8.218 (P91; UW4): a founder below maturity holds what a being of its age holds, on the development path newborns follow;
# floors and medians per privilege group are a tracked output.
# RED (the code before the change): child founders held exactly the adults' levels (ratio 1.0, seeds 1 to 3).
using BenefutureSim, Test, Random, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

# 2 agents, 12 beings. Without a life table founders' ages run 1 to `life ÷ 2`: under maturity 10 (`life = 16`: ages 1 to 8),
# or, for the levels testset, very young under maturity 100 (`life = 40`: ages 1 to 20).
p91_world(; steps = 2, life = 16, window = 10, kw...) = M3cParams(ToyParams(n = 12, steps = steps, plans = 4),
    [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for _ in 1:2], [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
    init_steps = steps, pop_coupling = true, pop_support = :priced, pop_birth_window = window, pop_lifespan = life,
    pop_p_birth = 0.0, pop_p_research = 0.0, pop_lessons = 0, kw...)
p91_pop(seed; kw...) = run_m3c(p91_world(; kw...); seed)
# Founder levels right at the start: the tracked groups of the first record.
p91_stage(tr, stage; at = 1) = only(g for g in tr.pop.groups[at] if g.grouping == :life_stage && g.group == stage)

@timed_testset "Probe: a child founder holds a child's levels (8.218, P91)" begin
    for seed in 1:3
        adults = p91_pop(seed; life = 0, window = 100).being_u          # every founder at maturity
        new = p91_pop(seed; life = 40, window = 100, pop_mixed_start = true)
        old = p91_pop(seed; life = 40, window = 100)
        @test mean(new.being_u) < 0.5 * mean(adults)      # ACCEPTANCE: children hold a part of the adults' levels
        # COUNTEREXAMPLE (the start before 8.218): the same children hold the adults' levels.
        @test mean(old.being_u) ≈ mean(adults)
        @test all(g -> g.group == :child, filter(g -> g.grouping == :life_stage, new.pop.groups[1]))
    end
end

@timed_testset "Probe: child founders are dependants like any child (P91)" begin
    tr = p91_pop(1; steps = 30, pop_mixed_start = true)
    x = tr.pop.support
    @test x.support > 0 && x.stages > 0                    # support drawn, stages settled against their causers
    @test tr.pop.settled > 0 && tr.pop.births == 0         # founders graduate; nobody was born
    @test tr.pop.deaths > 0                                # old age still kills
end

@timed_testset "Probe: the path is the newborn's: at age zero a founder is a newborn (P91)" begin
    a = p91_pop(1; steps = 1, life = 40, window = 100, pop_mixed_start = true)
    held = p91_stage(a, :child)
    @test held.held_floor_u < held.floor_u                 # a dependant reads at least its predicted mature level, holds less
end

@timed_testset "Probe: groups are tracked, partition the living and leave the run unchanged (8.218, P91)" begin
    tr = p91_pop(1; steps = 20, pop_mixed_start = true)
    for rec in tr.pop.groups, name in keys(BenefutureSim.PRIVILEGE_GROUPINGS)
        gs = filter(g -> g.grouping == name, rec)
        @test sum(g.n for g in gs) >= 1 && all(g -> g.floor_u <= g.median_u && g.floor_h <= g.median_h, gs)
    end
    @test length(tr.pop.groups) == length(tr.floor_u)
    # A group's readings are the gate's readings: the whole population's floor is never below the lowest group floor.
    last_ = tr.pop.groups[end]
    @test tr.floor_u[end] >= minimum(g.floor_u for g in last_ if g.grouping == :life_stage) - 1e-9
    # a different grouping set is a one-line change
    two = BenefutureSim.group_floors([(x = 1,), (x = 2,)], [1.0, 2.0], [1.0, 2.0], [1.0, 2.0], [1.0, 2.0], 0.1; groupings = (x = m -> Symbol(:v, m.x),))
    @test [g.group for g in two] == [:v1, :v2]
end

@timed_testset "Probe: a mixed-age start needs priced support (P91)" begin
    @test_throws Exception p91_world(; pop_support = :escrow, pop_mixed_start = true)
end
