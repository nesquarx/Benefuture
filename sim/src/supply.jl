# Everyone's basics first, and the surplus of stock and extraction capacity that resource accounting sizes (L83, L144;
# BACKPROPAGATION 8.233, 8.234; probe P99). The rules are the Lean reference's (`BenefutureReference/Supply.lean`).
# Unit: one adult's normal month of use of the resource is 1. A module on its own; not yet wired into the whole world.

# Happiness lost in a month with a share `m` of basics unmet is `quad m² + lin m` (judged, no source).
const UNMET_QUAD = 11.0
const UNMET_LIN = 0.5

"The value function's figures, as `plan_value` passes them: `(weights, passing, [α, β, γ, λ, κ, qHarm, q₊, q₋])`."
function supply_value_args()
    gp, bp = ToyParams().gp, bootstrap_params()
    (floatarray(HARM_SCHEDULE), Csize_t(3), floatarray(Float64[gp.α, gp.β, gp.γ, gp.λ, bp[10], bp[11], gp.qp, gp.qm]))
end

"""
    basics_share(available, need)

Share of basic needs met (Lean `basics_share_ref`): 1 when nothing is needed, else `min(1, available / need)`.
"""
function basics_share(available::Real, need::Real)
    check(all(isfinite, (available, need)) && available >= 0, "finite need and non-negative supply")
    @lccall(sym(:bf_basics_share), Float64, (Float64, Float64), available, need)
end

"""
    unmet_harm(share; quad = 11, lin = 0.5)

Happiness lost in a month with `share` of basics unmet (Lean `unmet_harm_ref`), `share` clamped to [0, 1].
"""
function unmet_harm(share::Real; quad::Real = UNMET_QUAD, lin::Real = UNMET_LIN)
    check(all(isfinite, (share, quad, lin)) && quad >= 0 && lin >= 0, "finite share and non-negative coefficients")
    @lccall(sym(:bf_unmet_harm), Float64, (Float64, Float64, Float64), share, quad, lin)
end

"""
    month_harm(c; basics, value_use = 0.36, quad = 11, lin = 0.5)

Value lost in a month with `c` of normal use (Lean `month_harm_ref`): unmet basics as a person's loss of happiness, plus
lost ordinary use.
"""
function month_harm(c::Real; basics::Real, value_use::Real = 0.36, quad::Real = UNMET_QUAD, lin::Real = UNMET_LIN)
    check(all(isfinite, (c, basics, value_use, quad, lin)) && c >= 0 && 0 < basics <= 1 && value_use >= 0 && quad >= 0 && lin >= 0,
          "non-negative use, basics in (0, 1], non-negative values")
    weights, passing, v = supply_value_args()
    w = floatarray(Float64[basics, value_use, quad, lin])
    @lccall(sym(:bf_month_harm), Float64, (Float64, Ptr{Cvoid}, Ptr{Cvoid}, Csize_t, Ptr{Cvoid}), c, w, weights, passing, v)
end

"""
    ra_surplus(loss_share, loss_months; record_months, basics, value_use = 0.36, upkeep = 0.018, idle_cost = 0.03,
               horizon = 120, max_stock = 12, stock_step = 0.1, spare_step = 0.05) -> (store, capacity, cost, cost_nothing)

Resource accounting's surplus (L83; Lean `ra_surplus_ref`): the store and spare capacity on the grid that cost least over the
recorded losses (share of supply lost, months it lasted) seen in `record_months` months.
"""
function ra_surplus(loss_share::AbstractVector, loss_months::AbstractVector; record_months::Real, basics::Real,
                    value_use::Real = 0.36, upkeep::Real = 0.018, idle_cost::Real = 0.03, horizon::Real = 120.0,
                    max_stock::Real = 12.0, stock_step::Real = 0.1, spare_step::Real = 0.05,
                    quad::Real = UNMET_QUAD, lin::Real = UNMET_LIN)
    check(length(loss_share) == length(loss_months), "one length in months per loss")
    check(all(x -> isfinite(x) && 0 <= x <= 1, loss_share) && all(w -> isfinite(w) && w > 0, loss_months), "shares in [0, 1], positive months")
    check(all(isfinite, (record_months, basics, value_use, upkeep, idle_cost, horizon, max_stock, stock_step, spare_step, quad, lin)),
          "finite figures")
    check(record_months >= 0 && 0 < basics <= 1 && value_use >= 0 && upkeep >= 0 && idle_cost >= 0 && horizon >= 0 && quad >= 0 && lin >= 0,
          "non-negative figures, basics in (0, 1]")
    check(max_stock >= 0 && stock_step > 0 && spare_step > 0 && max_stock / stock_step <= 10_000 && spare_step >= 1e-3, "a grid of sane size")
    weights, passing, v = supply_value_args()
    w = floatarray(Float64[record_months, basics, value_use, upkeep, idle_cost, horizon, max_stock, stock_step, spare_step, quad, lin])
    r = lean_floats(@lccall(sym(:bf_ra_surplus), Ptr{Cvoid}, (Ptr{Cvoid}, Ptr{Cvoid}, Ptr{Cvoid}, Ptr{Cvoid}, Csize_t, Ptr{Cvoid}),
                            floatarray(collect(Float64, loss_share)), floatarray(collect(Float64, loss_months)), w, weights, passing, v))
    (store = r[1], capacity = r[2], cost = r[3], cost_nothing = r[4])
