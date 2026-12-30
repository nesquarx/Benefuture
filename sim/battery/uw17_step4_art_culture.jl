# UW17 step 4 (P127; 8.184): art & culture wired into :bf unified (pop = true).
# Paired on fresh seeds 2801:2832 (`on`: art = true, culture = true vs `off`: art = false, culture = false).
# Usage: julia --project=sim sim/battery/uw17_step4_art_culture.jl --seeds 2801:2832 --out sim/battery/results
#        julia --project=sim sim/battery/uw17_step4_art_culture.jl --report sim/battery/results
include(joinpath(@__DIR__, "pop_gates.jl"))
using Statistics, Printf

const UW17_S4_ARMS = (on = (art = true, culture = true),
                      off = (art = false, culture = false))

function uw17_s4_reading(seed::Integer, arm::Symbol; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    t_s = @elapsed begin
        w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true, getfield(UW17_S4_ARMS, arm)...)
        tr = run_coupled(w.econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true,
                         unified = w.unified)
    end
    e = tr.econ_trace
    lv = e.pop.levels
    z = lv[end]
    art_w = tr.art === nothing ? 0 : tr.art.works
    art_mh = tr.art === nothing ? NaN : tr.art.match_honest
    cul_ent = tr.culture === nothing ? NaN : tr.culture.entropy
    cul_mono = tr.culture === nothing ? NaN : tr.culture.monoculture_share
    cul_trig = tr.culture === nothing ? 0 : tr.culture.di_n_triggers
    (secs = t_s,
     acts = length(e.exec_agent),
     art_works = art_w,
     art_match_honest = art_mh,
     culture_entropy = cul_ent,
     culture_mono_share = cul_mono,
     culture_di_n_triggers = cul_trig,
     births = length(e.pop.parents),
     deaths = count(>(0), e.actor_person.died),
     floor_u = z.floor_u,
     median_u = z.median_u,
     floor_h = z.floor_h,
     median_h = z.median_h,
     sd_u0 = lv[1].sd_u,
     gov_acc = tr.gov_acc)
end

function uw17_s4_main(args)
    sr = args[findfirst(==("--seeds"), args) + 1]
    out = args[findfirst(==("--out"), args) + 1]
    lo, hi = parse.(Int, split(sr, ":"))
    jobs = [(a, s) for s in lo:hi for a in (:on, :off)]
    rows = NamedTuple[]
    for (a, s) in jobs
        r = uw17_s4_reading(s, a)
        push!(rows, r)
        println("done (:", a, ", ", s, ") in ", round(r.secs; digits = 1), " s")
        flush(stdout)
    end
    mkpath(out)
    open(joinpath(out, "uw17_step4_art_culture.csv"), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
end

function uw17_s4_report(dir)
    lines = readlines(joinpath(dir, "uw17_step4_art_culture.csv"))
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
        if any(isnan, col("off", k)) || any(isnan, col("on", k))
            println("| ", k, " | ", @sprintf("%.4f", mean(filter(!isnan, col("off", k)))), " | ", @sprintf("%.4f", mean(filter(!isnan, col("on", k)))), " | n/a |")
        else
            println("| ", k, " | ", @sprintf("%.4f", mean(col("off", k))), " | ", @sprintf("%.4f", mean(col("on", k))), " | ",
                    ci(col("on", k) .- col("off", k)), " |")
        end
    end
    for k in ("floor_u", "median_u")
        println("| ", k, " in start SDs | | | ", ci((col("on", k) .- col("off", k)) ./ col("off", "sd_u0")), " |")
    end
    println("acts, relative %: ", ci(100 .* (col("on", "acts") .- col("off", "acts")) ./ max.(col("off", "acts"), 1e-6)))
    println("births, relative %: ", ci(100 .* (col("on", "births") .- col("off", "births")) ./ max.(col("off", "births"), 1e-6)))
end

if abspath(PROGRAM_FILE) == @__FILE__()
    ARGS[1] == "--report" ? uw17_s4_report(ARGS[2]) : uw17_s4_main(ARGS)
end
