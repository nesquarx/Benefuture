# UW7 (8.224), priority 3: liar blockade, art non-art equivalence, all-domains stall. Diagnosis only.
# julia --project=sim sim/battery/uw7_other.jl
using BenefutureSim, Statistics, Printf, Test
include(joinpath(@__DIR__, "..", "test", "legacy.jl")); include(joinpath(@__DIR__, "..", "test", "test_helpers.jl"))
with_diag(f, d) = Base.ScopedValues.with(f, BenefutureSim.POP_DIAG => d)
const STREAMS = ["old stream" => [:streams], "fixed stream" => Symbol[]]

println("## liar blockade (normal credence)")
six(seed, liar; rule, steps = 300) = run_m3c(M3cParams(ToyParams(n = 80, steps = steps, plans = 10), [DomainAgent([0.3, 0, 0, 0], [1.0, 0, 0, 0], 0.0) for _ in 1:6],
    [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, deceit = liar ? [0, 0, 0, 0, 0, 1.0] : Float64[],
    accuracy_rule = :window, credence_rule = :normal, draw_rule = rule, LEGACY...); seed)
for rule in (:per_head, :by_output), (sn, d) in STREAMS, (bn, s) in ("1:6" => 1:6, "7:54" => 7:54)
    with_diag(d) do
        peers(t) = count(<(6), t.chosen_agent)
        l = [peers(six(x, true; rule)) for x in s]; h = [peers(six(x, false; rule)) for x in s]
        @printf("%-10s %-12s %-5s liar blocked (peers == 0) %d/%d, liar peers<50 %d; honest blocked %d; median peers liar %.0f honest %.0f\n", rule, sn, bn, count(==(0), l), length(s), count(<(50), l), count(==(0), h), median(l), median(h))
    end
end

println("## art: non-art balances, deconvolved less naive")
ag = vcat([DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.0) for _ in 1:2], [DomainAgent([0, 0.6, 0.6, 0], [0, 0.5, 0.5, 0], 0.0) for _ in 1:2],
          [DomainAgent([0, 0, 0, 0.55], [0, 0, 0, 1.0], 0.0) for _ in 1:4])
art(seed, dec; rule) = run_m3c(M3cParams(ToyParams(n = 40, steps = 100, plans = 8), ag, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true,
    causal_distribution = true, init_steps = 5, art_domains = [4], art_audience = 80, art_confound = 0.62, art_deconvolve = dec, art_surplus_weight = 1.0,
    art_hype_agents = [7, 8], draw_rule = rule); seed)
for rule in (:per_head, :by_output), (sn, d) in STREAMS, (bn, s) in ("1:24" => 1:24, "25:88" => 25:88)
    with_diag(d) do
        diff = [sum(art(x, true; rule).balance[:, 1:3]) - sum(art(x, false; rule).balance[:, 1:3]) for x in s]
        q = equivalent(diff; margin = 2.0, z = 2.0)
        level = mean(sum(art(x, false; rule).balance[:, 1:3]) for x in s)
        @printf("%-10s %-12s %-6s diff %+.2f [%.2f, %.2f] equivalent %s; differing seeds %d; non-art level %.0f\n", rule, sn, bn, q.mean, q.lo, q.hi, q.equivalent, count(!=(0), diff), level)
    end
end

println("## all-domains gate stall (old resource rules as in 8.223's attribution, and current)")
OLDR = (extraction = :fixed, draw_rule = :per_head, birth_admit = :care_units)
for (sn, d) in STREAMS
    with_diag(d) do
        for (bn, s) in ("1:12" => 1:12, "13:36" => 13:36)
            st = 0; t = @elapsed for x in s
                r = composed_gate_world(x; layers = true, converge_gate = :all).econ_trace
                st += length(r.supply) == 0 && !r.converged
            end
            p = proportion_interval(st, length(s); z = 2.0)
            @printf("%-12s %-6s stalls %d/%d, interval [%.2f, %.2f] (%.0f s)\n", sn, bn, st, length(s), p.lo, p.hi, t); flush(stdout)
        end
    end
end
