# Disasters as they are (UW15 stage 1; BACKPROPAGATION 8.152, 8.193, 8.230 C4, C5, E1; 8.237 S9, S14; probe P102).
# A community by the month. Local hazards and rare catastrophes strike at sourced rates, whatever anyone does: the events are
# drawn first, and warnings and actions only change what each one does. They kill, injure and take supply, never
# understanding. A warning that reaches someone who acts softens them. A guardian under contract whose warning is on record and
# who did nothing owes the share of the measured harm that acting would have averted (`responsibility_factor_ref`); everyone
# else owes nothing, and repair is paid from the commons. A module on its own; not yet wired into the whole world.
# Figures and their sources: `docs/CALIBRATION.md` section 12.

"""
    DisasterParams(; people = 120, months = 120, ...)

The world and the governed figures of disasters in one community. Losses of happiness are in thresholds of significance
(one starting standard deviation), supply in person-months of normal use.

World (rates and sizes):
- `local_rate` 0.0575 local hazards a month: 6.9% of people a year are touched (World Risk Poll 2024: 30% in five years),
  each event touching `local_share` 0.1.
- `catastrophe_rate` 0.01 / 12 a month (a pandemic of COVID's intensity returns in 129 years, Marani et al. 2021), touching
  `catastrophe_share` 0.5.
- `local_loss` 0.1 and `catastrophe_loss` 0.5: median happiness lost by someone touched. The size of an event is Pareto
  (`size_α` 2, median 1), its spread across people log-normal (`size_cv` 1); both capped at `size_cap` 20 medians (8.193).
- `local_death`, `catastrophe_death`: chance that a touched person dies, at the mean size.
- `injured_per_death` 2.6; `injury_loss` 0.9; `lasting_share` of injuries do not heal and keep `lasting_keep` of the loss.
- `keep`: share of a passing loss left after a month (it halves every 4.5 months, 8.116).
- `local_supply`, `catastrophe_supply`: median share of a touched person's supply lost, for `local_months` or
  `catastrophe_months`.
- `fixed`: catastrophes at set months, `(month, share, median loss)`, for stress tests (`stress_disasters`).

World (warnings and acting):
- `p_timely` 0.7: a warning comes in time. `false_share` 0.6: share of warnings that are false.
- `record_miss` 0.02: the delivery of a warning goes unrecorded.
- `diligence` 0.95: a guardian warned acts. `p_act` 0.5: people without a guardian act.
- `cut_death`, `cut_injury` 0.6, `cut_loss` 0.2: what acting removes. `act_cost` 0.05 person-months of supply a person.
- `measure_σ` 0.1: relative error of the measured harm.

Contracts and values:
- `guardians`: per domain, the agent bound to act (0: none).
- `unreachable`: agents that have arranged not to receive warnings. They cannot act; they should have known (L116).
- `level_u`, `level_h`, `growth`, `window`, `life_scale`: the foreclosed future of a life (`life_value`).
- `basics`, `repair_ratio` (supply drawn to repair a unit of supply lost).
"""
Base.@kwdef struct DisasterParams
    people::Int = 120
    months::Int = 120
    local_rate::Float64 = 0.0575
    local_share::Float64 = 0.1
    catastrophe_rate::Float64 = 0.01 / 12
    catastrophe_share::Float64 = 0.5
    local_loss::Float64 = 0.1
    catastrophe_loss::Float64 = 0.5
    size_α::Float64 = 2.0
    size_cap::Float64 = 20.0
    size_cv::Float64 = 1.0
    local_death::Float64 = 1.3e-4
    catastrophe_death::Float64 = 3.8e-3
    injured_per_death::Float64 = 2.6
    injury_loss::Float64 = 0.9
    lasting_share::Float64 = 0.2
    lasting_keep::Float64 = 0.6
    keep::Float64 = det_pow(0.5, 1 / 4.5)
    local_supply::Float64 = 0.2
    catastrophe_supply::Float64 = 0.4
    local_months::Int = 3
    catastrophe_months::Int = 12
    supply_cap::Float64 = 0.95
    fixed::Vector{NTuple{3,Float64}} = NTuple{3,Float64}[]
    p_timely::Float64 = 0.7
    false_share::Float64 = 0.6
    record_miss::Float64 = 0.02
    diligence::Float64 = 0.95
    p_act::Float64 = 0.5
    cut_death::Float64 = 0.6
    cut_injury::Float64 = 0.6
    cut_loss::Float64 = 0.2
    act_cost::Float64 = 0.05
    measure_σ::Float64 = 0.1
    guardians::Vector{Int} = [1, 2, 3, 4]
    unreachable::Vector{Int} = Int[]
    level_u::Float64 = 5.0
    level_h::Float64 = 5.0
    growth::Float64 = 0.1
    window::Float64 = 100.0
    life_scale::Float64 = 20.0
    basics::Float64 = 0.81
    repair_ratio::Float64 = 1.0
