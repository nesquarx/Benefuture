# UW16 step 3.3 (8.261, S6; P115): what an act teaches comes from the one who does it, judged against the six predictions fixed in
# COORDINATION before any code. `:bf` unified, `:stressed`, the living population, 120 months, births on, paired on seeds. `on` is
# the world as it is; `off` is `actor_skill = false`, the build of step 3.2 bit for bit. Both arms are read with the measurement
# diagnosis `:work_log` (no random draw, no state written). Readings over the whole run and from the month Benefuture's own pricing
# starts (each arm's own).
# Usage: julia --project=sim -t 4 sim/battery/uw16t_skill.jl --seeds 1801:1832 --out sim/battery/results
#        julia --project=sim sim/battery/uw16t_skill.jl --report sim/battery/results
include(joinpath(@__DIR__, "pop_gates.jl"))
using Statistics, Printf

const UW16T_ARMS = (on = true, off = false)

function uw16t_reading(seed::Integer, on::Bool; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true, actor_skill = on)
    tr = Base.ScopedValues.with(BenefutureSim.POP_DIAG => [:work_log]) do
        run_coupled(w.econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true,
                    unified = w.unified)
    end
    e = tr.econ_trace
    lv = e.pop.levels
    start = e.converge_step
    k = clamp(start + 1, 1, length(lv))   # `levels[1]` is the founding state
    after = lv[k:end]
    z = lv[end]
    base = (start = start, acts = length(e.exec_agent), priced = length(e.chosen_step),
            rate = length(e.chosen_step) / steps, rate_after = count(>=(start), e.chosen_step) / max(1, steps - start),
            floor_u = z.floor_u, median_u = z.median_u, floor_h = z.floor_h, median_h = z.median_h, sd_u0 = lv[1].sd_u,
            floor_u_all = mean(x.floor_u for x in lv[2:end]), median_u_all = mean(x.median_u for x in lv[2:end]),
            floor_h_all = mean(x.floor_h for x in lv[2:end]), median_h_all = mean(x.median_h for x in lv[2:end]),
            floor_u_after = mean(x.floor_u for x in after), median_u_after = mean(x.median_u for x in after),
            floor_h_after = mean(x.floor_h for x in after), median_h_after = mean(x.median_h for x in after),
            deaths = e.pop.deaths, births = e.pop.births, alive = e.pop.population_alive, actors_dead = count(e.dead))
    ap = e.actor_person
    log = e.work_log
    na = length(ap.person)
    acts_of = [count(x -> x.actor == a, log.acts) for a in 1:na]
    acting = [a for a in 1:na if acts_of[a] > 0]
    knows = [sum(x.known for x in log.acts if x.actor == a) / acts_of[a] for a in acting]
    credit = [sum((x.credit for x in log.credits if x.actor == a); init = 0.0) / acts_of[a] for a in acting]
    order = acting[sortperm(knows)]
    k = max(1, length(order) ÷ 3)
    given(set) = sum(x.gain for x in log.acts if x.actor in set) / sum(acts_of[a] for a in set)
    sd = LearningParams().sd
    months(r) = sum(ap.band_months[r]); gained(r) = sum(log.band_gain[r])
    parents = [x.parent for x in e.pop.parents]
    mine = [count(==(ap.person[a]), parents) for a in 1:na]
    merge(base, (breach = sum(x.above for x in log.acts), teach_most = given(order[(end - k + 1):end]), teach_least = given(order[1:k]),
                 gain_work = sum(x.gain for x in log.acts) / sd, gain_children = log.to_children / sd, rank = spearman(knows, credit),
                 per_year_35_45 = 12 * gained(8:9) / months(8:9) / sd, per_year_grown = 12 * gained(1:25) / months(1:25) / sd,
                 actors_with_child = count(>(0), mine), births_top_actor = maximum(mine), births_actors = sum(mine),
                 parents_outside = length(setdiff(unique(parents), ap.person)),
                 scale_low = on ? minimum(e.actor_scale) : 1.0, scale_high = on ? maximum(e.actor_scale) : 1.0))
end

