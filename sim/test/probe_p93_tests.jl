# 8.227 (P93; UW10): records predict a distribution, not a mean. Each row keeps its plan's planned magnitude; a plan is valued over the recorded
# outcomes per unit of magnitude (`certain_change`), so plan size and rare concentrated harm both count. The baseline asserted first is the
# undesired outcome under `:average`: a plan with rare deep harm is valued as useful.
const B93 = BenefutureSim
const T93 = ToyParams(n = 40)
value93(v) = B93.plan_value(ToyPlan([v], [v]), ToyParams(n = 1))

# records of 8 executions of 40 beings each, one row in `every` a deep loss
function world93(mode; every = 20, deep = -5.0, size = 1.0, kw...)
    L = B93.LearnedWorld(B93.LearnedParams(; mode, p_mod = 0.0, kw...), 1)
    key = (1, 1, 1, 1)
    y = [every > 0 && i % every == 0 ? deep : 0.6 for i in 1:320]
    for k in 0:7
        z = y[40k+1:40k+40]
        B93.lw_record!(L, key, trues(40), ToyPlan(z, z), nothing; size)
    end
    L, key, y
end
known93(L, key; size = 1.0) = B93.lw_known(L, key, [i <= 8 for i in 1:40]; size, t = T93)[1]

@testset "Probe: a plan with rare deep harm is not valued as useful (8.227, P93)" begin
    La, key, y = world93(:average)
    expected = 8 * mean(value93.(y))
    @test expected < 0
    @test B93.plan_value(known93(La, key), T93) > 0      # the baseline: the mean change prices the plan as useful
    Ld, key, _ = world93(:distribution)
    got = B93.plan_value(known93(Ld, key), T93)
    @test got < 0
    @test isapprox(got, expected; rtol = 1e-9)           # exactly the expectation over the records
end

@testset "Probe: equal outcomes give their own change, safe work stays useful (8.227, P93)" begin
    L, key, _ = world93(:distribution; every = 0)
    k = known93(L, key)
    @test all(isapprox(v, 0.6; atol = 1e-12) for v in k.du[1:8]) && all(==(0.0), k.du[9:40])
    @test B93.plan_value(k, T93) > 0
end

@testset "Probe: a larger plan is priced by the records per unit of magnitude (8.227, P93)" begin
    L, key, y = world93(:distribution; size = 0.5)       # recorded at magnitude 0.5
    for m in (0.5, 1.5)
        @test isapprox(B93.plan_value(known93(L, key; size = m), T93), 8 * mean(value93.(y .* (m / 0.5))); rtol = 1e-9)
    end
    @test B93.plan_value(known93(L, key; size = 1.5), T93) < B93.plan_value(known93(L, key; size = 0.5), T93) < 0
    @test B93.lw_size(ToyPlan([1.0, 0.0, -3.0], [0.0, 0.0, 2.0])) == 1.5
end

@testset "Probe: the bound drops the oldest rows loudly (8.227, P93)" begin
    log = String[]
    L = B93.LearnedWorld(B93.LearnedParams(mode = :distribution, rec_cap = 40, p_mod = 0.0), 1)
    key = (1, 1, 1, 1)
    z = fill(0.6, 40)
    for k in 1:3
        B93.lw_record!(L, key, trues(40), ToyPlan(z, z), nothing; size = 1.0, degrade = (m, s, r) -> push!(log, m))
    end
    @test length(L.rec[key].u) == length(L.rec[key].m) == 40
    @test "technique record distribution" in log
    @test_throws Exception B93.lw_record!(L, key, trues(40), ToyPlan(z, z), nothing)   # a row without its magnitude is refused
end

@testset "Probe: in the running world, records at rare deep harm turn the prediction (8.227, P93)" begin
    ag = [DomainAgent([0.6, 0.0], [1.0, 0.0], 0.1) for _ in 1:4]
    w(mode) = M3cParams(ToyParams(n = 40, steps = 80, plans = 4), ag, [1, 1], trues(2);
                        λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, p_side = 0.3, side_size = 3.0,
                        learned = B93.LearnedParams(; mode, p_mod = 0.0))
    res = Dict(m => [run_m3c(w(m); seed) for seed in 9001:9003] for m in (:average, :distribution))
    pred(m) = [mean(x.exec_pred) for x in res[m] if !isempty(x.exec_pred)]
    acts(m) = sum(length(x.exec_agent) for x in res[m])
    @info "P93 running world" average_actions = acts(:average) distribution_actions = acts(:distribution) average_pred = pred(:average) distribution_pred = pred(:distribution)
    @test acts(:distribution) < acts(:average)
    @test get(res[:distribution][1].learned.diag, :distribution, 0) > 0
    @test get(res[:distribution][1].learned.diag, :unregistered, 0) == 0
end
