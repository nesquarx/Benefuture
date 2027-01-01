# Laws made and repealed (L104, L106, L157; BACKPROPAGATION 8.46, 8.287; probe P137), on their own in a small world. No rule is
# new: how binding a law is in a domain (none, recommended, mandatory) is a governed threshold (8.46), so making, loosening and
# repealing one is a threshold moved one step, tried in a share of the places for a limited time and adopted by
# `escape_accept`. A law may be mandatory only against harm beyond freedom's boundary (`fr_permissible`).

"""
    LawParams(; ...)

Governed thresholds (`sim/README.md`): `trial_months` how long a change is tried, `share` of the places that try it, `review`
months after its last change or review in which a standing law is tried one step weaker, in `review_share` of the places, `z`; `keep`: at a review the law stands unless the weaker
form is shown better (`true`), or lapses a step unless it is shown better than the weaker form (`false`).
"""
Base.@kwdef struct LawParams
    trial_months::Int = 24
    share::Float64 = 0.5
    review::Int = 60
    review_share::Float64 = 0.2
    z::Float64 = 2.0
    keep::Bool = true
end

"A domain of the probe: hazards a person-month, what one does (SD), what full care costs a person-month (SD), months it exists."
struct LawDomain
    rate::Float64
    size::Float64
    burden::Float64
    from::Int
    to::Int
end

"""
    LawWorld(; ...)

The world of the probe, all judged: `places` of `people` each; each domain's hazards arise everywhere, at a rate that differs
between places (`spread`). Care averts a hazard with chance `care[force]` (no law, recommended, mandatory) and costs in
proportion. One reading of a person-month varies by `noise` SD. `eager` is extra care while a law is being tried.
"""
Base.@kwdef struct LawWorld
    months::Int = 360
    places::Int = 20
    people::Int = 1000
    care::NTuple{3,Float64} = (0.3, 0.5, 0.85)
    spread::Float64 = 0.2
    noise::Float64 = 1.0
    eager::Float64 = 0.0
    domains::Vector{LawDomain} = [LawDomain(0.02, 3.0, 0.005, 1, 360),     # serious: worth a mandate
                                  LawDomain(0.02, 3.0, 0.005, 1, 360),
                                  LawDomain(0.02, 3.0, 0.005, 1, 150),     # serious, then gone
                                  LawDomain(0.02, 3.0, 0.005, 150, 360),   # serious, from then on
                                  LawDomain(0.05, 0.5, 0.005, 1, 360),     # mild: worth care, not beyond freedom's boundary
                                  LawDomain(0.02, 0.2, 0.02, 1, 360),      # trifling: care costs more than it saves
                                  LawDomain(0.0, 1.0, 0.01, 1, 360),       # nothing there: a law can only cost
                                  LawDomain(0.0, 1.0, 0.01, 1, 360)]
end

"What a person-month is worth in a domain under a law of `force` (true, hidden from the rule)."
law_value(d::LawDomain, care::Real, t::Integer) = -(d.from <= t <= d.to ? d.rate * d.size * (1 - care) : 0.0) - d.burden * care

"Whether harm of this size, done when care is not taken, is beyond freedom's boundary, so that care may be mandatory (L136)."
may_mandate(size::Real; lasting::Real = 1.0) = !fr_permissible(0.0, 0.0, size >= lasting ? size : 0.0, size < lasting ? size : 0.0, 0.0; confidence = 1.0)

