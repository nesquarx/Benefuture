# UW16 stage 2h (8.251, 8.255; probe P112): harm averted as a rule on its own, judged against the six predictions fixed in
# COORDINATION (UW16 stage 2h) before any code. Pairs of beings, 1,000 random hazards a seed, 32 seeds, z = 2.
# Usage: julia -t 1 --project=sim sim/battery/uw16h_averted.jl --seeds 1301:1332 --out sim/battery/results
#
# World figures, fixed before the first run and judged, none sourced (untested in `docs/CALIBRATION.md` terms): a hazard's
# chance is uniform on (0, 1); its harm is lognormal, median 20 and log-SD 1, in units of the domain's currency in which the
# audit costs 1; averting and staging each cost uniform (0, 1); a solvent being holds 1e9 and owes nothing, a broke one holds
# nothing and owes 1e9; an examination wrongly shows staging with chance 0.01 (`p_false_trace`); a hazard is averted by a
# stranger with chance 0.5 with the reward (`p_act` of the disasters) and 0.1 without it (swept).

using BenefutureSim
using BenefutureSim: det_rng, det_exp, det_mean, det_sum, escrow_split, accident_split, advap_reward, paired_effect,
                     averted_available
using Printf

const HAZARDS = 1000
const BIG = 1.0e9
const P_FALSE = 0.01
const CASES = (:both_solvent, :stager_broke, :averter_broke, :both_broke)

account(broke) = broke ? Account(1; balance = 0.0, owed = BIG) : Account(1; balance = BIG)

"The seed's hazards and draws, the same for every arm (common random numbers)."
function hazards(seed)
    r = det_rng(seed, :uw16h_hazard)
    map(1:HAZARDS) do _
        (chance = rand(r), harm = 20.0 * det_exp(randn(r)), avert_cost = rand(r), stage_cost = rand(r), trace = rand(r),
         act = rand(r), occurs = rand(r), falsely = rand(r))
    end
end

"""
One hazard between fresh accounts. Returns the pair's money (what it holds, less what a solvent being owes: a broke being's
obligation is never paid), the commons' spending, the reward, its parts and the revealer's reward.
"""
function one(h, p; stager_broke, averter_broke, staged, found)
    resp, avr, commons = account(stager_broke), account(averter_broke), [0.0]
    c = avert!(avr, resp, commons; domain = 1, chances = [h.chance], harms = [h.harm], known = 1, p)
    out = examine!(c, avr, resp, commons; staged = found, p)
    money(a, broke) = broke ? a.balance[1] : (a.balance[1] - BIG) - a.owed[1]
    pair = money(avr, averter_broke) - h.avert_cost
    staged && (pair += money(resp, stager_broke) - h.stage_cost)
    (pair = pair, commons = commons[1], reward = c.reward, claim = c, revealer = out.revealer,
     paid_by_resp = stager_broke ? resp.owed[1] - BIG + c.collected : -(money(resp, false)))
end

effect(x; direction = :up) = paired_effect(x; z = 2, direction)
ci(x) = (e = effect(x); (e.mean, e.mean - e.z * e.se, e.mean + e.z * e.se))
show_ci(x) = (m = ci(x); @sprintf("%.3f [%.3f, %.3f]", m...))

"Staged hazards: the pair's mean money and the commons' mean spending a hazard, per seed."
function staging(draws, p, case, trace)
    sb, ab = case in (:stager_broke, :both_broke), case in (:averter_broke, :both_broke)
    pair, commons, gang = Float64[], Float64[], Float64[]
    for hs in draws
        a, b, g = 0.0, 0.0, 0.0
        for h in hs
            r = one(h, p; stager_broke = sb, averter_broke = ab, staged = true, found = h.trace < trace)
            a += r.pair; b += r.commons
            x = one(h, p; stager_broke = sb, averter_broke = ab, staged = true, found = true)   # the pair's own accomplice reveals
            g += x.pair + x.revealer
        end
        push!(pair, a / HAZARDS); push!(commons, b / HAZARDS); push!(gang, g / HAZARDS)
    end
    (pair = pair, commons = commons, gang = gang)
end

# --- (1) real hazards: structural --------------------------------------------------------------

