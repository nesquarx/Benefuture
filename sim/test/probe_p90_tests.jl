# 8.216/8.217 (P90; UW3): births carry no upfront escrow; support is priced at zero or below against the expected outcome.
# RED (the code before the change): causers holding no currency cannot post the birth escrow, so no birth happens.
using BenefutureSim, Test, Random, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

# Small world: 2 agents, 12 beings, no income and no endowment (the causers hold nothing), one-to-ten-step dependency.
p90_world(; steps = 60, kw...) = M3cParams(ToyParams(n = 12, steps = steps, plans = 4), [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for _ in 1:2],
    [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, init_steps = steps, endowment = 0.0, pop_coupling = true, pop_p_birth = 0.5,
    pop_birth_window = 10, pop_p_research = 0.0, pop_lessons = 0, pop_max_beings = 40, kw...)

@timed_testset "Probe: a causer holding nothing can still cause a birth (8.216, P90)" begin
    rs = [run_m3c(p90_world(); seed).pop for seed in 1:3]
    @test all(r.births > 0 for r in rs)
end
