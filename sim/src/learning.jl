# Learning (author rulings, BACKPROPAGATION 8.232, 8.235; UW13 stage 1, probe P98): one rule for school, adult classes, work and records,
# the Lean `learning_gain_ref` (`BenefutureReference/Learning.lean`), and a world of people alone, with no economy, that shows it.
# Levels are in units of 10 per standard deviation of adults; 0 is school entry. Figures and their sources: `docs/CALIBRATION.md` 3.7.1.

"""
    learning_gain(level, reach, source, share)

What a being gains from one source: `share` of `min(reach, source) - level` when that is above the level, else 0 (Lean
`learning_gain_ref`). `source` is the teachable level of a teacher or of the records; `reach` may be `Inf` (no own limit).
"""
function learning_gain(level::Real, reach::Real, source::Real, share::Real)
    check(isfinite(level) && isfinite(source) && !isnan(reach), "a finite level and source, and a reach that is a number")
    check(0 <= share <= 1, "share in [0, 1]")
    if !TRACE_CALLS[]
        cap = source < reach ? source : reach
        (cap > level && share != 0.0) || return 0.0
    end
    @lccall(sym(:bf_learning_gain), Float64, (Float64, Float64, Float64, Float64), level, reach, source, share)
end

"""
    lasting_weight(keep, steps)

How much more a change that lasts counts than one that keeps only `keep` of itself each step, over `steps` steps (Lean
`lasting_weight_ref`). Not read by `run_learning`: stage 2 reads it in value and the resource draw.
"""
function lasting_weight(keep::Real, steps::Integer)
    check(0 <= keep <= 1 && steps >= 1, "keep in [0, 1] and at least one step")
    @lccall(sym(:bf_lasting_weight), Float64, (Float64, Csize_t), keep, steps)
end

"""
    happiness_step(h, usual, delivered; settles = 0.857, drop = 8.4, ceiling = 7.0)

A month of a being's happiness (a property of the world, `docs/CALIBRATION.md` 3.7.1). Without anything delivered, the level falls
towards `usual - drop`. Delivered good (`delivered > 0`) counts `clamp((usual + ceiling - h) / ceiling, 0, 1.5)` of its size, read on
last month's level `h`; delivered harm counts in full. `settles` is the share of a small change from the usual level that is left a
month later *in ordinary life*, that is, while ordinary good keeps arriving: it is what studies of life events observe. The fade alone is
slower, since below the usual level good counts for more: it keeps `happiness_keep(settles, drop, ceiling)` of the distance from
`usual - drop`. `happiness_upkeep` is the monthly good that holds the usual level.
"""
function happiness_step(h::Real, usual::Real, delivered::Real; settles::Real = 0.857, drop::Real = 8.4, ceiling::Real = 7.0, max_weight::Real = 1.5)
    check(all(isfinite, (h, usual, delivered)), "finite inputs")
    keep, base = happiness_keep(settles, drop, ceiling), usual - drop
    faded = base + keep * (h - base)
    delivered > 0 || return faded + float(delivered)
    min(faded + happiness_weight(h, usual; ceiling, max_weight) * delivered, max(faded, usual + ceiling))   # no gain passes the ceiling
end

"How much of a delivered good counts, read on last month's level: in full at the usual level, none at its ceiling, at most half as much again."
happiness_weight(h::Real, usual::Real; ceiling::Real = 7.0, max_weight::Real = 1.5) = clamp((usual + ceiling - h) / ceiling, 0.0, float(max_weight))

"The share of its distance from `usual - drop` that happiness keeps in a month with nothing delivered, given the share `settles` seen in ordinary life."
function happiness_keep(settles::Real, drop::Real, ceiling::Real)
    check(all(isfinite, (settles, drop, ceiling)) && 0 <= settles <= 1 && drop >= 0 && ceiling > 0, "settles in [0, 1], drop non-negative, ceiling positive")
    (settles * ceiling + drop) / (ceiling + drop)
end

"The good a month that holds a being at its usual level."
happiness_upkeep(; settles::Real = 0.857, drop::Real = 8.4, ceiling::Real = 7.0) = drop * (1 - happiness_keep(settles, drop, ceiling))

