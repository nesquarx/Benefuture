# Where the time of a living-world run goes as agents grow (UW16 stage 3 study), and how many grown people there are.
# Usage: julia -t 2 --project=sim sim/battery/uw16p_where.jl
include(joinpath(@__DIR__, "uw16p_people.jl"))
for na in (12, 12, 48, 120)
    h = POP_HORIZONS[120]
    w = world(1501; arm = :bf, stress = :stressed, steps = 120, decisions = h.decisions, pop = true, n_agents = na)
    ta = @elapsed tr = run_m3c(w.econ; seed = 1501)
    tb = @elapsed run_coupled(w.econ, w.gov; seed = 1501, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true, unified = false)
    tc = @elapsed r = run_coupled(w.econ, w.gov; seed = 1501, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true, unified = w.unified)
    lv = r.econ_trace.pop.levels
    @printf("na %d: economy alone %.1f s, with governance %.1f s, unified %.1f s; adults %d -> %d, sd_u %.2f -> %.2f\n",
            na, ta, tb, tc, lv[1].adults, lv[end].adults, lv[1].sd_u, lv[end].sd_u)
    flush(stdout)
end
