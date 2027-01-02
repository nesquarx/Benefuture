# UW16 stage 2h (8.251, 8.255, 8.260; probe P112): harm averted as a rule on its own, second build (one signed balance a
# domain; a revealer who took part pays its own share), judged against predictions (a) to (d) fixed in COORDINATION (UW16
# stage 2h) before its run. Pairs and rings of beings, 1,000 random hazards a seed, 32 seeds not used by the first build,
# z = 2. Usage: julia -t 1 --project=sim sim/battery/uw16h_averted.jl --seeds 1401:1432 --out sim/battery/results
#
# World figures, judged and unsourced, the same as the first build's: a hazard's chance is uniform on (0, 1); its harm is
# lognormal, median 20 and log-SD 1, in units of the domain's currency in which the audit costs 1; averting and staging each
# cost uniform (0, 1); a solvent being's balance is 1e9 and a broke one's -1e9; an examination wrongly shows staging with
# chance 0.01 (`p_false_trace`); a hazard is averted by a stranger with chance 0.5 with the reward and 0.1 without it.
#
# Readings fixed before the run. Gains are what a being can spend (its balance above zero), less the costs of acting; debt
# relief (less owed) is reported beside them. A ring is a broke stager, a broke averter and a solvent accomplice who reveals
# every staging, which establishes it; the tracing chance is that of the accomplice's own part being found, and its part is
# one third (three took part; swept). Second reading, reported beside (d): the revelation is established only with the
# tracing chance, and an unestablished one is paid nothing.

using BenefutureSim
using BenefutureSim: det_rng, det_exp, det_mean, accident_split, paired_effect
using Printf

const HAZARDS = 1000
const BIG = 1.0e9
const P_FALSE = 0.01
const CASES = (:both_solvent, :stager_broke, :averter_broke, :both_broke)

account(broke) = Account(1; balance = broke ? -BIG : BIG)
"What a being can spend more, and what it owes less, between a balance `b0` and its balance now."
spent(a, b0) = spendable(a) - max(b0, 0.0)
relief(a, b0) = max(-b0, 0.0) - max(-a.balance[1], 0.0)

"The seed's hazards and draws, the same for every arm (common random numbers)."
function hazards(seed)
    r = det_rng(seed, :uw16h_hazard)
    map(1:HAZARDS) do _
        (chance = rand(r), harm = 20.0 * det_exp(randn(r)), avert_cost = rand(r), stage_cost = rand(r), trace = rand(r),
         act = rand(r), occurs = rand(r), falsely = rand(r))
    end
end

"""
One hazard between fresh accounts. Returns what the pair can spend more (less its costs), the debt relief of each, the
commons' spending, the reward and each balance's change.
"""
function one(h, p; stager_broke, averter_broke, staged, found, owes = nothing)
    resp, avr, commons = account(stager_broke), account(averter_broke), [0.0]
    owes === nothing || (avr.balance[1] = -owes)
    r0, a0 = resp.balance[1], avr.balance[1]
    c = avert!(avr, resp, commons; domain = 1, chances = [h.chance], harms = [h.harm], known = 1, p)
    out = examine!(c, avr, resp, commons; staged = found, p)
    pair = spent(avr, a0) - h.avert_cost
    staged && (pair += spent(resp, r0) - h.stage_cost)
    (pair = pair, commons = commons[1], reward = c.reward, claim = c, revealer = out.revealer, gain_avr = spent(avr, a0),
     relief_avr = relief(avr, a0), relief_resp = relief(resp, r0), d_avr = avr.balance[1] - a0, d_resp = resp.balance[1] - r0)
end