end

"""
    stress_disasters(; kw...)

The stress world kept for tests: three catastrophes a decade (months 24, 66 and 96, the shares and sizes of the long-horizon
battery: 20, 25 and 18 points there, in standard deviations of ten points here) and no random catastrophe. Everything else as `DisasterParams(; kw...)`.
"""
stress_disasters(; kw...) = DisasterParams(; catastrophe_rate = 0.0,
                                           fixed = [(24.0, 0.4, 2.0), (66.0, 0.5, 2.5), (96.0, 0.35, 1.8)], kw...)

"One event, with every draw of chance it will ever need, so warnings and actions cannot change which events happen."
struct DisasterEvent
    month::Int
    catastrophe::Bool
    domain::Int
    hit::Vector{Bool}
    loss::Vector{Float64}       # happiness a touched person loses if nobody acts
    relative::Vector{Float64}   # each person's size against the mean size: scales the chance of death and injury
    supply::Float64             # share of the community's supply lost if nobody acts
    supply_months::Int
    die::Vector{Float64}        # one uniform a person each: death, injury, lasting injury
    hurt::Vector{Float64}
    last::Vector{Float64}
    warn::Float64
    record::Float64
    act::Float64
    error::Float64              # standard normal error of the measured harm
end

"mean of a Pareto draw of median 1 capped at `cap` (`pareto_median1`)"
function pareto_mean(α, cap)
    m = det_pow(2.0, -1 / α)
    α == 1 ? m + m * det_log(cap / m) : m + det_pow(m, α) * (det_pow(m, 1 - α) - det_pow(cap, 1 - α)) / (α - 1)
end

function disaster_event(p::DisasterParams, seed, month, catastrophe, fixed_share, fixed_loss)
    n = p.people
    rng = det_rng(seed, :disaster_event, month, catastrophe)
    fate = det_rng(seed, :disaster_fate, month, catastrophe)
    warn = det_rng(seed, :disaster_warning, month, catastrophe)
    fixed = fixed_loss > 0
    share = fixed ? fixed_share : catastrophe ? p.catastrophe_share : p.local_share
    median_loss = fixed ? fixed_loss : catastrophe ? p.catastrophe_loss : p.local_loss
    domain = 1 + floor(Int, rand(rng) * length(p.guardians))
    hit = rand(rng, n) .< share
    size = fixed ? 1.0 : pareto_median1(rng, p.size_α, p.size_cap)
    scatter = lognormal_mean1(rng, p.size_cv, n)
    each = min.(p.size_cap, size .* scatter)
    relative = each ./ (fixed ? 1.0 : pareto_mean(p.size_α, p.size_cap))
    of_supply = min(p.supply_cap, (catastrophe ? p.catastrophe_supply : p.local_supply) * size)
    DisasterEvent(month, catastrophe, domain, hit, median_loss .* each, relative, share * of_supply,
                  catastrophe ? p.catastrophe_months : p.local_months,
                  [rand(fate) for _ in 1:n], [rand(fate) for _ in 1:n], [rand(fate) for _ in 1:n],
                  rand(warn), rand(warn), rand(warn), randn(det_rng(seed, :disaster_measure, month, catastrophe)))
end

"""
    disaster_events(p; seed) -> Vector{DisasterEvent}

Every event of the run, in order. Each has its own random stream, so the same seed gives the same events whatever is done
about them, and a stress world keeps the local hazards of the sourced one.
"""
function disaster_events(p::DisasterParams; seed::Integer)
    disaster_check(p)
    ev = DisasterEvent[]
    occurs = det_rng(seed, :disaster_occurs)
    for t in 1:p.months
        a, b = rand(occurs), rand(occurs)
        a < p.local_rate && push!(ev, disaster_event(p, seed, t, false, 0.0, 0.0))
        at = findfirst(f -> Int(f[1]) == t, p.fixed)
        if at !== nothing
            push!(ev, disaster_event(p, seed, t, true, p.fixed[at][2], p.fixed[at][3]))
        elseif b < p.catastrophe_rate
            push!(ev, disaster_event(p, seed, t, true, 0.0, 0.0))
        end
    end
    ev
