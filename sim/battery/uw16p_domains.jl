# Probe for the UW16 stage 3 study: the same twelve agents with work and skill in all four leaves (no rule changed; world data only).
# Usage: julia -t 2 --project=sim sim/battery/uw16p_domains.jl
include(joinpath(@__DIR__, "uw16p_people.jl"))
let h = POP_HORIZONS[120]
    for seed in 1501:1503
        w = world(seed; arm = :bf, stress = :stressed, steps = 120, decisions = h.decisions, pop = true)
        sk = draw_skills(DetRNG(20261102 + seed), 12, 4, 1:4; median = 0.6)
        agents = [DomainAgent(sk[a, :], fill(0.25, 4), CALIBRATED.sloppiness) for a in 1:12]
        uw16p_report(seed; over = (agents = agents,), label = "four leaves")
    end
end
