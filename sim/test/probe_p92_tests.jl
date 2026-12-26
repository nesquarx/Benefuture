# 8.221 (P92; UW5, diagnosis): births lower the adults' levels because newcomers draw on the one physical resource stock, both
# through actions that cover them and through their care units, so funded work is refused for lack of capacity.
# Shown on the pre-8.222 rules (fixed stock, every covered head drawn, births admitted on care units), pinned by name;
# the switches (`BenefutureSim.POP_DIAG`, default empty) are diagnostic only.
using BenefutureSim, Test, Random, Statistics
using Base.ScopedValues: with
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

# 4 agents, 12 founders (all grown, so `being_u[1:12]` are the same adults in every arm), a stock of `capacity` units.
p92_world(; births, capacity = 120.0) = M3cParams(ToyParams(n = 12, steps = 120, plans = 4),
    [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for _ in 1:4], [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, init_steps = 10,
    budget = true, transactions = true, endowment = 20.0, capacity = capacity, regen = 0.05, cost_per_touch = 0.05,
    pop_coupling = true, pop_support = :priced, pop_birth_window = 200, pop_p_birth = births ? 0.2 : 0.0, pop_p_research = 0.0,
    pop_lessons = 0, pop_max_beings = 36, extraction = :fixed, draw_rule = :per_head, pop_birth_buffer = 0.0)
function p92_run(seed; births, off = Symbol[], capacity = 120.0)
    tr = with(() -> run_m3c(p92_world(; births, capacity); seed), BenefutureSim.POP_DIAG => off)
    (adults = tr.being_u[1:12], u = mean(tr.being_u[1:12]), born = tr.pop.births,
     refused = sum(v.count for (k, v) in tr.degraded if occursin("capacity exhausted", k); init = 0))
end
const P92_ALL = [:plan, :screen, :teach, :support, :care, :hazard, :gov]

@timed_testset "Probe: newcomers' resource draw refuses the adults' work (8.221, P92)" begin
    short = 0
    for seed in 1:5
        none = p92_run(seed; births = false)
        born = p92_run(seed; births = true, off = Symbol[])
        free = p92_run(seed; births = true, off = [:draw, :support])
        @test born.born > 0 && born.u < none.u          # the undesired outcome on the current rules
        @test none.refused == 0
        short += born.refused > 0                       # funded work is refused for lack of capacity
        @test free.u > born.u && free.refused == 0      # newcomers drawing nothing: the adults recover
        # COUNTEREXAMPLE: where the stock cannot run out, the draw is not a route.
        a = p92_run(seed; births = true, off = [:pair], capacity = 1e6)
        b = p92_run(seed; births = true, off = [:draw, :support, :pair], capacity = 1e6)
        @test a.adults == b.adults
    end
    @test short >= 3                                    # 18 of seeds 1 to 20; elsewhere the price stops the work first
end

@timed_testset "Probe: every route off, births change nothing for the adults (8.221, P92)" begin
    for seed in 1:3
        none, gone = p92_run(seed; births = false), p92_run(seed; births = true, off = P92_ALL)
        @test gone.born > 0 && gone.adults == none.adults
    end
end
