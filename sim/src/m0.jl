# Toy model M0: the oversimplified first rung of the model ladder.
#
# World (this file): a fixed population with levels of understanding (u) and happiness (h); each
# step offers a menu of random plans, each touching a random share of beings; measurement is
# perfect, so assessed changes are the true changes in units of the threshold; every loss counts
# as passing harm. Rules (Lean, through the bridge): value on a being, harm weight, floors and
# G's choice. Novelty, reality's scope and the distribution term D are absent here.

# using Random, Statistics provided selectively by BenefutureSim

"Parameters of M0. `q` is the floor quantile, `th` the threshold of significance."
struct ToyParams
    n::Int
    steps::Int
    plans::Int
    q::Float64
    th::Float64
    touch::Tuple{Float64,Float64}
    shift::Float64
    spread::Float64
    gp::NamedTuple{(:α, :β, :γ, :λ, :qp, :qm),NTuple{6,Float64}}
    lasting::Float64    # how much more a lasting change of understanding counts than a passing one (8.116); 1 in the toy worlds
end

ToyParams(n, steps, plans, q, th, touch, shift, spread, gp) = ToyParams(n, steps, plans, q, th, touch, shift, spread, gp, 1.0)

function ToyParams(; n = 200, steps = 100, plans = 20, q = 0.1, th = 1.0, touch = (0.05, 0.3),
                   shift = 0.5, spread = 1.0, gp = (α = 0.8, β = 0.6, γ = 0.4, λ = 0.5, qp = 1.1, qm = 1.5), lasting = 1.0)
    check(n >= 1, "n must be at least 1")
    check(steps >= 0 && plans >= 0, "steps and plans must be non-negative")
    check(0 <= q <= 1, "q must lie in [0, 1]")
    check(th > 0, "threshold must be positive")
    check(0 <= touch[1] <= touch[2] <= 1, "touch must be an interval within [0, 1]")
    check(shift >= 0 && spread >= 0, "shift and spread must be non-negative")
    ToyParams(n, steps, plans, q, th, touch, shift, spread, NamedTuple{(:α, :β, :γ, :λ, :qp, :qm)}(Float64.(values(gp))), Float64(lasting))
end

"`du` at its lasting value (unchanged at `lasting = 1`)."
lasting_du(du, p::ToyParams) = p.lasting == 1 ? du : p.lasting .* du

mutable struct ToyState
    u::Vector{Float64}
    h::Vector{Float64}
end

toy_state(p::ToyParams, rng::AbstractRNG) = ToyState(5 .+ randn(rng, p.n), 5 .+ randn(rng, p.n))
toy_state(p::ToyParams; seed) = toy_state(p, Xoshiro(seed))

"A plan's change to every being's understanding and happiness."
struct ToyPlan
    du::Vector{Float64}
    dh::Vector{Float64}
end

function random_plan(rng::AbstractRNG, p::ToyParams)
    share = p.touch[1] + rand(rng) * (p.touch[2] - p.touch[1])
    mask = rand(rng, p.n) .< share
    μu, μh = p.shift * randn(rng), p.shift * randn(rng)
    ToyPlan(mask .* (μu .+ p.spread .* randn(rng, p.n)), mask .* (μh .+ p.spread .* randn(rng, p.n)))
end

"V on one being of assessed changes `du`, `dh` (in units of the threshold); every loss is passing harm."
function being_value(du::Real, dh::Real, p::ToyParams)
    passing = 4  # tier index of passing harm in HARM_SCHEDULE
    tiers = [(i == passing ? abs(min(du, 0)) + abs(min(dh, 0)) : 0.0, w) for (i, w) in enumerate(HARM_SCHEDULE)]
    value_on_being(du, dh, 0.0; harm_wt = harm_weight(tiers; λ = p.gp.λ), p.gp...)
end

"Σ V over the beings a plan touches; in M0 every loss is passing harm (Lean `plan_value_ref`, one call per plan)."
function plan_value(plan::ToyPlan, p::ToyParams)
    passing = 4  # tier index of passing harm in HARM_SCHEDULE
    gp, bp = p.gp, bootstrap_params_view()
    κ, q = bp[10], bp[11]
    check(all(isfinite, plan.du) && all(isfinite, plan.dh), "inputs must be finite")
    check(isfinite(gp.λ) && gp.λ >= 0, "λ must be finite and non-negative")
    check(isfinite(κ) && κ >= 0 && isfinite(q) && q > 1, "κ must be non-negative and q > 1")
    check(1 > gp.α > gp.β > gp.γ > 0, "priorities must satisfy 1 > α > β > γ > 0")
    check(gp.λ >= 0 && gp.qp > 0 && gp.qm > 0, "λ non-negative and exponents positive")
    n = min(length(plan.du), length(plan.dh))
    nnz = 0
    for i in 1:n
        (plan.du[i] != 0.0 || plan.dh[i] != 0.0) && (nnz += 1)
    end
    nnz == 0 && return 0.0
    du_nz = Vector{Float64}(undef, nnz)
    dh_nz = Vector{Float64}(undef, nnz)
    k = 0
    lasting = p.lasting
    for i in 1:n
        dui = plan.du[i]; dhi = plan.dh[i]
        if dui != 0.0 || dhi != 0.0
            k += 1
            du_nz[k] = lasting == 1.0 ? dui : lasting * dui
            dh_nz[k] = dhi
        end
    end
    @lccall(sym(:bf_plan_value), Float64,
          (Ptr{Cvoid}, Ptr{Cvoid}, Ptr{Cvoid}, Float64, Csize_t, Float64, Float64, Float64, Float64, Float64, Float64, Float64, Float64),
          floatarray(du_nz), floatarray(dh_nz), floatarray(HARM_SCHEDULE), Float64(p.th), Csize_t(passing - 1),
          gp.α, gp.β, gp.γ, gp.λ, κ, q, gp.qp, gp.qm)
