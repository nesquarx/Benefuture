# 8.170, 8.230 C3, 8.238 (P107; UW15 stage 2b): restraint only by a panel's verdict, as a last resort. A case opens when
# an agent does a new crime by its own deed in a domain where its pattern of such crimes had already reached the pattern
# minimum (so escalated escrow came first). One case, one verdict: a conviction bars that agent's proposals in that
# domain for a term, then it is free. Reports open no case. Red on the code before: a careless agent goes on doing the
# same crimes with nothing to stop it, and the panel of before bars the slanderer for its report penalties.
using BenefutureSim, Test
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))
isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))

const P107_JUDGES = [0.3, 0.5, 0.8, 0.5, 0.4, 0.6, 0.7, 0.5]        # evidence-reading noise per expert (as restraint_balance.jl)
const P107_BIAS = [6.0, 6.0, 6.0, 6.0, 6.0, 6.0, 6.0, 0.0]
const P107_CLUSTER = [1, 1, 1, 1, 1, 1, 1, 2]
const P107_CARELESS, P107_SLANDERER, P107_MONTHS = 5, 6, 60

# Six agents: four honest, one careless (the side effects of its own actions are four times as large, so more of them
# are net harm, which is a crime when foreseen), one slanderer (frivolous reports, penalised: report crimes). Every
# action has a side effect (`p_side` 1) so that a careless record exists within 60 months.
function p107_world(seed; judges = Float64[], bias = Float64[], cluster = Int[], min_share = 1.0, accuse = 0.01)
    agents = [DomainAgent([0.6, 0.6], [0.5, 0.5], 0.0) for _ in 1:6]
    p = M3cParams(ToyParams(n = 30, steps = P107_MONTHS, plans = 6), agents, [1, 1], trues(2);
                  LEGACY..., p_side = 1.0, side_size = 0.3, side_share = 0.3, p_foresee = 1.0, side_scale = [1.0, 1.0, 1.0, 1.0, 4.0, 1.0],
                  λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, endowment = 500.0, init_steps = 0,
                  repair_efficiency = 1.0, frivolous = [0.0, 0.0, 0.0, 0.0, 0.0, 0.5], slander = zeros(Int, 6), advap = true,
                  g_screen = :entity, g_view_σ = BenefutureSim.CALIBRATED.view_σ, sanction_pattern_min = 3, sanction_min_share = min_share,
                  judges = judges, judge_bias = bias, judge_cluster = cluster, false_accusation_rate = accuse,
                  restraint_audit = !isempty(judges), acquittal_audit = !isempty(judges))
    run_m3c(p; seed = seed)
end
p107_stops(tr, a) = count(x -> x.agent == a, tr.restraint_stops)

@timed_testset "Probe: a careless agent's own-deed crimes fall under restraint by verdict; the slanderer is not barred (P107)" begin
    seeds = 1:8
    none = [p107_world(s) for s in seeds]
    panel = [p107_world(s; judges = P107_JUDGES) for s in seeds]
    cap = [p107_world(s; judges = P107_JUDGES, bias = P107_BIAS, cluster = P107_CLUSTER) for s in seeds]
    lot = [p107_world(s; judges = P107_JUDGES, min_share = 0.1) for s in seeds]   # the record qualifies on report crimes too
    d0, d1 = [t.deed_crimes[P107_CARELESS] for t in none], [t.deed_crimes[P107_CARELESS] for t in panel]
    fall = 1 - sum(d1) / sum(d0)
    stops_slanderer = [p107_stops(t, P107_SLANDERER) for t in lot]
    println("P107 careless deeds none ", d0, " panel ", d1, " fall ", round(fall, digits = 3))
    println("P107 slanderer stops ", stops_slanderer, " honest deeds ", [sum(t.deed_crimes[1:4]) for t in none], " slanderer deeds ", [t.deed_crimes[P107_SLANDERER] for t in none], " stops ", [length(t.restraint_stops) for t in panel])
    @test fall >= 0.3                                             # prediction (2)
    @test all(==(0), stops_slanderer)                             # reports are priced; they open no case
end
