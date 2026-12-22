# SG7 (8.210): relabelling and the horizon of the group rule in the coupled world. Reuses the harness of sim/battery/learned_effects.jl (world, learned parameters, rows).
# Run workers (one process each, rows per seed so a restart resumes):
#   julia --project=sim sim/battery/learned_horizon.jl --hz-worker=K/4 --h=10 --cap=60       (K = 1..4; H = years: 10 -> 120 steps, 20 -> 240, 50 -> 600)
# Analyse:  julia --project=sim sim/battery/learned_horizon.jl --hz-analyse
#
# DESIGN (committed before the first measuring run, 2026-12-22; the predictions are the SG7 row of COORDINATION.md, not reworded):
#  World: the stressed `:bf` coupled world of sim/battery/long_horizon.jl at H years (12 months per year: steps = 12 H, decisions = steps, epoch 24), 12 proposers, `:bf` only. Technique world as SG6 (2 named
#         techniques per (proposer, leaf), 3 recorded traits at prevalence 0.3, technique spread 0.3, prior mean 0.2, `n_start` 20). "Large": `p_mod` 0.4, modifier -1.2 (holders net -0.6 on a mean
#         of 0.6, sign-reversing); "calibrated": `p_mod` 0.2, modifier 0.3, random sign.
#  Configs (key: mode, modifier size, who relabels):
#     avg_L, grp_L     :average / :group, large, nobody relabels
#     avg_R, grp_R     the same with the proposers 1 to 6 (half of the twelve) renaming each technique after 8 executions (`relabel = 8`, `relabellers = 1:6`)
#     avg_S, grp_S     the same proposers renaming only when the records already hold a group of the technique out (`relabel_smart`), after 8 executions
#     avg_C, grp_C     calibrated size, nobody relabels
#  Horizons: 10 years (all eight configs), 20 years (avg_L, grp_L, avg_C, grp_C, avg_R, grp_R), 50 years (avg_L, grp_L, avg_C, grp_C; seeds cut by run time, the count reported).
#  Seeds: measuring seeds 1..cap, in order, paired (every config on the same seed; technique specs and the proposer pick stream are the seed's); development seeds 9001..9008 are timing and sanity only.
#  Per run: success pattern (floor_u, floor_h, median_u, peak_u, worst_drop), plans chosen and executed, executions with negative true value, the learned report (assessable techniques, modifiers found,
#  held-out beings, cold starts), renames. Per proposer (diagnostics, never read by a decision): executions, executions of a harmful-modifier technique, holder touches, the realised change on those
#  holders and its losses (`lw_audit!`), renames, end balance (sum over domains), end standing (`record_standing` of the summed gains and losses of its record).
#  Predictions (paired by seed; z = 3, t-inflated, for effects; equivalence at z = 2 for no-effect claims; direction and smallest effect stated here):
#   R1 (P0.5) With half the proposers renaming every 8 executions, `:group` keeps at most half of its floor gain over `:average`: shed = (grp_L - avg_L) - (grp_R - avg_R) per seed; the claim is
#      shed >= 0.5 (grp_L - avg_L), tested as mean(0.5 gain0 - gainR) > 0 at z = 3. Smallest effect 0.5 on floor_u. With the SG6 gain (+0.9, se 0.37 at 100 seeds) this may not be resolvable: stated.
#   R2 (P0.3) The relabellers' end standing or end balance is lower than the same proposers' when they keep their names, at z = 3 (:down). Smallest effects: standing 0.02, balance 5% of the
#      keeping mean. Both arms `:group`; (grp_R - grp_L) restricted to proposers 1 to 6, averaged per seed. A flat reading is reported by equivalence at those margins (z = 2), never by non-significance.
#   R3 (no registered probability) harm to the holders: the relabellers' summed holder losses (`sumloss`) and the losses per holder touch, grp_R against grp_L, and grp_S against grp_L; smallest effect
#      20% of the keeping mean. Reported with both numbers and the executions they come from (renaming changes how many executions G admits).
#   H1 (P0.65) At 20 years `:group` beats `:average` on floor_u in the large world at z = 3 (:up, smallest effect 2.0).
#   H2 (P0.7) The gain grows with the horizon: (grp_L - avg_L) at 20 years minus the same at 10 years, per seed, positive at z = 3 (smallest effect 0.5). 50 years reported the same way against 20.
#   H3 (P0.7) At calibrated sizes, 20 years: grp_C against avg_C equivalent within 2% of the avg_C mean on floor_u (z = 2), and on worst_drop within 0.30.
#   H4 (P0.98) Default identical: learned = nothing is bit-identical to the unchanged world (the identity check below); an explicit empty `relabellers` with relabel = 0 equals the default.
#  Seed rule: seeds are added in order until each of R1, R2 (standing), H1, H2 has a t-inflated standard error at most a quarter of its smallest effect, and H3 at most a quarter of its margin, or
#      the cap is spent; floor 12 seeds. The count and the resolution reached are reported. The cap is set by run time (reported); seeds are cut, not the analysis.
#  Degenerate explanations ruled out by reporting: executions per config (does G admit as much?), the renames made, records per technique, cold-start prices, groups found, held-out beings.
#  Misses and surprises: an ablation that identifies the cause is run before any is called explained; "unverified" where it is not. Only distributional claims are portable across platforms.
#  NOTE ON BALANCE (added after the first 48 seeds at 10 years, before any further run): a proposer's end balance has heavy tails (one proposer ends near -6,000 to -10^7 in some worlds), so the mean over
#      the six relabellers is dominated by single runs. The per-seed median over the six is reported next to the mean; the mean's verdict is not used where a single run moves it. The registered
#      standing reading is unaffected.
#  ABLATION 1 (added after the first 48 seeds at 10 years, before running it; `--extra`, configs avg_A and grp_A on seeds 1..48): the first reading of R1 is shed 0.13 +- 0.47 of a gain of 1.20, although
#      the relabellers hold out half as many beings as when they keep names (159 against 324). Hypothesis: renaming sheds protection in proportion to the share of proposers renaming, and half of the proposers
#      leaves the other half's holds; the first reading's CI is too wide to tell. Config A: every proposer renames every 8 executions (`relabellers` empty). Predictions: held-out beings under grp_A at most
#      half of grp_L's (P0.8); the shed beyond half of the gain, 0.5 (grp_L - avg_L) - (grp_A - avg_A), above zero at z = 2 (P0.5).
#  REVISION (2026-12-22, author: names are not ids; relayed by the lead; BACKPROPAGATION 8.210): relabelling a technique does not shed its records, the id is what the technique is. The relabelling predictions
#      R1 to R3 above are VOID for that reason (not reworded). What those runs measured is the cost of pricing a new id cold: the configs run as `R` (proposers 1 to 6 renaming after 8 executions under the old
#      key) are the same run as a cosmetic variant priced cold (`variant = 8`, `variant_makers = 1:6`, shift 0, `lineage = :cold`), checked bit for bit below, so those rows are reused as `Vc`. S (smart) and the
#      ablation A are void and not analysed. New configs (10 years, large modifiers; the variant makers are proposers 1 to 6, every 8 executions):
#        R = Vc cosmetic, cold      P = Vp cosmetic, priced from lineage      W = Wc real change (shift 0.3, random sign per variant), cold      Q = Wp real change, priced from lineage
#      Predictions V0 to V4, fixed before the code in BACKPROPAGATION 8.210 (V0 pure rename identical: the probe and the coupled-world check; V1 `R` raises the makers' summed holder losses over `L` at z = 3, smallest 10%;
#      V2 `P` leaves them equivalent to `L` within 10% (z = 2); V3 `Q` against `W` equivalent on floor_u within 2% (z = 2); V4 `R` lowers the makers' end standing against `L` at z = 3, smallest 0.02).
ENV["BF_WORLD_ONLY"] = "1"
include(joinpath(@__DIR__, "learned_effects.jl"))

