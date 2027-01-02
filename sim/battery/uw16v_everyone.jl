# UW16 step 3.5 (8.72, 8.186, 8.257, 8.261; P117): every living grown person can act, judged against the six predictions fixed in
# COORDINATION before any code. `:bf` unified, `:stressed`, the living population, 120 months, births on, paired on seeds. `on` is
# the world as it is (the roster holds everyone grown, each grown at the start holding the endowment of 20); `off` is
# `everyone = false`, the build of step 3.4b bit for bit; `total` (first 8 seeds) shares the old total of 240 among those grown at
# the start, to show what that choice does. Read with the measurement diagnosis `:work_log` (no random draw, no state written).
# Seconds a run are timed apart, one run at a time without the diagnosis, after compiling (`--time`).
# Usage: julia --project=sim -t 4 sim/battery/uw16v_everyone.jl --seeds 2001:2032 --out sim/battery/results
#        julia --project=sim sim/battery/uw16v_everyone.jl --time 2001:2004
#        julia --project=sim sim/battery/uw16v_everyone.jl --report sim/battery/results
include(joinpath(@__DIR__, "pop_gates.jl"))
using Statistics, Printf

const UW16V_ARMS = (on = (;), off = (everyone = false,), total = (endowment_total = 240.0,))
const UW16V_TOTAL_SEEDS = 8

function uw16v_run(seed::Integer, arm::Symbol; steps::Integer = 120, diag = [:work_log])
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true, getfield(UW16V_ARMS, arm)...)
    tr = Base.ScopedValues.with(BenefutureSim.POP_DIAG => diag) do
        run_coupled(w.econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true,
                    unified = w.unified)
    end
    w, tr.econ_trace
end

"Gini coefficient of non-negative amounts."
function gini(x)
    s = sort(max.(x, 0.0); alg = MergeSort)
    n, t = length(s), sum(s)
    n == 0 || t <= 0 ? 0.0 : sum((2i - n - 1) * s[i] for i in 1:n) / (n * t)
end
"Share of the whole held by the top tenth."
top_tenth(x) = (s = sort(max.(x, 0.0); rev = true, alg = MergeSort); sum(s) <= 0 ? 0.0 : sum(s[1:max(1, length(s) ÷ 10)]) / sum(s))

function uw16v_reading(seed::Integer, arm::Symbol; steps::Integer = 120)
    w, e = uw16v_run(seed, arm; steps = steps)
    ap = e.actor_person
    lv = e.pop.levels
    z = lv[end]
    slots = [a for a in eachindex(ap.person) if ap.person[a] > 0]      # everyone who was ever an actor
    born = e.born_step
    founders = [a for a in slots if born[a] == 0]
    joiners = [a for a in slots if born[a] > 0]
    months(a) = (ap.died[a] > 0 ? ap.died[a] : steps) - born[a]
    acts = zeros(Int, length(ap.person))
    for a in e.exec_agent
        acts[a] += 1
    end
    income = e.credit_pos .- e.credit_neg
    per_year(set, x) = isempty(set) ? 0.0 : 12 * sum(x[a] for a in set) / max(1, sum(months(a) for a in set))
    refused(set) = sum((ap.refused_price[a] for a in set); init = 0) / max(1, sum((ap.proposed[a] for a in set); init = 0))
    early = [a for a in joiners if born[a] <= 96]
    acted_early = [a for a in early if any(e.exec_agent[i] == a && e.exec_step[i] <= born[a] + 24 for i in eachindex(e.exec_agent))]
    births = e.pop.parents
    bykind = Dict{Int,Int}()
    for x in births
        bykind[x.parent] = get(bykind, x.parent, 0) + 1
    end
    deceivers = [a for a in slots if w.econ.deceit[a] > 0]
    honest = [a for a in slots if w.econ.deceit[a] == 0]
    found(set) = isempty(set) ? 0.0 : count(a -> e.deceptions[a] > 0, set) / length(set)
    (actors = length(slots), founders = length(founders), joiners = length(joiners), unrostered = ap.unrostered, phantom = ap.phantom,
     minted_joining = ap.minted_joining, acts = length(e.exec_agent), priced = length(e.chosen_step),
     acting = count(>(0), acts), share_acting = count(a -> acts[a] > 0, slots) / max(1, length(slots)),
     acts_gini = gini(Float64[acts[a] for a in slots]), acts_top = top_tenth(Float64[acts[a] for a in slots]),
     income_total = sum(income[a] for a in slots), income_gini = gini([income[a] for a in slots]), income_top = top_tenth([income[a] for a in slots]),
     share_earning = count(a -> income[a] > 0, slots) / max(1, length(slots)),
     founder_acts_year = per_year(founders, acts), joiner_acts_year = per_year(joiners, acts),
     founder_income_year = per_year(founders, income), joiner_income_year = per_year(joiners, income),
     founder_refused = refused(founders), joiner_refused = refused(joiners),
     founder_proposed = sum((ap.proposed[a] for a in founders); init = 0), joiner_proposed = sum((ap.proposed[a] for a in joiners); init = 0),
     joined_early = length(early), acted_within_two_years = length(early) == 0 ? 0.0 : length(acted_early) / length(early),
     births = e.pop.births, parents = length(bykind), most_births = maximum(values(bykind); init = 0),
     deceivers = length(deceivers), deceivers_found = found(deceivers), honest_marked = found(honest),
     records = isempty(slots) ? 0.0 : sum(ap.records[a] for a in slots) / length(slots),
     floor_u = z.floor_u, median_u = z.median_u, floor_h = z.floor_h, median_h = z.median_h, peak_u = z.peak_u, sd_u0 = lv[1].sd_u,
     deaths = e.pop.deaths, alive = e.pop.population_alive, actors_dead = count(e.dead[a] for a in slots))