"""
    happiness_shortage(h, usual, unmet; bottom = 24.0, rate = 0.04)

A month of unmet basics (`unmet` in [0, 1]) on a being's happiness (world property, `docs/CALIBRATION.md` 3.7.1, 8.261):
closes `clamp(rate * unmet, 0, 1)` of the distance remaining above `usual - bottom`, where `bottom = 24.0` (2.4 SD at 10 pts/SD)
anchors the worst possible life on the Cantril ladder (global mean ~5.4, individual SD ~2.25). Zero shortage leaves `h` unchanged;
no shortage pulls `h` below `usual - bottom`; a worse shortage never leaves `h` higher.
"""
function happiness_shortage(h::Real, usual::Real, unmet::Real; bottom::Real = 24.0, rate::Real = 0.04)
    check(all(isfinite, (h, usual, unmet, bottom, rate)) && bottom >= 0 && rate >= 0, "finite inputs, non-negative bottom and rate")
    m = clamp(Float64(unmet), 0.0, 1.0)
    m > 0 || return float(h)
    floor_h = float(usual) - float(bottom)
    h <= floor_h && return float(h)
    frac = clamp(float(rate) * m, 0.0, 1.0)
    float(h) - frac * (float(h) - floor_h)
end

"World parameters of `run_learning`, in units of 10 per standard deviation of adults; `_rate` figures are per year."
Base.@kwdef struct LearningParams
    learn_rate::Float64 = 0.25      # share of the gap a year of full-time teaching closes
    adult_share::Float64 = 0.15     # an adult's teaching as a share of a pupil's
    work_rate::Float64 = 0.010      # share of a random colleague's lead picked up per working contact
    contacts::Float64 = 1.0         # working contacts a month, Poisson mean
    read_rate::Float64 = 1.0        # the top tenth's reading of records, as a share of a pupil's rate
    find_rate::Float64 = 0.2        # what research adds to what is known, units a year (0.02 SD)
    find_step::Float64 = 1.0        # size of one find (0.1 SD)
    teachable::Float64 = 0.5        # chance a find can be taught
    mean0::Float64 = 50.0           # mean level of adults
    makeup::Float64 = 7.5           # standard deviation of the innate part of a being's reach
    shortfall::Float64 = 6.6        # mean missed opportunity of an adult at the start (exponential)
    heritability::Float64 = 0.5     # correlation of a child's make-up with its parent's
    births::Float64 = 16.327 / 1000 # births per being a year
    school_start::Float64 = 5.5     # years
    adult_age::Float64 = 18.0       # years; school ends and work starts
    teach_top::Float64 = 1 / 3      # teachers are the top share of adults
    read_top::Float64 = 0.1         # readers and researchers are the top share of adults
    # Read by the living world (`M3cParams.pop_learning`), where actions are the work (8.238):
    sd::Float64 = 10.0              # levels per standard deviation of adults
    work_skill::Float64 = 0.6       # the skill that passes on `work_rate` of a lead
    work_spread::Float64 = 0.8325546111576977  # log standard deviation of one action's gain per being (sqrt(log 2))
    settles::Float64 = 0.857        # share of a change of happiness left a month later
    horizon::Int = 120              # months over which a lasting change is valued (8.64: ten years)
    draw_months::Int = 120          # world (8.241, 8.284; judged, untested): the span that weighs an act's understanding against its happiness in what it uses
    lasting_harm::Float64 = 0.1     # a predicted loss of understanding above this many SD is lasting harm (8.238)
    h_drop::Float64 = 8.4           # world (CALIBRATION.md §3.7.1): happiness baseline drop below usual when nothing delivered (`happiness_step`)
    h_ceiling::Float64 = 7.0        # world (CALIBRATION.md §3.7.1): happiness headroom above usual (`happiness_step`, `happiness_weight`)
    h_max_weight::Float64 = 1.5     # world (CALIBRATION.md §3.7.1): max multiplier on delivered good below usual (`happiness_weight`)
    h_bottom::Float64 = 24.0        # world (CALIBRATION.md §3.7.1, 8.261; Cantril ladder mean ~5.4, SD ~2.25): floor distance below usual under unmet-basics shortage
    h_shortage_rate::Float64 = 0.04 # world (CALIBRATION.md §3.7.1, 8.261; calibrated to food-insecurity surveys): monthly share of remaining distance above floor closed by full shortage
