# Trials the commons funds outside a proven model (UW17; BACKPROPAGATION 8.257, 8.258; probe P132). The one rule is Lean's
# (`trial_verdict_ref`, `BenefutureReference/Trials.lean`); this file holds the records it reads and a small world to try it in.

"""
    TrialParams(; ...)

Governed thresholds (`sim/README.md`): `least_n` the fewest exposed before a stage may open, `tol_few`, `tol_more` the share
coming to serious harm that stage 2 (a few volunteers) and stage 3 (more people, compared with not doing it) tolerate,
`least_gain` the monthly good a person worth the cost (SD), `z`, and the two caps: `one_cap` what one hypothesis may draw
from the commons in all (person-months), `all_cap` what all trials together may draw a month.
"""
Base.@kwdef struct TrialParams
    least_n::Int = 20
    tol_few::Float64 = 0.10
    tol_more::Float64 = 0.05
    least_gain::Float64 = 0.05
    z::Float64 = 2.0
    one_cap::Int = 500
    all_cap::Int = 150
end

function check(p::TrialParams)
    check(p.least_n >= 2 && p.one_cap >= p.least_n && p.all_cap >= 1, "trial sizes: at least two exposed, caps that allow a first stage")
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
    gain, harm, thing, from = Float64[], Float64[], Int[], Int[]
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
        x, y = rand(draw), rand(draw)
        size = -det_log(1 - rand(draw)) * w.gain_mean
        g = x < w.share_good ? size : x < w.share_good + w.share_bad ? -size / 2 : 0.0
        h, c = 0.0, 0.0
        for (s, q) in w.harm_kinds
            c += s
            if y < c; h = q; break; end
        end
        for k in 1:(w.by_name ? w.copies : 1)      # copies of one thing share one record unless read by name
            push!(gain, g); push!(harm, h); push!(thing, t); push!(from, t)
            r = TrialRecord(); arm === :full && (r.stage = 4)
            push!(recs, r)
        end
        net = g - w.harm_size * h
        net > p.least_gain && (known += w.people * net * (w.months - t + 1))
        arm === :none && continue
        left = p.all_cap
        for i in trial_order(recs)   # what would be learned for the resource decides, never who asks
            r = recs[i]
            k = min(left, r.stage == 2 ? p.least_n : 2p.least_n, p.one_cap - r.drawn)
            k <= 0 && continue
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
end

check(w::TrialArrivals) = check(0 <= w.rate <= 1 && w.share_good >= 0 && w.share_bad >= 0 && w.share_good + w.share_bad <= 1 && w.lift_mean > 0 &&
    isapprox(sum(first, w.harm_kinds), 1.0) && all(k -> 0 <= k[2] < 1, w.harm_kinds) && w.harm_size >= 0 && w.noise > 0 && 0 <= w.usual < 1 && w.cost >= 0,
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

"The order of funding: each new hypothesis's few volunteers, then the largest good still possible; the first proposed on ties."
trial_order(records) = sort([i for i in eachindex(records) if records[i].stage in (2, 3)];
                            by = i -> (records[i].stage == 2 ? -Inf : -sum(trial_gain(records[i])), i), alg = MergeSort)
