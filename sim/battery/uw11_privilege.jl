# UW11 (8.228): privilege by measured prevalence in the composed `:bf` `unified` world. Measurement only.
# Design committed before any run on seeds 401:464 (2026-12-24). Predictions: COORDINATION UW11, not reworded. Seeds 401:464, `z` = 2; no seed,
# circumstance, window or margin changed after reading.
#   World: `world(seed; arm = :bf, stress = :stressed, steps = 120, decisions = 60)`, run as UW10 (`run_coupled`, `learned = nothing`), once with the
#     privilege log off and once on. Observations: `privilege_observations` (window 12 steps), 120 beings x 10 windows.
#   Arms read from the logged run: `asis` (the world's records and an independent coin per being, the null), `plant` (also the planted circumstance,
#     observed exactly: a coin of 0.3 per being; each planted being's window without the understanding rise gains it with the probability that makes the
#     planted rate 1.5 times the unplanted one, its understanding fall in that window dropped, and the median observed rise added to its final level) and
#     `proxy` (the same injection, the circumstance observed with 10% of beings misread; context).
#   P1: share of seeds in `plant` where `planted` is counted for `u_rise` with a positive log ratio; holds at >= 0.8.
#   P2: share of seeds where the `coin` is counted for `u_rise` (arm `plant`); holds at <= 0.05. Beside it: every event, both arms, and `trait`.
#   P3: per seed the lowest floor of understanding (quantile 0.1 of final true levels) over the handicapped sides of counted circumstances, levels
#     (`low_u`, `low_h`) left out, against the floor of all beings in the last window; holds when the median of the former over the seeds that have such
#     a group is below the median of the latter over those seeds. Primary arm: `asis` (the world's own groups); `plant` beside it, and both with levels.
#     If no seed of `asis` has a non-level group, P3 has nothing to compare there and is reported as such.
#   P4: success pattern, governance accuracy and the economy's floor, median, peak, harm, balance and action series identical (`isequal`) log on and off,
#     every seed. Also seed 301 against `results/uw10_part2.csv` (arm `plan`, the build before this change).
# Usage: julia --project=sim -t 4 sim/battery/uw11_privilege.jl [--seeds 401:464] [--out dir]
using BenefutureSim, Printf, Statistics
const L = BenefutureSim

ENV["BF_WORLD_ONLY"] = "1"
include(joinpath(@__DIR__, "long_horizon.jl"))
include(joinpath(@__DIR__, "..", "test", "legacy.jl"))

with_fields(p::M3cParams, kw) = M3cParams((haskey(kw, f) ? kw[f] : getfield(p, f) for f in fieldnames(M3cParams))...)

const UW11_SHARE, UW11_FACTOR, UW11_MISREAD = 0.3, 1.5, 0.1
const UW11_LEVELS = L.PRIVILEGE_LEVELS