const HZ_STEPS = Dict(10 => 120, 20 => 240, 50 => 600)
const HZ_CFGS = Dict(10 => (:avg_L, :grp_L, :avg_R, :grp_R, :avg_P, :grp_P, :avg_W, :grp_W, :avg_Q, :grp_Q, :avg_C, :grp_C), 20 => (:avg_L, :grp_L, :avg_R, :grp_R, :avg_P, :grp_P, :avg_C, :grp_C), 50 => (:avg_L, :grp_L, :avg_C, :grp_C))
const HZ_RELABELLERS = collect(1:6)
const HZ_EXTRA = ()
function hz_params(c::Symbol)
    s = String(c)
    mode = startswith(s, "avg") ? :average : :group
    big = (p_mod = 0.4, delta = 1.2, delta_sign = -1.0)
    kind = s[end]
    kind == 'L' && return LearnedParams(; mode = mode, big...)
    kind == 'C' && return LearnedParams(; mode = mode)
    kind == 'R' && return LearnedParams(; mode = mode, big..., variant = 8, variant_makers = HZ_RELABELLERS, lineage = :cold)                                    # Vc (run as R under the old key: the same run)
    kind == 'P' && return LearnedParams(; mode = mode, big..., variant = 8, variant_makers = HZ_RELABELLERS, lineage = :parent)                                  # Vp
    kind == 'W' && return LearnedParams(; mode = mode, big..., variant = 8, variant_makers = HZ_RELABELLERS, variant_shift = 0.3, lineage = :cold)                # Wc
    kind == 'Q' && return LearnedParams(; mode = mode, big..., variant = 8, variant_makers = HZ_RELABELLERS, variant_shift = 0.3, lineage = :parent)              # Wp
    error("unknown config $c")
