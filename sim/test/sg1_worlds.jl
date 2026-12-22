# Worlds for the subgroup and harm-clause probe (P82) and its measurements (sg1_measurements.jl). World model only; the rules are Lean's.
# Toy assumptions, named (BACKPROPAGATION 8.205): a record's effect is the beings' true individual effect plus Gaussian measurement noise
# `σ` (the counterfactual contrast of a treated against a matched untreated unit, so noise of the order of the effect or larger);
# traits are binary and recorded without error; the subgroup is one trait; decoy traits are partly correlated with it (each
# copies the true trait with probability `ρ`, else Bernoulli with a prevalence between 0.25 and 0.55).

"records x traits: trait 1 is the helped group (prevalence `sub`), decoys k = 2..m copy a base trait with probability ρ"
function sg1_traits(rng, n, m; sub = 0.3, ρ = 0.3, base = nothing)
    T = zeros(n, m)
    T[:, 1] = rand(rng, n) .< sub
    b = base === nothing ? T[:, 1] : base
    for k in 2:m
        p = 0.25 + 0.3 * mod(k * 7, 11) / 10
        cp = rand(rng, n) .< ρ
        T[:, k] = ifelse.(cp, b, Float64.(rand(rng, n) .< p))
    end
    T
end

"effects of one world: +`effect` for trait-1 holders, 0 for the rest (0 for all when `null`), noise `σ`"
function sg1_world(seed, tag; n = 400, m = 8, σ = 1.5, sub = 0.3, effect = 1.0, null = false)
    rng = det_rng(seed, tag)
    T = sg1_traits(rng, n, m; sub)
    y = (null ? zeros(n) : effect .* T[:, 1]) .+ σ .* randn(rng, n)
    (y = y, T = T)
end

"the learned partition applied to other records: round r's trait (negative: the 0 side) assigns the still-unassigned records"
function sg1_assign(T, rounds)
    lab = zeros(Int, size(T, 1))
    for (r, tj) in enumerate(rounds)
        tj == 0 && break
        j = abs(tj)
        for i in eachindex(lab)
            lab[i] == 0 && ((T[i, j] > 0.5) == (tj > 0)) && (lab[i] = r)
        end
    end
    lab
end

"""
beings with repeated records (`k` each); a share `harmed` of them has effect `e_harm`, the rest `e_help`; the recorded traits are unrelated to who is
harmed (`hidden`) or mark them (trait 1, if not hidden). Returns record effects, the being of each record (0-based), records x traits.
"""
function sg1_beings(seed, tag; beings = 200, k = 20, σ = 1.5, harmed = 0.15, e_harm = -1.5, e_help = 0.5, m = 8, hidden = true)
    rng = det_rng(seed, tag)
    isharm = rand(rng, beings) .< harmed
    Tb = Float64.(rand(rng, beings, m) .< 0.4)
    hidden || (Tb[:, 1] = isharm)
    eff = ifelse.(isharm, e_harm, e_help)
    being = repeat(0:beings-1, inner = k)
    y = eff[being .+ 1] .+ σ .* randn(rng, beings * k)
    (y = y, being = being, T = Tb[being .+ 1, :], isharm = isharm)
end
