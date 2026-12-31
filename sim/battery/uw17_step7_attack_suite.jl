# UW17 step 7 (P130): unified 7-vector attack suite on the living unified world (pop = true).
# Paired on fresh seeds 3101:3132 (`on`: :bf vs `off`: :status_quo), both carrying the identical attacker overlay.
# Usage: julia --project=sim sim/battery/uw17_step7_attack_suite.jl --seeds 3101:3132 --shard 1 --out sim/battery/results
include(joinpath(@__DIR__, "pop_gates.jl"))
using Statistics, Printf

uw17_s7_with(p::M3cParams, kw) = M3cParams((haskey(kw, f) ? kw[f] : getfield(p, f) for f in fieldnames(M3cParams))...)

function uw17_s7_attack_overlay(na::Int)
    (model_collude = 0.25,
     model_collude_bias = 2.0,
     collude_actors = collect(1:min(10, na)),
     p_extremist = 0.25,
     extremise = 0.5,
     profile_gamers = [a in 11:min(20, na) ? 1 : 0 for a in 1:na],
     supply_cartel = collect(21:min(26, na)),
     supply_share = 0.3,
     withhold = 0.4,
     whitewash = [a in 27:min(36, na) ? 0.3 : 0.0 for a in 1:na],
     launder = [a in 37:min(46, na) ? 0.3 : 0.0 for a in 1:na],
     splitters = collect(47:min(56, na)),
     split_frac = 0.4,
     offshore = [a in 57:min(66, na) ? 0.3 : 0.0 for a in 1:na],
     art_hype_agents = collect(67:min(76, na)),
     pop_disasters = stress_disasters())
end

function uw17_s7_reading(seed::Integer, arm::Symbol; steps::Integer = 120)
    h = POP_HORIZONS[steps]
    world_arm = arm === :on ? :bf : :status_quo
    t_s = @elapsed begin
        w = world(seed; arm = world_arm, stress = :stressed, steps = steps, decisions = h.decisions, pop = true,
                  nonmembers = 2, observe_nm = (world_arm == :bf), nonmember_pricing = (world_arm == :bf))
        econ = uw17_s7_with(w.econ, uw17_s7_attack_overlay(length(w.econ.agents)))
        tr = run_coupled(econ, w.gov; seed = seed, epoch = h.epoch, coupled = true, m5_decisions = h.decisions,
                         continuous = true, unified = w.unified)
    end
    e = tr.econ_trace
    lv = e.pop.levels
    z = lv[end]
    av_cnt = hasproperty(e, :averted) ? e.averted.count : 0
    (secs = t_s,
     acts = length(e.exec_agent),
     laundered = e.laundered,
     laundered_traced = e.laundered_traced,
     offshore = e.offshore,
     offshore_member = e.offshore_member,
     offshore_refused = e.offshore_refused,
     offshore_harm = e.offshore_harm,
     disaster_deaths = e.pop.disaster_deaths,
     averted_count = av_cnt,
     births = length(e.pop.parents),
     deaths = count(>(0), e.actor_person.died),
     floor_u = z.floor_u,
     median_u = z.median_u,
     floor_h = z.floor_h,
     median_h = z.median_h,
     sd_u0 = lv[1].sd_u,
     gov_acc = tr.gov_acc)
end

function uw17_s7_main(args)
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
        r = uw17_s7_reading(s, a)
        push!(rows, r)
        println("done (:", a, ", ", s, ") in ", round(r.secs; digits = 1), " s")
        flush(stdout)
    end
    mkpath(out)
    fname = shard === nothing ? "uw17_step7_attack_suite.csv" : "uw17_step7_attack_suite.$(shard).csv"
    open(joinpath(out, fname), "w") do io
        println(io, "arm,seed,", join(keys(rows[1]), ","))
        for (j, r) in zip(jobs, rows)
            println(io, j[1], ",", j[2], ",", join((v isa AbstractFloat ? @sprintf("%.17g", v) : v for v in values(r)), ","))
        end
    end
end

if abspath(PROGRAM_FILE) == @__FILE__()
    uw17_s7_main(ARGS)
end