end

function disaster_check(p::DisasterParams)
    shares = (p.local_share, p.catastrophe_share, p.local_death, p.catastrophe_death, p.lasting_share, p.lasting_keep, p.keep,
              p.p_timely, p.record_miss, p.diligence, p.p_act, p.cut_death, p.cut_injury, p.cut_loss, p.supply_cap)
    sizes = (p.local_rate, p.catastrophe_rate, p.local_loss, p.catastrophe_loss, p.size_cv, p.injured_per_death, p.injury_loss,
             p.local_supply, p.catastrophe_supply, p.act_cost, p.measure_σ, p.level_u, p.level_h, p.growth, p.window,
             p.life_scale, p.repair_ratio)
    check(p.people >= 1 && p.months >= 1 && p.local_months >= 1 && p.catastrophe_months >= 1, "positive people and months")
    check(all(x -> isfinite(x) && 0 <= x <= 1, shares), "shares and chances in [0, 1]")
    check(all(x -> isfinite(x) && x >= 0, sizes), "rates, sizes and values finite and non-negative")
    check(isfinite(p.false_share) && 0 <= p.false_share < 1, "false_share in [0, 1)")
    check(isfinite(p.size_α) && p.size_α > 0 && p.size_cap >= 1 && 0 < p.basics <= 1, "exponent positive, cap at least 1, basics in (0, 1]")
    check(!isempty(p.guardians) && all(>=(0), p.guardians), "one guardian or 0 per domain")
    check(all(f -> 1 <= f[1] <= p.months && 0 <= f[2] <= 1 && f[3] > 0, p.fixed), "fixed catastrophes inside the run, share in [0, 1]")
end

"`p` with some figures replaced"
with_disasters(p::DisasterParams; kw...) = DisasterParams(; (f => getfield(p, f) for f in fieldnames(DisasterParams))..., kw...)

"""
    disaster_response(p, e, g; warnings = true, acting = :world, diligence = p.diligence) -> (warned, recorded, acted)

Whether a warning of event `e` came in time, is on record, and was acted on by guardian `g` (0: nobody is bound, so people act
with `p_act`). A guardian unreachable by its own arrangement does not act, and the warning sent to it stays on record.
"""
function disaster_response(p::DisasterParams, e::DisasterEvent, g::Integer; warnings::Bool = true, acting::Symbol = :world,
                           diligence::Real = p.diligence)
    warned = warnings && e.warn < p.p_timely
    recorded = warned && e.record >= p.record_miss
    acted = warned && !(g > 0 && g in p.unreachable) && (acting == :always || (acting == :world && e.act < (g > 0 ? diligence : p.p_act)))
    (warned = warned, recorded = recorded, acted = acted)
end

# --- What one event does -------------------------------------------------------------------------------------------------

"value of the lives of `n` people lost (`life_value` of each one's foreclosed future)"
function lives_value(p::DisasterParams, n::Real)
    f = foreclosed(p.level_u, p.level_h; growth_u = p.growth, growth_h = p.growth, window = p.window)
    -n * life_value(f, false; scale = p.life_scale)
end

"value of happiness lost, person by person (`plan_value` against not acting; no understanding changes)"
happiness_value(loss::Vector{Float64}) = -plan_value(ToyPlan(zeros(length(loss)), -loss), ToyParams())

"value lost to the community by losing `share` of its supply for `months`"
supply_value(p::DisasterParams, share, months, alive) =
    share <= 0 ? 0.0 : months * alive * month_harm(1 - min(share, 1.0); basics = p.basics)

death_chance(p::DisasterParams, e::DisasterEvent, i) =
    min(1.0, (e.catastrophe ? p.catastrophe_death : p.local_death) * e.relative[i])

