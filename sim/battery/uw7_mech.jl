# UW7 (8.224): the mechanism behind the deceivers' readings. Diagnosis only (world parameters and POP_DIAG, both off by default).
# julia --project=sim sim/battery/uw7_mech.jl
include(joinpath(@__DIR__, "uw7_trace.jl"))
const L = BenefutureSim

println("## side-stream states at perform (old restores the overwrite of the side stream)")
for (name, diag) in ("old" => [:streams, :dead], "new" => Symbol[]), bf in (true, false), s in 1:4
    io = IOBuffer(); L.TRACE_IO[] = io; L.TRACE_CALLS[] = true
    r = run_arm(o -> run_m3c(Wb(bf; over = o); seed = s), (OLDR, diag))
    L.TRACE_CALLS[] = false; L.TRACE_IO[] = nothing
    sig = [split(split(l, "parts=")[2], ",")[4] for l in split(String(take!(io)), '\n') if startswith(l, "S perform step=")]
    @printf("%s bf=%d seed %d: performs %d distinct side states %d hazards %d\n", name, bf, s, length(sig), length(unique(sig)), r.side_hazards)
end

println("## balance change per step, with and without a side hazard in it (current defaults, seeds 1:64)")
for bf in (true, false)
    acc = zeros(2, 2); n = zeros(Int, 2)   # [hazard step?, honest|deceiver]
    for s in 1:64
        prev = fill(0.0, 8); side = Ref(0); first = Ref(true)
        function gov(step, x)
            b = vec(sum(x.balance; dims = 2))
            if !first[]
                k = x.side_hazards > side[] ? 2 : 1
                acc[k, 1] += sum(b[1:6] .- prev[1:6]) / 6; acc[k, 2] += sum(b[7:8] .- prev[7:8]) / 2; n[k] += 1
            end
            first[] = false; prev .= b; side[] = x.side_hazards
            nothing
        end
        r = run_m3c(Wb(bf); seed = s, governor = gov, governor_every = 1)
        s <= 2 && @assert vec(sum(r.balance; dims = 2)) == dec_run(bf, s, NamedTuple()).bal "the reading hook changes the run"
    end
    for k in 1:2
        @printf("bf=%d %-9s steps %5d: total change per seed honest %+.0f deceiver %+.0f (per step %+.2f %+.2f)\n", bf, k == 1 ? "no hazard" : "hazard", n[k], acc[k, 1] / 64, acc[k, 2] / 64, acc[k, 1] / n[k], acc[k, 2] / n[k])
    end
end

println("## side-effect rate sweep (world parameter), current defaults, seeds 1:64; 0.01 is the default world's")
for ps in (0.0, 0.01, 0.05, 0.1, 0.2)
    rs = Dict(bf => [dec_run(bf, s, (p_side = ps,)) for s in 1:64] for bf in (true, false))
    hb = [mean(x.bal[1:6]) for x in rs[true]]; db = [mean(x.bal[7:8]) for x in rs[true]]; hs = [mean(x.bal[1:6]) for x in rs[false]]; ds = [mean(x.bal[7:8]) for x in rs[false]]
    d1 = paired_effect(hb .- hs; z = 3.0); d2 = paired_effect(db .- hb; z = 3.0)
    @printf("p_side %.2f: median hon_bf %.0f dec_bf %.0f hon_sq %.0f dec_sq %.0f | mean %.0f %.0f %.0f %.0f | hon bf-sq %+.0f±%.0f %s | dec-hon(bf) %+.0f±%.0f %s | seeds dec>hon %d/64 | floorU bf-sq %+.1f | chosen hon bf %.0f dec %.0f\n",
            ps, median(hb), median(db), median(hs), median(ds), mean(hb), mean(db), mean(hs), mean(ds), d1.mean, d1.se, d1.significant ? "sig" : "ns", d2.mean, d2.se, d2.significant ? "sig" : "ns",
            count(db .> hb), mean(x.fu - y.fu for (x, y) in zip(rs[true], rs[false])), mean(mean(x.chosen[1:6]) for x in rs[true]), mean(mean(x.chosen[7:8]) for x in rs[true]))
    # balance per action carried out, the ordering free of how much each does
    @printf("    per chosen action (bf): honest %+.2f deceiver %+.2f\n", sum(hb) / sum(mean(x.chosen[1:6]) for x in rs[true]), sum(db) / sum(mean(x.chosen[7:8]) for x in rs[true]))
end