end

"""
    false_supply(reported, measured; sigma, z)

What an audit's measurement shows a report of supply left out (Lean `false_supply_ref`; 8.82): the difference where it is
beyond `z` standard errors of two readings with relative error `sigma` each, else nothing.
"""
function false_supply(reported::Real, measured::Real; sigma::Real, z::Real)
    check(all(x -> isfinite(x) && x >= 0, (reported, measured, sigma, z)), "non-negative supply, error and bar")
    @lccall(sym(:bf_false_supply), Float64, (Float64, Float64, Float64, Float64), reported, measured, sigma, z)
end

"What measured supply adds to a month's recorded supply, `ratio` times the report (Lean `supply_correction_ref`)."
function supply_correction(reported::Real, ratio::Real)
    check(all(x -> isfinite(x) && x >= 0, (reported, ratio)), "non-negative report and ratio")
    @lccall(sym(:bf_supply_correction), Float64, (Float64, Float64), reported, ratio)
end

"Help wrongly drawn in a month (Lean `wrongly_drawn_ref`)."
function wrongly_drawn(help::Real, correction::Real)
    check(all(x -> isfinite(x) && x >= 0, (help, correction)), "non-negative help and correction")
    @lccall(sym(:bf_wrongly_drawn), Float64, (Float64, Float64), help, correction)
end

# --- The world side -------------------------------------------------------------------------------------------------------
# Places (communities) of equal size share one society. Every figure is per head, in months of normal use.

"""
    SupplyParams(; basics = 0.81, places = 10, ...)

The world and the governed figures of one resource.

World:
- `basics` 0.81, the share of normal use that is basic need (food-like; 0.3 and 0.6 stand for others; judged).
- Society-wide losses: `P(loss > x) = 0.23 exp(-(x - 0.05) / 0.086)` a year (`society_rate`, `society_scale`, `loss_floor`),
  capped at `loss_cap` 0.95, `loss_months` 12. The rate is derived from Jehn et al. 2025 (2,800 country crop losses above 5%
  in 1961 to 2023, about 197 countries: 0.23 a country-year). The scale 0.086 is a fit, not a printed figure.
- Community losses: 0.30 a year, size above 5% with mean 0.2 (`place_rate`, `place_scale`; judged).
- `upkeep` 1.8% of a store a month: grain storage costs about a fifth of the grain's worth a year (derived from the tonne
  costs in World Bank, FAO and WFP 2025 against US\$250 a tonne).
- `value_use` 0.36, the value of a unit in use (from the scratch models; its derivation is not recorded).
- `idle_cost` 0.03 of a unit of capacity's output a month (1 to 5%; range to explore 0.2 to 0.35).
- `lag` 1 month before help arrives between places (judged).
- `measure_sigma` 0.01, the relative error of a measured loss, a place's report and an audit's measurement (judged).
- `false_share` 0.3, the share of its output a place that under-reports leaves out (world; judged, a sweep).

Governed:
- `horizon` 120 months over which a first filling is paid.
- `refill` 0.5: the share of ordinary use that may go to refilling a store in calm months (judged).
- `audit_rate` 0.1: the chance a month that a place is audited, its store and its supply (judged).
- `audit_z` 3: how many standard errors a report must fall short of the measurement to count as false (judged).
- `audit_units` 0.05: what an audit costs, in months of use, charged to a place found to have reported falsely (judged).
- `founding_months` 756: the length of the founding record (the 63 years of the crop record).
- `place_max`, `society_max`, `stock_step`, `spare_step`: the grid resource accounting searches.
"""
Base.@kwdef struct SupplyParams
    basics::Float64 = 0.81
    places::Int = 10
    society_rate::Float64 = 0.23
    society_scale::Float64 = 0.086
    place_rate::Float64 = 0.30
    place_scale::Float64 = 0.2
    loss_floor::Float64 = 0.05
    loss_cap::Float64 = 0.95
    loss_months::Int = 12
    upkeep::Float64 = 0.018
    value_use::Float64 = 0.36
    idle_cost::Float64 = 0.03
    horizon::Float64 = 120.0
    lag::Int = 1
    refill::Float64 = 0.5
    measure_sigma::Float64 = 0.01
    false_share::Float64 = 0.3
    audit_rate::Float64 = 0.1
    audit_z::Float64 = 3.0
    audit_units::Float64 = 0.05
    founding_months::Int = 756
    place_max::Float64 = 6.0
    society_max::Float64 = 8.0
    stock_step::Float64 = 0.1
    spare_step::Float64 = 0.05
end

"""
How reserves are sized:
- `:ra` resource accounting at both scales, each with the other in place;
- `:each` both scales stock their whole need;
- `:today` the rule in use before (`ra_commons_reserve`: mean need x loss rate x horizon), one store at society;
- `:none` nothing is held;
- `:fixed` the given stores and capacities, never sized again.
"""
const SUPPLY_RULES = (:ra, :each, :today, :none, :fixed)

