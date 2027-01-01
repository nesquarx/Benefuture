# R3 (8.195, 8.193 [R] item 3): Precision re-measurement of privacy access tiers `[0.75, 0.90]`
# on composed `:bf` (`120` steps, `n = 48` paired seeds `1:48`, expanding to `64` if `t`-inflated `SE > margin / 4`
# or if either arm misses `all_5_equiv` at `48`). Uses up to 4 `-t 1` workers with atomic `.jls` caching.
#
# Usage:
#   julia --project=sim tools/battery/r3_privacy_precision.jl [--workers=4] [--out=/tmp/r3_cache]
#   julia -t 1 --project=sim tools/battery/r3_privacy_precision.jl --worker OUTDIR SEED_START SEED_END

using BenefutureSim, Statistics, Printf, Serialization
withenv("BF_WORLD_ONLY" => "1") do
    include(normpath(joinpath(@__DIR__, "..", "..", "sim", "battery", "long_horizon.jl")))
end

const METRICS = (:floor_u, :floor_h, :median_u, :median_h, :worst_drop)
const MARGINS = (floor_u = 2.0, floor_h = 2.0, median_u = 2.0, median_h = 2.0, worst_drop = 1.0)
const ARMS = Dict(
    "base"        => (Float64[],     Float64[]),
    "th75_90_s30" => ([0.75, 0.90],  [0.30, 0.15, 0.0]),
    "th75_90_s20" => ([0.75, 0.90],  [0.20, 0.10, 0.0]),
)
const ARM_ORDER = ("base", "th75_90_s30", "th75_90_s20")

function run_one(name::String, seed::Int, outdir::String)
    f = joinpath(outdir, "$(name)_$(seed).jls")
    isfile(f) && return deserialize(f)
    th, sig = ARMS[name]
    w = world(seed; pop = false, arm = :bf, stress = :stressed, steps = 120, decisions = 60, tiers = false)
    econ = if isempty(sig)
        w.econ
    else
        e0 = w.econ
        ov = Dict{Symbol,Any}(:tier_thresholds => th, :tier_σ => sig)
        M3cParams((get(ov, fld, getfield(e0, fld)) for fld in fieldnames(M3cParams))...)
    end
    tr = run_coupled(econ, w.gov; seed = seed, epoch = 25, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
    sp = tr.success; et = tr.econ_trace
    @assert all(isfinite, (sp.floor_u, sp.floor_h, sp.median_u, sp.median_h, sp.worst_drop))
    r = (
        seed = seed, arm = name,
        floor_u = sp.floor_u, floor_h = sp.floor_h,
        median_u = sp.median_u, median_h = sp.median_h,
        worst_drop = sp.worst_drop,
        tier_reader_err = et.tier_reader_err,
        tier_reads = et.tier_reads,
        access_tier_final = et.access_tier_final,
    )
    tmp = f * ".tmp.$(getpid())"
    serialize(tmp, r)
    mv(tmp, f; force = true)
    r
end

function run_batch(outdir::String, s1::Int, s2::Int)
    mkpath(outdir)
    for s in s1:s2, name in ARM_ORDER
        run_one(name, s, outdir)
    end
end

function spawn_chunks(outdir::String, s1::Int, s2::Int, workers::Int)
    missing_seeds = [s for s in s1:s2 if any(name -> !isfile(joinpath(outdir, "$(name)_$(s).jls")), ARM_ORDER)]
    isempty(missing_seeds) && return
    if workers <= 1
        for s in missing_seeds, name in ARM_ORDER
            run_one(name, s, outdir)
        end
        return
    end
    n_w = min(workers, length(missing_seeds))
    chunks = [Tuple{Int,Int}[] for _ in 1:n_w]
    # contiguous chunks over sorted seed range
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

function report_n(outdir::String, n::Int)
    base = [deserialize(joinpath(outdir, "base_$(s).jls")) for s in 1:n]
    println("\n=== R3 Privacy [0.75, 0.90] Precision Check (composed :bf, 120 steps, n = $n, paired vs base) ===")
    summary = Dict{String,NamedTuple}()
    for name in ("th75_90_s30", "th75_90_s20")
        rs = [deserialize(joinpath(outdir, "$(name)_$(s).jls")) for s in 1:n]
        th, sig = ARMS[name]
        println("\n--- $name (thresholds=$th, sigma=$sig, n=$n) ---")
        all_eq = true
        all_prec = true
        for m in METRICS
            d = [getfield(r, m) - getfield(b, m) for (r, b) in zip(rs, base)]
            eq = equivalent(d; margin = MARGINS[m], z = 2.0)
            pe = paired_effect(d; z = 2.0, direction = :down)
            se_inf = pe.se * BenefutureSim.t_inflation(n - 1)
            prec_ok = se_inf <= MARGINS[m] / 4
            all_eq &= eq.equivalent
            all_prec &= prec_ok
            @printf("  %-10s | mean %+6.3f se %5.3f se_t %5.3f | CI [%+6.3f, %+6.3f] | eq(±%.1f): %-5s | prec_ok: %-5s | down_sig: %s\n",
                    String(m), eq.mean, pe.se, se_inf, eq.lo, eq.hi, MARGINS[m], string(eq.equivalent), string(prec_ok), string(pe.significant))
        end
        t_all = vcat((r.access_tier_final for r in rs)...)
        counts = [count(==(t), t_all) for t in 1:3]
        out_pct = 100.0 * (1.0 - counts[1] / length(t_all))
        dec_t1_slots = sum(count(==(1), r.access_tier_final[end-1:end]) for r in rs)
        dec_t1_both = count(r -> all(==(1), r.access_tier_final[end-1:end]), rs)
        r_err = mean(r.tier_reader_err for r in rs)
        r_cnt = sum(r.tier_reads for r in rs)
        @printf("  SUMMARY: all_5_equiv=%s | all_prec=%s | final_tiers=%s | out_of_t1=%.1f%% | deceit_t1=%d/%d (%.1f%%, both=%d/%d) | err=%s | reads=%s\n",
                string(all_eq), string(all_prec), string(counts), out_pct, dec_t1_slots, 2 * n, 100.0 * dec_t1_slots / (2 * n),
                dec_t1_both, n, string(round.(r_err; digits = 4)), string(r_cnt))
        summary[name] = (all_eq = all_eq, all_prec = all_prec)
    end
    summary
end

function main()
    if "--worker" in ARGS
        idx = findfirst(==("--worker"), ARGS)
        outdir = ARGS[idx + 1]
        s1, s2 = parse(Int, ARGS[idx + 2]), parse(Int, ARGS[idx + 3])
        run_batch(outdir, s1, s2)
    else
        workers = 4
        outdir = "/tmp/r3_cache"
        for a in ARGS
            startswith(a, "--workers=") && (workers = clamp(parse(Int, split(a, "=")[2]), 1, 4))
            startswith(a, "--out=") && (outdir = String(split(a, "=")[2]))
        end
        @info "R3 precision run stage 1 (seeds 1:48)" workers outdir
        spawn_chunks(outdir, 1, 48, workers)
        s48 = report_n(outdir, 48)
        if any(v -> !v.all_eq || !v.all_prec, values(s48))
            @info "Expanding R3 precision run to seeds 49:64 (n = 64)" s48
            spawn_chunks(outdir, 49, 64, workers)
            report_n(outdir, 64)
        end
    end
end
main()
