# Threshold tuning 2: each governed threshold of the living world at a low and a high extreme, one at a time. Stages and
# predictions fixed in COORDINATION before the run. Rows are written as they finish and a rerun skips those already there.
# Usage: julia -t 4 --project=sim sim/battery/tt2_screen.jl 4501:4503 out.csv [name:low|high|number,...]
include(joinpath(@__DIR__, "pop_gates.jl"))

const SCREEN = [
    (:threshold, 0.75, 0.99), (:novel_threshold, 0.5, 0.95), (:coarse_threshold, 0.4, 0.9), (:max_credence, 0.8, 0.999), (:novel_floor, 0.3, 0.75),
    (:ratchet_k, 2, 8), (:ratchet_margin, 0.0, 0.1), (:ratchet_horizon, 2.0, 200.0), (:ratchet_growth, 0.0, 4.0), (:acc_halflife, 1.0, 50.0), (:acc_mute, 0.0, 1.0),
    (:chain_spot, 0.0, 0.5), (:chain_z, 1.0, 8.0), (:scarcity_floor, 1e-5, 0.1), (:min_records, 2, 80), (:actor_min_records, 1, 50), (:attest_min_records, 1, 50),
    (:adv_min_records, 2, 50), (:adv_track_floor, 5, 80), (:adv_z, 1.0, 8.0), (:adv_share, 0.01, 0.5), (:adv_floor, 0.1, 10.0), (:adv_window, 20, 500),
    (:frivolous_threshold, 1.0, 50.0), (:pattern_attention, 0.0, 50.0), (:stake_attention, 0.0, 10.0), (:track_window, 5, 80),
    (:cc_threshold, 0.2, 0.9), (:traversal_decay, 0.1, 0.9), (:accolade_rate, 0.0, 0.25), (:contract_share, 0.05, 0.5), (:marginal_margin, 0.0, 0.3),
    (:model_z, 0.5, 5.0), (:takeover_records, 20, 500), (:explore_share, 0.02, 0.2), (:res_margin, 0.02, 0.5), (:murphy_bins, 4, 30),
    (:bind_threshold, 0.2, 0.8), (:bind_quorum_weight, 0.5, 2.0),
    (:panel_size, 3, 11), (:panel_minority_weight, 1.0, 3.0), (:sanction_pattern_min, 1, 8), (:sanction_restraint_decay, 0.3, 0.95), (:restraint_bar, 0.4, 0.99),
    (:restraint_kappa, 0.0, 5.0), (:restraint_audit_floor, 0.0, 0.5), (:restraint_dur_scale, 1.0, 25.0), (:restraint_term, 1, 24), (:restraint_term_cap, 12, 240),
    (:acquittal_audit_rate, 0.0, 1.0), (:excess_tol, 0.01, 0.5),
    (:proposal_eta, 1, 8), (:proposal_confidence, 0.5, 4.0), (:eos_window, 2, 40), (:nonmember_min_standing, 0.1, 0.9), (:ehr_alpha, 0.0, 0.3), (:ehr_delta, 0.0, 0.1), (:ehr_margin, 0.1, 2.0),
    (:ra_rate, 0.05, 0.8), (:ra_horizon, 1.0, 25.0), (:ra_reserve_horizon, 3.0, 48.0), (:ra_reserve_cap_share, 0.1, 0.8), (:ra_alloc_weight, 0.0, 5.0), (:major_fallback_share, 0.1, 0.7),
    (:leg_th_drift, 0.0, 0.03), (:leg_th_floor, 0.2, 0.8), (:judge_decay, 0.8, 0.999), (:pop_birth_buffer, 1.0, 4.0), (:pop_support_z, 0.5, 4.0), (:pop_support_min, 3, 50),
    (:horizon, 24, 480), (:lasting_harm, 0.02, 1.0), (:averted_share, 0.1, 0.9)]

"A copy of a small parameter struct with one field changed."
with_one(o, name, x) = typeof(o)(; (f => f === name ? convert(fieldtype(typeof(o), f), x) : getfield(o, f) for f in fieldnames(typeof(o)))...)

function tt2_econ(econ, name, x)
    name === :default && return econ
    name in (:horizon, :lasting_harm) && return with_fields(econ, (pop_learning = with_one(econ.pop_learning, name, x),))
    name === :averted_share && return with_fields(econ, (averted_params = with_one(econ.averted_params, :share, x),))
    with_fields(econ, NamedTuple{(name,)}((x,)))
end

function tt2_reading(seed, name, x)
    w = world(seed; arm = :bf, stress = :stressed, steps = 120, decisions = 60)
    tr = run_coupled(tt2_econ(w.econ, name, x), w.gov; seed, epoch = 24, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
    e = tr.econ_trace; z = e.pop.levels[end]
    (floor_u = z.floor_u, median_u = z.median_u, floor_h = z.floor_h, median_h = z.median_h, acts = acts_done(e), harm_peak = maximum(tr.worst_drop),
     paid = sum(e.costs) + sum(e.lane_costs), balances = sum(e.balance), gov_acc = tr.gov_acc,
     births = length(e.pop.parents), deaths = count(>(0), e.actor_person.died))
end

if abspath(PROGRAM_FILE) == @__FILE__()
    lo, hi = parse.(Int, split(ARGS[1], ":")); out = ARGS[2]
    arms = [(:default, "-", 0.0); vcat([[(n, "low", a), (n, "high", b)] for (n, a, b) in SCREEN]...)]
    length(ARGS) > 2 && (want = Set(split(ARGS[3], ",")); filter!(a -> a[1] === :default || "$(a[1]):$(a[2])" in want, arms);
                          for w in want      # any other value, by number
                              n, v = split(w, ":"); x = tryparse(Float64, v)
                              x === nothing || push!(arms, (Symbol(n), String(v), isinteger(x) && Symbol(n) in (:horizon, :adv_window) ? Int(x) : x))
                          end)
    done = isfile(out) ? Set(join(split(l, ",")[1:3], ",") for l in readlines(out)[2:end]) : Set{String}()
    isfile(out) || write(out, "name,side,seed,value,floor_u,median_u,floor_h,median_h,acts,harm_peak,paid,balances,gov_acc,births,deaths\n")
    jobs = [(a, s) for s in lo:hi for a in arms if !("$(a[1]),$(a[2]),$s" in done)]
    lk = ReentrantLock(); n = Ref(0)
    Threads.@threads :dynamic for ((name, side, x), s) in jobs
        line = try
            join(values(tt2_reading(s, name, x)), ",")
        catch err
            "error: " * replace(first(sprint(showerror, err), 160), r"[,\n]" => ";")      # recorded, never dropped
        end
        lock(lk) do
            open(io -> println(io, name, ",", side, ",", s, ",", x, ",", line), out, "a")
            n[] += 1; n[] % 20 == 0 && (println(n[], "/", length(jobs)); flush(stdout))
        end
    end
end
