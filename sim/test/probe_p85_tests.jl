using Random, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))
# 8.209 (P85): models learn effects from records (SG6). Opt-in `learned = LearnedParams(...)`: beings carry recorded binary traits, a proposer's work uses a recurring named
# technique (mean from skill, individual spread, for a share p_mod a modifier on one trait), the measured per-being change of every execution is kept per technique, and a model's
# prediction is built from those records alone (`:average` the technique's recorded mean, `:group` the discovered groups with the harm clause). Rules are the repo's (subgroup_peel,
# group_verdict, unresolved_harm, clearance); `lw_known` never reads a technique's true spec.
# Mini world: one proposer, one technique, 120 beings, 60 steps; each step the technique is proposed, the model (bias 0, noise 0.3) prices the knowable plan, G's `choose` admits or refuses
# it on the levels, an admitted plan is applied (true effects) and measured (marker noise 0.3), and the records grow. RED (current code, before the change): a model that has seen no record of a
# technique chooses a good one and refuses a harmful one, at every foresight (the world peeks at the true average). GREEN: the cold start is the same for both and logged as degraded; records
# alone separate them. Acceptance: p_mod = 0 holds nobody out; a large sign-reversing modifier is found and the group protected (`:group` against `:average`, paired seeds); truth-blindness; relabelling.
const P85_N = 120

function p85_run(seed; mode = :group, p_mod = 1.0, delta = 1.2, delta_sign = -1.0, relabel = 0, steps = 60, rec_cap = 2000, tech_sd = 0.3)
    lp = LearnedParams(mode = mode, n_tech = 1, p_mod = p_mod, delta = delta, delta_sign = delta_sign, relabel = relabel, rec_cap = rec_cap, tech_sd = tech_sd)
    L = LearnedWorld(lp, seed)
    t = ToyParams(n = P85_N, steps = steps, plans = 1, touch = (0.25, 0.4))
    rng = det_rng(seed, :p85world); mrng = det_rng(seed, :p85meas)
    s = ToyState(5 .+ randn(rng, P85_N), 5 .+ randn(rng, P85_N)); u0 = copy(s.u)
    model = MetricModel(0.0, 0.3)
    deg = Ref(0); degrade(m, sub, r) = (deg[] += 1; nothing)
    executed = 0; admitted_held = 0
    for _ in 1:steps
        plan, known, key = lw_make(L, rng, 1, 1, 0.6, t, degrade)
        pred = BenefutureSim.predict(mrng, model, known === nothing ? plan : known)
        if BenefutureSim.choose(s, [pred], t) == 2
            seen = BenefutureSim.observed_plan(mrng, plan, 0.3)
            lw_record!(L, key, BenefutureSim.touched(plan), seen, nothing)
            s.u .+= plan.du; s.h .+= plan.dh; executed += 1
        end
    end
    sp = lw_spec!(L, 1, 1, 1)
    hold = sp.trait > 0 ? lw_trait(L, sp.trait, P85_N) .> 0.5 : falses(P85_N)
    (L = L, u = s.u, u0 = u0, holders = hold, executed = executed, degraded = deg[], holder_change = any(hold) ? mean((s.u .- u0)[hold]) : 0.0,
     other_change = mean((s.u .- u0)[.!hold]), worst = maximum(max.(0.0, u0 .- s.u)))
end

