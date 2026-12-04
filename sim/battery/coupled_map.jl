# Continuous-Coupled Break-Even + 8.115 Open-Entry & 8.164 Governed-Threshold Map (PLAN.md item 2; OPEN_PROBLEMS lines 38-39).
# Uses OS subprocesses (`--workers=N`) so Lean FFI (libbfref.dylib) is never shared across OS threads.
# Writes periodic 5-minute progress snapshots to `sim/battery/state/coupled_map.progress`.
# Run: julia --project=sim sim/battery/coupled_map.jl [--workers=8]

ENV["BF_WORLD_ONLY"] = "1"
include(joinpath(@__DIR__, "long_horizon.jl"))
using Serialization

const CM_WORKERS = parse(Int, something(let i = findfirst(a -> startswith(a, "--workers="), ARGS); i === nothing ? "1" : split(ARGS[i], "=")[2] end))
const CM_TASK = let i = findfirst(a -> startswith(a, "--task="), ARGS); i === nothing ? "" : String(split(ARGS[i], "="; limit = 2)[2]) end
const CM_SEED = let i = findfirst(a -> startswith(a, "--seed="), ARGS); i === nothing ? 0 : parse(Int, split(ARGS[i], "=")[2]) end
const CM_OUT  = let i = findfirst(a -> startswith(a, "--out-jls="), ARGS); i === nothing ? "" : String(split(ARGS[i], "="; limit = 2)[2]) end
const CM_STEPS = let i = findfirst(a -> startswith(a, "--steps="), ARGS); i === nothing ? 120 : parse(Int, split(ARGS[i], "=")[2]) end
const CM_ARM_IDX = let i = findfirst(a -> startswith(a, "--arm-idx="), ARGS); i === nothing ? 0 : parse(Int, split(ARGS[i], "=")[2]) end
const CM_CACHE_DIR = let i = findfirst(a -> startswith(a, "--cache-dir="), ARGS); i === nothing ? "" : String(split(ARGS[i], "="; limit = 2)[2]) end
const CM_MANIFEST = let i = findfirst(a -> startswith(a, "--manifest="), ARGS); i === nothing ? "" : String(split(ARGS[i], "="; limit = 2)[2]) end
const Z_CM = 3.0