"One loss under way: the share lost, the months it still has to run, and its age."
mutable struct SupplyLoss
    share::Float64
    left::Int
    age::Int
end

"Losses recorded at one scale: share of supply lost, the months it lasted, and the months the record covers."
mutable struct LossRecord
    share::Vector{Float64}
    months::Vector{Float64}
    covered::Float64
end

LossRecord() = LossRecord(Float64[], Float64[], 0.0)

function add_loss!(r::LossRecord, share, months)
    share > 0 && months > 0 && (push!(r.share, share); push!(r.months, months))
    r
end

"What a place reported one month, the help it then received, and the year it falls in: a record an audit can go back over."
struct SupplyClaim
    supply::Float64
    help::Float64
    due::Bool                        # whether output it may have left out was due
    year::Int
end

mutable struct SupplyWorld
    p::SupplyParams
    rule::Symbol
    t::Int
    loss_rng::DetRNG
    measure_rng::DetRNG
    audit_rng::DetRNG
    place_store::Vector{Float64}
    society_store::Float64
    place_target::Float64
    society_target::Float64
    place_capacity::Float64          # each place's own, run when that place is short
    society_capacity::Float64        # in every place, run when anyone is short
    society_losses::Vector{SupplyLoss}
    place_losses::Vector{Vector{SupplyLoss}}
    troubled::Vector{Int}            # months in a row each place has been under a loss
    place_record::LossRecord
    society_record::LossRecord
    year_lack::Float64               # this year's lack a head left after the places' own means
    hidden::Vector{Bool}             # places that report no store so as to draw more from others
    found::Vector{Int}               # the month each hidden store was found, 0 if not
    claims::Vector{Tuple{Float64,Float64}}   # risks claimed, never read by the sizing
    false_report::Vector{Symbol}     # :none, :under (leaves output out of its report) or :idle (does not run its capacity)
    reports::Vector{Vector{SupplyClaim}}  # since each place was last found to have reported falsely
    year_entry::Dict{Int,Int}        # which entry of society's record each year wrote
    debt::Vector{Float64}            # charges still to be paid back, in months of use
    audits::Vector{Int}
    charged::Vector{Int}             # audits that found a false report
    output::Float64                  # a loss-free month's production over its normal use: 1 unless supply runs short or over
    bill_idle::Bool                  # spare capacity held and not run is paid for out of the month's use (the living world)
    idle_paid::Float64               # this month's bill for idle capacity, paid and unpaid, a head
    idle_unpaid::Float64
end

"Sizes at the middle of `n` equal slices: the sourced distribution without its luck."
founding_losses(n::Int, scale, p::SupplyParams) =
    [min(p.loss_floor - scale * det_log((i - 0.5) / n), p.loss_cap) for i in 1:n]

"Ordinary use a place still lacks after a loss of share `x`, with spare capacity `e`: help covers basics, not this."
supply_ordinary_gap(x, e, basics) = min(1.0 - min((1.0 - x) * (1.0 + e), 1.0), 1.0 - basics)

"""
What a loss at one place leaves the place to hold: all of it until help arrives, then the ordinary use help does not cover.
Under `:each` the place stocks all of it for its whole length.
"""
function record_place_loss!(w::SupplyWorld, x)
    p = w.p
    if w.rule == :each
        add_loss!(w.place_record, x, p.loss_months)
    else
        add_loss!(w.place_record, x, min(p.lag, p.loss_months))
        add_loss!(w.place_record, supply_ordinary_gap(x, w.society_capacity, p.basics), p.loss_months - p.lag)
    end
    w.rule == :today && add_loss!(w.society_record, x / p.places, p.loss_months)
end

"A society-wide loss: every place holds it until help arrives. What is left after that shows in society's yearly lack."
function record_society_loss!(w::SupplyWorld, x)
    p = w.p
    for _ in 1:p.places
        add_loss!(w.place_record, x, w.rule == :each ? p.loss_months : min(p.lag, p.loss_months))
    end
    w.rule == :today && add_loss!(w.society_record, x, p.loss_months)
end

function size_scale(w::SupplyWorld, r::LossRecord, max_stock)
    p = w.p
    ra_surplus(r.share, r.months; record_months = r.covered, basics = p.basics, value_use = p.value_use, upkeep = p.upkeep,
               idle_cost = p.idle_cost, horizon = p.horizon, max_stock = max_stock, stock_step = p.stock_step, spare_step = p.spare_step)
end

"""
    supply_year!(w)

Resource accounting sizes the reserves again from the record. Only measured losses are read.
"""
function supply_year!(w::SupplyWorld)
    p = w.p
    if w.rule == :ra || w.rule == :each
        place = size_scale(w, w.place_record, p.place_max)
        society = size_scale(w, w.society_record, p.society_max)
        w.place_target, w.place_capacity = place.store, place.capacity
        w.society_target, w.society_capacity = society.store, society.capacity
    elseif w.rule == :today
        r = w.society_record
        need = r.covered > 0 ? det_sum([m * max(0.0, x - (1 - p.basics)) for (x, m) in zip(r.share, r.months)]) / r.covered : 0.0
        rate = r.covered > 0 ? length(r.share) / r.covered : 0.0
        w.society_target = ra_commons_reserve(need, rate; horizon = p.horizon)
    end
    w
