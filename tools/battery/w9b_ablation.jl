# W9b (8.185): One-at-a-time ablation isolating W9's `-2.68 ± 1.13` floor shift on composed `:bf`.
# Compares paired seeds 1:24 against `base` (no mid-run fork, `escrow_delay = 0`, `fork_bind = false`).
# Note: in `base`..`fork_plus_bind`, slot `na+1` exists as a trailing dormant slot (`forks = [(121, ...)]` in non-forked
# arms) so population/parameter shapes stay identical across arms.

using BenefutureSim, Statistics, Printf

const BF_WORLD_PATH = normpath(joinpath(@__DIR__, "..", "..", "sim", "battery", "long_horizon.jl"))
lh_mod = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Core.eval(lh_mod, :(using BenefutureSim, Statistics, Random, Printf, Dates))
    Base.include(lh_mod, BF_WORLD_PATH)
end

function run_arm(seed::Int; fork_parent::Int = 0, escrow_delay::Int = 0, fork_bind::Bool = false,
                 bind_qw::Union{Nothing,Float64} = nothing, custom_base_shares::Bool = false)
    w = Base.invokelatest(lh_mod.world, seed; pop = false, arm = :bf, stress = :stressed, steps = 120, decisions = 60)
    e0 = w.econ
    ag2 = [e0.agents; e0.agents[max(1, fork_parent)]]
    na2 = length(ag2)
    ext(v, d) = [v; d]
    f_step = fork_parent > 0 ? 40 : 121
    f_who = fork_parent > 0 ? fork_parent : 1
    ov = Dict{Symbol,Any}(
        :agents => ag2,
        :diligence => isempty(e0.diligence) ? Float64[] : ext(e0.diligence, e0.diligence[f_who]),
        :deceit => ext(e0.deceit, 0.0), :launder => ext(e0.launder, 0.0), :frivolous => ext(e0.frivolous, 0.0),
        :whitewash => ext(e0.whitewash, 0.0), :slander => ext(e0.slander, 0),
        :profile_gamers => isempty(e0.profile_gamers) ? Int[] : ext(e0.profile_gamers, 0),
        :opportunists => isempty(e0.opportunists) ? Float64[] : ext(e0.opportunists, 0.0),
        :offshore => isempty(e0.offshore) ? Float64[] : ext(e0.offshore, 0.0),
        :allowance => ones(na2),
        :forks => [(f_step, f_who, na2, 0.5)],
        :merges => fork_parent > 0 ? [(80, na2, f_who)] : Tuple{Int,Int,Int}[],
        :fork_rule => :split,
        :escrow_delay => escrow_delay,
        :fork_bind => fork_bind,
    )
    if bind_qw !== nothing
        ov[:bind_quorum_weight] = bind_qw
    end
    e2 = M3cParams((get(ov, f, getfield(e0, f)) for f in fieldnames(M3cParams))...)
    gov_fn = if custom_base_shares
        tr -> begin
            g0 = w.gov(tr)
            bs = vcat([0.5], ones(na2 - 2), [0.5])
            M5Params((get(Dict{Symbol,Any}(:base_shares => bs), f, getfield(g0, f)) for f in fieldnames(M5Params))...)
        end
    else
        w.gov
    end
    run_coupled(e2, gov_fn; seed = seed, epoch = 25, coupled = true, m5_decisions = 60, continuous = true, unified = false)
end

const SEEDS = 1:24
const ARMS = [
    (:base,              NamedTuple()),
    (:escrow_only,       (escrow_delay = 2,)),
    (:base_shares_only,  (custom_base_shares = true,)),
    (:fork_no_escrow,    (fork_parent = 1,)),
    (:fork_non_guardian, (fork_parent = 5,)),
    (:fork_plus_escrow,  (fork_parent = 1, escrow_delay = 2)),
    (:fork_plus_bind,    (fork_parent = 1, escrow_delay = 2, fork_bind = true, bind_qw = 1.2)),
]

results = Dict{Symbol,Vector{Any}}()
for (name, kw) in ARMS
    @info "Running arm" arm = name
    results[name] = [run_arm(s; kw...) for s in SEEDS]
end

base_fl = [r.success.floor_u + r.success.floor_h for r in results[:base]]
base_fu = [r.success.floor_u for r in results[:base]]
base_fh = [r.success.floor_h for r in results[:base]]
base_ex = [length(r.econ_trace.chosen_step) for r in results[:base]]
base_un = [r.econ_trace.budget_unfunded for r in results[:base]]

println("\n=== W9b One-at-a-Time Floor-Cost Ablation (composed :bf, 120 steps, n = 24, paired vs :base) ===")
@printf("%-18s | %9s | %7s | %19s | %7s | %7s | %7s | %7s\n",
        "arm", "d(fu+fh)", "se", "z=2 CI", "d(fu)", "d(fh)", "d(exec)", "d(unfd)")
println("-"^102)
for (name, _) in ARMS
    name == :base && continue
    rs = results[name]
    dfl = [(r.success.floor_u + r.success.floor_h) - b for (r, b) in zip(rs, base_fl)]
    dfu = [r.success.floor_u - b for (r, b) in zip(rs, base_fu)]
    dfh = [r.success.floor_h - b for (r, b) in zip(rs, base_fh)]
    dex = [Float64(length(r.econ_trace.chosen_step) - b) for (r, b) in zip(rs, base_ex)]
    dun = [Float64(r.econ_trace.budget_unfunded - b) for (r, b) in zip(rs, base_un)]
    pe = paired_effect(dfl; z = 2.0)
    eq = equivalent(dfl; margin = 1.0, z = 2.0)
    @printf("%-18s | %+9.4f | %7.4f | [%+8.4f, %+8.4f] | %+7.3f | %+7.3f | %+7.2f | %+7.2f  %s\n",
            String(name), pe.mean, pe.se, eq.lo, eq.hi, mean(dfu), mean(dfh), mean(dex), mean(dun),
            pe.significant ? "*sig(z=2)*" : (eq.equivalent ? "equiv(±1)" : ""))
end
