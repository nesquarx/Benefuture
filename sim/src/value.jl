# Assessment (L48), signed synergy (L13), harm weight (L61) and value on a being (L73),
# computed by the Lean reference (`As_ref`, `Sy_signed_ref`, `HaWt_ref`, `V_ref`).

"Priority weights of the harm tiers, irreparable first, read from `harmSchedule_ref` at load."
const HARM_SCHEDULE = Float64[]

function load_harm_schedule!()
    n = @lccall(sym(:bf_harm_schedule_len), Csize_t, (Ptr{Cvoid},), Ptr{Cvoid}(1))
    empty!(HARM_SCHEDULE)
    for i in 0:(n - 1)
        push!(HARM_SCHEDULE, @lccall(sym(:bf_harm_schedule_at), Float64, (Csize_t,), i))
    end
end

"""
    assess(predicted, counter, measured; t, t0, th)

`As = ((t ≤ t0 ? predicted : measured) − counter) / th`: the action against not acting, in units
of the context's threshold of significance. Before or at t0 only the prediction exists.
"""
function assess(predicted::Real, counter::Real, measured::Real; t::Real, t0::Real, th::Real)
    check(all(isfinite, (predicted, counter, measured, t, t0, th)), "inputs must be finite")
    check(th > 0, "threshold of significance must be positive")
    @lccall(sym(:bf_as), Float64, (Float64, Float64, Float64, Float64, Float64, Float64),
          predicted, counter, measured, t, t0, th)
end

"""
    signed_synergy(items; λ, κ, qp, qm)

Sy over signed items `(x, w₊, w₋)`: gains enter Φ₊ with w₊, losses enter Φ₋ with |x| and w₋.
"""
function signed_synergy(items; λ::Real, κ::Real, qp::Real, qm::Real)
    for (x, wp, wn) in items
        all(isfinite, (x, wp, wn)) || throw(ArgumentError("item ($x, $wp, $wn) must be finite"))
        wp >= 0 && wn >= 0 || throw(ArgumentError("item ($x, $wp, $wn) must have non-negative weights"))
    end
    check(all(isfinite, (λ, κ, qp, qm)), "parameters must be finite")
    check(λ >= 0 && κ >= 0 && qp > 0 && qm > 0, "λ, κ non-negative and exponents positive")
    @lccall(sym(:bf_sy_signed), Float64,
          (Ptr{Cvoid}, Ptr{Cvoid}, Ptr{Cvoid}, Float64, Float64, Float64, Float64),
          floatarray([x for (x, _, _) in items]), floatarray([w for (_, w, _) in items]),
          floatarray([w for (_, _, w) in items]), λ, κ, qp, qm)
end

"""
    harm_weight(tiers; λ, κ = bootstrap_params()[10], q = bootstrap_params()[11])

`Ha_wt = 1 + Sy_{κ, q}(tiers)` over `(severity, priority weight)` pairs; 1 when there is no
harm, rising with severity.
"""
function harm_weight(tiers; λ::Real, κ::Real = bootstrap_params()[10], q::Real = bootstrap_params()[11])
    check_items(tiers)
    check(isfinite(λ) && λ >= 0, "λ must be finite and non-negative")
    check(isfinite(κ) && κ >= 0 && isfinite(q) && q > 1, "κ must be non-negative and q > 1")
    @lccall(sym(:bf_ha_wt_params), Float64, (Ptr{Cvoid}, Ptr{Cvoid}, Float64, Float64, Float64),
          floatarray(mags(tiers)), floatarray(weights(tiers)), λ, κ, q)
end

"""
    value_on_being(u, h, n; harm_wt, α, β, γ, λ, qp, qm)

`V = Sy_{κ=2}([(U, α, Ha_wt), (H, β, α·Ha_wt), (N, γ, γ)])` over assessed changes: gains weigh by
priority, losses by priority scaled by the harm weight.
"""
function value_on_being(u::Real, h::Real, n::Real; harm_wt::Real,
                        α::Real, β::Real, γ::Real, λ::Real, qp::Real, qm::Real)
    check(all(isfinite, (u, h, n, λ, qp, qm)), "inputs must be finite")
    check(isfinite(harm_wt) && harm_wt >= 1, "harm weight must be at least 1")
    check(1 > α > β > γ > 0, "priorities must satisfy 1 > α > β > γ > 0")
    check(λ >= 0 && qp > 0 && qm > 0, "λ non-negative and exponents positive")
    @lccall(sym(:bf_v), Float64,
          (Float64, Float64, Float64, Float64, Float64, Float64, Float64, Float64, Float64, Float64),
          u, h, n, α, β, γ, harm_wt, λ, qp, qm)
end

"""
    fr_gate(value, hurt, irreparable, irreversible, longterm, passing, time_loss; confidence) -> Bool

Freedom's gate on a proposal (Lean `fr_gate_ref`, 8.238): necessary harm (the plan's `value` above what it `hurt`s) passes;
other harm passes as `fr_permissible` allows by kind.
"""
function fr_gate(value::Real, hurt::Real, irreparable::Real, irreversible::Real, longterm::Real, passing::Real, time_loss::Real; confidence::Real)
    check(all(isfinite, (value, hurt, irreparable, irreversible, longterm, passing, time_loss, confidence)) && 0 <= confidence <= 1, "finite inputs, confidence in [0, 1]")
    @lccall(sym(:bf_fr_gate), UInt8, (Float64, Float64, Float64, Float64, Float64, Float64, Float64, Float64),
            value, hurt, irreparable, irreversible, longterm, passing, time_loss, confidence) == 0x01