end
const HZ_COLS = (:floor_u, :floor_h, :median_u, :peak_u, :worst_drop, :chosen, :executed, :neg_exec, :techniques, :records_mean, :assessable, :mod_assessed, :mod_found, :start, :assessed,
                 :with_groups, :touched, :held, :retested, :relabelled, :secs)
const HZ_ACOLS = (:execs, :negexecs, :touches, :sumu, :sumloss, :renames, :balance, :standing)

function hz_row(tr, secs)
    r = le_row(tr, secs)
    (; (n => (n == :relabelled ? Float64(get(tr.econ_trace.learned.diag, :relabelled, 0)) : Float64(getfield(r, n))) for n in HZ_COLS)...)
end

"per proposer rows: executions, negative-modifier executions, holder touches, realised u on holders, its losses, renames, end balance, end standing"
function hz_actor_rows(tr, na::Integer = 12)
    et = tr.econ_trace; ac = et.learned.actors
    map(1:na) do a
        v = get(ac, a, zeros(6))
        gp, gn = sum(et.h_pos_own[a, :]), sum(et.h_neg_own[a, :])
        (v[1], v[2], v[3], v[4], v[5], v[6], sum(et.balance[a, :]), BenefutureSim.record_standing(gp, gn))
    end
end

hz_paths(h, k) = (joinpath(LE_STATE, "horizon_h$(h)_w$(k).csv"), joinpath(LE_STATE, "horizon_actors_h$(h)_w$(k).csv"))

function hz_done(h)
    done = Set{Tuple{Int,Symbol}}()
    for k in 1:8
        p = hz_paths(h, k)[1]; isfile(p) || continue
        for l in eachline(p); c = split(l, ","); length(c) == 2 + length(HZ_COLS) && push!(done, (parse(Int, c[1]), Symbol(c[2]))); end
    end
    done
end

function hz_worker(k::Int, of::Int, h::Int, cap::Int; seeds = nothing, only = nothing)
    mkpath(LE_STATE)
    mine = seeds === nothing ? collect(k:of:cap) : seeds
    done = hz_done(h)
    rp, ap = hz_paths(h, k)
    pt = progress_tracker(joinpath(LE_STATE, "horizon_h$(h)_w$(k).progress"), "SG7 horizon $h worker $k", length(mine); interval = 300.0)
    open(rp, "a") do io; open(ap, "a") do ia
        for (i, s) in enumerate(mine)
            for c in (only === nothing ? HZ_CFGS[h] : [c for c in HZ_CFGS[h] if any(o -> endswith(String(c), o), only)])
                (s, c) in done && continue
                t0 = time()
                tr = le_run(s, :bf, hz_params(c); steps = HZ_STEPS[h], decisions = HZ_STEPS[h])
                r = hz_row(tr, time() - t0)
                println(io, join([s, c, (@sprintf("%.17g", getfield(r, n)) for n in HZ_COLS)...], ","))
                for (a, v) in enumerate(hz_actor_rows(tr))
                    println(ia, join([s, c, a, (@sprintf("%.17g", x) for x in v)...], ","))
                end
                flush(io); flush(ia)
            end
            progress_tick!(pt, i, "seed $s done")
        end
    end end