end

function uw16v_main(args)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "2001:2002"), ":"))
    out = get(opt, "--out", joinpath(@__DIR__, "results"))
    jobs = vcat([(a, s) for s in lo:hi for a in (:on, :off)], [(:total, s) for s in lo:min(hi, lo + UW16V_TOTAL_SEEDS - 1)])
    rows = Vector{Any}(undef, length(jobs))
    mkpath(joinpath(@__DIR__, "state"))
    pt = progress_tracker(joinpath(@__DIR__, "state", "uw16v_everyone.progress"), "uw16v_everyone", length(jobs); interval = 300.0)
    done = Threads.Atomic{Int}(0)
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed rows[i] = uw16v_reading(jobs[i][2], jobs[i][1])
        progress_tick!(pt, Threads.atomic_add!(done, 1) + 1, string(jobs[i]))
        println("done ", jobs[i], " in ", round(t; digits = 1), " s")
        flush(stdout)
    end
    progress_finish!(pt)
    mkpath(out)
    open(joinpath(out, "uw16v_everyone.csv"), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
end

function uw16v_time(range)
    lo, hi = parse.(Int, split(range, ":"))
    uw16v_run(lo, :on; diag = Symbol[]); uw16v_run(lo, :off; diag = Symbol[])      # compile
    for s in lo:hi, a in (:off, :on)
        t = @elapsed uw16v_run(s, a; diag = Symbol[])
        println("seconds ", a, " ", s, " ", round(t; digits = 2))
    end
end

function uw16v_report(dir)
    lines = readlines(joinpath(dir, "uw16v_everyone.csv"))
    head = split(lines[1], ",")
    rows = Dict{Tuple{String,Int},Dict{String,Float64}}()
    for l in lines[2:end]
        c = split(l, ",")
        rows[(String(c[1]), parse(Int, c[2]))] = Dict(String(head[i]) => parse(Float64, c[i]) for i in 3:length(c))
    end
    seeds(a) = sort!([k[2] for k in keys(rows) if k[1] == a])
    col(a, k, ss = seeds(a)) = [rows[(a, s)][k] for s in ss]
    function ci(x)
        m, se = mean(x), std(x) / sqrt(length(x))
        t = 2.0 * (1 + 1.25 / max(length(x) - 1, 1))
        @sprintf("%.3f [%.3f, %.3f]", m, m - t * se, m + t * se)
    end
    all = seeds("on")
    println("seeds ", length(all), " (total arm ", length(seeds("total")), "); mean population SD of understanding at the start ",
            round(mean(col("on", "sd_u0")); digits = 3))
    for (b, ss) in (("off", all), ("total", seeds("total")))
        isempty(ss) && continue
        println("\n| reading | ", b, " | on | on minus ", b, " |\n|---|---|---|---|")
        for k in head[3:end]
            k = String(k)
            println("| ", k, " | ", @sprintf("%.4f", mean(col(b, k, ss))), " | ", @sprintf("%.4f", mean(col("on", k, ss))), " | ",
                    ci(col("on", k, ss) .- col(b, k, ss)), " |")
        end
        for k in ("floor_u", "median_u")
            println("| ", k, " in start SDs | | | ", ci((col("on", k, ss) .- col(b, k, ss)) ./ col(b, "sd_u0", ss)), " |")
        end
        for k in ("acts", "births")
            println(k, ", relative %: ", ci(100 .* (col("on", k, ss) .- col(b, k, ss)) ./ col(b, k, ss)))
        end
    end
    println("\non: most births by one person ", ci(col("on", "most_births")), "; off: ", ci(col("off", "most_births")))
    println("on: share of early joiners acting within two years ", ci(col("on", "acted_within_two_years")))
    println("on: unrostered ", sum(col("on", "unrostered")), ", phantom ", sum(col("on", "phantom")), ", minted by joining ", sum(col("on", "minted_joining")))
end

if abspath(PROGRAM_FILE) == @__FILE__()
    ARGS[1] == "--report" ? uw16v_report(ARGS[2]) : ARGS[1] == "--time" ? uw16v_time(ARGS[2]) : uw16v_main(ARGS)
end
