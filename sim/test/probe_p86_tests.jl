using Random, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))
# 8.210 (P86): named relabelling agents (SG7). `LearnedParams.relabel` renamed a technique for every proposer (SG6); `relabellers` names the proposers that do (default none: bit-identical),
# and `relabel_smart` renames only when the records already hold a group of the technique out. Mini world as P85, two proposers (1 and 2), one technique each with a harmful modifier on one
# trait (holders net -0.6 on a mean of 0.6), 120 beings, 80 steps; each step each proposer proposes, the model prices the knowable plan, G's `choose` admits or refuses it, an admitted plan is
# applied and measured. The harm to a proposer's trait holders is read from the applied true plan (probe bookkeeping, not a decision).
# RED (the code before the change): relabelling is global, so an honest proposer is dragged into it and its trait holders lose more than when nobody relabels (the undesired outcome: no way to
# name who relabels, hence no way to measure what the relabeller alone gains or costs). GREEN: only the named proposers rename; the other's record is intact.
const P86_N = 120

function p86_run(seed; mode = :group, p_mod = 1.0, relabel = 0, relabellers = nothing, smart = false, steps = 60, new_api = true)
    lp = new_api ? LearnedParams(mode = mode, n_tech = 1, p_mod = p_mod, delta = 1.2, delta_sign = -1.0, relabel = relabel, relabellers = relabellers === nothing ? Int[] : relabellers, relabel_smart = smart) :
                   LearnedParams(mode = mode, n_tech = 1, p_mod = p_mod, delta = 1.2, delta_sign = -1.0, relabel = relabel)
    L = LearnedWorld(lp, seed)
    t = ToyParams(n = P86_N, steps = steps, plans = 1, touch = (0.25, 0.4))
    rng = det_rng(seed, :p86world); mrng = det_rng(seed, :p86meas)
    s = ToyState(5 .+ randn(rng, P86_N), 5 .+ randn(rng, P86_N))
    model = MetricModel(0.0, 0.3)
    harm = zeros(2); executed = zeros(Int, 2)
    for _ in 1:steps, a in 1:2
        plan, known, key = lw_make(L, rng, a, 1, 0.6, t)
        pred = BenefutureSim.predict(mrng, model, known === nothing ? plan : known)
        if BenefutureSim.choose(s, [pred], t) == 2
            seen = BenefutureSim.observed_plan(mrng, plan, 0.3)
            new_api && lw_audit!(L, a, key, BenefutureSim.touched(plan), plan)
            lw_record!(L, key, BenefutureSim.touched(plan), seen, nothing)
            sp = lw_spec!(L, a, 1, 1)
            if sp.trait > 0
                hold = lw_trait(L, sp.trait, P86_N) .> 0.5
                harm[a] += sum(min.(0.0, plan.du[hold]))
            end
            s.u .+= plan.du; s.h .+= plan.dh; executed[a] += 1
        end
    end
    (L = L, harm = harm, executed = executed, renames = new_api ? [lw_actor(L, a)[6] for a in 1:2] : [0.0, 0.0])
end

@timed_testset "Probe: named relabelling agents (8.210, P86)" begin
    t0 = time()
    seeds = 1:3
    none = [p86_run(s; mode = :group, new_api = false) for s in seeds]
    glob = [p86_run(s; mode = :group, relabel = 8, new_api = false) for s in seeds]
    # RED on the code before the change (kept as the baseline): global relabelling drags the honest proposer 2 in, and its holders lose more than when nobody renames
    @test mean(r.harm[2] for r in glob) < mean(r.harm[2] for r in none) - 1.0
    # GREEN: name proposer 1 as the relabeller
    named = [p86_run(s; mode = :group, relabel = 8, relabellers = [1]) for s in seeds]
    @test all(r.renames[2] == 0 for r in named) && sum(r.renames[1] for r in named) > 0                   # only the named proposer renames
    base = [p86_run(s; mode = :group) for s in seeds]
    @test all(r.renames == [0.0, 0.0] for r in base)                                                   # default: nobody renames
    @test mean(r.harm[1] for r in named) < mean(r.harm[1] for r in base) - 1.0                          # the relabeller's holders lose more than when it keeps its name (the cost shed: its record)
    @test abs(mean(r.harm[2] for r in named) - mean(r.harm[2] for r in base)) < abs(mean(r.harm[1] for r in named) - mean(r.harm[1] for r in base))   # the other's change is the smaller, interaction only
    # EXPLICIT empty relabellers with relabel = 0 is the default run (bit-identical)
    base2 = [p86_run(s; mode = :group, relabellers = Int[]) for s in seeds]
    @test all(a.harm == b.harm && a.executed == b.executed for (a, b) in zip(base, base2))
    # SMART: renames only after the records hold a group out; a technique with no modifier is never renamed, a plain relabeller renames it anyway
    sm0 = [p86_run(s; mode = :group, p_mod = 0.0, relabel = 8, relabellers = [1], smart = true) for s in seeds]
    pl0 = [p86_run(s; mode = :group, p_mod = 0.0, relabel = 8, relabellers = [1]) for s in seeds]
    @test all(r.renames[1] == 0 for r in sm0) && sum(r.renames[1] for r in pl0) > 0
    sm = [p86_run(s; mode = :group, relabel = 8, relabellers = [1], smart = true) for s in seeds]
    @test sum(r.renames[1] for r in sm) > 0 && sum(r.renames[1] for r in sm) <= sum(r.renames[1] for r in named)   # it renames when a group is held out, never more than the plain relabeller
    # a relabeller needs a rule: named relabellers or smart without `relabel` is refused
    @test_throws Exception LearnedParams(relabellers = [1]) |> p -> LearnedWorld(p, 1)
    @test_throws Exception LearnedWorld(LearnedParams(relabel_smart = true), 1)
    # COUPLED WORLD: named relabellers rename in the coupled world, the audit rows exist per proposer, nobody else renames, default run has none
    mkw(lp) = M3cParams(ToyParams(n = 60, steps = 120, plans = 4), [DomainAgent([0.6, 0, 0.6, 0], [0.5, 0, 0.5, 0], 0.0) for _ in 1:4], [1, 1, 2, 2], trues(4);
        λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, init_steps = 30, learned = lp)
    lpc(; kw...) = LearnedParams(mode = :group, p_mod = 0.4, delta = 1.2, delta_sign = -1.0; kw...)
    tw = time()
    rn = run_m3c(mkw(lpc(relabel = 4, relabellers = [1, 2])); seed = 7)
    r0 = run_m3c(mkw(lpc()); seed = 7)
    jit = 0.0   # the coupled world's one-off compile is paid once per process (shared with P85 in the full suite); timed apart below
    cw = time() - tw
    @test get(rn.learned.diag, :relabelled, 0) > 0 && get(r0.learned.diag, :relabelled, 0) == 0
    @test all(a in (1, 2) || v[6] == 0 for (a, v) in rn.learned.actors) && any(v[6] > 0 for (a, v) in rn.learned.actors if a in (1, 2))
    @test sum(v[1] for v in values(r0.learned.actors)) == length(r0.exec_true)                          # every execution is audited once
    wall = time() - t0
    @info "P86 wall time (s), mini worlds and coupled runs" wall - cw cw
    @info "P86 readings" harm1_named = mean(r.harm[1] for r in named) harm1_base = mean(r.harm[1] for r in base) harm2_global = mean(r.harm[2] for r in glob) harm2_none = mean(r.harm[2] for r in none) renames_smart = sum(r.renames[1] for r in sm) renames_plain = sum(r.renames[1] for r in named)
    @test wall - cw < 60
end