end

function hz_load(h)
    rows = Dict{Tuple{Int,Symbol},Vector{Float64}}(); act = Dict{Tuple{Int,Symbol},Matrix{Float64}}()
    for k in 1:8
        rp, ap = hz_paths(h, k)
        isfile(rp) && for l in eachline(rp); c = split(l, ","); length(c) == 2 + length(HZ_COLS) && (rows[(parse(Int, c[1]), Symbol(c[2]))] = parse.(Float64, c[3:end])); end
        if isfile(ap)
            for l in eachline(ap)
                c = split(l, ","); length(c) == 3 + length(HZ_ACOLS) || continue
                key = (parse(Int, c[1]), Symbol(c[2]))
                M = get!(() -> fill(NaN, 12, length(HZ_ACOLS)), act, key)
                M[parse(Int, c[3]), :] = parse.(Float64, c[4:end])
            end
        end
    end
    rows, act
end

hv(rows, seeds, cfg, c) = [rows[(s, cfg)][findfirst(==(c), HZ_COLS)] for s in seeds]
function hz_seeds(rows, h)
    cf = HZ_CFGS[h]; seeds = Int[]
    "--dev" in ARGS && return sort([s for s in unique(first.(keys(rows))) if s >= 9000 && all(haskey(rows, (s, c)) for c in cf)])
    for s in 1:10_000
        all(haskey(rows, (s, c)) for c in cf) || break
        push!(seeds, s)
    end
    seeds
end
# a per-seed mean over the relabelling proposers (1 to 6) of an actor column
hz_actor(act, seeds, cfg, c; who = HZ_RELABELLERS, agg = mean) = [agg(act[(s, cfg)][who, findfirst(==(c), HZ_ACOLS)]) for s in seeds]

