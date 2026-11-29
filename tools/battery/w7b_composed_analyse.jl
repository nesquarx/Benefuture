# usage: julia --project=sim tools/battery/w7b_composed_analyse.jl OUTDIR   (after w7b_composed.jl)
using BenefutureSim, Serialization, Printf
dir = ARGS[1]
rd(scr, s) = deserialize(joinpath(dir, "$(scr)_$(s).jls"))
seeds = sort([parse(Int, match(r"entity_(\d+)\.jls$", f).captures[1]) for f in readdir(dir) if occursin(r"^entity_\d+\.jls$", f)])
for other in (:pooled, :both), (m, margin) in ((:floor_u, 2.0), (:floor_h, 2.0), (:median_u, 2.0), (:median_h, 2.0), (:worst_drop, 1.0))
    d = [getfield(rd(:entity, s), m) - getfield(rd(other, s), m) for s in seeds]
    e = equivalent(d; margin = margin, z = 2.0)
    pe = paired_effect(d; z = 2.0, direction = :up)
    @printf("%-10s entity - %-6s mean %+.2f se %.2f n %d  interval (%.2f, %.2f)  equivalent within %.1f: %s  up-significant: %s\n", m, other, e.mean, pe.se, e.n, e.lo, e.hi, margin, e.equivalent, pe.significant)
end
