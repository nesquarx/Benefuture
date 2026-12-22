# SG2 measurements (8.206). Usage:
#   julia --project=sim sim/test/sg2_measurements.jl run <first seed> <last seed> <out.tsv>   (one shard; shards run in parallel)
#   julia --project=sim sim/test/sg2_measurements.jl report <out1.tsv> [<out2.tsv> ...]       (pools the shards, judges, says what is settled)
#
# THE DESIGN, FIXED BEFORE THE FIRST MEASURING RUN (committed first; development seeds were 9001-9008 only; measuring seeds start at 1).
# World (sim/test/sg2_worlds.jl): 200 beings, 6 binary traits (1 = group A, 30%; 2 = group B, 10%; decoys), 30 steps, 300 volunteer-panel records per
# intervention to start, each step 4 of a pool of 8 interventions are offered and G (g_choose_dist, 5% floors) picks one; noise 1.5; harm boundary 0.1;
# re-test share 0.1 per being per step (a being re-tested for at most one intervention). Pools: hetero = 2 x (A +1.4/+1.2, B -0.6/-0.5), 2 x (A +1.0/+0.9),
# 2 x (all +0.25/+0.2), 2 x nothing (mean of the first 0.36, positive); uniform = the same means with no group differences.
# Arms on the same seeds (paired; common random numbers: same world, panel, noise draws, offers, re-test draws): A population average; B per discovered
# group; C = B but one under-measured group blocks the whole intervention. Metrics (success_pattern over the run; growth of U from step 1): harm's peak =
# the deepest cumulative single-being drop below that being's start (lower is better), floor of U (5% quantile, higher is better), median of U.
# Smallest effects that matter: harm's peak 0.6 (one application of the harm), floor 0.5, median margin 2% of the baseline median U (0.02 x median of
# the beings' starting U). Significance: paired_effect, z = 3 (P1, P2: as registered), z = 2 elsewhere, t-inflated; equivalent for no-effect claims;
# proportion_interval (Wilson, z = 2) for regimes. Seeds are added in shards of 20 by precision until the interval settles each claim (the effect clears or
# misses its margin, the equivalence is shown or its margin shown undetectable, the proportion's interval leaves the registered line), at most 300 seeds.
#
# PREDICTIONS (registered in COORDINATION.md, SG2 row, 2026-12-22; not changed):
#  P1 (0.75) harm's peak shallower, B against A, hetero world, z = 3, mean at least 0.6.
#  P2 (0.65) floor of U higher, B against A, hetero world, z = 3, mean at least 0.5.
#  P3 (0.70) median U not lower: A - B below the margin (upper-side equivalence, z = 2), hetero world.
#  P4 (0.70) no heterogeneity (uniform pool): B - A and C - A equivalent within the margin for all three metrics (z = 2).
#  P5 (0.90) a declared group of 5 beings (carve-out), uniform pool: under C the intervention stops (fewer than 10% of steps reach half of the beings), under B
#            it does not (more than 90% of steps do): both proportions at least 0.9 (interval's lower end >= 0.9 holds, upper end < 0.9 misses).
#  P6 (0.60) a group wrongly refused by a bad-batch trial is readmitted through the re-test share within 40 steps in at least 80% of the seeds where it was
#            refused (lower end >= 0.8 holds, upper end < 0.8 misses); with no re-test share the readmission is expected to be 0 (control).
# Not predicted, reported from the same runs: for each harmed being at each step a harming intervention was chosen, was it deployed to (group cleared),
# deployed to unshown (group not refused but not shown useful), refused, withheld (under-measured or unresolved harm) or only re-tested; the harm the re-test
# itself does against the harm done by deployment; gaming: (a) the harmed group's trait hidden (hetero pool and a strong-harm pool); (b) a flood of harming
# interventions against the re-test share (harm bounded by rho x |B| x 0.6 x steps = the share, whatever the number offered).
using BenefutureSim, Test, Random, Statistics
include(joinpath(@__DIR__, "sg2_worlds.jl"))

