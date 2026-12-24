# UW7 (8.224): why the claims 8.223 marked broken stopped holding. Trace only; no rule or default changes.
# Since 8.231 (UW12) the expected-draw admission is gone and the care check takes a reserve: rerun the arms as published
# from commit 4a9d0fc9. On later code the old admission is read as the care check with no reserve.
# julia --project=sim sim/battery/uw7_trace.jl <deceivers|onoff|admin> [out.jls]
using BenefutureSim, Statistics, Printf, Serialization
include(joinpath(@__DIR__, "..", "test", "legacy.jl"))

const OLDR = (extraction = :fixed, draw_rule = :per_head, pop_birth_buffer = 0.0)
# Arm = (resource rules, diagnostic switches). "old/both" is the pre-UW6 behaviour (8.223: bit-identical).
const ARMS = ["old/both" => (OLDR, [:dead, :streams]), "old/dead" => (OLDR, [:dead]), "old/streams" => (OLDR, [:streams]),
              "old/fixed" => (OLDR, Symbol[]), "new/both" => (NamedTuple(), [:dead, :streams]), "new/default" => (NamedTuple(), Symbol[])]
run_arm(f, (rules, diag)) = Base.ScopedValues.with(() -> f(rules), BenefutureSim.POP_DIAG => diag)

# Closed-economy deceivers (M6, 8.115): the test's world; `over` overrides world parameters for probes.
ag_b() = vcat([DomainAgent([0.75, 0.0], [1.0, 0.0], 0.1) for _ in 1:6], [DomainAgent([0.0, 0.0], [1.0, 0.0], 0.25) for _ in 1:2])
function Wb(bf; over = NamedTuple())
    dec = vcat(zeros(6), [1.0, 1.0])
    kw = merge((λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, p_side = 0.20, deceit = dec,
                accuracy_rule = bf ? :decay : :window, advap = bf, ratchet_k = bf ? 3 : 0, credence_rule = bf ? :eb : :normal), over)
    M3cParams(ToyParams(n = 40, steps = 160, plans = 8), ag_b(), [1, 1], trues(2); kw...)
end
function dec_run(bf, seed, over)
    x = run_m3c(Wb(bf; over); seed)
    (bal = vec(sum(x.balance; dims = 2)), fu = x.floor_u[end], fh = x.floor_h[end], side = x.side_hazards, crimes = x.crimes, accidents = x.accidents,
     hp = x.hazard_penalties, hd = x.hazard_debits, chosen = [count(==(a), x.exec_agent) for a in 1:8],
     pos = vec(sum(x.h_pos_own; dims = 2)), neg = vec(sum(x.h_neg_own; dims = 2)))
end

# On-off standing guard (M6, W12) and noisy Administration (M6, 8.181).
function onoff_run(on_off, seed; over = NamedTuple())
    ag = [DomainAgent([a == 12 ? 0.45 : 0.7, 0.0], [1.0, 0.0], a == 12 ? 0.35 : 0.05) for a in 1:12]
    dec = zeros(12); dec[12] = 1.0
    r = run_m3c(M3cParams(ToyParams(n = 30, steps = 180, plans = 8), ag, [1, 1], trues(2); λpos = 0.05, λneg = 0.02, transactions = true,
                          causal_distribution = true, p_side = 0.05, p_upstream = 0.4, p_trace = 0.8, deceit = dec, g_screen = :both,
                          g_view_σ = 0.1, admin_view_σ = 0.1, tier_thresholds = [0.75, 0.90], tier_σ = [0.30, 0.15, 0.0], on_off, over...); seed)
    (st = record_standing(sum(r.h_pos_own[12, :]), sum(r.h_neg_own[12, :])), side = r.side_hazards)
end
function admin_run(screen, σ, seed; p_side = 0.02, over = NamedTuple())
    ag = [DomainAgent([0.6, 0.0, 0.6, 0.0], [0.5, 0.0, 0.5, 0.0], 0.1) for _ in 1:12]
    r = run_m3c(M3cParams(ToyParams(n = 24, steps = 240, plans = 6, q = 0.25, touch = (0.4, 0.8), spread = 0.5), ag, [1, 1, 2, 2], trues(4);
                          λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, p_side, init_steps = 10,
                          splitters = [1, 2, 3], split_frac = 0.4, g_screen = screen, g_view_σ = 0.15, admin_view_σ = σ, over...); seed)
    (jb = Float64(r.joint_breached), fu = r.floor_u[end], side = r.side_hazards)
end

if abspath(PROGRAM_FILE) == @__FILE__
    what = ARGS[1]
    seeds = 1:80
    res = Dict{String,Any}()
    for (name, arm) in ARMS
        t = @elapsed res[name] = run_arm(arm) do rules
            what == "deceivers" ? (bf = [dec_run(true, s, rules) for s in seeds], sq = [dec_run(false, s, rules) for s in seeds]) :
            what == "onoff" ? (a0 = [onoff_run(0, s; over = rules) for s in seeds], a1 = [onoff_run(60, s; over = rules) for s in seeds]) :
            (e = [admin_run(:entity, 0.0, s; over = rules) for s in seeds], b0 = [admin_run(:both, 0.0, s; over = rules) for s in seeds], b3 = [admin_run(:both, 0.3, s; over = rules) for s in seeds])
        end
        println(name, " ", round(t; digits = 1), " s"); flush(stdout)
        serialize(length(ARGS) > 1 ? ARGS[2] : "uw7_$what.jls", res)
    end
end
