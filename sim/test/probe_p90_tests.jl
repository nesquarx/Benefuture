# 8.216/8.217 (P90; UW3): births carry no upfront escrow; support is priced at zero or below against the expected outcome.
# RED (the code before the change): causers holding no currency cannot post the birth escrow, so no birth happens.
using BenefutureSim, Test, Random, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

# Small world: 2 agents, 12 beings, no income and no endowment (the causers hold nothing), one-to-ten-step dependency.
p90_world(; steps = 60, kw...) = M3cParams(ToyParams(n = 12, steps = steps, plans = 4), [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for _ in 1:2],
    [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, init_steps = steps, endowment = 0.0, pop_coupling = true, pop_p_birth = 0.5,
    pop_birth_window = 10, pop_p_research = 0.0, pop_lessons = 0, pop_max_beings = 40, kw...)

@timed_testset "Probe: a causer holding nothing can still cause a birth (8.216, P90)" begin
    rs = [run_m3c(p90_world(; pop_support = :priced); seed).pop for seed in 1:3]
    @test all(r.births > 0 && r.refused_money == 0 for r in rs)
    # COUNTEREXAMPLE: the upfront escrow refuses every birth of a causer holding nothing.
    old = [run_m3c(p90_world(; pop_support = :escrow); seed).pop for seed in 1:3]   # the superseded escrow reading, named (default :priced, 8.216)
    @test all(r.births == 0 && r.refused_money > 0 for r in old)
end

p90_long(; kw...) = p90_world(; steps = 300, pop_support = :priced, pop_year = 2, pop_lifespan = 80, pop_max_beings = 60, kw...)
p90_runs(; seeds = 1:3, kw...) = [run_m3c(p90_long(; kw...); seed) for seed in seeds]
p90_balance(tr) = sum(tr.balance) + sum(tr.reinvested) - tr.endowed - sum(tr.supply; init = 0.0) - sum(tr.lane_supply; init = 0.0) -
                  tr.pop.support.minted + tr.pop.support.burned

@timed_testset "Probe: births with no upfront escrow, priced on conduct and settled in stages (8.216, P90)" begin
    adequate = p90_runs(; pop_care = [1.0, 1.0], pop_care_meas_σ = 0.0)
    poor = p90_runs(; pop_care = [1.0, 0.3])
    extra = p90_runs(; pop_care = [1.0, 1.4])
    # ACCEPTANCE: support is priced at zero to an adequate causer, its suppliers paid; the books balance.
    for tr in adequate
        x = tr.pop.support
        @test x.causer_paid == 0 && x.conduct_loss == 0 && all(==(0), x.agent_net) && x.support > 0 && x.refused_money == 0
    end
    @test all(abs(p90_balance(tr)) < 1e-6 for tr in vcat(adequate, poor, extra))
    # No profit from births as such: with no conduct, neither the good outcomes nor the unattributed shortfalls reach the causer.
    @test all(tr.pop.births > 100 && tr.pop.support.gap > 0 && tr.pop.support.surplus_unattributed > 0 for tr in adequate)
    # ACCEPTANCE: a poor-care causer's effect is established, it alone is charged and its harm is booked negative.
    # Its record prices its care and bars no birth (8.229, which narrows the limit of 8.216).
    for tr in poor
        x = tr.pop.support
        @test x.care_known && x.care_slope < 0 && x.causer_paid > 0 && x.conduct_loss > 0
        # The good carer is charged next to nothing: at z = 2 one good child in many is read as poorly cared for by chance (1 seed of 20,
        # 0.2 against the poor carer's 41).
        @test x.agent_net[2] < 0 && x.care_loss[2] > 0 && x.care_loss[1] <= 0.02 * x.care_loss[2] && x.agent_net[1] >= 0.02 * x.agent_net[2]
        @test x.refused_choice == 0 && x.agent_births[2] > 0.5 * x.agent_births[1]
    end
    # ACCEPTANCE: care beyond need earns, positive, tallied apart from any harm.
    @test all(tr.pop.support.conduct_gain > 0 && tr.pop.support.agent_net[2] > 0 && tr.pop.support.conduct_loss == 0 for tr in extra)
    # THE CHILD'S OWN MAKEUP: its earnings rise with the spread of innate makeup (what models miss about a child is not told apart from it).
    earned(σ) = mean(tr.pop.support.earned / tr.pop.support.expected for tr in p90_runs(; pop_care = [1.0, 1.0], pop_care_meas_σ = 0.0, pop_makeup_σ = σ))
    @test earned(3.0) > 2 * earned(0.0)
    # PHYSICAL LIMIT: with few care units a birth waits for them, whatever anyone holds.
    @test all(tr.pop.support.refused_capacity > 0 && tr.pop.births < adequate[1].pop.births / 2 for tr in p90_runs(; capacity = 8.0, regen = 0.2))
    # COUNTEREXAMPLE (optimism): an overstating pool is scored down on settled stages, and nobody is paid for the overstatement.
    # Read against the unbiased pool on the same seed (20 seeds: 0.046 to 0.059 below it).
    share(x) = x.pool[1] / x.pool[2]
    for (tr, honest) in zip(p90_runs(; pop_care = [1.0, 1.0], pop_care_meas_σ = 0.0, pop_pred_bias = 5.0), adequate)
        x = tr.pop.support
        @test share(x) < share(honest.pop.support) - 0.03 && all(==(0), x.agent_net) && x.causer_paid == 0
    end
end