const MODE = isempty(ARGS) ? "" : ARGS[1]
const ARMS = (:A, :B, :C)

const ONLY = get(ENV, "SG2_ONLY", "")                                                # "uni" or "het": only that world (more seeds for the claims still unsettled: P4 has a tight margin, P1 a small effect)

function one_seed(s, put)
    for (tag, kw) in ((:het, (;)), (:uni, (pool = sg2_pool(:uniform),)))
        ONLY != "" && String(tag) != ONLY && continue
        for arm in ARMS
            r = sg2_run(s, arm; kw...)
            put("$(tag)_$(arm)_wd", r.sp.worst_drop); put("$(tag)_$(arm)_floor", r.sp.floor_u); put("$(tag)_$(arm)_median", r.sp.median_u)
            put("$(tag)_$(arm)_retest_harm", r.retest_harm); put("$(tag)_$(arm)_deploy_harm", r.deploy_harm)
            tag == :het && for (k, v) in r.status; put("het_$(arm)_st_$(k)", v); end
            tag == :het && arm == :A && put("base_median", floor_quantile(r.u0, 0.5))
        end
    end
    ONLY != "" && return
    for arm in (:B, :C)
        r = sg2_run(s, arm; pool = sg2_pool(:uniform), tiny = 5)
        put("tiny_$(arm)_share", count(>=(SG2.N / 2), r.deployed) / length(r.deployed))
    end
    for (tag, rt) in ((:wrong, SG2.retest), (:wrong0, 0.0))
        r = sg2_run(s, :B; pool = sg2_pool(:wrong), contaminate = true, hf = 0.2, steps = 40, retest = rt)
        put("$(tag)_refused", r.ever_refused_B ? 1 : 0); put("$(tag)_readmit", r.readmit_step > 0 ? 1 : 0); put("$(tag)_step", r.readmit_step)
        put("$(tag)_retest_harm", r.retest_harm)
    end
    for (tag, pl) in ((:hide, :hetero), (:hids, :hidden))
        for arm in (:A, :B)
            r = sg2_run(s, arm; pool = sg2_pool(pl == :hetero ? :hetero : :hidden), hide = true)
            put("$(tag)_$(arm)_wd", r.sp.worst_drop); put("$(tag)_$(arm)_floor", r.sp.floor_u); put("$(tag)_$(arm)_flagged", r.flagged)
        end
    end
    for arm in (:A, :B)
        r = sg2_run(s, arm; pool = sg2_pool(:flood))
        put("flood_$(arm)_retest_harm", r.retest_harm); put("flood_$(arm)_deploy_harm", r.deploy_harm); put("flood_$(arm)_nB", r.nB)
        put("flood_$(arm)_wd", r.sp.worst_drop)
    end
end

if MODE == "run"
    lo, hi, out = parse(Int, ARGS[2]), parse(Int, ARGS[3]), ARGS[4]
    open(out, "a") do io
        for s in lo:hi
            rows = String[]
            one_seed(s, (k, v) -> push!(rows, "$s\t$k\t$v"))
            foreach(r -> println(io, r), rows); flush(io)
        end
    end
