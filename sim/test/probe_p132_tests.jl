# P132 (UW17 trials; 8.257, 8.258, 8.277): trials the commons funds outside a proven model, in stages, harm read before benefit. The
# module is `sim/src/trials.jl`, wired into nothing. Predictions were fixed in COORDINATION before the code; the harm tolerated in
# stage 3 and the order of funding were changed after seeing results on other seeds (8.277). A miss is `@test_broken`. The undesired outcomes are two arms: nobody funds (no good is ever done) and the commons
# funds everyone at once (the harm lands on everybody before it is seen).

const P132 = TrialParams()
const P132_SEEDS = 3801:3864    # read once, after the settings were frozen; 1:224 were used to build it

@testset "P132 the rule: harm first, then benefit, and no stage it cannot answer" begin
    v(h, n, tol; kw...) = trial_verdict(h, n, tol, P132; kw...)
    @test v(0, 10, 0.10) == 1                                                   # too few to say
    @test v(0, 100, 0.10) == 2 && v(40, 100, 0.10) == 0
    @test v(200, 400, 0.05; gain = 50.0, se = 0.01, ask_benefit = true) == 0    # shown harm stops it whatever the good
    @test v(20, 400, 0.05; gain = 50.0, se = 0.01, ask_benefit = true) == 1     # harm not yet shown within tolerance
    @test v(0, 400, 0.05; gain = 1.0, se = 0.01, ask_benefit = true) == 2
    @test v(0, 400, 0.05; gain = -1.0, se = 0.01, ask_benefit = true) == 0
    @test_throws ArgumentError run_trials(1; p = TrialParams(tol_more = 0.02))   # 500 people unharmed cannot show harm under 2%
end

@testset "P132 stages against nobody funding and everyone at once" begin
    none, full, staged = ([run_trials(s; arm) for s in P132_SEEDS] for arm in (:none, :full, :staged))
    se(x) = std(x) / sqrt(length(x))
    good(rs) = [r.good / r.known for r in rs]
    hurt = [s.harmed / max(f.harmed, 1) for (s, f) in zip(staged, full)]
    nothing_in_it(r) = [i for i in eachindex(r.gain) if r.gain[i] == 0 && r.harm[i] == 0]
    rare(r) = [i for i in eachindex(r.gain) if r.harm[i] == 0.0005]
    in_use(r, i) = r.records[i].n >= 2000
    @info "P132" none = mean(good(none)) full = mean(good(full)) staged = (mean(good(staged)), se(good(staged))) hurt = (mean(hurt), se(hurt))
    @test all(r -> r.good == 0, none)                                           # the gap 8.258 closes
    @test mean(hurt) < 0.1                                                      # (1)
    @test mean(good(staged)) - 2se(good(staged)) > 0.45                         # good is done without putting everyone at risk
    @test_broken mean(good(staged)) >= 0.7                                      # (2) missed: 0.54; four times both caps gives 0.68 and breaks (1)
    @test all(r -> r.most_a_month <= P132.all_cap && all(x -> x.drawn <= P132.one_cap, r.records), staged)          # (3)
    useless = sum(r -> count(i -> in_use(r, i), nothing_in_it(r)), staged); all_useless = sum(r -> length(nothing_in_it(r)), staged)
    @test useless <= 0.05 * all_useless                                         # (5)
    passed = sum(r -> count(i -> in_use(r, i), rare(r)), staged)
    found = sum(r -> count(i -> i in r.found_in_use, rare(r)), staged)
    @test passed > 0 && found > 0.5 * passed                                    # (6) rare harm passes, and ordinary use finds it
end

@testset "P132 (4) one thing proposed twenty times draws what it draws once, unless read by name" begin
    w(copies, by_name) = TrialWorld(; copies, by_name, months = 24, share_good = 0.0, share_bad = 0.0, harm_kinds = [(1.0, 0.0)])
    drawn(w) = mean(sum(x.drawn for x in run_trials(s; w, p = TrialParams(all_cap = 10^6)).records) for s in P132_SEEDS[1:8])
    once, split, named = drawn(w(1, false)), drawn(w(20, false)), drawn(w(20, true))
    @test split == once
    @test 15 * once < named < 25 * once
end

@testset "P132 a flood of empty hypotheses does not stop the trials (8.278)" begin
    good(s; w = TrialWorld(), p = P132) = (r = run_trials(s; w, p); r.good / r.known)
    seeds = 353:416
    base = [good(s) for s in seeds]
    lost(; kw...) = (d = [good(s; w = TrialWorld(; kw...)) for s in seeds] .- base; (mean(d), std(d) / sqrt(length(d))))
    m, se = lost(junk = 10)
    @test m - 2se > -0.2 * mean(base)             # one proposer's ten a month cost nearly nothing; the first order of funding lost everything
    m10, se10 = lost(junk = 10, junk_by = 10)
    @test -0.3 * mean(base) < m10 + 2se10 < 0     # ten proposers' ten still cost something: the known limit
    # Safe and empty earns no standing: after passing the first stage, the next from the same proposer still comes after a newcomer's.
    empty, next, newcomer = (BenefutureSim.TrialRecord() for _ in 1:3)
    empty.stage = 3
    order, new_left = BenefutureSim.trial_order([empty, next, newcomer], [1, 1, 2], P132)
    @test findfirst(==(3), order) < findfirst(==(2), order)
    @test new_left < P132.all_cap                 # one under way always has something left for it
end