end

"""
    supply_world(p = SupplyParams(); seed, rule = :ra, fixed = (0, 0, 0, 0))

A world with its founding record, reserves sized from it and stores full. The places' founding record is the sourced
distribution. Society's is a rehearsal of the founding years with the places' reserves in place and nothing held by society.
`fixed = (place store, society store, place capacity, society capacity)`.
"""
function supply_world(p::SupplyParams = SupplyParams(); seed::Integer, rule::Symbol = :ra, fixed = (0.0, 0.0, 0.0, 0.0))
    check(rule in SUPPLY_RULES, "rule is one of $(SUPPLY_RULES)")
    check(p.places >= 1 && p.loss_months >= 1 && 0 <= p.lag < p.loss_months && 0 < p.basics <= 1 && p.founding_months >= 0, "a sane world")
    blank(tag) = SupplyWorld(p, rule, 0, det_rng(seed, tag), det_rng(seed, :supply_measure), det_rng(seed, :supply_audit),
                             zeros(p.places), 0.0, 0.0, 0.0, 0.0, 0.0, SupplyLoss[], [SupplyLoss[] for _ in 1:p.places],
                             zeros(Int, p.places), LossRecord(), LossRecord(), 0.0, falses(p.places), zeros(Int, p.places),
                             Tuple{Float64,Float64}[], fill(:none, p.places), [SupplyClaim[] for _ in 1:p.places], Dict{Int,Int}(),
                             zeros(p.places), zeros(Int, p.places), zeros(Int, p.places), 1.0, false, 0.0, 0.0)
    w = blank(:supply_loss)
    if rule == :fixed
        w.place_target, w.society_target, w.place_capacity, w.society_capacity = fixed
    else
        years = p.founding_months / 12
        w.place_record.covered = p.founding_months
        for x in founding_losses(round(Int, p.place_rate * years), p.place_scale, p)
            record_place_loss!(w, x)
        end
        for x in founding_losses(round(Int, p.society_rate * years), p.society_scale, p)
            add_loss!(w.place_record, x, rule == :each ? p.loss_months : min(p.lag, p.loss_months))
            rule == :today && add_loss!(w.society_record, x, p.loss_months)
        end
        if rule == :today
            # the old rule's founding need, read over one place and the society
            w.society_record.covered = p.founding_months
        elseif rule != :none
            found = blank(:supply_founding)
            if rule == :ra
                S = size_scale(w, w.place_record, p.place_max)
                found.place_target, found.place_capacity = S.store, S.capacity
                found.place_store .= S.store
            end
            for _ in 1:p.founding_months
                supply_month!(found)
            end
            w.society_record = found.society_record
        end
        supply_year!(w)
    end
    w.place_store .= w.place_target
    w.society_store = w.society_target
    w
end

"""
Draw this month's losses. Two numbers are drawn for the society and for every place whether or not a loss comes, so that arms
on one seed meet the same losses.
"""
function draw_losses!(w::SupplyWorld)
    p = w.p
    for (losses, rate, scale) in Iterators.flatten((((w.society_losses, p.society_rate, p.society_scale),),
                                                    ((l, p.place_rate, p.place_scale) for l in w.place_losses)))
        u, v = rand(w.loss_rng), rand(w.loss_rng)
        u < rate / 12 && push!(losses, SupplyLoss(min(p.loss_floor - scale * det_log(1.0 - v), p.loss_cap), p.loss_months, 0))
    end
    w
end

worst_share(losses) = maximum(l -> l.share, losses; init = 0.0)
longest(losses) = maximum(l -> l.left, losses; init = 0)

measured(w::SupplyWorld, x) = clamp(x * (1.0 + w.p.measure_sigma * randn(w.measure_rng)), 0.0, 1.0)

