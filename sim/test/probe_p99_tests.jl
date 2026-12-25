# P99 (UW14, 8.233, 8.234): everyone's basics first, and reserves sized by resource accounting. Two worlds: one place, one
# resource, one loss of two fifths of its supply lasting a year, once in ten years (basics are 0.81 of normal use); and the
# module's world of ten places and one society, over tens of years.

include(joinpath(@__DIR__, "supply_exact.jl"))
include(joinpath(@__DIR__, "p99_false.jl"))

"""
Unmet basics, summed over the loss, with a store of `S` months of use spread evenly over the months the loss still runs, and
spare capacity `e` that adds to the lost supply from the second month.
"""
function p99_unmet(S, e = 0.0; x = 0.4, months = 12, basics = 0.81)
    unmet = 0.0
    for m in months:-1:1
        supply = min((1 - x) * (1 + (m < months ? e : 0.0)), 1.0)
        give = min(max(0.0, basics - supply), S / m)
        S -= give
        unmet += max(0.0, basics - supply) - give
    end
    unmet
end

"a record of `n` losses at the middle of equal slices of the sourced distribution, seen over `n / rate` years"
p99_record(rate, scale, n = 100) = ([p99_loss((i - 0.5) / n, scale) for i in 1:n], fill(12.0, n), 12 * n / rate)

@testset "P99 a loss once in ten years does not leave basics unmet through the whole of it" begin
    # the rule in use before: mean monthly need x losses a month x horizon
    today = ra_commons_reserve(max(0.0, 0.4 - 0.19) * 12 / 120, 1 / 120; horizon = 120.0)
    held = ra_surplus([0.4], [12.0]; record_months = 120, basics = 0.81)
    left = p99_unmet(held.store, held.capacity) / p99_unmet(0.0)
    @info "P99 once in ten years" today held.store held.capacity left_today = p99_unmet(today) / p99_unmet(0.0) left
    @test p99_unmet(today) > 0.9 * p99_unmet(0.0)          # counterexample: what failed before this rule
    @test left <= 0.2
end

@testset "P99 basics come first" begin
    for seed in 1:3, rule in (:ra, :today, :none)
        w = supply_world(; seed, rule)
        w.hidden[1] = true
        early = broken = short = 0
        for t in 1:240
            r = supply_month!(w)
            among = r.use[r.reachable]
            broken += any(<(0.81 - 1e-9), among) && any(>(0.81 + 1e-9), among)
            early += any(i -> !r.reachable[i] && !(1 <= w.troubled[i] <= w.p.lag), 1:w.p.places)
            short += any(<(0.81 - 1e-9), among)
            t % 12 == 0 && supply_year!(w)
        end
        @test broken == 0                                    # no one lacks basics while anyone in reach has ordinary use
        @test early == 0                                     # out of reach only until help arrives
        rule == :none && @test short > 0                     # the test can fail: shortages do happen
    end
end

@testset "P99 the rule against the best attainable" begin
    for (rate, scale, k, basics) in ((0.23, 0.086, 0.03, 0.81), (0.3, 0.2, 0.01, 0.3), (0.1, 0.03, 0.05, 0.9))
        c = p99_case(; basics, rate, scale, k)
        @info "P99 against the best" rate scale k basics c.share c.gain c.rule c.best
        @test c.share >= 0.9
    end
end

@testset "P99 what reserves follow" begin
    none = ra_surplus(Float64[], Float64[]; record_months = 756, basics = 0.81)
    @test (none.store, none.capacity, none.cost) == (0.0, 0.0, 0.0)
    calm = supply_world(SupplyParams(society_rate = 0.0, place_rate = 0.0); seed = 1)
    @test (calm.place_target, calm.society_target, calm.place_capacity, calm.society_capacity) == (0.0, 0.0, 0.0, 0.0)
    store(rate, scale; u = 0.018) = (r = p99_record(rate, scale);
        ra_surplus(r[1], r[2]; record_months = r[3], basics = 0.81, upkeep = u, idle_cost = 10.0).store)   # no spare capacity at this price
    often = [store(r, 0.086) for r in (0.05, 0.1, 0.23, 0.6)]
    deep = [store(0.23, s) for s in (0.03, 0.086, 0.2, 0.4)]
    dear = [store(0.23, 0.2; u) for u in (0.005, 0.018, 0.06, 0.2)]
    @info "P99 stores" often deep dear
    @test issorted(often) && often[end] > often[1]
    @test issorted(deep) && deep[end] > deep[1]
    @test issorted(dear; rev = true) && dear[1] > dear[end]
