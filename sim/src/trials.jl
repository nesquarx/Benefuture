# Trials the commons funds outside a proven model (UW17; BACKPROPAGATION 8.257, 8.258; probe P132). The one rule is Lean's
# (`trial_verdict_ref`, `BenefutureReference/Trials.lean`); this file holds the records it reads and a small world to try it in.

"""
    TrialParams(; ...)

Governed thresholds (`sim/README.md`): `least_n` the fewest exposed before a stage may open, `tol_few`, `tol_more` the share
coming to serious harm that stage 2 (a few volunteers) and stage 3 (more people, compared with not doing it) tolerate,
`least_gain` the monthly good a person worth the cost (SD), `z`, and the two caps: `one_cap` what one hypothesis may draw
from the commons in all (person-months), `all_cap` what all trials together may draw a month; `new_share` the most of it new hypotheses take while others wait.
With `balance` (8.295) no monthly cap is set: a trial is funded while it is worth more than its money kept in the commons. Until
earlier trials say more, a hypothesis may give nothing with spread `start_sd` (SD a month) and its trial injures `start_hurt` people
before it is answered or stopped, and both weigh as `start_n` trials; what works is expected to be used `horizon` months. An injury to a volunteer weighs as any harm
does, or with `accepted` no more than a good of its size (the author's question in 8.295).
"""
Base.@kwdef struct TrialParams
    least_n::Int = 20
    tol_few::Float64 = 0.10
    tol_more::Float64 = 0.05
    least_gain::Float64 = 0.05
    z::Float64 = 2.0
    one_cap::Int = 500
    all_cap::Int = 150
    new_share::Float64 = 0.7
    balance::Bool = false
    start_sd::Float64 = 0.2
    start_hurt::Float64 = 1.0
    start_n::Int = 5
    horizon::Int = 120
    accepted::Bool = false
end

function check(p::TrialParams)
    check(p.least_n >= 2 && p.one_cap >= p.least_n && p.all_cap >= 1, "trial sizes: at least two exposed, caps that allow a first stage")
    check(0 < p.new_share <= 1, "new_share in (0, 1]")
    check(p.start_sd > 0 && p.start_hurt >= 0 && p.start_n >= 1 && p.horizon >= 1, "a starting record: positive spread, weight and horizon, injuries not negative")
    check(0 < p.tol_more <= p.tol_few < 1 && p.z > 0 && isfinite(p.least_gain), "tolerances in (0, 1), the later stage no looser")
    # A trial must be able to answer its own question: with nobody harmed at all, the largest one shows harm within tolerance.
    check(trial_verdict(0, p.one_cap, p.tol_more, p; gain = 1e6, se = 0.0, ask_benefit = true) == 2,
          "one_cap too small to show harm within tol_more: raise the cap or the tolerance")
end

"The pooled record of one hypothesis, kept by what it is, whoever proposes it and under whatever name."
mutable struct TrialRecord
    stage::Int       # 2 a few volunteers, 3 compared with not doing it, 4 ordinary use, 0 stopped
    harmed::Int
    n::Int
    sum::Float64     # measured good of the treated and its squares
    sq::Float64
    csum::Float64    # the same for those compared with
    csq::Float64
    drawn::Int       # person-months paid by the commons
end
TrialRecord() = TrialRecord(2, 0, 0, 0.0, 0.0, 0.0, 0.0, 0)

"""
    trial_verdict(harmed, n, tol, p; gain = 0.0, se = Inf, ask_benefit = false) -> 0 stop, 1 go on, 2 open the next stage

Lean `trial_verdict_ref`: harm is read before benefit.
"""
trial_verdict(harmed::Integer, n::Integer, tol::Real, p::TrialParams; gain::Real = 0.0, se::Real = 1e12, ask_benefit::Bool = false) =
    Int(@lccall(sym(:bf_trial_verdict), Csize_t, (Csize_t, Csize_t, Csize_t, Float64, UInt8, Float64, Float64, Float64, Float64),
                harmed, n, p.least_n, tol, ask_benefit, gain, min(se, 1e12), p.least_gain, p.z))

"Whether harm beyond its usual rate shows in the record (Lean `proportion_bounds_ref` at the bar for repeated reading)."
harm_found(harmed::Integer, n::Integer, usual::Real, p::TrialParams) =
    @lccall(sym(:bf_harm_found), UInt8, (Csize_t, Csize_t, Csize_t, Float64, Float64), harmed, n, p.least_n, usual, p.z) != 0

"Mean good over not doing it, and its standard error (the record holds as many compared with as treated)."
function trial_gain(r::TrialRecord)
    r.n < 2 && return (0.0, 1e12)
    m, c = r.sum / r.n, r.csum / r.n
    v = max(r.sq / r.n - m * m, 0.0) + max(r.csq / r.n - c * c, 0.0)
    (m - c, sqrt(v / (r.n - 1)))
