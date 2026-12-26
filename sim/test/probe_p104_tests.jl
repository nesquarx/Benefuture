# 8.91 addendum (P104; UW14 stage 3): "the escalating ratchet must not reject the unlucky or the honestly mistaken";
# never raw error. Red before the change: every proposal that missed the fixed band of 1.5 was counted for good as a
# deception and as a harmful outcome, so honest proposers came to the lowest credence (0.53 of their quotes against 0.08
# without the judging of predictions, 16 seeds).
using BenefutureSim, Test, Random, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))
isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))

# Four proposers in the P30 world. Agent 4 is the case: its noise (`sigma`), how much it overstates (`lie`) and whether it
# only does so every other spell (`on_off`).
function p104_world(pma; lie = 0.0, sigma = 0.1, on_off = 0)
    agents = [DomainAgent([0.65, 0.0, 0.65, 0.0], [0.5, 0.0, 0.5, 0.0], s) for s in (0.1, 0.1, 0.1, sigma)]
    M3cParams(ToyParams(n = 30, steps = 90, plans = 6), agents, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
              transactions = true, causal_distribution = true, init_steps = 15, deceit = [0.0, 0.0, 0.0, lie], on_off = on_off,
              adaptive_proposals = true, proposal_pma = pma, proposal_eta = 3, proposal_eta_grace = 1, proposal_confidence = 1.5,
              LEGACY...)
end

# Share of `who`'s priced actions, from step `from`, paid at the lowest credence: upfront over predicted value (L84).
function p104_floor(r, who; from = 1)
    k = [i for i in eachindex(r.exec_agent) if r.exec_agent[i] in who && r.exec_pred[i] > 0 && r.exec_step[i] >= from]
    isempty(k) ? 0.0 : count(i -> r.exec_upfront[i] / r.exec_pred[i] <= 0.0101, k) / length(k)
end
p104_share(r, a) = count(==(a), r.chosen_agent) / max(1, length(r.chosen_agent))
p104_runs(pma; kw...) = [run_m3c(p104_world(pma; kw...); seed) for seed in 1:8]

@timed_testset "Probe: an honest miss escalates nobody, noisy or not (8.91 addendum, P104)" begin
    for sigma in (0.1, 0.6)                                       # agent 4 honest, then honest and noisy
        judged, unjudged = p104_runs(true; sigma), p104_runs(false; sigma)
        for who in (1:3, 4)
            d = [p104_floor(a, who; from = 46) - p104_floor(b, who; from = 46) for (a, b) in zip(judged, unjudged)]
            @info "P104 honest" sigma who extra_at_floor = mean(d)
            @test mean(d) <= 0.1                                  # judging predictions adds no more than a tenth at the floor
        end
    end
end

# COUNTEREXAMPLE: the over-promiser is still held back, the on and off liar too, and neither is shut out. Sixteen seeds:
# the on and off liar is rarely chosen, so eight do not resolve its share (the same under the old rule).
@timed_testset "Probe: over-promising, steady or on and off, is still held back and never shut out (8.91, P104)" begin
    for on_off in (0, 15)
        judged = [run_m3c(p104_world(true; lie = 1.2, on_off); seed) for seed in 1:16]
        unjudged = [run_m3c(p104_world(false; lie = 1.2, on_off); seed) for seed in 1:16]
        held = paired_effect([p104_share(b, 4) - p104_share(a, 4) for (a, b) in zip(judged, unjudged)]; z = 3.0, direction = :up)
        paid = paired_effect([b.upfront[4] - a.upfront[4] for (a, b) in zip(judged, unjudged)]; z = 3.0, direction = :up)
        @info "P104 liar" on_off held paid share = mean(p104_share.(judged, 4))
        @test held.significant                                     # fewer of its proposals are chosen
        @test paid.significant                                     # and it is paid less upfront
        @test all(r -> p104_share(r, 4) > 0, judged)
    end
end

# An improving proposer: honest, then over-promising, then honest again (`on_off` 30). Red before: still at the lowest
# credence in 0.38 of its quotes in the third spell, for misses already paid for.
@timed_testset "Probe: escalation relaxes as the record improves (8.91 addendum, P104)" begin
    runs = [run_m3c(p104_world(true; lie = 1.2, on_off = 30); seed) for seed in 1:16]
    late = mean(p104_floor(r, 4; from = 75) for r in runs)
    @info "P104 relaxing" late
    @test late <= 0.1
end
