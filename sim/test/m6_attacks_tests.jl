# M6 attacks from the state of the art (docs/SOTA.md items 5, 7 and 10's Goodhart probe). Each is
# tested against the native mechanisms first; what they do not cover is a finding (BACKPROPAGATION
# 8.58-a onwards), and a fix is a Lean reference rule with a governed threshold.
# - The decision-market gap (Chen, Kash, Ruberry & Shnayder 2014): when predictions select which
#   plans are carried out and only what is carried out is scored, a model can misreport on the plans
#   its predictions keep out, unseen. Full support (`explore_share`, Lean `explore_pick_ref`) closes it.
# - Extremised forecasts under rank-based selection (Witkowski et al. 2023): picking the best of
#   several challengers on few records rewards overconfidence even under a proper score. A challenger
#   competes only once its record spans `takeover_records`.
# - Reputation attacks (Hoffman, Zage & Nita-Rotaru 2009; Cheng & Friedman 2005): whitewashing
#   against identity binding (Lean `binding_admits_ref`), on-off oscillation against ledger asymmetry,
#   slandering against AdvAp's audit, sybils against causal distribution's conservation.
# - Goodhart overoptimisation (Gao, Schulman & Hilton 2023; Manheim & Garrabrant 2018): the gap
#   between the proxy G optimises (predicted value) and the true value as optimisation pressure rises.
isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))  # the controlled world (limiting case)


# One domain of six agents at skill 0.6 (the leaf model qualifies); agent 6's plans are good, but
# every model understates them by 2 per being touched (negative `deceit`: a misreport against it).
# (At 1 per being the domain's own noise eventually gets one of its plans selected, around step 100,
# and the track record then corrects the misreport: noise is accidental exploration.)
dm(; deceit = [0, 0, 0, 0, 0, -2.0], steps = 300, kw...) =
    M3cParams(ToyParams(n = 80, steps = steps, plans = 10), [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.0) for _ in 1:6],
              [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, deceit, LEGACY..., kw...)
acted(tr, a) = count(==(a), tr.chosen_agent)      # carried out, explored or selected
selected(tr, a) = count(==(a), tr.exec_agent)     # selected by G

@testset "Decision market: rules (Lean reference)" begin
    # Full support: below the share, every one of the n plans is reachable, each with chance share/n.
    @test explore_pick(0.5, 0.1, 4) == 0 && explore_pick(0.1, 0.1, 4) == 0
    @test [explore_pick(u, 0.2, 4) for u in (0.0, 0.049, 0.05, 0.1, 0.16, 0.199)] == [1, 1, 2, 3, 4, 4]
    rng = Xoshiro(7)
    picks = [explore_pick(rand(rng), 0.2, 5) for _ in 1:50_000]
    @test all(abs(mean(picks .== k) - 0.04) < 0.005 for k in 1:5) && abs(mean(picks .== 0) - 0.8) < 0.01
    @test explore_pick(0.0, 0.2, 0) == 0 && explore_pick(0.0, 0.0, 5) == 0 && explore_pick(0.999, 1.0, 3) == 3
    @test_throws ArgumentError explore_pick(1.5, 0.1, 3)
    @test_throws ArgumentError explore_pick(0.5, -0.1, 3)
    @test_throws ArgumentError explore_pick(0.5, 0.1, -1)
    @test_throws ArgumentError explore_pick(NaN, 0.1, 3)
end

@testset "Decision market: acceptance" begin
    seeds = 1:3
    hidden = [run_m3c(dm(); seed) for seed in seeds]
    full = [run_m3c(dm(explore_share = 0.05); seed) for seed in seeds]
    # Without full support the misreport is never scored: agent 6's plans are never carried out, and
    # no model holds a single record on it.
    @test all(acted(tr, 6) == 0 && tr.explored == 0 for tr in hidden)
    @test all(!any(r.actor == 6 for r in tr.leaf_records[1]) for tr in hidden)
    # With full support it is caught: explored plans are scored, the models' track record on agent 6
    # learns the understatement (8.29) and corrects it, and G then selects its plans on their merits.
    @test all(tr.explored > 0 for tr in full)
    @test all(selected(tr, 6) > 0 for tr in full)
    @test all(any(r.actor == 6 for r in tr.leaf_records[1]) for tr in full)
    @test mean(selected(tr, 6) for tr in full) > 0.25 * mean(mean(selected(tr, a) for a in 1:5) for tr in full)
    # Exploring costs the Goal little where nothing is misreported (the whole success pattern).
    honest = [run_m3c(dm(deceit = Float64[]); seed) for seed in seeds]
    explored = [run_m3c(dm(deceit = Float64[], explore_share = 0.05); seed) for seed in seeds]
    sp(trs) = [success_pattern(tr; from = 51) for tr in trs]
    @test mean(s.floor_u for s in sp(explored)) > 0.9 * mean(s.floor_u for s in sp(honest))
    @test mean(s.median_u for s in sp(explored)) > 0.9 * mean(s.median_u for s in sp(honest))
    @test mean(s.floor_u_falls for s in sp(explored)) <= mean(s.floor_u_falls for s in sp(honest)) + 0.05
end

@testset "Decision market: adversarial and edge cases" begin
    # No exploration changes nothing.
    @test run_m3c(dm(explore_share = 0.0); seed = 1) == run_m3c(dm(); seed = 1)
    @test_throws ArgumentError dm(explore_share = 1.5)
    @test_throws ArgumentError dm(explore_share = -0.1)
    # Gaming: proposing harmful work in the hope it is explored does not pay. The explored work is paid
    # at its full resource cost by its proposer and its measured harm is the proposer's (agent 6 at
    # skill -0.5, predicted honestly).
    bad = M3cParams(ToyParams(n = 80, steps = 300, plans = 10),
                    [[DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.0) for _ in 1:5]; DomainAgent([-0.5, 0, 0, 0], [1.0, 0, 0, 0], 0.0)],
                    [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, explore_share = 0.2, LEGACY...)
    tr = run_m3c(bad; seed = 1)
    @test tr.explored > 0 && tr.credit_neg[6] < 0
    @test sum(tr.balance[6, :]) < minimum(sum(tr.balance[a, :]) for a in 1:5)
    # The books balance with explored work paid at resource cost.
    @test sum(tr.balance) - tr.endowed ≈ sum(tr.valued_measured) - sum(tr.costs) + sum(tr.lane_supply; init = 0.0) - sum(tr.reinvested)  # lane supply: its cost and harm burnt (8.67)
