# L93, 8.256 (P111; UW16 stage 2x): a reading of where balances of different currencies are added or one currency pays another's
# charge. Measurement only: with the reading on or off the run is the same bit for bit.
using BenefutureSim, Test
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

# Six agents, two domains, forty months. `endowment` sets whether anyone's currencies ever run short of a cost.
function p111_params(; kw...)
    agents = [DomainAgent([0.6, 0.0, 0.6, 0.0], [0.5, 0.0, 0.5, 0.0], 0.0) for _ in 1:6]
    M3cParams(ToyParams(n = 30, steps = 40, plans = 8), agents, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true,
              causal_distribution = true, init_steps = 10, budget = true, capacity = 1000.0, regen = 0.05, cost_per_touch = 1.0, kw...)
end

function p111_run(seed; kw...)
    log = Any[]
    tr = Base.ScopedValues.with(BenefutureSim.MIX_LOG => log) do
        run_m3c(p111_params(; kw...); seed = seed)
    end
    tr, log
end
p111_at(log, site) = filter(x -> x.site == site, log)

@timed_testset "Probe: mixing currencies is read where it decides and where it does not (L93, P111)" begin
    for seed in 1:2
        # Decides: with nothing held, the gate on the summed balance refuses acts every currency's own price allows.
        _, poor = p111_run(seed; endowment = 0.0)
        g = p111_at(poor, :gate)
        @test !isempty(g) && count(x -> x.differs && x.refused && x.apart_ok, g) > 0
        # Does not: with plenty held, the sum and each currency apart give the same answer.
        _, rich = p111_run(seed; endowment = 1e6)
        @test !isempty(p111_at(rich, :gate)) && !any(x -> x.differs, p111_at(rich, :gate))
        # A supplier is paid in StandCoin for acts priced in domain currencies; with no supplier share there is nothing to read.
        _, sup = p111_run(seed; endowment = 1e3, supplier = 2, supply_share = 0.3)
        s = p111_at(sup, :supplier)
        @test !isempty(s) && sum(x -> x.cross, s) > 0 && all(x -> 0 <= x.beyond <= x.amount + 1e-9, s)
        @test isempty(p111_at(rich, :supplier))
    end
end

@timed_testset "Probe: the reading changes nothing, bit for bit (P111)" begin
    for kw in ((endowment = 0.0,), (endowment = 1e3, supplier = 2, supply_share = 0.3))
        on, log = p111_run(1; kw...)
        off = run_m3c(p111_params(; kw...); seed = 1)
        @test !isempty(log) && repr(on) == repr(off)
    end
end

# The places the living world does not reach, each in the smallest world found that does: the superseded birth escrow, a
# supplier that withholds, and accidents under the capacity cap.
p111_log(p; seed = 1) = (log = Any[]; tr = Base.ScopedValues.with(() -> run_m3c(p; seed = seed), BenefutureSim.MIX_LOG => log); (tr, log))

@timed_testset "Probe: the places the living world does not reach are read too, and change nothing (P111)" begin
    agents = [DomainAgent([0.6, 0.4, 0.5], [0.4, 0.3, 0.3], 0.1) for _ in 1:6]
    escrow = M3cParams(ToyParams(n = 30, steps = 60, plans = 8), agents, [1, 1, 2], trues(3); λpos = 0.05, λneg = 0.02,
        transactions = true, causal_distribution = true, endowment = 20.0, pop_coupling = true, pop_p_birth = 0.05,
        pop_lifespan = 80, pop_p_research = 0.08, pop_lessons = 2, pop_birth_baseline = true, pop_support = :escrow)
    pair = [DomainAgent([k == l ? 0.6 : 0.0 for l in 1:2], [k == l ? 1.0 : 0.0 for l in 1:2], 0.0) for k in repeat(1:2, 3)]
    withheld = M3cParams(ToyParams(n = 30, steps = 60, plans = 6), pair, [1, 1], trues(2); λpos = 0.05, λneg = 0.02, capacity = 300.0,
        regen = 0.2, budget = true, transactions = true, supplier = 1, supply_share = 0.5, withhold = 0.6, advap = true,
        vigilance = 1.0, adv_share = 0.1, adv_floor = 1.0, audit_cost = 1.0)
    four = [DomainAgent([0.6, 0.0, 0.6, 0.0], [0.5, 0.0, 0.5, 0.0], 0.0) for _ in 1:6]
    accidents = M3cParams(ToyParams(n = 30, steps = 60, plans = 8), four, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
        transactions = true, causal_distribution = true, init_steps = 0, guardians = [1, 1, 1, 1], p_informed = 0.0,
        diligence = zeros(6), p_hazard = 0.6, hazard_share = 0.6, hazard_size = 2.0, endowment = 0.5, accident_cap = true)
    seen = Set{Symbol}()
    for (p, sites) in ((escrow, (:debit, :baseline, :birth_escrow)), (withheld, (:supplier, :overpay)), (accidents, (:accident,)))
        on, log = p111_log(p)
        for site in sites
            x = p111_at(log, site)
            println("  ", site, ": visits ", length(x), ", differs ", count(y -> y.differs, x), ", crossing ", round(sum(y -> y.cross, x; init = 0.0); digits = 3))
            isempty(x) || push!(seen, site)
        end
        @test repr(on) == repr(run_m3c(p; seed = 1))
    end
    @test seen == Set([:debit, :baseline, :birth_escrow, :supplier, :overpay, :accident])
end
