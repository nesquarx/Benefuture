# usage: julia --project=sim tools/battery/w8_composed_analyse.jl OUTDIR   (after w8_composed.jl)
using BenefutureSim, Serialization, Printf
dir = ARGS[1]
rd(nm, s) = deserialize(joinpath(dir, "$(nm)_$(s).jls"))
seeds = sort([parse(Int, match(r"^off_(\d+)\.jls$", f).captures[1]) for f in readdir(dir) if occursin(r"^off_\d+\.jls$", f) && isfile(joinpath(dir, replace(f, "off" => "on")))])
for (m, margin) in ((:floor_u, 2.0), (:floor_h, 2.0), (:median_u, 2.0), (:median_h, 2.0), (:worst_drop, 1.0))
    d = [getfield(rd("on", s), m) - getfield(rd("off", s), m) for s in seeds]
    e = equivalent(d; margin = margin, z = 2.0)
    pe = paired_effect(d; z = 2.0, direction = :down)
    @printf("%-10s on - off mean %+.2f se %.2f n %d  interval (%.2f, %.2f)  equivalent within %.1f: %s  down-significant: %s\n", m, e.mean, pe.se, e.n, e.lo, e.hi, margin, e.equivalent, pe.significant)
end
on = [rd("on", s) for s in seeds]
@printf("links mean %.1f; near-end defect rate %.3f, mid-life %.3f; dead currency to commons mean %.1f\n", sum(r.links for r in on) / length(on),
        sum(r.eos[2] / max(1, r.eos[1]) for r in on if !isempty(r.eos)) / length(on), sum(r.eos[4] / max(1, r.eos[3]) for r in on if !isempty(r.eos)) / length(on), sum(r.to_commons for r in on) / length(on))
