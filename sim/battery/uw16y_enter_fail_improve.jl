# UW16 step 3.7 (8.261 step 7; P120): agents enter, fail, and improve.
# Measures newcomer entry, higher price-refusal (fail), and Y1 -> Y2-3 longitudinal improvement against veterans.
# Usage: julia --project=sim sim/battery/uw16y_enter_fail_improve.jl --seeds 2301:2332 --out sim/battery/results
#        julia --project=sim sim/battery/uw16y_enter_fail_improve.jl --report sim/battery/results
include(joinpath(@__DIR__, "pop_gates.jl"))
using Statistics, Printf

function uw16y_reading(seed::Integer; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    t_s = @elapsed begin
        w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true)
        tr = Base.ScopedValues.with(BenefutureSim.POP_DIAG => [:work_log]) do
            run_coupled(w.econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true,
                        unified = w.unified)
        end
    end
    e = tr.econ_trace
    ap = e.actor_person
    born = e.born_step
    slots = [a for a in eachindex(ap.person) if ap.person[a] > 0]
    founders = [a for a in slots if born[a] == 0]
    joiners = [a for a in slots if born[a] > 0]
    early = [a for a in joiners if born[a] <= steps - 24]
    acted_early = [a for a in early if any(e.exec_agent[i] == a && e.exec_step[i] <= born[a] + 24 for i in eachindex(e.exec_agent))]
    j36 = [a for a in joiners if born[a] <= steps - 36 && (ap.died[a] == 0 || ap.died[a] >= born[a] + 36)]
    refused(set) = sum((ap.refused_price[a] for a in set); init = 0) / max(1, sum((ap.proposed[a] for a in set); init = 0))
    f_set = Set(founders)
    f_months = max(1, sum((ap.died[a] > 0 ? ap.died[a] : steps) for a in founders; init = 0))
    f_acts_yr = 12.0 * count(a -> a in f_set, e.exec_agent) / f_months
    y1_acts = isempty(j36) ? 0.0 : mean([count(i -> e.exec_agent[i] == a && born[a] < e.exec_step[i] <= born[a] + 12, eachindex(e.exec_agent)) for a in j36])
    y23_acts = isempty(j36) ? 0.0 : mean([count(i -> e.exec_agent[i] == a && born[a] + 12 < e.exec_step[i] <= born[a] + 36, eachindex(e.exec_agent)) / 2.0 for a in j36])
    cr = e.work_log.credits
    ar = e.work_log.acts
    f_cred_yr = 12.0 * sum((r.credit for r in cr if r.actor in f_set); init = 0.0) / f_months
    y1_cred = isempty(j36) ? 0.0 : mean([sum((r.credit for r in cr if r.actor == a && born[a] < r.step <= born[a] + 12); init = 0.0) for a in j36])
    y23_cred = isempty(j36) ? 0.0 : mean([sum((r.credit for r in cr if r.actor == a && born[a] + 12 < r.step <= born[a] + 36); init = 0.0) / 2.0 for a in j36])
    y1_k = [r.known for r in ar if r.actor in j36 && born[r.actor] < r.step <= born[r.actor] + 12]
    y23_k = [r.known for r in ar if r.actor in j36 && born[r.actor] + 12 < r.step <= born[r.actor] + 36]
    (secs = t_s,
     joiners = length(joiners),
     joiners_36m = length(j36),
     minted_joining = ap.minted_joining,
     acted_within_two_years = isempty(early) ? 0.0 : length(acted_early) / length(early),
     founder_refused = refused(founders),
     joiner_refused = refused(joiners),
     founder_acts_yr = f_acts_yr,
     y1_acts_yr = y1_acts,
     y23_acts_yr = y23_acts,
     founder_credit_yr = f_cred_yr,
     y1_credit_yr = y1_cred,
     y23_credit_yr = y23_cred,
     y1_known = isempty(y1_k) ? NaN : mean(y1_k),
     y23_known = isempty(y23_k) ? NaN : mean(y23_k))
end

function uw16y_main(args)
    sr = args[findfirst(==("--seeds"), args) + 1]
    out = args[findfirst(==("--out"), args) + 1]
    lo, hi = parse.(Int, split(sr, ":"))
    rows = NamedTuple[]
    for s in lo:hi
        r = uw16y_reading(s)
        push!(rows, r)
        println("done ", s, " in ", round(r.secs; digits = 1), " s")
        flush(stdout)
    end
    mkpath(out)
    open(joinpath(out, "uw16y_enter_fail_improve.csv"), "w") do io
        println(io, "seed,", join(keys(rows[1]), ","))
        for (s, r) in zip(lo:hi, rows)
            println(io, s, ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
end

function uw16y_report(dir)
    lines = readlines(joinpath(dir, "uw16y_enter_fail_improve.csv"))
    head = split(lines[1], ",")
    rows = [Dict(String(head[i]) => parse(Float64, c[i]) for i in 1:length(head)) for c in split.(lines[2:end], ",")]
    col(k) = [r[k] for r in rows]
    function ci(x)
        xs = filter(!isnan, x)
        m, se = mean(xs), std(xs) / sqrt(length(xs))
        t = 2.0 * (1 + 1.25 / max(length(xs) - 1, 1))
        @sprintf("%.3f [%.3f, %.3f]", m, m - t * se, m + t * se)
    end
    println("seeds ", length(rows))
    for k in head[2:end]
        k = String(k)
        println("| ", k, " | ", ci(col(k)), " |")
    end
    println("\nComparisons (z = 2):")
    println("  joiner_refused - founder_refused = ", ci(col("joiner_refused") .- col("founder_refused")))
    println("  y23_acts_yr - y1_acts_yr         = ", ci(col("y23_acts_yr") .- col("y1_acts_yr")))
    println("  y23_credit_yr - y1_credit_yr     = ", ci(col("y23_credit_yr") .- col("y1_credit_yr")))
    println("  founder_acts_yr - y1_acts_yr     = ", ci(col("founder_acts_yr") .- col("y1_acts_yr")))
    println("  y23_known - y1_known             = ", ci(col("y23_known") .- col("y1_known")))
    println("  minted_joining sum=", sum(col("minted_joining")), " max=", maximum(col("minted_joining")),
            " nonzero=", count(!=(0.0), col("minted_joining")))
end

if abspath(PROGRAM_FILE) == @__FILE__()
    ARGS[1] == "--report" ? uw16y_report(ARGS[2]) : uw16y_main(ARGS)
end
