# 8.233, 8.234, 8.242 (P103; UW14 stage 2): everyone's basics first and the reserve of resource accounting, in the living world.
# The outcomes this probe was red on, measured before the change: a world with the legacy funder and a stock of 100 or 30
# stopped with an error (the stock went below zero); a shortage of supply harmed nobody in the living world; 58 [38, 78]
# funded claims a run found no resources (seeds 801:808).
using BenefutureSim, Test
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P103_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P103_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

p103_with(p::M3cParams, kw) = M3cParams((haskey(kw, f) ? kw[f] : getfield(p, f) for f in fieldnames(M3cParams))...)

function p103_run(seed; supply = :default, steps = 60)
    w = Base.invokelatest((args...; k...) -> Base.invokelatest(P103_LH.world, args...; k...), seed;
                          arm = :bf, steps = steps, decisions = 30, pop = true)
    econ = supply === :default ? w.econ : p103_with(w.econ, (pop_supply = supply,))
    run_coupled(econ, w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 30, continuous = true, unified = w.unified).econ_trace
end

# Losses far above the sourced record, so that basics are short in some months.
const P103_HARD = LivingSupply(basics = 1.0, params = SupplyParams(places = 1, audit_rate = 0.0, society_rate = 6.0,
                                                                   society_scale = 2.0, place_rate = 6.0, place_scale = 2.0))

@timed_testset "Probe: nothing is taken from the stock that is not there (8.222, P103)" begin
    ag = [DomainAgent([k == l ? 0.5 : 0.0 for l in 1:2], [k == l ? 1.0 : 0.0 for l in 1:2], 0.0) for k in 1:2 for r in 1:4]
    for cap in (100.0, 30.0), seed in 1:2
        p = M3cParams(ToyParams(n = 40, steps = 80, plans = 6), ag, [1, 1], trues(2); λpos = 0.05, λneg = 0.02,
                      transactions = true, init_steps = 5, min_records = 15, threshold = 0.85, model_z = 3.0, cost_per_touch = 0.25,
                      converge_init = true, legacy_funder = true, budget = true, capacity = cap, regen = 0.05, endowment = 100.0)
        t = run_m3c(p; seed)                                      # stopped with an error before the fix
        @test t.legacy_executed > 0 && t.refusals.resources > 0   # the stock binds and the claims it cannot fill are refused
        @test t.living_supply === nothing                                # a world without living people has no living supply
    end
end

@timed_testset "Probe: a shortage is met by basics first, shared alike, and lowers happiness, not the stock below zero (8.234, P103)" begin
    for seed in 1:2
        calm, hard = p103_run(seed; supply = LivingSupply(params = SupplyParams(places = 1, audit_rate = 0.0, society_rate = 0.0,
                                                                                 place_rate = 0.0))), p103_run(seed; supply = P103_HARD)
        s = hard.living_supply
        @info "P103" seed s calm = calm.living_supply
        @test s.unmet_months > 0 && s.unmet_harm > 0              # shortage reaches people ...
        @test calm.living_supply.unmet_harm == 0
        @test hard.pop.levels[end].median_h < calm.pop.levels[end].median_h   # ... and lowers happiness
        @test s.ordinary_while_unmet == 0                         # nobody lacks basics while anyone has ordinary use
        @test s.min_stock >= 0 && calm.living_supply.min_stock >= 0
        @test calm.living_supply.ordinary_lost < 0.01 * 60              # without losses, only growth in mouths takes ordinary use
    end
end

@timed_testset "Probe: scarcity acts through the price before a claim, so fewer funded claims find nothing (8.238, P103)" begin
    now = [p103_run(seed; supply = nothing, steps = 120).refusals.resources for seed in 801:804]
    after = [p103_run(seed; steps = 120).refusals.resources for seed in 801:804]
    @info "P103 funded claims finding no resources" now after
    @test sum(after) < sum(now) / 2
end

# 8.222, 8.229 (UW14 stage 2b): all supply is extracted, so people set what is needed and bring nothing. Red on the first
# build: twice the children left the supply per head where it was, because each brought its own.
p103_place(; flow = 60.0, alive = 100.0, basics = 0.447) =
    living_supply_world(LivingSupply(rule = :none, basics = basics, params = SupplyParams(places = 1, audit_rate = 0.0,
                        society_rate = 0.0, place_rate = 0.0)), flow, alive; seed = 1)

@timed_testset "Probe: newcomers bring no supply with them; extraction does (8.222, P103)" begin
    l = p103_place()
    before = living_month!(l, 60.0, 100.0)
    crowded = living_month!(l, 60.0, 130.0)                     # thirty children, say
    @test crowded.got <= before.got * (1 + 1e-9)                # the place makes no more for them
    @test crowded.got / 130.0 < before.got / 100.0              # so there is less a head
    @test living_month!(l, 90.0, 100.0).got > before.got        # more extracted by grown workers is more supply
end

# Births: what is made each month must cover everyone's basics, the newcomer's with them, and what is held must still give the
# governed buffer of months (8.229, 8.232; `birth_admit`). A store is used once; a newcomer eats every month. Red on the first
# 2b build, which added the stores to the month's production: a full reserve admitted births a place could not feed.
@timed_testset "Probe: only resources bar a birth: production carries the newcomer and the reserve gives the buffer (8.229, P103)" begin
    function admits(flow; held = 0.0, stock = 0.0, alive = 100.0)
        l = p103_place()
        living_month!(l, flow, alive)
        l.held = held
        living_birth_admits(l, stock, alive; buffer = 2.1)
    end
    @test !admits(15.0; held = 1000.0, stock = 1000.0)   # production below everyone's basics: no store makes up for it
    @test admits(60.0; held = 200.0)                     # production covers basics, an ordinary reserve
    @test !admits(18.0)                                  # production just covers basics, nothing held: the buffer bars it
    @test !admits(20.0)                                  # a flow cut to a third, nothing held
    @test admits(20.0; held = 200.0)                     # the same, with months in store
    @test !admits(60.0; alive = 130.0)                   # more mouths on the same flow and nothing held
end
