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
function p107_world(seed; judges = Float64[], bias = Float64[], cluster = Int[], min_share = 1.0, accuse = 0.01, unrecorded = false, forks = Tuple{Int,Int,Int,Float64}[], n = 6)
    agents = [DomainAgent([0.6, 0.6], [0.5, 0.5], 0.0) for _ in 1:n]
    p = M3cParams(ToyParams(n = 30, steps = P107_MONTHS, plans = 6), agents, [1, 1], trues(2);
                  LEGACY..., p_side = 1.0, side_size = 0.3, side_share = 0.3, p_foresee = 1.0, side_scale = [1.0, 1.0, 1.0, 1.0, 4.0, 1.0, 1.0][1:n], forks = forks,
                  λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, endowment = 500.0, init_steps = 0,
                  repair_efficiency = 1.0, frivolous = [0.0, 0.0, 0.0, 0.0, 0.0, 0.5, 0.0][1:n], slander = zeros(Int, n), advap = true,
                  g_screen = :entity, g_view_σ = BenefutureSim.CALIBRATED.view_σ, sanction_pattern_min = 3, sanction_min_share = min_share,
                  judges = judges, judge_bias = bias, judge_cluster = cluster, false_accusation_rate = accuse, accuse_unrecorded = unrecorded,
                  restraint_audit = !isempty(judges), acquittal_audit = !isempty(judges))
    run_m3c(p; seed = seed)
end
p107_stops(tr, a) = count(x -> x.agent == a, tr.restraint_stops)

# Runs with a fork at the last month (so the slot exists and nothing differs before it), takes the first verdict that
# stands for at least a year's stops, then forks that agent the month after.
function p107_fork_check(seeds)
    for s in seeds
        base = p107_world(s; judges = P107_JUDGES, accuse = 0.2, forks = [(P107_MONTHS, 5, 7, 0.5)], n = 7)
        for e in base.restraint_log
            e.stands && e.until - e.step >= 6 && e.step <= P107_MONTHS - 12 && e.agent <= 6 || continue
            t = p107_world(s; judges = P107_JUDGES, accuse = 0.2, forks = [(e.step + 1, e.agent, 7, 0.5)], n = 7)
            any(x -> x.agent == 7 && x.col == e.col && x.step < e.until, t.restraint_stops) && return (found = true, stopped = true)
        end
    end
    (found = false, stopped = false)
end

