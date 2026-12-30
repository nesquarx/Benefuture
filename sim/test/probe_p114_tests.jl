# 8.261 (P114; UW16 step 3.2): each actor is one grown person. The outcome this probe was red on, measured before the change:
# with every grown person dead within the first year, the twelve actors went on acting for the other nine, for they were tied
# to nobody and never aged.
using BenefutureSim, Test
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P114_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P114_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

p114_with(p::M3cParams, kw) = M3cParams((haskey(kw, f) ? kw[f] : getfield(p, f) for f in fieldnames(M3cParams))...)

function p114_run(seed; change = (;), everyone::Bool = false, kw...)
    w = Base.invokelatest((args...; k...) -> Base.invokelatest(P114_LH.world, args...; k...), seed;
                          arm = :bf, steps = 120, decisions = 12, pop = true, everyone = everyone, kw...)
    run_coupled(p114_with(w.econ, change), w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 12, continuous = true,
                unified = w.unified).econ_trace
end

# A table in which everyone dies at eighteen: whoever is older dies in the first month.
const P114_DEADLY = (pop_life_table = [zeros(18); 1.0],)

@timed_testset "Probe: an actor whose person has died no longer acts (8.261, P114)" begin
    e = p114_run(1301; change = P114_DEADLY)
    @test count(>(24), e.chosen_step) == 0
end

@timed_testset "Probe: actors are people, who age and die (8.261, P114)" begin
    e = p114_run(1301)
    a = e.actor_person
    @test allunique(a.person) && all(>(0), a.person) && a.acts_unpersoned == 0
    @test sum(a.actor_months) == sum(d -> d == 0 ? 120 : d, a.died)        # every actor month is a living person's
    @test sum(a.actor_months) <= sum(a.band_months) && sum(a.actor_deaths) == count(>(0), a.died)
    off = p114_run(1301; actor_person = false)                              # counterexample: the world before
    @test !hasproperty(off, :actor_person) && off.dead[[7, 8]] == [true, true]   # the two scripted departures
end

@timed_testset "Probe: an actor's death takes it out, and its duty lapses loudly (8.261, P114)" begin
    e = p114_run(1301; change = P114_DEADLY)
    a = e.actor_person
    @test all(e.dead) && all(0 .< a.died .<= 24) && a.acts_unpersoned == 0
    @test all(==(0.0), e.act_share) && all(==(0.0), e.base_share) && all(<=(1e-9), e.balance)
    @test length(a.lapsed) == 4 && any(k -> occursin("guardian duty", k), keys(e.degraded))
end