function structural(draws, p)
    bad = Dict(k => 0 for k in (:unpaid, :resp_above_harm, :own_paid, :duty_paid, :waiting_paid_more))
    n = 0
    for hs in draws, h in hs, sb in (false, true)
        n += 1
        r = one(h, p; stager_broke = sb, averter_broke = false, staged = false, found = false)
        want = averted_reward([h.chance], [h.harm], 1, p)
        got = r.claim.collected + r.claim.upfront + r.claim.held
        (abs(got - want) <= 1e-9 * (1 + want) && abs(r.pair + h.avert_cost - want) <= 1e-6) || (bad[:unpaid] += 1)
        (r.paid_by_resp <= h.harm) || (bad[:resp_above_harm] += 1)
        averted_reward([h.chance], [h.harm], 1, p; own = 1.0) == 0 || (bad[:own_paid] += 1)
        averted_reward([h.chance], [h.harm], 1, p; averter_duty = true) == 0 || (bad[:duty_paid] += 1)
        grown = averted_reward([h.chance, 1.0], [h.harm, 10h.harm], 1, p)
        grown == want || (bad[:waiting_paid_more] += 1)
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
        money += (avr.balance[1] - BIG) - avr.owed[1] - h.avert_cost - (staged ? h.stage_cost : 0.0)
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

# --- (5) real hazards: the commons with and without the reward ---------------------------------

