# P86 (UW1, 8.211): common random numbers across population sizes. Admitting one bystander at step 1 changes who is in
# the world, not the noise that falls on those already in it, so the deepest single-being drop (harm's peak) of the same
# seed stays where it was. Smallest world that shows it: 60 beings, 3 domains, heavy-tailed hazards, no births, deaths,
# research or teaching.
@testset "Probe P86: a bystander does not re-roll the hazard lottery (UW1, 8.211)" begin
    ag = [DomainAgent([0.6, 0.4, 0.5], [0.4, 0.3, 0.3], 0.1) for _ in 1:6]
    w(acc) = M3cParams(ToyParams(n = 60, steps = 80, plans = 8), ag, [1, 1, 2], trues(3);
        λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, endowment = 20.0,
        p_hazard = 0.1, hazard_share = 0.3, hazard_size = 20.0, guardians = [1, 2, 3], diligence = fill(0.5, 6),
        pop_coupling = true, pop_p_birth = 0.0, pop_lifespan = 0, pop_p_research = 0.0, pop_lessons = 0,
        pop_accession = acc)
    cohort = [(1, [60.0], [60.0])]
    alone = [run_m3c(w(typeof(cohort)()); seed = s) for s in 1:6]
    with1 = [run_m3c(w(cohort); seed = s) for s in 1:6]
    @test all(r -> r.pop.accessions_admitted == 1, with1)
    a = [maximum(r.worst_drop) for r in alone]
    b = [maximum(r.worst_drop) for r in with1]
    @info "P86 harm's peak, alone / with one bystander" a b
    @test all(a .> 10.0)                              # hazards reach beings: there is a lottery to re-roll
    @test all(abs.(a .- b) .<= 0.1 .* a)              # and the bystander does not re-roll it
end
