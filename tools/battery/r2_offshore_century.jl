# R2 (8.197, 8.193 [R] item 2): Century-horizon (1,200 steps, epoch = 100, m5_decisions = 120 matching 100yr_century,
# 8 paired seeds 1:8) offshore exclusion and counterparty pricing evaluation on composed `:bf`.
# Reports robust median attacker balance (`8.193` [R] item 1), executed actions, floors, and offshore metrics.
# Usage:
#   julia --project=sim tools/battery/r2_offshore_century.jl [--workers=4] [--out=/tmp/r2_cache]
#   julia -t 1 --project=sim tools/battery/r2_offshore_century.jl --worker OUTDIR SEED_START SEED_END

using BenefutureSim, Statistics, Printf, Serialization
withenv("BF_WORLD_ONLY" => "1") do
    include(normpath(joinpath(@__DIR__, "..", "..", "sim", "battery", "long_horizon.jl")))
end

const ARMS = (
    ("base",           (; observe_nm = true,  offshore_chance = 0.0, adaptive = false, pricing = false)),
    ("static_unobs",   (; observe_nm = false, offshore_chance = 0.3, adaptive = false, pricing = false)),
    ("static_obs",     (; observe_nm = true,  offshore_chance = 0.3, adaptive = false, pricing = false)),
    ("adaptive_obs",   (; observe_nm = true,  offshore_chance = 0.3, adaptive = true,  pricing = false)),
    ("priced_obs",     (; observe_nm = true,  offshore_chance = 0.3, adaptive = false, pricing = true)),
)

function run_one(name::String, cfg, seed::Int, outdir::String)
    f = joinpath(outdir, "$(name)_$(seed).jls")
    isfile(f) && return deserialize(f)
    w = world(seed; pop = false, arm = :bf, stress = :stressed, steps = 1200, decisions = 1200,
              observe_nm = cfg.observe_nm, offshore_chance = cfg.offshore_chance)
    e0 = w.econ
    econ = if cfg.adaptive || cfg.pricing
        ov = Dict{Symbol,Any}(:offshore_adaptive => cfg.adaptive, :nonmember_pricing => cfg.pricing)
        M3cParams((get(ov, fld, getfield(e0, fld)) for fld in fieldnames(M3cParams))...)
    else
        e0
    end
    tr = run_coupled(econ, w.gov; seed = seed, epoch = 100, coupled = true, m5_decisions = 120, continuous = true, unified = w.unified)
    sp = tr.success; et = tr.econ_trace
    att = 9  # n_agents - 3
    att_exec = count(==(att), et.chosen_agent)
    att_bal = sum(et.balance[att, :])
    r = (
        seed = seed, floor_u = sp.floor_u, floor_h = sp.floor_h, worst_drop = sp.worst_drop,
        att_exec = att_exec, att_bal = att_bal,
        offshore = et.offshore, offshore_harm = et.offshore_harm, offshore_refused = et.offshore_refused,
        offshore_prob_final = et.offshore_prob_final[att],
    )
    tmp = f * ".tmp.$(getpid())"
    serialize(tmp, r)
    mv(tmp, f; force = true)
    r
end

