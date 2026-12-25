# Test oracle for P99 and `sim/battery/supply.jl`: the exact long-run value of holding a store `G` and spare capacity `E` of one
# resource at one place, under the plain policy (the store spread over the months a loss still runs; spare capacity from its
# second month, and while refilling). Ported from the scratch model that settled the rule; the harm is the library's `month_harm`.

using BenefutureSim: det_exp, det_log, month_harm, ra_surplus

"midpoints of equal slices of (0, 1) with a finer tail, and their weights"
function p99_nodes(n = 300)
    q = [(i - 0.5) / n for i in 1:n if (i - 0.5) / n < 0.9995]
    append!(q, [1 - 5e-4 * det_exp(-12 * j / 79) for j in 0:79])
    edges = [0.0; [(q[i] + q[i+1]) / 2 for i in 1:length(q)-1]; 1.0]
    q, diff(edges)
end

p99_loss(q, scale) = min(0.05 - scale * det_log(1 - q), 0.95)

"`month_harm` on a fine table, for speed"
function p99_table(basics, v; n = 4000)
    t = [month_harm(i / n; basics, value_use = v) for i in 0:n]
    c -> (k = clamp(c, 0.0, 1.0) * n; i = min(floor(Int, k), n - 1); t[i+1] + (k - i) * (t[i+2] - t[i+1]))
end

"value a month (never above zero) of holding `G` and `E`, for yearly losses at rate `rate` of size scale `scale`"
function p99_exact(G, E, felt; basics, v, u, k, rate, scale, nodes, refill = 0.5)
    q, W = nodes
    x = [p99_loss(qi, scale) for qi in q]
    function year(S, x, event)
        V = 0.0
        for m in 12:-1:1
            on = event ? m < 12 : G - S > 1e-9
            f = (1 - x) * (1 + (on ? E : 0.0))
            S *= 1 - u
            g = min(max(1 - f, 0.0), S / m)
            S -= g
            c = f + g
            over = max(c - 1, 0.0)
            c = min(c, 1.0)
            fill = min(max(G - S, 0.0), over + (event ? 0.0 : refill * (1 - basics)))
            S += fill
            V -= felt(c - max(fill - over, 0.0)) + v * k * E
        end
        S, V
    end
    calm = year(G, 0.0, false)[2]
    after = [year(G, xi, true) for xi in x]
    struck = sum(W .* last.(after))
    recovering = sum(W .* [year(S, 0.0, false)[2] for (S, _) in after])
    left = sum(W .* [min(S, G) for (S, _) in after])
    again = sum(W .* [year(left, xi, true)[2] for xi in x])
    (rate * (1 - rate) * (struck + recovering) + rate^2 * again + (1 - rate)^2 * calm) / 12
end

"""
The share of the best attainable gain over holding nothing that the rule's pair reaches, for one case:
`(share, gain_best, rule_pair, best_pair)`; `share` is 1 where there is nothing to gain.
"""
function p99_case(; basics, rate, scale, k, v = 0.36, u = 0.018,
                  Gs = [0, 0.25, 0.5, 0.75, 1, 1.5, 2, 2.5, 3, 3.5, 4, 5, 6, 8], Es = [0, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.6, 0.8, 1.0])
    nodes, felt = p99_nodes(), p99_table(basics, v)
    value(G, E) = p99_exact(G, E, felt; basics, v, u, k, rate, scale, nodes)
    x = [p99_loss((i - 0.5) / 400, scale) for i in 1:400]
    s = ra_surplus(x, fill(12.0, 400); record_months = 400 * 12 / rate, basics, value_use = v, upkeep = u, idle_cost = k, horizon = 1e9)
    none = value(0.0, 0.0)
    best, pair = none, (0.0, 0.0)
    for G in Gs, E in Es
        n = value(G, E)
        n > best && ((best, pair) = (n, (Float64(G), Float64(E))))
    end
    rule = value(s.store, s.capacity)
    best = max(best, rule)
    (share = best - none > 1e-6 ? (rule - none) / (best - none) : 1.0, gain = best - none, rule = (s.store, s.capacity), best = pair)
end
