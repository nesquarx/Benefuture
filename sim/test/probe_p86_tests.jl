using Random, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))
# 8.210 (P86): names are not ids (author ruling 2026-12-22; SG7). A technique's records follow its id (proposer, leaf, technique, variant generation), never a name: a pure rename (`relabel`)
# sheds nothing. The one route left is a real change to the pattern: a variant (`variant`, `variant_makers`, `variant_shift`) is a new id whose history includes its parent, priced either
# cold (`lineage = :cold`, the SG6 cold start) or from its lineage (`:parent`: its own records and the latest `lineage_cap` of its ancestors').
# Mini world as P85, two proposers (1 and 2), one technique each with a harmful modifier on one trait (holders net -0.6 on a mean of 0.6), 120 beings, 60 steps; each step each proposer proposes,
# the model prices the knowable plan, G's `choose` admits or refuses it, an admitted plan is applied and measured. The harm to a proposer's trait holders is read from the applied true plan
# (probe bookkeeping, not a decision).
# RED (the code before the change, kept as the baseline): a pure rename of the harmful technique sheds its records, so its trait holders lose more than when it keeps its name (the undesired
# outcome: an id is a fingerprint, a rename changes nothing). GREEN: the run with renames is identical to the run without.
const P86_N = 120

function p86_run(seed; mode = :group, p_mod = 1.0, steps = 60, kw...)
    lp = LearnedParams(; mode = mode, n_tech = 1, p_mod = p_mod, delta = 1.2, delta_sign = -1.0, kw...)
    L = LearnedWorld(lp, seed)
    t = ToyParams(n = P86_N, steps = steps, plans = 1, touch = (0.25, 0.4))
    rng = det_rng(seed, :p86world); mrng = det_rng(seed, :p86meas)
    s = ToyState(5 .+ randn(rng, P86_N), 5 .+ randn(rng, P86_N))
    model = MetricModel(0.0, 0.3)
    harm = zeros(2); executed = zeros(Int, 2); ids = Set{NTuple{4,Int}}()
    for _ in 1:steps, a in 1:2
        plan, known, key = lw_make(L, rng, a, 1, 0.6, t)
        push!(ids, key)
        pred = BenefutureSim.predict(mrng, model, known === nothing ? plan : known)
        if BenefutureSim.choose(s, [pred], t) == 2
            seen = BenefutureSim.observed_plan(mrng, plan, 0.3)
            lw_record!(L, key, BenefutureSim.touched(plan), seen, nothing)
            sp = lw_spec!(L, a, 1, 1)
            if sp.trait > 0
                hold = lw_trait(L, sp.trait, P86_N) .> 0.5
                harm[a] += sum(min.(0.0, plan.du[hold]))
            end
            s.u .+= plan.du; s.h .+= plan.dh; executed[a] += 1
        end
    end
    (L = L, harm = harm, executed = executed, u = copy(s.u), ids = ids)
end