"""
    averted_share(p, e, alive) -> share

The share of the event's expected harm that acting on a warning would have averted: the counterfactual factor of 8.152. It
uses the sourced cuts and the chances of death and injury, not the luck of who did die.
"""
function averted_share(p::DisasterParams, e::DisasterEvent, alive::AbstractVector{Bool})
    function expected(cd, ci, cl)
        value, dead = 0.0, 0.0
        for i in eachindex(e.hit)
            e.hit[i] && alive[i] || continue
            die = death_chance(p, e, i) * (1 - cd)
            injured = min(1 - die, p.injured_per_death * death_chance(p, e, i) * (1 - ci))
            loss = e.loss[i] * (1 - cl)
            dead += die
            value += (1 - injured) * happiness_value([loss]) + injured * happiness_value([loss + p.injury_loss])
        end
        value + lives_value(p, dead) + supply_value(p, e.supply * (1 - cl), e.supply_months, count(alive))
    end
    without = expected(0.0, 0.0, 0.0)
    without <= 0 ? 0.0 : clamp(1 - expected(p.cut_death, p.cut_injury, p.cut_loss) / without, 0.0, 1.0)
end

"""
    disaster_strike(p, e, alive; acted) -> (dead, injured, lasting, loss, supply, harm)

What the event does to the people alive, if someone did (`acted`) or did not act on a warning: who dies, who is injured, whose
injury does not heal, the happiness each survivor loses at once, the share of supply lost, and the value of the harm.
Understanding is not touched.
"""
function disaster_strike(p::DisasterParams, e::DisasterEvent, alive::AbstractVector{Bool}; acted::Bool)
    check(length(alive) == length(e.hit) == p.people, "one entry a person")
    cd, ci, cl = acted ? (p.cut_death, p.cut_injury, p.cut_loss) : (0.0, 0.0, 0.0)
    dead, injured, lasting, loss = falses(p.people), falses(p.people), falses(p.people), zeros(p.people)
    lost_by_dead = zeros(p.people)
    for i in 1:p.people
        e.hit[i] && alive[i] || continue
        if e.die[i] < death_chance(p, e, i) * (1 - cd)
            dead[i] = true
            lost_by_dead[i] = e.loss[i] * (1 - cl)     # also valued, so that no death counts for less than surviving it
            continue
        end
        injured[i] = e.hurt[i] < p.injured_per_death * death_chance(p, e, i) * (1 - ci)
        lasting[i] = injured[i] && e.last[i] < p.lasting_share
        loss[i] = e.loss[i] * (1 - cl) + (injured[i] ? p.injury_loss : 0.0)
    end
    supply = e.supply * (1 - cl)
    lost = loss .+ lost_by_dead
    lives_and_supply = lives_value(p, count(dead)) + supply_value(p, supply, e.supply_months, count(alive))
    harm = happiness_value(lost) + lives_and_supply
    (dead = dead, injured = injured, lasting = lasting, loss = loss, supply = supply, harm = harm, lost = lost,
     lives_and_supply = lives_and_supply)
end

"""
    disaster_bill(recorded, duty, acted, share, measured) -> value owed

A guardian who had a duty, whose warning is on record and who did nothing owes `share` of the `measured` harm, without cap
(8.193): `responsibility_factor_ref` for an omission with `share` as the counterfactual factor. Without a warning on record
nothing could be shown to be averted, so that factor is 0 and so is the bill; without a duty the rule gives nothing. Acted:
nothing.
"""
function disaster_bill(recorded::Bool, duty::Bool, acted::Bool, share::Real, measured::Real)
    check(isfinite(measured) && measured >= 0, "measured harm non-negative")
    acted && return 0.0
    measured * responsibility_factor(false, recorded, duty, recorded ? share : 0.0)
end

"""
    disaster_claim(p, e, alive, o; says_warned = o.recorded, claimed_averted = 0.0) -> (bill, credit, paid)

What a guardian is owed or owes after event `e`, whatever it claims. Only the warning system's record says whether it was
warned (8.159: demonstrated knowledge or recorded exposure); averted harm is no output, so claiming it earns nothing; the cost
of acting is paid from the commons only against a recorded warning.
"""
function disaster_claim(p::DisasterParams, e::DisasterEvent, alive, o; says_warned::Bool = o.recorded, claimed_averted::Real = 0.0)
    check(isfinite(claimed_averted), "a finite claim")
    duty = p.guardians[e.domain] > 0
    bill = disaster_bill(o.recorded, duty, o.acted, averted_share(p, e, alive), o.measured)
    paid = o.acted && o.recorded ? p.act_cost * count(e.hit .& alive) : 0.0
    (bill = bill, credit = 0.0, paid = paid)
