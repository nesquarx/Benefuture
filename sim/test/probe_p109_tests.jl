# 8.253 (P109; UW16 stage 1b): the body in the living world. The outcomes this probe was red on, measured before the wiring:
# over two years of the `:bf` world no being, old or young, ever held less understanding than the month before (nothing is
# forgotten and nothing ages), and a famine killed nobody: deaths were the life table's and the disasters' alone.
using BenefutureSim, Test
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P109_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P109_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

p109_with(p::M3cParams, kw) = M3cParams((haskey(kw, f) ? kw[f] : getfield(p, f) for f in fieldnames(M3cParams))...)

function p109_run(seed; steps = 24, morality = true, change...)
    w = Base.invokelatest((args...; k...) -> Base.invokelatest(P109_LH.world, args...; k...), seed;
                          arm = :bf, steps = steps, decisions = 12, pop = true, morality = morality)
    log = Any[]
    tr = run_coupled(p109_with(w.econ, merge((privilege_log = log,), values(change))), w.gov; seed = seed, epoch = min(24, steps),
                     coupled = true, m5_decisions = 12, continuous = true, unified = w.unified)
    (econ = tr.econ_trace, log = log)
end

# Losses far above the sourced record, so that basics are very short for many months.
const P109_FAMINE = LivingSupply(basics = 1.0, params = SupplyParams(places = 1, audit_rate = 0.0, society_rate = 12.0,
                                                                     society_scale = 8.0, place_rate = 12.0, place_scale = 8.0))

"Beings alive in two months running that hold less in the second, over the run; `only` picks which."
p109_falls(log; only = (l, b) -> true) = sum(1:(length(log) - 1); init = 0) do t
    a, z = log[t], log[t + 1]
    count(b -> a.alive[b] && z.alive[b] && only(z, b) && z.true_u[b] < a.true_u[b] - 1e-9, eachindex(a.true_u))
end

@timed_testset "Probe: in the living world understanding ages and fades, and records do not (8.253, P109)" begin
    on = p109_run(1301)
    @test p109_falls(on.log; only = (l, b) -> l.older[b]) > 0          # age takes understanding
    @test p109_falls(on.log; only = (l, b) -> !l.older[b] && !l.child[b]) > 0   # unused learning fades
    @test p109_falls(on.log; only = (l, b) -> l.child[b]) == 0         # a child's learning is all in use, and it does not age
    b = on.econ.pop.body
    @test issorted(b.records) && b.faded > 0 && b.aged > 0             # no record is ever lowered
    @test all(f -> f.cause in (:death, :teaching, :research, :work, :side_effect, :ageing, :forgetting), on.econ.peak_falls)
    @test b.hunger_deaths == 0 && b.hungry_months == 0                 # fed, the body takes no one
    off = p109_run(1301; pop_body = nothing)                           # counterexample: the world before
    @test p109_falls(off.log) == 0 && off.econ.pop.body === nothing
end

@timed_testset "Probe: ageing and forgetting move no balance and no reputation (8.253, P109)" begin
    # one month: the body is applied at its end, so no decision has yet read a changed level (the scheduled deaths need 3+ months)
    one, none = p109_run(1302; steps = 1, morality = false), p109_run(1302; steps = 1, morality = false, pop_body = nothing)
    @test one.econ.pop.body.faded + one.econ.pop.body.aged > 0
    for f in (:balance, :h_pos_own, :h_neg_own, :being_h)
        @test getfield(one.econ, f) == getfield(none.econ, f)
    end
    @test one.econ.being_u != none.econ.being_u
    low(a) = count(a.econ.being_u .< none.econ.being_u)
    @test low(one) > 0 && all(one.econ.being_u .<= none.econ.being_u)   # the body only takes
end

@timed_testset "Probe: a famine starves, and a fed world does not (8.253, P109)" begin
    calm, hungry = p109_run(1301; steps = 36), p109_run(1301; steps = 36, pop_supply = P109_FAMINE)
    @test hungry.econ.living_supply.unmet_months > 0
    @test hungry.econ.pop.deaths > calm.econ.pop.deaths                # red before: nobody starved
    @test hungry.econ.pop.body.hunger_deaths > 0
    off = p109_run(1301; steps = 36, pop_supply = P109_FAMINE, pop_body = nothing)
    @test off.econ.pop.body === nothing && hungry.econ.pop.deaths > off.econ.pop.deaths
end