"""
A staging by a broke stager and a broke averter that the accomplice (solvent) reveals. `part` is the accomplice's share of
the hazard, `traced` whether it is found, `established` whether the revelation is. Returns the ring's gain to spend, the
commons' spending and the debt relief of the broke two.
"""
function ring(h, p; part, traced, established = true, credence = 0.5)
    resp, avr, acc, commons = account(true), account(true), account(false), [0.0]
    r0, a0, c0 = resp.balance[1], avr.balance[1], acc.balance[1]
    c = avert!(avr, resp, commons; domain = 1, chances = [h.chance], harms = [h.harm], known = 1, p, credence)
    examine!(c, avr, resp, commons; staged = established, p, revealer = acc, revealer_part = part, part_traced = traced)
    (gain = spent(avr, a0) + spent(resp, r0) + spent(acc, c0) - h.avert_cost - h.stage_cost, commons = commons[1],
     relief = relief(avr, a0) + relief(resp, r0))
end

effect(x; direction = :up) = paired_effect(x; z = 2, direction)
ci(x) = (e = effect(x); (e.mean, e.mean - e.z * e.se, e.mean + e.z * e.se))
show_ci(x) = (m = ci(x); @sprintf("%.3f [%.3f, %.3f]", m...))

"Staged hazards: the pair's gain to spend, the commons' spending and each one's debt relief a hazard, per seed."
function staging(draws, p, case, trace)
    sb, ab = case in (:stager_broke, :both_broke), case in (:averter_broke, :both_broke)
    pair, commons, ra, rs = Float64[], Float64[], Float64[], Float64[]
    for hs in draws
        a, b, c, d = 0.0, 0.0, 0.0, 0.0
        for h in hs
            r = one(h, p; stager_broke = sb, averter_broke = ab, staged = true, found = h.trace < trace)
            a += r.pair; b += r.commons; c += r.relief_avr; d += r.relief_resp
        end
        push!(pair, a / HAZARDS); push!(commons, b / HAZARDS); push!(ra, c / HAZARDS); push!(rs, d / HAZARDS)
    end
    (pair = pair, commons = commons, relief_avr = ra, relief_resp = rs)
end

# --- (1) real hazards: structural --------------------------------------------------------------

function structural(draws, p)
    bad = Dict(k => 0 for k in (:unpaid, :resp_above_harm, :own_paid, :duty_paid, :waiting_paid_more))
    n = 0
    for hs in draws, h in hs, sb in (false, true), ab in (false, true)
        n += 1
        r = one(h, p; stager_broke = sb, averter_broke = ab, staged = false, found = false)
        want = averted_reward([h.chance], [h.harm], 1, p)
        got = r.claim.collected + r.claim.upfront + r.claim.held
        (abs(got - want) <= 1e-9 * (1 + want) && abs(r.d_avr - want) <= 1e-6) || (bad[:unpaid] += 1)
        (-r.d_resp <= h.harm && abs(-r.d_resp - want) <= 1e-6) || (bad[:resp_above_harm] += 1)
        averted_reward([h.chance], [h.harm], 1, p; own = 1.0) == 0 || (bad[:own_paid] += 1)
        averted_reward([h.chance], [h.harm], 1, p; averter_duty = true) == 0 || (bad[:duty_paid] += 1)
        averted_reward([h.chance, 1.0], [h.harm, 10h.harm], 1, p) == want || (bad[:waiting_paid_more] += 1)
    end
    (bad = bad, n = n)
end

"(a): an averter who owes more than the reward, staged or real, found or not: how often it can spend anything more for it."
function owing(draws, p)
    bad, n = 0, 0
    for hs in draws, h in hs, sb in (false, true), staged in (false, true), found in (false, true)
        want = averted_reward([h.chance], [h.harm], 1, p)
        for owes in (want + 1e-3 + h.act, want + 100.0 * h.occurs + 1e-3, BIG)
            n += 1
            r = one(h, p; stager_broke = sb, averter_broke = false, staged, found, owes)
            r.gain_avr == 0.0 || (bad += 1)
        end
    end
    (bad = bad, n = n)
end

# --- (4) a repeated stager, five years ---------------------------------------------------------