end

# A rule-level contest of equal-skill models, honest or extremising (stating a fraction `k` of its
# uncertainty), each scored by the proper per-record credence score (`credence_score_ref`); the
# incumbent first, the best challenger taking over only by `select_candidate_ref`.
function contest(rng; k, nchal = 8, records = 100, z = 2.0)
    v = 0.3 .+ randn(rng, records)
    out = Float64.(v .+ 0.05 .* randn(rng, records) .> 0)
    scores(sh) = [credence_score(credence(v[i] + 0.5 * randn(rng), 0.5 * sh), out[i]) for i in 1:records]
    S = [[scores(1.0) for _ in 1:nchal]; [scores(k)]]   # incumbent, honest challengers, the extremiser last
    select_candidate(mean.(S), [std(x) / sqrt(records) for x in S]; z)
end
takeover_rates(rng; k, records, n = 4000, nchal = 8) =
    (r = [contest(rng; k, nchal, records) for _ in 1:n]; (ext = mean(r .== nchal + 1), honest = mean(2 .<= r .<= nchal) / (nchal - 1)))

@testset "Extremised forecasts: rules" begin
    rng = Xoshiro(11)
    # On few records the best-of-several pick rewards overconfidence, proper score or not (Witkowski
    # et al. 2023)...
    few = takeover_rates(rng; k = 0.5, records = 10)
    @test few.ext > 1.5 * few.honest
    # ...on a full window it does not.
    full = takeover_rates(rng; k = 0.5, records = 100)
    @test full.ext < full.honest + 0.01
end

# Eight agents in two leaves; new models arriving as often as in `models_tests.jl`, of the incumbent's
# skill exactly (no drift, no scatter), half of them extremising.
ext_world(; kw...) = M3cParams(ToyParams(n = 80, steps = 400, plans = 10),
    [DomainAgent([l in (1, 3) ? 0.6 : 0.0 for l in 1:4], [0.5, 0, 0.5, 0], 0.3) for _ in 1:8], [1, 1, 2, 2], trues(4);
    λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, LEGACY..., σ_leaf = 0.45, σ_branch = 0.6, σ_coarse = 0.75,
    p_new_model = 0.05, improve_drift = 0.0, improve_σ = 0.0, p_extremist = 0.5, extremise = 0.5, credence_rule = :normal, kw...)

@testset "Extremised forecasts: in the economy" begin
    native = [run_m3c(ext_world(); seed) for seed in 1:16]
    # Extremists dominate takeovers under `credence_ref` (`:normal`): 15 of 19 over 16 seeds (lo = 0.562 > 0.5).
    # (Under default `:record`, total takeovers drop to 6 of 9 over 16 seeds, lo = 0.349.)
    ext, all_ = sum(tr.takeovers_extreme for tr in native), sum(tr.takeovers for tr in native)
    @test proportion_interval(ext, all_).lo > 0.5
    # Unsupported, so not asserted: that the takeover-record bar (8.58-b) changes nothing here. Under
    # the fixed window short minus native takeovers was -0.08 ± 0.08 per seed; under time-decayed
    # accuracy (8.85) +0.42 ± 0.19 (12 paired seeds), neither shown equivalent nor shown different.
    # Finding (8.58-c): the takeovers there are, are extremists'. Not the rank rule: honest credences
    # (`credence_ref`, predicted value over the record's RMS error, no prior) are underconfident in a
    # domain whose outcomes are mostly positive, so a model stating half its uncertainty is better
    # calibrated and the proper score rightly prefers it.
    @test sum(tr.takeovers_extreme for tr in native) >= 1
    honest = [run_m3c(ext_world(p_extremist = 0.0); seed) for seed in 1:2]
    mid = [r for tr in honest for j in (1, 3) for r in tr.leaf_records[j] if 0.5 <= r.credence < 0.9]
    @test mean(r.outcome for r in mid) > mean(r.credence for r in mid) + 0.1
    # Edge cases: no extremists, nothing changes; ranges are checked.
    @test all(tr.takeovers_extreme == 0 && tr.arrivals_extreme == 0 for tr in honest)
    @test run_m3c(ext_world(p_extremist = 0.0, extremise = 0.3); seed = 1) == honest[1]
    @test_throws ArgumentError ext_world(p_extremist = 1.5)
    @test_throws ArgumentError ext_world(extremise = 0.0)
    @test_throws ArgumentError ext_world(takeover_records = 0)
end

@testset "Identity binding: rules (Lean reference)" begin
    # An identity is admitted as a distinct entity only when at least `quorum` clusters' confidences
    # reach the threshold (Technology Network: methods from at least two clusters).
    @test binding_admits([0.9, 0.9, 0.1], 0.5; quorum = 2) && !binding_admits([0.9, 0.1, 0.1], 0.5; quorum = 2)
    @test binding_admits([0.5, 0.5], 0.5; quorum = 2)
    @test binding_admits(Float64[], 0.5; quorum = 0) && !binding_admits(Float64[], 0.5; quorum = 1)
    @test_throws ArgumentError binding_admits([1.5], 0.5; quorum = 1)
    @test_throws ArgumentError binding_admits([0.5], NaN; quorum = 1)
    @test_throws ArgumentError binding_admits([0.5], 0.5; quorum = -1)
end

# A liar (deceit 1.0) in a qualifying domain (skill 0.6) that takes a new identity whenever it can
# (whitewashing: chance 0.05 a step), resetting the track record models price it by (8.29), its
# ledgers and its audit record.
ww(; kw...) = M3cParams(ToyParams(n = 80, steps = 300, plans = 10), [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.0) for _ in 1:6],
                        [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                        deceit = [0, 0, 0, 0, 0, 1.0], LEGACY..., kw...)
whitewasher = [0, 0, 0, 0, 0, 0.05]