function spawn_chunks(outdir::String, s1::Int, s2::Int, workers::Int)
    mkpath(outdir)
    arm_map = Dict(nm => cfg for (nm, cfg) in ARMS)
    missing_seeds = [s for s in s1:s2 if any(p -> !isfile(joinpath(outdir, "$(p[1])_$(s).jls")), ARMS)]
    isempty(missing_seeds) && return
    if workers <= 1
        for s in missing_seeds, (nm, cfg) in ARMS
            run_one(nm, cfg, s, outdir)
        end
        return
    end
    n_w = min(workers, length(missing_seeds))
    sz = cld(length(missing_seeds), n_w)
    exe = joinpath(Sys.BINDIR, Base.julia_exename())
    proj = normpath(joinpath(@__DIR__, "..", "..", "sim"))
    procs = Base.Process[]
    for idx in 1:n_w
        lo_i = (idx - 1) * sz + 1
        lo_i > length(missing_seeds) && break
        hi_i = min(idx * sz, length(missing_seeds))
        a, b = missing_seeds[lo_i], missing_seeds[hi_i]
        cmd = Cmd(`$exe -t 1 --project=$proj $(@__FILE__) --worker $outdir $a $b`; env = merge(copy(ENV), Dict("OPENBLAS_NUM_THREADS" => "1")))
        push!(procs, run(pipeline(cmd, stdout = stdout, stderr = stderr); wait = false))
    end
    for p in procs
        wait(p)
        p.exitcode == 0 || error("worker failed with exit code $(p.exitcode)")
    end
end

function report(outdir::String)
    rd(nm, s) = deserialize(joinpath(outdir, "$(nm)_$(s).jls"))
    base = [rd("base", s) for s in 1:8]
    println("\n=== R2 Century-Horizon Offshore Prevention & Exclusion (1,200 steps, epoch=100, n = 8 paired seeds on composed :bf) ===")
    @printf("%-16s | %13s | %13s | %8s | %9s | %7s | %8s | %9s\n",
            "arm", "d_fu vs base", "d_fh vs base", "att_exec", "med_bal", "offsh", "refused", "off_harm")
    println("-"^104)
    for (nm, _) in ARMS
        rs = [rd(nm, s) for s in 1:8]
        dfu = paired_effect([r.floor_u - b.floor_u for (r, b) in zip(rs, base)]; z = 2.0)
        dfh = paired_effect([r.floor_h - b.floor_h for (r, b) in zip(rs, base)]; z = 2.0)
        @printf("%-16s | %+6.2f ± %4.2f | %+6.2f ± %4.2f | %8.1f | %9.1f | %7.1f | %8.1f | %9.1f\n",
                nm, dfu.mean, dfu.se, dfh.mean, dfh.se,
                mean(r -> Float64(r.att_exec), rs), median([r.att_bal for r in rs]),
                mean(r -> Float64(r.offshore), rs), mean(r -> Float64(r.offshore_refused), rs),
                mean(r -> r.offshore_harm, rs))
    end
    ad = [rd("adaptive_obs", s) for s in 1:8]
    st_o = [rd("static_obs", s) for s in 1:8]
    st_u = [rd("static_unobs", s) for s in 1:8]
    @printf("\nadaptive_obs offshore_prob_final mean=%.4f (max=%.4f)\n",
            mean(r -> r.offshore_prob_final, ad), maximum(r -> r.offshore_prob_final, ad))
    pe_ex = paired_effect([Float64(o.att_exec - u.att_exec) for (o, u) in zip(st_o, st_u)]; z = 2.0)
    @printf("static_obs vs static_unobs att_exec paired diff: %+.2f ± %.2f (sig=%s)\n",
            pe_ex.mean, pe_ex.se, string(pe_ex.significant))
end

function main()
    if "--worker" in ARGS
        idx = findfirst(==("--worker"), ARGS)
        outdir = ARGS[idx + 1]
        s1, s2 = parse(Int, ARGS[idx + 2]), parse(Int, ARGS[idx + 3])
        mkpath(outdir)
        for s in s1:s2, (nm, cfg) in ARMS
            run_one(nm, cfg, s, outdir)
        end
    else
        workers = 4
        outdir = "/tmp/r2_cache"
        for a in ARGS
            startswith(a, "--workers=") && (workers = clamp(parse(Int, split(a, "=")[2]), 1, 4))
            startswith(a, "--out=") && (outdir = String(split(a, "=")[2]))
        end
        @info "R2 century run (seeds 1:8, 1200 steps, epoch=100, 5 arms)" workers outdir
        spawn_chunks(outdir, 1, 8, workers)
        report(outdir)
    end
end
main()