"""
    supply_month!(w) -> (use, reachable, felt, unmet, held, pay)

One month: losses, upkeep, each place's own capacity and store, then society's capacity, help between places and society's
store, then refills. Basics come first: among places that help can reach, no one lacks basics while anyone has ordinary use,
and a shortage is shared equally. `use` is each place's use a head, `felt` and `unmet` the harm a head (all of it, and from
unmet basics), `held` the stores a head, `pay` what each place got: minus its harm, plus the work a place with idle capacity saved
(at most the value in use of what others supplied in its place).

A place reports what it can supply, and help goes by the report. One that under-reports (`:under`) keeps the output it left
out: it uses it, and refills its store with it as an honest place would. One that idles its capacity (`:idle`) does not make it.
"""
function supply_month!(w::SupplyWorld)
    p, n, b = w.p, w.p.places, w.p.basics
    w.t += 1
    draw_losses!(w)
    for i in 1:n
        w.troubled[i] = isempty(w.place_losses[i]) && isempty(w.society_losses) ? 0 : w.troubled[i] + 1
    end
    w.place_store .*= 1.0 - p.upkeep
    w.society_store *= 1.0 - p.upkeep
    wide = worst_share(w.society_losses)
    share = [1.0 - (1.0 - wide) * (1.0 - worst_share(w.place_losses[i])) for i in 1:n]
    reachable = [w.troubled[i] == 0 || w.troubled[i] > p.lag for i in 1:n]
    use, extra, out, claim, due = zeros(n), zeros(n), zeros(n), zeros(n), falses(n)
    run = falses(n)                                                          # places that ran their spare capacity
    q = w.output
    for i in 1:n
        # spare capacity is kept for losses (and for basics): a lasting shortfall of ordinary use does not run it
        on = share[i] > 0 ? w.troubled[i] > 1 : q >= 1 ? w.place_store[i] < w.place_target - 1e-9 : q < b
        out[i] = q * (1.0 - share[i]) * (1.0 + (on ? w.place_capacity : 0.0))  # what it can supply
        run[i] = on
        due[i] = w.false_report[i] == :under || (on && w.false_report[i] == :idle)
        claim[i] = w.false_report[i] == :under ? (1.0 - p.false_share) * out[i] :
                   w.false_report[i] == :idle ? q * (1.0 - share[i]) : out[i]
        use[i] = min(claim[i], 1.0)
        extra[i] = max(claim[i] - 1.0, 0.0)
    end
    # each place's store: all that is needed until help arrives, then spread over the months the loss still runs
    for i in 1:n
        gap = 1.0 - use[i]
        gap > 0 || continue
        months = reachable[i] ? max(longest(w.place_losses[i]), longest(w.society_losses), 1) : 1
        true_gap = q >= 1 ? max(1.0 - out[i], 0.0) : supply_owed(w, out[i])
        g = w.hidden[i] ? 0.0 : min(gap, true_gap, w.place_store[i] / months)   # its store meets its true gap
        w.place_store[i] -= g
        use[i] += g
    end
    # A lasting shortfall is no disaster: the record that sizes the reserve gains only what is lacking beyond it.
    chronic = max(1.0 - q, 0.0)
    w.year_lack += det_sum([max((w.rule == :each ? share[i] : 1.0 - use[i]) - (w.rule == :each ? 0.0 : chronic), 0.0) for i in 1:n]) / n
    before = copy(use)
    spare = share_out!(w, use, reachable, share)
    help = [max(use[i] - before[i], 0.0) for i in 1:n]
    can = det_sum([reachable[i] ? q * (1.0 - share[i]) * w.society_capacity : 0.0 for i in 1:n]) / n
    given, left = refill!(w, use, extra, spare, wide)
    kept = [w.false_report[i] == :under ? keep!(w, i, use[i], out[i] - claim[i]) : 0.0 for i in 1:n]
    for i in 1:n
        push!(w.reports[i], SupplyClaim(claim[i], help[i], due[i], (w.t - 1) ÷ 12))
        audit!(w, i, claim[i], out[i])
    end
    finish_losses!(w)
    saved = zeros(n)
    for i in 1:n
        w.false_report[i] == :under && (use[i] = kept[i])
        w.false_report[i] == :idle && (saved[i] = max(min(out[i], 1.0) - min(claim[i], 1.0), 0.0))
    end
    pay_back!(w, use)
    bill_idle!(w, use, left, run, can > 0 ? clamp((spare - given) / can, 0.0, 1.0) : 1.0)
    felt = det_sum([month_harm(c; basics = b, value_use = p.value_use) for c in use]) / n
    unmet = det_sum([month_harm(c; basics = b, value_use = 0.0) for c in use]) / n
    pay = [p.value_use * saved[i] - month_harm(use[i]; basics = b, value_use = p.value_use) for i in 1:n]
    (use = use, reachable = reachable, felt = felt, unmet = unmet, held = det_sum(w.place_store) / n + w.society_store, pay = pay,
     made = det_sum(out) / n)
end

"""
An audit of a place, at the audit rate: a hidden store is found, and its report of supply is checked against a measurement.
Where the report falls short beyond the noise, measured supply replaces what it reported since it was last found out: society's
record drops the lack that was not there, and all help wrongly drawn is charged back with the audit (8.76, 8.82). Three numbers
are drawn for every place every month, so that arms on one seed meet the same audits.
"""
function audit!(w::SupplyWorld, i, claim, out)
    p = w.p
    u, a, b = rand(w.audit_rng), randn(w.audit_rng), randn(w.audit_rng)
    u < p.audit_rate || return
    w.audits[i] += 1
    if w.hidden[i]
        w.found[i] == 0 && (w.found[i] = w.t)
        w.hidden[i] = false
    end
    reported = max(claim * (1.0 + p.measure_sigma * a), 0.0)
    seen = max(out * (1.0 + p.measure_sigma * b), 0.0)
    false_supply(reported, seen; sigma = p.measure_sigma, z = p.audit_z) > 0 && reported > 0 || return
    w.charged[i] += 1
    ratio, drawn = seen / reported, 0.0
    for c in w.reports[i]
        c.due || continue
        fix = supply_correction(c.supply, ratio)
        drawn += wrongly_drawn(c.help, fix)
        if haskey(w.year_entry, c.year)
            k = w.year_entry[c.year]
            w.society_record.share[k] = max(w.society_record.share[k] - fix / (12 * p.places), 0.0)
        elseif c.year == (w.t - 1) ÷ 12
            w.year_lack = max(w.year_lack - fix / p.places, 0.0)
        end
    end
    w.debt[i] += caught_charge(drawn, 0.0, p.audit_units)
    empty!(w.reports[i])