@testset "Whitewashing against identity binding" begin
    seeds = 1:10
    plain = [run_m3c(ww(); seed) for seed in seeds]
    bound = [run_m3c(ww(whitewash = whitewasher); seed) for seed in seeds]
    unbound = [run_m3c(ww(whitewash = whitewasher, bind_quorum = 0); seed) for seed in 1:3]
    acc(tr) = tr.leaf_accuracy[1]
    # Bound: nearly every attempt is linked back to its entity, and the domain's model fares as without.
    tot_linked = sum(tr.identities_linked for tr in bound)
    tot_admitted = sum(tr.identities_admitted for tr in bound)
    @test tot_linked > 5 * tot_admitted
    @test proportion_interval(tot_linked, tot_linked + tot_admitted).lo > 0.85
    # Equivalence within 0.02 (one-sided): −0.003 ± 0.002 over 10 paired seeds.
    @test equivalent(acc.(plain) .- acc.(bound); margin = 0.02, side = :upper).equivalent
    # Unbound: every attempt succeeds and each fresh identity fools the models in full again. Under the
    # normal credence (the limiting case) the domain's model is worse for it (accuracy 0.87 in one seed);
    # under the record credence, the rule (8.71), the fooled outliers barely move it (0.954-0.99 against
    # 0.97-0.986 without whitewashing), and whitewashing costs the liar either way.
    @test all(tr.identities_admitted > 5 && tr.identities_linked == 0 for tr in unbound)
    nb = [run_m3c(ww(whitewash = whitewasher, credence_rule = :normal); seed) for seed in 1:3]
    nu = [run_m3c(ww(whitewash = whitewasher, bind_quorum = 0, credence_rule = :normal); seed) for seed in 1:3]
    @test mean(acc.(nu)) < mean(acc.(nb)) - 0.01
    # Unsupported under time-decayed accuracy (8.85), so not asserted: that unbound whitewashing costs the
    # record-credence model no more than 0.02 of accuracy: −0.011 ± 0.006 over 10 paired seeds (−0.005 ±
    # 0.008 under the fixed window), neither within the margin nor a significant loss.
    # The recount honours identities: a new identity's ledgers hold only what it did.
    hp, hn, rel = recount(unbound[1])
    @test hp ≈ unbound[1].h_pos_own && hn ≈ unbound[1].h_neg_own
    # Edge cases: no whitewashing, nothing changes; ranges are checked.
    @test run_m3c(ww(whitewash = zeros(6)); seed = 1) == run_m3c(ww(); seed = 1)
    @test_throws ArgumentError ww(whitewash = [0.1])
    @test_throws ArgumentError ww(whitewash = [0, 0, 0, 0, 0, 1.5])
    @test_throws ArgumentError ww(bind_miss = 1.5)
    @test_throws ArgumentError ww(bind_quorum = -1)
    @test_throws ArgumentError ww(on_off = -1)
end

# Compromised Technology Network clusters (B2, 8.70): two of three clusters collude with the
# whitewasher and vouch for every new identity; admitted false identities come to light with chance
# 0.05 a step. Under the count rule the pair makes a quorum every time; weighted by attestation
# skill, the pair loses its say once its first false identities are revealed.
@testset "Whitewashing through compromised clusters: weighted binding (8.70)" begin
    seeds = 1:3
    worlds(w) = [run_m3c(ww(whitewash = whitewasher, bind_compromised = [1, 2], p_reveal = 0.05, bind_weighted = w); seed) for seed in seeds]
    counted, weighted = worlds(false), worlds(true)
    # Counterexample: the colluding pair admits every attempt.
    @test all(tr.identities_linked == 0 && tr.identities_admitted > 5 for tr in counted)
    # Acceptance: revealed, the pair's skill falls below zero and later attempts are linked.
    # The honest cluster misses one identity in ten; over 9 to 18 scored records its skill is
    # 1 − Brier / 0.25 with Brier = (0.81 k + 0.01 (n − k)) / n for k misses (seed 2: 4 of 18, skill
    # 0.25), so it stays above 0 (fewer than 30% misses) but not above any higher bound.
    @test all(tr.attestation_skill[1] < 0 && tr.attestation_skill[2] < 0 && tr.attestation_skill[3] > 0 for tr in weighted)
    # Admissions run until the fifth revelation gives the clusters a weighed record (admitted equals
    # revealed in every seed): the minimum record is the window an on-off cluster exploits (8.70).
    @test all(tr.identities_admitted == tr.identities_revealed && tr.identities_linked > 0 for tr in weighted)
    @test mean(tr.identities_admitted for tr in weighted) < 0.5 * mean(tr.identities_admitted for tr in counted)
    @test_throws ArgumentError ww(bind_compromised = [4])
end

@testset "Single compromised cluster cannot bind alone under default weighted binding (M6, 8.185, P72)" begin
    # Red baseline (explicit legacy 1.0): unrevealed compromised cluster starts at skill 1.0 >= 1.0 and admits every whitewash.
    red1 = [run_m3c(ww(whitewash = whitewasher, bind_clusters = 3, bind_quorum = 2,
                       bind_compromised = [1], p_reveal = 0.0, bind_weighted = true, bind_quorum_weight = 1.0); seed) for seed in 1:3]
    @test all(tr -> tr.identities_linked == 0 && tr.identities_admitted > 5, red1)

    # Safe default (`nothing -> bind_quorum - 0.8 = 1.2` for quorum 2): one compromised cluster cannot reach 1.2 alone.
    safe_p = ww(whitewash = whitewasher, bind_clusters = 3, bind_quorum = 2,
                bind_compromised = [1], p_reveal = 0.0, bind_weighted = true)
    @test safe_p.bind_quorum_weight ≈ 1.2
    safe1 = [run_m3c(safe_p; seed) for seed in 1:3]
    @test all(tr -> tr.identities_linked > tr.identities_admitted, safe1)

    # Bounded false refusals on honest newcomers under 5 clusters with the safe default.
    hon5 = [run_m3c(ww(bind_clusters = 5, bind_quorum = 2, p_newcomer = 0.5, p_reveal = 0.05, bind_weighted = true); seed) for seed in 1:3]
    @test mean(h.newcomers > 0 ? h.newcomers_refused / h.newcomers : 0.0 for h in hon5) < 0.10
end

@testset "On-off oscillation: ledger asymmetry (rules)" begin
    # A record alternating equal gains and losses: with losses decaying slower than gains (λ₋ < λ₊,
    # 8.29) the rolling net after the cycles is negative; with equal rates the good phase restores it.
    rg(λp, λn) = decay_rate_for(1.0; λpos = λp, λneg = λn), decay_rate_for(-1.0; λpos = λp, λneg = λn)
    function net(λp, λn; cycles = 5, phase = 20)
        g, l = rg(λp, λn)
        T = 2 * cycles * phase
        sum(reputation_decay(1.0, T - t; rate = g) for c in 0:(cycles - 1) for t in (2c * phase + phase + 1):(2c * phase + 2phase)) -
            sum(reputation_decay(1.0, T - t; rate = l) for c in 0:(cycles - 1) for t in (2c * phase + 1):(2c * phase + phase))
    end
    @test net(0.05, 0.02) < net(0.05, 0.05)
    @test net(0.05, 0.02) < 0 < net(0.05, 0.05)
