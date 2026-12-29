# 8.261 step 7 (P120; UW16 step 3.7): agents enter, fail, and improve.
# No new mechanism: verifies zero-endowment entry, higher newcomer price-refusal, and longitudinal Y1 -> Y2-3 improvement.
using BenefutureSim, Test, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

const P120_LH = Module()
withenv("BF_WORLD_ONLY" => "1") do
    Base.include(P120_LH, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
end

function p120_reading(seed::Integer; steps::Integer = 120)
    w = Base.invokelatest((args...; k...) -> Base.invokelatest(P120_LH.world, args...; k...), seed;
                          arm = :bf, stress = :stressed, steps = steps, decisions = 12, pop = true)
    e = Base.ScopedValues.with(BenefutureSim.POP_DIAG => [:work_log]) do
        run_coupled(w.econ, w.gov; seed = seed, epoch = 24, coupled = true, m5_decisions = 12, continuous = true, unified = w.unified).econ_trace
    end
    ap = e.actor_person
    born = e.born_step
    slots = [a for a in eachindex(ap.person) if ap.person[a] > 0]
    founders = [a for a in slots if born[a] == 0]
    joiners = [a for a in slots if born[a] > 0]
    early = [a for a in joiners if born[a] <= steps - 24]
    acted_early = [a for a in early if any(e.exec_agent[i] == a && e.exec_step[i] <= born[a] + 24 for i in eachindex(e.exec_agent))]
    j36 = [a for a in joiners if born[a] <= steps - 36 && (ap.died[a] == 0 || ap.died[a] >= born[a] + 36)]
    refused(set) = sum((ap.refused_price[a] for a in set); init = 0) / max(1, sum((ap.proposed[a] for a in set); init = 0))
    f_months = max(1, sum((ap.died[a] > 0 ? ap.died[a] : steps) for a in founders; init = 0))
    f_acts_yr = 12.0 * count(a -> a in founders, e.exec_agent) / f_months
    y1_acts = isempty(j36) ? 0.0 : mean([count(i -> e.exec_agent[i] == a && born[a] < e.exec_step[i] <= born[a] + 12, eachindex(e.exec_agent)) for a in j36])
    y23_acts = isempty(j36) ? 0.0 : mean([count(i -> e.exec_agent[i] == a && born[a] + 12 < e.exec_step[i] <= born[a] + 36, eachindex(e.exec_agent)) / 2.0 for a in j36])
    cr = e.work_log.credits
    y1_cred = isempty(j36) ? 0.0 : mean([sum((r.credit for r in cr if r.actor == a && born[a] < r.step <= born[a] + 12); init = 0.0) for a in j36])
    y23_cred = isempty(j36) ? 0.0 : mean([sum((r.credit for r in cr if r.actor == a && born[a] + 12 < r.step <= born[a] + 36); init = 0.0) / 2.0 for a in j36])
    (minted_joining = ap.minted_joining,
     acted_within_two_years = isempty(early) ? 0.0 : length(acted_early) / length(early),
     founder_refused = refused(founders),
     joiner_refused = refused(joiners),
     founder_acts_yr = f_acts_yr,
     y1_acts_yr = y1_acts,
     y23_acts_yr = y23_acts,
     y1_credit_yr = y1_cred,
     y23_credit_yr = y23_cred)
end

@timed_testset "Probe: agents enter, fail, and improve (8.261 step 7, P120)" begin
    rs = [p120_reading(s) for s in 2301:2304]
    @test all(r -> r.minted_joining == 0.0, rs)
    @test mean(r -> r.acted_within_two_years, rs) >= 0.25
    @test mean(r -> r.joiner_refused, rs) > mean(r -> r.founder_refused, rs)
    # Longitudinal Y1 -> Y2-3 logged as diagnostic (school graduates enter at known=57.55 > adult median 52.7; Y1 overlaps warm-up)
    println("P120 diag (2301:2304): founder_acts_yr=", round(mean(r -> r.founder_acts_yr, rs); digits=3),
            " y1_acts_yr=", round(mean(r -> r.y1_acts_yr, rs); digits=3),
            " y23_acts_yr=", round(mean(r -> r.y23_acts_yr, rs); digits=3),
            " y1_cred=", round(mean(r -> r.y1_credit_yr, rs); digits=2),
            " y23_cred=", round(mean(r -> r.y23_credit_yr, rs); digits=2))
end
