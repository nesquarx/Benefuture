# UW15 stage 1: the four predictions fixed before the code (COORDINATION), and the back-tests of docs/CALIBRATION.md 12.
# Run from the repository root; under a minute once the package is compiled.
#   julia --project=sim sim/battery/disasters.jl          # 64 seeds (the predictions' minimum) and 4,096
#   julia --project=sim sim/battery/disasters.jl fresh    # the same on seeds 100001 on
using BenefutureSim, Statistics

const RESULTS = joinpath(@__DIR__, "results")

"ratio `Σa / Σb` over seeds with its interval: the jackknife over seeds, `z` 2"
function ratio(a, b)
    n, A, B = length(a), sum(a), sum(b)
    r = A / B
    j = [(A - a[i]) / (B - b[i]) for i in 1:n]
    se = sqrt((n - 1) / n * sum(abs2, j .- mean(j)))
    (r, r - 2se, r + 2se)
end
show_i(x) = string(round(x[1]; sigdigits = 3), " [", round(x[2]; sigdigits = 3), ", ", round(x[3]; sigdigits = 3), "]")

"per seed, deaths, injuries and supply lost over the warned events of an idle and an acting run, and whether events moved"
function warned_pairs(p, seeds)
    d, i, s = zeros(length(seeds), 2), zeros(length(seeds), 2), zeros(length(seeds), 2)
    moved = 0
    for (k, seed) in enumerate(seeds)
        ev = disaster_events(p; seed)
        runs = (run_disasters(p; seed, acting = :never, events = ev), run_disasters(p; seed, acting = :always, events = ev))
        moved += runs[1].losses.month != runs[2].losses.month || runs[1].events != runs[2].events
        for (a, r) in enumerate(runs), x in r.records
            x.warned || continue
            d[k, a] += x.deaths; i[k, a] += x.injured; s[k, a] += x.supply * x.supply_months
        end
    end
    (deaths = d, injuries = i, supply = s, moved = moved)
end

function study(seeds; label)
    n = length(seeds)
    println("\n== ", label, ": ", n, " seeds of 10 years, 120 people")
    worlds = (sourced = DisasterParams(), stress = stress_disasters())
    runs = map(p -> [run_disasters(p; seed = s) for s in seeds], worlds)
    # 1
    free = count(r -> r.catastrophes == 0, runs.sourced)
    q = proportion_interval(free, n)
    println("1. decades with no catastrophe: ", free, "/", n, " = ", round(q.p; digits = 3), " [", round(q.lo; digits = 3), ", ",
            round(q.hi; digits = 3), "] (predicted >= 0.8)")
    # 2
    for (name, p) in pairs(worlds)
        w = warned_pairs(p, seeds)
        cut(m) = sum(m[:, 1]) == 0 ? (NaN, NaN, NaN) : (x = ratio(m[:, 2], m[:, 1]); (1 - x[1], 1 - x[3], 1 - x[2]))
        both = w.deaths .+ w.injuries
        println("2. ", name, ": events moved in ", w.moved, " seeds; warned, idle -> acting: deaths ", Int(sum(w.deaths[:, 1])), " -> ",
                Int(sum(w.deaths[:, 2])), ", injuries ", Int(sum(w.injuries[:, 1])), " -> ", Int(sum(w.injuries[:, 2])),
                "; cut of deaths ", show_i(cut(w.deaths)), ", of injuries ", show_i(cut(w.injuries)),
                ", of both ", show_i(cut(both)), " (>= 0.5), of supply ", show_i(cut(w.supply)), " (0.10 to 0.35)")
    end
    # 3
    for (name, p) in pairs(worlds)
        shares, others, none = Float64[], 0.0, 0
        nod = DisasterParams(; (f => getfield(p, f) for f in fieldnames(DisasterParams))..., guardians = [0, 0, 0, 0])
        for s in seeds
            for x in run_disasters(p; seed = s, acting = :never).records
                x.recorded && x.measured > 0 ? push!(shares, x.bill / x.measured) : (others += x.bill; none += 1)
            end
            others += run_disasters(nod; seed = s, acting = :never).billed + run_disasters(p; seed = s, warnings = false).billed
        end
        inside = proportion_interval(count(x -> 0.15 <= x <= 0.6, shares), length(shares))
        println("3. ", name, ": bill / measured harm over ", length(shares), " events of a warned idle guardian: median ",
                round(median(shares); digits = 3), ", range [", round(minimum(shares); digits = 3), ", ", round(maximum(shares); digits = 3),
                "], in 0.15 to 0.6: ", round(inside.p; digits = 4), " [", round(inside.lo; digits = 4), ", ", round(inside.hi; digits = 4),
                "]; billed without warning or duty: ", others, " (", none, " events with no record)")
    end
    # 4
    a, b = [r.happiness_months for r in runs.sourced], [r.happiness_months for r in runs.stress]
    e = paired_effect(a .- 0.1 .* b; direction = :down)
    println("4. happiness-months lost a decade, sourced ", round(mean(a); digits = 1), ", stress ", round(mean(b); digits = 1),
            "; ratio ", show_i(ratio(a, b)), " (< 0.1); sourced - 0.1 stress below zero beyond z: ", e.significant)
    for (name, r) in pairs(runs)
        m(f) = round(mean(getfield.(r, f)); sigdigits = 3)
        println("   ", name, " a decade: events ", m(:events), ", catastrophes ", m(:catastrophes), ", deaths ", m(:deaths),
                ", injured ", m(:injuries), ", lasting ", m(:lasting), ", supply lost ", m(:supply_lost), ", harm ", m(:harm),
                ", billed ", m(:billed), ", acting cost ", m(:acting_cost), ", false warnings ", m(:false_warnings))
    end
    runs