end

@testset "P99 two scales" begin
    two = [run_supply(; seed = s, months = 240) for s in 1:3]
    each = [run_supply(; seed = s, months = 240, rule = :each) for s in 1:3]
    today = [run_supply(; seed = s, months = 240, rule = :today) for s in 1:3]
    @info "P99 two scales" held = [r.held for r in two] each = [r.held for r in each] net = [r.net for r in two] net_each = [r.net for r in each]
    @test all(two[i].held < each[i].held for i in 1:3)
    @test all(two[i].net >= each[i].net for i in 1:3)
    @test all(two[i].unmet <= 0.25 * today[i].unmet for i in 1:3)
end

@testset "P99 gaming" begin
    w = supply_world(; seed = 4)
    before = (w.place_target, w.society_target, w.place_capacity, w.society_capacity)
    append!(w.claims, [(0.95, 120.0) for _ in 1:1000])       # claimed risks that no measured loss shows
    supply_year!(w)
    @test (w.place_target, w.society_target, w.place_capacity, w.society_capacity) == before
    # a place that hides its store keeps it while others give up ordinary use; audits find it at their rate
    p = SupplyParams(places = 400, place_rate = 0.0, society_rate = 0.0)
    w = supply_world(p; seed = 5, rule = :fixed, fixed = (1.0, 0.0, 0.0, 0.0))
    w.hidden .= true
    for _ in 1:10
        supply_month!(w)
    end
    found = count(>(0), w.found)
    ci = proportion_interval(found, 400; z = 3)
    @info "P99 audit" found ci
    @test ci.lo <= 1 - 0.9^10 <= ci.hi
    free = supply_world(SupplyParams(places = 2, society_rate = 0.0, audit_rate = 0.0, lag = 0); seed = 1, rule = :fixed, fixed = (3.0, 0.0, 0.0, 0.0))
    fair = supply_world(SupplyParams(places = 2, society_rate = 0.0, audit_rate = 0.0, lag = 0); seed = 1, rule = :fixed, fixed = (3.0, 0.0, 0.0, 0.0))
    free.hidden[1] = true
    a = b = 0.0
    for _ in 1:600
        a += supply_month!(free).use[2]
        b += supply_month!(fair).use[2]
    end
    @test a < b                                              # the undesired outcome the audit is there to end
end

@testset "P99 same seed, same numbers" begin
    a, b = run_supply(; seed = 9, months = 120), run_supply(; seed = 9, months = 120)
    @test reinterpret.(UInt64, (a.felt, a.unmet, a.held, a.capacity, a.net)) === reinterpret.(UInt64, (b.felt, b.unmet, b.held, b.capacity, b.net))
    c = run_supply(; seed = 10, months = 120)
    @test c.felt != a.felt
end

@testset "P99 a false report does not pay, and leaves society's reserve as it was" begin
    for kind in (:under, :idle)
        honest = [p99_false_run(:none; seed = s, months = 360) for s in 1:8]
        liar = [p99_false_run(kind; seed = s, months = 360) for s in 1:8]
        gain = [liar[i].pay - honest[i].pay for i in 1:8]
        hurt = [liar[i].others - honest[i].others for i in 1:8]
        more = [liar[i].society - honest[i].society for i in 1:8]
        @info "P99 false report" kind gain = paired_effect(gain; direction = :down) hurt = paired_effect(hurt) more = paired_effect(more) society = mean(r.society for r in honest)
        @test paired_effect(gain; direction = :down).significant                       # lying does not pay
        @test equivalent(more; margin = 0.1 * mean(r.society for r in honest)).equivalent  # society holds the honest size
    end
end

@testset "P99 an honest place with measurement noise is rarely charged" begin
    audits = charged = 0
    for s in 1:8
        w = p99_false_run(:none; seed = s, months = 360).world
        audits += sum(w.audits); charged += sum(w.charged)
    end
    ci = proportion_interval(charged, audits; z = 2)
    @info "P99 honest audits" audits charged ci
    @test ci.hi < 0.01
    # the bar is what keeps it rare: at one standard error many honest reports would be charged
    w = p99_false_run(:none; seed = 1, months = 360, p = SupplyParams(audit_z = 1.0)).world
    @test sum(w.charged) > 0.05 * sum(w.audits)
end