@timed_testset "Probe: a careless agent's own-deed crimes fall under restraint by verdict; the slanderer is not barred (P107)" begin
    seeds = 1:8
    none = [p107_world(s) for s in seeds]
    panel = [p107_world(s; judges = P107_JUDGES) for s in seeds]
    # the captured panel as prediction (4) was fixed for it: accusations heard though the record shows no pattern
    cap = [p107_world(s; judges = P107_JUDGES, bias = P107_BIAS, cluster = P107_CLUSTER, unrecorded = true) for s in seeds]
    lot = [p107_world(s; judges = P107_JUDGES, min_share = 0.1) for s in seeds]   # the record qualifies on report crimes too
    d0, d1 = [t.deed_crimes[P107_CARELESS] for t in none], [t.deed_crimes[P107_CARELESS] for t in panel]
    fall = 1 - sum(d1) / sum(d0)
    stops_slanderer = [p107_stops(t, P107_SLANDERER) for t in lot]
    println("P107 careless deeds: no panel ", d0, " panel ", d1, " fall ", round(fall, digits = 3))
    println("P107 slanderer stops (record also read by the lot's share) ", stops_slanderer, " deeds by own hand ", [t.deed_crimes[P107_SLANDERER] for t in none])
    # months each honest agent stood barred in some domain
    barred(t, a) = count(m -> any(e -> e.agent == a && e.stands && e.step <= m < e.until, t.restraint_log), 1:P107_MONTHS)
    honest_share = sum(barred(t, a) for t in panel, a in 1:4) / (4 * P107_MONTHS * length(seeds))
    true_r = sum(t.justified_restraints_effective for t in panel); false_r = sum(t.false_restraints_effective for t in panel)
    alarms = count(t -> t.restraint_alarm_step > 0, cap)
    println("P107 panel (accusations need the record): cases ", [t.restraint_cases for t in panel], " verdicts ", [t.restraint_verdicts for t in panel], " acquittals ", [t.restraint_acquittals for t in panel], " stops ", [length(t.restraint_stops) for t in panel], " true/false standing ", (true_r, false_r), " honest barred share ", round(honest_share, digits = 4))
    println("P107 careless barred months ", [barred(t, P107_CARELESS) for t in panel], " slanderer barred months ", [barred(t, P107_SLANDERER) for t in panel], " captured (accusations unrecorded): alarms ", alarms, "/", length(seeds), " false/true ", (sum(t.false_restraints_effective for t in cap), sum(t.justified_restraints_effective for t in cap)))
    # (1) structural, every seed and arm: a proposal is stopped only under a standing verdict on that agent in that domain,
    # and a conviction has a term of at least the base
    for t in vcat(panel, cap, lot)
        @test all(x -> any(e -> e.stands && e.agent == x.agent && e.col == x.col && e.step <= x.step < e.until, t.restraint_log), t.restraint_stops)
        @test all(e -> e.until - e.step >= 6, filter(e -> e.stands, t.restraint_log))
    end
    @test sum(length(t.restraint_stops) for t in panel) > 0                            # restraint bites
    # a term ends (the agent acts again after it) and other domains stay open (it acts during it)
    after = [any(k -> t.chosen_agent[k] == e.agent && t.chosen_step[k] >= e.until, eachindex(t.chosen_agent)) for t in panel for e in t.restraint_log if e.stands && e.until <= P107_MONTHS - 6]
    during = [any(k -> t.chosen_agent[k] == e.agent && e.step <= t.chosen_step[k] < e.until, eachindex(t.chosen_agent)) for t in panel for e in t.restraint_log if e.stands]
    @test any(after) && any(during)
    @test all(==(0), stops_slanderer)                             # reports are priced; they open no case
    @test honest_share < 0.05 && false_r < true_r                 # prediction (3)
    @test_broken alarms >= 6                                      # prediction (4): missed, measured 2 of 8 at the world's accusation rate
    # the capture of the 8.170 probe also has the capturer accuse on every proposal: reported apart, not the prediction
    flooded = [p107_world(s; judges = P107_JUDGES, bias = P107_BIAS, cluster = P107_CLUSTER, accuse = 1.0, unrecorded = true) for s in seeds]
    fa = count(t -> t.restraint_alarm_step > 0, flooded)
    println("P107 captured and accusing on every proposal (accusations unrecorded): alarms ", fa, "/", length(seeds), " false/true standing ", (sum(t.false_restraints_effective for t in flooded), sum(t.justified_restraints_effective for t in flooded)), " stops ", sum(length(t.restraint_stops) for t in flooded), " cases ", sum(t.restraint_cases for t in flooded))
    println("P107 cases judged true/false (panel): ", (count(e -> e.guilty, vcat((t.restraint_log for t in panel)...)), count(e -> !e.guilty, vcat((t.restraint_log for t in panel)...))), " first true case month ", [(x = [e.step for e in t.restraint_log if e.guilty]; isempty(x) ? 0 : minimum(x)) for t in panel])
    @test fa >= 6                                                 # a capturer who also floods is flagged
    @test_broken fall >= 0.3                                      # prediction (2): missed, measured 0.08
    # spreading does not help past the pattern: a case for a deed done needs the pattern first
    @test all(t -> all(a -> count(e -> e.guilty && e.agent == a, t.restraint_log) <= max(0, t.deed_crimes[a] - 3), 1:6), panel)
    # forking sheds no term: fork a barred agent the month after its verdict and the fork is stopped there too
    forked = p107_fork_check(seeds)
    @test forked.found && forked.stopped
    # last resort (8.170, 8.238): no case is heard against an agent whose own-deed record in that domain was below the
    # minimum, with an honest panel or a captured one, however often it is accused
    strict = vcat(panel, [p107_world(s; judges = P107_JUDGES, bias = P107_BIAS, cluster = P107_CLUSTER, accuse = 1.0) for s in seeds])
    below = sum(count(e -> e.record < 3, t.restraint_log) for t in strict)
    println("P107 cases heard below the pattern: ", below, " of ", sum(length(t.restraint_log) for t in strict))
    @test below == 0
    # COUNTEREXAMPLE: without a panel nothing is stopped by verdict, whatever the record
    @test all(t -> isempty(t.restraint_stops) && t.restraint_cases == 0, none)
end