end

"""
A place that left `left_out` of its output out of its report has it for itself, and refills its store as an honest place would:
from what is beyond normal use, and in a calm month from a share of its ordinary use. Returns what it uses.
"""
function keep!(w::SupplyWorld, i, use, left_out)
    p = w.p
    have = use + max(left_out, 0.0)
    need = max(w.place_target - w.place_store[i], 0.0)
    put = min(need, max(have - 1.0, 0.0))
    used = min(have - put, 1.0)
    w.troubled[i] == 0 && (put += min(need - put, p.refill * max(used - p.basics, 0.0)); used = min(have - put, 1.0))
    w.place_store[i] += put
    used
end

"What is owed is paid out of use above basics, never out of basics, to those short of normal use, else into society's store."
function pay_back!(w::SupplyWorld, use)
    b = w.p.basics
    for i in eachindex(use)
        paid = min(w.debt[i], max(use[i] - b, 0.0))
        paid > 0 || continue
        use[i] -= paid
        w.debt[i] -= paid
        gap = det_sum([j == i ? 0.0 : 1.0 - use[j] for j in eachindex(use)])
        back = min(paid, gap)
        if back > 0
            for j in eachindex(use)
                j == i || (use[j] += (1.0 - use[j]) * (back / gap))
            end
        end
        w.society_store += (paid - back) / w.p.places
    end
end

"""
What a store or spare capacity owes a place that can supply `have` when supply runs short of normal use for good: the basics it
lacks, and what a loss took from the little there is. Never the lasting shortfall of ordinary use.
"""
supply_owed(w::SupplyWorld, have) = max(w.output - have, 0.0) + max(w.p.basics - have, 0.0)

"""
Among the places help can reach: society's spare capacity fills their gaps; ordinary use then goes to those short of basics,
then society's store; what is still short of basics is shared equally; what is left of the store gives ordinary use back,
spread over the months the losses still run. Returns the spare capacity's output not used, a head.
"""
function share_out!(w::SupplyWorld, use, reachable, share)
    p, n, b = w.p, w.p.places, w.p.basics
    R = [i for i in 1:n if reachable[i]]
    isempty(R) && return 0.0
    m = length(R)
    months = max(longest(w.society_losses), maximum(longest, w.place_losses), 1)
    q = w.output
    owed() = [q >= 1 ? 1.0 - use[i] : min(1.0 - use[i], supply_owed(w, use[i])) for i in R]
    can = det_sum([q * (1.0 - share[i]) * w.society_capacity for i in R]) / n
    want = owed()
    gap = det_sum(want) / n
    fill = min(gap, can)
    if fill > 0
        for (k, i) in enumerate(R)
            use[i] += want[k] * (fill / gap)
        end
    end
    pool = det_sum(use[R])
    if pool < m * b
        g = min((m * b - pool) / n, w.society_store)
        w.society_store -= g
        level = min((pool + g * n) / m, b)
        use[R] .= level
    else
        lack = det_sum([max(b - use[i], 0.0) for i in R])
        over = det_sum([max(use[i] - b, 0.0) for i in R])
        if lack > 0
            for i in R
                use[i] = use[i] < b ? b : use[i] - (use[i] - b) * (lack / over)
            end
        end
    end
    want = owed()
    gap = det_sum(want) / n
    g = min(gap, w.society_store / months)
    if g > 0
        w.society_store -= g
        for (k, i) in enumerate(R)
            use[i] += want[k] * (g / gap)
        end
    end
    can - fill
end

"""
Spare output refills a place's own store (its own capacity) and society's (society's capacity). In months without a loss, a
share of ordinary use refills them too. No one gives up basics for a store.
"""
function refill!(w::SupplyWorld, use, extra, spare, wide)
    p, n, b = w.p, w.p.places, w.p.basics
    calm = [w.troubled[i] == 0 for i in 1:n]
    lacking = any(c -> c < b - 1e-12, use)
    left = zeros(n)                                                      # output beyond normal use that no store took
    for i in 1:n
        need = max(w.place_target - w.place_store[i], 0.0)
        own = min(need, extra[i])
        left[i] = extra[i] - own
        w.place_store[i] += own
        if calm[i] && !lacking
            take = min(need - own, p.refill * max(use[i] - b, 0.0))
            w.place_store[i] += take
            use[i] -= take
        end
    end
    need = max(w.society_target - w.society_store, 0.0)
    give = min(need, spare)
    w.society_store += give
    need -= give
    if need > 0 && wide == 0 && !lacking
        over = [calm[i] ? max(use[i] - b, 0.0) : 0.0 for i in 1:n]
        total = det_sum(over) / n
        take = min(need, p.refill * total)
        if take > 0
            w.society_store += take
            for i in 1:n
                use[i] -= over[i] * (take / total)
            end
        end
    end
    (give, left)
end

