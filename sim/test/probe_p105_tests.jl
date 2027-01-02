# 8.245 (P105; UW15 stage 2a): disasters in the living world. The outcomes this probe was red on, measured before the change
# (seeds 901:904, 120 months): 45 of 54 hazards were "prevented" whole, so a warned catastrophe harmed nobody; nobody could die
# of anything but age; and a missed one billed a guardian up to 1.07 million against a median balance of 209.
using BenefutureSim, Test, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P105_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P105_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

p105_with(p::M3cParams, kw) = M3cParams((haskey(kw, f) ? kw[f] : getfield(p, f) for f in fieldnames(M3cParams))...)

function p105_run(seed; steps = 72, change...)
    w = Base.invokelatest((args...; k...) -> Base.invokelatest(P105_LH.world, args...; k...), seed;
                          arm = :bf, steps = steps, decisions = 36, pop = true)
    run_coupled(p105_with(w.econ, values(change)), w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 36,
                continuous = true, unified = w.unified).econ_trace
end

# Stress catastrophes (months 24 and 66), no supply taken by local events.
p105_stress(; kw...) = stress_disasters(; local_supply = 0.0, kw...)
p105_events(t) = [(d.step, d.catastrophe, d.domain) for d in t.disasters]
p105_cats(t) = filter(d -> d.catastrophe, t.disasters)

@timed_testset "Probe: a warning softens a catastrophe and never cancels or moves it (P105)" begin
    warned = p105_run(901; pop_disasters = p105_stress(p_timely = 1.0, diligence = 1.0, record_miss = 0.0))
    blind = p105_run(901; pop_disasters = p105_stress(p_timely = 0.0))
    @test p105_events(warned) == p105_events(blind)                   # the same events, whatever was done about them
    @test length(p105_cats(warned)) == 2
    for (a, b) in zip(p105_cats(warned), p105_cats(blind))
        @test a.acted && !b.acted
        @test 0 < a.lost < b.lost                                     # softened, not cancelled
    end
    @test all(d -> d.bill == 0, warned.disasters)                     # acted: nothing owed
    @test all(d -> d.bill == 0, blind.disasters)                      # no warning: an accident, nothing owed (L97)
    @test blind.hazards == 0 && warned.hazards == 0                   # the old random hazards are replaced
end

@timed_testset "Probe: a disaster can kill, and takes no understanding from the living (P105)" begin
    t = p105_run(902; pop_disasters = p105_stress(catastrophe_death = 0.05))
    @test t.pop.disaster_deaths > 0 && t.pop.disaster_deaths <= t.pop.deaths
    @test t.pop.disaster_deaths == sum(d -> d.dead, t.disasters)
    @test all(f -> f.cause in (:death, :ageing, :forgetting), t.peak_falls)   # the best understanding falls with its holder or its holder's body, never by a disaster
end

@timed_testset "Probe: a warned guardian that does nothing is billed a share; one unreachable by its own arrangement too (P105)" begin
    d = (p_timely = 1.0, record_miss = 0.0, diligence = 1.0)
    away = p105_run(901; pop_disasters = p105_stress(; d..., unreachable = [1, 2, 3, 4]))
    idle = p105_run(901; pop_disasters = p105_stress(; p_timely = 1.0, record_miss = 0.0), diligence = zeros(12))
    for t in (away, idle)
        billed = filter(x -> x.guardian > 0 && x.measured > 0 && !x.averted, t.disasters)
        @test !isempty(billed) && all(x -> !x.acted && 0 < x.bill <= x.measured, billed)
        @test all(x -> x.bill ≈ x.share * x.measured, billed)         # only what acting would have averted
    end
    @test p105_events(away) == p105_events(idle)
    none = p105_run(901; averted_p_step_in = 0.0, pop_disasters = p105_stress(; d..., unreachable = [1, 2, 3, 4]))
    helped = filter(x -> x.averted, away.disasters)                   # someone else stepped in: no bill, the guardian paid them instead
    @test !isempty(helped) && all(x -> x.bill == 0, helped) && away.averted.rewards > 0
    @test all(x -> !x.averted && x.bill > 0, filter(x -> x.guardian > 0 && x.measured > 0, none.disasters))
end

@timed_testset "Probe: a world whose decade holds no disaster is the world without them (P105)" begin
    quiet = (p_hazard = 0.0, events = empty(Base.invokelatest((a...; k...) -> Base.invokelatest(P105_LH.world, a...; k...), 903;
                                              arm = :bf, steps = 72, decisions = 36, pop = true).econ.events))
    none = p105_run(903; quiet..., pop_disasters = nothing)
    empty_decade = p105_run(903; quiet..., pop_disasters = DisasterParams(local_rate = 0.0, catastrophe_rate = 0.0))
    @test isempty(empty_decade.disasters)
    @test none.floor_h == empty_decade.floor_h && none.floor_u == empty_decade.floor_u && none.balance == empty_decade.balance
end

@timed_testset "Probe: no disaster takes anyone below the worst a life is reported to be, and the stress world is in SDs (P105, 8.261)" begin
    @test all(x -> x[3] <= 2.5, stress_disasters().fixed)             # 18 to 25 points of the old battery, ten to an SD
    for seed in (901, 902)
        t = p105_run(seed; pop_disasters = p105_stress(p_timely = 0.0, catastrophe_loss = 20.0, catastrophe_rate = 0.05))
        @test count(d -> d.catastrophe, t.disasters) > 2
        @test minimum(z.floor_h for z in t.pop.levels) >= t.pop.levels[1].floor_h - 24 - 3     # the bottom is 24 below usual; 3 for who is at the floor
    end
end
