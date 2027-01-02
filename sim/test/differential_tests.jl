# Differential, property-based tests between the Lean exports and the Julia input guards (Cedar
# style: generated inputs, an independent oracle). For each rule: inputs are drawn from a mix of
# valid values and hostile ones (NaN, ±Inf, negatives, out-of-range); the wrapper's guard must
# accept exactly the inputs in the rule's documented domain (written here independently of the
# guard), and on every accepted input the Lean export must agree with a test-only oracle within
# tolerance. Test oracles are deliberately independent transcriptions of the Lean docstrings; the
# simulation itself never computes rules in Julia.

using BenefutureSim, Test, Random, Statistics
include("test_helpers.jl")   # all_perms (also used by shapley_sampling_tests.jl), so this file runs alone

const HOSTILE = (NaN, Inf, -Inf, -1.0, -1e-9, 0.0, 1e-300, 1.0, 1.5, 1e12)
hostile(r) = rand(r) < 0.3 ? rand(r, HOSTILE) : (rand(r) < 0.5 ? rand(r) : 10 * randn(r))

# Outcome of calling the wrapper: `:rejected` on ArgumentError, else its value.
function attempt(f)
    try
        f()
    catch e
        e isa ArgumentError || rethrow()
        :rejected
    end
end

# The guard accepts exactly the domain, and accepted outputs match the oracle.
function differential(name, gen, domain, wrapper, oracle; trials = 400, seed = 1, atol = 1e-9, rtol = 1e-9)
    r = det_rng(seed, name)
    mismatched_guard, mismatched_value = 0, 0
    for _ in 1:trials
        x = gen(r)
        out = attempt(() -> wrapper(x...))
        if domain(x...)
            out === :rejected && (mismatched_guard += 1; continue)
            isapprox(out, oracle(x...); atol, rtol) || (mismatched_value += 1)
        else
            out === :rejected || (mismatched_guard += 1)
        end
    end
    (guard = mismatched_guard, value = mismatched_value)
end

fin(xs...) = all(isfinite, xs)

function supply_month_oracle(c, b, v)
    c >= 1 && return 0.0
    m = 1 - min(1.0, c / b)
    d = 11m^2 + 0.5m
    hurt = 0.8 * (1 + 0.15 * det_pow(d, 1.5)) * det_pow(d, 1.5)
    o0 = 1 - b
    o0 <= 0 ? hurt : hurt + v * o0 * det_log(o0 / max(min(max(c - b, 0.0), o0), 0.02 * o0))
end

"every pair of a small grid, priced directly; the first of the cheapest, store outer and capacity inner"
function supply_surplus_oracle(x, w, T, b, v, u, k, h)
    best, none = (0.0, 0.0, Inf), 0.0
    for S in 0.0:0.5:3.0, e in 0.0:0.25:1.0
        left = used = 0.0
        for (xi, wi) in zip(x, w)
            f1, later = 1 - xi, max(wi - 1, 0.0)
            f2 = min(f1 * (1 + e), 1.0)
            need = xi + later * (1 - f2)
            need <= 0 && continue
            cover = min(S / need, 1.0)
            used += cover * need
            left += supply_month_oracle(f1 + cover * xi, b, v) + later * supply_month_oracle(f2 + cover * (1 - f2), b, v)
        end
        cost = (left + v * used) / T + v * (u * S + (h > 0 ? S / h : 0.0)) + v * k * e
        S == 0 && e == 0 && (none = cost)
        cost < best[3] && (best = (S, e, cost))
    end
    [best..., none]
end

