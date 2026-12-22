using Random, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))
# 8.208 (P84): foresight, what a metric model knows of a plan's per-being change before it runs (SG4). Opt-in world parameter `foresight` in [0, 1], default 1 (the true change, as before):
# a prediction is centred on foresight x the being's true change + (1 - foresight) x the plan's mean over the touched beings, per currency, then bias and noise on the same draws.
# World: 40 beings (levels 2 to 8), one plan touching 20: the six lowest lose 1.5, fourteen gain 2.0 (mean +0.95, positive). Red first (default, foresight 1): the plan is refused because the model already
# knows who the six are. Green: with foresight 0 it is admitted, and applying it drops the floor (the harm foresight would have avoided). Counterexamples: a plan of equal effects (spread 0) is the same
# at every foresight; foresight 1 is bit-identical to the unchanged prediction; the noise draws are the same at every foresight; the coupled world at foresight 1 is bit-identical to the default and at 0
# differs. Leaks of true effects into pre-execution decisions that foresight reaches: the contract harm bound and the legacy lane. Predictions and measurements over many seeds: docs/BACKPROPAGATION 8.208.
@timed_testset "Probe: foresight of per-being effects (8.208, P84)" begin
    t0 = time()
    t = ToyParams(n = 40, steps = 1, plans = 1)
    s = ToyState(collect(range(2.0, 8.0, length = 40)), fill(5.0, 40))
    du = zeros(40); du[1:6] .= -1.5; du[7:20] .= 2.0
    plan = ToyPlan(du, [i <= 20 ? 0.5 : 0.0 for i in 1:40])
    exact = MetricModel(0.0, 0.0)
    pred(f; m = exact, seed = 1, pl = plan) = BenefutureSim.predict(Xoshiro(seed), m, pl; foresight = f)
    # RED, the default: a positive mean that harms the six lowest is refused before anyone could know who they are
    @test det_mean(du[1:20]) > 0.9
    @test BenefutureSim.choose(s, [pred(1.0)], t) == 1
    # GREEN: with foresight 0 the model knows only the average, the plan is admitted, and applying it drops the floor
    @test BenefutureSim.choose(s, [pred(0.0)], t) == 2
    fl0 = BenefutureSim.floor_quantile(s.u, t.q); fl1 = BenefutureSim.floor_quantile(s.u .+ plan.du, t.q)
    @test fl1 < fl0 - 0.5
    # the predicted plan at 0 is the mean on every touched being, none elsewhere; at 0.5 halfway
    p0 = pred(0.0); mk = BenefutureSim.touched(plan)
    @test all(p0.du[mk] .== det_mean(du[mk])) && all(p0.du[.!mk] .== 0)
    @test all(isapprox.(pred(0.5).du[mk], 0.5 .* du[mk] .+ 0.5 .* det_mean(du[mk]); atol = 1e-12))
    # COUNTEREXAMPLE, no spread: equal effects are the same at every foresight, and so is the choice
    flat = ToyPlan([i <= 20 ? 0.9 : 0.0 for i in 1:40], plan.dh)
    @test pred(0.0, pl = flat).du == pred(1.0, pl = flat).du
    @test BenefutureSim.choose(s, [pred(0.0, pl = flat)], t) == BenefutureSim.choose(s, [pred(1.0, pl = flat)], t)
    # DEFAULT IDENTITY: foresight 1 returns the unchanged prediction, bit for bit, and the noisy one equals bias + noise on the true change
    noisy = MetricModel(0.1, 0.7)
    ref = let r = Xoshiro(3); n = 40
        ToyPlan(mk .* (plan.du .+ 0.1 .+ 0.7 .* randn(r, n)), mk .* (plan.dh .+ 0.1 .+ 0.7 .* randn(r, n)))
    end
    @test pred(1.0, m = noisy, seed = 3).du == ref.du && pred(1.0, m = noisy, seed = 3).dh == ref.dh
    @test BenefutureSim.predict(Xoshiro(3), noisy, plan).du == ref.du
    # SAME DRAWS: the noise is the same at every foresight, so arms are paired (difference = difference of centres)
    d = pred(0.0, m = noisy, seed = 3).du .- pred(1.0, m = noisy, seed = 3).du
    @test isapprox(d[mk], (det_mean(du[mk]) .- du[mk]); atol = 1e-12)
    # SAME INPUT, SAME ANSWER
    @test pred(0.3, m = noisy, seed = 9).du == pred(0.3, m = noisy, seed = 9).du
    # an empty plan and a one-being plan are unchanged; out-of-range foresight is refused
    z = ToyPlan(zeros(40), zeros(40)); @test BenefutureSim.foresee(z, 0.0) === z
    one = ToyPlan([1.0; zeros(39)], zeros(40)); @test BenefutureSim.foresee(one, 0.0).du == one.du
    @test_throws ArgumentError BenefutureSim.foresee(plan, 1.5)
    # COUPLED WORLD: default and foresight 1 are the same run; foresight 0 is a different one; a spread of 0 makes them the same
    mkw(f; spread = 1.0) = M3cParams(ToyParams(n = 60, steps = 120, plans = 4, spread = spread),
        [DomainAgent([0.6, 0, 0.6, 0], [0.5, 0, 0.5, 0], 0.0) for _ in 1:4], [1, 1, 2, 2], trues(4);
        λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, init_steps = 30, foresight = f)
    tw = time(); base = run_m3c(M3cParams(ToyParams(n = 60, steps = 120, plans = 4), [DomainAgent([0.6, 0, 0.6, 0], [0.5, 0, 0.5, 0], 0.0) for _ in 1:4], [1, 1, 2, 2], trues(4);
        λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, init_steps = 30); seed = 7)
    jit = time() - tw                                                                     # the first coupled run pays the one-off compile of the coupled world (shared with every other probe in probe_tests.jl)
    r1 = run_m3c(mkw(1.0); seed = 7); r0 = run_m3c(mkw(0.0); seed = 7)
    @test base.exec_true == r1.exec_true && base.floor_u == r1.floor_u && base.exec_pred == r1.exec_pred
    @test r0.exec_true != r1.exec_true
    @test all(isfinite, r0.exec_pred) && length(r0.exec_pred) > 0
    @test_throws ArgumentError mkw(1.2)
    # the contract bound and the legacy lane read the plan through `foresee` (a knowable plan, not the true one)
    src = read(joinpath(@__DIR__, "..", "src", "m3c.jl"), String)
    @test occursin("plan_value(foresee(kn(plan), p.foresight), t), -offer_min)", src) && occursin("plan_value(foresee(kn(plan), p.foresight), t)   # knowable", src)
    wall = time() - t0
    @info "P84 wall time (s), with and without the one-off compile" wall wall - jit
    @test wall - jit < 60
end
