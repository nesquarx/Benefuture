# P139 (disputes heard and settled; L96, L99, 8.53-e, 8.289). The module is `sim/src/disputes.jl`, wired into nothing. Predictions
# were fixed in COORDINATION before the code ran on seeds 5301:5332; the advance to those who cannot pay and the panel of five
# came from those, so they are judged here on fresh seeds. The undesired outcomes are arms: nobody heard, the poor priced out,
# and a second reading that may only lower a charge.
const P139_SEEDS = 5333:5364
p139_se(x) = det_std(x) / sqrt(length(x))
p139_runs(; hear = true, over...) = [run_disputes(s; hear, p = DisputeParams(; over...)) for s in P139_SEEDS]
p139_innocent(r) = filter(c -> !c.guilty && !c.serial, r.cases)
p139_cut(r) = (i = p139_innocent(r); 1 - sum(c.last for c in i) / sum(c.first for c in i))
p139_heard(r, poor) = det_mean([c.heard for c in p139_innocent(r) if c.poor == poor])
p139_serial(r; poor) = det_mean([c.first - c.last - c.paid for c in r.cases if c.serial && c.guilty && c.poor == poor])   # what disputing everything earns a charge
p139_short(r) = (g = filter(c -> c.guilty && !c.serial, r.cases); sum(c.last - c.truth for c in g) / sum(c.truth for c in g))

@testset "P139 the innocent are cleared, whatever they can pay" begin
    none, rule, unhelped = p139_runs(hear = false), p139_runs(), p139_runs(advance = false)
    cut = p139_cut.(rule)
    poor, other, barred = p139_heard.(rule, true), p139_heard.(rule, false), p139_heard.(unhelped, true)
    cost = [r.spent / sum(c.first for c in r.cases) for r in rule]
    @info "P139" cut = (det_mean(cut), p139_se(cut)) poor = det_mean(poor) other = det_mean(other) barred = det_mean(barred) cost = det_mean(cost) advanced = det_mean(r.advanced / r.spent for r in rule)
    @test all(r -> all(c -> c.last == c.first && !c.heard, r.cases), none)     # nobody heard: every wrong charge stands
    @test det_mean(cut) - 3p139_se(cut) > 0.7
    @test_broken det_mean(cut) > 0.8                                               # (1) missed on the first seeds: 0.78
    @test det_mean(barred) < 0.1                                                   # priced without an advance, the poor go unheard
    @test abs(det_mean(poor) - det_mean(other)) < 0.05                                 # (3)
    @test_broken det_mean(cost) < 0.1                                              # (4) missed: 0.12 of all charges
end

@testset "P139 disputing everything pays far less where a second reading may also raise the charge" begin
    rule, down = p139_runs(), p139_runs(both_ways = false)
    z(x) = det_mean(x) / p139_se(x)
    g = Dict((k, q) => p139_serial.(rs; poor = q) for (k, rs) in ((:rule, rule), (:down, down)) for q in (true, false))
    @info "P139 serial" Dict(k => (det_mean(v), p139_se(v)) for (k, v) in g)
    @test z(g[:down, true]) > 3                                                # (2) the poor owe no price, so lower-only pays them
    @test z(g[:down, true] .- g[:rule, true]) > 3 && det_mean(g[:rule, true]) < det_mean(g[:down, true]) / 3
    @test z(g[:rule, false]) < -3                                              # who can pay the price loses by it
    @test_broken z(g[:rule, true]) < 2                                         # missed: 1.4% of a harm of average size is left to the poor
end

@testset "P139 the harmed may dispute too, or the guilty end under the truth" begin
    both, alone = p139_short.(p139_runs()), p139_short.(p139_runs(victims = false))
    @info "P139 short" both = det_mean(both) alone = det_mean(alone)
    @test abs(det_mean(both)) < 0.01 && -0.05 < det_mean(alone) < -0.01                # (5)
end