"The commons' mean spending a real hazard, per seed, with the reward (`q1` averted) and without (`q0` averted)."
function commons_spending(draws, p; resp_broke, q0, q1)
    with, without = Float64[], Float64[]
    for hs in draws
        a, b = 0.0, 0.0
        for h in hs
            resp = account(resp_broke)
            repair = h.occurs < h.chance ? accident_split(h.harm, averted_available(resp.balance[1], resp.owed[1]))[2] : 0.0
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
    lo, hi = parse.(Int, split(opt("--seeds", "1301:1332"), ':'))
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
    println(md, "# Harm averted, the rule on its own (UW16 stage 2h, P112)\n\nCommit ", commit, "; seeds ", lo, " to ", hi, " (", length(seeds),
            "), ", HAZARDS, " hazards a seed; mean [interval at z = 2, t-inflated] over seeds; money a hazard in the domain's currency.\n")

    st = structural(draws, base)
    println(md, "## (1) real hazards: violations in ", st.n, " cases\n")
    for (k, v) in sort(collect(st.bad)); println(md, "- ", k, ": ", v); end

    verdicts = String[]
    push!(verdicts, "(1) " * (all(==(0), values(st.bad)) ? "holds" : "MISSED") * ": no violation in $(st.n) cases")
    traces, shares = collect(0.1:0.1:0.9), [0.1, 0.3, 0.5, 0.7, 0.9]
    verdict2, verdict3 = Tuple[], Tuple[]
    println(md, "\n## (2), (3), (6) staged hazards: the pair's money\n")
    for case in CASES
        println(md, "\n### ", case, "\n\n| share | ", join(("trace $(t)" for t in traces), " | "), " |")
        println(md, "|---", "|---"^length(traces), "|")
        for share in shares
            p = AvertedParams(share = share)
            cells = String[]
            for t in traces
                r = staging(draws, p, case, t)
                row("staging", case, share, t, "", "pair", r.pair); row("staging", case, share, t, "", "commons", r.commons)
                row("staging", case, share, t, "", "gang_self_reveal", r.gang)
                m, l, u = ci(r.pair)
                push!(cells, @sprintf("%.2f [%.2f, %.2f]", m, l, u))
                case === :both_solvent && push!(verdict2, (share, t, m, l, u))
                case === :stager_broke && push!(verdict3, (share, t, m, l, u))
            end
            println(md, "| ", share, " | ", join(cells, " | "), " |")
        end
    end
    println(md, "\n(2) cells where the solvent pair does not lose (interval upper end at or above 0): ", count(v -> v[5] >= 0, verdict2), " of ", length(verdict2))
    under = filter(v -> v[2] < 0.5 - 1e-9, verdict3); over = filter(v -> v[2] >= 0.5 - 1e-9, verdict3)
    println(md, "(3) under half found: pays (lower end above 0) in ", count(v -> v[4] > 0, under), " of ", length(under),
            "; at or above half: does not pay (upper end at or below 0) in ", count(v -> v[5] <= 0, over), " of ", length(over))
    println(md, "\n(3) misses:\n")
    for v in under; v[4] > 0 || println(md, @sprintf("- share %.1f, trace %.1f: %.3f [%.3f, %.3f]", v...)); end
    for v in over; v[5] <= 0 || println(md, @sprintf("- share %.1f, trace %.1f: %.3f [%.3f, %.3f]", v...)); end

    println(md, "\n### Break-even chance of tracing, stager broke (bisection, mean over seeds)\n")
    for share in shares
        p = AvertedParams(share = share)
        a, b = 0.0, 1.0
        for _ in 1:10
            mid = (a + b) / 2
            det_mean(staging(draws, p, :stager_broke, mid).pair) > 0 ? (a = mid) : (b = mid)
        end
        println(md, "- share ", share, ": ", @sprintf("%.3f", (a + b) / 2))
    end

    println(md, "\n### Commons spending a staged hazard, and the gang that reveals itself (share 0.5)\n")
    println(md, "| case | trace | commons | gang of pair and accomplice revealer |\n|---|---|---|---|")
    for case in CASES, t in (0.1, 0.5, 0.9)
        r = staging(draws, base, case, t)
        println(md, "| ", case, " | ", t, " | ", show_ci(r.commons), " | ", show_ci(r.gang), " |")
    end

    push!(verdicts, "(2) " * (all(v -> v[5] < 0, verdict2) ? "holds" : "MISSED") * ": $(count(v -> v[5] < 0, verdict2)) of $(length(verdict2)) cells lose")
    push!(verdicts, "(3) " * (all(v -> v[4] > 0, under) && all(v -> v[5] <= 0, over) ? "holds" : "MISSED") *
          ": pays in $(count(v -> v[4] > 0, under)) of $(length(under)) cells under half found, does not in $(count(v -> v[5] <= 0, over)) of $(length(over)) at or above")
    wins = Bool[]
    println(md, "\n## (4) five years, stager broke, share 0.5: money a pair (", PAIRS, " pairs a seed)\n")
    println(md, "| honest hazard rate a month | trace | justice | stager pair | honest averter | stager less honest | stager months barred |")
    println(md, "|---|---|---|---|---|---|---|")
    for rate in (0.1, 0.25, 0.5, 1.0), t in (0.1, 0.2, 0.3, 0.4, 0.5), justice in (false, true)
        r = careers(seeds, base; rate, trace = t, justice)
        justice && t == 0.5 && push!(wins, ci(r.diff)[3] < 0)
        for (m, x) in (("stager", r.stager), ("honest", r.honest), ("diff", r.diff), ("barred", r.barred))
            row("career", "stager_broke", base.share, t, "rate=$(rate);justice=$(justice)", m, x)
        end
        println(md, "| ", rate, " | ", t, " | ", justice, " | ", show_ci(r.stager), " | ", show_ci(r.honest), " | ", show_ci(r.diff), " | ", show_ci(r.barred), " |")
    end

    push!(verdicts, "(4) " * (all(wins) ? "holds" : "MISSED") * ": at tracing 0.5 the stager nets less at $(count(wins)) of $(length(wins)) rates of real hazards")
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

    solvent = commons_spending(draws, base; resp_broke = false, q0 = 0.1, q1 = 0.5)
    broke = commons_spending(draws, base; resp_broke = true, q0 = 0.1, q1 = 0.5)
    push!(verdicts, "(5) " * (ci(solvent.saved)[2] > 0 && ci(broke.saved)[2] > 0 ? "holds" : "MISSED") *
          " (without-reward averting 0.1): saved $(show_ci(broke.saved)) with a broke responsible, $(show_ci(solvent.saved)) with a solvent one")
    six = staging(draws, base, :both_broke, 0.5)
    push!(verdicts, "(6) reported: both broke, tracing 0.5, share 0.5: pair $(show_ci(six.pair)), commons $(show_ci(six.commons)) a staged hazard")
    text = String(take!(md))
    cut = findfirst("## (1)", text).start
    md = IOBuffer()
    print(md, text[1:cut-1], "## Verdicts\n\n", join(("- " * v for v in verdicts), "\n"), "\n\n", text[cut:end])
    mkpath(out)
    write(joinpath(out, "uw16h_averted.csv"), take!(csv))
    write(joinpath(out, "uw16h_averted.md"), take!(md))
    println("written to ", out)
end

main(ARGS)
