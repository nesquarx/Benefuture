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
