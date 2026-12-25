# P102 (UW15, 8.230 C4, C5, E1; 8.237 S9, S14): a warned disaster still leaves harm, and people can die of one.
# The outcomes are read from the engine in `p102_outcome`.

"Today's engine: hazards on everyone, four guardians, every warning received and acted on."
function p102_outcome(seed)
    agents = [DomainAgent([0.0, 0.0, 0.0, 0.0], [1.0, 0.0, 0.0, 0.0], 0.0) for _ in 1:6]
    w(ph, warned) = M3cParams(ToyParams(n = 120, steps = 1, plans = 10), agents, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, init_steps = 0,
                      p_hazard = ph, hazard_share = 1.0, hazard_size = 20.0, guardians = [1, 1, 1, 1], p_informed = warned, diligence = ones(6))
    calm, hit, unwarned = run_m3c(w(0.0, 1.0); seed), run_m3c(w(1.0, 1.0); seed), run_m3c(w(1.0, 0.0); seed)
    lost(r) = sum(max.(0.0, calm.being_h .- r.being_h))
    (events = hit.hazards, harm = lost(hit), unaided = lost(unwarned), deaths = 0)   # the engine has no death of a hazard
end

@testset "P102 a warned disaster still leaves harm, and people can die of one" begin
    r = [p102_outcome(s) for s in 1:3]
    @test all(x -> x.events == 1, r)
    @test all(x -> x.harm > 0.3 * x.unaided, r)      # acting softens a disaster and never cancels it
    @test sum(x.deaths for x in r) > 0
end