@testset "Differential: Lean exports against independent oracles, through the guards" begin
    # 8.177: the bar as calibration plus resolution (oracle transcribes the docstring); 8.176: the per-domain converge gate.
    @test differential(:murphy_eligible, r -> (hostile(r), hostile(r), hostile(r), rand(r, 0:30), rand(r, 0:12), rand(r, Bool), hostile(r), hostile(r), hostile(r), hostile(r)),
                       (rel, res, unc, n, m, nov, th, nth, nf, rm) -> fin(rel, res, unc, th, nth, nf, rm) && rel >= 0 && res >= 0 && unc >= 0 && 0 <= nf <= 1 && 0 <= rm <= 1,
                       (rel, res, unc, n, m, nov, th, nth, nf, rm) -> murphy_eligible(rel, res, unc, n; novel = nov, threshold = th, novel_threshold = nth, min_records = m, novel_floor = nf, res_margin = rm),
                       (rel, res, unc, n, m, nov, th, nth, nf, rm) -> (n >= max(m, 1) && 1.0 - rel / 0.25 >= (nov ? max(nth, nf) : th) && res >= rm * unc) ? 1.0 : 0.0,
                       ) == (guard = 0, value = 0)
    # 8.179: the bar as calibration plus detectable resolution (0 fails, 1 clears by resolution, 2 clears as the base-rate forecast).
    @test differential(:murphy_gate, r -> (hostile(r), hostile(r), hostile(r), hostile(r), hostile(r), rand(r, 0:30), rand(r, 0:12), rand(r, Bool), hostile(r), hostile(r), hostile(r)),
                       (rel, res, nd, unc, mg, n, m, nov, th, nth, nf) -> fin(rel, res, nd, unc, mg, th, nth, nf) && rel >= 0 && 0 <= nf <= 1,
                       (rel, res, nd, unc, mg, n, m, nov, th, nth, nf) -> murphy_gate(rel, (resolution = res, needed = nd, uncertainty = unc, margin = mg), n; novel = nov, threshold = th, novel_threshold = nth, min_records = m, novel_floor = nf),
                       (rel, res, nd, unc, mg, n, m, nov, th, nth, nf) -> (n >= max(m, 1) && 1.0 - rel / 0.25 >= (nov ? max(nth, nf) : th)) ? ((res > 0 && res > nd) ? 1.0 : (unc <= mg ? 2.0 : 0.0)) : 0.0,
                       ) == (guard = 0, value = 0)
    let r = Xoshiro(177), bad = 0
        for _ in 1:300
            na = rand(r, 1:6); act = rand(r, Bool, na); cv = rand(r, Bool, na)
            op, eo, ea = domain_gate(act, cv)
            bad += (op == (act .& cv)) && eo == any(act .& cv) && ea == (any(act) && all(.!act .| cv)) ? 0 : 1
        end
        @test bad == 0
    end
    @test differential(:settlement, r -> (hostile(r), hostile(r)), fin, settlement, (m, u) -> m - u) == (guard = 0, value = 0)
    @test differential(:supply_delta, r -> (hostile(r), hostile(r), hostile(r)), fin, supply_delta,
                       (g, c, h) -> g - c - h) == (guard = 0, value = 0)
    @test differential(:competition_efficiency, r -> (hostile(r), hostile(r), hostile(r)),
                       (v, c, t) -> fin(v, c, t) && c + t > 0, competition_efficiency,
                       (v, c, t) -> v / (c + t)) == (guard = 0, value = 0)
    @test differential(:cc_share, r -> (hostile(r), hostile(r)),
                       (p, s) -> fin(p, s) && s != 0 && sign(p) * sign(s) >= 0, cc_share,
                       (p, s) -> clamp(p / s, 0.0, 1.0)) == (guard = 0, value = 0)
    @test differential(:cause_settlement, r -> (hostile(r), hostile(r), hostile(r)),
                       (cc, t, u) -> fin(cc, t, u) && 0 <= cc <= 1, cause_settlement,
                       (cc, t, u) -> cc * t - u) == (guard = 0, value = 0)
    @test differential(:ratchet_credence, r -> (hostile(r), hostile(r)),
                       (c, n) -> fin(c, n) && 0 <= c <= 1 && 0 <= n <= 1, ratchet_credence,
                       (c, n) -> 0.5 + (c - 0.5) * (1 - n)) == (guard = 0, value = 0)
    @test differential(:advap_reward, r -> (hostile(r), hostile(r), hostile(r), hostile(r)),
                       (g, h, s, f) -> fin(g, h, s, f) && s >= 0 && f >= 0,
                       (g, h, s, f) -> advap_reward(g, h; share = s, floor = f),
                       (g, h, s, f) -> max(0, g) + max(f, s * max(0, h))) == (guard = 0, value = 0)
    @test differential(:carry_fee, r -> (hostile(r), rand(r, Bool), hostile(r), hostile(r)),
                       (m, k, a, s) -> isfinite(m) && 0 <= a <= 1 && 0 <= s <= 1,
                       (m, k, a, s) -> carry_fee(m, k; accolade_rate = a, contract_share = s),
                       (m, k, a, s) -> m <= 0 ? 0.0 : (k ? s : a) * m) == (guard = 0, value = 0)
    # Capped delegation (L114): accept each further weight only while the total is under the cap.
    capped(cap, cur, ws) = foldl((c, w) -> c < cap ? c + w : c, ws; init = cur)
    @test differential(:accumulate_capped, r -> (hostile(r), hostile(r), [hostile(r) for _ in 1:rand(r, 0:5)]),
                       (c, u, ws) -> fin(c, u) && all(w -> isfinite(w) && w >= 0, ws), accumulate_capped,
                       capped) == (guard = 0, value = 0)
    # Fallback traversal (L95): netC · decay^degree, normalised; nothing when nothing contributed.
    function trav(c, d, δ)
        w = c .* δ .^ d
        sum(w) <= 0 ? zero(w) : w ./ sum(w)
    end
    @test differential(:traversal_shares,
                       r -> (k = rand(r, 1:4); ([hostile(r) for _ in 1:k], [abs(hostile(r)) for _ in 1:(k + (rand(r) < 0.1))], hostile(r))),
                       (c, d, δ) -> length(c) == length(d) && all(x -> isfinite(x) && x >= 0, c) &&
                                    all(x -> isfinite(x) && x >= 0, d) && isfinite(δ) && 0 < δ <= 1,
                       (c, d, δ) -> traversal_shares(c, d; decay = δ), trav) == (guard = 0, value = 0)
    # Shapley, exact: the weighted sum over coalitions, against the mean over all orderings.
    function shapley_by_orderings(v)
        n = round(Int, log2(length(v)))
        φ = zeros(n)
        orders = n == 0 ? [Int[]] : all_perms(n)
        for o in orders
            mask = 0
            for i in o
                φ[i] += v[(mask | (1 << (i - 1))) + 1] - v[mask + 1]
                mask |= 1 << (i - 1)
            end
        end
        φ ./ length(orders)
    end
    @test differential(:shapley, r -> (k = rand(r, 0:5); ([rand(r) < 0.05 ? hostile(r) : randn(r) for _ in 1:(2^k + (rand(r) < 0.1))],)),
                       v -> length(v) >= 1 && ispow2(length(v)) && all(isfinite, v), shapley,
                       shapley_by_orderings; trials = 200) == (guard = 0, value = 0)
    # Shapley, sampled: an independent mean of marginals along the given orderings.
    function sampled_oracle(P, V)
        n, m = size(P)
        φ = zeros(n)
        for k in 1:m, p in 1:n
            φ[P[p, k]] += V[p + 1, k] - V[p, k]
        end
        φ ./ m
    end
    gen_sampled(r) = begin
        n, m = rand(r, 1:6), rand(r, 0:4)
        P = reduce(hcat, [randperm(r, n) for _ in 1:m]; init = zeros(Int, n, 0))
        rand(r) < 0.1 && m > 0 && (P[rand(r, 1:n), rand(r, 1:m)] = rand(r, 0:(n + 1)))
        V = [rand(r) < 0.03 ? hostile(r) : randn(r) for _ in 1:(n + 1 + (rand(r) < 0.05)), _ in 1:m]
        (P, V)
    end
    @test differential(:shapley_sampled, gen_sampled,
                       (P, V) -> size(P, 2) >= 1 && size(V) == (size(P, 1) + 1, size(P, 2)) && all(isfinite, V) &&
                                 all(k -> sort(P[:, k]) == 1:size(P, 1), 1:size(P, 2)),
                       shapley_sampled, sampled_oracle) == (guard = 0, value = 0)
    @test differential(:accident_split, r -> (hostile(r), hostile(r)),
                       (h, c) -> fin(h, c) && h >= 0 && c >= 0,
                       (h, c) -> collect(accident_split(h, c)),
                       (h, c) -> [min(h, c), h - min(h, c)]) == (guard = 0, value = 0)
    @test differential(:sanction_escrow_credence,
                       r -> (rand(r) < 0.1 ? hostile(r) : rand(r), rand(r) < 0.1 ? hostile(r) : rand(r),
                             rand(r, -2:5), rand(r, -2:10), rand(r, -1:5), rand(r) < 0.1 ? hostile(r) : 2.5 * rand(r),
                             rand(r) < 0.1 ? hostile(r) : 0.6 * rand(r)),
                       (c, ns, d, ne, pm, g, fl) -> fin(c, ns, g, fl) && 0 <= c <= 1 && 0 <= ns <= 1 &&
                                                     d >= 0 && ne >= 0 && pm >= 0 && g >= 0 && 0 < fl <= 0.5,
                       (c, ns, d, ne, pm, g, fl) -> sanction_escrow_credence(c, ns, d, ne, pm; growth = g, floor = fl),
                       (c, ns, d, ne, pm, g, fl) -> begin
                           esc = d + ((pm == 0 || ne < pm) ? 0 : ne - pm + 1)
                           max(fl, (0.5 + (c - 0.5) * (1 - ns)) / (1 + g)^esc)
                       end) == (guard = 0, value = 0)
    @test differential(:rehabilitate_restraint,
                       r -> (rand(r) < 0.1 ? hostile(r) : 2.0 * rand(r), rand(r, -2:10), rand(r, -1:5),
                             rand(r) < 0.1 ? hostile(r) : 1.2 * rand(r), rand(r) < 0.1 ? hostile(r) : 1.2 * rand(r)),
                       (b, ce, pm, dec, ms) -> fin(b, dec, ms) && b >= 0 && ce >= 0 && pm >= 0 &&
                                               0 <= dec <= 1 && 0 <= ms <= b,
                       (b, ce, pm, dec, ms) -> rehabilitate_restraint(b, ce, pm; decay = dec, min_share = ms),
                       (b, ce, pm, dec, ms) -> begin
                           esc = (pm == 0 || ce < pm) ? 0 : ce - pm + 1
                           esc == 0 ? b : max(ms, b * dec^esc)
                       end) == (guard = 0, value = 0)
    @test differential(:restraint_audit_prob,
                       r -> (rand(r) < 0.1 ? hostile(r) : 2.0 * rand(r), rand(r) < 0.1 ? hostile(r) : 20.0 * rand(r),
                             rand(r) < 0.1 ? hostile(r) : 10.0 * rand(r) + 0.1, rand(r) < 0.1 ? hostile(r) : 3.0 * rand(r) + 0.05,
                             rand(r) < 0.1 ? hostile(r) : 1.2 * rand(r)),
                       (sv, du, ds, bar, fl) -> fin(sv, du, ds, bar, fl) && sv >= 0 && du >= 0 && ds > 0 && bar > 0 && 0 <= fl <= 1,
                       (sv, du, ds, bar, fl) -> restraint_audit_prob(sv, du, bar; duration_scale = ds, floor = fl),
                       (sv, du, ds, bar, fl) -> min(1.0, fl + (1 - fl) * (sv * (1 + du / ds) / bar))) == (guard = 0, value = 0)
    @test differential(:false_restraint_liability,
                       r -> (rand(r, Bool), rand(r) < 0.1 ? hostile(r) : 4.0 * rand(r), rand(r) < 0.1 ? hostile(r) : 4.0 * rand(r)),
                       (up, k, c) -> fin(k, c) && k >= 0 && c >= 0,
                       (up, k, c) -> false_restraint_liability(up, k, c),
                       (up, k, c) -> up ? 0.0 : k * c) == (guard = 0, value = 0)
    @test differential(:credence_restraint_liability,
                       r -> (rand(r) < 0.1 ? hostile(r) : rand(r), rand(r) < 0.1 ? hostile(r) : 4.0 * rand(r), rand(r) < 0.1 ? hostile(r) : 4.0 * rand(r)),
                       (q, k, c) -> fin(q, k, c) && 0 <= q <= 1 && k >= 0 && c >= 0,
                       (q, k, c) -> credence_restraint_liability(q, k, c),
                       (q, k, c) -> k * c * clamp(2q - 1, 0.0, 1.0)) == (guard = 0, value = 0)
    @test differential(:restraint_balance_flawed,
                       r -> (rand(r, 0:20), rand(r, 0:20), rand(r, 0:20), rand(r) < 0.1 ? hostile(r) : 3.0 * rand(r)),
                       (m, f, t, q) -> fin(q) && q >= 0,
                       (m, f, t, q) -> restraint_balance_flawed(m, f, t; ratio = q),
                       (m, f, t, q) -> m <= f + t && q * t <= f) == (guard = 0, value = 0)
    @test differential(:restraint_alarm_interval,
                       r -> (rand(r, 0:20), rand(r, 0:20), rand(r, 0:20), rand(r) < 0.1 ? hostile(r) : 3.0 * rand(r), rand(r) < 0.1 ? hostile(r) : 3.0 * rand(r)),
                       (m, f, t, q, z) -> fin(q, z) && q >= 0 && z >= 0,
                       (m, f, t, q, z) -> restraint_alarm_interval(m, f, t; ratio = q, z = z),
                       (m, f, t, q, z) -> m <= f + t && q * t < f && z^2 * q * (f + t) < (f - q * t)^2) == (guard = 0, value = 0)
    @test differential(:panel_voice,
                       r -> (rand(r) < 0.1 ? hostile(r) : 3 * rand(r), rand(r) < 0.1 ? hostile(r) : 3 * rand(r), rand(r) < 0.5),
                       (w, u, m) -> fin(w, u) && w >= 0 && u >= 0,
                       (w, u, m) -> panel_voice(w, u, m),
                       (w, u, m) -> m ? w * max(1.0, u) : w) == (guard = 0, value = 0)
    @test differential(:ra_value_per_cost,
                       r -> (rand(r) < 0.1 ? hostile(r) : 20 * rand(r) - 5, rand(r) < 0.1 ? hostile(r) : 5 * rand(r) - 0.5,
                             rand(r) < 0.1 ? hostile(r) : 3 * rand(r) - 0.5, rand(r) < 0.1 ? hostile(r) : 2 * rand(r)),
                       (mg, rc, ac, fb) -> fin(mg, rc, ac, fb),
                       (mg, rc, ac, fb) -> ra_value_per_cost(mg, rc; audit_cost = ac, fallback = fb),
                       (mg, rc, ac, fb) -> (tc = rc + max(0.0, ac); tc > 0 ? mg / tc : fb)) == (guard = 0, value = 0)
    @test differential(:ra_commons_reserve,
                       r -> (rand(r) < 0.1 ? hostile(r) : 10 * rand(r) - 1, rand(r) < 0.1 ? hostile(r) : 2 * rand(r) - 0.2,
                             rand(r) < 0.1 ? hostile(r) : 8 * rand(r) - 1),
                       (en, fr, hz) -> fin(en, fr, hz),
                       (en, fr, hz) -> ra_commons_reserve(en, fr; horizon = hz),
                       (en, fr, hz) -> max(0.0, en) * max(0.0, fr) * max(0.0, hz)) == (guard = 0, value = 0)
    # 8.234 (Supply): basics first and the surplus. Oracles: closed forms; a loss of happiness `d` alone is worth `0.8 (1 + 0.15 d^1.5) d^1.5`.
    @test differential(:basics_share,
                       r -> (rand(r) < 0.1 ? hostile(r) : 2 * rand(r), rand(r) < 0.1 ? hostile(r) : 2 * rand(r) - 0.2),
                       (a, n) -> fin(a, n) && a >= 0,
                       (a, n) -> basics_share(a, n),
                       (a, n) -> n <= 0 ? 1.0 : min(1.0, a / n)) == (guard = 0, value = 0)
    @test differential(:unmet_harm,
                       r -> (rand(r) < 0.1 ? hostile(r) : 1.4 * rand(r) - 0.2, rand(r) < 0.1 ? hostile(r) : 20 * rand(r) - 1,
                             rand(r) < 0.1 ? hostile(r) : 2 * rand(r) - 0.1),
                       (m, q, l) -> fin(m, q, l) && q >= 0 && l >= 0,
                       (m, q, l) -> unmet_harm(m; quad = q, lin = l),
                       (m, q, l) -> q * clamp(m, 0.0, 1.0)^2 + l * clamp(m, 0.0, 1.0)) == (guard = 0, value = 0)
    @test differential(:month_harm,
                       r -> (rand(r) < 0.1 ? hostile(r) : 1.2 * rand(r), rand(r) < 0.1 ? hostile(r) : rand(r),
                             rand(r) < 0.1 ? hostile(r) : rand(r)),
                       (c, b, v) -> fin(c, b, v) && c >= 0 && 0 < b <= 1 && v >= 0,
                       (c, b, v) -> month_harm(c; basics = b, value_use = v),
                       (c, b, v) -> supply_month_oracle(c, b, v); rtol = 1e-9) == (guard = 0, value = 0)
    @test differential(:ra_surplus,
                       r -> (k = rand(r, 0:5); ([0.9 * rand(r) for _ in 1:k], [1.0 + 14 * rand(r) for _ in 1:k], 20.0 + 500 * rand(r),
                                                0.2 + 0.7 * rand(r), rand(r), 0.05 * rand(r), 0.3 * rand(r), rand(r) < 0.1 ? 0.0 : 200 * rand(r))),
                       (x...) -> true,
                       (x, w, T, b, v, u, k, h) -> (s = ra_surplus(x, w; record_months = T, basics = b, value_use = v, upkeep = u,
                                                                   idle_cost = k, horizon = h, max_stock = 3.0, stock_step = 0.5,
                                                                   spare_step = 0.25); [s.store, s.capacity, s.cost, s.cost_nothing]),
                       (x, w, T, b, v, u, k, h) -> supply_surplus_oracle(x, w, T, b, v, u, k, h); trials = 200) == (guard = 0, value = 0)
    @test differential(:false_supply,
                       r -> (rand(r) < 0.1 ? hostile(r) : rand(r), rand(r) < 0.1 ? hostile(r) : rand(r),
                             rand(r) < 0.1 ? hostile(r) : 0.1 * rand(r), rand(r) < 0.1 ? hostile(r) : 4 * rand(r)),
                       (a, b, s, z) -> fin(a, b, s, z) && a >= 0 && b >= 0 && s >= 0 && z >= 0,
                       (a, b, s, z) -> false_supply(a, b; sigma = s, z = z),
                       (a, b, s, z) -> b - a > z * sqrt(2.0) * s * b ? b - a : 0.0) == (guard = 0, value = 0)
    @test differential(:supply_correction,
                       r -> (rand(r) < 0.1 ? hostile(r) : 1.4 * rand(r), rand(r) < 0.1 ? hostile(r) : 2 * rand(r)),
                       (c, q) -> fin(c, q) && c >= 0 && q >= 0,
                       (c, q) -> supply_correction(c, q),
                       (c, q) -> max(min(c * max(q, 1.0), 1.0) - min(c, 1.0), 0.0)) == (guard = 0, value = 0)
    @test differential(:wrongly_drawn,
                       r -> (rand(r) < 0.1 ? hostile(r) : rand(r), rand(r) < 0.1 ? hostile(r) : rand(r)),
                       (h, c) -> fin(h, c) && h >= 0 && c >= 0,
                       (h, c) -> wrongly_drawn(h, c),
                       (h, c) -> max(min(h, c), 0.0)) == (guard = 0, value = 0)
    @test differential(:ra_contraction_factor,
                       r -> (rand(r) < 0.1 ? hostile(r) : 10 * rand(r), rand(r) < 0.1 ? hostile(r) : 6 * rand(r) - 0.5,
                             rand(r) < 0.1 ? hostile(r) : rand(r), rand(r) < 0.1 ? hostile(r) : rand(r)),
                       (cl, cap, rt, ms) -> fin(cl, cap, rt, ms) && 0 <= rt <= 1 && 0 <= ms <= 1,
                       (cl, cap, rt, ms) -> ra_contraction_factor(cl, cap; rate = rt, min_scale = ms),
                       (cl, cap, rt, ms) -> (cl <= cap || cap <= 0) ? 1.0 : max(ms, 1.0 - rt * min(1.0, (cl - cap) / cap))) == (guard = 0, value = 0)
    @test differential(:responsibility_factor,
                       r -> (rand(r, Bool), rand(r, Bool), rand(r, Bool),
                             rand(r) < 0.1 ? hostile(r) : 1.5 * rand(r) - 0.25,
                             rand(r) < 0.1 ? hostile(r) : 3.0 * rand(r) - 0.25,
                             rand(r) < 0.1 ? hostile(r) : 1.5 * rand(r) - 0.25),
                       (act, inf, duty, cf, sev, acc) -> fin(cf, sev, acc),
                       (act, inf, duty, cf, sev, acc) -> responsibility_factor(act, inf, duty, cf; severity_scale = sev, accident_factor = acc),
                       (act, inf, duty, cf, sev, acc) -> begin
                           rw = (!act && !duty) ? 0.0 : (inf ? 1.0 : clamp(acc, 0.0, 1.0))
                           rw * clamp(cf, 0.0, 1.0) * max(0.0, sev)
                       end) == (guard = 0, value = 0)
    @test differential(:binding_admits_weighted,
                       r -> begin
                           k = rand(r, 0:6)
                           confs = [rand(r) < 0.05 ? hostile(r) : 1.2 * rand(r) - 0.1 for _ in 1:k]
                           weights = [rand(r) < 0.05 ? hostile(r) : 3.0 * rand(r) - 1.5 for _ in 1:k]
                           th = rand(r) < 0.05 ? hostile(r) : 1.2 * rand(r) - 0.1
                           qw = rand(r) < 0.05 ? hostile(r) : 4.0 * rand(r) - 0.2
                           (confs, weights, th, qw)
                       end,
                       (confs, weights, th, qw) -> all(c -> isfinite(c) && 0 <= c <= 1, confs) && all(isfinite, weights) && isfinite(th) && 0 <= th <= 1 && isfinite(qw) && qw >= 0,
                       binding_admits_weighted,
                       (confs, weights, th, qw) -> sum((clamp(w, 0.0, 1.0) for (c, w) in zip(confs, weights) if c >= th); init = 0.0) >= qw) == (guard = 0, value = 0)
    @test differential(:identity_confidence,
                       r -> begin
                           k = rand(r, 0:6)
                           cl = Float64[rand(r, 1:3) for _ in 1:k]
                           ws = [rand(r) < 0.05 ? hostile(r) : rand(r) for _ in 1:k]
                           (rand(r) < 0.05 ? hostile(r) : 0.9 * rand(r), cl, ws, rand(r) < 0.05 ? hostile(r) : 0.99 * rand(r), rand(r) < 0.05 ? hostile(r) : rand(r),
                            rand(r) < 0.05 ? hostile(r) : 50.0 * rand(r), rand(r) < 0.05 ? hostile(r) : 0.99 * rand(r), rand(r) < 0.05 ? hostile(r) : 1 + 20 * rand(r))
                       end,
                       (s0, cl, ws, rt, ds, pp, pc, hf) -> all(isfinite, (s0, rt, ds, pp, pc, hf)) && all(isfinite, ws) && all(w -> 0 <= w <= 1, ws) &&
                           0 <= s0 < 1 && 0 <= rt < 1 && 0 <= ds <= 1 && pp >= 0 && 0 <= pc < 1 && hf > 0,
                       (s0, cl, ws, rt, ds, pp, pc, hf) -> identity_confidence(s0, cl, ws; rate = rt, disc = ds, participation = pp, part_cap = pc, half = hf),
                       (s0, cl, ws, rt, ds, pp, pc, hf) -> begin
                           c = s0
                           for i in eachindex(cl)
                               kk = count(==(cl[i]), cl[1:(i - 1)])
                               c += (1 - c) * rt * (clamp(ws[i], 0, 1) * ds^kk)
                           end
                           c + (1 - c) * (pc * pp / (pp + hf)) * c
                       end) == (guard = 0, value = 0)
    @test differential(:deciding_scope,
                       r -> begin
                           n = rand(r, 1:6)
                           shares = [rand(r) < 0.05 ? hostile(r) : 1.4 * rand(r) - 0.2 for _ in 1:n]
                           wh = rand(r, Bool, n)
                           smin = rand(r) < 0.05 ? hostile(r) : 1.2 * rand(r) - 0.1
                           (shares, wh, smin)
                       end,
                       (shares, wh, smin) -> !isempty(shares) && length(shares) == length(wh) && all(isfinite, shares) && isfinite(smin),
                       (shares, wh, smin) -> deciding_scope(shares, wh; share_min = smin),
                       (shares, wh, smin) -> begin
                           n = length(shares)
                           idx = findfirst(i -> wh[i] && shares[i] >= smin, 1:(n - 1))
                           idx === nothing ? n : idx
                       end) == (guard = 0, value = 0)
    @test differential(:extended_self_feedback,
                       r -> begin
                           k = rand(r, 0:6)
                           c = [rand(r) < 0.05 ? hostile(r) : 2.0 * rand(r) - 0.5 for _ in 1:k]
                           d = [rand(r) < 0.05 ? hostile(r) : 10.0 * randn(r) for _ in 1:k]
                           (c, d)
                       end,
                       (c, d) -> length(c) == length(d) && all(isfinite, c) && all(isfinite, d),
                       extended_self_feedback,
                       (c, d) -> sum(clamp(ci, 0.0, 1.0) * di for (ci, di) in zip(c, d); init = 0.0)) == (guard = 0, value = 0)
    @test differential(:propagated_liability,
                       r -> begin
                           k = rand(r, 0:5)
                           h = rand(r) < 0.1 ? hostile(r) : 8.0 * rand(r) - 2.0
                           cs = [rand(r) < 0.05 ? hostile(r) : 1.5 * rand(r) - 0.25 for _ in 1:k]
                           (h, cs)
                       end,
                       (h, cs) -> isfinite(h) && all(isfinite, cs),
                       propagated_liability,
                       (h, cs) -> h <= 0 ? 0.0 : h * prod(clamp(c, 0.0, 1.0) for c in cs; init = 1.0)) == (guard = 0, value = 0)
    @test differential(:end_of_horizon_score,
                       r -> begin
                           k = rand(r, 0:4)
                           own = rand(r) < 0.05 ? hostile(r) : 6.0 * randn(r)
                           alive = rand(r, Bool)
                           c = [rand(r) < 0.05 ? hostile(r) : 1.5 * rand(r) - 0.25 for _ in 1:k]
                           d = [rand(r) < 0.05 ? hostile(r) : 8.0 * randn(r) for _ in 1:k]
                           csh = rand(r) < 0.05 ? hostile(r) : 1.5 * rand(r) - 0.25
                           do_ = rand(r) < 0.05 ? hostile(r) : 6.0 * randn(r)
                           ish = rand(r) < 0.05 ? hostile(r) : 1.5 * rand(r) - 0.25
                           ig = rand(r) < 0.05 ? hostile(r) : 6.0 * randn(r)
                           (own, alive, c, d, csh, do_, ish, ig)
                       end,
                       (own, alive, c, d, csh, do_, ish, ig) -> isfinite(own) && length(c) == length(d) &&
                           all(isfinite, c) && all(isfinite, d) && all(isfinite, (csh, do_, ish, ig)),
                       (own, alive, c, d, csh, do_, ish, ig) -> end_of_horizon_score(own, alive, c, d;
                           causal_share = csh, delayed_outcome = do_,
                           ideological_share = ish, ideological_gain = ig),
                       (own, alive, c, d, csh, do_, ish, ig) -> (alive ? own : 0.0) +
                           sum(clamp(ci, 0.0, 1.0) * di for (ci, di) in zip(c, d); init = 0.0) +
                           max(0.0, csh) * do_ + max(0.0, ish) * ig) == (guard = 0, value = 0)
    @test differential(:end_of_horizon_predicted_score,
                       r -> begin
                           k = rand(r, 0:4)
                           imm = rand(r) < 0.05 ? hostile(r) : 6.0 * randn(r)
                           fut = rand(r) < 0.05 ? hostile(r) : 6.0 * randn(r)
                           alive_out = rand(r, Bool)
                           c = [rand(r) < 0.05 ? hostile(r) : 1.5 * rand(r) - 0.25 for _ in 1:k]
                           d = [rand(r) < 0.05 ? hostile(r) : 8.0 * randn(r) for _ in 1:k]
                           csh = rand(r) < 0.05 ? hostile(r) : 1.5 * rand(r) - 0.25
                           do_ = rand(r) < 0.05 ? hostile(r) : 6.0 * randn(r)
                           ish = rand(r) < 0.05 ? hostile(r) : 1.5 * rand(r) - 0.25
                           ig = rand(r) < 0.05 ? hostile(r) : 6.0 * randn(r)
                           (imm, fut, alive_out, c, d, csh, do_, ish, ig)
                       end,
                       (imm, fut, alive_out, c, d, csh, do_, ish, ig) -> isfinite(imm) && isfinite(fut) &&
                           length(c) == length(d) && all(isfinite, c) && all(isfinite, d) &&
                           all(isfinite, (csh, do_, ish, ig)),
                       (imm, fut, alive_out, c, d, csh, do_, ish, ig) -> end_of_horizon_predicted_score(
                           imm, fut, alive_out, c, d; causal_share = csh, delayed_outcome = do_,
                           ideological_share = ish, ideological_gain = ig),
                       (imm, fut, alive_out, c, d, csh, do_, ish, ig) -> imm + (alive_out ? fut : 0.0) +
                           sum(clamp(ci, 0.0, 1.0) * di for (ci, di) in zip(c, d); init = 0.0) +
                           max(0.0, csh) * do_ + max(0.0, ish) * ig) == (guard = 0, value = 0)
    @test differential(:ihz_access_risk,
                       r -> (hostile(r), hostile(r), hostile(r)),
                       (clr, req, harm) -> all(isfinite, (clr, req, harm)),
                       (clr, req, harm) -> ihz_access_risk(clr, req; potential_harm = harm),
                       (clr, req, harm) -> clr >= req ? 0.0 : max(0.0, harm)) == (guard = 0, value = 0)
    @test differential(:art_success_score,
                       r -> begin
                           k = rand(r, 0:5)
                           p = [rand(r) < 0.05 ? hostile(r) : 2.0 * rand(r) - 0.5 for _ in 1:k]
                           q = [rand(r) < 0.05 ? hostile(r) : 2.0 * rand(r) - 0.5 for _ in 1:k]
                           (p, q)
                       end,
                       (p, q) -> length(p) == length(q) && all(isfinite, p) && all(isfinite, q),
                       art_success_score,
                       (p, q) -> max(0.0, 1.0 - sum(abs(pi - qi) for (pi, qi) in zip(p, q); init = 0.0) / 2.0)) == (guard = 0, value = 0)
    @test differential(:art_surplus_value,
                       r -> (hostile(r), hostile(r)),
                       (u, nov) -> isfinite(u) && isfinite(nov),
                       art_surplus_value,
                       (u, nov) -> max(0.0, u) + max(0.0, nov)) == (guard = 0, value = 0)
    @test differential(:chain_truth_level,
                       r -> begin
                           k = rand(r, 0:5)
                           b = rand(r) < 0.1 ? hostile(r) : 1.5 * rand(r) - 0.25
                           hs = [rand(r) < 0.05 ? hostile(r) : 1.5 * rand(r) - 0.25 for _ in 1:k]
                           (b, hs)
                       end,
                       (b, hs) -> isfinite(b) && all(isfinite, hs),
                       chain_truth_level,
                       (b, hs) -> clamp(b, 0.0, 1.0) * prod(clamp(h, 0.0, 1.0) for h in hs; init = 1.0)) == (guard = 0, value = 0)
    @test differential(:contention_map,
                       r -> begin
                           k = rand(r, 0:6)
                           reps = [rand(r) < 0.05 ? hostile(r) : (rand(r) < 0.2 ? 1.0 : 5.0 * randn(r)) for _ in 1:k]
                           self = rand(r, -1:(k + 1))
                           (reps, self)
                       end,
                       (reps, self) -> all(isfinite, reps) && 0 <= self <= length(reps),
                       (reps, self) -> Float64.(contention_map(reps; self = self)),
                       (reps, self) -> Float64.(filter(!=(self), sortperm(reps; rev = true)))) == (guard = 0, value = 0)
    @test differential(:advap_recount_correct,
                       r -> begin
                           k = rand(r, 1:6)
                           h = [rand(r) < 0.05 ? hostile(r) : 3.0 * rand(r) for _ in 1:k]
                           v = [rand(r) < 0.5 ? 1.0 : -1.0 for _ in 1:k]
                           act = [rand(r, Bool) ? 1.0 : 0.0 for _ in 1:k]
                           tr = rand(r) < 0.05 ? hostile(r) : (rand(r) < 0.5 ? 1.2 : -1.2)
                           (h, v, act, tr)
                       end,
                       (h, v, act, tr) -> length(h) == length(v) == length(act) &&
                           all(isfinite, h) && all(isfinite, v) && isfinite(tr),
                       (h, v, act, tr) -> advap_recount_correct(h, v, act, tr),
                       (h, v, act, tr) -> begin
                           hon = sum(h[j] * v[j] for j in eachindex(h) if act[j] != 0.0; init = 0.0)
                           (hon == 0 ? 1.0 : sign(hon)) == sign(tr)
                       end) == (guard = 0, value = 0)
    @test differential(:tail_floor,
                       r -> begin
                           k = rand(r, 0:6)
                           ref = rand(r) < 0.05 ? hostile(r) : 4.0 * randn(r)
                           xs = [rand(r) < 0.05 ? hostile(r) : (isfinite(ref) ? ref : 0.0) + (rand(r) < 0.5 ? 5.0 * rand(r) : 6.0 * randn(r)) for _ in 1:k]
                           q = rand(r) < 0.05 ? hostile(r) : (rand(r) < 0.2 ? (rand(r) < 0.5 ? 0.0 : 1.0) : 1.4 * rand(r) - 0.2)
                           (xs, q, ref)
                       end,
                       (xs, q, ref) -> all(isfinite, xs) && isfinite(q) && 0 <= q <= 1 && isfinite(ref),
                       (xs, q, ref) -> tail_floor(xs, q; ref),
                       (xs, q, ref) -> begin
                           isempty(xs) && return 0.0
                           any(<(ref), xs) && return ref + sum(min(0.0, x - ref) for x in xs)
                           s = sort(collect(Float64, xs))
                           m = max(1, min(ceil(Int, clamp(q, 0.0, 1.0) * length(s)), length(s)))
                           mean(s[1:m])
                       end) == (guard = 0, value = 0)
    @test differential(:eb_credence,
                       r -> (rand(r) < 0.05 ? hostile(r) : 6.0 * randn(r),
                             rand(r) < 0.05 ? hostile(r) : 4.0 * rand(r) - 0.2,
                             rand(r) < 0.05 ? hostile(r) : 6.0 * randn(r),
                             rand(r) < 0.05 ? hostile(r) : 4.0 * rand(r) - 0.2,
                             rand(r) < 0.05 ? hostile(r) : 0.4 + 0.7 * rand(r)),
                       (pr, ev, pm, pv, cp) -> all(isfinite, (pr, ev, pm, pv, cp)) && ev >= 0 && pv >= 0 && 0.5 <= cp <= 1,
                       (pr, ev, pm, pv, cp) -> eb_credence(pr, ev, pm, pv; cap = cp),
                       (pr, ev, pm, pv, cp) -> begin
                           w = pv <= 0 ? 0.0 : (ev <= 0 ? 1.0 : pv / (pv + ev))
                           pm_post = w * pr + (1 - w) * pm
                           pv_post = (pv <= 0 || ev <= 0) ? 0.0 : pv * ev / (pv + ev)
                           credence(pm_post, sqrt(pv_post); cap = cp)
                       end) == (guard = 0, value = 0)
    @test differential(:g_choose_lexical_fr,
                       r -> begin
                           k = rand(r, 0:6)
                           vals = [rand(r) < 0.05 ? hostile(r) : 5.0 * randn(r) for _ in 1:k]
                           dsc = [rand(r) < 0.05 ? hostile(r) : (rand(r, Bool) ? 0.0 : 2.0 * randn(r)) for _ in 1:k]
                           dmu = [rand(r) < 0.05 ? hostile(r) : (rand(r, Bool) ? 0.0 : 2.0 * randn(r)) for _ in 1:k]
                           dmh = [rand(r) < 0.05 ? hostile(r) : (rand(r, Bool) ? 0.0 : 2.0 * randn(r)) for _ in 1:k]
                           dpu = [rand(r) < 0.05 ? hostile(r) : (rand(r, Bool) ? 0.0 : 2.0 * randn(r)) for _ in 1:k]
                           frok = rand(r, Bool, k)
                           if rand(r) < 0.05 && k > 0
                               dsc = dsc[1:max(0, k - 1)]
                           end
                           (vals, dsc, dmu, dmh, dpu, frok)
                       end,
                       (vals, dsc, dmu, dmh, dpu, frok) -> allequal(length.((vals, dsc, dmu, dmh, dpu, frok))) &&
                           all(c -> all(isfinite, c), (vals, dsc, dmu, dmh, dpu)),
                       (vals, dsc, dmu, dmh, dpu, frok) -> begin
                           i, deg = g_choose_lexical_fr(vals, dsc, dmu, dmh, dpu, frok)
                           [i === nothing ? 0.0 : Float64(i), deg ? 1.0 : 0.0]
                       end,
                       (vals, dsc, dmu, dmh, dpu, frok) -> begin
                           adm = [dsc[i] >= 0 && dmu[i] >= 0 && dmh[i] >= 0 && dpu[i] >= 0 for i in eachindex(vals)]
                           s1 = [i for i in eachindex(vals) if adm[i] && frok[i]]
                           if !isempty(s1)
                               best = s1[argmax([vals[i] for i in s1])]
                               [Float64(best), 0.0]
                           else
                               s2 = [i for i in eachindex(vals) if adm[i]]
                               best = isempty(s2) ? 0.0 : Float64(s2[argmax([vals[i] for i in s2])])
                               [best, 1.0]
                           end
                       end) == (guard = 0, value = 0)