end

function check(p::LearningParams)
    vals = [getfield(p, f) for f in fieldnames(LearningParams)]
    check(all(x -> isfinite(x) && x >= 0, vals), "world parameters finite and non-negative")
    check(p.learn_rate <= 12 && p.adult_share <= 1 && p.read_rate <= 1 && p.work_rate <= 1 && p.teachable <= 1 && p.heritability <= 1,
          "shares in [0, 1], learn_rate at most 12 a year")
    check(p.find_step > 0 && p.school_start < p.adult_age && 0 < p.teach_top <= 1 && 0 < p.read_top <= 1, "positive find step and shares of adults")
    check(p.sd > 0 && p.work_skill > 0 && p.settles < 1 && p.horizon >= 1 && p.draw_months >= 1, "positive scale of levels, skill and horizon, happiness that settles")
    check(p.h_drop >= 0 && p.h_ceiling > 0 && p.h_max_weight > 0 && p.h_bottom >= 0 && p.h_shortage_rate >= 0, "valid happiness parameters")
end

"Deterministic Poisson draw by inversion (small means)."
function learning_poisson(rng::DetRNG, λ::Float64)
    limit, k, prod = det_exp(-λ), 0, rand(rng)
    while prod > limit
        k += 1
        prod *= rand(rng)
    end
    k
end

"Monthly death probability by completed year of age, from deaths by single year of age (last entry: everyone left)."
function monthly_death_risk(deaths)
    total = det_sum(deaths)
    surv = 1.0
    map(deaths) do d
        q = surv > 1e-12 ? (d / total) / surv : 1.0
        surv -= d / total
        1.0 - det_pow(1.0 - clamp(q, 0.0, 0.999999), 1 / 12)
    end
end

mutable struct LearningState
    u::Vector{Float64}       # level of understanding, unteachable part included
    tacit::Vector{Float64}   # the part of it no one can be taught
    z::Vector{Float64}       # make-up: how far a being's reach is from the typical one
    age::Vector{Float64}     # months
    alive::BitVector
    records::Float64         # the highest teachable level held, unless destroyed
    offset::Float64          # the typical reach above (or below) what is known, fixed at the start: reach = min(R, R - offset + z)
end

reach_of(s::LearningState, b) = min(s.records, s.records - s.offset + s.z[b])
peak_of(s::LearningState) = max(s.records, maximum((s.u[b] for b in eachindex(s.u) if s.alive[b]); init = 0.0))
"The living's best teachable level."
teachable_peak(s::LearningState) = maximum((s.u[b] - s.tacit[b] for b in eachindex(s.u) if s.alive[b]); init = 0.0)

const LEARNING_EVENTS = (:destroy_records, :destroy_records_and_holders, :kill_holder, :unteachable_find, :falsify)
const LEARNING_SOURCES = (:school, :adult, :work, :reading, :research)

