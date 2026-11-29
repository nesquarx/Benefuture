# usage: julia --project=sim tools/battery/w7c_composed_analyse.jl OUTDIR   (after w7c_composed.jl)
using BenefutureSim, Serialization, Printf
dir = ARGS[1]
rd(nm, s) = deserialize(joinpath(dir, "$(nm)_$(s).jls"))
seeds = sort([parse(Int, match(r"^entity_(\d+)\.jls$", f).captures[1]) for f in readdir(dir) if occursin(r"^entity_\d+\.jls$", f) && isfile(joinpath(dir, replace(f, "entity" => "bothN"))) && isfile(joinpath(dir, replace(f, "entity" => "both0")))])
for (a, b) in (("bothN", "entity"), ("bothN", "both0"), ("both0", "entity")), (m, margin) in ((:floor_u, 2.0), (:floor_h, 2.0), (:median_u, 2.0), (:median_h, 2.0), (:worst_drop, 1.0))
    d = [getfield(rd(a, s), m) - getfield(rd(b, s), m) for s in seeds]
    e = equivalent(d; margin = margin, z = 2.0)
    pe = paired_effect(d; z = 2.0, direction = :down)
    @printf("%-10s %-5s - %-6s mean %+.2f se %.2f n %d  interval (%.2f, %.2f)  equivalent within %.1f: %s  down-significant: %s\n", m, a, b, e.mean, pe.se, e.n, e.lo, e.hi, margin, e.equivalent, pe.significant)
end
