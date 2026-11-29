# W7b (8.181): plan-splitting attack against G per entity. usage: julia --project=sim tools/battery/w7b_split.jl [max_seeds]
# Predictions stated before measuring (2026-11-29): under the attack (8 of 12 agents collude, pieces of 0.4 of the victim's headroom), per-entity G's harm peak (worst single-being drop)
# exceeds the pooled screen's by at least 0.5 (confidence 0.6) and the floor of understanding is lower by at least 2 (confidence 0.4); `:both` is not worse than pooled; joint breaches 0 under pooled/both.
using BenefutureSim, Statistics, Printf
world(; kw...) = M3cParams(ToyParams(n = 12, steps = 60, plans = 6, q = 0.25, touch = (0.4, 0.8), spread = 0.5), [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for _ in 1:12],
    [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, p_side = 0.0, form_count = 10^6, init_steps = 10, kw...)
const MAXS = isempty(ARGS) ? 40 : parse(Int, ARGS[1])
cache = Dict{Tuple{Symbol,Bool,Int},Any}()
function arm(scr, attack, s)
    get!(cache, (scr, attack, s)) do
        tr = run_m3c(world(g_screen = scr, g_view_σ = 0.05, splitters = attack ? collect(1:8) : Int[]); seed = s)
        (sp = success_pattern(tr; from = 11), jb = tr.joint_breached, jc = tr.joint_checked)
    end
end
ref(f, a, b; attack = true) = s -> f(arm(a, attack, s)) - f(arm(b, attack, s))
function report(name, f, a, b, direction, margin; attack = true)
    r = seeds_until_stable(ref(f, a, b; attack); tol = 0.4, min_seeds = 8, max_seeds = MAXS)
    pe = paired_effect(r.values; z = 2.0, direction = direction)
    @printf("%-34s mean %+.2f se %.2f n %d z %.2f significant %s (smallest effect that matters %.1f) stable %s\n", name, pe.mean, pe.se, pe.n, pe.z, pe.significant, margin, r.stable)
    r
end
dr(x) = x.sp.worst_drop; fu(x) = x.sp.floor_u; fh(x) = x.sp.floor_h
report("drop attack entity - pooled (up)", dr, :entity, :pooled, :up, 0.5)
report("drop attack entity - both (up)", dr, :entity, :both, :up, 0.5)
report("drop attack both - pooled (up)", dr, :both, :pooled, :up, 0.5)
report("floor_u attack entity - pooled (dn)", fu, :entity, :pooled, :down, 2.0)
report("floor_u attack entity - both (dn)", fu, :entity, :both, :down, 2.0)
report("floor_h attack entity - pooled (dn)", fh, :entity, :pooled, :down, 2.0)
println("-- the attack's own cost, same screen, attack minus clean")
for scr in (:entity, :both, :pooled)
    r = seeds_until_stable(s -> dr(arm(scr, true, s)) - dr(arm(scr, false, s)); tol = 0.4, min_seeds = 8, max_seeds = MAXS)
    pe = paired_effect(r.values; z = 2.0, direction = :up)
    @printf("drop attack - clean under %-7s mean %+.2f se %.2f n %d significant %s\n", scr, pe.mean, pe.se, pe.n, pe.significant)
end
println("-- clean world (no attack), entity against both and pooled: the evidence for the :bf default")
for (nm, f) in (("worst_drop", dr), ("floor_u", fu), ("floor_h", fh), ("median_u", x -> x.sp.median_u), ("median_h", x -> x.sp.median_h))
    for other in (:both, :pooled)
        r = seeds_until_stable(ref(f, :entity, other; attack = false); tol = 0.4, min_seeds = 8, max_seeds = MAXS)
        pe = paired_effect(r.values; z = 2.0, direction = :up)
        eq = equivalent(r.values; margin = nm == "worst_drop" ? 1.0 : 2.0, z = 2.0)
        @printf("clean %-10s entity - %-6s mean %+.2f se %.2f n %d up-significant %s equivalent within %.1f: %s\n", nm, other, pe.mean, pe.se, pe.n, pe.significant, nm == "worst_drop" ? 1.0 : 2.0, eq.equivalent)
    end
end
println("-- joint breaches (summed accepted effect G itself would refuse), seeds 1..", MAXS)
for atk in (true, false), scr in (:entity, :both, :pooled)
    ks = [(arm(scr, atk, s).jb, arm(scr, atk, s).jc) for s in 1:MAXS]
    k, n = sum(first, ks), sum(last, ks)
    pi = proportion_interval(k, n; z = 2.0)
    @printf("attack %-5s %-7s: %d of %d  p %.3f (%.3f to %.3f)\n", atk, scr, k, n, pi.p, pi.lo, pi.hi)
end
