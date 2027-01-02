# UW17 step 5 (P128; 8.86): community accession wired into :bf unified (pop = true).
# Paired on fresh seeds 2901:2932 (`on`: accession = true vs `off`: accession = false).
# Usage: julia --project=sim sim/battery/uw17_step5_accession.jl --seeds 2901:2932 --shard 1 --out sim/battery/results
#        julia --project=sim sim/battery/uw17_step5_accession.jl --report sim/battery/results
include(joinpath(@__DIR__, "pop_gates.jl"))
using Statistics, Printf

const UW17_S5_ARMS = (on = (accession = true,),
                      off = (accession = false,))

function uw17_s5_reading(seed::Integer, arm::Symbol; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    t_s = @elapsed begin
        w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true, getfield(UW17_S5_ARMS, arm)...)
        tr = run_coupled(w.econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true,
                         unified = w.unified)
    end
    e = tr.econ_trace
    lv = e.pop.levels
    z = lv[end]
    (secs = t_s,
     acts = length(e.exec_agent),
     accessions_admitted = e.pop.accessions_admitted,
     accessions_refused = e.pop.accessions_refused,
     pop_total = e.pop.population_total,
     unrostered = e.actor_person.unrostered,
     minted_joining = e.actor_person.minted_joining,
     births = length(e.pop.parents),
     deaths = count(>(0), e.actor_person.died),
     floor_u = z.floor_u,
     median_u = z.median_u,
     floor_h = z.floor_h,
     median_h = z.median_h,
     sd_u0 = lv[1].sd_u,
     gov_acc = tr.gov_acc)
end

function uw17_s5_main(args)
    si = findfirst(==("--seeds"), args)
    oi = findfirst(==("--out"), args)
    shi = findfirst(==("--shard"), args)
    sr = args[si + 1]
    out = args[oi + 1]
    shard = shi === nothing ? nothing : args[shi + 1]
    lo, hi = parse.(Int, split(sr, ":"))
    jobs = [(a, s) for s in lo:hi for a in (:on, :off)]
    rows = NamedTuple[]
    for (a, s) in jobs
        r = uw17_s5_reading(s, a)
        push!(rows, r)
        println("done (:", a, ", ", s, ") in ", round(r.secs; digits = 1), " s")
        flush(stdout)
    end
    mkpath(out)
    fname = shard === nothing ? "uw17_step5_accession.csv" : "uw17_step5_accession.$(shard).csv"
    open(joinpath(out, fname), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
end

function uw17_s5_report(dir)
    lines = readlines(joinpath(dir, "uw17_step5_accession.csv"))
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
    ARGS[1] == "--report" ? uw17_s5_report(ARGS[2]) : uw17_s5_main(ARGS)
end
