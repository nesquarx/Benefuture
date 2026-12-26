# 8.234, 8.242 (P106; UW15 stage 2c): spare capacity held and not run is paid for in the living world too. Red on the code
# before the change: a place holding spare capacity of half its output gave everyone as much as a place holding none.
using BenefutureSim, Test
using BenefutureSim: living_supply_world, living_month!
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P106_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P106_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

# A living place with no losses to come, holding the given spare capacity and no store; one month (no resizing within the year).
function p106_month(e_place, e_society; flow = 60.0, alive = 120.0, basics = 0.447, kw...)
    calm = SupplyParams(places = 1, audit_rate = 0.0, society_rate = 0.0, place_rate = 0.0)
    l = living_supply_world(LivingSupply(; params = calm, basics, kw...), 60.0, 120.0; seed = 1)
    l.w.place_capacity, l.w.society_capacity = e_place, e_society
    (l, living_month!(l, flow, alive))
end

@timed_testset "Probe: spare capacity held and not run costs ordinary use, never basics (P106)" begin
    _, none = p106_month(0.0, 0.0)
    l, held = p106_month(0.3, 0.2)
    q = 60.0 / (1 - 0.636) / none.total                   # output over normal use
    @test held.got < none.got                             # someone's use is lower for it
    due = 0.03 * q * 0.5 * none.total                     # capacity not run, times output, times `idle_cost`
    @test none.got - held.got ≈ due - max(q - 1, 0.0) * none.total atol = 1e-9
    @test held.got >= held.need                           # never out of basics
    # unbilled: the paired arm
    _, free = p106_month(0.3, 0.2; bill_idle = false)
    @test free.got == none.got
    # COUNTEREXAMPLE: nothing is held, nothing is paid
    _, today = p106_month(0.0, 0.0; bill_idle = true)
    @test today.got == none.got && l.idle_unpaid == 0.0
end

@timed_testset "Probe: output beyond normal use pays first; with only basics left the bill goes unpaid and is recorded (P106)" begin
    l, rich = p106_month(0.3, 0.2; flow = 600.0)          # output far over normal use
    _, rich0 = p106_month(0.0, 0.0; flow = 600.0)
    @test rich.got == rich0.got && l.idle_paid > 0        # paid from what was made and not used
    l, poor = p106_month(0.5, 0.5; flow = 38.2, basics = 1.0)     # hardly more made than basics, and capacity not run
    @test poor.got ≈ poor.need atol = 1e-9               # ordinary use pays all it can, basics nothing
    @test p106_month(0.0, 0.0; flow = 38.2, basics = 1.0)[2].got >= poor.got
    @test l.idle_unpaid > 0 && l.w.place_store[1] >= 0 && l.w.society_store >= 0
end

# A calm place holding capacity `0.6 + 0.4` whose store is a sliver under its target, so the capacity is run to top it up; with
# `loss`, a share of the place's supply lost for a year, past its first month, so the capacity is run against the loss.
function p106_running(; loss = 0.0, kw...)
    calm = SupplyParams(places = 1, audit_rate = 0.0, society_rate = 0.0, place_rate = 0.0)
    l = living_supply_world(LivingSupply(; params = calm, kw...), 60.0, 120.0; seed = 1)
    l.w.place_capacity, l.w.society_capacity = 0.6, 0.4
    l.w.place_target = 2.0
    l.w.place_store[1] = 2.0
    if loss > 0
        push!(l.w.place_losses[1], BenefutureSim.SupplyLoss(loss, 12, 1))
        l.w.troubled[1] = 1
    end
    (l, living_month!(l, 60.0, 120.0))
end

@timed_testset "Probe: capacity held is paid for whether or not it is run, never out of what only it made (P106)" begin
    for loss in (0.0, 0.3)
        l, billed = p106_running(; loss)
        _, free = p106_running(; loss, bill_idle = false)
        due = 0.03 * (60.0 / (1 - 0.636) / billed.total) * (0.6 + 0.4) * billed.total
        @info "P106 running" loss due paid = l.idle_paid unpaid = l.idle_unpaid use_lower = free.got - billed.got
        @test l.idle_paid + l.idle_unpaid ≈ due atol = 1e-9        # the whole of what is held
        @test free.got - billed.got ≈ l.idle_paid atol = 1e-9      # no ordinary output beyond normal use here: use pays
        @test billed.got >= min(billed.need, free.got) - 1e-9      # never out of basics
    end
end

p106_world(cfg) = let w = Base.invokelatest((a...; k...) -> Base.invokelatest(P106_LH.world, a...; k...), 1001; arm = :bf, steps = 60, decisions = 30, pop = true)
    econ = M3cParams((f == :pop_supply ? cfg : getfield(w.econ, f) for f in fieldnames(M3cParams))...)
    run_coupled(econ, w.gov; seed = 1001, epoch = 24, coupled = true, m5_decisions = 30, continuous = true, unified = w.unified).econ_trace
end

@timed_testset "Probe: in the living world resource accounting's spare capacity is paid for (P106)" begin
    billed, free, today = p106_world(LivingSupply()), p106_world(LivingSupply(bill_idle = false)), p106_world(LivingSupply(rule = :today))
    s, f = billed.living_supply, free.living_supply
    @info "P106 living world" s f
    @test s.spare > 0 && s.idle_paid > 0 && f.idle_paid == 0
    @test s.ordinary_lost > f.ordinary_lost                        # someone's use is lower for it
    @test s.ordinary_while_unmet == 0 && s.min_stock >= 0
    @test today.living_supply.idle_paid == 0                       # nothing held, nothing paid
end
