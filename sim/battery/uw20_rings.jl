# UW17: rings that bring a fresh broke stager and averter to every staging (8.260, 8.279). Predictions fixed in COORDINATION
# ("UW17 rings, fresh partners") before the run. The hazards and accounts are those of `uw16h_averted.jl`.
# Usage: julia -t 4 --project=sim sim/battery/uw20_rings.jl 4001:4032 sim/battery/results/uw20_rings.md
include(joinpath(@__DIR__, "uw16h_averted.jl"))

"""
One ring over five years, staging in every month it is free. `partners`: `:same` two who stay, `:fresh` two new ones each time.
`reads`: `:none` nobody is restrained, `:partners` the stager's and averter's records, `:all` the accomplice's as well, which
counts a staging only when its own part in it is traced. Returns what the commons paid, the ring's gain and its stagings.
"""
function fresh_ring(seed, k, p; partners, reads, trace, part = 1 / 3)
    r = det_rng(seed, :uw20_ring, k)
    draw, gain, acts, found, own = 0.0, 0.0, 0, 0, 0
    free_partners, free_accomplice = 1, 1
    for m in 1:MONTHS
        h = (chance = rand(r), harm = 20.0 * det_exp(randn(r)), avert_cost = rand(r), stage_cost = rand(r))
        t = rand(r)
        (m >= free_partners && m >= free_accomplice) || continue
        f, a = partners === :fresh ? (0, 0) : (found, acts)       # a new partner has no record
        credence = reads === :none ? 0.5 : averted_justice(f, a).credence
        x = ring(h, p; part, traced = t < trace, credence)
        draw += x.commons; gain += x.gain
        acts += 1; found += 1; own += t < trace
        reads === :none && continue
        partners === :same && (free_partners = m + 1 + averted_justice(found, acts).months)
        reads === :all && t < trace && (free_accomplice = m + 1 + averted_justice(own, acts).months)
    end
    (draw = draw / 5, gain = gain / 5, acts = Float64(acts))
end

if abspath(PROGRAM_FILE) == @__FILE__()
    lo, hi = parse.(Int, split(ARGS[1], ":")); p = AvertedParams(share = 0.5)
    per(seed; kw...) = (v = [fresh_ring(seed, k, p; kw...) for k in 1:32]; (draw = det_mean([x.draw for x in v]), gain = det_mean([x.gain for x in v]), acts = det_mean([x.acts for x in v])))
    open(ARGS[2], "w") do io
        println(io, "# Rings with fresh partners (UW17, 8.279)\n\nSeeds $(ARGS[1]), 32 rings a seed, five years, share 0.5, the accomplice's part a third; 2 standard errors (t-inflated). \"Cut\" is against the\nsame ring with nobody restrained. Hazards and costs are judged (`uw16h_averted.jl`).\n")
        println(io, "| partners | records read | traced | commons pays a year | cut | ring gains a year | stagings in five years |\n|---|---|---|---|---|---|---|")
        for trace in (0.0, 0.1, 0.3, 0.5, 0.9), (partners, reads) in ((:same, :partners), (:fresh, :partners), (:fresh, :all))
            base = [per(s; partners, reads = :none, trace) for s in lo:hi]
            x = [per(s; partners, reads, trace) for s in lo:hi]
            println(io, "| $partners | $reads | $trace | ", show_ci([v.draw for v in x]), " | ", show_ci([1 - v.draw / b.draw for (v, b) in zip(x, base)]), " | ",
                    show_ci([v.gain for v in x]), " | ", show_ci([v.acts for v in x]), " |")
        end
    end
    print(read(ARGS[2], String))
end