end

"""
    run_disasters(p = DisasterParams(); seed, warnings = true, acting = :world, events = disaster_events(p; seed))

A run of the community. `warnings = false`: no warning system. `acting`: `:world` (guardians act with `diligence`, people
without one with `p_act`), `:always` or `:never`. Every arm of a seed meets the same events. Returns the totals, one record per
event, and the supply losses in the shape `sim/src/supply.jl` reads (share of supply, months it lasts), with their months.
"""
function run_disasters(p::DisasterParams = DisasterParams(); seed::Integer, warnings::Bool = true, acting::Symbol = :world,
                       events::Vector{DisasterEvent} = disaster_events(p; seed))
    check(acting in (:world, :always, :never), "acting is :world, :always or :never")
    disaster_check(p)
    n = p.people
    alive = trues(n)
    u = fill(p.level_u, n)                       # nothing below ever writes to it
    passing, permanent = zeros(n), zeros(n)
    repair = zeros(p.months + max(p.local_months, p.catastrophe_months))
    records = NamedTuple[]
    false_rng = det_rng(seed, :disaster_false_warning)
    false_rate = (p.local_rate + p.catastrophe_rate) * p.p_timely * p.false_share / (1 - p.false_share)
    deaths = injuries = lasting = false_warnings = 0
    happiness_months = happiness_at_once = supply_lost = harm = billed = acting_cost = 0.0
    k = 1
    for t in 1:p.months
        passing .*= p.keep
        while k <= length(events) && events[k].month == t
            e = events[k]
            k += 1
            g = p.guardians[e.domain]
            (warned, recorded, acted) = disaster_response(p, e, g; warnings, acting)
            before = copy(alive)
            o = disaster_strike(p, e, alive; acted)
            measured = max(0.0, o.harm * (1 + p.measure_σ * e.error))
            share = averted_share(p, e, before)
            bill = disaster_bill(recorded, g > 0, acted, share, measured)
            cost = acted ? p.act_cost * count(e.hit .& before) : 0.0
            for i in 1:n
                o.dead[i] && (alive[i] = false; passing[i] = 0.0; permanent[i] = 0.0)
                (o.dead[i] || o.loss[i] == 0) && continue
                kept = o.lasting[i] ? p.lasting_keep * p.injury_loss : 0.0
                permanent[i] += kept
                passing[i] += o.loss[i] - kept
            end
            lost = o.supply * count(before) * e.supply_months
            for m in t:(t + e.supply_months - 1)
                repair[m] += p.repair_ratio * lost / e.supply_months
            end
            deaths += count(o.dead); injuries += count(o.injured); lasting += count(o.lasting)
            happiness_at_once += det_sum(o.loss); supply_lost += lost; harm += o.harm; billed += bill; acting_cost += cost
            push!(records, (month = t, catastrophe = e.catastrophe, domain = e.domain, guardian = g, warned = warned,
                            recorded = recorded, acted = acted, deaths = count(o.dead), injured = count(o.injured),
                            harm = o.harm, measured = measured, share = share, bill = bill, cost = cost,
                            supply = o.supply, supply_months = e.supply_months))
        end
        if warnings && rand(false_rng) < false_rate
            false_warnings += 1
            rand(false_rng) < p.diligence && acting != :never && (acting_cost += p.act_cost * p.local_share * count(alive))
        end
        happiness_months += det_sum(passing) + det_sum(permanent)
    end
    (events = length(records), catastrophes = count(r -> r.catastrophe, records), deaths = deaths, injuries = injuries,
     lasting = lasting, happiness_months = happiness_months, happiness_at_once = happiness_at_once, supply_lost = supply_lost,
     harm = harm, billed = billed, commons_harm = sum((max(0.0, r.measured - r.bill) for r in records); init = 0.0),
     acting_cost = acting_cost, false_warnings = false_warnings, repair = repair, records = records, alive = alive,
     understanding = u,
     losses = (share = [r.supply for r in records], months = [Float64(r.supply_months) for r in records],
               month = [r.month for r in records]))
end
