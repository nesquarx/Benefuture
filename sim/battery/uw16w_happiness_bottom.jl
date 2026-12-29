# UW16 step 3.5b (8.261; P118): happiness has a bottom under unmet-basics shortages, judged against the five predictions fixed in
# COORDINATION before any code (`f190b47b`). `:bf` unified, `:stressed`, the living population, 120 months, births on, paired on seeds.
# `on` is `happiness_bottom = true`; `off` is `happiness_bottom = false`, the build before bit for bit.
# Usage: julia --project=sim -t 1 sim/battery/uw16w_happiness_bottom.jl --seeds 2101:2132 --out sim/battery/results
#        julia --project=sim sim/battery/uw16w_happiness_bottom.jl --report sim/battery/results
include(joinpath(@__DIR__, "pop_gates.jl"))
using Statistics, Printf

const UW16W_ARMS = (on = true, off = false)

function uw16w_reading(seed::Integer, on::Bool; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true, happiness_bottom = on)
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true,
                     unified = w.unified)
    e = tr.econ_trace
    lv = e.pop.levels
    z = lv[end]
    unmet_months = e.living_supply === nothing ? 0 : e.living_supply.unmet_months
    unmet_harm_sum = e.living_supply === nothing ? 0.0 : e.living_supply.unmet_harm
    (acts = length(e.exec_agent), priced = length(e.chosen_step),
     floor_u = z.floor_u, median_u = z.median_u, floor_h = z.floor_h, median_h = z.median_h,
     sd_u0 = lv[1].sd_u, deaths = e.pop.deaths, births = e.pop.births, alive = e.pop.population_alive,
     unmet_months = unmet_months, unmet_harm = unmet_harm_sum)
end

function uw16w_main(args)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "2101:2102"), ":"))
    out = get(opt, "--out", joinpath(@__DIR__, "results"))
    csv_name = get(opt, "--name", "uw16w_happiness_bottom.csv")
    jobs = [(a, s) for s in lo:hi for a in keys(UW16W_ARMS)]
    rows = Vector{Any}(undef, length(jobs))
    mkpath(joinpath(@__DIR__, "state"))
    pt = progress_tracker(joinpath(@__DIR__, "state", "uw16w_happiness_bottom.progress"), "uw16w_happiness_bottom", length(jobs); interval = 300.0)
    done = Threads.Atomic{Int}(0)
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed rows[i] = uw16w_reading(jobs[i][2], getfield(UW16W_ARMS, jobs[i][1]))
        progress_tick!(pt, Threads.atomic_add!(done, 1) + 1, string(jobs[i]))
        println("done ", jobs[i], " in ", round(t; digits = 1), " s")
        flush(stdout)
    end
    progress_finish!(pt)
    mkpath(out)
    open(joinpath(out, csv_name), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for ((a, s), r) in zip(jobs, rows)
            println(io, a, ",", s, ",", join(values(r), ","))
        end
    end
    println("wrote ", joinpath(out, csv_name), " (", length(rows), " rows)")
end

function uw16w_report(dir::AbstractString; csv_name::AbstractString = "uw16w_happiness_bottom.csv")
    lines = readlines(joinpath(dir, csv_name))
    hdr = split(lines[1], ",")
    idx(k) = findfirst(==(k), hdr)
    by = Dict{Tuple{String,Int},Dict{String,Float64}}()
    seeds = Int[]
    for ln in lines[2:end]
        parts = split(ln, ",")
        a = String(parts[1]); s = parse(Int, parts[2])
        s in seeds || push!(seeds, s)
        by[(a, s)] = Dict(hdr[j] => parse(Float64, parts[j]) for j in 3:length(hdr))
    end
    sort!(seeds)
    println("=== UW16w report: ", csv_name, " (n=", length(seeds), ") ===")
    med_h_on  = [by[("on", s)]["median_h"] for s in seeds]
    med_h_off = [by[("off", s)]["median_h"] for s in seeds]
    fl_h_on   = [by[("on", s)]["floor_h"] for s in seeds]
    fl_h_off  = [by[("off", s)]["floor_h"] for s in seeds]
    println(@sprintf("median_h on:  min=%.2f max=%.2f sd=%.2f mean=%.2f", minimum(med_h_on), maximum(med_h_on), std(med_h_on), mean(med_h_on)))
    println(@sprintf("median_h off: min=%.2f max=%.2f sd=%.2f mean=%.2f", minimum(med_h_off), maximum(med_h_off), std(med_h_off), mean(med_h_off)))
    println(@sprintf("floor_h  on:  min=%.2f max=%.2f sd=%.2f mean=%.2f", minimum(fl_h_on), maximum(fl_h_on), std(fl_h_on), mean(fl_h_on)))
    println(@sprintf("floor_h  off: min=%.2f max=%.2f sd=%.2f mean=%.2f", minimum(fl_h_off), maximum(fl_h_off), std(fl_h_off), mean(fl_h_off)))
    zero_unmet = [s for s in seeds if by[("on", s)]["unmet_months"] == 0.0 && by[("off", s)]["unmet_months"] == 0.0]
    println("zero-unmet seeds: ", length(zero_unmet), "/", length(seeds),
            "  max |d_median_h|=", isempty(zero_unmet) ? 0.0 : maximum(abs(by[("on", s)]["median_h"] - by[("off", s)]["median_h"]) for s in zero_unmet),
            "  max |d_floor_h|=", isempty(zero_unmet) ? 0.0 : maximum(abs(by[("on", s)]["floor_h"] - by[("off", s)]["floor_h"]) for s in zero_unmet))
    for (k, scale, margin) in [("floor_u", 10.0, 0.05), ("median_u", 10.0, 0.05), ("deaths", 1.0, 1.0)]
        d = [(by[("on", s)][k] - by[("off", s)][k]) / scale for s in seeds]
        eq = equivalent(d; margin = margin, z = 2.0)
        println(@sprintf("  %-10s diff=%+.4f [%+.4f, %+.4f] equiv(±%.2f)=%s", k, eq.mean, eq.lo, eq.hi, margin, eq.equivalent))
    end
    d_acts = [(by[("on", s)]["acts"] - by[("off", s)]["acts"]) / by[("off", s)]["acts"] for s in seeds]
    eq_a = equivalent(d_acts; margin = 0.05, z = 2.0)
    println(@sprintf("  %-10s diff=%+.4f [%+.4f, %+.4f] equiv(±0.05)=%s", "acts_rel", eq_a.mean, eq_a.lo, eq_a.hi, eq_a.equivalent))
    println("  below bottom (26.0) on:  ", count(<(26.0), med_h_on), "/", length(seeds))
    println("  below bottom (26.0) off: ", count(<(26.0), med_h_off), "/", length(seeds))
end

if !isempty(ARGS) && ARGS[1] == "--report"
    uw16w_report(length(ARGS) >= 2 ? ARGS[2] : joinpath(@__DIR__, "results");
                 csv_name = length(ARGS) >= 3 ? ARGS[3] : "uw16w_happiness_bottom.csv")
elseif abspath(PROGRAM_FILE) == @__FILE__
    uw16w_main(ARGS)
end
