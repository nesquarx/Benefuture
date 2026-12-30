# 8.238 (P100; UW12b), one gate: nothing refuses a person's action but their own choice (their own G), price, what
# physically exists and, from UW13 stage 2, freedom's harm gate. In the unified `:bf` world four rules that are not
# Benefuture's are out: the Administration's veto (`g_screen = :both`), restraint by lot without a verdict
# (`sanction_min_share < 1`), the spending cut by lot (`ra_spend_contract`) and the harm bound on a random quarter of
# actions (`contract_harm_bound`). The knobs stay, for the tests of the old mechanisms and for the status quo. Every
# refusal is counted by cause (`econ_trace.refusals`); counting draws nothing.
using BenefutureSim, Test
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

# The builder itself, so the probe reads the defaults the unified world really runs with.
const P100_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P100_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

p100_world(seed; arm = :bf, kw...) = Base.invokelatest((args...; k...) -> Base.invokelatest(P100_LH.world, args...; k...), seed;
    arm = arm, steps = 120, decisions = 60, pop = true, kw...)

p100_econ(p::M3cParams; kw...) = M3cParams((haskey(kw, f) ? kw[f] : getfield(p, f) for f in fieldnames(M3cParams))...)

p100_run(w, econ, seed) = run_coupled(econ, w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 60, continuous = true,
                                      unified = w.unified).econ_trace

# The four refusals that are not Benefuture's, in the order of the list above.
p100_four(e) = (e.refusals.admin, e.refusals.lot, e.refusals.spend_cut, e.refusals.harm_bound)

# The settings the builder had before 8.238, all set explicitly (with no panel: restraint by lot is what a panel replaces, P107).
const P100_OLD = (judges = Float64[], g_screen = :both, admin_view_σ = 0.3, sanction_min_share = 0.1, ra_spend_contract = true, contract_harm_bound = 5.0)

@timed_testset "Probe: in the unified world only own choice, price, resources and a verdict refuse (8.238, P100)" begin
    for seed in 1:2
        w = p100_world(seed)
        e = p100_run(w, w.econ, seed)
        @info "P100 refusals" seed refusals = e.refusals executed = length(e.valued_measured)
        @test p100_four(e) == (0, 0, 0, 0)        # no action is stopped by a rule its proposer did not choose
        # Counterexample: own choice, price and what physically exists still stop proposals.
        @test e.refusals.own_g > 0 && e.refusals.price > 0
        # Where a reserve covers basics (UW14) few claims find nothing, so what physically exists is shown without it.
        @test p100_run(w, p100_econ(w.econ; pop_supply = nothing), seed).refusals.resources > 0
    end
end

# The old mechanisms stay available when set: each of the four is counted under its own cause.
@timed_testset "Probe: the four old refusals are still there when set, and counted (8.238, P100)" begin
    total = zeros(Int, 4)
    for seed in 1:3
        w = p100_world(seed; four_domains = false, actor_person = false, actor_skill = false, own_work = false,
                       everyone = false, happiness_bottom = false, work_time = false, credence_ballot = false,
                       predict_thresholds = false, relative_bar = false, adaptive_proposals = false, chains = false,
                       art = false, culture = false)
        total .+= collect(p100_four(p100_run(w, p100_econ(w.econ; P100_OLD..., pop_learning = nothing, pop_supply = nothing, pop_body = nothing, currencies_apart = false), seed)))   # without real learning, the living supply, the body, currencies kept apart, work in four domains and actors that are people (8.261), which change which work there is
    end
    @info "P100 old settings" admin = total[1] lot = total[2] spend_cut = total[3] harm_bound = total[4]
    @test all(>(0), total)
end