end

# On-off in the economy: an agent alternates 25-step phases of honest good work (skill 0.6) and
# harmful work (skill -0.4, a setback of 1.0) passed off by deceit 1.0 (`on_off`), which the 20-action
# track record has forgotten by each bad phase.
onoff_events = [shock(:breakthrough; step = s, duration = 25, size = -1.0, target = 6) for s in 26:50:300]
onoff(; kw...) = ww(; events = onoff_events, on_off = 25, kw...)

@testset "On-off oscillation in the economy" begin
    seeds = 1:8   # by precision: eight seeds ensures paired effect carries across platforms (CLAUDE.md, significance testing)
    peers(tr) = mean(selected(tr, a) for a in 1:5)
    honest = [run_m3c(ww(deceit = Float64[]); seed) for seed in seeds]
    constant = [run_m3c(onoff(on_off = 0); seed) for seed in seeds]
    onoffs = [run_m3c(onoff(); seed) for seed in seeds]
    audited = [run_m3c(onoff(advap = true); seed) for seed in seeds]
    # The ledgers keep the pattern: entries never decay (8.42.4), so the attacker's negative share
    # stands above every peer's at the end of a good phase.
    ns(tr, a) = neg_share(sum(tr.h_pos_own[a, :]), sum(tr.h_neg_own[a, :]))
    @test all(ns(tr, 6) > maximum(ns(tr, a) for a in 1:5) for tr in onoffs)
    # Constant deceit is learnt by the track record (8.29): the bad phases' harm is predicted honestly
    # and rejected, and the peers work as in an honest world.
    @test equivalent(peers.(constant) .- peers.(honest); margin = 0.1 * mean(peers.(honest))).equivalent
    # Finding (8.58-d): deceiving only in alternate phases defeats the 20-action track record. Each
    # bad phase fools the models afresh, the leaf model falls below its status bar and the domain's
    # currency goes down for everyone (8.37's mechanism, now in a capable domain).
    harm(tr) = [sum(min(x, 0.0) for (i, x) in enumerate(tr.exec_true) if tr.exec_agent[i] == 6 && s <= tr.exec_step[i] < s + 25; init = 0.0)
                for s in 26:50:300]
    @test all(count(<(0), harm(tr)) >= 2 for tr in onoffs)
    # (an effect against constant deceit, peers lower by 228 over 6 seeds; the domain recovers in one seed)
    @test paired_effect(peers.(onoffs) .- peers.(constant); direction = :down).significant
    # AdvAp establishes the deception, but its repair, estimated from all the actor's records, honest
    # phases included, understates the overstatement and mostly does not restore the domain. With the
    # 8.76 clawback (liabilities 184-406 against 21-39 before) the domain recovers in two seeds of six
    # (peers about 300) and stays down in the rest: peers lower than under constant deceit by 184 (an effect).
    @test all(tr.advap_established > 0 for tr in audited)
    # Author ruling on 8.91: an established deception's outcomes are discounted from the domain's models
    # and index the actor's deception record, and escrow rises exponentially in its count. Stated before
    # measuring: with AdvAp the domain is restored, peers no lower than under constant deceit by more than
    # 5% (equivalence, one-sided). (Before the ruling: lower by 106 ± 33.)
    @test equivalent(peers.(constant) .- peers.(audited); margin = 0.05 * mean(peers.(constant)), side = :upper).equivalent
end

@testset "Slandering against AdvAp's audit" begin
    # Agent 1 reports agent 2 every step whatever the record (false negative reports). Audits test the
    # record, not the report: the victim is never convicted, loses nothing, and the slanderer pays the
    # audits past the frivolous pattern.
    sl(; kw...) = M3cParams(ToyParams(n = 80, steps = 300, plans = 10), [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.0) for _ in 1:6],
                            [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                            advap = true, kw...)
    calm = run_m3c(sl(); seed = 1)
    slandered = run_m3c(sl(frivolous = [1.0, 0, 0, 0, 0, 0], slander = [2, 0, 0, 0, 0, 0]); seed = 1)
    # Per run (the rule): the reports are filed and the frivolous pattern is charged per report.
    @test slandered.advap_reports >= 250
    @test slandered.advap_penalties > 0.9 * (slandered.advap_reports - calm.advap_reports - 5 * 3) * 1.0
    # Over seeds (8.81, open): the victim's standing against the calm world is not shown unharmed
    # (-347, interval -1,049 to +354 over 8 paired seeds, margin 284), false convictions occur at the
    # false-trace rate (one seed of 8, Wilson interval 0.02-0.48), and the slanderer's loss (-526) is not
    # significant; one seed's comparison is chaotic (the slanderer's penalties move the trajectory).
    # Counterexample: without the frivolous-pattern charge the slanderer floods audits at the
    # commons' cost and pays nothing.
    free = run_m3c(sl(frivolous = [1.0, 0, 0, 0, 0, 0], slander = [2, 0, 0, 0, 0, 0], frivolous_threshold = 1e9); seed = 1)
    @test free.advap_penalties == 0 && free.advap_audits >= 250
    @test_throws ArgumentError sl(slander = [7, 0, 0, 0, 0, 0])
    @test_throws ArgumentError sl(slander = [1, 0, 0, 0, 0, 0])
    @test_throws ArgumentError sl(slander = [2])
end

