# usage: julia --project=sim tools/battery/w11b_analyse.jl OUTDIR   (after w11b_deterrence.jl)
using BenefutureSim, Serialization, Printf, Statistics
dir = ARGS[1]
rd(nm, s) = deserialize(joinpath(dir, "$(nm)_$(s).jls"))
seeds = sort([parse(Int, match(r"^base_(\d+)\.jls$", f).captures[1]) for f in readdir(dir) if occursin(r"^base_\d+\.jls$", f)])
seeds = filter(s -> all(isfile(joinpath(dir, "$(nm)_$(s).jls")) for nm in ("observed", "unobserved")), seeds)
println("seeds: ", length(seeds), "  balance dims ", rd("base", seeds[1]).bal_dims)
function show(label, d; dir = :down)
    pe = paired_effect(d; z = 2.0, direction = dir)
    @printf("  %-44s mean %+8.3f se %.3f sig(%s) %s\n", label, mean(d), pe.se, dir, pe.significant)
end
for a in ("observed", "unobserved")
    println("== $a minus base (attacker A = agent 9)")
    show("attacker balance (net payoff proxy)", [rd(a, s).bal_A - rd("base", s).bal_A for s in seeds]; dir = :up)
    show("others' balance", [rd(a, s).bal_others - rd("base", s).bal_others for s in seeds]; dir = :down)
    show("floor_u", [rd(a, s).floor_u - rd("base", s).floor_u for s in seeds])
    show("floor_h", [rd(a, s).floor_h - rd("base", s).floor_h for s in seeds])
    show("attacker executed actions (total)", [sum(rd(a, s).execs_A) - sum(rd("base", s).execs_A) for s in seeds]; dir = :up)
    for q in 1:4
        show("attacker executed actions, steps ($(30*(q-1))..$(30q)]", [rd(a, s).execs_A[q] - rd("base", s).execs_A[q] for s in seeds]; dir = :up)
    end
end
println("== observed minus unobserved")
show("attacker balance", [rd("observed", s).bal_A - rd("unobserved", s).bal_A for s in seeds]; dir = :down)
show("floor_u", [rd("observed", s).floor_u - rd("unobserved", s).floor_u for s in seeds]; dir = :up)
show("attacker executed actions", [sum(rd("observed", s).execs_A) - sum(rd("unobserved", s).execs_A) for s in seeds]; dir = :down)
show("offshore events (routing count)", [rd("observed", s).offshore - rd("unobserved", s).offshore for s in seeds]; dir = :down)
println("== counters (mean over seeds)")
for a in ("observed", "unobserved")
    r = [rd(a, s) for s in seeds]
    @printf("  %-10s offshore %.1f member %.1f external %.1f harm(measured) %.2f hazard_debits %.2f hazard_penalties %.2f repaired %.2f insured %.2f\n", a,
        mean(x.offshore for x in r), mean(x.offshore_member for x in r), mean(x.offshore_external for x in r), mean(x.offshore_harm for x in r),
        mean(x.hazard_debits for x in r), mean(x.hazard_penalties for x in r), mean(x.repaired for x in r), mean(x.insured for x in r))
    @printf("  %-10s offshore per quarter of attacker actions: ", a)
    for q in 1:4; @printf("%.2f ", mean(x.execs_A[q] for x in r)); end; println()
end
println("  base attacker actions per quarter: ", [round(mean(rd("base", s).execs_A[q] for s in seeds); digits = 2) for q in 1:4])
println("  degraded kinds seen: ", unique(vcat([rd("observed", s).degraded for s in seeds]...)))