end

"the cuts left to the lowest sourced figure: injuries cut 0.4 (Sutter and Simmons), and deaths with them"
function low_cut(seeds)
    p = stress_disasters(; cut_death = 0.4, cut_injury = 0.4)
    w = warned_pairs(p, seeds)
    x = ratio(w.deaths[:, 2] .+ w.injuries[:, 2], w.deaths[:, 1] .+ w.injuries[:, 1])
    println("with cuts of 0.4 (stress): deaths and injuries cut ", show_i((1 - x[1], 1 - x[3], 1 - x[2])))
end

function backtests(runs)
    p = DisasterParams()
    supply = mean(r.supply_lost for r in runs) / (p.people * p.months)
    deaths = mean(r.deaths for r in runs) / (p.people * p.months / 12) * 1e5
    println("\nback-tests (docs/CALIBRATION.md 12)")
    println("  touched a year: EM-DAT 175.5e6 / 7.2e9 = ", round(175.5 / 7216; digits = 4), "; World Risk Poll 1 - 0.7^(1/5) = ",
            round(1 - det_pow(0.7, 0.2); digits = 4))
    println("  supply lost a year, model ", round(100supply; digits = 2), "% of supply; EM-DAT damage 196.3e9 / world GDP 72.1e12 = ",
            round(100 * 196.3 / 72132; digits = 2), "%")
    println("  deaths per 100,000 a year, model ", round(deaths; digits = 2), "; UNDRR by warning coverage 0.71 to 4.05 (not opened)")
end

function main()
    first = isempty(ARGS) ? 1 : 100_001
    study(first:(first + 63); label = "predictions")
    runs = study(first:(first + 4095); label = "precision")
    low_cut(first:(first + 4095))
    backtests(runs.sourced)
    open(joinpath(RESULTS, isempty(ARGS) ? "uw15_disasters.csv" : "uw15_disasters_fresh.csv"), "w") do io
        println(io, "world,seed,events,catastrophes,deaths,injuries,lasting,happiness_months,supply_lost,harm,billed,acting_cost,false_warnings")
        for (name, p) in (("sourced", DisasterParams()), ("stress", stress_disasters())), s in first:(first + 63)
            r = run_disasters(p; seed = s)
            println(io, join((name, s, r.events, r.catastrophes, r.deaths, r.injuries, r.lasting, r.happiness_months, r.supply_lost,
                              r.harm, r.billed, r.acting_cost, r.false_warnings), ","))
        end
    end
end

main()
