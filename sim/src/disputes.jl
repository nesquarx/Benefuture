# Disputes heard and settled (L96, L99; BACKPROPAGATION 8.53-e, 8.82, 8.289; probe P139), on their own in a small world. No rule is
# new: another model reads the harm again, and a panel of them where the two diverge; the price is what the hearing costs less the good
# predicted of it (L86), from the record of earlier disputes; unfounded ones past a pattern cost their hearing (`report_penalty`).
# A charge is collected first and corrected after, so disputing it delays nothing.

"""
    DisputeParams(; ...)

Governed thresholds (`sim/README.md`): `both_ways` whether a second reading may raise a charge as well as lower it, `priced`
whether a hearing has a price, `victims` whether those harmed may dispute too, `frivolous` the unfounded disputes after which
each costs its hearing, `advance` whether the commons advances the price of who cannot pay (no one goes unheard for want of
means), `panel` the readings in all where the first two diverge, `z` how far two readings must lie apart for that, `prior` the disputes the pool's record counts for.
"""
Base.@kwdef struct DisputeParams
    both_ways::Bool = true
    priced::Bool = true
    victims::Bool = true
    frivolous::Float64 = 5.0
    advance::Bool = true
    panel::Int = 5
    z::Float64 = 2.0
    prior::Float64 = 3.0
end

"""
    DisputeWorld(; ...)

The world of the probe, all judged: each of `people` is charged for a harm with chance `rate` a month. The harm is 1 on average;
a model reads it with error `noise`, and with chance `misread` blames someone who did nothing. People know their own case to
within `own`. A share `poor` cannot pay any price, a share `serial` disputes every charge. A hearing costs `hearing` a reading.
"""
Base.@kwdef struct DisputeWorld
    people::Int = 500
    months::Int = 120
    rate::Float64 = 0.04
    noise::Float64 = 0.2
    misread::Float64 = 0.1
    own::Float64 = 0.1
    poor::Float64 = 0.3
    serial::Float64 = 0.05
    hearing::Float64 = 0.15
end

"""
    run_disputes(seed; w = DisputeWorld(), p = DisputeParams(), hear = true) -> (cases, spent, advanced)

Every charge: who bore it, what was true, what was charged first and last, what was paid to dispute it, whether it was heard.
"""
function run_disputes(seed::Integer; w::DisputeWorld = DisputeWorld(), p::DisputeParams = DisputeParams(), hear::Bool = true)
    check(w.people >= 10 && w.noise > 0 && 0 <= w.misread < 1 && w.hearing >= 0 && p.z > 0 && p.prior > 0 && p.panel >= 3 && isodd(p.panel), "people, noise, hearing cost and thresholds in range")
    who, out, judge = (det_rng(seed, s) for s in (:dispute_people, :dispute_harm, :dispute_readings))
    poor, serial = rand(who, w.people) .< w.poor, rand(who, w.people) .< w.serial
    # the record a price is read from, the pool's and each disputer's (a person charged, or harmed: index people + i)
    n, founded, pool_n, pool_f, moved = zeros(2w.people), zeros(2w.people), 2.0, 1.0, 1.0
    cases = NamedTuple{(:who, :poor, :serial, :guilty, :truth, :first, :last, :paid, :heard, :price),Tuple{Int,Bool,Bool,Bool,Float64,Float64,Float64,Float64,Bool,Float64}}[]
    spent = advanced = 0.0
    for _ in 1:w.months, a in 1:w.people
        u, g, size, e1, k1, k2 = rand(out), rand(out), -det_log(1 - rand(out)), randn(out), randn(out), randn(out)
        v = rand(out, 1:w.people)
        r = [(randn(judge), rand(judge)) for _ in 1:max(p.panel, 5)]   # one reading each, drawn for every case so that arms stay paired
        u < w.rate || continue
        guilty = g >= w.misread
        size += 0.2
        truth = guilty ? size : 0.0
        charge = max(0.0, size + w.noise * e1)          # a misreading charges the harm in full to someone who did nothing
        last, paid, heard, asked = charge, 0.0, false, NaN
        for victim in (false, true)
            (hear && !heard && (!victim || p.victims)) || continue
            i = victim ? w.people + v : a
            b = victim ? v : a
            estimate = max(0.0, truth + w.own * (victim ? k2 : k1))
            share = (founded[i] + p.prior * pool_f / pool_n) / (n[i] + p.prior)
            price = p.priced ? max(0.0, 2w.hearing - share * moved / max(pool_f, 1.0)) : 0.0
            # victims are made whole from the charge, so a misread blame is not theirs to contest: they were harmed by someone
            gain = victim ? (guilty ? estimate - charge : 0.0) : charge - estimate
            (serial[b] && !victim) || gain > price + w.own || continue
            victim || (asked = price)
            poor[b] && price > 0 && !p.advance && continue
            heard = true
            # another model reads the case, and the rest of a panel where the two lie apart (`z` errors of a difference)
            reading(k) = max(0.0, (r[k][2] < w.misread ? size * !guilty : truth) + w.noise * r[k][1])
            readings = [charge, reading(1)]
            abs(readings[1] - readings[2]) > p.z * sqrt(2.0) * w.noise && append!(readings, (reading(k) for k in 2:p.panel-1))
            spent += w.hearing * (length(readings) - 1)
            new = length(readings) > 2 ? det_median(readings) : det_mean(readings)
            p.both_ways || (new = victim ? max(new, charge) : min(new, charge))
            right = victim ? new > charge + w.noise / 2 : new < charge - w.noise / 2
            unfounded = n[i] - founded[i] + !right
            fee = right ? 0.0 : price + report_penalty(round(Int, unfounded), p.frivolous; audit_cost = w.hearing * (length(readings) - 1))
            poor[b] ? (advanced += fee) : victim || (paid += fee)      # what the poor owe, the commons has advanced
            n[i] += 1; founded[i] += right; pool_n += 1; pool_f += right
            right && (moved += abs(new - charge))
            last = new
        end
        push!(cases, (who = a, poor = poor[a], serial = serial[a], guilty = guilty, truth = truth, first = charge, last = last, paid = paid, heard = heard, price = asked))
    end
    (cases = cases, spent = spent, advanced = advanced)
end