end

"""
    fr_permissible(irreparable, irreversible, longterm, passing, time_loss; confidence, th_conf, th_high, severities) -> Bool

The freedom gate on an action's predicted harm by kind (L136; Lean `fr_permissible_ref`): established
harm (predicted with confidence at least `th_conf`, long-term or worse) is impermissible, and so is harm
whose confidence times severity is too high.
"""
function fr_permissible(irreparable::Real, irreversible::Real, longterm::Real, passing::Real, time_loss::Real;
                        confidence::Real,
                        th_conf::Real = bootstrap_params()[18],
                        th_high::Real = bootstrap_params()[19],
                        severities = bootstrap_params()[20:24])
    check(all(x -> isfinite(x) && x >= 0, (irreparable, irreversible, longterm, passing, time_loss)) && 0 <= confidence <= 1,
          "harm amounts non-negative, confidence in [0, 1]")
    check(0 < th_conf <= 1 && th_high > 0 && length(severities) == 5 && all(x -> isfinite(x) && x > 0, severities),
          "freedom gate thresholds must be positive and severities positive")
    @lccall(sym(:bf_fr_permissible_params), UInt8,
          (Float64, Float64, Float64, Float64, Float64, Float64, Float64, Float64, Float64, Float64, Float64, Float64, Float64),
          irreparable, irreversible, longterm, passing, time_loss, confidence,
          th_conf, th_high, severities[1], severities[2], severities[3], severities[4], severities[5]) == 1
end

"""
    tier_schedules() -> (u, h, n)

The default priority tier schedules from the Lean reference (8.129; governed thresholds, each may be governed per
domain and passed to `tiered_value` as `su`, `sh`, `sn`).
"""
tier_schedules() = Tuple([@lccall(sym(:bf_tier_schedule_at), Float64, (Csize_t, Csize_t), w, i) for i in 0:5] for w in 0:2)

"""
    tiered_value(u, h, n; harm_wt, α, β, γ, λ, qp, qm, su, sh, sn)

V over priority tiers (author ruling 8.129; Lean `tiered_value_sched_ref`): `u`, `h`, `n` are six-tier change
vectors in priority order (understanding: peak, teachable, meta, median, floor, undirected; happiness: eudaimonic,
shareable, satisficing, baseline, median, peak; novelty: paradigm, point of view, chaotic, incremental, perilous,
trivial). Each is synthesised by synergy over its tier schedule (`su`, `sh`, `sn`: governed coefficients, the
reference defaults unless a domain governs its own), then combined as in `value_on_being`.
"""
function tiered_value(u::AbstractVector{<:Real}, h::AbstractVector{<:Real}, n::AbstractVector{<:Real}; harm_wt::Real,
                      α::Real, β::Real, γ::Real, λ::Real, qp::Real, qm::Real,
                      su = tier_schedules()[1], sh = tier_schedules()[2], sn = tier_schedules()[3])
    check(length(u) == 6 && length(h) == 6 && length(n) == 6, "six tiers each for understanding, happiness and novelty")
    check(all(s -> length(s) == 6 && all(w -> isfinite(w) && 0 <= w < 1, s) && issorted(s; rev = true), (su, sh, sn)),
          "tier schedules: six weights in [0, 1), in priority order")
    check(all(isfinite, u) && all(isfinite, h) && all(isfinite, n) && all(isfinite, (λ, qp, qm)), "inputs must be finite")
    check(isfinite(harm_wt) && harm_wt >= 1, "harm weight must be at least 1")
    check(1 > α > β > γ > 0, "priorities must satisfy 1 > α > β > γ > 0")
    check(λ >= 0 && qp > 0 && qm > 0, "λ non-negative and exponents positive")
    @lccall(sym(:bf_tiered_value_sched), Float64,
          (Ptr{Cvoid}, Ptr{Cvoid}, Ptr{Cvoid}, Ptr{Cvoid}, Ptr{Cvoid}, Ptr{Cvoid}, Float64, Float64, Float64, Float64, Float64, Float64, Float64),
          floatarray(Float64.(u)), floatarray(Float64.(h)), floatarray(Float64.(n)),
          floatarray(Float64.(su)), floatarray(Float64.(sh)), floatarray(Float64.(sn)), α, β, γ, harm_wt, λ, qp, qm)
end

"""
    meta_multiplier(level; amp = 1.0, peak = 2.0, width = 1.0)

How much a meta level's understanding compounds (author, 2026-11-08, on 8.131; Lean `meta_multiplier_ref`): a bell curve
over levels, peaking at practical meta levels and fading as they grow abstract. Governed; defaults are judgment.
"""
meta_multiplier(level::Real; amp::Real = 1.0, peak::Real = 2.0, width::Real = 1.0) =
    @lccall(sym(:bf_meta_multiplier), Float64, (Float64, Float64, Float64, Float64), Float64(level), Float64(amp), Float64(peak), Float64(width))
