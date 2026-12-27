# 8.257, 8.259, L93 (P110; UW16 stage 2b): debts stay in their own domain. A negative balance closes what must be paid there, is
# met by what is earned there and touches nothing else: no payment is made or refused in one currency because of another. Old
# marks fade when read for pricing (8.157 i). Red on main: a gate on the sum of positive balances refused acts that every
# currency's own price allowed (166 to 544 of them a run with nothing held), so a debtor with nothing in other currencies never
# worked again, and a slanderer that had stopped stayed priced below 90% of an honest agent five years later.
using BenefutureSim, Test, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

p110_switch(on) = hasfield(M3cParams, :currencies_apart) ? (currencies_apart = on,) : (;)

# Six agents, one of them (1) the guardian of a domain that does nothing when warned of a catastrophe at month 40: it is billed
# the whole harm in the domains harmed, far beyond anything it can earn.
function p110_params(; endowment = 0.0, on = true, steps = 120, kw...)
    agents = [DomainAgent([0.6, 0.0, 0.6, 0.0], [0.5, 0.0, 0.5, 0.0], 0.0) for _ in 1:6]
    M3cParams(ToyParams(n = 40, steps = steps, plans = 10), agents, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
              transactions = true, causal_distribution = true, init_steps = 20, budget = true, endowment = endowment, capacity = 1000.0,
              regen = 0.05, cost_per_touch = 1.0, repair_efficiency = 0.5, guardians = [1, 0, 0, 0], diligence = fill(0.0, 6), p_informed = 1.0,
              events = [BenefutureSim.shock(:catastrophe; step = 40, size = 20.0, share = 1.0)], p110_switch(on)..., kw...)
end
p110_run(seed; kw...) = (log = Any[]; tr = Base.ScopedValues.with(() -> run_m3c(p110_params(; kw...); seed = seed), BenefutureSim.MIX_LOG => log); (tr, log))
p110_paid(log) = filter(x -> x.site == :paid, log)
# A payment beyond what is held of the currency it is made in (a negative balance holds nothing).
p110_short(x) = any(c -> x.price[c] > 0 && x.price[c] > max(x.held[c], 0.0) + 1e-9, eachindex(x.price))
p110_refused_for_another(log) = count(x -> x.site == :gate && x.refused && x.apart_ok, log)

@timed_testset "Probe: no payment is made or refused in one currency because of another (L93, 8.259, P110)" begin
    for seed in 1:3, endowment in (0.0, 1.0)
        _, log = p110_run(seed; endowment = endowment)
        @test p110_refused_for_another(log) == 0                          # red on main: 1 to 544
        @test !isempty(p110_paid(log)) && !any(p110_short, p110_paid(log))  # nothing paid from what is not held of that currency
    end
end

# A catastrophe small enough (size 0.5) leaves a debt its guardian can pay; one of size 20 leaves millions.
p110_small = [BenefutureSim.shock(:catastrophe; step = 40, size = 0.5, share = 1.0)]
p110_guardian(log) = filter(x -> x.agent == 1 && x.step > 40 && x.kind != :pledge, p110_paid(log))

@timed_testset "Probe: a debtor works off its debt in its own domain, with nothing held elsewhere (8.257, P110)" begin
    for seed in (1, 3, 4)                                                 # the seeds of 1 to 6 that leave a debt
        _, log = p110_run(seed; events = p110_small)
        mine = p110_guardian(log)
        @test !isempty(mine)                                              # red on main: none
        isempty(mine) && continue
        c = argmin(mine[1].held)
        @test mine[1].held[c] < -10 && mine[end].held[c] >= 0             # worked off
        @test count(x -> x.price[c] != 0, mine) > 0                       # by work in that very domain
        @test isempty(p110_guardian(p110_run(seed; events = p110_small, on = false)[2]))
    end
end

@timed_testset "Probe: a debt of millions closes its own domain at most, and is never written off (8.193, P110)" begin
    for seed in (1, 3)
        tr, log = p110_run(seed)
        mine = p110_guardian(log)
        @test !isempty(mine)                                              # red on main: none
        isempty(mine) && continue
        c = argmin(mine[1].held)
        @test mine[1].held[c] < -1e5 && tr.balance[1, c] < -1e5
        @test count(x -> any(d -> d != c && x.price[d] != 0, eachindex(x.price)), mine) > 0
        println("  seed ", seed, ": acts after a bill of millions ", length(mine), ", quoted in the billed domain ", count(x -> x.price[c] != 0, mine))
    end
end

# Six agents; the sixth reports at random (a slanderer), to month `until` (0: all along).
function p110_slander(seed; until, on = true, steps = 120)
    agents = [DomainAgent([0.6, 0.6], [0.5, 0.5], 0.0) for _ in 1:6]
    p = M3cParams(ToyParams(n = 30, steps = steps, plans = 8), agents, [1, 1], trues(2); λpos = 0.05, λneg = 0.02, transactions = true,
                  causal_distribution = true, endowment = 500.0, init_steps = 10, frivolous = [0.0, 0.0, 0.0, 0.0, 0.0, 0.8],
                  slander = [0, 0, 0, 0, 0, 1], advap = true, frivolous_until = until, p110_switch(on)...)
    log = Any[]
    Base.ScopedValues.with(BenefutureSim.QUOTE_LOG => log) do
        run_m3c(p; seed = seed)
    end
    log
end
# The sixth's price against that of agents 2 to 5, months 97 to 120 (37 to 60 months after a stop at month 60): the honest
# agents' mean model credence, priced through each one's record (the measure fixed in COORDINATION before the run).
function p110_price(seeds; kw...)
    w = [l for s in seeds for l in p110_slander(s; kw...) if 97 <= l.step <= 120]
    ref = mean(l.base for l in w if 2 <= l.agent <= 5)
    priced(l) = sanction_escrow_credence(ref, l.neg_share, l.proven, l.repeats, 3; growth = 1.0, floor = 0.01)
    of(a) = mean(priced(l) for l in w if l.agent == a)
    of(6) / mean(of(a) for a in 2:5)
end

@timed_testset "Probe: a slanderer that stops is priced as honest again, one that goes on is not (8.157 i, P110)" begin
    seeds = 21:28
    stopped, going, before = p110_price(seeds; until = 60), p110_price(seeds; until = 0), p110_price(seeds; until = 60, on = false)
    println("  slanderer priced against honest: stopped ", round(stopped; digits = 3), ", going on ", round(going; digits = 3), ", stopped on main ", round(before; digits = 3))
    @test stopped >= 0.9                                                  # red on main
    @test going < 0.9
end
