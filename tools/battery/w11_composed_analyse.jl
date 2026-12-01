# usage: julia --project=sim tools/battery/w11_composed_analyse.jl OUTDIR   (after w11_composed.jl)
using BenefutureSim, Serialization, Printf
dir = ARGS[1]
rd(nm, s) = deserialize(joinpath(dir, "$(nm)_$(s).jls"))
have(s) = all(isfile(joinpath(dir, "$(nm)_$(s).jls")) for nm in ("base", "dormant", "observed", "unobserved"))
seeds = sort([parse(Int, match(r"^base_(\d+)\.jls$", f).captures[1]) for f in readdir(dir) if occursin(r"^base_\d+\.jls$", f)])
seeds = filter(have, seeds)
println("seeds: ", length(seeds))
for (a, b) in (("dormant", "base"), ("observed", "base"), ("unobserved", "base"), ("observed", "unobserved")), (m, margin) in ((:floor_u, 2.0), (:floor_h, 2.0), (:median_u, 2.0), (:median_h, 2.0), (:worst_drop, 1.0))
    d = [getfield(rd(a, s), m) - getfield(rd(b, s), m) for s in seeds]
    e = equivalent(d; margin = margin, z = 2.0)
    pe = paired_effect(d; z = 2.0, direction = :down)
    @printf("%-10s %-10s - %-10s mean %+.2f se %.2f n %d  interval (%.2f, %.2f)  equivalent within %.1f: %s  down-significant: %s\n", m, a, b, e.mean, pe.se, e.n, e.lo, e.hi, margin, e.equivalent, pe.significant)
end
same(a, b) = all(getfield(a, f) == getfield(b, f) for f in (:floor_u, :floor_h, :median_u, :median_h, :worst_drop, :peak_u))
println("dormant == base bit-identical on the success pattern: ", all(same(rd("dormant", s), rd("base", s)) for s in seeds))
