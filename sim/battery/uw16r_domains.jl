# UW16 step 3.1 (8.261, S15; P113): work in all four domains, judged against the five predictions fixed in COORDINATION before any
# code. `:bf` unified, `:stressed`, the living population, 120 months, births on, paired on seeds. `on` is the world as it is;
# `off` is `four_domains = false`, the build before bit for bit. Domains 2 and 4 are the ones that had hazards and no work.
# Usage: julia --project=sim -t 4 sim/battery/uw16r_domains.jl --seeds 1601:1632 --out sim/battery/results
#        julia --project=sim sim/battery/uw16r_domains.jl --report sim/battery/results
include(joinpath(@__DIR__, "pop_gates.jl"))
using Statistics, Printf

const UW16R_ARMS = (on = true, off = false)

function uw16r_reading(seed::Integer, four::Bool; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true, four_domains = four)
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true,
                     unified = w.unified)
    e = tr.econ_trace
    lv = e.pop.levels
    a, z = lv[1], lv[end]
    acts = [count(==(l), e.true_leaf) for l in 1:4]
    new = [d for d in e.disasters if d.domain in (2, 4)]
    old = [d for d in e.disasters if d.domain in (1, 3)]
    (acts = length(e.exec_agent), priced = length(e.chosen_step), acts1 = acts[1], acts2 = acts[2], acts3 = acts[3], acts4 = acts[4],
     floor_u = z.floor_u, median_u = z.median_u, peak_u = z.peak_u, sd_u0 = a.sd_u, floor_h = z.floor_h, median_h = z.median_h,
     deaths = e.pop.deaths, alive = e.pop.population_alive, start = e.converge_step,
     harm_new = sum(Float64[d.measured for d in new]; init = 0.0), dead_new = sum(Int[d.dead for d in new]; init = 0),
     harm_old = sum(Float64[d.measured for d in old]; init = 0.0), dead_old = sum(Int[d.dead for d in old]; init = 0),
     side_hazards = e.side_hazards, worst_drop = maximum(tr.worst_drop))
end

function uw16r_main(args)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "1601:1602"), ":"))
    out = get(opt, "--out", joinpath(@__DIR__, "results"))
    jobs = [(a, s) for s in lo:hi for a in keys(UW16R_ARMS)]
    rows = Vector{Any}(undef, length(jobs))
    mkpath(joinpath(@__DIR__, "state"))
    pt = progress_tracker(joinpath(@__DIR__, "state", "uw16r_domains.progress"), "uw16r_domains", length(jobs); interval = 300.0)
    done = Threads.Atomic{Int}(0)
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed rows[i] = uw16r_reading(jobs[i][2], getfield(UW16R_ARMS, jobs[i][1]))
        progress_tick!(pt, Threads.atomic_add!(done, 1) + 1, string(jobs[i]))
        println("done ", jobs[i], " in ", round(t; digits = 1), " s")
        flush(stdout)
    end
    progress_finish!(pt)
    mkpath(out)
    open(joinpath(out, "uw16r_domains.csv"), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
end

function uw16r_report(dir)
    lines = readlines(joinpath(dir, "uw16r_domains.csv"))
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
    for k in ("floor_u", "median_u", "floor_h", "median_h", "deaths", "alive", "acts", "priced", "start", "harm_new", "dead_new",
              "harm_old", "dead_old", "side_hazards", "worst_drop", "peak_u")
        println("| ", k, " | ", @sprintf("%.3f", mean(col("off", k))), " | ", @sprintf("%.3f", mean(col("on", k))), " | ", ci(col("on", k) .- col("off", k)), " |")
    end
    for k in ("floor_u", "median_u")
        println("| ", k, " in start SDs | | | ", ci((col("on", k) .- col("off", k)) ./ col("off", "sd_u0")), " |")
    end
    println("| acts, relative | | | ", ci(100 .* (col("on", "acts") .- col("off", "acts")) ./ col("off", "acts")), " % |")
    for a in ("off", "on")
        shares = [100 .* col(a, "acts$l") ./ sum(col(a, "acts$k") for k in 1:4) for l in 1:4]
        println(a, ": share of acts by domain, %: ", join(ci.(shares), "; "), "; least share in any seed ",
                round(minimum(minimum.(shares)); digits = 1), "; seeds with every domain at 15% or more: ",
                count(i -> all(shares[l][i] >= 15 for l in 1:4), 1:n), " of ", n)
    end
end

if abspath(PROGRAM_FILE) == @__FILE__()
    length(ARGS) >= 2 && ARGS[1] == "--report" ? uw16r_report(ARGS[2]) : uw16r_main(ARGS)
end
