# R4R5 (8.196, 8.193 [R] items 4-5):
#   Part 1 (R5 symmetry): compare :bf vs :status_quo under shared L3.1 resource bounds (budget = true, capacity = 1200, regen = 0.05) across seeds 1:24.
#   Part 2 (W10 P70c diagnosis): ablate art_only vs culture_only vs both on current :bf (morality=true, tiers=true) and on W7c :bf (morality=false, tiers=false) over seeds 1:24.
# Usage:
#   julia --project=sim tools/battery/r4_w10_p70c_diag.jl [--workers=4] [--out=/tmp/r4_cache]
#   julia -t 1 --project=sim tools/battery/r4_w10_p70c_diag.jl --worker OUTDIR SEED_START SEED_END

using BenefutureSim, Statistics, Printf, Serialization
withenv("BF_WORLD_ONLY" => "1") do
    include(normpath(joinpath(@__DIR__, "..", "..", "sim", "battery", "long_horizon.jl")))
end

const METRICS = (:floor_u, :floor_h, :median_u, :median_h, :worst_drop)
const MARGINS = (floor_u = 2.0, floor_h = 2.0, median_u = 2.0, median_h = 2.0, worst_drop = 1.0)
const ARMS = ("r5_bf", "r5_sq", "cur_base", "cur_art", "cur_cul", "cur_both", "w7c_base", "w7c_both")

function run_case(name::String, seed::Int, outdir::String)
    f = joinpath(outdir, "$(name)_$(seed).jls")
    isfile(f) && return deserialize(f)
    r = if name in ("r5_bf", "r5_sq")
        arm = name == "r5_bf" ? :bf : :status_quo
        w = world(seed; pop = false, arm = arm, stress = :stressed, steps = 120, decisions = 60)
        tr = run_coupled(w.econ, w.gov; seed = seed, epoch = 25, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
        sp = tr.success
        (seed = seed, floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, median_h = sp.median_h,
         worst_drop = sp.worst_drop, gov_acc = tr.gov_acc, fl_sum = sp.floor_u + sp.floor_h)
    else
        cur = startswith(name, "cur_")
        do_art = endswith(name, "_art") || endswith(name, "_both")
        do_cul = endswith(name, "_cul") || endswith(name, "_both")
        w = world(seed; pop = false, arm = :bf, stress = :stressed, steps = 120, decisions = 80, morality = cur, tiers = cur)
        e0 = w.econ; na = length(e0.agents)
        econ = do_art ? M3cParams((get(Dict{Symbol,Any}(
            :art_domains => [3], :art_audience => 80, :art_confound => 0.62,
            :art_deconvolve => true, :art_surplus_weight => 1.0, :art_hype_agents => [na - 1, na]
        ), fld, getfield(e0, fld)) for fld in fieldnames(M3cParams))...) : e0
        gov_fn(tr) = begin
            g0 = w.gov(tr)
            do_cul ? M5Params((get(Dict{Symbol,Any}(:culture_di_n => true, :culture_init_mono => true), fld, getfield(g0, fld)) for fld in fieldnames(M5Params))...) : g0
        end
        tr = run_coupled(econ, gov_fn; seed = seed, epoch = 30, coupled = true, m5_decisions = 80, continuous = true, unified = false)
        sp = tr.success
        (seed = seed, floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u, median_h = sp.median_h,
         worst_drop = sp.worst_drop, gov_acc = NaN, fl_sum = sp.floor_u + sp.floor_h)
    end
    tmp = f * ".tmp.$(getpid())"
    serialize(tmp, r)
    mv(tmp, f; force = true)
    r
end

function spawn_chunks(outdir::String, s1::Int, s2::Int, workers::Int)
    mkpath(outdir)
    missing_seeds = [s for s in s1:s2 if any(nm -> !isfile(joinpath(outdir, "$(nm)_$(s).jls")), ARMS)]
    isempty(missing_seeds) && return
    if workers <= 1
        for s in missing_seeds, nm in ARMS
            run_case(nm, s, outdir)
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
    println("\n=== Part 1: R5 Shared L3.1 Resource Bounds (:bf vs :status_quo, 120 steps, n = 24) ===")
    bf = [rd("r5_bf", s) for s in 1:24]
    sq = [rd("r5_sq", s) for s in 1:24]
    for m in (:floor_u, :floor_h, :median_u, :median_h, :worst_drop, :gov_acc)
        d = [getfield(a, m) - getfield(b, m) for (a, b) in zip(bf, sq)]
        pe = paired_effect(d; z = 2.0)
        @printf("  %-10s | bf %7.3f vs sq %7.3f | diff %+7.3f ± %5.3f | sig(z=2)=%s\n",
                String(m), mean(getfield(a, m) for a in bf), mean(getfield(b, m) for b in sq), pe.mean, pe.se, string(pe.significant))
    end

    println("\n=== Part 2: W10 P70c Ablation (120 steps, epoch=30, m5_dec=80, n = 24) ===")
    for (label, on, base) in (
        ("cur art_only vs cur_base",     "cur_art",  "cur_base"),
        ("cur culture_only vs cur_base", "cur_cul",  "cur_base"),
        ("cur both vs cur_base",         "cur_both", "cur_base"),
        ("w7c both vs w7c_base",         "w7c_both", "w7c_base"),
    )
        ro = [rd(on, s) for s in 1:24]
        rb = [rd(base, s) for s in 1:24]
        dfl = [a.fl_sum - b.fl_sum for (a, b) in zip(ro, rb)]
        pe = paired_effect(dfl; z = 2.0)
        eq_u = equivalent([-x for x in dfl]; margin = 3.0, z = 2.0, side = :upper)
        dfu = [a.floor_u - b.floor_u for (a, b) in zip(ro, rb)]
        dfh = [a.floor_h - b.floor_h for (a, b) in zip(ro, rb)]
        @printf("  %-28s | fl_sum %+6.3f ± %5.3f (loss_hi=%+6.3f, non_reg_3=%s) | fu %+6.3f | fh %+6.3f\n",
                label, pe.mean, pe.se, eq_u.hi, string(eq_u.equivalent), mean(dfu), mean(dfh))
    end
end

function main()
    if "--worker" in ARGS
        idx = findfirst(==("--worker"), ARGS)
        outdir = ARGS[idx + 1]
        s1, s2 = parse(Int, ARGS[idx + 2]), parse(Int, ARGS[idx + 3])
        mkpath(outdir)
        for s in s1:s2, nm in ARMS
            run_case(nm, s, outdir)
        end
    else
        workers = 4
        outdir = "/tmp/r4_cache"
        for a in ARGS
            startswith(a, "--workers=") && (workers = clamp(parse(Int, split(a, "=")[2]), 1, 4))
            startswith(a, "--out=") && (outdir = String(split(a, "=")[2]))
        end
        @info "R4R5 diagnostic run (seeds 1:24, 8 arms)" workers outdir
        spawn_chunks(outdir, 1, 24, workers)
        report(outdir)
    end
end
main()