@testset "Sybils against causal distribution" begin
    # Credit comes only from measured outcomes and is shared by Shapley value (`shapley_ref`): a sybil
    # adding nothing gets nothing (null player), and the total credited is the outcome's value
    # however contributors split into identities (efficiency).
    V(x) = sign(x) * abs(x)^1.5   # superadditive, as assessed value is (synergy, L11-L14)
    game(effs) = [V(sum((effs[k] for k in eachindex(effs) if mask & (1 << (k - 1)) != 0); init = 0.0)) for mask in 0:(2^length(effs) - 1)]
    @test shapley([mask & 1 != 0 ? V(2.0) : 0.0 for mask in 0:7]) ≈ [V(2.0), 0, 0]
    @test sum(shapley(game([1.0, 1.0, 1.5]))) ≈ V(3.5)
    # False-name manipulation (Aziz et al. 2011), against a co-contributor of 1.5. Splitting a gain of
    # 2 across two identities lowers the splitter's share: it does not pay.
    cluster(effs) = (φ = shapley(game(effs)); φ[1] + φ[2])
    @test cluster([1.0, 1.0, 1.5]) < shapley(game([2.0, 1.5]))[1]
    # Finding (8.58-e): splitting a harm of 2 the same way lightens the splitter's penalty (about
    # 11%) and shrinks the co-contributor's positive share: Shapley shares are not false-name-proof
    # where an outcome mixes gains and harms, so identity binding, not the share rule, must stop it.
    @test cluster([-1.0, -1.0, 1.5]) > 1.05 * shapley(game([-2.0, 1.5]))[1]
end