end

# 8.205: heterogeneous effects and the harm clause. Oracles are independent Julia transcriptions of the Lean docstrings (two-pass moments, not Welford);
# generated worlds mix clean and degenerate inputs (constant effects, empty groups, ties); hostile inputs must be refused by the guards.
@testset "Differential: subgroup discovery and the harm clause against independent oracles" begin
    welch(y, t) = begin
        a, b = y[t .== 1], y[t .== 0]
        (length(a) < 2 || length(b) < 2) && return 0.0
        se = max(sqrt(var(a) / length(a) + var(b) / length(b)), 1e-12)
        (mean(a) - mean(b)) / se
    end
    function fold(y, T, act, sel, conf, z, mg, looks)
        m = size(T, 2); best = 0; ba = 0.0; bt = 0.0
        for j in 1:m
            s = T[sel, j]
            (count(==(1), s) >= mg && count(==(0), s) >= mg) || continue
            t = welch(y[sel], s)
            abs(t) > ba && (best = j; ba = abs(t); bt = t)
        end
        bar = sqrt(z^2 + 2 * log(max(1.0, m * looks)))
        (best == 0 || !(ba > bar)) && return (found = false, trait = 0, t = bt, tc = 0.0)
        c = T[conf, best]
        tc = (count(==(1), c) >= mg && count(==(0), c) >= mg) ? welch(y[conf], c) : 0.0
        ok = abs(tc) > z && tc * bt > 0
        (found = ok, trait = ok ? best : 0, t = bt, tc = tc)
    end
    r = det_rng(205, :subgroup_diff)
    bad = 0
    for trial in 1:120
        n = rand(r, 40:200); m = rand(r, 1:6); z = rand(r, (1.0, 2.0, 3.0)); mg = rand(r, 3:12)
        T = Float64.(rand(r, n, m) .< rand(r, 0.2:0.1:0.6))
        y = (trial % 7 == 0 ? fill(0.5, n) : randn(r, n)) .+ (trial % 2 == 0 ? 1.5 .* T[:, 1] : 0.0)
        act = trial % 3 == 0 ? Float64.(rand(r, n) .< 0.7) : ones(n)
        idx = findall(>(0), act); ev = idx[1:2:end]; od = idx[2:2:end]
        a = fold(y, T, idx, ev, od, z, mg, 1.0); b = fold(y, T, idx, od, ev, z, mg, 1.0)
        want = a.found && b.found ? (min(abs(b.t), abs(b.tc)) > min(abs(a.t), abs(a.tc)) ? b : a) : (b.found ? b : a)
        got = subgroup_find(y, T; z, min_group = mg, active = act)
        ok = got.found == want.found && got.trait == want.trait && isapprox(got.t_chosen, want.t; atol = 1e-6, rtol = 1e-6)
        ok || (bad += 1)
    end
    @test bad == 0
    # the harm clause per group: -2 under-measured, -1 refused, 1 useful, 0 neither; unresolved harm and clearance
    bad = 0
    for trial in 1:200
        G = rand(r, 1:6); n = rand(r, 10:120); hb = rand(r, (0.0, 0.1, 0.5)); z = rand(r, (0.0, 1.0, 2.0)); mn = rand(r, 2:15)
        lab = rand(r, 0:G-1, n); y = randn(r, n) .+ rand(r, -1.0:0.5:1.0, G)[lab .+ 1]
        got = group_verdict(y, lab, G; harm_boundary = hb, z, min_records = mn)
        for g in 0:G-1
            ys = y[lab .== g]; k = length(ys)
            code = k < max(mn, 2) ? -2 : (mean(ys) < -hb - z * sqrt(var(ys) / k) ? -1 : (mean(ys) > z * sqrt(var(ys) / k) ? 1 : 0))
            (got[g+1].code == code && got[g+1].n == k && isapprox(got[g+1].mean, k == 0 ? 0.0 : mean(ys); atol = 1e-9)) || (bad += 1)
        end
        codes = rand(r, (-2, -1, 0, 1), n); grp = rand(r, 0:G-1, n)
        un = unresolved_harm(codes, grp, G; z = 2.0)
        for g in 0:G-1
            sel = grp .== g; meas = count(c -> c > -2, codes[sel]); fl = count(==(-1), codes[sel])
            p0 = 0.5 * exp(-2.0); bar = meas * p0 + 2.0 * sqrt(meas * p0 * (1 - p0))
            (un[g+1].flagged == fl && un[g+1].measured == meas && un[g+1].unresolved == (fl > bar && fl >= 1) && isapprox(un[g+1].bar, bar; atol = 1e-9)) || (bad += 1)
        end
        cl = clearance(got, un)
        for g in 1:G
            want = got[g].code == 1 && un[g].unresolved ? 3 : got[g].code
            cl[g] == want || (bad += 1)
        end
    end
    @test bad == 0
    # hostile inputs are refused
    y = randn(r, 50); T = Float64.(rand(r, 50, 3) .< 0.5)
    @test_throws ArgumentError subgroup_find([y[1:49]; NaN], T)
    @test_throws ArgumentError subgroup_find(y, T .+ 0.3)
    @test_throws ArgumentError subgroup_find(y, T; z = -1.0)
    @test_throws ArgumentError subgroup_find(y, T; min_group = 1)
    @test_throws ArgumentError group_verdict(y, fill(5, 50), 2; harm_boundary = 0.1)
    @test_throws ArgumentError group_verdict(y, zeros(Int, 50), 1; harm_boundary = -0.1)
    @test_throws ArgumentError group_verdict([y[1:49]; Inf], zeros(Int, 50), 1; harm_boundary = 0.1)
