# 8.133, 8.193, 8.157, L117 (P110; UW16 stage 2): debts bind, with rehabilitation. What an agent can spend is its balance over
# all its currencies; a debtor may still take any act whose own upfront pays its price, keeps what the governed share of its
# earnings leaves, and owes until it has paid; what it owes at death is recorded as unpaid. Red on the code before: an agent
# millions in net debt went on paying for acts from whichever currency was still positive (36 of them in this world), its
# gross positive balance went to the commons at death, and a slanderer that had stopped was priced below 90% of an honest
# agent five years later.
using BenefutureSim, Test, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

# `share = nothing`: the world's default.
p110_switch(on; share = nothing) = hasfield(M3cParams, :debts) ?
    (debts = on ? getfield(BenefutureSim, :DebtParams)(; (share === nothing ? (;) : (share = share,))...) : nothing,) : (;)

# Six agents, one of them (1) the guardian of a domain that does nothing when warned of a catastrophe at month 40: it is billed
# the whole harm, far beyond anything it can earn. Acts are dear (`cost_per_touch`), so many cost more than their own upfront.
function p110_debtor(seed; on = true, share = nothing, steps = 120, n = 6, kw...)
    agents = [DomainAgent([0.6, 0.0, 0.6, 0.0], [0.5, 0.0, 0.5, 0.0], 0.0) for _ in 1:n]
    p = M3cParams(ToyParams(n = 40, steps = steps, plans = 10), agents, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
                  transactions = true, causal_distribution = true, init_steps = 20, budget = true, endowment = 20.0, capacity = 1000.0,
                  regen = 0.05, cost_per_touch = 1.0, repair_efficiency = 0.5, guardians = [1, 0, 0, 0], diligence = fill(0.0, n), p_informed = 1.0,
                  events = [BenefutureSim.shock(:catastrophe; step = 40, size = 20.0, share = 1.0)], p110_switch(on; share = share)..., kw...)
    run_m3c(p; seed = seed)
end
p110_acts(tr, a; from = 41) = filter(x -> x.agent == a && x.step >= from, tr.debt.acts)
# A payment made with money that was not there: beyond the act's own upfront and beyond the payer's balance over all its
# currencies (strict), or beyond what a debtor holds of its own (the share of its earnings it keeps).
p110_overspent(acts) = count(x -> x.price > max(x.net, 0.0) + 1e-9, acts)
p110_beyond_own(acts) = count(x -> x.price > max(x.held, 0.0) + 1e-9, acts)

@timed_testset "Probe: an agent in net debt cannot go on spending, and can still work (8.133, L117, P110)" begin
    all_owed = p110_debtor(1)                                            # the default: everything it earns goes to the debt
    @test all_owed.debt.net[41][1] < -1e5
    @test p110_overspent(all_owed.debt.acts) == 0                        # red before: 36, from whichever currency was positive
    @test count(x -> x.step >= 53, p110_acts(all_owed, 1)) > 0           # not retired: self-paying work stays open
    @test DebtParams().share == 1.0 && all_owed.debt.paid[1] > 0 && all_owed.debt.still_owed[1] > 0.9 * -all_owed.debt.net[41][1]
    for s in 2:3                                                         # by default no act is paid from a net debtor's balance
        @test p110_overspent(p110_debtor(s).debt.acts) == 0
    end
    tr = p110_debtor(1; share = 0.25)                                    # a debtor that keeps three quarters
    @test p110_beyond_own(tr.debt.acts) == 0
    paid_out = sum(x -> max(x.price, 0.0), p110_acts(tr, 1); init = 0.0)
    @test tr.debt.paid[1] > 0 && paid_out <= 3 * tr.debt.paid[1] + 1e-9  # it spends only the three quarters it keeps
    @test tr.debt.still_owed[1] > 0.9 * -tr.debt.net[41][1]              # never written off
    @test sum(tr.debt.charged) ≈ sum(tr.debt.paid) + sum(tr.debt.still_owed) rtol = 1e-12   # every unit is paid or owed
    off = p110_debtor(1; on = false)                                     # counterexample: the build before
    @test p110_overspent(p110_acts(off, 1)) > 10
    # Victims are repaired at once, whatever the debtor can pay: the catastrophe is the last month here.
    @test p110_debtor(1; steps = 40).repaired == p110_debtor(1; steps = 40, on = false).repaired > 0