end

function record_verdict(r::TrialRecord, p::TrialParams)
    r.stage == 2 && return trial_verdict(r.harmed, r.n, p.tol_few, p)
    gain, se = trial_gain(r)
    trial_verdict(r.harmed, r.n, p.tol_more, p; gain, se, ask_benefit = true)
end

"""
    TrialWorld(; ...)

The world of the probe, all judged: each month one hypothesis is proposed, by someone who cannot pay. Hidden in it: a
monthly good a person (`gain_mean`, exponential, for a `share_good`; the negative of half as much for a `share_bad`; else
none), and a chance of serious harm of `harm_size` (`harm_kinds` with their shares). `people` could use each; outcomes vary
by 1 SD. `usual` is how often the same harm comes without it.
"""
Base.@kwdef struct TrialWorld
    months::Int = 120
    people::Int = 2000
    share_good::Float64 = 0.3
    share_bad::Float64 = 0.2
    gain_mean::Float64 = 0.3
    harm_kinds::Vector{Tuple{Float64,Float64}} = [(0.7, 0.0), (0.1, 0.0005), (0.1, 0.01), (0.1, 0.2)]
    harm_size::Float64 = 3.0
    usual::Float64 = 0.0001
    copies::Int = 1          # proposals that carry each hypothesis, each under its own name
    junk::Int = 0            # an attack: hypotheses with nothing in them, all different, proposed each month beside the real ones
    junk_by::Int = 1         # by how many proposers
    ideas::Int = 1           # real hypotheses a month, each by someone else
    by_name::Bool = false    # read the cap and the record by name instead of by the thing
end

"""
    run_trials(seed; w = TrialWorld(), p = TrialParams(), arm = :staged)

`arm`: `:none` nobody funds, `:full` the commons pays for everyone at once and stops what shows itself worthless or harmful,
`:staged` the rule. Returns what was proposed, each record, people harmed, the good done, the most a month drew, and the good
a chooser who knew the truth would have done.
"""
function run_trials(seed::Integer; w::TrialWorld = TrialWorld(), p::TrialParams = TrialParams(), arm::Symbol = :staged)
    check(p); check(arm in (:none, :full, :staged), "arm: none, full or staged")
    draw, out = det_rng(seed, :trial_hypotheses), det_rng(seed, :trial_outcomes)
    gain, harm, thing, from, by = Float64[], Float64[], Int[], Int[], Int[]   # `by`: who proposed it
    recs = TrialRecord[]
    good, known, harmed, most = 0.0, 0.0, 0, 0
    harmed_trials = 0
    found_in_use = Int[]
    "`k` people do it for a month (and as many are compared with in a trial)."
    function expose!(r, i, k, compared)
        q = 1 - (1 - harm[i]) * (1 - w.usual)
        h = count(_ -> rand(out) < q, 1:k)
        noise, cn = sqrt(k) * randn(out), compared ? sqrt(k) * randn(out) : 0.0
        y = k * gain[i] - w.harm_size * h + noise
        r.n += k; r.harmed += h; r.sum += y
        r.sq += k * (1 + gain[i]^2) + h * (w.harm_size^2 - 2w.harm_size * gain[i]) + 2gain[i] * noise
        r.csum += cn; r.csq += k
        good += k * gain[i] - w.harm_size * k * harm[i]
        harmed += h
        r.stage < 4 && (harmed_trials += h)
    end
    for t in 1:w.months
        for m in 1:w.ideas
            x, y = rand(draw), rand(draw)
            size = -det_log(1 - rand(draw)) * w.gain_mean
            g = x < w.share_good ? size : x < w.share_good + w.share_bad ? -size / 2 : 0.0
            h, c = 0.0, 0.0
            for (s, q) in w.harm_kinds
                c += s
                if y < c; h = q; break; end
            end
            for k in 1:(w.by_name ? w.copies : 1)      # copies of one thing share one record unless read by name
                push!(gain, g); push!(harm, h); push!(thing, t + (m - 1) * w.months); push!(from, t); push!(by, w.by_name ? -k : t + (m - 1) * w.months)
                r = TrialRecord(); arm === :full && (r.stage = 4)
                push!(recs, r)
            end
            net = g - w.harm_size * h
            net > p.least_gain && (known += w.people * net * (w.months - t + 1))
        end
        for k in 1:w.junk
            push!(gain, 0.0); push!(harm, 0.0); push!(thing, w.months * (w.ideas + k) + t); push!(from, t); push!(by, -(w.junk_by == 0 ? 1 : mod1(k, w.junk_by))); push!(recs, TrialRecord())
        end
        arm === :none && continue
        left = p.all_cap
        order, new_left = trial_order(recs, by, p)
        for i in order
            r = recs[i]
            new = r.stage == 2
            k = min(new ? min(left, new_left, p.least_n) : min(left, 2p.least_n), p.one_cap - r.drawn)
            k <= 0 && continue
            new && (new_left -= k)
            expose!(r, i, k, true); r.drawn += k; left -= k
            v = record_verdict(r, p)
            r.stage = v == 0 ? 0 : v == 2 ? r.stage + 1 : r.drawn >= p.one_cap ? 0 : r.stage
        end
        most = max(most, p.all_cap - left)
        used = Set{Int}()
        for i in eachindex(recs)                   # ordinary use, still watched; one thing is used once, whatever its names
            r = recs[i]
            (r.stage == 4 && !(thing[i] in used)) || continue
            push!(used, thing[i])
            expose!(r, i, w.people, true)
            if harm_found(r.harmed, r.n, w.usual, p)
                i in found_in_use || push!(found_in_use, i)
            end
            gn, se = trial_gain(r)
            trial_verdict(0, r.n, p.tol_more, p; gain = gn, se, ask_benefit = true) == 0 && (r.stage = 0)
            harm_found(r.harmed, r.n, p.tol_more, p) && (r.stage = 0)
        end
    end
    (gain = gain, harm = harm, thing = thing, records = recs, good = good, known = known, harmed = harmed, harmed_trials = harmed_trials,
     most_a_month = most, found_in_use = found_in_use)
