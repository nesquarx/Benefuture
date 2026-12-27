# UW16 step 3.2 (8.261, B7; P114): each actor is one grown person, judged against the five predictions fixed in COORDINATION before
# any code. `:bf` unified, `:stressed`, the living population, 120 months, births on, paired on seeds. `on` is the world as it is;
# `off` is `actor_person = false`, the build before bit for bit. Readings over the whole run and from the month Benefuture's own
# pricing starts (each arm's own).
# Usage: julia --project=sim -t 4 sim/battery/uw16s_actors.jl --seeds 1701:1732 --out sim/battery/results
#        julia --project=sim sim/battery/uw16s_actors.jl --report sim/battery/results
include(joinpath(@__DIR__, "pop_gates.jl"))
using Statistics, Printf

const UW16S_ARMS = (on = true, off = false)

function uw16s_reading(seed::Integer, on::Bool; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true, actor_person = on)
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true,
                     unified = w.unified)
    e = tr.econ_trace
    lv = e.pop.levels
    start = e.converge_step
    k = clamp(start + 1, 1, length(lv))   # `levels[1]` is the founding state
    after = lv[k:end]
    z = lv[end]
    ap = on ? e.actor_person : nothing
    base = (start = start, acts = length(e.exec_agent), priced = length(e.chosen_step),
            rate = length(e.chosen_step) / steps, rate_after = count(>=(start), e.chosen_step) / max(1, steps - start),
            floor_u = z.floor_u, median_u = z.median_u, floor_h = z.floor_h, median_h = z.median_h, sd_u0 = lv[1].sd_u,
            floor_u_all = mean(x.floor_u for x in lv[2:end]), median_u_all = mean(x.median_u for x in lv[2:end]),
            floor_h_all = mean(x.floor_h for x in lv[2:end]), median_h_all = mean(x.median_h for x in lv[2:end]),
            floor_u_after = mean(x.floor_u for x in after), median_u_after = mean(x.median_u for x in after),
            floor_h_after = mean(x.floor_h for x in after), median_h_after = mean(x.median_h for x in after),
            deaths = e.pop.deaths, births = e.pop.births, alive = e.pop.population_alive, actors_dead = count(e.dead))
    bands = Dict{Symbol,Any}()
    for (name, v) in (("bm", ap === nothing ? zeros(Int, 25) : ap.band_months), ("bd", ap === nothing ? zeros(Int, 25) : ap.band_deaths),
                      ("am", ap === nothing ? zeros(Int, 25) : ap.actor_months), ("ad", ap === nothing ? zeros(Int, 25) : ap.actor_deaths)), i in 1:25
        bands[Symbol(name, i)] = v[i]
    end
    # structural breaches (0 expected): acts without a living grown person, a person twice, a dead actor left with a share or a balance
    breach = ap === nothing ? 0 : ap.acts_unpersoned + (length(ap.person) - length(unique(ap.person))) +
             count(a -> e.dead[a] && (e.act_share[a] != 0 || e.base_share[a] != 0 || any(>(1e-9), e.balance[a, :])), eachindex(e.dead))
    keys_ = [Symbol(n, i) for n in ("bm", "bd", "am", "ad") for i in 1:25]
    merge(base, (breach = breach, lapsed = ap === nothing ? 0 : length(ap.lapsed)), NamedTuple{Tuple(keys_)}(Tuple(bands[k] for k in keys_)))
end

function uw16s_main(args)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "1701:1702"), ":"))
    out = get(opt, "--out", joinpath(@__DIR__, "results"))
    jobs = [(a, s) for s in lo:hi for a in keys(UW16S_ARMS)]
    rows = Vector{Any}(undef, length(jobs))
    mkpath(joinpath(@__DIR__, "state"))
    pt = progress_tracker(joinpath(@__DIR__, "state", "uw16s_actors.progress"), "uw16s_actors", length(jobs); interval = 300.0)
    done = Threads.Atomic{Int}(0)
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed rows[i] = uw16s_reading(jobs[i][2], getfield(UW16S_ARMS, jobs[i][1]))
        progress_tick!(pt, Threads.atomic_add!(done, 1) + 1, string(jobs[i]))
        println("done ", jobs[i], " in ", round(t; digits = 1), " s")
        flush(stdout)
    end
    progress_finish!(pt)
    mkpath(out)
    open(joinpath(out, "uw16s_actors.csv"), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
end

function uw16s_report(dir)
    lines = readlines(joinpath(dir, "uw16s_actors.csv"))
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
    for k in ("start", "acts", "priced", "rate", "rate_after", "floor_u", "median_u", "floor_h", "median_h", "floor_u_all", "median_u_all",
              "floor_h_all", "median_h_all", "floor_u_after", "median_u_after", "floor_h_after", "median_h_after", "deaths", "births", "alive", "actors_dead")
        println("| ", k, " | ", @sprintf("%.3f", mean(col("off", k))), " | ", @sprintf("%.3f", mean(col("on", k))), " | ", ci(col("on", k) .- col("off", k)), " |")
    end
    for k in ("floor_u", "median_u", "floor_u_all", "median_u_all", "floor_u_after", "median_u_after")
        println("| ", k, " in start SDs | | | ", ci((col("on", k) .- col("off", k)) ./ col("off", "sd_u0")), " |")
    end
    for k in ("acts", "rate_after")
        println("| ", k, ", relative | | | ", ci(100 .* (col("on", k) .- col("off", k)) ./ col("off", k)), " % |")
    end
    println("structural breaches ", Int(sum(col("on", "breach"))), "; guardian duties lapsed ", Int(sum(col("on", "lapsed"))))
    tot(p, i) = sum(col("on", string(p, i)))
    obs = sum(tot("ad", i) for i in 1:25)
    for (label, others) in (("the others'", true), ("everyone's", false))
        expd, var_h = 0.0, 0.0
        for i in 1:25
            am = tot("am", i)
            am > 0 || continue
            m, d = tot("bm", i) - (others ? am : 0.0), tot("bd", i) - (others ? tot("ad", i) : 0.0)
            m > 0 || continue
            expd += am * d / m
            var_h += am^2 * d / m^2
        end
        se = sqrt(expd + (others ? var_h : 0.0))
        @printf("actor deaths %d; expected at %s hazard by age %.2f (se %.2f); difference %.2f se\n", obs, label, expd, se, (obs - expd) / se)
    end
    println("actor months by age band (5 years): ", [Int(tot("am", i)) for i in 1:25])
    println("actor deaths by age band: ", [Int(tot("ad", i)) for i in 1:25])
end

if abspath(PROGRAM_FILE) == @__FILE__()
    length(ARGS) >= 2 && ARGS[1] == "--report" ? uw16s_report(ARGS[2]) : uw16s_main(ARGS)
end
