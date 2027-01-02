# Trials weighed against what the commons keeps (8.295; UW25, predictions in COORDINATION before code). Arms: no funding, the
# monthly cap of 40 (8.282), the balance, each also with heavier disasters (`heavy`: twice the chance) and, for the two that fund,
# a proposer's flood of five empty ideas a month. Rows are written as runs end; a rerun resumes.
# julia -t 4 --project=sim sim/battery/uw25_trials.jl 5801:5832 out.csv [steps] [arms by comma]
include(joinpath(@__DIR__, "pop_gates.jl"))
const SEEDS25 = UnitRange(parse.(Int, split(ARGS[1], ":"))...)
const OUT25, STEPS25 = ARGS[2], length(ARGS) > 2 ? parse(Int, ARGS[3]) : 120
const ARMS25 = length(ARGS) > 3 ? Symbol.(split(ARGS[4], ",")) : [:none, :cap, :balance, :none_heavy, :cap_heavy, :balance_heavy, :cap_flood, :balance_flood]

function reading25(seed, arm)
    kind, more = (split(String(arm), "_")..., "")[1:2]
    w = world(seed; arm = :bf, stress = :stressed, steps = STEPS25, decisions = STEPS25 ÷ 2, uncovered = true, trials = kind != "none", flood = more == "flood" ? 5 : 0)
    econ = kind in ("balance", "accepted") ? with_fields(w.econ, (trials_params = TrialParams(balance = true, accepted = kind == "accepted"),)) : w.econ
    more == "heavy" && (econ = with_fields(econ, (p_hazard = min(1.0, 2 * econ.p_hazard),)))
    tr = run_coupled(econ, w.gov; seed, epoch = 24, coupled = true, m5_decisions = STEPS25 ÷ 2, continuous = true, unified = w.unified)
    e = tr.econ_trace; x, z = e.uncovered, e.pop.levels[end]
    good = [a for a in x.acts if a.worth > 0.05]; b = x.balance
    (; seed, arm, worth_doing = length(good), worth_used = count(a -> a.used, good), bad_used = count(a -> a.used && a.worth <= 0, x.acts), good = x.good,
     harmed_trials = x.harmed_trials, harmed_use = x.harmed_use, commons = x.commons, self = x.self, commons_in = sum(e.costs) + sum(e.lane_costs), claims = sum(x.claims),
     asked = length(b), funded = sum(y -> y[2], b; init = 0.0), brings = sum(y -> y[3], b; init = 0.0) / max(1, length(b)), risks = sum(y -> y[4], b; init = 0.0) / max(1, length(b)),
     kept = sum(y -> y[5], b; init = 0.0) / max(1, length(b)), insured = e.insured, harm_peak = maximum(tr.worst_drop), floor_u = z.floor_u, median_u = z.median_u, floor_h = z.floor_h, median_h = z.median_h)
end

done = isfile(OUT25) ? Set(join(split(l, ",")[1:2], ",") for l in readlines(OUT25)[2:end]) : Set{String}()
const LK25 = ReentrantLock()
Threads.@threads :dynamic for (s, a) in [(s, a) for s in SEEDS25 for a in ARMS25 if "$s,$a" ∉ done]
    r = reading25(s, a)
    lock(LK25) do
        (!isfile(OUT25) || filesize(OUT25) == 0) && write(OUT25, join(keys(r), ",") * "\n")
        open(io -> println(io, join(values(r), ",")), OUT25, "a")
    end
end
println("complete")