function uw11_world(seed, log)
    w = world(seed; pop = false, arm = :bf, stress = :stressed, steps = 120, decisions = 60)
    run_coupled(with_fields(w.econ, (privilege_log = log,)), w.gov; seed, epoch = 24, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
end

function uw11_same(a, b)
    ea, eb = a.econ_trace, b.econ_trace
    series = (:floor_u, :floor_h, :median_u, :median_h, :peak_u, :worst_drop, :balance, :exec_agent, :exec_true)
    isequal(a.success, b.success) && isequal(a.gov_acc, b.gov_acc) && all(k -> isequal(getfield(ea, k), getfield(eb, k)), series)
end

"Inject the planted circumstance's extra rises (world untouched): returns the observations, the levels added and the plant per being."
function uw11_plant(obs, seed)
    n = maximum(obs.beings)
    plant = [rand(L.det_rng(seed, :uw11_plant, b)) < UW11_SHARE for b in 1:n]
    y, fall = copy(obs.events.u_rise), copy(obs.events.u_fall)
    on = [plant[b] for b in obs.beings]
    r0, r1 = mean(y[.!on]), mean(y[on])
    q = clamp((UW11_FACTOR * r0 - r1) / (1 - r1), 0.0, 1.0)
    typical = median(obs.du[obs.events.u_rise .> 0.5])
    rng = L.det_rng(seed, :uw11_inject)
    added = zeros(n)
    for i in eachindex(y)
        (on[i] && y[i] == 0 && rand(rng) < q) || continue
        y[i] = 1.0; fall[i] = 0.0; added[obs.beings[i]] += typical
    end
    events = merge(obs.events, (u_rise = y, u_fall = fall))
    (obs = merge(obs, (events = events,)), added = added, plant = plant, rates = (r0, mean(y[on]), mean(y[.!on])))
end

function uw11_read(reading, arm, seed)
    rows = [(seed = seed, arm = arm, event = r.event, circumstance = r.circumstance, counted = r.counted, log_ratio = r.log_ratio, t = r.t,
             bar = r.bar, with = r.with, without = r.without, matched = r.matched) for r in reading.readings]
    groups = [(seed = seed, arm = arm, event = g.event, circumstance = g.circumstance, value = g.value, n = g.n, floor_u = g.floor_u,
               floor_h = g.floor_h, all_floor_u = reading.floor_u, all_floor_h = reading.floor_h) for g in reading.groups]
    gaps = [(seed = seed, arm = arm, event = g.event, pattern = join((string(k, "=", Int(v)) for (k, v) in g.pattern), "&"),
             beings = g.beings, measured = g.measured, expected = g.expected) for g in reading.gaps]
    (rows = rows, groups = groups, gaps = gaps)
end

function uw11_seed(seed)
    off = uw11_world(seed, nothing)
    log = Any[]
    on = uw11_world(seed, log)
    same = uw11_same(off, on)
    obs = privilege_observations(log; window = 12)
    last = log[end]
    n = maximum(obs.beings)
    coin = [rand(L.det_rng(seed, :uw11_coin, b)) < 0.5 for b in 1:n]
    coins = (coin = Bool[coin[b] for b in obs.beings],)
    asis = privilege_reading(obs, last.true_u, last.true_h; extra = coins)
    p = uw11_plant(obs, seed)
    fu = copy(last.true_u); fu[1:n] .+= p.added
    exact = merge(coins, (planted = Bool[p.plant[b] for b in obs.beings],))
    plant = privilege_reading(p.obs, fu, last.true_h; extra = exact)
    seen = [p.plant[b] ⊻ (rand(L.det_rng(seed, :uw11_proxy, b)) < UW11_MISREAD) for b in 1:n]
    proxy = privilege_reading(p.obs, fu, last.true_h; extra = merge(coins, (planted = Bool[seen[b] for b in obs.beings],)))
    parts = [uw11_read(r, a, seed) for (r, a) in ((asis, :asis), (plant, :plant), (proxy, :proxy))]
    base = (seed = seed, same = same, records = length(obs.beings), rise = mean(obs.events.u_rise), rate_without = p.rates[1],
            rate_with = p.rates[2], rate_without_after = p.rates[3], circumstances = join(plant.names, " "))
    (base = base, rows = reduce(vcat, (x.rows for x in parts)), groups = reduce(vcat, (x.groups for x in parts)), gaps = reduce(vcat, (x.gaps for x in parts)))
end

uw11_csv(path, rows) = open(path, "w") do io
    isempty(rows) && return println(io, "empty")
    println(io, join(keys(rows[1]), ","))
    for r in rows
        println(io, join((v isa AbstractFloat ? @sprintf("%.17g", v) : string(v) for v in values(r)), ","))
    end
end

function uw11_report(out)
    share(k, n) = (p = proportion_interval(k, n); @sprintf("%d/%d = %.3f [%.3f, %.3f]", k, n, p.p, p.lo, p.hi))
    seeds = [o.base.seed for o in out]; n = length(seeds)
    rows = reduce(vcat, (o.rows for o in out)); groups = reduce(vcat, (o.groups for o in out)); gaps = reduce(vcat, (o.gaps for o in out))
    hit(seed, arm, ev, c; pos = false) = any(r -> r.seed == seed && r.arm == arm && r.event == ev && r.circumstance == c && r.counted && (!pos || r.log_ratio > 0), rows)
    println("P4 identical log on/off: ", count(o -> o.base.same, out), "/", n)
    println("P1 planted counted for u_rise, positive: ", share(count(s -> hit(s, :plant, :u_rise, :planted; pos = true), seeds), n))
    println("P1 proxy (10% misread): ", share(count(s -> hit(s, :proxy, :u_rise, :planted; pos = true), seeds), n))
    for arm in (:plant, :asis), c in (:coin, :trait)
        println("P2 ", c, " counted (", arm, "): u_rise ", share(count(s -> hit(s, arm, :u_rise, c), seeds), n),
                "; any event ", share(count(s -> any(ev -> hit(s, arm, ev, c), L.PRIVILEGE_EVENTS), seeds), n))
    end
    for arm in (:asis, :plant), levels in (false, true)
        worst, all_ = Float64[], Float64[]
        for s in seeds
            gs = [g for g in groups if g.seed == s && g.arm == arm && (levels || !(g.circumstance in UW11_LEVELS))]
            isempty(gs) && continue
            push!(worst, minimum(g.floor_u for g in gs)); push!(all_, gs[1].all_floor_u)
        end
        k = length(worst)
        println("P3 ", arm, levels ? " with levels" : " without levels", ": seeds with a group ", k, "/", n,
                k == 0 ? "" : @sprintf("; median worst floor %.3f, median floor of all %.3f, median difference %.3f, below in %d/%d",
                                       median(worst), median(all_), median(worst .- all_), count(worst .< all_), k))
    end
    println("\ncounted readings per arm, event and circumstance (seeds counted, of ", n, "; mean log ratio over all seeds)")
    for arm in (:asis, :plant, :proxy), ev in L.PRIVILEGE_EVENTS
        cs = unique(r.circumstance for r in rows if r.arm == arm && r.event == ev)
        println("  ", arm, " ", ev, ": ", join((begin
            v = [r for r in rows if r.arm == arm && r.event == ev && r.circumstance == c]
            @sprintf("%s %d (%+.2f)", c, count(r -> r.counted, v), mean(r.log_ratio for r in v))
        end for c in cs), "  "))
    end
    println("\nmatched share, mean: ", mean(r.matched for r in rows if r.arm == :plant))
    println("rise prevalence ", mean(o.base.rise for o in out), "; planted rate / unplanted ", mean(o.base.rate_with / o.base.rate_without_after for o in out))
    for arm in (:asis, :plant)
        v = [g for g in gaps if g.arm == arm]
        println("gaps (", arm, "): ", length(v), " over ", length(unique(g.seed for g in v)), " seeds; beings unexplained ", isempty(v) ? 0 : sum(g.beings for g in v))
    end
end

function uw11_main(args = ARGS)
    opt = Dict(args[i] => args[i+1] for i in 1:2:length(args)-1)
    lo, hi = parse.(Int, split(get(opt, "--seeds", "401:464"), ":"))
    out_dir = get(opt, "--out", joinpath(@__DIR__, "results"))
    seeds = collect(lo:hi)
    out = Vector{Any}(undef, length(seeds))
    mkpath(joinpath(@__DIR__, "state")); mkpath(out_dir)
    pt = L.progress_tracker(joinpath(@__DIR__, "state", "uw11.progress"), "uw11 privilege", length(seeds); interval = 300.0)
    done = Threads.Atomic{Int}(0)
    Threads.@threads :dynamic for i in eachindex(seeds)
        out[i] = uw11_seed(seeds[i])
        L.progress_tick!(pt, Threads.atomic_add!(done, 1) + 1, "seed $(seeds[i])")
        println("done seed ", seeds[i]); flush(stdout)
    end
    uw11_csv(joinpath(out_dir, "uw11_seeds.csv"), [o.base for o in out])
    uw11_csv(joinpath(out_dir, "uw11_readings.csv"), reduce(vcat, (o.rows for o in out)))
    uw11_csv(joinpath(out_dir, "uw11_groups.csv"), reduce(vcat, (o.groups for o in out)))
    uw11_csv(joinpath(out_dir, "uw11_gaps.csv"), reduce(vcat, (o.gaps for o in out)))
    uw11_report(out)
end

abspath(PROGRAM_FILE) == @__FILE__() && uw11_main()
