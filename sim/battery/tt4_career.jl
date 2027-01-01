# Threshold tuning 4: panels against career offenders, in the living world over forty years. Ten people dump harm on
# outsiders with every act they carry out (`launder` 1). Predictions and the choice rule fixed in COORDINATION before the run.
# Usage: julia -t 4 --project=sim sim/battery/tt4_career.jl 5101:5132 sim/battery/results/tt4_career.csv [steps]
include(joinpath(@__DIR__, "uw17_step7_attack_suite.jl"))

const CAREER = 17:26
const NO_PANEL = (judges = Float64[], judge_bias = Float64[], judge_cluster = Int[], restraint_audit = false, acquittal_audit = false)
# crimes on record before a new one opens a case, and the months of a first bar; `none` has no panels;
# `none_m1` has none either, but escalates escrow from the first crime, as the `m1` arms also do
const CAREER_ARMS = [:none => NO_PANEL, :none_m1 => (; NO_PANEL..., sanction_pattern_min = 1), :m3_t6 => (;), :m3_t60 => (restraint_term = 60, restraint_term_cap = 480),
                     :m1_t6 => (sanction_pattern_min = 1,), :m1_t60 => (sanction_pattern_min = 1, restraint_term = 60, restraint_term_cap = 480)]

function tt4_reading(seed, over, steps)
    w = world(seed; arm = :bf, stress = :stressed, steps, decisions = steps ÷ 2)
    econ = with_fields(w.econ, (launder = [a in CAREER ? 1.0 : 0.0 for a in eachindex(w.econ.agents)], over...))
    tr = run_coupled(econ, w.gov; seed, epoch = 24, coupled = true, m5_decisions = steps ÷ 2, continuous = true, unified = w.unified)
    e = tr.econ_trace; z = e.pop.levels[end]; L = e.restraint_log; d = e.deed_crimes
    (dumped = e.laundered, traced = e.laundered_traced, deeds_career = sum(d[CAREER]), most = maximum(d[CAREER]), deeds_others = sum(d) - sum(d[CAREER]),
     cases = e.restraint_cases, barred = count(x -> x.stands, L), barred_career = count(x -> x.stands && x.agent in CAREER, L),
     false_bar = count(x -> x.stands && !x.guilty, L), stops = length(e.restraint_stops), stops_career = count(x -> x.agent in CAREER, e.restraint_stops),
     acts = acts_done(e), harm_peak = maximum(tr.worst_drop), floor_u = z.floor_u, median_u = z.median_u, peak_u = z.peak_u, floor_h = z.floor_h, median_h = z.median_h)
end

if abspath(PROGRAM_FILE) == @__FILE__()
    lo, hi = parse.(Int, split(ARGS[1], ":")); steps = length(ARGS) > 2 ? parse(Int, ARGS[3]) : 480
    jobs = [(i, s) for s in lo:hi for i in eachindex(CAREER_ARMS)]
    rows = Vector{Any}(undef, length(jobs))
    done = Threads.Atomic{Int}(0)
    Threads.@threads :dynamic for i in eachindex(jobs)
        rows[i] = tt4_reading(jobs[i][2], CAREER_ARMS[jobs[i][1]].second, steps)
        println(Threads.atomic_add!(done, 1) + 1, "/", length(jobs)); flush(stdout)
    end
    open(ARGS[2], "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        foreach((j, r) -> println(io, CAREER_ARMS[j[1]].first, ",", j[2], ",", join(values(r), ",")), jobs, rows)
    end
end
