# UW16 stage 5 (8.240; P122): paired :bf vs like-for-like :status_quo (`pop = true`, `:stressed`, 120 months).
# Usage: julia --project=sim sim/battery/uw16_stage5_sq.jl --seeds 2501:2532 --out sim/battery/results
#        julia --project=sim sim/battery/uw16_stage5_sq.jl --report sim/battery/results
include(joinpath(@__DIR__, "pop_gates.jl"))
using Statistics, Printf

function uw16s5_reading(seed::Integer, arm::Symbol; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    t_s = @elapsed begin
        w = world(seed; arm = arm, stress = :stressed, steps = steps, decisions = h.decisions, pop = true)
        tr = run_coupled(w.econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true,
                         unified = w.unified)
    end
    e = tr.econ_trace
    ap = e.actor_person
    lv = e.pop.levels
    z = lv[end]
    slots = [a for a in eachindex(ap.person) if ap.person[a] > 0]
    deceivers = [a for a in slots if w.econ.deceit[a] > 0]
    dec_found = isempty(deceivers) ? 0.0 : count(a -> e.deceptions[a] > 0, deceivers) / length(deceivers)
    (secs = t_s,
     acts = length(e.exec_agent),
     acts_24 = count(<=(24), e.exec_step),
     births = length(e.pop.parents),
     deaths = count(>(0), ap.died),
     floor_u = z.floor_u,
     median_u = z.median_u,
     floor_h = z.floor_h,
     median_h = z.median_h,
     sd_u0 = lv[1].sd_u,
     deceivers_found = dec_found,
     gov_acc = tr.gov_acc)
end

function uw16s5_main(args)
    sr = args[findfirst(==("--seeds"), args) + 1]
    out = args[findfirst(==("--out"), args) + 1]
    lo, hi = parse.(Int, split(sr, ":"))
    jobs = [(a, s) for s in lo:hi for a in (:bf, :status_quo)]
    rows = NamedTuple[]
    for (a, s) in jobs
        r = uw16s5_reading(s, a)
        push!(rows, r)
        println("done (:", a, ", ", s, ") in ", round(r.secs; digits = 1), " s")
        flush(stdout)
    end
    mkpath(out)
    open(joinpath(out, "uw16_stage5_sq.csv"), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
end

function uw16s5_report(dir)
    lines = readlines(joinpath(dir, "uw16_stage5_sq.csv"))
    head = split(lines[1], ",")
    rows = Dict{Tuple{String,Int},Dict{String,Float64}}()
    for l in lines[2:end]
        c = split(l, ",")
        rows[(String(c[1]), parse(Int, c[2]))] = Dict(String(head[i]) => parse(Float64, c[i]) for i in 3:length(c))
    end
    ss = sort!([k[2] for k in keys(rows) if k[1] == "bf"])
    col(a, k) = [rows[(a, s)][k] for s in ss]
    function ci(x)
        m, se = mean(x), std(x) / sqrt(length(x))
        t = 2.0 * (1 + 1.25 / max(length(x) - 1, 1))
        @sprintf("%.3f [%.3f, %.3f]", m, m - t * se, m + t * se)
    end
    println("seeds ", length(ss), "; mean sd_u0 = ", round(mean(col("bf", "sd_u0")); digits = 3))
    println("\n| reading | status_quo | bf | bf minus sq |\n|---|---|---|---|")
    for k in head[3:end]
        k = String(k)
        println("| ", k, " | ", @sprintf("%.4f", mean(col("status_quo", k))), " | ", @sprintf("%.4f", mean(col("bf", k))), " | ",
                ci(col("bf", k) .- col("status_quo", k)), " |")
    end
    for k in ("floor_u", "median_u")
        println("| ", k, " in start SDs | | | ", ci((col("bf", k) .- col("status_quo", k)) ./ col("status_quo", "sd_u0")), " |")
    end
    println("acts_24 ratio (bf / sq): ", ci(col("bf", "acts_24") ./ max.(col("status_quo", "acts_24"), 1.0)))
    println("acts, relative %: ", ci(100 .* (col("bf", "acts") .- col("status_quo", "acts")) ./ max.(col("status_quo", "acts"), 1e-6)))
end

if abspath(PROGRAM_FILE) == @__FILE__()
    ARGS[1] == "--report" ? uw16s5_report(ARGS[2]) : uw16s5_main(ARGS)
end
