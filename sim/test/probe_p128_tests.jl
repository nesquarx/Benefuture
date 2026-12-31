# UW17 step 5 (P128; 8.86): community accession (pop_accession) wired into :bf unified (pop = true).
using BenefutureSim, Test, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P128_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P128_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

p128_with(p::M3cParams, kw) = M3cParams((haskey(kw, f) ? kw[f] : getfield(p, f) for f in fieldnames(M3cParams))...)

function p128_run(seed; steps::Integer = 24, change = (;), kw...)
    w = Base.invokelatest((args...; k...) -> Base.invokelatest(P128_LH.world, args...; k...), seed;
                          arm = :bf, stress = :stressed, steps = steps, decisions = 12, pop = true, kw...)
    econ = isempty(change) ? w.econ : p128_with(w.econ, change)
    tr = run_coupled(econ, w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w.unified)
    w, tr
end

@timed_testset "Probe: community accession in :bf unified (UW17 step 5, P128)" begin
    # 1. Structural defaults on pop=true vs pop=false
    w_uni = Base.invokelatest(P128_LH.world, 2901; arm = :bf, pop = true, steps = 120, decisions = 12)
    @test length(w_uni.econ.pop_accession) == 1
    @test length(w_uni.econ.pop_accession[1][2]) == 6

    w_nopop = Base.invokelatest(P128_LH.world, 2901; arm = :bf, pop = false, steps = 24, decisions = 12)
    @test isempty(w_nopop.econ.pop_accession)

    # 2. Bit-exact determinism when switched off
    w_off1, tr_off1 = p128_run(2901; steps = 24, accession = false)
    _, tr_off2 = p128_run(2901; steps = 24, accession = false)
    @test isempty(w_off1.econ.pop_accession)
    @test tr_off1.econ_trace.exec_agent == tr_off2.econ_trace.exec_agent
    @test tr_off1.econ_trace.balance == tr_off2.econ_trace.balance

    # 3. Admissible community (52.0, 50.0) is admitted and adults keep arriving u (> 20.0)
    _, tr_on = p128_run(2901; steps = 120, accession = true)
    @test tr_on.pop.accessions_admitted == 1
    @test tr_on.pop.accessions_refused == 0
    @test tr_on.econ_trace.actor_person.unrostered == 0
    @test tr_on.econ_trace.actor_person.phantom == 0
    @test tr_on.econ_trace.actor_person.minted_joining == 0.0
    @test count(>(20.0), tr_on.econ_trace.being_u) >= 120

    # 4. Counterexample: below-floor community (10.0, 10.0) is refused
    _, tr_ref = p128_run(2901; steps = 120, accession = true,
                         change = (pop_accession = [(60, fill(10.0, 6), fill(10.0, 6))],))
    @test tr_ref.pop.accessions_admitted == 0
    @test tr_ref.pop.accessions_refused == 1
end