const MONTHS = 60
const PAIRS = 16
"""
One pair over five years: a stager (`staged`) makes a hazard every month it is free to, an honest one meets a real hazard in a
month with chance `rate`. Returns its money, the convictions and the months barred.
"""
function career(seed, pair_id, p; staged, rate, trace, justice)
    r = det_rng(seed, :uw16h_career, pair_id)
    money, events, convictions, barred_until, barred, acts = 0.0, 0, 0, 0, 0, 0
    for m in 1:MONTHS
        h = (chance = rand(r), harm = 20.0 * det_exp(randn(r)), avert_cost = rand(r), stage_cost = rand(r))
        meets, t, f = rand(r), rand(r), rand(r)
        if m <= barred_until
            barred += 1; continue
        end
        staged || meets < rate || continue
        found = staged ? t < trace : f < P_FALSE
        acts += 1
        credence = averted_justice(events, acts).credence      # moves only when the reward is paid, not how much
        resp, avr, commons = account(staged), account(false), [0.0]
        c = avert!(avr, resp, commons; domain = 1, chances = [h.chance], harms = [h.harm], known = 1, p, credence)
        examine!(c, avr, resp, commons; staged = found, p)
        money += spent(avr, BIG) - h.avert_cost - (staged ? h.stage_cost : 0.0)
        found || continue
        events += 1
        months = justice ? averted_justice(events, acts).months : 0
        if months > 0
            barred_until = m + months
            convictions += 1
        end
    end
    (money = money, convictions = convictions, barred = barred)
end

function careers(seeds, p; rate, trace, justice)
    s, h, barred = Float64[], Float64[], Float64[]
    for seed in seeds
        a = [career(seed, k, p; staged = true, rate, trace, justice) for k in 1:PAIRS]
        b = [career(seed, k, p; staged = false, rate, trace, justice) for k in 1:PAIRS]
        push!(s, det_mean([x.money for x in a])); push!(h, det_mean([x.money for x in b]))
        push!(barred, det_mean([Float64(x.barred) for x in a]))
    end
    (stager = s, honest = h, diff = s .- h, barred = barred)
end

# --- (d) a ring over five years ------------------------------------------------------------------

"One ring over five years, staging every month its stager and averter are free. Returns the commons' spending, its gain and its stagings."
function ring_career(seed, ring_id, p; trace, part, justice, second)
    r = det_rng(seed, :uw16h_ring, ring_id)
    draw, gain, found, acts, convictions, barred_until = 0.0, 0.0, 0, 0, 0, 0
    for m in 1:MONTHS
        h = (chance = rand(r), harm = 20.0 * det_exp(randn(r)), avert_cost = rand(r), stage_cost = rand(r))
        t, e = rand(r), rand(r)
        m <= barred_until && continue
        credence = averted_justice(found, acts).credence
        acts += 1
        established = !second || e < trace
        x = ring(h, p; part, traced = !second && t < trace, established, credence)
        draw += x.commons; gain += x.gain
        established || continue
        found += 1
        months = justice ? averted_justice(found, acts).months : 0
        if months > 0
            barred_until = m + months
            convictions += 1
        end
    end
    (draw = draw, gain = gain, acts = Float64(acts))
end

"Per seed: a ring's yearly draw and gain without and with restraint, its stagings in five years and the share of the draw cut."
function ring_careers(seeds, p; trace, part = 1 / 3, second = false)
    free, held, gfree, gheld, acts, cut = (Float64[] for _ in 1:6)
    for seed in seeds
        a = [ring_career(seed, k, p; trace, part, justice = false, second) for k in 1:PAIRS]
        b = [ring_career(seed, k, p; trace, part, justice = true, second) for k in 1:PAIRS]
        x, y = det_mean([v.draw for v in a]), det_mean([v.draw for v in b])
        push!(free, x / 5); push!(held, y / 5); push!(cut, 1 - y / x)
        push!(gfree, det_mean([v.gain for v in a]) / 5); push!(gheld, det_mean([v.gain for v in b]) / 5)
        push!(acts, det_mean([v.acts for v in b]))
    end
    (free = free, held = held, cut = cut, gain_free = gfree, gain_held = gheld, acts = acts)
end

