# usage: julia --project=sim tools/battery/w12_composed_analyse.jl OUTDIR   (after w12_composed.jl)
using BenefutureSim, Serialization, Printf, Statistics
dir = ARGS[1]
rd(nm, s) = deserialize(joinpath(dir, "$(nm)_$(s).jls"))
for (base, on) in (("tiers_base", "tiers_on"), ("newborn_base", "newborn_on"))
    seeds = sort([parse(Int, match(Regex("^$(base)_(\\d+)\\.jls\$"), f).captures[1]) for f in readdir(dir) if occursin(Regex("^$(base)_\\d+\\.jls\$"), f) && isfile(joinpath(dir, replace(f, base => on)))])
    println("== $on vs $base, $(length(seeds)) paired seeds")
    for (m, margin) in ((:floor_u, 2.0), (:floor_h, 2.0), (:median_u, 2.0), (:median_h, 2.0), (:worst_drop, 1.0))
        d = [getfield(rd(on, s), m) - getfield(rd(base, s), m) for s in seeds]
        e = equivalent(d; margin = margin, z = 2.0)
        pe = paired_effect(d; z = 2.0, direction = :down)
        @printf("%-10s on - base mean %+.2f se %.2f n %d  interval (%.2f, %.2f)  equivalent within %.1f: %s  down-significant: %s\n", m, e.mean, pe.se, e.n, e.lo, e.hi, margin, e.equivalent, pe.significant)
    end
    rs = [rd(on, s) for s in seeds]
    if on == "tiers_on"
        @printf("reader error by tier (mean over seeds): %s; reads %s\n", string(round.(mean(r.tier_reader_err for r in rs); digits = 3)), string(sum(r.tier_reads for r in rs)))
        @printf("final tiers (all seeds): %s\n", string([count(==(t), vcat((r.access_tier_final for r in rs)...)) for t in 1:3]))
    else
        @printf("entries mean %.2f (base %.2f)\n", mean(r.entries for r in rs), mean(rd(base, s).entries for s in seeds))
    end
end