"Spearman's rank correlation, ties sharing their mean rank."
function spearman(x, y)
    rank(v) = [count(<(z), v) + (count(==(z), v) + 1) / 2 for z in v]
    length(x) > 2 && !allequal(x) && !allequal(y) ? cor(rank(x), rank(y)) : 0.0
end

function uw16t_main(args)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "1701:1702"), ":"))
    out = get(opt, "--out", joinpath(@__DIR__, "results"))
    jobs = [(a, s) for s in lo:hi for a in keys(UW16T_ARMS)]
    rows = Vector{Any}(undef, length(jobs))
    mkpath(joinpath(@__DIR__, "state"))
    pt = progress_tracker(joinpath(@__DIR__, "state", "uw16t_skill.progress"), "uw16t_skill", length(jobs); interval = 300.0)
    done = Threads.Atomic{Int}(0)
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed rows[i] = uw16t_reading(jobs[i][2], getfield(UW16T_ARMS, jobs[i][1]))
        progress_tick!(pt, Threads.atomic_add!(done, 1) + 1, string(jobs[i]))
        println("done ", jobs[i], " in ", round(t; digits = 1), " s")
        flush(stdout)
    end
    progress_finish!(pt)
    mkpath(out)
    open(joinpath(out, "uw16t_skill.csv"), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
end

function uw16t_report(dir)
    lines = readlines(joinpath(dir, "uw16t_skill.csv"))
    head = split(lines[1], ",")
    rows = Dict{Tuple{String,Int},Dict{String,Float64}}()
    for l in lines[2:end]
        c = split(l, ",")
        rows[(String(c[1]), parse(Int, c[2]))] = Dict(String(head[i]) => parse(Float64, c[i]) for i in 3:length(c))
    end
    seeds = sort!(unique(last.(keys(rows))))
    n = length(seeds)
    col(a, k) = [rows[(a, s)][k] for s in seeds]
    t = 2.0 * (1 + 1.25 / max(n - 1, 1))
    function ci(x)
        m, se = mean(x), std(x) / sqrt(length(x))
        @sprintf("%.3f [%.3f, %.3f]", m, m - t * se, m + t * se)
    end
    println("seeds ", n, "; mean population SD of understanding at the start ", round(mean(col("on", "sd_u0")); digits = 3))
    println("\n| reading | off | on | on minus off |\n|---|---|---|---|")
    for k in ("start", "acts", "priced", "rate_after", "floor_u", "median_u", "floor_h", "median_h", "floor_u_all", "median_u_all",
              "floor_h_all", "median_h_all", "floor_u_after", "median_u_after", "floor_h_after", "median_h_after", "deaths", "births",
              "alive", "actors_dead", "gain_work", "gain_children", "per_year_35_45", "per_year_grown", "teach_most", "teach_least", "rank", "breach",
              "actors_with_child", "births_top_actor", "births_actors", "parents_outside", "scale_low", "scale_high")
        println("| ", k, " | ", @sprintf("%.4f", mean(col("off", k))), " | ", @sprintf("%.4f", mean(col("on", k))), " | ", ci(col("on", k) .- col("off", k)), " |")
    end
    for k in ("floor_u", "median_u", "floor_u_all", "median_u_all", "floor_u_after", "median_u_after")
        println("| ", k, " in start SDs | | | ", ci((col("on", k) .- col("off", k)) ./ col("off", "sd_u0")), " |")
    end
    println("gain from work, on over off: ", @sprintf("%.3f", sum(col("on", "gain_work")) / sum(col("off", "gain_work"))),
            "; per seed, relative change %: ", ci(100 .* (col("on", "gain_work") .- col("off", "gain_work")) ./ col("off", "gain_work")))
    for a in ("off", "on")
        println(a, ": the third that knows most teaches over the third that knows least, pooled: ",
                @sprintf("%.3f", sum(col(a, "teach_most")) / sum(col(a, "teach_least"))), "; per seed ", ci(col(a, "teach_most") ./ col(a, "teach_least")))
    end
end

if abspath(PROGRAM_FILE) == @__FILE__()
    length(ARGS) >= 2 && ARGS[1] == "--report" ? uw16t_report(ARGS[2]) : uw16t_main(ARGS)
end