@timed_testset "Probe: models learn effects from records (8.209, P85)" begin
    t0 = time()
    # RED on the code before the change (kept as the baseline): with no record at all a model separates a good technique from a harmful one, at every foresight
    tt = ToyParams(n = 40, steps = 1, plans = 1); s0 = ToyState(fill(5.0, 40), fill(5.0, 40))
    mkp(mu) = ToyPlan([i <= 20 ? mu : 0.0 for i in 1:40], [i <= 20 ? mu : 0.0 for i in 1:40])
    pr(mu, f) = BenefutureSim.predict(Xoshiro(1), MetricModel(0.0, 0.0), mkp(mu); foresight = f)
    for f in (1.0, 0.0)
        @test BenefutureSim.choose(s0, [pr(0.6, f)], tt) == 2 && BenefutureSim.choose(s0, [pr(-0.6, f)], tt) == 1     # the peek: this is the undesired outcome the change removes (in the coupled world, under `learned`)
    end
    # GREEN, cold start: the knowable plan of a technique with no record is the same whatever its true effect, logged as degraded
    mk(delta) = begin
        L = LearnedWorld(LearnedParams(mode = :group, n_tech = 1, p_mod = 1.0, delta = delta, delta_sign = 1.0), 3)
        L
    end
    ds = Ref(0); degr(m, sub, r) = (ds[] += 1)
    Lg, Lb = mk(0.9), mk(-0.9)
    key = (1, 1, 1, 1); mask = trues(40)
    kg = lw_known(Lg, key, mask, degr); kb = lw_known(Lb, key, mask, degr)
    @test kg[3] == :start && kb[3] == :start && kg[1].du == kb[1].du && !any(kg[2]) && ds[] == 2
    @test all(kg[1].du[mask] .== 0.2)                                                  # nothing recorded anywhere: the prior mean 0.2 σ_y, not the technique's true mean
    # TRUTH-BLINDNESS: the same records and a different true modifier give the same knowable plan, the same held-out set, and the same choice
    function filled(delta)
        L = LearnedWorld(LearnedParams(mode = :group, n_tech = 1, p_mod = 1.0, delta = delta, delta_sign = 1.0, retest = 0.3), 11)
        rr = det_rng(11, :p85fill)
        T = BenefutureSim.lw_trait_rows(L, collect(1:P85_N))
        for rep in 1:6
            mk_ = rand(rr, P85_N) .< 0.4
            e = [(T[b, 1] > 0.5 ? -0.6 : 0.6) + 0.4 * randn(rr) for b in 1:P85_N]               # the records say: trait 1 holders lose 0.6
            lw_record!(L, (1, 1, 1, 1), mk_, ToyPlan(e .* mk_, e .* mk_), nothing)
        end
        L
    end
    La, Lc = filled(0.9), filled(-1.9)                                                    # the specs differ (a different true effect), the records are byte-identical
    @test lw_spec!(La, 1, 1, 1).delta != lw_spec!(Lc, 1, 1, 1).delta
    @test La.rec[(1, 1, 1, 1)].u == Lc.rec[(1, 1, 1, 1)].u
    m1 = rand(det_rng(5, :p85mask), P85_N) .< 0.5
    ka = lw_known(La, (1, 1, 1, 1), m1); kc = lw_known(Lc, (1, 1, 1, 1), m1)
    @test ka[1].du == kc[1].du && ka[1].dh == kc[1].dh && ka[2] == kc[2] && ka[3] == :group
    sA = ToyState(fill(5.0, P85_N), fill(5.0, P85_N))
    @test BenefutureSim.choose(sA, [ka[1]], ToyParams(n = P85_N, steps = 1, plans = 1)) == BenefutureSim.choose(sA, [kc[1]], ToyParams(n = P85_N, steps = 1, plans = 1))
    @test any(ka[2]) && count(ka[2]) < count(m1)                                          # the holders are held out, the rest is given the technique
    # the source of the knowledge function names no true spec
    src = read(joinpath(@__DIR__, "..", "src", "learned.jl"), String)
    body = src[first(findfirst("function lw_known", src)):first(findfirst("function lw_make", src))]
    @test !occursin("L.spec", body) && !occursin("lw_spec!", body) && !occursin("lw_plan", body)
    # every pre-execution prediction in the coupled world reads the knowable plan
    m3 = read(joinpath(@__DIR__, "..", "src", "m3c.jl"), String)
    preds = [mm.match for mm in eachmatch(r"predict\((?:mrng|irng), MetricModel\([^;]*?\), [^;]*?; foresight = p\.foresight(?:, prop = learn)?\)", m3)]
    @test length(preds) == 6 && all(x -> occursin(", kn(", x), preds)
    # ACCEPTANCE 1: no modifier in the world, nothing found, nobody held out (many seeds, structural)
    r0 = [p85_run(s; p_mod = 0.0, delta = 0.3, delta_sign = 0.0) for s in 1:6]
    @test all(r -> get(r.L.diag, :held, 0) == 0, r0)
    @test all(r -> get(r.L.diag, :with_groups, 0) == 0, r0)
    @test all(r -> r.degraded > 0 && r.executed > 5, r0)
    # ACCEPTANCE 2: a large sign-reversing modifier (holders net -0.6 on a mean of 0.6) is found, the group is protected, and `:group` beats `:average` for the holders
    seeds = 1:6
    rg = [p85_run(s; mode = :group) for s in seeds]; ra = [p85_run(s; mode = :average) for s in seeds]
    @test all(r -> r.executed > 5, rg) && all(r -> r.executed > 5, ra)
    d = [g.holder_change - a.holder_change for (g, a) in zip(rg, ra)]
    @test mean(d) > 2.0 && count(>(0), d) >= 5                                         # holders lose far less when the group is held out
    rep = [lw_report(r.L) for r in rg]
    @test sum(x.modifier_found for x in rep) >= 5 && sum(get(x.diag, :held, 0) for x in rep) > 0
    @test all(r -> r.other_change > -0.5, rg) || mean(r.other_change for r in rg) > mean(r.other_change for r in ra) - 2.0   # the rest is not sacrificed
    # COUNTEREXAMPLE: `:average` keeps harming the holders (the mean +0.24 stays admitted), which is what the group rule exists to stop
    @test mean(r.holder_change for r in ra) < -1.0
    # RELABELLING (restated, 8.210: names are not ids): a pure rename every 8 executions changes no id, so the records stay and the run is the run without it
    rl = [p85_run(s; mode = :group, relabel = 8) for s in seeds]
    @test all(a.holder_change == b.holder_change && a.executed == b.executed for (a, b) in zip(rl, rg))
    @test sum(get(r.L.diag, :relabelled, 0) for r in rl) > 0
    # BOUNDED RECORDS: a small cap keeps the ring, counts stay
    rc = p85_run(2; mode = :average, rec_cap = 25, p_mod = 0.0, delta_sign = 0.0)
    @test length(rc.L.rec[(1, 1, 1, 1)].u) <= 25 + 25 ÷ 4 && rc.L.rec[(1, 1, 1, 1)].total > 25 + 25 ÷ 4 && get(rc.L.diag, :dropped, 0) > 0
    # DEFAULT IDENTITY and WIRING (coupled world): learned = nothing is the unchanged run; the modes run, differ, and keep records
    mkw(lp) = M3cParams(ToyParams(n = 60, steps = 120, plans = 4), [DomainAgent([0.6, 0, 0.6, 0], [0.5, 0, 0.5, 0], 0.0) for _ in 1:4], [1, 1, 2, 2], trues(4);
        λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, init_steps = 30, learned = lp)
    tw = time()
    base = run_m3c(M3cParams(ToyParams(n = 60, steps = 120, plans = 4), [DomainAgent([0.6, 0, 0.6, 0], [0.5, 0, 0.5, 0], 0.0) for _ in 1:4], [1, 1, 2, 2], trues(4);
        λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, init_steps = 30); seed = 7)
    jit = time() - tw                                                                     # the first coupled run pays the one-off compile of the coupled world (shared with every other probe)
    off = run_m3c(mkw(nothing); seed = 7)
    @test base.exec_true == off.exec_true && base.floor_u == off.floor_u && base.exec_pred == off.exec_pred
    rt = run_m3c(mkw(LearnedParams(mode = :truth, p_mod = 0.5)); seed = 7)
    rv = run_m3c(mkw(LearnedParams(mode = :average, p_mod = 0.5)); seed = 7)
    @test rt.exec_true != off.exec_true && rv.exec_true != rt.exec_true
    @test length(rv.exec_true) > 20 && all(isfinite, rv.exec_pred)
    # NO SILENT LEAK: every pre-execution read found the plan built from records, none fell back to the true plan
    @test get(rv.learned.diag, :reads, 0) > 0 && get(rv.learned.diag, :unregistered, 0) == 0
    wall = time() - t0
    @info "P85 wall time (s), with and without the one-off compile" wall wall - jit
    @info "P85 readings" holders_group = mean(r.holder_change for r in rg) holders_average = mean(r.holder_change for r in ra) holders_relabel = mean(r.holder_change for r in rl) modifier_found = sum(x.modifier_found for x in rep) held = sum(get(x.diag, :held, 0) for x in rep) records_mean = mean(x.records_mean for x in rep)
    @test wall - jit < 60
end
