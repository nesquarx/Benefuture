# usage: julia --project=sim tools/battery/rep_8179_analyse.jl OUTDIR FIRST LAST
# Pre-registered margins (COORDINATION.md 2026-11-29): floor_u 2.0, floor_h 2.0, median_u 2.0, worst_drop 0.5, gov_acc 0.01; stalls: murphy upper bound <= 0.06.
using BenefutureSim, Serialization, Statistics, Printf
const OUT = ARGS[1]; const SEEDS = parse(Int, ARGS[2]):parse(Int, ARGS[3])
ld(rule, s) = deserialize(joinpath(OUT, "$(rule)_$(s).jls"))
B = [ld(:brier, s) for s in SEEDS]; M = [ld(:murphy, s) for s in SEEDS]
n = length(SEEDS)
for (rule, R) in ((:brier, B), (:murphy, M))
    k = count(r -> !r.converged, R)
    pi = proportion_interval(k, n)
    @printf("%s: stalls %d/%d p=%.4f interval [%.4f, %.4f]; median converge_step %s\n", rule, k, n, pi.p, pi.lo, pi.hi, median([r.converge_step for r in R if r.converged]))
end
margins = (floor_u = 2.0, floor_h = 2.0, median_u = 2.0, worst_drop = 0.5, gov_acc = 0.01)
for m in keys(margins)
    d = [getfield(M[i], m) - getfield(B[i], m) for i in 1:n]
    ok = filter(isfinite, d)
    e = equivalent(ok; margin = margins[m]); p = paired_effect(ok; z = 2.0, direction = :up)
    hw = (e.hi - e.lo) / 2
    @printf("%s: n=%d mean=%+.4f interval [%+.4f, %+.4f] half-width %.4f margin %.3f equivalent=%s detectable=%s significant_up=%s\n",
            m, e.n, e.mean, e.lo, e.hi, hw, margins[m], e.equivalent, hw <= margins[m], p.significant)
end
