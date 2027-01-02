# UW16 stage 3 design study (docs/studies/uw16_stage3_people.md): measurement only, no rule changed.
# How acts reach people today, how income spreads among the agents, and what a living-world run costs as agents grow.
# Usage: julia -t 2 --project=sim sim/battery/uw16p_people.jl [seeds] [agent counts]
include(joinpath(@__DIR__, "pop_gates.jl"))
using Statistics, Printf

function uw16p_run(seed; n_agents = 12, steps = 120, over = (;))
    h = POP_HORIZONS[steps]
    w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true, n_agents = n_agents)
    log = Any[]
    t = @elapsed tr = Base.ScopedValues.with(BenefutureSim.MIX_LOG => log) do
        run_coupled(with_fields(w.econ, over), w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions,
                    continuous = true, unified = w.unified)
    end
    tr.econ_trace, log, t
end

function uw16p_report(seed; n_agents = 12, steps = 120, over = (;), label = "")
    e, log, t = uw16p_run(seed; n_agents, steps, over)
    na = n_agents
    acts = [count(==(a), e.exec_agent) for a in 1:na]
    credit = vec(sum(e.h_pos_own, dims = 2)); debit = vec(sum(e.h_neg_own, dims = 2))
    held = vec(sum(e.balance, dims = 2))
    paid = [x for x in log if x.site === :paid && x.kind !== :pledge]
    lv = e.pop.levels
    @printf("seed %d na %d %s: %.1f s | acts %d (%.2f/month), priced %d | per agent %s\n", seed, na, label, t,
            length(e.exec_agent), length(e.exec_agent) / steps, length(e.chosen_step), na <= 16 ? string(acts) : string(extrema(acts)))
    isempty(e.touched) || @printf("   reach per priced act: median %.0f, mean %.1f, range %s; living %d at end of %d ever\n",
            median(e.touched), mean(e.touched), extrema(e.touched), e.pop.population_alive, e.pop.population_total)
    top = sort(credit, rev = true)
    @printf("   positive record: top quarter holds %.0f%%, bottom half %.0f%%; per agent %s\n",
            100 * sum(top[1:max(1, na ÷ 4)]) / sum(top), 100 * sum(top[(na ÷ 2 + 1):end]) / sum(top), na <= 16 ? string(round.(Int, credit)) : "")
    na <= 16 && println("   final balance (summed for reading only) ", round.(Int, held), "  harm record ", round.(Int, debit))
    @printf("   acts by true leaf %s | floor_u %.2f -> %.2f, median_u %.2f -> %.2f, floor_h %.2f -> %.2f, median_h %.2f -> %.2f\n",
            string([count(==(l), e.true_leaf) for l in 1:4]), lv[1].floor_u, lv[end].floor_u, lv[1].median_u, lv[end].median_u,
            lv[1].floor_h, lv[end].floor_h, lv[1].median_h, lv[end].median_h)
    flush(stdout)
end

if abspath(PROGRAM_FILE) == @__FILE__
    seeds = length(ARGS) >= 1 ? (:)(parse.(Int, split(ARGS[1], ":"))...) : 1:2
    counts = length(ARGS) >= 2 ? parse.(Int, split(ARGS[2], ",")) : [12]
    uw16p_report(first(seeds); n_agents = first(counts), label = "(warm-up, compiles)")
    for na in counts, s in seeds
        uw16p_report(s; n_agents = na)
    end
end