"""
    run_learning(p = LearningParams(); n = 120, steps = 120, seed, ages, deaths, events = [])

People alone, one month a step: school, adult classes, work, the top tenth reading the records, and rare finds by research; ages,
deaths and births from the tables given (`ages`: people by single year of age; `deaths`: deaths by single year of age). Teachers
are drawn from the top third of adults. Records hold the highest teachable level ever reached unless destroyed. `events` are
`(step, kind[, size, replacement])`, applied at the start of the step, for tests: `:destroy_records` (they are rewritten from what
the living hold), `:destroy_records_and_holders` (and every being within `size` of the records' level dies), `:kill_holder` (the
best living being dies), `:unteachable_find` (the best adult gains `size` that cannot be taught), `:falsify` (`size` is removed from
the records and from everyone who held it; `replacement` is then added to the records).

`monthly(state, gained, step, fell!)`, when given, may take understanding from the living after the month's learning.

Returns, per step from the start: `floor` (tenth percentile), `median`, `ninetieth` (adults), `best` (living), `records`, `peak`
(the higher of the last two); `peak_falls` as `(step, drop, cause)` with cause `:records_and_holders`, `:holder_died`,
`:falsified`, `:ageing` or `:unexplained`; `level_falls` (count and total by cause); `sources` (totals learned, per adult at the start);
`yearly_35_45` (mean yearly change of those aged 35 to 45, over three-year pairs); and the final `state`.
"""
function run_learning(p::LearningParams = LearningParams(); n::Integer = 120, steps::Integer = 120, seed, ages, deaths, events = [],
                      monthly = nothing)
    check(p)
    check(n >= 3 && steps >= 0, "at least three beings and a non-negative number of steps")
    check(length(ages) >= 1 && all(x -> isfinite(x) && x >= 0, ages) && det_sum(ages) > 0, "an age table")
    check(length(deaths) >= 1 && all(x -> isfinite(x) && x >= 0, deaths) && det_sum(deaths) > 0, "a table of deaths")
    check(all(e -> e[2] in LEARNING_EVENTS && 1 <= e[1] <= steps && all(isfinite, e[3:end]), events), "known events at steps of the run")
    srng, grng, trng, wrng = det_rng(seed, :uw13_start), det_rng(seed, :uw13_age), det_rng(seed, :uw13_teacher), det_rng(seed, :uw13_work)
    frng, drng, brng, irng = det_rng(seed, :uw13_find), det_rng(seed, :uw13_death), det_rng(seed, :uw13_birth), det_rng(seed, :uw13_inherit)
    month = 12.0
    grown_at, school_at = p.adult_age * month, p.school_start * month
    qm = monthly_death_risk(deaths)
    total_ages = det_sum(ages)
    age = map(1:n) do _
        x, c, k = rand(grng) * total_ages, 0.0, 0
        while k < length(ages) - 1 && x >= c + ages[k+1]
            c += ages[k+1]; k += 1
        end
        (k + rand(grng)) * month
    end
    z, start = learning_start(p, srng, n)
    base = p.mean0 + p.shortfall
    grown = age .>= grown_at
    check(any(grown), "at least one adult at the start")
    R = maximum(start[grown])
    s = LearningState(zeros(n), zeros(n), z, age, trues(n), R, R - base)
    for b in 1:n
        s.u[b] = grown[b] ? min(start[b], R) : reach_of(s, b) * learning_norm(s.age[b], p)
    end
    founders = count(grown)
    series = (floor = Float64[], median = Float64[], ninetieth = Float64[], best = Float64[], records = Float64[], peak = Float64[],
              alive = Int[])
    peak_falls = @NamedTuple{step::Int, drop::Float64, cause::Symbol}[]
    level_falls = Dict{Symbol,@NamedTuple{count::Int, total::Float64}}()
    src = Dict(k => 0.0 for k in LEARNING_SOURCES)
    snaps = Tuple{Vector{Float64},Vector{Float64},BitVector}[]
    record!() = begin
        ad = [s.u[b] for b in eachindex(s.u) if s.alive[b] && s.age[b] >= grown_at]
        push!(series.floor, floor_quantile(ad, 0.1)); push!(series.median, det_median(ad)); push!(series.ninetieth, floor_quantile(ad, 0.9))
        push!(series.best, maximum(s.u[b] for b in eachindex(s.u) if s.alive[b])); push!(series.records, s.records)
        push!(series.peak, peak_of(s)); push!(series.alive, count(s.alive))
    end
    snap!() = push!(snaps, (copy(s.u), copy(s.age), copy(s.alive)))
    fell!(b, amount, cause) = begin
        old = get(level_falls, cause, (count = 0, total = 0.0))
        level_falls[cause] = (count = old.count + 1, total = old.total + amount)
    end
    last_peak = peak_of(s)
    watch!(t, cause) = begin
        now = peak_of(s)
        now < last_peak && push!(peak_falls, (step = t, drop = last_peak - now, cause = cause))
        last_peak = now
    end
    # a fall from a death is explained only by the loss of what no one else could hold
    death_cause(dead) = any(b -> s.tacit[b] > 0 && s.u[b] >= last_peak, dead) ? :holder_died : :unexplained
    rewrite!() = (s.records = max(s.records, teachable_peak(s)))
    record!(); snap!()
    for t in 1:steps
        for e in events
            e[1] == t || continue
            kind = e[2]
            living = findall(s.alive)
            if kind == :destroy_records
                s.records = teachable_peak(s)
                watch!(t, :records_and_holders)     # only what had no living holder left can be lost here
            elseif kind == :destroy_records_and_holders
                within = length(e) >= 3 ? e[3] : 0.0
                for b in living
                    s.u[b] - s.tacit[b] >= s.records - within && (s.alive[b] = false)
                end
                s.records = teachable_peak(s)
                watch!(t, :records_and_holders)
            elseif kind == :kill_holder
                b = living[argmax(s.u[living])]
                s.alive[b] = false
                cause = death_cause([b])
                watch!(t, cause)
            elseif kind == :unteachable_find
                ad = [b for b in living if s.age[b] >= grown_at]
                b = ad[argmax(s.u[ad])]
                s.u[b] += e[3]; s.tacit[b] += e[3]; src[:research] += e[3]
                watch!(t, :unexplained)
            else    # :falsify
                removed, replacement = e[3], length(e) >= 4 ? e[4] : 0.0
                check(removed >= 0 && replacement >= 0, "a falsification removes and replaces non-negative amounts")
                left = s.records - removed
                for b in living
                    over = s.u[b] - s.tacit[b] - left
                    over > 0 && (s.u[b] -= over; fell!(b, over, :falsified))
                end
                s.records = left + replacement
                watch!(t, :falsified)
            end
        end
        living = findall(s.alive)
        ad = [b for b in living if s.age[b] >= grown_at]
        kids = [b for b in living if s.age[b] < grown_at && s.age[b] >= school_at]
        du = zeros(length(s.u))
        if !isempty(ad)
            learning_month!(s, p, du, src, ad, kids, trng, wrng, frng)
            for b in living
                du[b] < 0 && fell!(b, -du[b], :unexplained)
                s.u[b] += du[b]
            end
        end
        rewrite!()
        watch!(t, :unexplained)
        if monthly !== nothing      # what takes understanding outside learning (`body.jl`): after the records, which it never lowers
            monthly(s, du, t, fell!)
            watch!(t, :ageing)
        end
        for b in living
            s.age[b] += 1.0
        end
        dead = Int[]
        for b in living
            rand(drng) < qm[min(floor(Int, s.age[b] / month), length(qm) - 1)+1] && push!(dead, b)
        end
        nb = learning_poisson(brng, p.births / month * length(living))
        parents = [b for b in ad if !(b in dead)]
        cause = death_cause(dead)
        for b in dead
            s.alive[b] = false
        end
        watch!(t, cause)
        if !isempty(parents)
            for _ in 1:nb
                par = parents[rand(irng, 1:length(parents))]
                push!(s.z, p.heritability * s.z[par] + sqrt(p.makeup * p.makeup * (1.0 - p.heritability * p.heritability)) * randn(irng))
                push!(s.u, 0.0); push!(s.tacit, 0.0); push!(s.age, 0.0); push!(s.alive, true)
            end
        end
        record!()
        t % 12 == 0 && snap!()
    end
    (series..., peak_falls = peak_falls, level_falls = level_falls,
     sources = NamedTuple{LEARNING_SOURCES}(Tuple(src[k] / founders for k in LEARNING_SOURCES)),
     yearly_35_45 = yearly_change(snaps, 35.0, 45.0), state = s)