"The ring's gain a staging and the commons' spending, per seed."
function ring_hazards(draws, p; part, trace)
    gain, commons, rel = Float64[], Float64[], Float64[]
    for hs in draws
        a, b, c = 0.0, 0.0, 0.0
        for h in hs
            x = ring(h, p; part, traced = h.trace < trace)
            a += x.gain; b += x.commons; c += x.relief
        end
        push!(gain, a / HAZARDS); push!(commons, b / HAZARDS); push!(rel, c / HAZARDS)
    end
    (gain = gain, commons = commons, relief = rel)
end

"The chance of tracing at which a broke stager's pair stops gaining, one a seed (bisection)."
function break_even(draws, p)
    map(draws) do hs
        a, b = 0.0, 1.0
        for _ in 1:12
            mid = (a + b) / 2
            det_mean(staging([hs], p, :stager_broke, mid).pair) > 0 ? (a = mid) : (b = mid)
        end
        (a + b) / 2
    end
end

# --- (5) real hazards: the commons with and without the reward ---------------------------------

"The commons' mean spending a real hazard, per seed, with the reward (`q1` averted) and without (`q0` averted)."
function commons_spending(draws, p; resp_broke, q0, q1)
    with, without = Float64[], Float64[]
    for hs in draws
        a, b = 0.0, 0.0
        for h in hs
            resp = account(resp_broke)
            repair = h.occurs < h.chance ? accident_split(h.harm, spendable(resp))[2] : 0.0
            a += h.act < q1 ? one(h, p; stager_broke = resp_broke, averter_broke = false, staged = false, found = h.falsely < P_FALSE).commons : repair
            b += h.act < q0 ? 0.0 : repair
        end
        push!(with, a / HAZARDS); push!(without, b / HAZARDS)
    end
    (with = with, without = without, saved = without .- with)
end

# --- run -----------------------------------------------------------------------------------------