end

@timed_testset "Probe: at death what is owed is recorded unpaid, and nothing goes to the commons first (8.193, P110)" begin
    tr = p110_debtor(1; deaths = [(80, 1)])
    @test tr.dead[1] && tr.debt.still_owed[1] > 1e5 && tr.dead_to_commons[1] == 0
    @test sum(tr.debt.charged) ≈ sum(tr.debt.paid) + sum(tr.debt.still_owed) rtol = 1e-12
    off = p110_debtor(1; on = false, deaths = [(80, 1)])
    @test off.dead_to_commons[1] > 0                                     # before: the positive part was swept, the debt left standing
end

@timed_testset "Probe: a fork after the bill carries the debt; a fork before it shields what it moved (P110, open)" begin
    after = p110_debtor(1; n = 7, forks = [(60, 1, 7, 0.9)])
    @test after.debt.still_owed[7] > after.debt.still_owed[1] > 0        # the debt moves with the balance
    @test sum(after.debt.charged) ≈ sum(after.debt.paid) + sum(after.debt.still_owed) rtol = 1e-12
    before = p110_debtor(1; n = 7, forks = [(39, 1, 7, 0.9)])
    @test before.debt.still_owed[7] == 0 && before.debt.net[41][7] > 0   # the route stays open: a fork ahead of the bill escapes it
end

@timed_testset "Probe: the rules of a debtor's account (Lean `may_spend_ref`, `debt_month_ref`)" begin
    @test may_spend(5.0, 5.0, -100.0) && !may_spend(1.0, 0.0, -5.0) && may_spend(1.0, 0.0, 1.0)
    r = debt_month(100.0, 0.0, 40.0, 0.25)
    @test (r.owed, r.kept, r.paid, r.charged) == (90.0, 30.0, 10.0, 0.0)
    r = debt_month(0.0, 10.0, -25.0, 0.25)                               # a charge takes what is held, the rest is owed
    @test (r.owed, r.kept, r.charged) == (15.0, 0.0, 15.0)
    # Staying in debt on purpose: whatever it earns, a debtor keeps less than one that owes nothing.
    @test debt_month(1.0, 0.0, 40.0, 0.25).kept < debt_month(0.0, 0.0, 40.0, 0.25).kept
    # Small easy work does not look like rehabilitation: a record is weighed by value, not by count.
    lost, won = 10.0, 10.0
    @test neg_share(won + 100 * 0.001, lost) > 0.99 * neg_share(won, lost)
    @test relevant_count(8, 1.0, 1.0) == 8 && relevant_count(8, 0.5, 1.0) == 4 && relevant_count(8, 0.0, 1.0) == 0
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
# The credence the sixth is quoted against that of agents 2 to 5, months 97 to 120 (37 to 60 months after a stop at month 60):
# `raw`, as quoted; `like`, the same model credence (the honest agents' mean) priced through each one's record.
function p110_price(seeds; kw...)
    logs = [p110_slander(s; kw...) for s in seeds]
    w = [l for log in logs for l in log if 97 <= l.step <= 120]
    ref = mean(l.base for l in w if 2 <= l.agent <= 5)
    of(f, a) = mean(f(l) for l in w if l.agent == a)
    priced(l) = sanction_escrow_credence(ref, l.neg_share, l.proven, l.repeats, 3; growth = 1.0, floor = 0.01)
    ratio(f) = of(f, 6) / mean(of(f, a) for a in 2:5)
    (like = ratio(priced), raw = ratio(l -> l.credence))
end

@timed_testset "Probe: a slanderer that stops is priced as honest again, one that goes on is not (8.157 i, P110)" begin
    stopped, going = p110_price(1:2; until = 60), p110_price(1:2; until = 0)
    println("  slanderer priced against honest: stopped ", round.(Tuple(stopped); digits = 3), ", going on ", round.(Tuple(going); digits = 3), " (like, raw)")
    @test stopped.like >= 0.9 && stopped.raw >= 0.9
    @test going.like < 0.9 && going.raw < 0.9
    @test p110_price(1:2; until = 60, on = false).like < 0.9             # before: the whole record priced it for good
end