end

@testset "Differential: the birth stage split (8.216, `birth_split_ref`)" begin
    oracle(r, d, b, x, known, clear) = begin
        c = known ? b * d : 0.0
        rest = r - c
        e = clear ? max(0.0, min(x, rest)) : 0.0
        (c, e, rest - e)
    end
    rng = det_rng(1, "birth_split")
    bad = 0
    for _ in 1:400
        r, d, b, x = (10 * randn(rng) for _ in 1:4)
        known, clear = rand(rng, Bool), rand(rng, Bool)
        got = birth_split(r, d, b, x; slope_known = known, excess_clear = clear)
        all(isapprox.(got, oracle(r, d, b, x, known, clear); atol = 1e-9)) && isapprox(sum(got), r; atol = 1e-9) || (bad += 1)
    end
    @test bad == 0
    @test_throws ArgumentError birth_split(NaN, 0, 0, 0; slope_known = true, excess_clear = true)
end

@testset "Differential: extraction rate, draw units and birth admission (8.223, 8.232)" begin
    rng = DetRNG(8223)
    for _ in 1:50
        w, w0, u, u0 = 200rand(rng), 1 + 100rand(rng), 100rand(rng), 1 + 80rand(rng)
        ew, eu, c = rand(rng) * 2, rand(rng), 10rand(rng)
        raw = max(0.0, 1 + ew * (w / w0 - 1)) * max(0.0, 1 + eu * (u / u0 - 1))
        x = raw <= 1 ? raw : 1 + (raw - 1) * c / (c + raw - 1)
        @test BenefutureSim.extraction_multiplier(w, w0, u, u0; e_work = ew, e_under = eu, ceiling = c) ≈ x rtol = 1e-12
        @test 0 <= BenefutureSim.extraction_multiplier(w, w0, u, u0; e_work = ew, e_under = eu, ceiling = c) <= 1 + c
        # Removing a below-average worker never raises the rate when e_under < 1 and e_work = 1 (8.223, gaming).
        if w0 > 2 && w > 2
            lo = u * rand(rng)
            @test BenefutureSim.extraction_multiplier(w - 1, w0, (w * u - lo) / (w - 1), u0; e_work = 1.0, e_under = eu, ceiling = c) <=
                  BenefutureSim.extraction_multiplier(w, w0, u, u0; e_work = 1.0, e_under = eu, ceiling = c) + 1e-12
        end
        up, ha, n = 10rand(rng), 10rand(rng), Float64(rand(rng, 1:50))
        @test BenefutureSim.draw_units(up, ha, n) ≈ (up * 1 + ha * n) / (up + ha) rtol = 1e-12
        d, b = Float64(rand(rng, 0:80)), 4rand(rng)
        @test BenefutureSim.birth_admit(w, u0, 1.0, d, b) == (d + 1 <= w && b * (d + 1) <= u0 - d)
    end
    for _ in 1:50
        r, g, v = 10rand(rng), 10rand(rng), rand(rng) / 10
        x = BenefutureSim.extraction_step(r, g, v)
        @test x ≈ clamp(g, r - v * r, r + v * r) atol = 1e-12
    end
    @test BenefutureSim.extraction_step(2.0, 7.0, Inf) == 7.0
    @test BenefutureSim.draw_units(3.0, 0.0, 40.0) == 1.0     # shared output draws once
    @test BenefutureSim.draw_units(0.0, 3.0, 40.0) == 40.0    # rival goods by the head
    @test BenefutureSim.draw_units(0.0, 0.0, 40.0) == 40.0 && BenefutureSim.draw_units(1.0, 1.0, 0.0) == 0.0
end