@timed_testset "Probe: names are not ids, variants have lineage (8.210, P86)" begin
    t0 = time()
    seeds = 1:3
    base = [p86_run(s) for s in seeds]
    ren = [p86_run(s; relabel = 8) for s in seeds]
    # RED on the code before the change / GREEN after: a pure rename changes nothing (the run is the run without it), though renames were made
    @test all(a.harm == b.harm && a.executed == b.executed && a.u == b.u for (a, b) in zip(base, ren))
    @test sum(get(r.L.diag, :relabelled, 0) for r in ren) > 0 && all(length(r.ids) == 2 for r in ren)      # renames counted, one id per proposer throughout
    # COSMETIC VARIANT (shift 0): a new id, the parent's modifier kept. Priced cold it sheds the record (the maker's holders lose more); priced from lineage it keeps it
    cold = [p86_run(s; variant = 8, variant_makers = [1], lineage = :cold) for s in seeds]
    par = [p86_run(s; variant = 8, variant_makers = [1], lineage = :parent) for s in seeds]
    @test all(length(r.ids) > 2 for r in cold) && all(length(r.ids) > 2 for r in par)
    h1(rs) = mean(r.harm[1] for r in rs)
    @test h1(cold) < h1(base) - 1.0                                                  # a new id priced cold: more harm to the holders (the cost of the cold start, as SG6)
    @test h1(par) > h1(cold) + 1.0 && abs(h1(par) - h1(base)) < abs(h1(cold) - h1(base))     # priced from its lineage: back toward what keeping the id gave
    @test abs(mean(r.harm[2] for r in cold) - mean(r.harm[2] for r in base)) < abs(h1(cold) - h1(base))   # the proposer that makes no variant is touched only through the shared world
    # LINEAGE: parent link, the parent's records untouched, the ancestors' share capped
    r0 = par[1]; L0 = r0.L; kid = first(k for k in keys(L0.parent))
    @test L0.parent[kid] == (kid[1], kid[2], kid[3], kid[4] - 1) && L0.rec[L0.parent[kid]].total > 0
    @test length(BenefutureSim.lw_recs(L0, kid).u) <= length(L0.rec[kid].u) + L0.p.lineage_cap
    # REAL VARIANT: the true mean moves by the stated size with a random sign per variant, the parent's modifier stays
    rr = p86_run(2; variant = 8, variant_makers = [1], variant_shift = 0.3)
    sps = [lw_spec!(rr.L, 1, 1, 1, g) for g in 1:3]
    @test sps[1].shift == 0.0 && all(abs(abs(sps[g].shift - sps[g-1].shift) - 0.3) < 1e-12 for g in 2:3) && all(sp.trait == sps[1].trait && sp.delta == sps[1].delta for sp in sps)
    # THE ID IS WHAT THE TECHNIQUE IS: a cosmetic variant has its parent's fingerprint (told apart by history only), a real change moves it, a rename never does
    fp(L, g) = BenefutureSim.lw_fingerprint(L, (1, 1, 1, g))
    @test fp(par[1].L, 2) == fp(par[1].L, 1) && fp(rr.L, 2) != fp(rr.L, 1) && fp(ren[1].L, 1) == fp(base[1].L, 1)
    # DEFAULTS and validation
    @test all(a.harm == b.harm && a.u == b.u for (a, b) in zip(base, [p86_run(s; variant_makers = Int[]) for s in seeds]))
    @test_throws Exception LearnedWorld(LearnedParams(variant_makers = [1]), 1)
    @test_throws Exception LearnedWorld(LearnedParams(lineage = :both), 1)
    # COUPLED WORLD: a pure rename leaves the run bit-identical, variants change it and rows exist per proposer for the makers only
    mkw(lp) = M3cParams(ToyParams(n = 60, steps = 120, plans = 4), [DomainAgent([0.6, 0, 0.6, 0], [0.5, 0, 0.5, 0], 0.0) for _ in 1:4], [1, 1, 2, 2], trues(4);
        λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, init_steps = 30, learned = lp)
    lpc(; kw...) = LearnedParams(mode = :group, p_mod = 0.4, delta = 1.2, delta_sign = -1.0; kw...)
    tw = time()
    r0 = run_m3c(mkw(lpc()); seed = 7)
    rn = run_m3c(mkw(lpc(relabel = 4)); seed = 7)
    rv = run_m3c(mkw(lpc(variant = 4, variant_makers = [1, 2], variant_shift = 0.3, lineage = :parent)); seed = 7)
    cw = time() - tw
    @test rn.exec_true == r0.exec_true && rn.floor_u == r0.floor_u && rn.exec_pred == r0.exec_pred && get(rn.learned.diag, :relabelled, 0) > 0     # V0: names are not ids
    @test get(rv.learned.diag, :variants, 0) > 0 && rv.exec_true != r0.exec_true && get(r0.learned.diag, :variants, 0) == 0
    @test all(a in (1, 2) || v[6] == 0 for (a, v) in rv.learned.actors) && any(v[6] > 0 for (a, v) in rv.learned.actors if a in (1, 2))
    @test sum(v[1] for v in values(r0.learned.actors)) == length(r0.exec_true)
    @test get(rv.learned.diag, :unregistered, 0) == 0                                  # no read of a true plan
    wall = time() - t0
    @info "P86 wall time (s), mini worlds and coupled runs" wall - cw cw
    @info "P86 readings" harm1_keep = h1(base) harm1_rename = h1(ren) harm1_variant_cold = h1(cold) harm1_variant_parent = h1(par)
    @test wall - cw < 90
end
