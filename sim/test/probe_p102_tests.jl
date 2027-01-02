# P102 (UW15, 8.230 C4, C5, E1; 8.237 S9, S14): disasters as they are. A warned disaster still leaves harm, people can die of
# one, and only a guardian whose warning is on record and who did nothing owes what acting would have averted. The module is
# `sim/src/disasters.jl`.

"A community with a catastrophe in month 1 on everyone, and nothing else by chance."
p102_one(; kw...) = DisasterParams(; months = 24, local_rate = 0.0, catastrophe_rate = 0.0, fixed = [(1.0, 1.0, 20.0)],
                                   p_timely = 1.0, record_miss = 0.0, measure_σ = 0.0, kw...)

"Today's engine: hazards on everyone, four guardians; happiness lost with every warning received and with none."
function p102_today(seed)
    agents = [DomainAgent([0.0, 0.0, 0.0, 0.0], [1.0, 0.0, 0.0, 0.0], 0.0) for _ in 1:6]
    w(ph, warned) = M3cParams(ToyParams(n = 120, steps = 1, plans = 10), agents, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
                              init_steps = 0, p_hazard = ph, hazard_share = 1.0, hazard_size = 20.0, guardians = [1, 1, 1, 1],
                              p_informed = warned, diligence = ones(6))
    calm, hit, unwarned = run_m3c(w(0.0, 1.0); seed), run_m3c(w(1.0, 1.0); seed), run_m3c(w(1.0, 0.0); seed)
    lost(r) = sum(max.(0.0, calm.being_h .- r.being_h))
    (harm = lost(hit), unaided = lost(unwarned))
end

@testset "P102 a warned disaster still leaves harm, and people can die of one" begin
    t = p102_today(1)
    @test t.harm < 0.05 * t.unaided                      # counterexample: today a warning cancels the event
    for seed in 1:8
        p = p102_one()
        warned, unwarned = run_disasters(p; seed, acting = :always), run_disasters(p; seed, warnings = false)
        @test warned.happiness_months > 0.3 * unwarned.happiness_months
        @test warned.harm > 0
    end
    deaths = [run_disasters(stress_disasters(); seed).deaths for seed in 1:16]
    @info "P102 stress deaths, 16 decades" sum(deaths)
    @test sum(deaths) > 0
end

@testset "P102 warnings soften, never cancel, never move an event" begin
    p = stress_disasters()
    totals = zeros(2, 3)                                  # deaths, injuries, supply lost; idle and acting
    for seed in 1:64
        ev = disaster_events(p; seed)
        idle = run_disasters(p; seed, acting = :never, events = ev)
        act = run_disasters(p; seed, acting = :always, events = ev)
        @test idle.events == act.events == length(ev)
        @test idle.losses.month == act.losses.month && idle.losses.months == act.losses.months
        for (a, b) in zip(idle.records, act.records)
            b.warned || continue
            totals[1, :] .+= (a.deaths, a.injured, a.supply * a.supply_months)
            totals[2, :] .+= (b.deaths, b.injured, b.supply * b.supply_months)
            a.catastrophe && @test 0 < b.harm < a.harm
        end
    end
    cut = 1 .- totals[2, :] ./ totals[1, :]
    @info "P102 cuts of a warning acted on" deaths = cut[1] injuries = cut[2] supply = cut[3]
    @test cut[1] >= 0.5
    @test (totals[1, 1] + totals[1, 2] - totals[2, 1] - totals[2, 2]) >= 0.5 * (totals[1, 1] + totals[1, 2])
    @test 0.10 <= cut[3] <= 0.35
end

@testset "P102 no understanding is lost" begin
    for seed in 1:4
        r = run_disasters(stress_disasters(); seed, warnings = false)
        @test all(==(5.0), r.understanding)
        @test r.happiness_months > 0
    end
end

