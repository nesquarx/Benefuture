# The body by the month (UW16 stage 1; BACKPROPAGATION 8.63, 8.235, 8.237 S1, 8.250; probe P108): a shortfall of food thins the
# body and adds to the chance of death, age takes understanding, and learning that is not used fades. A module on its own, not yet
# wired into the whole world. The rules are Lean's (`BenefutureReference/Body.lean`); no rule reads or writes a record, so what
# was teachable can be learned again. Levels are in the units of `learning.jl` (`sd` a standard deviation of adults).
# Figures, sources and back-tests: `docs/CALIBRATION.md` section 14.

"""
    BodyParams(; ...)

World figures of the body (none is a governed threshold).

Hunger (`docs/CALIBRATION.md` 14.1):
- `sens` 2.0, `weight_keep` 0.5: with a share `f` of the food needed, weight closes on `1 - (1 - f) / sens`, keeping `weight_keep`
  of the distance each month (fitted to the Minnesota semi-starvation and to the 1981 hunger strikes).
- `onset` 0.28, `scale` 75: the extra monthly hazard of death is `scale * (loss - onset)^2` above `onset` of weight lost.
- `young`, `young_until`: hazard multiple under 5 years (2.9). `old`, `old_from`, `old_to`: 13.5 from 65, rising from 40.
- `infant_before` 1, `infant_onset` 0.2, `infant_harm` 1.0: lasting loss of reach (SD), once, for hunger in the first year.
- `food_share` 0.30: food's share of basics; food is met first.

Ageing: `rate` 0.208 SD a decade at `ref` 75 years, growing by `accel` 0.103 a decade a decade (zero before about 55).
Forgetting: a share `held` 1/3 of what is learned stays for good; the rest, unused, keeps `fade_keep` of itself a month (half
gone in a year). What is in use settles at that same rate and is then held for good, so long schooling stays (8.273).

In the living world (`m3c.jl`, `pop_body`; probe P109): `use` is the share of a grown being's learning in use (a parameter until
people work, `docs/CALIBRATION.md` 14.3; a being not yet grown has all of it in use, an assumption), and `hunger` switches hunger
off.

Noise (each on its own stream): `intake_σ` relative error of a person's shortfall in a month, `frail_σ` log spread of hunger
hazard between people (mean one), `age_σ` log spread of ageing rates (mean one). `ageing`, `forgetting` switch those off.
"""
Base.@kwdef struct BodyParams
    sens::Float64 = 2.0
    weight_keep::Float64 = 0.5
    onset::Float64 = 0.28
    scale::Float64 = 75.0
    young::Float64 = 2.9
    young_until::Float64 = 5.0
    old::Float64 = 13.5
    old_from::Float64 = 40.0
    old_to::Float64 = 65.0
    infant_before::Float64 = 1.0
    infant_onset::Float64 = 0.2
    infant_harm::Float64 = 1.0
    food_share::Float64 = 0.30
    rate::Float64 = 0.208
    accel::Float64 = 0.103
    ref::Float64 = 75.0
    held::Float64 = 1 / 3
    fade_keep::Float64 = det_pow(0.5, 1 / 12)
    intake_σ::Float64 = 0.1
    frail_σ::Float64 = 0.3
    age_σ::Float64 = 0.3
    ageing::Bool = true
    forgetting::Bool = true
    use::Float64 = 0.5
    hunger::Bool = true
end

function check(p::BodyParams)
    vals = [getfield(p, f) for f in fieldnames(BodyParams) if !(getfield(p, f) isa Bool)]
    check(all(x -> isfinite(x) && x >= 0, vals), "body figures finite and non-negative")
    check(p.sens > 0 && p.weight_keep <= 1 && p.held <= 1 && p.fade_keep <= 1 && 0 < p.food_share <= 1 && p.use <= 1, "shares in range")
    check(p.old >= 1 && p.old_from < p.old_to, "old-age hazard at least the adult one, rising over a span")
end

body_weight(w, intake, p::BodyParams) =
    @lccall(sym(:bf_body_weight), Float64, (Float64, Float64, Float64, Float64), w, intake, p.sens, p.weight_keep)
hunger_age(years, p::BodyParams) = @lccall(sym(:bf_hunger_age), Float64, (Float64, Float64, Float64, Float64, Float64, Float64),
    years, p.young, p.young_until, p.old, p.old_from, p.old_to)
hunger_risk(loss, mult, p::BodyParams) =
    @lccall(sym(:bf_hunger_risk), Float64, (Float64, Float64, Float64, Float64), loss, p.onset, p.scale, mult)
"The chance of death with the life table's `q` and an independent `extra`; with none it is `q` itself, bit for bit."
death_chance(q::Real, extra::Real) = @lccall(sym(:bf_death_chance), Float64, (Float64, Float64), q, extra)
ageing_loss(years, p::BodyParams) =
    @lccall(sym(:bf_ageing_loss), Float64, (Float64, Float64, Float64, Float64), years, p.rate, p.accel, p.ref)
