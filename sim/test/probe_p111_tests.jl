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