end

"A founder's make-up and starting level: the typical reach plus its make-up, less a missed opportunity (exponential)."
function learning_start(p::LearningParams, srng, n::Integer)
    z = [p.makeup * randn(srng) for _ in 1:n]
    shortfall = [-p.shortfall * det_log(1.0 - rand(srng)) for _ in 1:n]
    z, p.mean0 + p.shortfall .+ z .- shortfall
end

"The share of its reach a child of `age` months holds after its schooling so far: the age norm a child's level is read against."
learning_norm(age::Real, p::LearningParams) = 1.0 - det_exp(-p.learn_rate * max(age / 12.0 - p.school_start, 0.0))

"The mean lead a being has over itself to gain from a random grown colleague, capped by its reach."
function expected_lead(known::Vector{Float64}, reach::Float64, b::Integer, ad)
    lead = 0.0
    for c in ad
        lead += learning_gain(known[b], reach, known[c], 1.0)
    end
    lead / length(ad)
end

"""
    learning_month!(s, p, du, src, ad, kids, trng, wrng, frng; work = true) -> finds

A month of learning for the grown `ad` and the children of school age `kids`, added to `du` and to the totals `src`: school,
adult classes, work (`work = false` where actions are the work), the top tenth reading the records, and finds by research.
"""
function learning_month!(s::LearningState, p::LearningParams, du, src, ad, kids, trng, wrng, frng; work::Bool = true, used = nothing)
    month = 12.0
    order = sort(ad; by = b -> (-s.u[b], b))
    teachers = order[1:max(1, floor(Int, length(ad) * p.teach_top))]
    readers = order[1:max(1, floor(Int, length(ad) * p.read_top))]
    known = s.u .- s.tacit
    reach = [reach_of(s, b) for b in 1:length(s.u)]
    # `used` (UW16 step 3.4), where given, takes those a lesson or a record taught and those who taught them; it draws nothing.
    mark(b) = (used !== nothing && (used[b] = true))
    function lesson!(b, share)
        c = teachers[rand(trng, 1:length(teachers))]
        d = learning_gain(known[b], reach[b], known[c], share)
        d > 0 && (mark(b); mark(c))
        d
    end
    for b in kids
        d = lesson!(b, p.learn_rate / month)
        du[b] += d; src[:school] += d
    end
    for b in ad
        d = lesson!(b, p.learn_rate / month * p.adult_share)
        du[b] += d; src[:adult] += d
    end
    if work
        for b in ad
            k = learning_poisson(wrng, p.contacts)
            k == 0 && continue
            d = p.work_rate * k * expected_lead(known, reach[b], b, ad)
            du[b] += d; src[:work] += d
        end
    end
    for b in readers
        d = learning_gain(known[b] + du[b], reach[b], s.records, p.learn_rate / month * p.read_rate)
        du[b] += d; src[:reading] += d
        d > 0 && mark(b)
    end
    finds = learning_poisson(frng, p.find_rate / month / p.find_step)
    for _ in 1:finds
        b = readers[rand(frng, 1:length(readers))]
        if rand(frng) < p.teachable
            s.records += p.find_step
            d = min(p.find_step, learning_gain(known[b] + du[b], Inf, s.records, 1.0))
        else
            d = p.find_step
            s.tacit[b] += d
        end
        du[b] += d; src[:research] += d
    end
    finds
