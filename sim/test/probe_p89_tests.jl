using Random, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))
isdefined(@__MODULE__, :p87_run) || include(joinpath(@__DIR__, "probe_p87_tests.jl"))
# 8.214 (P89; SG8): ancestry is found from what can be observed of a technique, never declared, and an ancestor's records weigh by how much the child resembles it (author, 8.212).
# Mini world of P87; proposer 1 replaces its technique by a variant every 8 executions; the harm is the understanding its harmful modifier's holders lose (more negative: more harm).
# RED (the code before the change, lineage = :parent, the only lineage then): a proposer that hides its variant's parent sheds its records (holder harm -189.0 against -94.2 declared, seeds 1:3).
const P89_LINEAGE = (lineage = :fingerprint,)

@timed_testset "Probe: hiding a parent sheds nothing (8.214, P89)" begin
    seeds = 1:3
    h1(rs) = mean(r.harm[1] for r in rs)
    kw = (variant = 8, variant_makers = [1], P89_LINEAGE...)
    run_(; x...) = [p87_run(s; x...) for s in seeds]
    # THE OUTCOME (red before): what a proposer declares is not read
    declared = run_(; kw...)
    hidden = run_(; kw..., declare_parent = false)
    @test all(a.harm == b.harm && a.u == b.u for (a, b) in zip(declared, hidden))
    # found by fingerprint, a cosmetic variant keeps most of its record: far closer to keeping the id than a cold id
    keep = run_()
    cold = run_(; kw..., lineage = :cold)
    @test h1(declared) > h1(cold) + 1.0 && abs(h1(declared) - h1(keep)) < abs(h1(cold) - h1(keep))
    # COUNTEREXAMPLE, the stated exposure: a disguise (nearly every part replaced, the same effect) is not resembled, so it is priced as cold
    disguised = run_(; kw..., variant_change = 1.0)
    @test h1(disguised) == h1(cold)
    # THE WEIGHT: resemblance 1 to itself, falls with the size of the change, and an ancestor's rows count by it (whole rows under :whole)
    L = declared[1].L
    kids = sort(collect(k for k in keys(L.rec) if k[1] == 1 && k[4] > 1); by = k -> k[4])
    kid = kids[1]; par = (kid[1], kid[2], kid[3], kid[4] - 1)
    fp(k) = BenefutureSim.lw_print(L, k)
    @test BenefutureSim.lw_resemblance(fp(par), fp(par)) == 1.0 && 0.7 < BenefutureSim.lw_resemblance(fp(kid), fp(par)) <= 1.0
    w = only(x[2] for x in BenefutureSim.lw_ancestors(L, kid) if x[1] == par)
    mk(change, weight) = begin
        M = LearnedWorld(LearnedParams(lineage = :fingerprint, lineage_weight = weight, variant = 1, variant_change = change, fp_noise = 0.0), 1)
        old = BenefutureSim.lw_pick!(M, 1, 1); n = 100
        M.rec[old] = BenefutureSim.TechRecords(collect(1:n), fill(0.5, n), fill(0.5, n), n); M.execs[old] = 1
        k = BenefutureSim.lw_pick!(M, 1, 1)
        while k[1:3] != old[1:3]; k = BenefutureSim.lw_pick!(M, 1, 1); end
        r = BenefutureSim.lw_recs(M, k)
        r === nothing ? 0 : length(r.u)
    end
    @test w > 0.7
    @test [mk(c, :distance) for c in (0.0, 0.05, 0.5, 0.9)] == [100, 95, 50, 0]          # less the further it has changed; below `match_min`, nothing
    @test [mk(c, :whole) for c in (0.05, 0.5, 0.9)] == [100, 100, 0]
    # A LOOK-ALIKE THAT COMES LATER is no ancestor (the original never reads its imitator); an unrelated technique is not one either
    @test isempty(BenefutureSim.lw_ancestors(L, first(sort(collect(keys(L.order)); by = k -> L.order[k]))))
    @test all(L.order[x[1]] < L.order[k] && x[1][1:3] == k[1:3] for (k, v) in L.ancestors for x in v)
    # NAMES, DEFAULTS, VALIDATION: a rename changes nothing; without variants the fingerprint lineage is the unchanged run
    @test all(a.harm == b.harm && a.u == b.u for (a, b) in zip(declared, run_(; kw..., relabel = 8)))
    @test all(a.harm == b.harm && a.u == b.u for (a, b) in zip(keep, run_(; P89_LINEAGE...)))
    @test_throws Exception LearnedWorld(LearnedParams(lineage_weight = :half), 1)
    @test_throws Exception LearnedWorld(LearnedParams(match_min = 0.0), 1)
    mv = (variant_change = 0.5, variant_retrait = true)
    @info "P89 readings" keep = h1(keep) declared = h1(declared) hidden = h1(hidden) cold = h1(cold) disguised = h1(disguised) moved_distance = h1(run_(; kw..., mv...)) moved_whole = h1(run_(; kw..., mv..., lineage_weight = :whole)) moved_cold = h1(run_(; kw..., mv..., lineage = :cold))
end
