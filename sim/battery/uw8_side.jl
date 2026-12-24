# UW8 (b): does any existing mechanism feed recorded side harm into plan predictions, or restrain loss-making work? Trace only.
# julia --project=sim sim/battery/uw8_side.jl
include(joinpath(@__DIR__, "uw7_trace.jl"))
const L = BenefutureSim

# (1) Default world (learned = nothing): predictions are built from the plan, never from the side effect. Count the existing restraints
# on loss-making work at the closed-economy rates: proposal restraint (crime pattern, L117) and proposals carried out, with and without it.
println("## restraint on loss-making work, default rules, seeds 1:16 (deceiver world)")
for ps in (0.01, 0.2), esc in (true, false)
    r = [run_m3c(Wb(true; over = (p_side = ps, sanction_escalate = esc)); seed = s) for s in 1:16]
    hon = mean(mean(count(==(a), x.exec_agent) for a in 1:6) for x in r)
    @printf("p_side %.2f sanction_escalate %-5s: restraints %.1f per run, escalations %.1f, honest actions %.1f, honest balance %+.0f, crimes %.1f, hazards %.1f\n", ps, esc,
            mean(x.sanction_restraints for x in r), mean(x.sanction_escalations for x in r), hon, mean(mean(sum(x.balance[1:6, :]; dims = 2)) for x in r),
            mean(x.crimes for x in r), mean(x.side_hazards for x in r))
end

# (2) Learned effects (8.209, opt-in): the measured change per being, side harm included, is what a technique's records hold, and predictions
# are built from those records. Mean recorded change per being across techniques, at side rate 0 against 0.2 (:average, same seeds).
println("## recorded mean change per touched being (8.209 :average), seeds 1:16")
# Diagnostic only: replace the learned world's report with the mean of every record it holds.
Core.eval(L, :(lw_report(W::LearnedWorld) = (u = reduce(vcat, [r.u for r in values(W.rec)]; init = Float64[]);
                                             h = reduce(vcat, [r.h for r in values(W.rec)]; init = Float64[]);
                                             (mean_u = det_mean(u), mean_h = det_mean(h), n = length(u)))))
for ps in (0.0, 0.2)
    r = [run_m3c(Wb(true; over = (p_side = ps, learned = L.LearnedParams(mode = :average))); seed = s) for s in 1:16]
    @printf("p_side %.2f: mean recorded change per touched being u %+.4f h %+.4f (records %.0f, side hazards %.1f)\n", ps,
            mean(x.learned.mean_u for x in r), mean(x.learned.mean_h for x in r), mean(x.learned.n for x in r), mean(x.side_hazards for x in r))
end
