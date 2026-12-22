# How many records the subgroup rule needs at the effect sizes of docs/CALIBRATION.md 3.12 (BACKPROPAGATION 8.207).
#   julia --project=sim tools/battery/sg5_realistic_sizes.jl
# Outcome SD 1.5; modifier 0.45 (0.3 SD); unexplained individual spread 0.4; 8 traits. 200 seeds (5001 on), fixed.
# helped: 30% gain 0.45 more than the rest (mean of the rest 0). harmed: 10% at -0.3 where everyone else gains 0.3.
# Predictions, fixed before the run: P1 helped found < 15% of seeds at 400 (P0.8); P2 >= 80% first reached at 2000 (P0.6);
# P3 harmed refused < 50% at 4000 (P0.6); P4 most of the harmed sit in a group cleared as useful in > 30% at 1000 (P0.65).
using BenefutureSim, Printf
include(joinpath(@__DIR__, "..", "..", "sim", "test", "sg1_worlds.jl"))
const S = 5001:5200
noise = sqrt(1.5^2 + 0.4^2)
function run1(seed, n, kind)
    rng = det_rng(seed, :sg5)
    T = sg1_traits(rng, n, 8; sub = kind == :helped ? 0.3 : 0.1)
    e = kind == :helped ? 0.45 .* T[:, 1] : ifelse.(T[:, 1] .> 0.5, -0.3, 0.3)
    y = e .+ noise .* randn(rng, n)
    p = subgroup_peel(y, T; z = 2.0, min_group = 20, max_groups = 4)
    lab = sg1_assign(T, p.rounds)
    v = group_verdict(y, lab, maximum(lab) + 1; harm_boundary = 0.1, z = 2.0, min_records = 20)
    codes = [v[l + 1].code for l in lab[T[:, 1] .> 0.5]]
    (found = any(r -> abs(r) == 1, p.rounds), refused = 2 * count(==(-1), codes) > length(codes), cleared = 2 * count(==(1), codes) > length(codes))
end
for kind in (:helped, :harmed), n in (400, 1000, 2000, 4000, 8000, 16000)
    r = [run1(s, n, kind) for s in S]
    @printf("%s n=%d found %d refused %d cleared %d of %d\n", kind, n, count(x -> x.found, r), count(x -> x.refused, r), count(x -> x.cleared, r), length(S)); flush(stdout)
end
