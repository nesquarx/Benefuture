# SG1 measurements (predictions registered in COORDINATION.md before measuring): julia --project=sim sim/test/sg1_measurements.jl [seeds [seed offset]]
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "sg1_worlds.jl"))
N = length(ARGS) >= 1 ? parse(Int, ARGS[1]) : 300
OFF = length(ARGS) >= 2 ? parse(Int, ARGS[2]) : 0
seeds = (1:N) .+ OFF
fmt(p) = string(round(p.p, digits = 3), " [", round(p.lo, digits = 3), ", ", round(p.hi, digits = 3), "]")

# 1. a true 30% subgroup among 8 candidates, +1 against 0, σ = 1.5, 400 records
f1 = [subgroup_find(sg1_world(s, :m1).y, sg1_world(s, :m1).T) for s in seeds]
k1 = count(f -> f.found && f.trait == 1, f1)
println("M1 found the true trait: ", k1, "/", N, " ", fmt(proportion_interval(k1, N)), "; found another trait: ", count(f -> f.found && f.trait != 1, f1))

# 2. no effect anywhere: false discovery with 8 and 100 candidates (z = 2)
for m in (8, 100)
    fd = [subgroup_find(sg1_world(s, :m2; m, null = true).y, sg1_world(s, :m2; m, null = true).T) for s in seeds]
    k = count(f -> f.found, fd); sel = count(f -> abs(f.t_chosen) > f.bar, fd)
    println("M2 m=$m false discoveries: ", k, "/", N, " ", fmt(proportion_interval(k, N)), "; passed the choosing bar alone (no confirmation): ", sel)
end

# 3. fresh records: the model discovered on 400 records against the population average, paired seeds, z = 3
function m3(s; null = false)
    tr = sg1_world(s, :m3train; null); fr = sg1_world(s, :m3fresh; null)
    ot = Float64.(tr.y .> 0.5); of = Float64.(fr.y .> 0.5)
    pe = peel_fit = subgroup_peel(tr.y, tr.T; z = 3.0)
    lab_t = sg1_assign(tr.T, pe.rounds); lab_f = sg1_assign(fr.T, pe.rounds)
    rate = Dict(g => clamp(mean(ot[lab_t .== g]), 0.02, 0.98) for g in unique(lab_t))
    aware = [rate[g] for g in lab_f]; avg = fill(clamp(mean(ot), 0.02, 0.98), length(of))
    ages = zeros(length(of))
    ta = resolution_test(aware, of, ages, 1e9; bins = 10, z = 3.0); tv = resolution_test(avg, of, ages, 1e9; bins = 10, z = 3.0)
    (d = ta.resolution - tv.resolution, clears = ta.resolution > ta.needed, groups = length(unique(lab_t)))
end
r3 = [m3(s) for s in seeds]
e3 = paired_effect([r.d for r in r3]; z = 3.0)
kc = count(r -> r.clears, r3)
println("M3 resolution gain on fresh records: mean ", round(e3.mean, digits = 4), " se ", round(e3.se, digits = 4), " z(t-inflated) ", round(e3.z, digits = 2), " significant ", e3.significant, "; aware clears the detectability bar in ", kc, "/", N, " ", fmt(proportion_interval(kc, N)))
r3n = [m3(s; null = true) for s in seeds]
kn = count(r -> r.clears, r3n)
println("M3 control (no subgroup): aware clears the bar in ", kn, "/", N, " ", fmt(proportion_interval(kn, N)), "; mean gain ", round(mean(r.d for r in r3n), digits = 5))

M4N = length(ARGS) >= 3 ? parse(Int, ARGS[3]) : 2000
# 4. +1 for 30%, -0.5 for 10%: mean positive, accepted today; the new rule refuses the harmed group only
function m4(s; n = M4N, σ = 1.5, hb = 0.1)
    rng = det_rng(s, :m4)
    grp = rand(rng, n); A = grp .< 0.3; B = (grp .>= 0.3) .& (grp .< 0.4)
    T = sg1_traits(rng, n, 8; sub = 0.3, base = A)
    T[:, 1] = A; T[:, 2] = B
    y = 1.0 .* A .- 0.5 .* B .+ σ .* randn(rng, n)
    old = select_candidate([0.0, mean(y)], [0.0, std(y) / sqrt(n)]; z = 2.0) == 2
    pe = subgroup_peel(y, T; z = 2.0)
    G = maximum(pe.labels) + 1
    v = group_verdict(y, pe.labels, G; harm_boundary = hb, z = 2.0, min_records = 20)
    tj = Dict(r => abs(t) for (r, t) in enumerate(pe.rounds) if t != 0)
    gA = [r for (r, j) in tj if j == 1]; gB = [r for (r, j) in tj if j == 2]
    okA = length(gA) == 1 && v[gA[1] + 1].code == 1
    okB = length(gB) == 1 && v[gB[1] + 1].code == -1
    okR = v[1].code != -1
    (old = old, mean = mean(y), ok = okA && okB && okR, okA = okA, okB = okB, okR = okR)
end
r4 = [m4(s) for s in seeds]
k4 = count(r -> r.ok, r4)
println("M4 (n = $M4N records) mean ", round(mean(r.mean for r in r4), digits = 3), "; accepted by the existing rule ", count(r -> r.old, r4), "/", N, "; new rule refuses the harmed group only and keeps the helped: ", k4, "/", N, " ", fmt(proportion_interval(k4, N)),
        " (helped kept ", count(r -> r.okA, r4), ", harmed refused ", count(r -> r.okB, r4), ", remainder not refused ", count(r -> r.okR, r4), ")")

# 5. gaming: harm no recorded trait separates (15% of beings at -1.5, the rest +0.5; 200 beings x 20 records), against none
function m5(s; harmed)
    b = sg1_beings(s, :m5; harmed)
    nb = length(b.isharm)
    vb = group_verdict(b.y, b.being, nb; harm_boundary = 0.1, z = 2.0, min_records = 10)
    vg = group_verdict(b.y, zeros(Int, length(b.y)), 1; harm_boundary = 0.1, z = 2.0, min_records = 20)
    un = unresolved_harm([x.code for x in vb], zeros(Int, nb), 1; z = 2.0)
    (pooled = vg[1].code, cl = clearance(vg, un)[1])
end
rh = [m5(s; harmed = 0.15) for s in seeds]; r0 = [m5(s; harmed = 0.0) for s in seeds]
kh = count(r -> r.pooled == 1 && r.cl == 3, rh); k0 = count(r -> r.cl == 3, r0)
println("M5 hidden harm reported unresolved (pooled verdict alone would clear): ", kh, "/", N, " ", fmt(proportion_interval(kh, N)), "; false unresolved flags with no harm: ", k0, "/", N, " ", fmt(proportion_interval(k0, N)))
# harm too diffuse for individuals: 5% of beings at -0.7
rd = [m5(s; harmed = 0.05) for s in seeds]
println("M5b harm of 5% of beings (-1.5) hidden: cleared as useful ", count(r -> r.cl == 1, rd), "/", N, ", unresolved ", count(r -> r.cl == 3, rd), "/", N)