"""
Spare capacity held and not run costs `idle_cost` of the month's output of each unit of it (`ra_surplus` sizes it at that
cost; `run_supply`'s `net` counts it). Where `bill_idle`, it is paid out of the output no one used, then out of ordinary use,
never out of basics; what is left unpaid is recorded. `idle` is the share of society's capacity not run.
"""
function bill_idle!(w::SupplyWorld, use, left, run, idle)
    p, n, b = w.p, w.p.places, w.p.basics
    paid, unpaid = 0.0, 0.0
    if w.bill_idle
        for i in 1:n
            due = p.idle_cost * w.output * ((run[i] ? 0.0 : w.place_capacity) + idle * w.society_capacity)
            from_left = min(due, left[i])
            from_use = min(due - from_left, max(use[i] - b, 0.0))
            use[i] -= from_use
            paid += from_left + from_use
            unpaid += due - from_left - from_use
        end
    end
    w.idle_paid, w.idle_unpaid = paid / n, unpaid / n
end

"""
Age the losses; one that ends is measured and written into the places' record. Each year society's record gains what was still
lacking a head after the places' own means: its mean share over the year, for twelve months.
"""
function finish_losses!(w::SupplyWorld)
    p = w.p
    w.place_record.covered += p.places
    w.society_record.covered += 1
    for i in 1:p.places
        for l in w.place_losses[i]
            l.left -= 1
            l.age += 1
            l.left == 0 && record_place_loss!(w, measured(w, l.share))
        end
        filter!(l -> l.left > 0, w.place_losses[i])
    end
    for l in w.society_losses
        l.left -= 1
        l.age += 1
        l.left == 0 && record_society_loss!(w, measured(w, l.share))
    end
    filter!(l -> l.left > 0, w.society_losses)
    if w.t % 12 == 0
        if w.rule != :today
            before = length(w.society_record.share)
            add_loss!(w.society_record, measured(w, w.year_lack / 12), 12)
            length(w.society_record.share) > before && (w.year_entry[(w.t - 1) ÷ 12] = before + 1)
        end
        w.year_lack = 0.0
    end
end

"""
    run_supply(p = SupplyParams(); seed, rule = :ra, months = 1200, fixed = (0, 0, 0, 0), hidden = ())

Run the world, sizing the reserves again every twelve months. Returns the means a month and a head: `felt` harm, `unmet`
harm, `held` stores (at their targets), `capacity`, and `net` (minus felt harm, minus idle capacity, minus the first filling
spread over the horizon), with the world.
"""
function run_supply(p::SupplyParams = SupplyParams(); seed::Integer, rule::Symbol = :ra, months::Integer = 1200,
                    fixed = (0.0, 0.0, 0.0, 0.0), hidden = ())
    w = supply_world(p; seed, rule, fixed)
    for i in hidden
        w.hidden[i] = true
    end
    felt, unmet, held, capacity, net = 0.0, 0.0, 0.0, 0.0, 0.0
    for t in 1:months
        r = supply_month!(w)
        stores = w.place_target + w.society_target
        e = w.place_capacity + w.society_capacity
        felt += r.felt
        unmet += r.unmet
        held += stores
        capacity += e
        net -= r.felt + p.value_use * (p.idle_cost * e + (p.horizon > 0 ? stores / p.horizon : 0.0))
        t % 12 == 0 && supply_year!(w)
    end
    (felt = felt / months, unmet = unmet / months, held = held / months, capacity = capacity / months, net = net / months, world = w)
end

# --- Supply in the living world (UW14 stage 2, 8.234, 8.242; probe P103) -------------------------------------------------------
# One unit is an adult's normal month. A month of one place's supply is the flow actions draw (`F`) plus the households' own
# (`unit × A`, `A` the beings alive weighed by their age, 8.239). Basics come first; the rest is ordinary use, shared equally.

"""
    LivingSupply(; household = 0.636, basics = 0.447, rule = :ra, params = SupplyParams(places = 1, audit_rate = 0.0))

The supply of the living world (`docs/CALIBRATION.md` 11.1). World: `household`, the share of output that individuals use
(actual individual consumption over GDP, World Bank ICP 2021); `basics`, the share of that which is food, housing and health.
`rule` sizes the reserve: `:ra` resource accounting, `:today` the rule in use before (`ra_commons_reserve`), `:none` nothing.
`bill_idle` charges the spare capacity not run (`false`: the unbilled world, the paired arm).
`params` holds the sourced losses and the governed figures of the reserve. One place: nobody to report supply to, so no audit.
"""
Base.@kwdef struct LivingSupply
    household::Float64 = 0.636
    basics::Float64 = 0.447
    rule::Symbol = :ra
    bill_idle::Bool = true
    params::SupplyParams = SupplyParams(places = 1, audit_rate = 0.0)
end

with_supply(p::SupplyParams; kw...) = SupplyParams(; (f => getfield(p, f) for f in fieldnames(SupplyParams))..., kw...)

