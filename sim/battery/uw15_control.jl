# Control for UW15 stage 2a's prediction 5 (8.249): what the supply lost to the stress world's three catastrophes costs, under
# each reserve rule. The same catastrophes with and without their supply loss, paired by seed.
# Usage: julia --project=sim -t 4 sim/battery/uw15_control.jl > control.csv
include(joinpath(@__DIR__, "uw15_wiring.jl"))

const NO_SUPPLY = stress_disasters(local_supply = 0.0, catastrophe_supply = 0.0)
const EARLIER = LivingSupply(rule = :today)
const CONTROL_ARMS = (ra_sup = (pop_disasters = UW15_STRESS,), ra_nosup = (pop_disasters = NO_SUPPLY,),
                      td_sup = (pop_disasters = UW15_STRESS, pop_supply = EARLIER),
                      td_nosup = (pop_disasters = NO_SUPPLY, pop_supply = EARLIER))
jobs = [(a, s) for a in keys(CONTROL_ARMS) for s in 901:916]
rows = Vector{String}(undef, length(jobs))
Threads.@threads :dynamic for i in eachindex(jobs)
    a, s = jobs[i]
    h = POP_HORIZONS[120]
    w = world(s; arm = :bf, stress = :stressed, steps = 120, decisions = h.decisions, pop = true)
    econ = with_fields(w.econ, merge(getfield(CONTROL_ARMS, a), (privilege_log = Any[],)))
    e = run_coupled(econ, w.gov; seed = s, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true,
                    unified = w.unified).econ_trace
    l, z = e.living_supply, e.pop.levels[end]
    lost = join([round(d.supply; digits = 3) for d in e.disasters if d.catastrophe], "/")
    rows[i] = join((a, s, l.ordinary_lost, l.unmet_harm, l.unmet_months, l.stock, l.spare, l.per_head_first, l.per_head_last,
                    z.floor_h, z.median_h, e.pop.births, lost), ",")
end
println("arm,seed,ordinary_lost,unmet_harm,unmet_months,stock,spare,per_head_first,per_head_last,floor_h,median_h,births,catastrophe_supply")
foreach(println, rows)