end

"""
    certain_change(u, h, sizes, size, p) -> (du, dh, ev, at_mean)

Lean `certain_change_ref` (8.227): the per-being change whose value equals the mean value over the recorded outcomes, each
recorded change `u`, `h` taken per unit of its plan's magnitude `sizes` times this plan's `size`.
"""
function certain_change(u::AbstractVector{<:Real}, h::AbstractVector{<:Real}, sizes::AbstractVector{<:Real}, size::Real, p::ToyParams)
    passing = 4  # as `plan_value`
    gp, bp = p.gp, bootstrap_params_view()
    κ, q = bp[10], bp[11]
    check(length(u) == length(h) == length(sizes) && all(isfinite, u) && all(isfinite, h) && all(isfinite, sizes) && isfinite(size) && size >= 0, "finite records of one length")
    r = lean_floats(@lccall(sym(:bf_certain_change), Ptr{Cvoid},
          (Ptr{Cvoid}, Ptr{Cvoid}, Ptr{Cvoid}, Float64, Float64, Ptr{Cvoid}, Csize_t, Float64, Float64, Float64, Float64, Float64, Float64, Float64, Float64),
          floatarray(u), floatarray(h), floatarray(sizes), Float64(size), Float64(p.th), floatarray(HARM_SCHEDULE), Csize_t(passing - 1),
          gp.α, gp.β, gp.γ, gp.λ, κ, q, gp.qp, gp.qm))
    (du = r[1], dh = r[2], ev = r[3], at_mean = r[4])
end

"""
    assessed_value(du, dh, p)

An outcome on one being: its understanding and happiness changes assessed against not acting
(As, L48, ex post: measured less counterfactual, here no change, over the threshold) and valued
together with V, so their synergy stays in the outcome.
"""
function assessed_value(du::Real, dh::Real, p::ToyParams)
    du == 0 && dh == 0 && return 0.0
    being_value(assess(0.0, 0.0, p.lasting * du; t = 1.0, t0 = 0.0, th = p.th), assess(0.0, 0.0, dh; t = 1.0, t0 = 0.0, th = p.th), p)
end

"""
    choose(state, plans, p) -> Int

G over inaction and `plans`: 1 for inaction, k + 1 for `plans[k]`.
"""
function choose(s::ToyState, plans, p::ToyParams; tiers::Bool = false, kinds = nothing, hprof = nothing, fr_ok = nothing)
    for plan in plans
        check(length(plan.du) == length(s.u) && length(plan.dh) == length(s.h), "plan must cover every being")
    end
    fu, fh, pu = floor_quantile(s.u, p.q), floor_quantile(s.h, p.q), maximum(s.u)
    values = [0.0; [tiers ? tiered_plan_value(plans[k], p, s.u, s.h; kind = kinds === nothing ? :ordinary : kinds[k], hprof) : plan_value(plans[k], p) for k in eachindex(plans)]]   # 8.129
    d_min_u = [0.0; [floor_quantile(s.u .+ plan.du, p.q) - fu for plan in plans]]
    d_min_h = [0.0; [floor_quantile(s.h .+ plan.dh, p.q) - fh for plan in plans]]
    d_max_u = [0.0; [maximum(s.u .+ plan.du) - pu for plan in plans]]
    i = fr_ok === nothing ? g_choose(values, zeros(length(values)), d_min_u, d_min_h, d_max_u) :
        first(g_choose_lexical_fr(values, zeros(length(values)), d_min_u, d_min_h, d_max_u, [true; fr_ok]))   # freedom's gate first (8.238); inaction passes
    i === nothing && error("inaction must always be admissible")
    i
end