"""
    run_laws(seed; w = LawWorld(), p = LawParams(), arm = :tried)

`arm`: `:none` no laws, `:all` every domain mandatory for good, `:tried` the rule, `:unreviewed` laws made by the rule and never
looked at again. Returns the value gained over no laws, the same for a chooser who knew the truth, and every change of law.
"""
function run_laws(seed::Integer; w::LawWorld = LawWorld(), p::LawParams = LawParams(), arm::Symbol = :tried)
    check(arm in (:none, :all, :tried, :unreviewed), "arm: none, all, tried or unreviewed")
    check(p.trial_months >= 2 && p.review >= 1 && p.z > 0 && 0 < p.share < 1 && 0 < p.review_share < 1 && w.places >= 4, "a trial of at least two months, at least four places")
    place, draw, out = (det_rng(seed, s) for s in (:law_places, :law_trials, :law_outcomes))
    nd = length(w.domains)
    local_rate = [1 + w.spread * (2rand(place) - 1) for _ in 1:w.places, _ in 1:nd]
    force = fill(arm === :all ? 3 : 1, nd)
    began, tried, decided = zeros(Int, nd), fill(0, nd), zeros(Int, nd)      # month the trial began, force on trial, last decision
    in_trial = falses(w.places, nd)
    reviewed = zeros(Int, nd)      # its own clock: trying a tighter form must not put the review off
    sum_trial = zeros(w.places, nd)
    seen_harm, seen_n = zeros(nd), zeros(Int, nd)
    log = NamedTuple{(:month, :domain, :from, :to),NTuple{4,Int}}[]
    gained = known = 0.0
    kept_at = zeros(Int, w.months, nd)
    few(x) = clamp(round(Int, x * w.places), 2, w.places - 2)
    for t in 1:w.months, (i, d) in enumerate(w.domains)
        # the month as it happens, and as it is measured
        on = d.from <= t <= d.to
        for q in 1:w.places
            f = began[i] > 0 && in_trial[q, i] ? tried[i] : force[i]
            c = w.care[f] + (began[i] > 0 && in_trial[q, i] && f > 1 ? w.eager * (1 - w.care[f]) : 0.0)
            μ = on ? w.people * d.rate * local_rate[q, i] * (1 - c) : 0.0
            hits = max(0.0, round(μ + sqrt(μ) * randn(out)))
            y = (-hits * d.size) / w.people - d.burden * c + w.noise * randn(out) / sqrt(w.people)
            gained += (law_value(d, c, t) - law_value(d, w.care[1], t)) / (w.places * nd)
            seen_harm[i] += hits * d.size; seen_n[i] += Int(hits)
            began[i] > 0 && (sum_trial[q, i] += y)
        end
        best = maximum(law_value(d, w.care[f], t) for f in 1:(may_mandate(d.size) ? 3 : 2))
        known += (best - law_value(d, w.care[1], t)) / nd
        kept_at[t, i] = force[i]
        arm in (:tried, :unreviewed) || continue
        if began[i] == 0
            # one step tighter while there is a case for it, one weaker once a standing law is due for review
            top = seen_n[i] > 0 && may_mandate(seen_harm[i] / seen_n[i]) ? 3 : 2
            due = arm === :tried && force[i] > 1 && t - reviewed[i] >= p.review
            next = due ? force[i] - 1 : force[i] < top && (decided[i] == 0 || t - decided[i] >= p.trial_months) ? force[i] + 1 : 0
            next == 0 && continue
            began[i], tried[i] = t, next
            in_trial[:, i] .= false; in_trial[randperm(draw, w.places)[1:few(due ? p.review_share : p.share)], i] .= true
            sum_trial[:, i] .= 0.0
        elseif t - began[i] >= p.trial_months
            months = t - began[i]
            a, b = sum_trial[in_trial[:, i], i] ./ months, sum_trial[.!in_trial[:, i], i] ./ months
            ma, mb = det_mean(a), det_mean(b)
            sa, sb = (sqrt(det_mean((x .- m) .^ 2) / (length(x) - 1)) for (x, m) in ((a, ma), (b, mb)))
            weaker = tried[i] < force[i]
            # what stands comes first and the other must beat it; at a review without `keep` the weaker form is what stands
            new = if weaker && !p.keep
                escape_accept([ma, mb], [sa, sb]; gains = max(mb - ma, 0.0), harms = max(ma - mb, 0.0), irreparable = 0, z = p.z) ? force[i] : tried[i]
            else
                escape_accept([mb, ma], [sb, sa]; gains = max(ma - mb, 0.0), harms = max(mb - ma, 0.0), irreparable = 0, z = p.z) ? tried[i] : force[i]
            end
            new != force[i] && push!(log, (month = t, domain = i, from = force[i], to = new))
            (weaker || new != force[i]) && (reviewed[i] = t)
            force[i] = new; decided[i] = t; began[i] = 0
        end
    end
    (gained = gained, known = known, log = log, force = force, force_at = kept_at)
end