function coupled_world(seed::Integer; arm::Symbol = :bf, steps::Integer = 120, open_entry::Bool = false,
                       entrants::Integer = 0, adaptive_proposals::Bool = false, p_new_model::Real = 0.01,
                       over::Dict{Symbol,Any} = Dict{Symbol,Any}(), ih::Bool = arm == :bf, dormant::Bool = arm == :bf, morality::Bool = arm == :bf, g_screen::Symbol = arm == :bf ? :both : :pooled, g_view_σ::Real = arm == :bf ? CALIBRATED.view_σ : 0.0, admin_view_σ::Real = arm == :bf ? CALIBRATED.view_σ : 0.0,
                       nonmembers::Integer = arm == :bf ? 2 : 0, observe_nm::Bool = arm == :bf, offshore_chance::Real = 0.0, nonmember_pricing::Bool = arm == :bf,
                       tiers::Bool = arm == :bf, newborn::Bool = arm == :bf, pop::Bool = false)   # W12/R3 & W6n (8.191, 8.193 [R], 8.195): `[0.75, 0.90], [0.3, 0.15, 0.0]` clears equivalence (`n = 48`), tiers + newborn vote on in :bf; pop = opt-in M7 population coupling (8.203)
    bf = arm == :bf
    skills0 = draw_skills(DetRNG(20261102 + seed), 12, 4, [1, 3]; median = 0.6)
    skills = entrants > 0 ? vcat(skills0, draw_skills(DetRNG(20261115 + seed), entrants, 4, [1, 3]; median = 0.6)) : skills0
    na = 12 + entrants
    agents = [DomainAgent(skills[a, :], [0.5, 0.0, 0.5, 0.0], CALIBRATED.sloppiness) for a in 1:na]
    deceit = zeros(na); deceit[11] = 1.0; deceit[12] = 1.0
    frivolous = zeros(na); frivolous[10] = 0.5
    colluders = [1, 2, 3]
    econ = M3cParams(
        ToyParams(n = 120, steps = steps, plans = 10),
        agents, [1, 1, 2, 2], trues(4);
        init_steps = 50, λpos = 0.05, λneg = 0.02,
        transactions = true, causal_distribution = true,
        p_upstream = 0.4, upstream_depth = bf ? 2 : 1, tree_liability = bf, p_contracted = bf ? 0.25 : 0.0, contract_harm_bound = bf ? 5.0 : Inf,
        guardians = [1, 2, 3, 4],
        p_hazard = 0.10, p_side = 0.02, repair_efficiency = 0.5,
        deceit = deceit, on_off = 25, frivolous = frivolous, slander = zeros(Int, na),
        p_new_model = Float64(p_new_model), events = world_events(:stressed; steps = steps),
        accuracy_rule = bf ? :decay : :window,
        advap = bf,
        ratchet_k = bf ? 3 : 0,
        credence_rule = bf ? :eb : :normal,
        bind_weighted = bf, fork_bind = bf,   # W9 (8.183, 8.185, 8.193 [R]): safe weighted fork binding (`bind_quorum_weight = nothing` -> `bind_quorum - 0.8`)
        budget = true, endowment = 20.0, capacity = 10.0 * 120, regen = 0.05, cost_per_touch = 0.05,   # Shared L3.1 resource bounds across both arms (8.193 [R], 8.196)
        open_entry = open_entry,
        entrants = entrants,
        adaptive_proposals = adaptive_proposals,
        dormant_flags(dormant && bf)...,
        morality_flags(morality && bf, 12, steps; total = na)...,
        privacy_flags(tiers && bf)..., newborn_flags(newborn && bf)...,
        g_screen = g_screen, g_view_σ = g_view_σ, nonmembers = nonmembers, observe_nonmembers = observe_nm, nonmember_pricing = nonmember_pricing,   # W11/R2/L3 (8.186(2), 8.188, 8.197, 8.201): :bf holds two external actors with a score only, observes transactions, and prices counterparty risk via nonmember_standing; no member routes offshore unless `offshore_chance` is set
        offshore = offshore_chance > 0 ? [i == na - 3 ? Float64(offshore_chance) : 0.0 for i in 1:na] : Float64[],
        admin_view_σ = admin_view_σ,   # W7c (8.50, 8.180, 8.182): the :bf arm screens by G per entity and by the Administration as an entity on its own noisy view (`:both`; both views CALIBRATED.view_σ as M7); the status quo keeps the omniscient pooled screen
        pop_coupling = pop && bf, pop_p_birth = (pop && bf) ? 0.005 : 0.02, pop_lifespan = (pop && bf) ? 240 : 0, pop_birth_baseline = pop && bf,
        over...
    )
    gov(trace) = M5Params(trace, 1:4; decisions = 60, colluders = colluders, stealth = true,
                          loyalty = 2.0, p_delegate = 0.2, p_new_model = Float64(p_new_model), advap = bf, ih_flags(ih)...)
    (econ = econ, gov = gov, unified = bf ? bf_unified() : false)
end

function run_cm_breakeven(steps::Integer, seed::Integer)
    m5_dec = max(60, steps ÷ 2)
    function eval_arm(; arm::Symbol, oe::Bool = false, ent::Int = 0, adap::Bool = false)
        w = coupled_world(seed; arm = arm, steps = steps, open_entry = oe, entrants = ent, adaptive_proposals = adap)
        res = run_coupled(w.econ, w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = m5_dec, continuous = true, unified = w.unified)
        sp = res.success
        et = res.econ_trace
        (floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, median_h = sp.median_h,
         worst_drop = sp.worst_drop, gov_acc = res.gov_acc, entries = Float64(et.entries))
    end
    (
        bf_closed = eval_arm(; arm = :bf),
        bf_open   = eval_arm(; arm = :bf, oe = true, ent = 8, adap = true),
        sq_closed = eval_arm(; arm = :status_quo),
    )
end

const CM_THRESH_ARMS = [
    (:ratchet_horizon, 5.0), (:ratchet_horizon, 40.0), (:ratchet_horizon, 100.0),
    (:model_z, 1.0), (:model_z, 4.0), (:model_z, 10.0),
    (:acc_halflife, 1.75), (:acc_halflife, 28.0),
    (:threshold, 0.45), (:threshold, 0.99),
    (:adv_z, 1.5), (:adv_z, 6.0),
    (:pattern_attention, 2.25), (:pattern_attention, 45.0),
    (:adv_min_records, 1), (:adv_min_records, 25),
    (:min_records, 1), (:min_records, 50),
]

