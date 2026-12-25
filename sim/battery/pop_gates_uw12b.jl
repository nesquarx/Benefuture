# UW12b (8.238), one gate: the unified living world as UW12 built it against the same world with the four refusals that are
# not Benefuture's taken out (the Administration's veto, restraint by lot without a verdict, the spending cut by lot, the
# harm bound on a random quarter of actions). `:bf`, stressed, births on, one step one month, 120 steps, paired seeds 601:632.
#   uw12      the four settings as UW12 had them, set explicitly (`UW12_GATES`)
#   onegate   the builder as it is
# Predictions: the COORDINATION row UW12b, fixed 2026-12-25 before any code. z = 2, Student-t inflated.
# Run (battery.yml; the name keeps the results as artifacts):
#   julia --project=sim -t 4 sim/battery/pop_gates_uw12b.jl --seeds 601:632 --shard 1 --out results
#   julia --project=sim sim/battery/pop_gates_uw12b.jl --report     (reads sim/battery/results/uw12b_one_gate.csv)
using BenefutureSim, Printf, Statistics

ENV["BF_WORLD_ONLY"] = "1"
include(joinpath(@__DIR__, "pop_gates.jl"))

const UW12_GATES = (g_screen = :both, admin_view_σ = CALIBRATED.view_σ, sanction_min_share = 0.1, ra_spend_contract = true, contract_harm_bound = 5.0)
const UW12B_ARMS = (:uw12, :onegate)
const UW12B_CSV = joinpath(@__DIR__, "results", "uw12b_one_gate.csv")

function uw12b_row(seed, arm; steps = 120)
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true)
    econ = arm == :uw12 ? with_fields(w.econ, UW12_GATES) : w.econ
    tr = run_coupled(econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true, unified = w.unified)
    e, sp, pop = tr.econ_trace, tr.success, tr.pop
    priced = length(e.valued_measured)
    (arm = arm, seed = seed, births = pop.births, deaths = pop.deaths, alive = pop.population_alive,
     floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, median_h = sp.median_h, growth_peak_u = sp.peak_u,
     worst_drop = sp.worst_drop, peak_falls = length(e.peak_falls), peak_fall_sum = sum((f.drop for f in e.peak_falls); init = 0.0),
     executed = priced, legacy_executed = e.legacy_executed, lane_executed = e.lane_executed,
     harmful = count(<(0), e.valued_measured), harm = sum(x -> max(-x, 0.0), e.valued_measured), value = sum(e.valued_measured),
     uncashable = e.budget_uncashable, unfunded = e.budget_unfunded,
     (; (Symbol(:refused_, k) => v for (k, v) in pairs(e.refusals))...)...,
     gov_acc = tr.gov_acc, degraded = length(tr.degraded))
end

function uw12b_write(path, rows)
    open(path, "w") do io
        println(io, join(keys(rows[1]), ","))
        for r in rows
            println(io, join((v isa AbstractFloat ? @sprintf("%.17g", v) : string(v) for v in values(r)), ","))
        end
    end
end

function uw12b_shard(args)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(opt["--seeds"], ":"))
    shard, out = opt["--shard"], opt["--out"]
    mkpath(out); mkpath(joinpath(@__DIR__, "state"))
    jobs = [(a, s) for s in lo:hi for a in UW12B_ARMS]
    rows = Vector{Any}(undef, length(jobs))
    pt = progress_tracker(joinpath(@__DIR__, "state", "pop_gates_uw12b.$shard.progress"), "pop_gates_uw12b.$shard", length(jobs); interval = 300.0)
    done = Threads.Atomic{Int}(0)
    path = joinpath(out, "pop_gates_uw12b.$shard.csv")
    Threads.@threads :dynamic for i in eachindex(jobs)
        t = @elapsed rows[i] = uw12b_row(jobs[i][2], jobs[i][1])
        progress_tick!(pt, Threads.atomic_add!(done, 1) + 1, string(jobs[i]))
        println("done ", jobs[i], " in ", round(t; digits = 1), " s"); flush(stdout)
        lock(pt.lock) do
            uw12b_write(path, [rows[k] for k in eachindex(rows) if isassigned(rows, k)])
        end
    end
    print(read(path, String))   # the job log is the fallback when artifacts cannot be fetched
end

# Paired differences, one gate minus UW12, mean ± one standard error, with the z = 2 (t-inflated) interval.
function uw12b_report(path = UW12B_CSV)
    lines = readlines(path); names = Symbol.(split(lines[1], ","))
    rows = [Dict(zip(names, split(l, ","))) for l in lines[2:end]]
    seeds = sort!(unique([parse(Int, r[:seed]) for r in rows]))
    by = Dict((Symbol(r[:arm]), parse(Int, r[:seed])) => r for r in rows)
    vals(arm, f) = Float64[f(by[(arm, s)]) for s in seeds]
    col(k) = r -> parse(Float64, r[k])
    println(length(seeds), " seeds, ", first(seeds), " to ", last(seeds))
    for k in (:refused_admin, :refused_lot, :refused_spend_cut, :refused_harm_bound)
        println(k, ": seeds with a refusal, uw12 ", count(>(0), vals(:uw12, col(k))), ", onegate ", count(>(0), vals(:onegate, col(k))))
    end
    total(r) = col(:executed)(r) + col(:legacy_executed)(r) + col(:lane_executed)(r)
    share(r) = col(:harmful)(r) / col(:executed)(r)
    function line(label, f; rel = false)
        a, b = vals(:uw12, f), vals(:onegate, f)
        p = paired_effect(b .- a; z = 2.0)
        @printf("%-22s uw12 %10.4f onegate %10.4f  diff %9.4f ± %.4f  [%.4f, %.4f]%s\n", label, mean(a), mean(b), p.mean, p.se, p.mean - p.z * p.se, p.mean + p.z * p.se,
                rel ? @sprintf("  = %.2f%% of uw12", 100 * p.mean / mean(a)) : "")
        if rel   # per seed, the relative difference
            q = paired_effect(100 .* (b .- a) ./ a; z = 2.0)
            @printf("%-22s per seed %%: %.3f ± %.3f  [%.3f, %.3f]\n", "", q.mean, q.se, q.mean - q.z * q.se, q.mean + q.z * q.se)
        end
    end
    line("executed (priced)", col(:executed); rel = true)
    line("executed (all paths)", total; rel = true)
    for k in (:floor_u, :floor_h, :median_u, :median_h, :growth_peak_u, :worst_drop)
        line(string(k), col(k))
    end
    line("harmful share (points)", r -> 100 * share(r))
    line("uncashable claims", col(:uncashable))
    for k in names
        startswith(string(k), "refused_") && line(string(k), col(k))
    end
    for k in (:harm, :births, :alive, :peak_fall_sum, :gov_acc, :degraded)
        line(string(k), col(k))
    end
end

if abspath(PROGRAM_FILE) == @__FILE__()
    ARGS == ["--report"] ? uw12b_report() : uw12b_shard(ARGS)
end
