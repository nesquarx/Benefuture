# UW16 step 3.6 (8.253 item 2, 8.261; P119): time has a price, people choose whether to work, and BodyParams.use is read
# from actual work/time. Paired on fresh seeds 2201:2232 (`on`: work_time = true vs `off`: work_time = false).
# Usage: julia --project=sim sim/battery/uw16x_work_time.jl --seeds 2201:2232 --out sim/battery/results
#        julia --project=sim sim/battery/uw16x_work_time.jl --report sim/battery/results
include(joinpath(@__DIR__, "pop_gates.jl"))
using Statistics, Printf

const UW16X_ARMS = (on = (work_time = true,), off = (work_time = false,))

function uw16x_run(seed::Integer, arm::Symbol; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true, getfield(UW16X_ARMS, arm)...)
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true,
                     unified = w.unified)
    w, tr.econ_trace
end

function uw16x_reading(seed::Integer, arm::Symbol; steps::Integer = 120)
    t_s = @elapsed (w, e) = uw16x_run(seed, arm; steps = steps)
    lv = e.pop.levels
    z = lv[end]
    has_wt = hasproperty(e, :work_time)
    wt = has_wt ? e.work_time : nothing
    (secs = t_s,
     acts = length(e.exec_agent),
     priced = length(e.chosen_step),
     births = length(e.pop.parents),
     deaths = count(>(0), e.actor_person.died),
     floor_u = z.floor_u,
     median_u = z.median_u,
     floor_h = z.floor_h,
     median_h = z.median_h,
     sd_u0 = lv[1].sd_u,
     worker_share = has_wt ? wt.worker_share : 0.0,
     mean_use = has_wt ? wt.mean_use : 0.5,
     use_working = has_wt ? wt.use_working : 0.5,
     use_idle = has_wt ? wt.use_idle : 0.5,
     forgot_working = has_wt ? wt.forgot_working : 0.0,
     forgot_idle = has_wt ? wt.forgot_idle : 0.0,
     dep_work_share = has_wt ? wt.dep_work_share : 0.0,
     nodep_work_share = has_wt ? wt.nodep_work_share : 0.0,
     proposals_total = has_wt ? wt.proposals_total : 10 * steps)
end

function uw16x_main(args)
    sr = args[findfirst(==("--seeds"), args) + 1]
    out = args[findfirst(==("--out"), args) + 1]
    lo, hi = parse.(Int, split(sr, ":"))
    jobs = [(a, s) for s in lo:hi for a in (:on, :off)]
    rows = NamedTuple[]
    for (a, s) in jobs
        t = @elapsed r = uw16x_reading(s, a)
        push!(rows, r)
        println("done (:", a, ", ", s, ") in ", round(t; digits = 1), " s")
        flush(stdout)
    end
    mkpath(out)
    open(joinpath(out, "uw16x_work_time.csv"), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
end

function uw16x_report(dir)
    lines = readlines(joinpath(dir, "uw16x_work_time.csv"))
    head = split(lines[1], ",")
    rows = Dict{Tuple{String,Int},Dict{String,Float64}}()
    for l in lines[2:end]
        c = split(l, ",")
        rows[(String(c[1]), parse(Int, c[2]))] = Dict(String(head[i]) => parse(Float64, c[i]) for i in 3:length(c))
    end
    ss = sort!([k[2] for k in keys(rows) if k[1] == "on"])
    col(a, k) = [rows[(a, s)][k] for s in ss]
    function ci(x)
        m, se = mean(x), std(x) / sqrt(length(x))
        t = 2.0 * (1 + 1.25 / max(length(x) - 1, 1))
        @sprintf("%.3f [%.3f, %.3f]", m, m - t * se, m + t * se)
    end
    println("seeds ", length(ss), "; mean sd_u0 = ", round(mean(col("on", "sd_u0")); digits = 3))
    println("\n| reading | off | on | on minus off |\n|---|---|---|---|")
    for k in head[3:end]
        k = String(k)
        println("| ", k, " | ", @sprintf("%.4f", mean(col("off", k))), " | ", @sprintf("%.4f", mean(col("on", k))), " | ",
                ci(col("on", k) .- col("off", k)), " |")
    end
    for k in ("floor_u", "median_u")
        println("| ", k, " in start SDs | | | ", ci((col("on", k) .- col("off", k)) ./ col("off", "sd_u0")), " |")
    end
    for k in ("acts", "births")
        println(k, ", relative %: ", ci(100 .* (col("on", k) .- col("off", k)) ./ max.(col("off", k), 1e-6)))
    end
    println("\non: worker_share = ", ci(col("on", "worker_share")))
    println("on: mean_use = ", ci(col("on", "mean_use")))
    println("on: dep_work_share = ", ci(col("on", "dep_work_share")), " vs nodep = ", ci(col("on", "nodep_work_share")))
    println("on: use_working = ", ci(col("on", "use_working")), " vs use_idle = ", ci(col("on", "use_idle")))
    println("on: forgot_working = ", ci(col("on", "forgot_working")), " vs forgot_idle = ", ci(col("on", "forgot_idle")))
end

if abspath(PROGRAM_FILE) == @__FILE__()
    ARGS[1] == "--report" ? uw16x_report(ARGS[2]) : uw16x_main(ARGS)
end