function eval_coupled_threshold(over::Dict{Symbol,Any}, seed::Integer)
    w = coupled_world(seed; arm = :bf, steps = 600, p_new_model = 0.05, over = over)
    res = run_coupled(w.econ, w.gov; seed = seed, epoch = 25, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
    sp = res.success
    et = res.econ_trace
    standing(i) = sum(et.balance[i, :]) + et.overflow_agent[i]
    adv = (mean(standing(i) for i in 11:12) - mean(standing(i) for i in 1:10)) / (et.endowed / 12)
    (floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, harm = sp.worst_drop,
     gov_acc = res.gov_acc, adv = adv,
     takeovers = Float64(et.takeovers), audits = Float64(et.advap_audits),
     established = Float64(et.advap_established), bars = Float64(sum(et.leaf_bars)),
     lane = Float64(et.lane_executed))
end

function write_jls_atomic(path::AbstractString, val)
    mkpath(dirname(path))
    tmp = path * ".tmp.$(getpid())"
    serialize(tmp, val)
    mv(tmp, path; force = true)
end

function run_cm_job(task::AbstractString, seed::Integer, steps::Integer, arm_idx::Integer)
    if task == "breakeven"
        return run_cm_breakeven(steps, seed)
    elseif task == "thresh_base"
        return eval_coupled_threshold(Dict{Symbol,Any}(), seed)
    elseif task == "thresh_arm"
        f, v = CM_THRESH_ARMS[arm_idx]
        return eval_coupled_threshold(Dict{Symbol,Any}(f => v), seed)
    end
    error("Unknown coupled_map task: $task")
end

if CM_TASK in ("breakeven", "thresh_base", "thresh_arm")
    write_jls_atomic(CM_OUT, run_cm_job(CM_TASK, CM_SEED, CM_STEPS, CM_ARM_IDX))
elseif CM_TASK == "worker"
    isempty(CM_MANIFEST) && error("--manifest must be set with --task=worker")
    for line in eachline(CM_MANIFEST)
        s = strip(line)
        isempty(s) && continue
        task, seed_s, steps_s, arm_s, out = split(s, '\t'; limit = 5)
        isfile(out) && continue
        write_jls_atomic(out, run_cm_job(task, parse(Int, seed_s), parse(Int, steps_s), parse(Int, arm_s)))
    end
else
    function run_main()
        t0 = time()
        commit = current_commit()
        prog_path = joinpath(@__DIR__, "state", "coupled_map.progress")
        mkpath(dirname(prog_path))
        cache_dir = isempty(CM_CACHE_DIR) ? joinpath(@__DIR__, "cache", "coupled_map_$(commit)") : CM_CACHE_DIR
        mkpath(cache_dir)
        HORIZONS = [120, 240, 360, 480, 600]
        BE_SEEDS = collect(1:24)
        TH_SEEDS = collect(1:16)
        total_units = length(HORIZONS) * length(BE_SEEDS) + (1 + length(CM_THRESH_ARMS)) * length(TH_SEEDS)
        pt = progress_tracker(prog_path, "coupled_map", total_units; interval = 300.0)

        function spawn_jobs(jobs)
            paths = [joinpath(cache_dir, "$(j.key).jls") for j in jobs]
            todo = [i for i in eachindex(jobs) if !isfile(paths[i])]
            if !isempty(todo)
                if CM_WORKERS <= 1
                    for i in todo
                        j = jobs[i]
                        write_jls_atomic(paths[i], run_cm_job(j.task, j.seed, j.steps, j.arm_idx))
                        progress_tick!(pt, count(isfile, paths), j.label)
                    end
                else
                    nw = min(CM_WORKERS, length(todo))
                    script = @__FILE__
                    proj = joinpath(@__DIR__, "..")
                    manifests = [joinpath(cache_dir, "worker_$(w)_$(getpid()).tsv") for w in 1:nw]
                    for (w, mf) in enumerate(manifests)
                        open(mf, "w") do io
                            for k in w:nw:length(todo)
                                j = jobs[todo[k]]
                                println(io, "$(j.task)\t$(j.seed)\t$(j.steps)\t$(j.arm_idx)\t$(paths[todo[k]])")
                            end
                        end
                    end
                    remaining = Threads.Atomic{Int}(nw)
                    @sync begin
                        Threads.@spawn while remaining[] > 0
                            sleep(15)
                            progress_tick!(pt, count(isfile, paths), "persistent workers ($nw)")
                        end
                        for w in 1:nw
                            mf = manifests[w]
                            Threads.@spawn try
                                cmd = Cmd([Base.julia_cmd().exec[1], "-t", "1", "--project=$proj", script,
                                           "--task=worker", "--manifest=$mf"])
                                Base.run(cmd)
                            finally
                                rm(mf; force = true)
                                Threads.atomic_sub!(remaining, 1)
                            end
                        end
                    end
                end
            end
            return Any[deserialize(p) for p in paths]
        end

        println("Running coupled_map (workers=$CM_WORKERS, total units=$total_units, cache=$cache_dir)...")
        flush(stdout)

        be_jobs = [(key = "be_h$(h)_s$(s)", task = "breakeven", seed = s, steps = h, arm_idx = 0, label = "breakeven h=$h s=$s")
                   for h in HORIZONS for s in BE_SEEDS]
        th_base_jobs = [(key = "th_base_s$(s)", task = "thresh_base", seed = s, steps = 600, arm_idx = 0, label = "thresh base s=$s")
                        for s in TH_SEEDS]
        th_arm_jobs = [(key = "th_arm$(ai)_s$(s)", task = "thresh_arm", seed = s, steps = 600, arm_idx = ai, label = "thresh arm=$ai s=$s")
                       for ai in eachindex(CM_THRESH_ARMS) for s in TH_SEEDS]
        all_flat = spawn_jobs(vcat(be_jobs, th_base_jobs, th_arm_jobs))
        n_be = length(be_jobs)
        n_tb = length(th_base_jobs)
        be_flat = @view all_flat[1:n_be]
        th_base = collect(Any, @view all_flat[(n_be + 1):(n_be + n_tb)])
        th_flat = @view all_flat[(n_be + n_tb + 1):end]

        be_res = Dict{Int,Vector{Any}}(h => Any[] for h in HORIZONS)
        idx = 0
        for h in HORIZONS, _ in BE_SEEDS
            idx += 1
            push!(be_res[h], be_flat[idx])
        end

        th_res = [Any[] for _ in eachindex(CM_THRESH_ARMS)]
        idx = 0
        for ai in eachindex(CM_THRESH_ARMS), _ in TH_SEEDS
            idx += 1
            push!(th_res[ai], th_flat[idx])
        end

        progress_finish!(pt, "completed")
        elapsed = (time() - t0) / 60

        csv_rows = ["section,item,comparison,n,mean_diff,se,z_raw,significant_z3,extra"]
        md = IOBuffer()
        println(md, "# Continuous-Coupled Break-Even & Threshold Map (`z = 3.0`, Student-t inflated)")
        @printf(md, "\n- **Commit**: `%s` · **Runtime**: `%.1f min` · **Workers**: `%d`\n\n", commit, elapsed, CM_WORKERS)

        println(md, "## 1. Coupled Break-Even & Open-Entry Horizons (`10yr..50yr`, `1:24` seeds, `:stressed`, `epoch = 24`)")
        println(md, "| Horizon (`steps`) | Arm Pair | `floor_u` Δ ± SE (`z_raw`, `z>=3`) | `floor_h` Δ ± SE (`z_raw`, `z>=3`) | `median_u` Δ ± SE | `gov_acc` Δ ± SE | `entries` (`bf_open`) |")
        println(md, "|---|---|---|---|---|---|---|")
        for h in HORIZONS
            rs = be_res[h]
            for (lbl, get_a, get_b, key) in [
                ("`:bf_closed - :sq_closed`", r -> r.bf_closed, r -> r.sq_closed, "closed_vs_sq"),
                ("`:bf_open - :sq_closed`",   r -> r.bf_open,   r -> r.sq_closed, "open_vs_sq"),
            ]
                du = [get_a(r).floor_u - get_b(r).floor_u for r in rs]
                dh = [get_a(r).floor_h - get_b(r).floor_h for r in rs]
                dm = [get_a(r).median_u - get_b(r).median_u for r in rs]
                dg = [get_a(r).gov_acc - get_b(r).gov_acc for r in rs]
                pu = paired_effect(du; z = Z_CM); ph = paired_effect(dh; z = Z_CM)
                pm = paired_effect(dm; z = Z_CM); pg = paired_effect(dg; z = Z_CM)
                zu = pu.mean / max(pu.se, 1e-12); zh = ph.mean / max(ph.se, 1e-12)
                ent_m = mean(r.bf_open.entries for r in rs)
                @printf(md, "| `%d` (`%dyr`) | %s | %+.2f ± %.2f (`%.2f`, %s) | %+.2f ± %.2f (`%.2f`, %s) | %+.2f ± %.2f | %+.4f ± %.4f | %.2f |\n",
                        h, h ÷ 12, lbl, pu.mean, pu.se, zu, pu.significant ? "yes" : "no",
                        ph.mean, ph.se, zh, ph.significant ? "yes" : "no",
                        pm.mean, pm.se, pg.mean, pg.se, ent_m)
                push!(csv_rows, @sprintf("breakeven,h_%d,%s_floor_u,%d,%.6f,%.6f,%.3f,%s,entries=%.2f",
                                         h, key, pu.n, pu.mean, pu.se, zu, pu.significant, ent_m))
                push!(csv_rows, @sprintf("breakeven,h_%d,%s_floor_h,%d,%.6f,%.6f,%.3f,%s,entries=%.2f",
                                         h, key, ph.n, ph.mean, ph.se, zh, ph.significant, ent_m))
            end
        end
        println(md)

        println(md, "## 2. Composed 50-Year Coupled Governed-Threshold Map (`600` steps, `epoch = 25`, `1:16` seeds, `8.164` touch check)")
        println(md, "| Threshold | Setting | Touch | `floor_u` Δ | `floor_h` Δ | `median_u` Δ | `harm` Δ | `adv` Δ | `med(adv)` Δ | Verdict |")
        println(md, "|---|---|---|---|---|---|---|---|---|---|")
        TOUCH_CM = (:takeovers, :audits, :established, :bars, :lane)
        KEYS_CM = (:floor_u, :floor_h, :median_u, :harm, :adv)
        for (ai, (f, v)) in enumerate(CM_THRESH_ARMS)
            rs = th_res[ai]
            top_t = (diff = 0.0, name = "")
            for tk in TOUCH_CM
                td = maximum(abs(getfield(rs[i], tk) - getfield(th_base[i], tk)) for i in eachindex(TH_SEEDS))
                td > top_t.diff && (top_t = (diff = td, name = string(tk)))
            end
            max_out = maximum(maximum(abs(getfield(rs[i], k) - getfield(th_base[i], k)) for k in KEYS_CM) for i in eachindex(TH_SEEDS))
            touched = top_t.diff > 0 || max_out > 1e-9
            touch_s = touched ? (top_t.diff > 0 ? @sprintf("yes (%s %.0f)", top_t.name, top_t.diff) : @sprintf("yes (out %.2g)", max_out)) : "NONE (0)"
            med_adv = median([rs[i].adv - th_base[i].adv for i in eachindex(TH_SEEDS)])
            good = 0; bad = 0; cells = String[]
            for k in KEYS_CM
                d = [getfield(rs[i], k) - getfield(th_base[i], k) for i in eachindex(TH_SEEDS)]
                pp = paired_effect(d; z = Z_CM, direction = :up)
                pn = paired_effect(d; z = Z_CM, direction = :down)
                mark = pp.significant ? "+" : pn.significant ? "−" : ""
                better = k in (:harm, :adv) ? pn.significant : pp.significant
                worse  = k in (:harm, :adv) ? pp.significant : pn.significant
                good += better; bad += worse
                push!(cells, @sprintf("%.2f%s", pp.mean, mark))
                if k in (:floor_u, :adv)
                    extra_s = k == :adv ? @sprintf("touched=%s;med_adv=%.6f", touched, med_adv) : @sprintf("touched=%s", touched)
                    push!(csv_rows, @sprintf("thresholds,%s_%g,%s,%d,%.6f,%.6f,%.3f,%s,%s",
                                             f, Float64(v), k, pp.n, pp.mean, pp.se, pp.mean / max(pp.se, 1e-12),
                                             pp.significant || pn.significant, extra_s))
                end
            end
            verdict = !touched ? "inconsequential" :
                      (good > 0 && bad > 0) ? "tradeoff" :
                      bad > 0 ? "worse" :
                      good > 0 ? "candidate" : "no effect"
            @printf(md, "| `%s` | `%g` | %s | %s | %s | %s | %s | %s | %.2f | %s |\n",
                    f, Float64(v), touch_s, cells[1], cells[2], cells[3], cells[4], cells[5], med_adv, verdict)
        end

        write(joinpath(@__DIR__, "results", "coupled_map.md"), String(take!(md)))
        write(joinpath(@__DIR__, "results", "coupled_map.csv"), join(csv_rows, "\n") * "\n")
        println("Coupled break-even & threshold map finished in $(round(elapsed; digits = 1)) min -> sim/battery/results/coupled_map.{md,csv}")
    end
    run_main()
end

