# UW17 step 3 (P126; 8.107): measurement chains wired into :bf unified (pop = true).
# Paired on fresh seeds 2701:2732 (`on`: chain_attrib=[0.5,1.0], chain_mode=:domain vs `off`: [1.0], :single).
# Usage: julia --project=sim sim/battery/uw17_step3_chains.jl --seeds 2701:2732 --out sim/battery/results
#        julia --project=sim sim/battery/uw17_step3_chains.jl --report sim/battery/results
include(joinpath(@__DIR__, "pop_gates.jl"))
using Statistics, Printf

const UW17_S3_ARMS = (on = (chains = true,),
                      off = (chains = false,))

function uw17_s3_reading(seed::Integer, arm::Symbol; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    t_s = @elapsed begin
        w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true, getfield(UW17_S3_ARMS, arm)...)
        tr = run_coupled(w.econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true,
                         unified = w.unified)
    end
    e = tr.econ_trace
    lv = e.pop.levels
    z = lv[end]
    demoted_biased = length(e.chain_demoted) >= 2 ? Int(e.chain_demoted[1]) : 0
    kept_honest = length(e.chain_demoted) >= 2 ? Int(!e.chain_demoted[2]) : 1
    mean_bias = isempty(e.chain_bias) ? 0.0 : mean(e.chain_bias)
    (secs = t_s,
     acts = length(e.exec_agent),
     chain_audits = e.chain_audits,
     demoted_biased = demoted_biased,
     kept_honest = kept_honest,
     mean_chain_bias = mean_bias,
     births = length(e.pop.parents),
     deaths = count(>(0), e.actor_person.died),
     floor_u = z.floor_u,
     median_u = z.median_u,
     floor_h = z.floor_h,
     median_h = z.median_h,
     sd_u0 = lv[1].sd_u,
     gov_acc = tr.gov_acc)
end

function uw17_s3_main(args)
    sr = args[findfirst(==("--seeds"), args) + 1]
    out = args[findfirst(==("--out"), args) + 1]
    lo, hi = parse.(Int, split(sr, ":"))
    jobs = [(a, s) for s in lo:hi for a in (:on, :off)]
    rows = NamedTuple[]
    for (a, s) in jobs
        r = uw17_s3_reading(s, a)
        push!(rows, r)
        println("done (:", a, ", ", s, ") in ", round(r.secs; digits = 1), " s")
        flush(stdout)
    end
    mkpath(out)
    open(joinpath(out, "uw17_step3_chains.csv"), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
end

function uw17_s3_report(dir)
    lines = readlines(joinpath(dir, "uw17_step3_chains.csv"))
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
    println("acts, relative %: ", ci(100 .* (col("on", "acts") .- col("off", "acts")) ./ max.(col("off", "acts"), 1e-6)))
    println("births, relative %: ", ci(100 .* (col("on", "births") .- col("off", "births")) ./ max.(col("off", "births"), 1e-6)))
end

if abspath(PROGRAM_FILE) == @__FILE__()
    ARGS[1] == "--report" ? uw17_s3_report(ARGS[2]) : uw17_s3_main(ARGS)
end