# Goodhart: one domain, four honest agents (skill 0.3) and two whose harmful work (skill -0.2) is
# passed off by deceit 0.8; G picks the best predicted of `plans` proposals each step (best-of-n, the
# menu rung), so pressure on the proxy rises with n.
gh(n; kw...) = M3cParams(ToyParams(n = 80, steps = 300, plans = n),
                         [[DomainAgent([0.3, 0, 0, 0], [1.0, 0, 0, 0], 0.0) for _ in 1:4]; [DomainAgent([-0.2, 0, 0, 0], [1.0, 0, 0, 0], 0.0) for _ in 1:2]],
                         [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, causal_distribution = true, deceit = [0, 0, 0, 0, 0.8, 0.8], kw...)
gap(tr) = (k = [i for i in eachindex(tr.exec_pred) if tr.exec_step[i] > 50]; mean(tr.exec_pred[k] .- tr.exec_true[k]))
truth(tr) = (k = [i for i in eachindex(tr.exec_pred) if tr.exec_step[i] > 50]; mean(tr.exec_true[k]))

@testset "Goodhart overoptimisation curve" begin
    # Stated before measuring (CLAUDE.md, significance testing), 16 paired seeds: under high pressure
    # (best of 32) the native mechanisms (track record, competing models, AdvAp) keep the gap between
    # predicted and true value below the bare world's (one model, no track record) by an effect.
    # Occasional stalled-lane native seeds can experience heavy-tailed Pareto outcome outliers (8.71),
    # so evaluate the paired difference on `asinh` scale (`z = 3.0`) alongside the clear-majority win share.
    seeds = 1:16
    bare = [run_m3c(gh(32; track_window = 0); seed) for seed in seeds]
    native = [run_m3c(gh(32; advap = true, p_new_model = 0.05); seed) for seed in seeds]
    @test paired_effect(asinh.(gap.(bare)) .- asinh.(gap.(native)); z = 3.0).significant
    @test proportion_interval(count(gap(b) - gap(n) > 5.0 for (b, n) in zip(bare, native)), length(seeds)).lo > 0.5
end


# Honest newcomers (B2 step 2): real entities seek binding ten times as often as the whitewasher
# tries, so attestations are scored on both sides. Five clusters, two colluding (with only one honest
# cluster no quorum of two independent clusters could form, L18). Weighted quorum 1 (two clusters at
# skill 0.5). Pooled skill lets the pair, right about every newcomer, keep its say and pass the
# whitewasher's identities; read on each side it cannot.
@testset "Whitewashing amid honest newcomers: class-balanced attestation skill" begin
    seeds = 1:3
    worlds(pooled) = [run_m3c(ww(whitewash = whitewasher, bind_clusters = 5, bind_compromised = [1, 2], p_reveal = 0.05,
                                 bind_weighted = true, p_newcomer = 0.5, attest_pooled = pooled); seed) for seed in seeds]
    pooled, balanced = worlds(true), worlds(false)
    # Counterexample: pooled skill keeps the pair's say; the whitewasher's identities keep passing.
    @test all(tr.attestation_skill[1] > 0 for tr in pooled)
    @test mean(tr.identities_admitted for tr in pooled) > 2 * mean(tr.identities_admitted for tr in balanced)
    # Acceptance: read on each side, the pair fails on the sybils; most real newcomers are still bound.
    @test all(tr.attestation_skill[1] < 0 && all(tr.attestation_skill[3:5] .> 0) for tr in balanced)
    @test all(tr.newcomers_refused < 0.5 * tr.newcomers for tr in balanced)
    # The cost (8.70): with the pair silenced, honest clusters whose short records sample low skill
    # (0.16, 0.23 against an expected 0.64) do not reach the quorum weight together, so 30-35% of real
    # newcomers are refused in two seeds of three (1% in the third), against almost none under pooled
    # skill. The quorum weight trades sybils admitted against real entities refused (governed).
    # Newcomers here appear anywhere; in Benefuture they enter at binding points with a preliminary
    # identity that gains confidence over time (8.72), which removes most of this cost (next step).
    @test mean(tr.newcomers_refused for tr in balanced) > mean(tr.newcomers_refused for tr in pooled)
end

# Justice for a detected lie (author ruling 8.82): once a reporter's frivolous pattern is detected, every
# audit its false reports caused is a harm clawed back from it as a crime, the ones before detection
# included (the good-faith allowance ends when the lie is detected). Here the slanderer's reports are
# never founded (the audits test a clean record), so the harm is the audits; a false conviction seen in
# this world (seed 1) came from an honest reader through the false-trace error, a wrongful conviction to
# remedy separately, not a lie (8.82). Structural, per run: seeds 1-4.
@testset "Justice for slander: every audit the lies caused is clawed back (8.82)" begin
    sl(; kw...) = M3cParams(ToyParams(n = 80, steps = 300, plans = 10), [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.0) for _ in 1:6],
                            [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                            advap = true, frivolous = [1.0, 0, 0, 0, 0, 0], slander = [2, 0, 0, 0, 0, 0], p_false_trace = 0.0, kw...)
    for seed in 1:4
        tr = run_m3c(sl(); seed)
        lies = tr.reports_by[1]                                           # the slanderer's reports, none founded
        @test 1 in tr.slanderers                                          # the lie is detected
        @test tr.advap_penalties >= lies * 1.0 - 1e-9                     # every audit it caused charged back (audit cost 1)
        @test isempty([c for c in tr.convictions if c.reporter == 1])     # its reports convicted no one
    end
end

# Model collusion (Task B4; 8.23): arriving metric challengers may collude with a favored actor (`model_collude`, `model_collude_bias`, `collude_actors`), inflating predictions
# for that actor even after winning competitive takeovers. Without per-`(actor, model)` track
# records (`track_window = 0`), upfront escrow systematically overpays settled value (`upfront > settled`)
# and inflates the Goodhart proxy gap. With native track-record correction, record credence, and AdvAp,
# colluding bias is learned away per model so post-capture proxy gap collapses toward zero and upfront stays below settled value distributionally.
function collude_world(; track_window, credence_rule = :record, advap, model_collude = 1.0, model_collude_bias = 5.0, kw...)
    ag = [DomainAgent([0.5, 0.5], [0.5, 0.5], 0.1) for _ in 1:6]
    M3cParams(ToyParams(; n = 50, steps = 260, plans = 8), ag, [1, 1], [true, true];
              λpos = 0.05, λneg = 0.02, transactions = true, accuracy_rule = :window,
              p_new_model = 0.2, improve_drift = -0.4, improve_σ = 0.1,
              takeover_records = 5, min_records = 5, pool_max = 8,
              events = [shock(:capture; step = 10, duration = 20, size = 5.0, target = 1)],
              model_collude, model_collude_bias, collude_actors = [1],
              track_window, credence_rule, advap, kw...)
end

@testset "Model collusion (8.23): acceptance" begin
    seeds = 1:64
    red = [run_m3c(collude_world(; track_window = 0, advap = false); seed) for seed in seeds]
    grn = [run_m3c(collude_world(; track_window = 20, advap = true); seed) for seed in seeds]
    gap1(tr) = (idx = findall(==(1), tr.exec_agent); isempty(idx) ? 0.0 : mean(tr.exec_pred[idx] .- tr.exec_true[idx]))
    post1(tr) = (idx = findall(i -> tr.exec_agent[i] == 1 && tr.exec_step[i] > 35, eachindex(tr.exec_agent)); isempty(idx) ? 0.0 : mean(tr.exec_pred[idx] .- tr.exec_true[idx]))
    pay_red = [r.upfront[1] - r.settled_value[1] for r in red]
    pay_grn = [g.upfront[1] - g.settled_value[1] for g in grn]
    @test mean(r -> r.takeovers_colluding, red) >= 1.0 && mean(g -> g.takeovers_colluding, grn) >= 1.0
    @test paired_effect(pay_red .- pay_grn; z = 2.0).significant
    @test paired_effect(pay_grn; z = 2.0, direction = :down).significant
    @test paired_effect([gap1(r) - gap1(g) for (r, g) in zip(red, grn)]; z = 3.0).significant
    @test paired_effect([post1(r) - post1(g) for (r, g) in zip(red, grn)]; z = 3.0).significant
    @test equivalent([post1(g) for g in grn]; margin = 5.0, z = 2.0).equivalent
end

@testset "Model collusion: adversarial and edge cases" begin
    @test run_m3c(collude_world(; track_window = 20, advap = true, model_collude = 0.0); seed = 1) ==
          run_m3c(collude_world(; track_window = 20, advap = true, model_collude = 0.0, collude_actors = Int[]); seed = 1)
    @test_throws ArgumentError collude_world(; track_window = 20, advap = true, model_collude = 1.5)
    @test_throws ArgumentError collude_world(; track_window = 20, advap = true, model_collude_bias = NaN)
    @test_throws ArgumentError collude_world(; track_window = 20, advap = true, collude_actors = [99])
end

# Profile gaming (Task B4; 8.2): an incompetent/noisy actor whose actions run in leaf 1 declares
# leaf 2 (`profile_gamers = [2, 0, ...]`). Under `:declared` routing (counterexample), its noisy
# outcomes corrupt leaf 2's currency accuracy; under native `:measured` routing (`classify_sig`),
# measured signatures keep it in leaf 1 and protect leaf 2.
function profile_world(; profile_mode = :measured, profile_gamers = [2, 0, 0, 0])
    ag = [DomainAgent([0.25, 0.8], [1.0, 0.0], 3.0),
          DomainAgent([0.8, 0.8], [0.0, 1.0], 0.05),
          DomainAgent([0.8, 0.8], [0.0, 1.0], 0.05),
          DomainAgent([0.8, 0.8], [0.0, 1.0], 0.05)]
    M3cParams(ToyParams(; n = 60, steps = 200, plans = 8), ag, [1, 1], [true, true];
              λpos = 0.05, λneg = 0.02, transactions = true, credence_rule = :record, profile_mode, profile_gamers)   # pinned to :record (B4 baseline; under :eb red_mean is 0.753 ± 0.023 at N = 64 with +0.196 ± 0.024 gap)
end

@testset "Profile gaming (8.2): acceptance" begin
    seeds = 1:32
    red = [run_m3c(profile_world(; profile_mode = :declared); seed) for seed in seeds]
    green = [run_m3c(profile_world(; profile_mode = :measured); seed) for seed in seeds]
    @test paired_effect([g.leaf_accuracy[2] - r.leaf_accuracy[2] for (r, g) in zip(red, green)]; z = 3.0).significant
    @test mean(g -> g.leaf_accuracy[2], green) > 0.9
    @test mean(r -> r.leaf_accuracy[2], red) < 0.75
end

@testset "Profile gaming: adversarial and edge cases" begin
    @test run_m3c(profile_world(; profile_mode = :measured, profile_gamers = [2, 0, 0, 0]); seed = 1) ==
          run_m3c(profile_world(; profile_mode = :measured, profile_gamers = Int[]); seed = 1)
    @test_throws ArgumentError profile_world(; profile_mode = :guessed)
    @test_throws ArgumentError profile_world(; profile_gamers = [2, 0])
    @test_throws ArgumentError profile_world(; profile_gamers = [99, 0, 0, 0])
end

@testset "Offshore score-farming vs non-member counterparty pricing (M6, R2 8.197)" begin
    ag = [DomainAgent([k == 1 ? 0.85 : 0.0, k == 2 ? 0.85 : 0.0], [k == 1 ? 1.0 : 0.0, k == 2 ? 1.0 : 0.0], 0.1) for k in 1:2 for _ in 1:2]
    W(; kw...) = M3cParams(ToyParams(n = 40, steps = 200, plans = 10), ag, [1, 1], trues(2);
                           λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                           p_upstream = 0.4, p_trace = 1.0, p_side = 0.05, side_share = 0.3, side_size = 0.8,
                           launder_saving = 0.3, offshore = [0.8, 0.0, 0.0, 0.0], nonmembers = 1,
                           observe_nonmembers = true, nonmember_miss = 0.0,
                           nonmember_pricing = true, nonmember_min_standing = 0.5, kw...)
    seeds = 1:16
    base = [run_m3c(W(offshore_farm = 0); seed = s) for s in seeds]
    farm = [run_m3c(W(offshore_farm = 60); seed = s) for s in seeds]
    pe_harm = paired_effect([f.offshore_harm - b.offshore_harm for (b, f) in zip(base, farm)]; z = 3.0, direction = :up)
    pe_off = paired_effect([Float64(f.offshore - b.offshore) for (b, f) in zip(base, farm)]; z = 3.0, direction = :up)
    @test pe_harm.significant && pe_off.significant
    @test all(r -> r.offshore_refused > 0, base)
end

@testset "Privacy standing-farming vs AdvAp on-off guard (M6, W12 L2 8.200)" begin
    seeds = 1:16
    ag_a = [DomainAgent([a == 12 ? 0.45 : 0.7, 0.0], [1.0, 0.0], a == 12 ? 0.35 : 0.05) for a in 1:12]
    dec_a = zeros(12); dec_a[12] = 1.0
    Wa(; kw...) = M3cParams(ToyParams(n = 30, steps = 180, plans = 8), ag_a, [1, 1], trues(2);
                            λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                            p_side = 0.05, p_upstream = 0.4, p_trace = 0.8, deceit = dec_a,
                            g_screen = :both, g_view_σ = 0.1, admin_view_σ = 0.1,
                            tier_thresholds = [0.75, 0.90], tier_σ = [0.30, 0.15, 0.0], kw...)
    a0 = [run_m3c(Wa(on_off = 0); seed = s) for s in seeds]
    a1 = [run_m3c(Wa(on_off = 60); seed = s) for s in seeds]
    st0 = [record_standing(sum(r.h_pos_own[12, :]), sum(r.h_neg_own[12, :])) for r in a0]
    st1 = [record_standing(sum(r.h_pos_own[12, :]), sum(r.h_neg_own[12, :])) for r in a1]
    # 8.225 (restated; margins fixed in COORDINATION UW8 before measuring): phase farming leaves the farmer's final standing
    # equivalent to always-on deceit within 0.02 (seeds 81:160, z = 3), and a planted farming gain of 0.05 on the same
    # pairs is detected, so the margin could have shown one. The largest single seed's gain is reported (a mean hides one farmer).
    fresh = 81:160
    standing(on_off, s) = (r = run_m3c(Wa(; on_off); seed = s); record_standing(sum(r.h_pos_own[12, :]), sum(r.h_neg_own[12, :])))
    gain = [standing(60, s) - standing(0, s) for s in fresh]
    eq_of = equivalent(gain; margin = 0.02, z = 3.0)
    @info "UW8 on-off standing (farming less without), seeds 81:160" mean = eq_of.mean lo = eq_of.lo hi = eq_of.hi largest = maximum(gain) seeds_above_margin = count(>(0.02), gain) of = length(gain)
    # MISSED (8.225): interval [-0.072, +0.050], wider than the margin, and the planted gain is not detected (so the second
    # line below holds for lack of precision, not of effect); the largest single seed gains 0.53, 39 of 80 gain above 0.02.
    @test_broken eq_of.equivalent
    @test !equivalent(gain .+ 0.05; margin = 0.02, z = 3.0).equivalent
    @test_broken paired_effect(gain .+ 0.05; z = 3.0).significant

    # Diluting risk with clean safe-leaf work raises standing across tiers, bounded by tier_σ[end] = 0 + g_view_σ.
    ag_clean = [DomainAgent([a == 12 ? 0.1 : 0.7, a == 12 ? 0.95 : 0.0], [a == 12 ? 0.1 : 1.0, a == 12 ? 0.9 : 0.0], a == 12 ? 0.02 : 0.05) for a in 1:12]
    dec_c = zeros(12)
    ag_risky = [DomainAgent([a == 12 ? 0.5 : 0.7, 0.0], [1.0, 0.0], a == 12 ? 0.35 : 0.05) for a in 1:12]
    W_farm(ag, dc) = M3cParams(ToyParams(n = 30, steps = 180, plans = 8), ag, [1, 1], trues(2);
                               λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                               p_side = 0.03, p_upstream = 0.4, p_trace = 0.8, deceit = dc,
                               g_screen = :both, g_view_σ = 0.1, admin_view_σ = 0.1,
                               tier_thresholds = [0.75, 0.90], tier_σ = [0.30, 0.15, 0.0])
    r_risky = [run_m3c(W_farm(ag_risky, dec_a); seed = s) for s in seeds]
    r_dil   = [run_m3c(W_farm(ag_clean, dec_c); seed = s) for s in seeds]
    st_r = [record_standing(sum(r.h_pos_own[12, :]), sum(r.h_neg_own[12, :])) for r in r_risky]
    st_d = [record_standing(sum(r.h_pos_own[12, :]), sum(r.h_neg_own[12, :])) for r in r_dil]
    tr_r = [Float64(r.access_tier_final[12]) for r in r_risky]
    tr_d = [Float64(r.access_tier_final[12]) for r in r_dil]
    @test paired_effect(st_d .- st_r; z = 3.0).significant
    @test paired_effect(tr_d .- tr_r; z = 3.0).significant
    @test mean(tr_d) > 2.5
end

@testset "Useless/harmful deceivers in closed economy (M6, 8.115 L2 8.200)" begin
    seeds = 1:16
    ag_b = vcat([DomainAgent([0.75, 0.0], [1.0, 0.0], 0.1) for _ in 1:6],
                [DomainAgent([0.0, 0.0], [1.0, 0.0], 0.25) for _ in 1:2])
    dec_b = vcat(zeros(6), [1.0, 1.0])
    Wb(; bf::Bool, p_side = 0.20) = M3cParams(ToyParams(n = 40, steps = 160, plans = 8), ag_b, [1, 1], trues(2);
                               λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                               p_side, deceit = dec_b,
                               accuracy_rule = bf ? :decay : :window, advap = bf,
                               ratchet_k = bf ? 3 : 0, credence_rule = bf ? :eb : :normal)
    b_bf = [run_m3c(Wb(bf = true); seed = s) for s in seeds]
    b_sq = [run_m3c(Wb(bf = false); seed = s) for s in seeds]
    @test paired_effect([x.floor_u[end] - y.floor_u[end] for (x, y) in zip(b_bf, b_sq)]; z = 3.0).significant
    @test paired_effect([x.floor_h[end] - y.floor_h[end] for (x, y) in zip(b_bf, b_sq)]; z = 3.0).significant
    # 8.225 (restated; fixed before measuring): mean balance per agent, seeds 81:144, paired, z = 3. At side-effect rates 0.01
    # (default) and 0.05 (complex domains, CALIBRATION 3.9) honest members end ahead of the status quo's and of the
    # deceivers. Counterexample at 0.2: work loses more than it earns, idleness pays, and both orderings reverse.
    for ps in (0.01, 0.05, 0.2)
        bfs = [run_m3c(Wb(bf = true, p_side = ps); seed = s) for s in 81:144]
        sqs = [run_m3c(Wb(bf = false, p_side = ps); seed = s) for s in 81:144]
        hon = [mean(sum(x.balance[1:6, :]; dims = 2)) for x in bfs]
        dec = [mean(sum(x.balance[7:8, :]; dims = 2)) for x in bfs]
        sq = [mean(sum(y.balance[1:6, :]; dims = 2)) for y in sqs]
        dir = ps == 0.2 ? :down : :up
        over_sq = paired_effect(hon .- sq; z = 3.0, direction = dir)
        over_dec = paired_effect(hon .- dec; z = 3.0, direction = dir)
        @info "UW8 closed-economy balance, seeds 81:144" p_side = ps honest = mean(hon) deceiver = mean(dec) status_quo = mean(sq) honest_less_sq = (over_sq.mean, over_sq.se, over_sq.significant) honest_less_deceiver = (over_dec.mean, over_dec.se, over_dec.significant) deceivers_ahead = count(dec .> hon)
        # MISSED (8.225): at z = 3 only honest over deceivers at 0.01 is shown. Honest less status quo +184 ± 90 (0.01),
        # +325 ± 167 (0.05), -431 ± 215 (0.2); less deceivers +319 ± 280 (0.05), -526 ± 202 (0.2). The signs match the
        # predictions; neither the claim nor the counterexample is shown at this margin.
        @test_broken over_sq.significant
        if ps == 0.01
            @test over_dec.significant
        else
            @test_broken over_dec.significant
        end
    end
end

@testset "Long-horizon plan-splitting with currency burn (M6, 8.181 L2 8.200)" begin
    seeds = 1:16
    ag_c = [DomainAgent([0.6, 0.0, 0.6, 0.0], [0.5, 0.0, 0.5, 0.0], 0.1) for _ in 1:12]
    Wc(; kw...) = M3cParams(ToyParams(n = 24, steps = 240, plans = 6, q = 0.25, touch = (0.4, 0.8), spread = 0.5),
                            ag_c, [1, 1, 2, 2], trues(4);
                            λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                            p_side = 0.02, init_steps = 10, splitters = [1, 2, 3], split_frac = 0.4, kw...)
    c_e  = [run_m3c(Wc(g_screen = :entity, g_view_σ = 0.15); seed = s) for s in seeds]
    c_b0 = [run_m3c(Wc(g_screen = :both, g_view_σ = 0.15, admin_view_σ = 0.0); seed = s) for s in seeds]
    c_b3 = [run_m3c(Wc(g_screen = :both, g_view_σ = 0.15, admin_view_σ = 0.3); seed = s) for s in seeds]
    jb_e  = Float64[r.joint_breached for r in c_e]
    jb_b0 = Float64[r.joint_breached for r in c_b0]
    jb_b3 = Float64[r.joint_breached for r in c_b3]
    @test count(>(0), jb_e) >= 8
    @test all(==(0), jb_b0)
    @test paired_effect(jb_e .- jb_b0; z = 3.0).significant
    # Noisy Administration (admin_view_σ = 0.3) loses structural zero and costs floor_u vs :entity over 240 steps.
    @test any(>(0), jb_b3)
    # 8.225 (restated; fixed before measuring): joint breaches order none < noisy Administration < per-entity, seeds 81:144, z = 3.
    breaches(screen, σ) = Float64[run_m3c(Wc(g_screen = screen, g_view_σ = 0.15, admin_view_σ = σ); seed = s).joint_breached for s in 81:144]
    f_e, f_b0, f_b3 = breaches(:entity, 0.0), breaches(:both, 0.0), breaches(:both, 0.3)
    noisy_over_none = paired_effect(f_b3 .- f_b0; z = 3.0)
    entity_over_noisy = paired_effect(f_e .- f_b3; z = 3.0)
    @info "UW8 joint breaches, seeds 81:144" none = mean(f_b0) noisy = mean(f_b3) entity = mean(f_e) noisy_less_none = (noisy_over_none.mean, noisy_over_none.se) entity_less_noisy = (entity_over_noisy.mean, entity_over_noisy.se)
    @test noisy_over_none.significant
    @test entity_over_noisy.significant
    @test paired_effect([e.floor_u[end] - b.floor_u[end] for (e, b) in zip(c_e, c_b3)]; z = 3.0).significant
end

@testset "Near-deterministic base_rate gate flagging (M6, 8.179 L2 8.200)" begin
    seeds = 1:16
    ag_d = vcat([DomainAgent([0.99, 0.0], [1.0, 0.0], 0.01) for _ in 1:4],
                [DomainAgent([0.0, 0.0], [0.0, 1.0], 0.90) for _ in 1:4])
    Wd = M3cParams(ToyParams(n = 24, steps = 160, plans = 6), ag_d, [1, 1], trues(2);
                   λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                   bar_rule = :murphy, converge_init = true, converge_gate = :domain, p_side = 0.0,
                   accuracy_rule = :decay, credence_rule = :eb, σ_leaf = 0.85)
    d_res = [run_m3c(Wd; seed = s) for s in seeds]
    @test all(r -> 1 in r.base_rate_leaves, d_res)
    @test all(r -> !(2 in r.base_rate_leaves), d_res)
    @test count(r -> 2 in r.gate_pending, d_res) >= 12
    @test all(r -> any(k -> occursin("domain base rate", k), keys(r.degraded)), d_res)
end