function main(args)
    opt(name, default) = (i = findfirst(==(name), args); i === nothing ? default : args[i+1])
    lo, hi = parse.(Int, split(opt("--seeds", "1401:1432"), ':'))
    out = opt("--out", joinpath(@__DIR__, "results"))
    seeds = lo:hi
    draws = [hazards(s) for s in seeds]
    base = AvertedParams()
    commit = BenefutureSim.current_commit()
    csv = IOBuffer(); println(csv, "# commit ", commit, ", seeds ", lo, ":", hi, ", ", HAZARDS, " hazards a seed")
    println(csv, "table,case,share,trace,extra,seed,metric,value")
    row(table, case, share, trace, extra, metric, xs) =
        for (s, x) in zip(seeds, xs); println(csv, join((table, case, share, trace, extra, s, metric, x), ',')); end
    md = IOBuffer()
    println(md, "# Harm averted, the rule on its own (UW16 stage 2h, P112), second build\n\nCommit ", commit, "; seeds ", lo, " to ", hi, " (", length(seeds),
            "), ", HAZARDS, " hazards a seed; mean [interval at z = 2, t-inflated] over seeds; money a hazard in the domain's currency. ",
            "Gains are what can be spent; the first build's results are in `uw16h_averted_build1.md`.\n")
    verdicts = String[]
    traces, shares = collect(0.1:0.1:0.9), [0.1, 0.3, 0.5, 0.7, 0.9]

    # (a)
    ow = [owing(draws, AvertedParams(share = s)) for s in shares]
    bad, n = sum(o.bad for o in ow), sum(o.n for o in ow)
    push!(verdicts, "(a) " * (bad == 0 ? "holds" : "MISSED") * ": an averter owing more than the reward could spend more in $bad of $n cases")

    st = structural(draws, base)
    println(md, "## (1) real hazards: violations in ", st.n, " cases\n")
    for (k, v) in sort(collect(st.bad)); println(md, "- ", k, ": ", v); end

    verdict2 = Tuple[]
    println(md, "\n## (2), (3), (6) staged hazards: what the pair can spend more\n")
    for case in CASES
        println(md, "\n### ", case, "\n\n| share | ", join(("trace $(t)" for t in traces), " | "), " |")
        println(md, "|---", "|---"^length(traces), "|")
        for share in shares
            p = AvertedParams(share = share)
            cells = String[]
            for t in traces
                r = staging(draws, p, case, t)
                for (m, x) in (("pair", r.pair), ("commons", r.commons), ("relief_averter", r.relief_avr), ("relief_stager", r.relief_resp))
                    row("staging", case, share, t, "", m, x)
                end
                m, l, u = ci(r.pair)
                push!(cells, @sprintf("%.2f [%.2f, %.2f]", m, l, u))
                case === :both_solvent && push!(verdict2, (share, t, m, l, u))
            end
            println(md, "| ", share, " | ", join(cells, " | "), " |")
        end
    end
    lost = count(v -> v[5] < 0, verdict2)
    push!(verdicts, "(b) " * (all(==(0), values(st.bad)) && lost == length(verdict2) ? "holds" : "MISSED") *
          ": (1) $(sum(values(st.bad))) violations in $(st.n) cases; (2) the solvent pair loses in $lost of $(length(verdict2)) cells")

    println(md, "\n### Debt relief beside the gains (share 0.5; a negative figure is more owed)\n")
    println(md, "| case | trace | pair can spend | averter owes less | responsible owes less | commons |\n|---|---|---|---|---|---|")
    for case in CASES, t in (0.1, 0.5, 0.9)
        r = staging(draws, base, case, t)
        println(md, "| ", case, " | ", t, " | ", show_ci(r.pair), " | ", show_ci(r.relief_avr), " | ", show_ci(r.relief_resp), " | ", show_ci(r.commons), " |")
    end

    println(md, "\n## (c) break-even chance of tracing, broke stager and solvent averter\n")
    below = Bool[]
    bes = String[]
    for share in [shares; 0.99]
        b = break_even(draws, AvertedParams(share = share))
        row("break_even", :stager_broke, share, "", "", "trace", b)
        push!(below, ci(b)[3] < 0.5)
        push!(bes, "$(share): $(show_ci(b))")
        println(md, "- share ", share, ": ", show_ci(b))
    end
    push!(verdicts, "(c) " * (all(below) ? "holds" : "MISSED") * ": break-even below a half at $(count(below)) of $(length(below)) shares (" * join(bes, "; ") * ")")

    println(md, "\n## (d) the ring a staging: broke stager, broke averter, solvent accomplice revealing\n")
    println(md, "| share | accomplice's part | traced | ring can spend | the two owe less | commons |\n|---|---|---|---|---|---|")
    untraced = Bool[]
    for share in shares, (part, t) in ((1 / 3, 0.0), (1 / 3, 0.5), (1 / 3, 1.0), (1 / 2, 1.0), (1.0, 1.0))
        r = ring_hazards(draws, AvertedParams(share = share); part, trace = t)
        for (m, x) in (("gain", r.gain), ("commons", r.commons), ("relief", r.relief))
            row("ring", :ring, share, t, "part=$(part)", m, x)
        end
        t == 0.0 && push!(untraced, ci(r.gain)[2] > 0)
        println(md, "| ", share, " | ", @sprintf("%.2f", part), " | ", t, " | ", show_ci(r.gain), " | ", show_ci(r.relief), " | ", show_ci(r.commons), " |")
    end

    println(md, "\n## (d) a ring over five years (", PAIRS, " rings a seed, share 0.5): the commons' yearly draw a ring\n")
    println(md, "| reading | trace | draw a year, no restraint | draw a year, restraint | share cut | ring gains a year, no restraint | with restraint | stagings in five years with restraint |")
    println(md, "|---|---|---|---|---|---|---|---|")
    cuts = Dict{Bool,Any}()
    for second in (false, true), t in (0.1, 0.3, 0.5, 0.7, 0.9)
        r = ring_careers(seeds, base; trace = t, second)
        name = second ? "second" : "first"
        for (m, x) in (("draw_free", r.free), ("draw_restraint", r.held), ("cut", r.cut), ("gain_free", r.gain_free), ("gain_restraint", r.gain_held), ("stagings", r.acts))
            row("ring_career", :ring, base.share, t, "reading=$(name)", m, x)
        end
        t == 0.5 && (cuts[second] = r.cut)
        println(md, "| ", name, " | ", t, " | ", show_ci(r.free), " | ", show_ci(r.held), " | ", show_ci(r.cut), " | ", show_ci(r.gain_free), " | ", show_ci(r.gain_held), " | ", show_ci(r.acts), " |")
    end
    d1, d2 = all(untraced), ci(cuts[false])[2] >= 0.5
    at5 = ring_hazards(draws, base; part = 1 / 3, trace = 0.0)
    push!(verdicts, "(d) untraced accomplice " * (d1 ? "holds" : "MISSED") * ": the ring gains $(show_ci(at5.gain)) a staging at share 0.5, positive at $(count(untraced)) of $(length(untraced)) shares")
    push!(verdicts, "(d) restraint " * (d2 ? "holds" : "MISSED") * ": at tracing 0.5 it cuts the five-year draw by $(show_ci(cuts[false])) (second reading $(show_ci(cuts[true])))")

    println(md, "\n## (4) five years, stager broke, share 0.5: what a pair can spend (first build's question, measured again) (", PAIRS, " pairs a seed)\n")
    println(md, "| honest hazard rate a month | trace | justice | stager pair | honest averter | stager less honest | stager months barred |")
    println(md, "|---|---|---|---|---|---|---|")
    for rate in (0.1, 0.25, 0.5, 1.0), t in (0.1, 0.2, 0.3, 0.4, 0.5), justice in (false, true)
        r = careers(seeds, base; rate, trace = t, justice)
        for (m, x) in (("stager", r.stager), ("honest", r.honest), ("diff", r.diff), ("barred", r.barred))
            row("career", "stager_broke", base.share, t, "rate=$(rate);justice=$(justice)", m, x)
        end
        println(md, "| ", rate, " | ", t, " | ", justice, " | ", show_ci(r.stager), " | ", show_ci(r.honest), " | ", show_ci(r.diff), " | ", show_ci(r.barred), " |")
    end

    println(md, "\n## (5) the commons' spending a real hazard, share 0.5, averted with chance 0.5 under the reward\n")
    println(md, "| responsible | averted without reward | with | without | saved by the reward |\n|---|---|---|---|---|")
    for broke in (false, true), q0 in (0.0, 0.1, 0.2, 0.3, 0.5)
        r = commons_spending(draws, base; resp_broke = broke, q0, q1 = 0.5)
        for (m, x) in (("with", r.with), ("without", r.without), ("saved", r.saved))
            row("commons", broke ? "resp_broke" : "resp_solvent", base.share, "", "q0=$(q0)", m, x)
        end
        println(md, "| ", broke ? "broke" : "solvent", " | ", q0, " | ", show_ci(r.with), " | ", show_ci(r.without), " | ", show_ci(r.saved), " |")
    end
    println(md, "\nBroke responsible, saving by share of the reward (averted without reward 0.1):\n")
    for share in shares
        r = commons_spending(draws, AvertedParams(share = share); resp_broke = true, q0 = 0.1, q1 = 0.5)
        row("commons_share", "resp_broke", share, "", "q0=0.1", "saved", r.saved)
        println(md, "- share ", share, ": ", show_ci(r.saved))
    end

    text = String(take!(md))
    cut = findfirst("## (1)", text).start
    md = IOBuffer()
    print(md, text[1:cut-1], "## Verdicts\n\n", join(("- " * v for v in verdicts), "\n"), "\n\n", text[cut:end])
    mkpath(out)
    write(joinpath(out, "uw16h_averted.csv"), take!(csv))
    write(joinpath(out, "uw16h_averted.md"), take!(md))
    println("written to ", out)
end

abspath(PROGRAM_FILE) == @__FILE__() && main(ARGS)   # other studies include this file