end

"Mean yearly change of those aged `lo` to `hi` at the first of two yearly snapshots three years apart, averaged over the pairs."
function yearly_change(snaps, lo, hi)
    means = Float64[]
    for y in 1:length(snaps)-3
        u0, a0, live0 = snaps[y]
        u1, _, live1 = snaps[y+3]
        d = [u1[b] - u0[b] for b in eachindex(u0) if live0[b] && live1[b] && lo <= a0[b] / 12 < hi]
        isempty(d) || push!(means, det_mean(d) / 3)
    end
    isempty(means) ? NaN : det_mean(means)
end

"""
    freedom_ok(pred, t, p) -> Bool

Freedom's harm gate on a proposal as its proposer predicts it (8.238; Lean `fr_gate_ref`): a predicted loss of understanding
above `p.lasting_harm` SD is lasting harm, a dip of happiness is passing harm (never refused alone), and necessary harm, where
the plan's value exceeds what it hurts, passes. Nothing in this world can yet injure or kill by an action.
"""
function freedom_ok(pred::ToyPlan, t::ToyParams, p::LearningParams)
    any(<(0), pred.du) || any(<(0), pred.dh) || return true
    hurt = -plan_value(ToyPlan(min.(pred.du, 0.0), min.(pred.dh, 0.0)), t)
    lasting = any(<(-p.lasting_harm * p.sd), pred.du)
    fr_gate(plan_value(pred, t), hurt, 0.0, 0.0, lasting ? 1.0 : 0.0, any(<(0), pred.dh) ? 1.0 : 0.0, 0.0; confidence = 1.0)
end

"Median by the average of the two middle values."
function det_median(x)
    v = sort(x)
    k = length(v)
    isodd(k) ? v[(k+1)÷2] : (v[k÷2] + v[k÷2+1]) / 2
end