"""
    run_m0(p; seed, central = true, p_act = 0.25, action_scale = 0.1, view_σ = 0.0, pred_σ = 0.0) -> NamedTuple

Run M0 for `p.steps` steps. Level series have `steps + 1` entries; `chosen` and `value` one per step.
With `central = false` (Item 2 D1), G is distributed per entity: each step each entity acts with
probability `p_act` on its own noisy view, considering scaled plans, and all chosen plans apply concurrently.
"""
function run_m0(p::ToyParams; seed, central::Bool = true, p_act::Real = 0.25, action_scale::Real = 0.1, view_σ::Real = 0.0, pred_σ::Real = 0.0)
    check(0 <= p_act <= 1 && all(x -> isfinite(x) && x >= 0, (action_scale, view_σ, pred_σ)),
          "p_act in [0, 1] and scales non-negative")
    rng = DetRNG(seed)
    vrng = central ? nothing : det_rng(seed, :views)
    s = toy_state(p, rng)
    tr = (floor_u = Float64[], floor_h = Float64[], median_u = Float64[], median_h = Float64[],
          mean_h = Float64[], peak_u = Float64[], chosen = Int[], value = Float64[])
    record!() = begin
        push!(tr.floor_u, floor_quantile(s.u, p.q)); push!(tr.floor_h, floor_quantile(s.h, p.q))
        push!(tr.median_u, median(s.u)); push!(tr.median_h, median(s.h))
        push!(tr.mean_h, mean(s.h)); push!(tr.peak_u, maximum(s.u))
    end
    record!()
    for _ in 1:p.steps
        if central
            plans = [random_plan(rng, p) for _ in 1:p.plans]
            i = choose(s, plans, p)
            push!(tr.chosen, i)
            push!(tr.value, i == 1 ? 0.0 : plan_value(plans[i - 1], p))
            if i > 1
                s.u .+= plans[i - 1].du
                s.h .+= plans[i - 1].dh
            end
        else
            total_du, total_dh, acted = zeros(p.n), zeros(p.n), 0
            n_opts = max(1, p.plans ÷ 4)
            for _ in 1:p.n
                rand(rng) < p_act || continue
                view = ToyState(s.u .+ view_σ .* randn(vrng, p.n), s.h .+ view_σ .* randn(vrng, p.n))
                opts = [random_plan(rng, p) for _ in 1:n_opts]
                scaled = [ToyPlan(action_scale .* pl.du, action_scale .* pl.dh) for pl in opts]
                predicted = [ToyPlan(pl.du .+ pred_σ .* action_scale .* randn(vrng, p.n) .* (pl.du .!= 0),
                                     pl.dh .+ pred_σ .* action_scale .* randn(vrng, p.n) .* (pl.dh .!= 0)) for pl in scaled]
                i = choose(view, predicted, p)
                i == 1 && continue
                acted += 1
                total_du .+= scaled[i - 1].du
                total_dh .+= scaled[i - 1].dh
            end
            s.u .+= total_du
            s.h .+= total_dh
            push!(tr.chosen, acted)
            push!(tr.value, plan_value(ToyPlan(total_du, total_dh), p))
        end
        record!()
    end
    tr
end

"Conj_FloorsRise over a trace: across every window of length w, neither floor falls."
floors_rise(tr; w::Int = 1) =
    all(tr.floor_u[t] <= tr.floor_u[t + w] && tr.floor_h[t] <= tr.floor_h[t + w] for t in 1:(length(tr.floor_u) - w))

"""
    tiered_plan_value(plan, p, u, h) -> Float64

Σ V over the beings a plan touches, each being's changes typed by priority tier (8.129) through its position on
the global curve (author, 2026-11-08): an understanding gain that carries a being past the best is peak, one to a
being at or below the floor quantile is floor, else median; happiness likewise baseline or median (comparable in
the toy world, so global). Losses keep their passing-harm weight as in `being_value`. Novelty is not typed here.
"""
function tiered_plan_value(plan::ToyPlan, p::ToyParams, u::AbstractVector, h::AbstractVector;
                           kind::Symbol = :ordinary, hprof::Union{Nothing,AbstractMatrix} = nothing)
    passing = 4
    fu, fh, pu = floor_quantile(u, p.q), floor_quantile(h, p.q), maximum(u)
    total = 0.0
    for b in eachindex(plan.du)
        du, dh = plan.du[b] / p.th, plan.dh[b] / p.th
        du == 0 && dh == 0 && continue
        U = zeros(6); H = zeros(6)
        # Kinds first, position second (8.129): a lesson's gain is teachable understanding (peak if it carries the
        # learner past the best); otherwise the gain's position on the global curve decides.
        if kind == :teach && du > 0
            U[u[b] + plan.du[b] > pu ? 1 : 2] = du
        else
            U[u[b] + plan.du[b] > pu ? 1 : u[b] <= fu ? 5 : 4] = du
        end
        # Happiness: each being's personal profile over the kinds (eudaimonic, shareable, satisficing) where given
        # (author, 2026-11-08: the same outcome rates differently for different beings), else by position.
        if hprof !== nothing
            H .= dh .* view(hprof, b, :)
        else
            H[h[b] <= fh ? 4 : 5] = dh
        end
        tiers = [(i == passing ? abs(min(du, 0)) + abs(min(dh, 0)) : 0.0, w) for (i, w) in enumerate(HARM_SCHEDULE)]
        total += tiered_value(U, H, zeros(6); harm_wt = harm_weight(tiers; λ = p.gp.λ), p.gp...)
    end
    total
end