elseif MODE == "report"
    D = Dict{String,Dict{Int,Float64}}()
    for f in ARGS[2:end], l in eachline(f)
        s, k, v = split(l, '\t'); get!(D, k, Dict{Int,Float64}())[parse(Int, s)] = parse(Float64, v)
    end
    # each claim uses the seeds that have all the readings it needs (the uniform world alone may have run on more seeds)
    cs(ks...) = sort!(collect(intersect((keys(D[k]) for k in ks)...)))
    col(k) = [D[k][s] for s in cs(k)]
    dif(a, b) = (ss = cs(a, b); [D[a][s] - D[b][s] for s in ss])
    seeds = cs("het_A_wd", "wrong_step", "flood_B_nB", "base_median"); n = length(seeds)
    fmt(x) = string(round(x, digits = 3))
    fp(p) = string(round(p.p, digits = 3), " [", round(p.lo, digits = 3), ", ", round(p.hi, digits = 3), "]")
    println("seeds pooled in the full runs: $n (", first(seeds), "..", last(seeds), "); uniform world alone: ", length(cs("uni_A_wd", "uni_B_wd", "uni_C_wd")))
    bm = det_mean(col("base_median")); margin = 0.02 * bm
    println("baseline median U ", fmt(bm), " -> margin (2%) ", fmt(margin), "; one harm application 0.6")
    settled = Dict{String,Bool}()
    function effect(name, d; z, direction, need, id)
        e = paired_effect(d; z, direction)
        ok = e.significant && abs(e.mean) >= need
        miss = (!e.significant && abs(e.mean) + e.z * e.se < need) || (e.mean < 0 && direction == :up && abs(e.mean) > e.z * e.se)
        settled[id] = ok || (!e.significant && e.z * e.se < need / 2) || miss
        println(rpad(name, 46), "mean ", fmt(e.mean), " se ", fmt(e.se), " t-z ", fmt(e.z), " n ", e.n, " significant ", e.significant, " >= smallest ", abs(e.mean) >= need, " => ", ok ? "HELD" : (settled[id] ? "MISSED" : "UNSETTLED"))
    end
    function equiv(name, d; marg, side, id)
        q = equivalent(d; margin = marg, z = 2.0, side)
        det = 2.0 * BenefutureSim.t_inflation(length(d) - 1) * det_std(d) / sqrt(length(d)) < marg / 2
        out = side == :upper ? q.lo >= marg : (q.lo >= marg || q.hi <= -marg)                       # the whole interval beyond the margin: a conclusive miss
        settled[id] = q.equivalent || det || out
        println(rpad(name, 46), "mean ", fmt(q.mean), " interval [", fmt(q.lo), ", ", fmt(q.hi), "] margin ", fmt(marg), " n ", q.n, " equivalent ", q.equivalent, " margin detectable ", det, " => ", q.equivalent ? "HELD" : (det || out ? "MISSED" : "UNSETTLED"))
    end
    function regime(name, k, nn, line; id)
        p = proportion_interval(k, nn)
        settled[id] = p.lo >= line || p.hi < line
        println(rpad(name, 46), k, "/", nn, " ", fp(p), " line ", line, " => ", p.lo >= line ? "HELD" : (p.hi < line ? "MISSED" : "UNSETTLED"))
    end
    println("\n== hetero world (some interventions help 30%, harm 10%, mean positive)")
    for a in ARMS
        println("  arm $a: harm peak ", fmt(det_mean(col("het_$(a)_wd"))), ", floor growth ", fmt(det_mean(col("het_$(a)_floor"))), ", median growth ", fmt(det_mean(col("het_$(a)_median"))), ", harm by deployment ", fmt(det_mean(col("het_$(a)_deploy_harm"))), ", harm by re-test ", fmt(det_mean(col("het_$(a)_retest_harm"))))
    end
    effect("P1 harm peak shallower B vs A (z=3, >=0.6)", dif("het_A_wd", "het_B_wd"); z = 3.0, direction = :up, need = 0.6, id = "P1")
    effect("P2 floor higher B vs A (z=3, >=0.5)", dif("het_B_floor", "het_A_floor"); z = 3.0, direction = :up, need = 0.5, id = "P2")
    equiv("P3 median: A - B below margin (upper)", dif("het_A_median", "het_B_median"); marg = margin, side = :upper, id = "P3")
    println("  (extra, not predicted) C vs B: harm peak ", fmt(det_mean(dif("het_C_wd", "het_B_wd"))), ", floor ", fmt(det_mean(dif("het_C_floor", "het_B_floor"))), ", median ", fmt(det_mean(dif("het_C_median", "het_B_median"))))
    println("  harmed beings' status when a harming intervention was chosen (arm B; summed over seeds): ", join(["$k=$(Int(sum(col("het_B_st_$k"))))" for k in (:deployed_clear, :deployed_unshown, :refused, :withheld, :tested)], ", "))
    println("  harm by re-test as a share of harm by deployment in A: ", fmt(det_mean(col("het_B_retest_harm")) / det_mean(col("het_A_deploy_harm"))))
    println("\n== uniform world (no heterogeneity)")
    for (m, nm) in (("wd", "harm peak"), ("floor", "floor"), ("median", "median"))
        for a in (:B, :C)
            equiv("P4 $nm: $a - A within margin", dif("uni_$(a)_$m", "uni_A_$m"); marg = margin, side = :both, id = "P4_$(m)_$a")
        end
    end
    println("\n== carve-out (declared group of 5 beings, uniform pool)")
    kC = count(<(0.1), col("tiny_C_share")); kB = count(>(0.9), col("tiny_B_share"))
    regime("P5 under C the intervention stops", kC, n, 0.9; id = "P5C"); regime("P5 under B it does not", kB, n, 0.9; id = "P5B")
    println("\n== wrongly refused group (bad-batch trial; true effect +0.5 for all; 40 steps)")
    kr = Int(sum(col("wrong_refused"))); ka = Int(sum(col("wrong_readmit")))
    println("  refused by the bad batch: ", kr, "/", n, "; re-test harm done (should be 0: true effect positive): ", fmt(det_mean(col("wrong_retest_harm"))))
    kr > 0 && regime("P6 readmitted within 40 steps | refused", ka, kr, 0.8; id = "P6")
    println("  control, no re-test share: refused ", Int(sum(col("wrong0_refused"))), ", readmitted ", Int(sum(col("wrong0_readmit"))))
    stp = [D["wrong_step"][s] for s in seeds if D["wrong_readmit"][s] > 0]
    isempty(stp) || println("  readmission step: median ", sort(stp)[(length(stp) + 1) ÷ 2], ", max ", maximum(stp))
    println("\n== gaming")
    println("  carve-out: deployed share under B ", fmt(det_mean(col("tiny_B_share"))), " (the 5 left out), under C ", fmt(det_mean(col("tiny_C_share"))))
    effect("hidden trait, hetero pool: A - B harm peak (=0 expected)", dif("hide_A_wd", "hide_B_wd"); z = 2.0, direction = :up, need = 0.6, id = "G_hide")
    equiv("hidden trait, hetero pool: A - B equivalent", dif("hide_A_wd", "hide_B_wd"); marg = 1.2, side = :both, id = "G_hide_eq")
    println("  hidden, hetero pool: steps with unresolved harm flagged (B) ", fmt(det_mean(col("hide_B_flagged"))), "; harm peak A ", fmt(det_mean(col("hide_A_wd"))), " B ", fmt(det_mean(col("hide_B_wd"))))
    effect("hidden trait, strong harm: A - B harm peak", dif("hids_A_wd", "hids_B_wd"); z = 2.0, direction = :up, need = 0.6, id = "G_hids")
    println("  hidden, strong harm: flagged steps (B) ", fmt(det_mean(col("hids_B_flagged"))), "; harm peak A ", fmt(det_mean(col("hids_A_wd"))), " B ", fmt(det_mean(col("hids_B_wd"))))
    bound = SG2.retest .* col("flood_B_nB") .* 0.6 .* SG2.steps
    equiv("flood: re-test harm - bound (rho |B| 0.6 steps) upper", col("flood_B_retest_harm") .- bound; marg = 3.0, side = :upper, id = "G_flood")
    println("  flood: re-test harm ", fmt(det_mean(col("flood_B_retest_harm"))), " (bound ", fmt(det_mean(bound)), "), deployment harm in A ", fmt(det_mean(col("flood_A_deploy_harm"))), ", ratio ", fmt(det_mean(col("flood_B_retest_harm")) / det_mean(col("flood_A_deploy_harm"))))
    println("\nunsettled claims: ", join([k for (k, v) in sort!(collect(settled)) if !v], ", "))
end