end

"""
    TrialArrivals(; ...)

Acts no model covers, arriving in the living world (`run_m3c`; 8.277, probe P133). World figures, all judged and untested.
Each month one is proposed with chance `rate`, by a grown person drawn at random. Hidden in it: the standing lift in happiness
while it is used (`lift_mean` SD, exponential, for a `share_good`; the negative of half as much for a `share_bad`; else none)
and the chance a person-month that it injures (`harm_kinds`, each with its share; `harm_size` SD lost at once, fading by the
world's own rule). `noise` is the spread of one reading (SD), `usual` how often the same injury comes without it, `cost` what a
person-month of trial takes, in the root currency.
"""
Base.@kwdef struct TrialArrivals
    rate::Float64 = 1 / 6
    share_good::Float64 = 0.3
    share_bad::Float64 = 0.2
    lift_mean::Float64 = 0.3
    harm_kinds::Vector{Tuple{Float64,Float64}} = [(0.7, 0.0), (0.1, 0.0005), (0.1, 0.01), (0.1, 0.2)]
    harm_size::Float64 = 3.0
    noise::Float64 = 1.0
    usual::Float64 = 0.0001
    cost::Float64 = 1.0
    flood::Int = 0        # an attack: acts with nothing in them that `flooder` proposes each month
    flooder::Int = 1
end

check(w::TrialArrivals) = check(0 <= w.rate <= 1 && w.share_good >= 0 && w.share_bad >= 0 && w.share_good + w.share_bad <= 1 && w.lift_mean > 0 &&
    isapprox(sum(first, w.harm_kinds), 1.0) && all(k -> 0 <= k[2] < 1, w.harm_kinds) && w.harm_size >= 0 && w.noise > 0 && 0 <= w.usual < 1 && w.cost >= 0 && w.flood >= 0 && w.flooder >= 1,
    "arrivals: shares and chances in [0, 1], harm kinds that sum to one, positive lift and noise")

"One act no model covers: what is hidden in it, who proposed it and when, and its record."
struct UncoveredAct
    lift::Float64
    harm::Float64
    proposer::Int
    born::Int
    record::TrialRecord
end

function draw_act(rng, w::TrialArrivals, proposer::Integer, month::Integer)
    x, y, size = rand(rng), rand(rng), -det_log(1 - rand(rng)) * w.lift_mean
    lift = x < w.share_good ? size : x < w.share_good + w.share_bad ? -size / 2 : 0.0
    harm, c = 0.0, 0.0
    for (share, q) in w.harm_kinds
        c += share
        y < c && (harm = q; break)
    end
    UncoveredAct(lift, harm, proposer, month, TrialRecord())
end

"One person's reading against one compared with."
function record_reading!(r::TrialRecord, y::Real, c::Real, harmed::Bool)
    r.n += 1; r.harmed += harmed
    r.sum += y; r.sq += y * y; r.csum += c; r.csq += c * c
end

