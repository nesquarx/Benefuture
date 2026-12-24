using BenefutureSim, JSON, Test, Random, Statistics
const VECTORS = joinpath(@__DIR__, "..", "..", "spec", "vectors")
vectors(name) = JSON.parsefile(joinpath(VECTORS, name * ".json"))
include("legacy.jl")
include("probe_timing.jl")
include("test_helpers.jl")
@timed_testset "Probe heavy: art surplus/deconvolution & culture Di_N in economy, M5, and composed :bf (step 10, P70)" begin
    gap(tr) = abs((sum(tr.balance) + sum(tr.reinvested) - tr.endowed) - (sum(tr.supply) + sum(tr.lane_supply; init = 0.0) - tr.ra_withheld))
    S24 = 1:24

    # (a) M3c art domain with hidden showcase confounders
    ag = vcat(
        [DomainAgent([0.6, 0.0, 0.0, 0.0], [1.0, 0.0, 0.0, 0.0], 0.0) for _ in 1:2],
        [DomainAgent([0.0, 0.6, 0.6, 0.0], [0.0, 0.5, 0.5, 0.0], 0.0) for _ in 1:2],
        [DomainAgent([0.0, 0.0, 0.0, 0.55], [0.0, 0.0, 0.0, 1.0], 0.0) for _ in 1:4],
    )
    W_art(dec::Bool) = M3cParams(ToyParams(n = 40, steps = 100, plans = 8), ag, [1, 1, 2, 2], trues(4);
                                 λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, init_steps = 5,
                                 art_domains = [4], art_audience = 80, art_confound = 0.62, art_deconvolve = dec,
                                 art_surplus_weight = 1.0, art_hype_agents = [7, 8])
    deconvs = [run_m3c(W_art(true); seed = s) for s in S24]
    naives = [run_m3c(W_art(false); seed = s) for s in S24]
    @test all(r -> gap(r) < 1e-9 && r.art.works > 0, deconvs)
    @test all(r -> gap(r) < 1e-9 && r.art.works > 0, naives)
    # 8.225 (restated; fixed before measuring): the toggle moves non-art balances by more than 2.0 in few seeds: over seeds
    # 81:128 the share's interval (z = 3) stays below 0.25.
    far = [abs(sum(run_m3c(W_art(true); seed = s).balance[:, 1:3]) - sum(run_m3c(W_art(false); seed = s).balance[:, 1:3])) > 2.0 for s in 81:128]
    pfar = proportion_interval(count(far), 48; z = 3.0)
    @info "UW8 art: seeds whose non-art balances diverge beyond 2.0, seeds 81:128" diverging = count(far) of = 48 lo = pfar.lo hi = pfar.hi
    @test pfar.hi < 0.25
    pe_naiv = paired_effect([r.art.match_hype - r.art.match_honest for r in naives]; z = 3.0, direction = :up)
    pe_dec = paired_effect([r.art.match_honest - r.art.match_hype for r in deconvs]; z = 3.0, direction = :up)
    art_wealth(r, idxs) = sum(r.balance[idxs, :]) + sum(r.overflow_agent[idxs])
    pe_hon_bal = paired_effect([art_wealth(d, 5:6) - art_wealth(n, 5:6) for (d, n) in zip(deconvs, naives)]; z = 3.0, direction = :up)
    pe_hyp_bal = paired_effect([art_wealth(n, 7:8) - art_wealth(d, 7:8) for (d, n) in zip(deconvs, naives)]; z = 3.0, direction = :up)
    @test pe_naiv.significant && pe_dec.significant && pe_hon_bal.significant && pe_hyp_bal.significant
    @info "P70a art M3c (24 seeds)" naiv_inv_mean = pe_naiv.mean dec_sep_mean = pe_dec.mean honest_bal_gain = pe_hon_bal.mean hype_bal_cut = pe_hyp_bal.mean

    # (b) M5 culture Di_N driving Di_N_Balance
    m3_div = run_m3c(M3cParams(ToyParams(n = 30, steps = 80, plans = 6),
                               [DomainAgent([k == l ? 0.1 + 0.4 * (r - 1) / 7 : 0.0 for l in 1:4],
                                            [k == l ? 1.0 : 0.0 for l in 1:4], 0.0) for k in 1:4 for r in 1:8],
                               [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true); seed = 1)
    bloc = unique(vcat([sortperm(m3_div.relevance_leaf[:, d]; rev = true)[1:4] for d in 1:4]...))
    mono_on = [run_m5(M5Params(m3_div, 1:4; decisions = 200, colluders = bloc, p_delegate = 0.8, p_apparent = 0.4,
                              stealth = true, diversity = true, novelty_bonus = 0.0, conviction = 2.4,
                              culture_di_n = true, culture_init_mono = true); seed = s) for s in S24]
    mono_off = [run_m5(M5Params(m3_div, 1:4; decisions = 200, colluders = bloc, p_delegate = 0.8, p_apparent = 0.4,
                               stealth = true, diversity = true, novelty_bonus = 0.0, conviction = 2.4,
                               culture_di_n = false); seed = s) for s in S24]
    mono_nodiv = [run_m5(M5Params(m3_div, 1:4; decisions = 200, colluders = bloc, p_delegate = 0.8, p_apparent = 0.4,
                                 stealth = true, diversity = false, novelty_bonus = 0.0, conviction = 2.4,
                                 culture_di_n = true, culture_init_mono = true); seed = s) for s in S24]
    mono_trig = count(r -> r.culture.di_n_triggers > 0, mono_on)
    pe_sh = paired_effect([mean(a.chosen_share) - mean(b.chosen_share) for (a, b) in zip(mono_on, mono_off)]; z = 3.0, direction = :up)
    pe_hid = paired_effect([a.correct_after_hidden - b.correct_after_hidden for (a, b) in zip(mono_on, mono_off)]; z = 3.0, direction = :up)
    pe_all = paired_effect([a.correct_after - b.correct_after for (a, b) in zip(mono_on, mono_off)]; z = 3.0, direction = :up)
    pe_cul_mono = paired_effect([b.culture.monoculture_share - a.culture.monoculture_share for (a, b) in zip(mono_on, mono_nodiv)]; z = 3.0, direction = :up)
    pe_cul_val = paired_effect([a.culture.mean_value - b.culture.mean_value for (a, b) in zip(mono_on, mono_nodiv)]; z = 3.0, direction = :up)
    pe_cul_ent = paired_effect([a.culture.entropy - b.culture.entropy for (a, b) in zip(mono_on, mono_nodiv)]; z = 3.0, direction = :up)
    @test mono_trig == 24 && pe_sh.significant && pe_hid.significant && pe_all.significant
    @test pe_cul_mono.significant && pe_cul_val.significant && pe_cul_ent.significant

    calm_on = [run_m5(M5Params(m3_div, 1:4; decisions = 200, p_delegate = 0.8,
                              diversity = true, novelty_bonus = 0.0, conviction = 2.4,
                              culture_di_n = true, culture_init_mono = false); seed = s) for s in S24]
    calm_off = [run_m5(M5Params(m3_div, 1:4; decisions = 200, p_delegate = 0.8,
                               diversity = true, novelty_bonus = 0.0, conviction = 2.4,
                               culture_di_n = false); seed = s) for s in S24]
    calm_trig = count(r -> r.culture.di_n_triggers > 0, calm_on)
    eq_calm = equivalent([a.correct_after - b.correct_after for (a, b) in zip(calm_on, calm_off)]; margin = 0.02, z = 2.0)
    @test calm_trig == 0 && eq_calm.equivalent
    @info "P70b M5 culture Di_N (24 seeds)" mono_trig chosen_gain = pe_sh.mean hid_gain = pe_hid.mean acc_gain = pe_all.mean mono_end = mean(r.culture.monoculture_share for r in mono_on) val_end = mean(r.culture.mean_value for r in mono_on) calm_trig calm_equiv = (eq_calm.lo, eq_calm.hi)

    # (c) Composed `:bf` run_coupled with both art_domains = [3] and culture_di_n = true
    lh_mod = Module()
    withenv("BF_WORLD_ONLY" => "1") do
        Core.eval(lh_mod, :(using BenefutureSim, Statistics, Random, Printf, Dates))
        Base.include(lh_mod, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
    end
    function run_bf_w10(seed, on::Bool)
        w = Base.invokelatest(lh_mod.world, seed; arm = :bf, stress = :stressed, steps = 120, decisions = 80)
        e0 = w.econ
        na = length(e0.agents)
        econ = on ? M3cParams((get(Dict{Symbol,Any}(
            :art_domains => [3], :art_audience => 80, :art_confound => 0.62,
            :art_deconvolve => true, :art_surplus_weight => 1.0, :art_hype_agents => [na - 1, na]
        ), f, getfield(e0, f)) for f in fieldnames(M3cParams))...) : e0
        gov_fn(tr) = begin
            g0 = w.gov(tr)
            on ? M5Params((get(Dict{Symbol,Any}(:culture_di_n => true, :culture_init_mono => true), f, getfield(g0, f)) for f in fieldnames(M5Params))...) : g0
        end
        run_coupled(econ, gov_fn; seed = seed, epoch = 30, coupled = true, m5_decisions = 80, continuous = true, unified = false)
    end
    # Composed run_coupled ledger identity (clean economy without unledgered hazards/advap) over 24 seeds.
    gov_c_w10(tr) = M5Params(tr, 1:4; decisions = 20, colluders = [5, 6], stealth = true, diversity = true,
                             novelty_bonus = 0.0, conviction = 2.4, culture_di_n = true, culture_init_mono = true)
    rc_clean_24 = [run_coupled(W_art(true), gov_c_w10; seed = s, epoch = 25, coupled = true, m5_decisions = 20, continuous = true) for s in S24]
    @test all(r -> gap(r.econ_trace) < 1e-9 && r.art.works > 0 && r.culture.di_n_triggers > 0, rc_clean_24)

    w10_runs = [run_bf_w10(s, true) for s in S24]
    clean_runs = [run_bf_w10(s, false) for s in S24]
    @test all(r -> all(isfinite, r.econ_trace.balance) && r.econ_trace.converged && r.art !== nothing && r.art.works > 0 && !isempty(r.econ_trace.chosen_step), w10_runs)
    @test all(r -> r.culture !== nothing && r.culture.di_n_triggers > 0, w10_runs)
    pe_c_art = paired_effect([r.art.match_honest - r.art.match_hype for r in w10_runs]; z = 3.0, direction = :up)
    @test pe_c_art.significant
    losses = [(c.success.floor_u + c.success.floor_h) - (w.success.floor_u + w.success.floor_h) for (w, c) in zip(w10_runs, clean_runs)]
    eq_c = equivalent(losses; margin = 3.0, z = 2.0, side = :upper)
    pe_c = paired_effect([-l for l in losses]; z = 2.0)
    @info "P70c composed :bf (24 seeds)" art_works = mean(r.art.works for r in w10_runs) art_sep = pe_c_art.mean cul_triggers = mean(r.culture.di_n_triggers for r in w10_runs) diff_mean = pe_c.mean diff_se = pe_c.se loss_hi = eq_c.hi non_reg_3 = eq_c.equivalent
end