fade(fragile, use, p::BodyParams) = @lccall(sym(:bf_fade), Float64, (Float64, Float64, Float64), fragile, p.fade_keep, use)
part_of(loss, part, whole) = @lccall(sym(:bf_part), Float64, (Float64, Float64, Float64), loss, part, whole)
infant_harm(years, loss, p::BodyParams) = @lccall(sym(:bf_infant_harm), Float64, (Float64, Float64, Float64, Float64, Float64),
    years, loss, p.infant_before, p.infant_onset, p.infant_harm)

"The share of food unmet when a share `basics` of everyone's basics is delivered and food is met first."
food_shortfall(basics::Real, p::BodyParams = BodyParams()) = clamp(1.0 - basics / p.food_share, 0.0, 1.0)

"What the body carries from month to month. `weight` 1 is a being's usual weight; `fragile` is learning still open to forgetting."
mutable struct BodyState
    weight::Vector{Float64}
    fragile::Vector{Float64}
    frail::Vector{Float64}       # its hunger hazard against the typical
    pace::Vector{Float64}        # its rate of ageing against the typical
    harmed::BitVector            # the infant harm was already charged
    intake_rng::DetRNG
    frail_rng::DetRNG
    pace_rng::DetRNG
end

function BodyState(n::Integer, p::BodyParams = BodyParams(); seed)
    check(p)
    s = BodyState(Float64[], Float64[], Float64[], Float64[], BitVector(),
                  det_rng(seed, :body_intake), det_rng(seed, :body_frail), det_rng(seed, :body_age))
    grow_body!(s, n, p)
end

"Beings added up to `n`, each with its own frailty and pace of ageing."
function grow_body!(s::BodyState, n::Integer, p::BodyParams)
    spread(rng, σ) = (z = randn(rng); det_exp(σ * z - σ * σ / 2))
    while length(s.weight) < n
        push!(s.weight, 1.0); push!(s.fragile, 0.0); push!(s.harmed, false)
        push!(s.frail, spread(s.frail_rng, p.frail_σ)); push!(s.pace, spread(s.pace_rng, p.age_σ))
    end
    s
end

"""
    body_step!(s, p; years, u, tacit, shortfall, gained, use, alive, sd = 10.0) -> NamedTuple

One month. For every being `b` alive: `years[b]` its age, `u[b]` its understanding (this month's learning included) and `tacit[b]` the unteachable part of it,
`shortfall[b]` the share of its food unmet, `gained[b]` what it learned this month, `use[b]` the share of its learning in use
(1: taught or practised). Returns, per being: `risk`, the extra chance of death this month (combine with the life table by
`death_chance`); `ageing` and `forgetting`, understanding lost by cause, to be taken from `u`; `tacit_ageing`, the part of
`ageing` that falls on the unteachable part (forgetting takes none of it); `lasting`, a loss of reach in SD from hunger in
infancy. Nothing is written to `u` or to any record. The state carries weight (the depth and length of a shortfall together).
"""
function body_step!(s::BodyState, p::BodyParams; years, u, tacit, shortfall, gained, use, alive = trues(length(u)), sd::Real = 10.0)
    n = length(u)
    check(all(length(x) == n for x in (years, tacit, shortfall, gained, use, alive)), "one entry a being")
    check(all(x -> 0 <= x <= 1, shortfall) && all(x -> 0 <= x <= 1, use) && sd > 0, "shortfall and use shares, a positive scale")
    grow_body!(s, n, p)
    risk, ageing, forgetting, tacit_ageing, lasting = zeros(n), zeros(n), zeros(n), zeros(n), zeros(n)
    for b in 1:n
        z = randn(s.intake_rng)     # drawn for everyone, so no one's shortfall moves another's draws
        alive[b] || continue
        short = clamp(shortfall[b] * (1.0 + p.intake_σ * z), 0.0, 1.0)
        s.weight[b] = body_weight(s.weight[b], 1.0 - short, p)
        loss = 1.0 - s.weight[b]
        risk[b] = hunger_risk(loss, s.frail[b] * hunger_age(years[b], p), p)
        if !s.harmed[b]
            lasting[b] = infant_harm(years[b], loss, p)
            s.harmed[b] = lasting[b] > 0
        end
        if p.ageing
            ageing[b] = min(ageing_loss(years[b], p) * s.pace[b] * sd, max(u[b], 0.0))
            tacit_ageing[b] = part_of(ageing[b], tacit[b], u[b])
        end
        if p.forgetting
            taught = max(u[b] - tacit[b] - (ageing[b] - tacit_ageing[b]), 0.0)
            forgetting[b] = min(fade(s.fragile[b], use[b], p), taught)
            settled = fade(s.fragile[b], 1.0 - use[b], p)     # what is in use settles at the rate what is unused fades (8.273)
            left = s.fragile[b] - part_of(ageing[b], s.fragile[b], u[b]) - forgetting[b] - settled + (1.0 - p.held) * max(gained[b], 0.0)
            s.fragile[b] = clamp(left, 0.0, taught - forgetting[b])
        end
    end
    (risk = risk, ageing = ageing, forgetting = forgetting, tacit_ageing = tacit_ageing, lasting = lasting)
end