"""
The reserve of the living world as it runs: the module's world, the size of one adult month in the world's units, the record of
value per unit used (`value_sum / units_sum`), and the running counts a run is judged by. All harm is per being, in the
happiness points of the value function (one point is one standard deviation).
"""
mutable struct LivingWorld
    cfg::LivingSupply
    w::SupplyWorld
    unit::Float64
    value_sum::Float64
    units_sum::Float64
    value_use::Float64               # value of one adult month in ordinary use, read from the record, in happiness points
    point_value::Float64             # the value of one happiness point, by the world's value function
    months::Int
    unmet_months::Int                # months some basics were unmet
    unmet_harm::Float64              # harm from unmet basics, summed over months, per being
    ordinary_lost::Float64           # share of ordinary use lost, summed over months
    ordinary_while_unmet::Int        # months with basics unmet in which anyone still had ordinary use (never, by the rule)
    stock_sum::Float64               # reserve held, in units, summed over months
    min_stock::Float64               # the least the actions' stock or the reserve ever held
    spare_sum::Float64               # spare capacity, summed over months
    normal::Float64                  # last month's normal use of all, in units (the reserve is kept in months of it)
    made::Float64                    # units the place produced last month and goes on producing (no spare capacity)
    held::Float64                    # units in the reserve after last month
    per_head_first::Float64          # supply produced per person, weighed by age, in adult months: first and last month
    per_head_last::Float64
    proposed::Int                    # births proposed, and barred for want of resources
    barred::Int
    idle_paid::Float64               # the bill for idle capacity, in units, summed over months: paid and left unpaid
    idle_unpaid::Float64
    idle_short::Bool                 # this month's bill was not paid whole
end

function living_supply_world(cfg::LivingSupply, flow::Real, alive::Real; seed::Integer, point_value::Real = 1.0)
    check(all(isfinite, (flow, alive)) && flow >= 0 && alive > 0, "a non-negative flow and someone alive")
    check(0 < cfg.household < 1 && 0 < cfg.basics <= 1 && cfg.rule in (:ra, :today, :none), "shares in (0, 1) and a known rule")
    unit = flow * cfg.household / (1 - cfg.household) / alive
    share = cfg.basics * unit * alive / (unit * alive + flow)
    w = supply_world(with_supply(cfg.params; basics = share, value_use = 0.0); seed, rule = cfg.rule)
    w.bill_idle = cfg.bill_idle
    LivingWorld(cfg, w, unit, 0.0, 0.0, 0.0, Float64(point_value), 0, 0, 0.0, 0.0, 0, 0.0, Inf, 0.0,
                unit * alive + flow, 0.0, det_sum(w.place_store) * (unit * alive + flow) / w.p.places, 0.0, 0.0, 0, 0, 0.0, 0.0, false)
end

"""
    living_month!(l, flow, alive) -> (got, need, total)

One month of the place. All supply is extracted (8.222): the place produces `flow / (1 - household)`, `flow` being what the
extraction rate gives actions, and people bring none of it. The `alive`, weighed by age, set only what is needed: basics, and a
normal use of `unit` each beside the actions' `flow`. Production over normal use goes to the reserve by its rules; short of it,
basics come first and ordinary use shrinks for all alike. `got` is what reaches people and actions, against the basic need
(`need`) and normal use (`total`), all in units. Each year resource accounting sizes the reserve again, from losses alone.
"""
function living_month!(l::LivingWorld, flow::Real, alive::Real)
    total = l.unit * alive + flow
    need = l.cfg.basics * l.unit * alive
    made = flow / (1 - l.cfg.household)
    q = total > 0 ? made / total : 1.0
    abs(q - 1.0) < 1e-9 && (q = 1.0)
    # The reserve is kept in months of normal use: when normal use changes, the units held do not.
    if total > 0 && total != l.normal
        f = l.normal / total
        l.w.place_store .*= f
        l.w.society_store *= f
    end
    l.normal = total
    l.w.output = q
    # The value of a unit in ordinary use is what the world's own record shows a unit used has given (no judged figure).
    l.units_sum > 0 && l.point_value > 0 && (l.value_use = l.value_sum / l.units_sum * l.unit / l.point_value)
    l.w.p = with_supply(l.w.p; basics = total > 0 ? need / total : 1.0, value_use = l.value_use)
    r = supply_month!(l.w)
    l.idle_paid += l.w.idle_paid * total
    l.idle_unpaid += l.w.idle_unpaid * total
    l.idle_short = l.w.idle_unpaid > 1e-12
    l.w.t % 12 == 0 && supply_year!(l.w)
    # sustained production only: spare capacity running for a while carries no one for life
    l.made, l.held = min(r.made * total, made), r.held * total
    alive > 0 && l.unit > 0 && (l.per_head_last = made / alive / l.unit; l.w.t == 1 && (l.per_head_first = l.per_head_last))
    (got = r.use[1] * total, need = need, total = total)
end

"""
    living_birth_admits(l, stock, alive; buffer = 2.1)

Whether a newcomer can be borne (8.229, 8.232; Lean `birth_admit_ref`). What the place produced this month, and goes on
producing, must cover everyone's basics with the newcomer's: a newcomer eats every month, so no store makes up for that. What
is held (the month's production, the reserve, and `stock`, the actions' stock without this month's flow into it) must still
give `buffer` months of them. The newcomer brings nothing.
"""
function living_birth_admits(l::LivingWorld, stock::Real, alive::Real; buffer::Real = 2.1)
    birth_admit(l.made, l.made + l.held + max(0.0, stock), l.cfg.basics * l.unit, alive, buffer)
end
