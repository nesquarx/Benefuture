# SG2 ablation, transfer checks (8.206): do the results that held with not-shown groups scored at zero also hold scored at the estimate?
#   julia --project=sim sim/test/sg2_ablation_checks.jl <first seed> <last seed>
using BenefutureSim, Printf
include(joinpath(@__DIR__, "sg2_worlds.jl"))
g(r) = (r.tr.worst_drop[end], r.tr.floor_u[end] - r.tr.floor_u[1], r.tr.median_u[end] - r.tr.median_u[1])
for s in parse(Int, ARGS[1]):parse(Int, ARGS[2])
    e = (; unshown = :estimate); un = sg2_pool(:uniform)
    a = g(sg2_run(s, :A; pool = un)); b = g(sg2_run(s, :B; pool = un, e...))
    tb = sg2_run(s, :B; pool = un, tiny = 5, e...); tc = sg2_run(s, :C; pool = un, tiny = 5, e...)
    w(rt) = sg2_run(s, :B; pool = sg2_pool(:wrong), contaminate = true, hf = 0.2, steps = 40, retest = rt, e...)
    w1, w0 = w(SG2.retest), w(0.0)
    @printf("%d,%.4f,%.4f,%.4f,%d,%d,%d,%d,%d\n", s, b[1] - a[1], b[2] - a[2], b[3] - a[3], count(>=(195), tb.deployed), count(>(0), tc.deployed), w1.ever_refused_B, w1.readmit_step, w0.readmit_step)
end