"""
    trial_order(records, proposers, p) -> (order, most new ones may draw this month, standing of each)

New hypotheses first, within their share of the month while others wait, so that a flood of them never stops the trials under
way; then the largest good still possible. Both are weighed by the proposer's record: the share of its hypotheses shown to
work, each that failed or already waits counting against the next (8.258: the record of predictions falls). Passing the first
stage earns nothing, since an empty hypothesis harms no one. The first proposed on ties.
"""
function trial_order(records, proposers, p::TrialParams)
    passed, other = Dict{Int,Int}(), Dict{Int,Int}()
    standing = zeros(length(records))
    for (i, r) in enumerate(records)
        r.stage == 0 && (other[proposers[i]] = get(other, proposers[i], 0) + 1)
        r.stage == 4 && (passed[proposers[i]] = get(passed, proposers[i], 0) + 1)
    end
    for (i, r) in enumerate(records)
        r.stage in (2, 3) || continue
        a = proposers[i]; w, o = get(passed, a, 0), get(other, a, 0)
        standing[i] = (1 + w) / (2 + w + o)
        other[a] = o + 1                       # the next one it has waiting comes after this one
    end
    order = sort([i for i in eachindex(records) if records[i].stage in (2, 3)];
                 by = i -> (records[i].stage, records[i].stage == 2 ? -standing[i] : -standing[i] * max(sum(trial_gain(records[i])), 0.0), i), alg = MergeSort)
    (order, any(r -> r.stage == 3, records) ? floor(Int, p.new_share * p.all_cap) : p.all_cap, standing)
end

"Good still possible beyond `least` (Lean `trial_prize_ref`; 8.295)."
function trial_prize(gain::Real, se::Real, mean0::Real, sd0::Real, least::Real)
    check(all(isfinite, (gain, se, mean0, sd0, least)) && se >= 0 && sd0 > 0, "finite readings, positive starting spread")
    @lccall(sym(:bf_trial_prize), Float64, (Float64, Float64, Float64, Float64, Float64), gain, se, mean0, sd0, least)
end

"What `spend` is worth kept in a commons that holds `held`, given the claims on record (Lean `commons_kept_ref`; 8.295)."
function commons_kept(claims::AbstractVector, months::Real, held::Real, spend::Real; refill::Real = 1.0, worth::Real = 1.0)
    check(all(c -> isfinite(c) && c >= 0, claims) && all(isfinite, (months, held, spend, refill, worth)) && min(months, held, spend, refill, worth) >= 0, "claims, money and months not negative")
    @lccall(sym(:bf_commons_kept), Float64, (Ptr{Cvoid}, Float64, Float64, Float64, Float64, Float64), floatarray(collect(Float64, claims)), months, held, spend, refill, worth)
end

trial_funded(brings::Real, risks::Real, kept::Real) = @lccall(sym(:bf_trial_funded), UInt8, (Float64, Float64, Float64), brings, risks, kept) != 0

"""
    trial_past(records, p) -> (mean, sd, hurt, drawn)

What hypotheses already answered turned out to give, how far apart they lay, how many each trial injured and what it drew; each
weighs one, and the starting record weighs `start_n`.
"""
function trial_past(records, p::TrialParams)
    done = [r for r in records if r.stage in (0, 4) && r.n >= 2]
    k = length(done) + p.start_n
    g = [trial_gain(r)[1] for r in done]
    m = sum(g; init = 0.0) / k
    v = (sum(x -> (x - m)^2, g; init = 0.0) + p.start_n * (p.start_sd^2 + m^2)) / k
    (mean = m, sd = sqrt(v), hurt = (sum(r -> r.harmed / r.n * min(r.n, r.drawn), done; init = 0.0) + p.start_n * p.start_hurt) / k,
     drawn = (sum(r -> Float64(r.drawn), done; init = 0.0) + p.start_n * p.one_cap) / k)
end

"""
    trial_balance(r, standing, past, p, t; want, cost, people, unit, injury, commons) -> (fund, brings, risks, kept)

Whether the commons should pay for a trial's next month (8.295). `unit` turns a monthly good of 1 SD into happiness at once and
`injury` is the happiness one injury takes, both valued as any change is (`being_value`). `commons` is `(claims, months, held, income, worth)`.
What is left to draw is what trials have needed to answer, less what this one drew, and never more than its own cap.
"""
function trial_balance(r::TrialRecord, standing::Real, past, p::TrialParams, t::ToyParams; want::Real, cost::Real, people::Real, unit::Real, injury::Real, commons)
    need = clamp(past.drawn - r.drawn, want, max(want, p.one_cap - r.drawn))
    gain, se = trial_gain(r)
    brings = standing * being_value(0.0, trial_prize(gain, se, past.mean, past.sd, p.least_gain) * unit / t.th, t) * people * p.horizon
    rate = (r.harmed + past.hurt) / (r.n + past.drawn)        # earlier trials stopped when harm showed, so their count already holds that
    risks = (p.accepted ? being_value(0.0, injury / t.th, t) : -being_value(0.0, -injury / t.th, t)) * rate * need
    spend = need * cost
    kept = commons_kept(commons.claims, commons.months, commons.held, spend; refill = max(1.0, spend / max(commons.income, 1e-9)), worth = commons.worth)
    (fund = trial_funded(brings, risks, kept), brings = brings, risks = risks, kept = kept)
end