@testset "P102 the bill is the averted share of the measured harm" begin
    p = p102_one()
    ev = only(disaster_events(p; seed = 3))
    idle = run_disasters(p; seed = 3, acting = :never)
    r = only(idle.records)
    @test r.share == averted_share(p, ev, trues(p.people))
    @test 0.15 <= r.share <= 0.6
    @test r.bill ≈ r.share * r.measured
    @test idle.billed == r.bill > 0
    @test only(run_disasters(p; seed = 3, acting = :always).records).bill == 0
    @test run_disasters(p102_one(guardians = [0, 0, 0, 0]); seed = 3, acting = :never).billed == 0      # no duty
    @test run_disasters(p102_one(p_timely = 0.0); seed = 3, acting = :never).billed == 0                # no timely warning
    @test run_disasters(p; seed = 3, warnings = false).billed == 0                                      # no warning system
    @test run_disasters(p102_one(record_miss = 1.0); seed = 3, acting = :never).billed == 0             # not on record
    @test disaster_bill(true, true, false, 0.4, 100.0) ≈ 40.0
    @test disaster_bill(true, true, false, 0.4, 1e12) ≈ 4e11                                            # no cap (8.193)
    @test idle.commons_harm ≈ r.measured - r.bill
end

@testset "P102 false warnings cost, and repair takes months and draws supply" begin
    cost(false_share) = sum(run_disasters(DisasterParams(; false_share); seed).acting_cost for seed in 1:32)
    alarms(false_share) = sum(run_disasters(DisasterParams(; false_share); seed).false_warnings for seed in 1:32)
    @test alarms(0.0) == 0 && alarms(0.6) > 0
    @test cost(0.6) > cost(0.0) > 0
    r = run_disasters(p102_one(); seed = 1)
    @test sum(r.repair) ≈ r.supply_lost
    @test count(>(0), r.repair) == p102_one().catastrophe_months
    w = run_disasters(stress_disasters(); seed = 1)
    held = ra_surplus(w.losses.share, w.losses.months; record_months = 120, basics = 0.81)        # the shape supply.jl reads
    @test held.cost <= held.cost_nothing
end

@testset "P102 gaming the warning" begin
    p = p102_one()
    ev = only(disaster_events(p; seed = 3))
    alive = trues(p.people)
    idle = only(run_disasters(p; seed = 3, acting = :never).records)
    hidden = disaster_claim(p, ev, alive, idle; says_warned = false)        # a guardian who hides that it was warned
    @test hidden.bill == disaster_claim(p, ev, alive, idle).bill > 0
    unwarned = only(run_disasters(p102_one(record_miss = 1.0); seed = 3, acting = :always).records)
    never = disaster_claim(p, ev, alive, unwarned; says_warned = true)      # a warning that never was on record
    @test never.paid == 0 && never.bill == 0
    act = only(run_disasters(p; seed = 3, acting = :always).records)
    @test disaster_claim(p, ev, alive, act).paid > 0
    for claimed in (0.0, 1e3, 1e9)                                          # invented averted harm
        @test disaster_claim(p, ev, alive, act; claimed_averted = claimed).credit == 0
    end
end

@testset "P102 same seed, same numbers; the stress world is a named setting" begin
    for p in (DisasterParams(), stress_disasters())
        a, b = run_disasters(p; seed = 11), run_disasters(p; seed = 11)
        @test a.records == b.records && a.harm === b.harm && a.happiness_months === b.happiness_months && a.alive == b.alive
    end
    s = disaster_events(stress_disasters(); seed = 5)
    @test [e.month for e in s if e.catastrophe] == [24, 66, 96]
    locals(p) = [(e.month, e.supply, e.domain) for e in disaster_events(p; seed = 5) if !e.catastrophe]
    @test locals(stress_disasters()) == locals(DisasterParams())
    quiet = run_disasters(DisasterParams(local_rate = 0.0, catastrophe_rate = 0.0); seed = 1)
    @test quiet.events == 0 && quiet.harm == 0 && quiet.acting_cost == 0
end

@testset "P102 malformed input is refused" begin
    for bad in ((people = 0,), (local_rate = NaN,), (cut_death = 1.5,), (false_share = 1.0,), (guardians = Int[],),
                (fixed = [(500.0, 0.5, 1.0)],), (catastrophe_loss = -1.0,))
        @test_throws ArgumentError run_disasters(DisasterParams(; bad...); seed = 1)
    end
    @test_throws ArgumentError run_disasters(; seed = 1, acting = :sometimes)
    @test_throws ArgumentError disaster_bill(true, true, false, 0.4, -1.0)
end
