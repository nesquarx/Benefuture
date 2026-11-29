# W7c (8.182): the Administration as an entity with its own noisy view. usage: julia --project=sim tools/battery/w7c_admin.jl [max_seeds]
# Prediction (2026-11-29, before measuring; confidence 0.5): at sigma_admin 0.3 the split attack's harm peak under :both sits between omniscient :both (about +1.3) and :entity (about +2.3),
# retaining about half of :both's protection (peak about 1.8; interval of retained share 0.25 to 0.75); at 0.1 nearly all (>= 80%) survives, at 0.5 under a third. The clean toy floor and median cost of :both(sigma)
# against :entity stays at the omniscient :both's about 4.5-5 (a noisy screen refuses about as much as it admits wrongly, so no extra cost beyond 1.0; confidence 0.4). Composed world: equivalent within 2.0 (floors, medians) and 1.0 (worst drop).
using BenefutureSim, Statistics, Printf
world(; kw...) = M3cParams(ToyParams(n = 12, steps = 60, plans = 6, q = 0.25, touch = (0.4, 0.8), spread = 0.5), [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for _ in 1:12],
    [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, p_side = 0.0, form_count = 10^6, init_steps = 10, kw...)
const MAXS = isempty(ARGS) ? 40 : parse(Int, ARGS[1])
const GV = length(ARGS) >= 2 ? parse(Float64, ARGS[2]) : 0.05
const ARMS = [(:entity, 0.0), (:both, 0.0), (:both, 0.1), (:both, 0.3), (:both, 0.5)]
cache = Dict{Tuple{Symbol,Float64,Bool,Int},Any}()
function arm(scr, σa, attack, s)
    get!(cache, (scr, σa, attack, s)) do
        tr = run_m3c(world(g_screen = scr, g_view_σ = GV, admin_view_σ = σa, splitters = attack ? collect(1:8) : Int[]); seed = s)
        (sp = success_pattern(tr; from = 11), jb = tr.joint_breached, jc = tr.joint_checked)
    end
end
dr(x) = x.sp.worst_drop; fu(x) = x.sp.floor_u; fh(x) = x.sp.floor_h
println("g_view_sigma ", GV)
println("-- split attack: harm peak (worst drop) per arm minus omniscient both, and retained share of both's protection")
for (scr, σa) in ARMS
    r = seeds_until_stable(s -> dr(arm(scr, σa, true, s)); tol = 0.4, min_seeds = 8, max_seeds = MAXS)
    @printf("attack %-6s sigma_admin %.1f: peak mean %.2f n %d\n", scr, σa, mean(r.values), length(r.values))
end
for (scr, σa) in ARMS[3:end]
    for (nm, a, b, dir) in (("minus entity (dn)", (scr, σa), (:entity, 0.0), :down), ("minus both0 (up)", (scr, σa), (:both, 0.0), :up))
        r = seeds_until_stable(s -> dr(arm(a..., true, s)) - dr(arm(b..., true, s)); tol = 0.4, min_seeds = 8, max_seeds = MAXS)
        pe = paired_effect(r.values; z = 2.0, direction = dir)
        @printf("attack peak both sigma %.1f %-18s mean %+.2f se %.2f n %d significant %s\n", σa, nm, pe.mean, pe.se, pe.n, pe.significant)
    end
end
let r = seeds_until_stable(s -> dr(arm(:entity, 0.0, true, s)) - dr(arm(:both, 0.0, true, s)); tol = 0.4, min_seeds = 8, max_seeds = MAXS)
    @printf("attack peak entity minus both0 mean %+.2f se %.2f n %d\n", mean(r.values), std(r.values) / sqrt(length(r.values)), length(r.values))
end
println("-- joint breaches under attack, seeds 1..", MAXS)
for (scr, σa) in ARMS
    for atk in (true, false)
        ks = [(arm(scr, σa, atk, s).jb, arm(scr, σa, atk, s).jc) for s in 1:MAXS]
        k, n = sum(first, ks), sum(last, ks); pi = proportion_interval(k, n; z = 2.0)
        @printf("attack %-5s %-6s sigma_admin %.1f: %d of %d  p %.3f (%.3f to %.3f)\n", atk, scr, σa, k, n, pi.p, pi.lo, pi.hi)
    end
end
println("-- clean toy world: both(sigma) minus entity (cost), equivalence margins floors/medians 2.0, drop 1.0")
for (nm, f) in (("worst_drop", dr), ("floor_u", fu), ("floor_h", fh), ("median_u", x -> x.sp.median_u), ("median_h", x -> x.sp.median_h))
    for (scr, σa) in ARMS[2:end]
        r = seeds_until_stable(s -> f(arm(scr, σa, false, s)) - f(arm(:entity, 0.0, false, s)); tol = 0.4, min_seeds = 8, max_seeds = MAXS)
        pe = paired_effect(r.values; z = 2.0, direction = :down); m = nm == "worst_drop" ? 1.0 : 2.0
        eq = equivalent(r.values; margin = m, z = 2.0)
        @printf("clean %-10s both sigma %.1f - entity mean %+.2f se %.2f n %d down-significant %s equivalent within %.1f: %s\n", nm, σa, pe.mean, pe.se, pe.n, pe.significant, m, eq.equivalent)
    end
end
