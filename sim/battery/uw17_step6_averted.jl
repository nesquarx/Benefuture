# UW17 step 6 (P129; 8.251, 8.260): harm averted wired into :bf unified (pop = true).
# Paired on fresh seeds 3001:3032 (`on`: averted = true vs `off`: averted = false).
# Usage: julia --project=sim sim/battery/uw17_step6_averted.jl --seeds 3001:3032 --shard 1 --out sim/battery/results
#        julia --project=sim sim/battery/uw17_step6_averted.jl --report sim/battery/results
include(joinpath(@__DIR__, "pop_gates.jl"))
using Statistics, Printf

const UW17_S6_ARMS = (on = (averted = true,),
                      off = (averted = false,))

function uw17_s6_reading(seed::Integer, arm::Symbol; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    t_s = @elapsed begin
        w = world(seed; arm = :bf, stress = :stressed, steps = steps, decisions = h.decisions, pop = true, getfield(UW17_S6_ARMS, arm)...)
        tr = run_coupled(w.econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions, continuous = true,
                         unified = w.unified)
    end
    e = tr.econ_trace
    lv = e.pop.levels
    z = lv[end]
    av_cnt = hasproperty(e, :averted) ? e.averted.count : 0
    av_rew = hasproperty(e, :averted) ? e.averted.rewards : 0.0
    av_com = hasproperty(e, :averted) ? e.averted.commons : 0.0
    (secs = t_s,
     acts = length(e.exec_agent),
     averted_count = av_cnt,
     averted_rewards = av_rew,
     averted_commons = av_com,
     disaster_deaths = e.pop.disaster_deaths,
     births = length(e.pop.parents),
     deaths = count(>(0), e.actor_person.died),
     floor_u = z.floor_u,
     median_u = z.median_u,
     floor_h = z.floor_h,
     median_h = z.median_h,
     sd_u0 = lv[1].sd_u,
     gov_acc = tr.gov_acc)
end

function uw17_s6_main(args)
    si = findfirst(==("--seeds"), args)
    oi = findfirst(==("--out"), args)
    shi = findfirst(==("--shard"), args)
    sr = args[si + 1]
    out = args[oi + 1]
    shard = shi === nothing ? nothing : args[shi + 1]
    lo, hi = parse.(Int, split(sr, ":"))
    jobs = [(a, s) for s in lo:hi for a in (:on, :off)]
    rows = NamedTuple[]
    for (a, s) in jobs
        r = uw17_s6_reading(s, a)
        push!(rows, r)
        println("done (:", a, ", ", s, ") in ", round(r.secs; digits = 1), " s")
        flush(stdout)
    end
    mkpath(out)
    fname = shard === nothing ? "uw17_step6_averted.csv" : "uw17_step6_averted.$(shard).csv"
    open(joinpath(out, fname), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
end

if abspath(PROGRAM_FILE) == @__FILE__()
    uw17_s6_main(ARGS)
end
