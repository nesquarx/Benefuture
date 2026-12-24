# UW7: readings from uw7_trace.jl's saved arms. julia --project=sim sim/battery/uw7_report.jl <dir>
using BenefutureSim, Statistics, Printf, Serialization
load(w) = (f = joinpath(ARGS[1], "uw7_$w.jls"); isfile(f) ? deserialize(f) : Dict{String,Any}())
const SETS = ["1:16" => 1:16, "17:80" => 17:80]
const ORDER = ["old/both", "old/dead", "old/streams", "old/fixed", "new/both", "new/default"]
pe(d, z) = (r = paired_effect(Float64.(d); z); @sprintf("%+.1f±%.1f %s", r.mean, r.se, r.significant ? "sig" : "ns"))
println("## deceivers"); D = load("deceivers")
for a in ORDER, (sn, s) in SETS
    haskey(D, a) || continue
    bf, sq = D[a].bf[s], D[a].sq[s]
    hb = [mean(x.bal[1:6]) for x in bf]; db = [mean(x.bal[7:8]) for x in bf]; hs = [mean(x.bal[1:6]) for x in sq]; ds = [mean(x.bal[7:8]) for x in sq]
    @printf("%-12s %-6s med hon_bf %.0f dec_bf %.0f hon_sq %.0f dec_sq %.0f | mean %.0f %.0f %.0f %.0f\n", a, sn, median(hb), median(db), median(hs), median(ds), mean(hb), mean(db), mean(hs), mean(ds))
    for z in (2, 3)
        println("    z=$z hon_bf-hon_sq-100: ", pe(hb .- hs .- 100, z), " | hon-dec-100 (bf): ", pe(hb .- db .- 100, z), " | floorU ", pe([x.fu - y.fu for (x, y) in zip(bf, sq)], z), " | floorH ", pe([x.fh - y.fh for (x, y) in zip(bf, sq)], z))
    end
    for (n, rs) in ("bf" => bf, "sq" => sq)
        side = [x.side for x in rs]
        @printf("    %s hazards mean %.1f min %d max %d zero-seeds %d; accidents %.1f crimes %.1f hp %.0f hd %.0f; chosen hon %.1f dec %.1f; pos/neg hon %.0f/%.0f dec %.0f/%.0f\n", n, mean(side), minimum(side), maximum(side), count(==(0), side),
                mean(x.accidents for x in rs), mean(x.crimes for x in rs), mean(x.hp for x in rs), mean(x.hd for x in rs), mean(mean(x.chosen[1:6]) for x in rs), mean(mean(x.chosen[7:8]) for x in rs),
                mean(mean(x.pos[1:6]) for x in rs), mean(mean(x.neg[1:6]) for x in rs), mean(mean(x.pos[7:8]) for x in rs), mean(mean(x.neg[7:8]) for x in rs))
    end
end
println("## onoff"); O = load("onoff")
for a in ORDER, (sn, s) in SETS
    haskey(O, a) || continue
    x0, x1 = O[a].a0[s], O[a].a1[s]; st0 = [x.st for x in x0]; st1 = [x.st for x in x1]
    @printf("%-12s %-6s mean st0 %.3f st1 %.3f; st1-st0 z2 %s z3 %s; st0-st1 z2 %s z3 %s; hazards %.1f/%.1f\n", a, sn, mean(st0), mean(st1), pe(st1 .- st0, 2), pe(st1 .- st0, 3), pe(st0 .- st1, 2), pe(st0 .- st1, 3), mean(x.side for x in x0), mean(x.side for x in x1))
end
println("## admin"); A = load("admin")
for a in ORDER, (sn, s) in SETS
    haskey(A, a) || continue
    e, b0, b3 = A[a].e[s], A[a].b0[s], A[a].b3[s]
    @printf("%-12s %-6s jb e %.2f b0 %.2f b3 %.2f; e>0 %d/%d; e-b3 z2 %s z3 %s; e-b0 z3 %s; floorU e-b3 z3 %s; hazards %.1f %.1f %.1f\n", a, sn, mean(x.jb for x in e), mean(x.jb for x in b0), mean(x.jb for x in b3), count(x.jb > 0 for x in e), length(s),
            pe([x.jb - y.jb for (x, y) in zip(e, b3)], 2), pe([x.jb - y.jb for (x, y) in zip(e, b3)], 3), pe([x.jb - y.jb for (x, y) in zip(e, b0)], 3), pe([x.fu - y.fu for (x, y) in zip(e, b3)], 3), mean(x.side for x in e), mean(x.side for x in b0), mean(x.side for x in b3))
end