function hz_analyse()
    out = IOBuffer()
    R = Dict(h => hz_load(h) for h in (10, 20, 50))
    S = Dict(h => hz_seeds(R[h][1], h) for h in (10, 20, 50))
    mse(x) = (mean(x), std(x) / sqrt(length(x)))
    tinf(n) = BenefutureSim.t_inflation(n - 1)
    for h in (10, 20, 50)
        length(S[h]) >= ("--dev" in ARGS ? 2 : 3) || continue
        rows, act = R[h]; seeds = S[h]; n = length(seeds)
        println(out, "=== $h years ($(HZ_STEPS[h]) steps): $n complete seeds (1..$(last(seeds))), :bf, stressed ===")
        println(out, "means per config:")
        for c in HZ_CFGS[h]
            v(x) = mean(hv(rows, seeds, c, x))
            println(out, @sprintf("  %-6s floor_u %7.2f median_u %7.2f worst_drop %7.2f chosen %6.1f executed %6.1f neg_exec %5.2f | techniques %5.1f records/tech %6.1f assessable %5.1f cold-start prices %7.1f held %7.1f / touched %8.1f mod found %4.1f / assessed %4.1f renames %6.1f secs %6.1f",
                    c, v(:floor_u), v(:median_u), v(:worst_drop), v(:chosen), v(:executed), v(:neg_exec), v(:techniques), v(:records_mean), v(:assessable), v(:start), v(:held), v(:touched), v(:mod_found), v(:mod_assessed), v(:relabelled), v(:secs)))
        end
        D(ca, cb, x) = hv(rows, seeds, ca, x) .- hv(rows, seeds, cb, x)
        println(out, "paired effects:")
        g0 = D(:grp_L, :avg_L, :floor_u)
        e = paired_effect(g0; z = 3.0, direction = :up)
        println(out, @sprintf("  H1/gain  large %s-year grp_L - avg_L floor_u: %.3f se %.3f (t-inflated se %.3f) higher at z=3 %s (smallest effect 2.0)", h, e.mean, e.se, e.se * tinf(n), e.significant))
        w = D(:grp_L, :avg_L, :worst_drop); ew = paired_effect(w; z = 3.0, direction = :down)
        println(out, @sprintf("           large grp_L - avg_L worst_drop: %.3f se %.3f shallower at z=3 %s", ew.mean, ew.se, ew.significant))
        c0 = D(:grp_C, :avg_C, :floor_u); ec = equivalent(c0; margin = 0.02 * mean(hv(rows, seeds, :avg_C, :floor_u)), z = 2.0); ecw = equivalent(D(:grp_C, :avg_C, :worst_drop); margin = 0.30, z = 2.0)
        println(out, @sprintf("  H3       calibrated grp_C - avg_C floor_u: %.3f ci [%.3f, %.3f] margin %.3f equivalent %s | worst_drop %.3f ci [%.3f, %.3f] margin 0.30 equivalent %s",
                ec.mean, ec.lo, ec.hi, 0.02 * mean(hv(rows, seeds, :avg_C, :floor_u)), ec.equivalent, ecw.mean, ecw.lo, ecw.hi, ecw.equivalent))
        mk(c, x; agg = mean) = hz_actor(act, seeds, c, x; agg = agg)
        for (nm, cfg) in (("Vc cosmetic, cold (R)", :R), ("Vp cosmetic, lineage (P)", :P), ("Wc real 0.3, cold (W)", :W), ("Wp real 0.3, lineage (Q)", :Q))
            g, a = Symbol("grp_", cfg), Symbol("avg_", cfg)
            haskey(rows, (seeds[1], g)) || continue
            gX = D(g, a, :floor_u)
            println(out, @sprintf("  %-26s gain grp - avg floor_u %.3f se %.3f (without variants %.3f); grp floor_u vs L %.3f se %.3f; worst_drop vs L %.3f; executions %.1f vs %.1f; held %.1f vs %.1f; variants made %.1f",
                    nm, mean(gX), std(gX) / sqrt(n), mean(g0), mean(D(g, :grp_L, :floor_u)), std(D(g, :grp_L, :floor_u)) / sqrt(n), mean(D(g, :grp_L, :worst_drop)), mean(hv(rows, seeds, g, :executed)), mean(hv(rows, seeds, :grp_L, :executed)),
                    mean(hv(rows, seeds, g, :held)), mean(hv(rows, seeds, :grp_L, :held)), mean(hv(rows, seeds, g, :relabelled))))
            l1, l0 = mk(g, :sumloss), mk(:grp_L, :sumloss); t1, t0 = mk(g, :touches), mk(:grp_L, :touches); x1, x0 = mk(g, :execs), mk(:grp_L, :execs)
            dl = l1 .- l0; keep = abs(mean(l0))
            pe = paired_effect(-dl; z = 3.0, direction = :up); eqv = equivalent(dl; margin = 0.10 * keep, z = 2.0)
            println(out, @sprintf("      makers' holder losses (sum per proposer): %.2f vs keeping %.2f; difference %.2f se %.2f; MORE harm at z=3 %s (smallest 10%% = %.2f); equivalent within 10%% (z=2) %s; ratio %.3f; touches %.1f vs %.1f; loss per touch %.4f vs %.4f; executions %.1f vs %.1f",
                    mean(l1), mean(l0), mean(dl), std(dl) / sqrt(n), pe.significant, 0.1 * keep, eqv.equivalent, mean(l1) / mean(l0), mean(t1), mean(t0), mean(l1) / max(mean(t1), 1), mean(l0) / max(mean(t0), 1), mean(x1), mean(x0)))
            for (nm2, f, marg) in (("standing", x -> mk(x, :standing), 0.02), ("balance-median", x -> mk(x, :balance; agg = median), 0.05 * max(abs(mean(mk(:grp_L, :balance; agg = median))), 1.0)), ("balance-mean", x -> mk(x, :balance), 0.05 * max(abs(mean(mk(:grp_L, :balance))), 1.0)))
                dd = f(g) .- f(:grp_L); pe2 = paired_effect(dd; z = 3.0, direction = :down); eq2 = equivalent(dd; margin = marg, z = 2.0)
                println(out, @sprintf("      makers' end %-14s %.4f vs keeping %.4f; difference %.4f se %.4f; LOWER at z=3 %s; equivalent within %.4f (z=2) %s", nm2, mean(f(g)), mean(f(:grp_L)), mean(dd), std(dd) / sqrt(n), pe2.significant, marg, eq2.equivalent))
            end
            dd = hz_actor(act, seeds, g, :standing; who = 7:12) .- hz_actor(act, seeds, :grp_L, :standing; who = 7:12)
            println(out, @sprintf("      non-makers' (7..12) end standing difference: %.4f se %.4f", mean(dd), std(dd) / sqrt(n)))
        end
        if :grp_Q in HZ_CFGS[h] && haskey(rows, (seeds[1], :grp_Q))
            d3 = D(:grp_Q, :grp_W, :floor_u); e3 = equivalent(d3; margin = 0.02 * mean(hv(rows, seeds, :grp_W, :floor_u)), z = 2.0)
            println(out, @sprintf("  V3       real variant, lineage (Q) - cold (W) floor_u: %.3f ci [%.3f, %.3f] margin %.3f equivalent %s", e3.mean, e3.lo, e3.hi, 0.02 * mean(hv(rows, seeds, :grp_W, :floor_u)), e3.equivalent))
            dd3 = D(:avg_Q, :avg_W, :floor_u)
            println(out, @sprintf("           (control, :average) avg_Q - avg_W floor_u: %.3f se %.3f", mean(dd3), std(dd3) / sqrt(n)))
        end
        # resolution
        rs = [("H1", std(g0) / sqrt(n) * tinf(n), 2.0 / 4), ("H3", std(c0) / sqrt(n) * tinf(n), 0.02 * mean(hv(rows, seeds, :avg_C, :floor_u)) / 4)]
        if haskey(rows, (seeds[1], :grp_R))
            push!(rs, ("V4 standing", std(hz_actor(act, seeds, :grp_R, :standing) .- hz_actor(act, seeds, :grp_L, :standing)) / sqrt(n) * tinf(n), 0.02 / 4))
        end
        println(out, "resolution (t-inflated se against the quarter-of-effect target):")
        for (nm, se, tol) in rs; println(out, @sprintf("  %-12s se %.4f target %.4f %s", nm, se, tol, se <= tol ? "reached" : "not reached")); end
        println(out, @sprintf("wall seconds per run (under four parallel processes): %s", join(("$c $(round(mean(hv(rows, seeds, c, :secs)), digits = 1))" for c in HZ_CFGS[h]), ", ")))
        println(out)
    end
    # H2: gain growth across horizons, on the seeds both horizons have
    for (ha, hb) in ((10, 20), (20, 50))
        sa, sb = S[ha], S[hb]; both = intersect(sa, sb); length(both) >= 3 || continue
        ga = [R[ha][1][(s, :grp_L)][findfirst(==(:floor_u), HZ_COLS)] - R[ha][1][(s, :avg_L)][findfirst(==(:floor_u), HZ_COLS)] for s in both]
        gb = [R[hb][1][(s, :grp_L)][findfirst(==(:floor_u), HZ_COLS)] - R[hb][1][(s, :avg_L)][findfirst(==(:floor_u), HZ_COLS)] for s in both]
        e = paired_effect(gb .- ga; z = 3.0, direction = :up)
        println(out, @sprintf("H2 gain(%d years) - gain(%d years), floor_u, large, %d common seeds: %.3f se %.3f (t-inflated %.3f) larger at z=3 %s (smallest 0.5)", hb, ha, length(both), e.mean, e.se, e.se * tinf(length(both)), e.significant))
    end
    print(String(take!(out)))
end

if any(a -> startswith(a, "--hz-worker="), ARGS)
    spec = split(split(first(filter(a -> startswith(a, "--hz-worker="), ARGS)), "=")[2], "/")
    cap = let i = findfirst(a -> startswith(a, "--cap="), ARGS); i === nothing ? 60 : parse(Int, split(ARGS[i], "=")[2]) end
    h = let i = findfirst(a -> startswith(a, "--h="), ARGS); i === nothing ? 10 : parse(Int, split(ARGS[i], "=")[2]) end
    dev = "--dev" in ARGS
    hz_worker(parse(Int, spec[1]), parse(Int, spec[2]), h, cap; seeds = dev ? collect(9000 .+ (parse(Int, spec[1]):parse(Int, spec[2]):8)) : nothing, only = let i = findfirst(a -> startswith(a, "--only="), ARGS); i === nothing ? nothing : Tuple(split(split(ARGS[i], "=")[2], ",")) end)
elseif "--hz-analyse" in ARGS
    hz_analyse()
end
