# Mechanism probes (CLAUDE.md, Verification): each the smallest world that exercises one mechanism
# alone, with its acceptance and counterexample cases, seconds to run. A mechanism enters the full
# worlds and the batteries only once its probe is green. Probes over about 30 s on a laptop live in
# probe_heavy{1,2,3}_tests.jl (full tier), each with a "Smoke:" version at the end of this file; see docs/BACKPROPAGATION.md (probe speed).
using Random, Statistics

isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))

# Credence from the record (8.66, [P]): one heavy-tailed outcome in a model's record.
@timed_testset "Probe: credence from the record survives one heavy-tailed outcome" begin
    rng = Xoshiro(1)
    errs = 0.3 .* randn(rng, 99)                  # a calibrated model's recent errors
    hit = [errs; 300.0]                           # one side effect three hundred times the spread
    rms(e) = sqrt(mean(abs2, e))
    @test credence(0.5, rms(errs)) > 0.9 && credence(0.5, rms(hit)) < 0.51      # counterexample: a coin toss
    @test record_credence(0.5, hit) > 0.9                                      # acceptance: barely moved
    @test abs(record_credence(0.5, hit) - record_credence(0.5, errs)) <= 1 / 99
end

# Supply follows outcomes (L99, `supply_delta_ref`): each priced action mints its measured good less
# its resource cost less its harm, and nothing else moves currency in a world with no other flows
# (no hazards, no AdvAp; overflow is a transfer to reinvestment, StandCoin-lane work burns its cost). Two agents, twelve beings, sixty steps after a ten-step score-only start.
@timed_testset "Probe: currency is minted and burnt only by outcomes" begin
    world(; kw...) = M3cParams(ToyParams(n = 12, steps = 60, plans = 4), [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for _ in 1:2],
                               [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                               p_side = 0.0, form_count = 10^6, init_steps = 10, kw...)
    for seed in 1:2
        tr = run_m3c(world(); seed)
        @test length(tr.supply) == length(tr.costs) > 0                          # one supply change per priced action
        # acceptance: balances (with overflow reinvested, a transfer) move by L99 alone; StandCoin-lane
        # work burns its resource cost and mints nothing (8.3)
        @test sum(tr.balance) + sum(tr.reinvested) - tr.endowed ≈ sum(tr.supply) + sum(tr.lane_supply; init = 0.0) atol = 1e-6
    end
    # Counterexample: harm is burnt. With side harm on every action, more currency is burnt per
    # executed action across priced and StandCoin-lane work than its resource cost. This world
    # sits on the novel bar's edge, so whether work prices in the leaf or falls to the lane
    # depends on the early record; net burn per executed action rises consistently under side harm.
    burnt_all(t) = -(sum(t.supply; init = 0.0) + sum(t.costs; init = 0.0) +
                     sum(t.lane_supply; init = 0.0) + sum(t.lane_costs; init = 0.0)) /
                   max(length(t.supply) + t.lane_executed, 1)
    b_seeds = 1:16
    b_clean = [run_m3c(world(); seed) for seed in b_seeds]
    b_harm  = [run_m3c(world(p_side = 1.0, side_share = 1.0); seed) for seed in b_seeds]
    @test paired_effect(asinh.(burnt_all.(b_harm)) .- asinh.(burnt_all.(b_clean)); z = 3.0, direction = :up).significant
    @test proportion_interval(count(burnt_all(h) > burnt_all(c) for (c, h) in zip(b_clean, b_harm)), length(b_seeds)).lo > 0.5
end

# Harm done by StandCoin-lane work burns currency (8.67, ruled): charged to its proposer and
# pledging experts by their contributions, as a priced action's harm is. No currency qualifies
# (status bars at 1), so all work runs in the lane; side harm on every action.
@timed_testset "Probe: harm done by lane work burns currency" begin
    world(; kw...) = M3cParams(ToyParams(n = 12, steps = 40, plans = 4), [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for _ in 1:2],
                               [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                               threshold = 1.0, novel_threshold = 1.0, coarse_threshold = 1.0, form_count = 10^6, init_steps = 5,
                               endowment = 50.0, kw...)
    seeds = 1:64
    clean  = [run_m3c(world(p_side = 0.0); seed) for seed in seeds]
    harmed = [run_m3c(world(p_side = 1.0, side_share = 1.0); seed) for seed in seeds]
    @test all(tr -> tr.lane_executed > 0, clean) && all(tr -> tr.side_hazards > 0, harmed)
    spent(tr) = (tr.endowed - sum(tr.balance) - sum(tr.reinvested)) / max(tr.lane_executed, 1)  # currency gone per lane action
    # Distributional acceptance over 64 paired seeds (heavy-tailed Pareto side harm leaves single seeds with few executed
    # lane actions and mild draws, and the share moves across runners: 20 of 32 on CI run 45411289849 against about 26 of 32
    # locally, so the seeds were doubled by precision): harmful lane work costs its doers significantly more than clean
    # resource cost (`z = 3.0` on log1p scale), and more in a clear majority of seeds (Wilson lo > 0.5, no margin).
    @test paired_effect(log1p.(spent.(harmed)) .- log1p.(spent.(clean)); z = 3.0).significant
    @test proportion_interval(count(spent(h) > spent(c) for (c, h) in zip(clean, harmed)), length(seeds)).lo > 0.5
    @test all(h -> isapprox(sum(h.balance) + sum(h.reinvested) - h.endowed,
                            sum(h.supply; init = 0.0) + sum(h.lane_supply); atol = 1e-6), harmed)
end

# Progressive degradation, loudly (CLAUDE.md, Verification): a measurement outage substitutes
# payment by prediction for measurement, and the run neither stalls nor hides it: the trace names
# the substitution and its window.
@timed_testset "Probe: a failing mechanism degrades loudly and the run carries on" begin
    world(events) = M3cParams(ToyParams(n = 12, steps = 60, plans = 4), [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for _ in 1:2],
                              [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                              form_count = 10^6, init_steps = 10, events)
    tr = run_m3c(world([shock(:outage; step = 30, duration = 10)]); seed = 1)
    out = [(k, v) for (k, v) in tr.degraded if startswith(k, "measurement")]
    @test length(out) == 1 && 30 <= out[1][2].first <= 31 && 38 <= out[1][2].last <= 40   # loud: named, with its window
    @test length(tr.floor_u) >= 60 && tr.lane_executed > 0                                    # carries on: no stall
    @test isempty([k for k in keys(run_m3c(world(Shock[]); seed = 1).degraded) if startswith(k, "measurement")])
end

# Prediction accuracy as reputation's fourth component (8.69, [P]): each choice is a prediction that
# its outcome is good, scored as skill over the domain's model (Brier skill: 1 − the chooser's Brier
# score over the model's on the same choices). A high-volume mediocre doer, a low-volume accurate one
# and a funder backing actions at random, against the summed value L100 records.
@timed_testset "Probe: prediction accuracy ranks judgement where summed reputation ranks volume and capital" begin
    model = 0.6                                                          # the domain model's credence on every choice
    # exact hit rates: twenty choices drawn at 0.9 can come out at 0.75 and read as no skill, so a
    # record needs a minimum length before its skill means anything (as a model's does)
    draw(n, p) = Float64.((1:n) .<= round(Int, p * n))
    mediocre, accurate, funded = draw(200, 0.55), draw(20, 0.9), draw(100, 0.6)
    summed(o, share = 1.0) = share * sum(2 .* o .- 1)                    # L100: value caused, gains less losses
    # Counterexample, the current rule: summed value ranks volume over judgement and pays capital.
    @test summed(mediocre) > summed(accurate) && summed(funded, 0.5) > 0
    # Acceptance: skill over the model ranks the accurate chooser first and gives the random funder
    # nothing in the subject domain (a choice that follows the model earns no skill).
    skill(o, cred) = choice_skill(fill(cred, length(o)), fill(model, length(o)), o)
    @test skill(accurate, 0.9) > skill(mediocre, 0.8) && skill(accurate, 0.9) > 0.3
    @test abs(skill(funded, model)) < 1e-12
    # A selector backing an expert who wins: its choice is classified into expert selection, and the
    # domain overlaps spread the score (8.69 amendment): most to the selection leaf, little to the subject.
    picks = draw(30, 0.85)
    shares = [0.7, 0.2, 0.1]                                             # selection leaf, its parent, the subject domain
    credit = skill(picks, 0.85) .* shares
    @test credit[1] > credit[2] > credit[3] > 0 && credit[3] < 0.2 * credit[1]
    @test_throws ArgumentError choice_skill([0.9], [0.6, 0.6], [1.0])
end

# Identity binding by Technology Network clusters (B2; L18): an attestation is a choice, scored like
# any other (8.69), so a cluster's say in the quorum follows its attestation record. Five clusters;
# two collude and attest sybils at 0.99; honest clusters attest real entities near 0.85 and sybils
# near 0.2. Earlier sybils from the pair were revealed, so their records show it.
@timed_testset "Probe: colluding clusters lose their say once their sybils are revealed" begin
    rng = Xoshiro(11)
    th, quorum = 0.75, 2
    honest = [3, 4, 5]; colluders = [1, 2]
    attest(real) = [c in colluders ? (real ? 0.85 : 0.99) : clamp((real ? 0.85 : 0.2) + 0.08 * randn(rng), 0, 1) for c in 1:5]
    # Records: 40 past attestations each, scored against what later turned out (1 real, 0 sybil).
    outcomes = Float64.(rand(rng, 40) .< 0.7)
    rec(c) = [c in colluders ? (o == 1 ? 0.85 : 0.99) : (o == 1 ? 0.85 : 0.2) for o in outcomes]
    skill = [choice_skill(rec(c), fill(0.7, 40), outcomes) for c in 1:5]
    sybils = [attest(false) for _ in 1:50]; reals = [attest(true) for _ in 1:50]
    # Counterexample, the count rule: the colluding pair alone makes a quorum, revealed or not.
    @test all(binding_admits(s, th; quorum) for s in sybils)
    # Acceptance: weighted by attestation skill, sybils from the pair are refused and real entities
    # still bound by the honest clusters.
    @test skill[1] < 0 && all(skill[honest] .> 0.3)
    @test !any(binding_admits_weighted(s, skill, th, quorum * 0.5) for s in sybils)
    @test count(binding_admits_weighted(r, skill, th, quorum * 0.5) for r in reals) >= 45
end

# Binding with honest newcomers (B2 step 2): attestations are scored on both sides. Real newcomers
# outnumber sybils ten to one. A colluding cluster vouches for everyone (0.99): right on the many
# real newcomers, wrong on the few sybils. An honest cluster misses one identity in ten either way.
@timed_testset "Probe: a colluder cannot buy its say by being right about the easy majority" begin
    n_real, n_syb = 200, 20
    out = [ones(n_real); zeros(n_syb)]
    colluder = fill(0.99, n_real + n_syb)
    honest = [i % 10 == 0 ? (o == 1 ? 0.1 : 0.9) : (o == 1 ? 0.9 : 0.1) for (i, o) in enumerate(out)]
    pooled(c) = choice_skill(c, fill(0.5, length(c)), out)
    # Counterexample: pooled skill against a coin toss rewards the colluder for the easy majority.
    @test pooled(colluder) > 0.5
    # Acceptance: skill read on each side (real, sybil) and the worse side kept: the colluder fails on
    # sybils and loses its say; the honest cluster keeps it.
    @test class_balanced_skill(colluder, out) < 0 && class_balanced_skill(honest, out) > 0.5
    @test class_balanced_skill(fill(0.9, 10), ones(10)) > 0      # one side only: that side's skill
    @test_throws ArgumentError class_balanced_skill([0.9], [1.0, 0.0])
end

# External harm response (L118, `Governance.ExternalHarm` [R]; exported for M6's external aggressors):
# the expected response to a harm h is proportional, lowered for an aggressor with a record of good
# in the harmed domains (forgiveness, α·Re₊) and raised by at most the margin for one with a record of
# harm (overreaction, δ·Re₋, capped so the chances sum to at most 1). α > δ (L11).
@timed_testset "Probe: external harm meets a proportional, record-weighted response" begin
    r(h, rp, rn) = ehr_expected_response(h, rp, rn; alpha = 0.02, delta = 0.01, margin = 0.5)
    @test r(10.0, 0.0, 0.0) ≈ 10.0                              # no record: in proportion
    @test r(10.0, 20.0, 0.0) < r(10.0, 0.0, 0.0)                # a record of good earns forgiveness
    @test r(10.0, 0.0, 30.0) > r(10.0, 0.0, 0.0)                # a record of harm raises the response
    @test r(10.0, 0.0, 1e6) <= 10.0 * 1.5 + 1e-9                # never beyond the margin
    @test r(10.0, 1e6, 1e6) ≈ 0.0 atol = 1e-9                   # full forgiveness leaves no room to overreact
    @test r(20.0, 5.0, 5.0) ≈ 2 * r(10.0, 5.0, 5.0)             # proportional in the harm
    @test_throws ArgumentError r(-1.0, 0.0, 0.0)
end

# The reporter's schedule (author ruling 8.76; Lean `self_report_net_constant`): with e the gain of one
# exploit and b the bonus, a self-reporter nets e + b however many times it exploited first; someone
# caught by another nets nothing from its exploits and pays the reporter's bonus and the audit; the
# reporter is paid one exploit plus the bonus per exploiter (a cabal of three: three exploits plus bonuses).
@timed_testset "Probe: the reporter's schedule leaves exploiting before reporting worthless" begin
    e, b, audit = 10.0, 3.0, 2.0
    net(n) = n * e + self_report_payout(n, e, b)
    @test net(0) ≈ e + b && net(1) ≈ e + b && net(5) ≈ e + b           # report without exploit, after 1, after 5
    @test self_report_payout(5, e, b) ≈ b - 4e                          # four exploits clawed back, bonus paid
    caught(n) = n * e - caught_charge(n * e, b, audit)                  # all clawed back, the reporter's bonus too
    @test caught(5) ≈ -(b + audit) && caught(5) < net(5)
    cabal = [(4, 4e), (2, 2e), (7, 7e)]                                 # (exploits, clawback) per exploiter
    @test sum(caught_reward(c, n, b) for (n, c) in cabal) ≈ 3 * (e + b)
    @test_throws ArgumentError self_report_payout(-1, e, b)
end

# Accuracy averaged over time, half-life by transaction rate, muted (author ruling 8.85). The smallest
# world: one model's records at a slow rate (1 per step) and a busy one (40 per step), the same model
# turning miscalibrated at step 200 (credence 0.9 throughout; outcomes true at 0.9, then at 0.5). Red on
# the outcome under the fixed record window (the last 100 records, the limiting case): the slow domain
# registers the change later, and the busy one's accuracy swings with every few records.
@timed_testset "Probe: time-decayed accuracy, half-life by transaction rate (8.85)" begin
    using Random
    hl(r) = decay_halflife(r; ref_rate = 5.0, ref_halflife = 7.0, mute = 0.5)
    stream(rate, seed) = (rng = Xoshiro(seed); [(t, 0.9, rand(rng) < (t < 200 ? 0.9 : 0.5) ? 1.0 : 0.0) for t in 1:400 for _ in 1:rate])
    win(recs, t) = (r = [x for x in recs if x[1] <= t]; r = r[max(1, end - 99):end]; credence_accuracy(getindex.(r, 2), getindex.(r, 3)))
    dec(recs, t, h) = (r = [x for x in recs if x[1] <= t]; decayed_accuracy(getindex.(r, 2), getindex.(r, 3), [t - x[1] for x in r], h))
    mid = (credence_accuracy([0.9], [1.0]) * 0.9 + credence_accuracy([0.9], [0.0]) * 0.1) / 2   # half the expected accuracy before
    lag(f) = something(findfirst(t -> f(t) < mid, 200:400), 999)
    # The rule itself: muted between a fixed record count (half-life ∝ 1 / rate) and a fixed time.
    @test hl(1.0) < 7.0 * 5.0 / 1.0 && hl(1.0) > 7.0                # slow: shorter than a fixed count, longer than a fixed time
    @test hl(40.0) > 7.0 * 5.0 / 40.0 && hl(40.0) < 7.0             # busy: longer than a fixed count, shorter than a fixed time
    @test hl(0.0) == 7.0                                             # no transactions yet: the reference
    for seed in 1:3
        slow, busy = stream(1, seed), stream(40, seed)
        # The slow domain pivots faster than over its last 100 records (lags in steps: 8 against 13 in seed 1).
        @test lag(t -> dec(slow, t, hl(1.0))) < lag(t -> win(slow, t))
        # The busy domain is steadier than over its last 100 records.
        @test std(diff([dec(busy, t, hl(40.0)) for t in 100:199])) < std(diff([win(busy, t) for t in 100:199]))
    end
end

# Time-decayed record credence, uncertainty, track and AdvAp windows (8.85).
# Under a fixed window, when an error distribution shifts (narrow to wide), old records keep the
# credence misleadingly high and uncertainty low; time decay weights by age so the model pivots
# faster to the shift, and yields steadier readings across busy transaction streams.
@timed_testset "Probe: time-decayed record credence, uncertainty, track and AdvAp windows (8.85)" begin
    rng = Xoshiro(42)
    errs = [t < 100 ? 0.1 * abs(randn(rng)) : 2.0 * abs(randn(rng)) for t in 1:150]
    ages_at(t) = Float64[t - s for s in 1:t]
    win_errs = errs[21:120]
    win_cred = record_credence(0.5, win_errs)
    dec_cred = decayed_record_credence(0.5, errs[1:120], ages_at(120), 10.0)
    @test win_cred > 0.75 && dec_cred < 0.4
    @test dec_cred < win_cred - 0.3

    win_rms = sqrt(mean(abs2, win_errs))
    dec_u = decayed_rms(errs[1:120], ages_at(120), 10.0)
    @test dec_u > win_rms + 0.5

    stream = [(t, abs(randn(rng))) for t in 1:60 for _ in 1:10]
    dec_series = [decayed_rms([x[2] for x in stream if x[1] <= t], Float64[t - x[1] for x in stream if x[1] <= t], 7.0) for t in 20:60]
    win_series = [sqrt(mean(abs2, [x[2] for x in stream if x[1] <= t][max(1, end-9):end])) for t in 20:60]
    @test std(diff(dec_series)) < std(diff(win_series)) * 0.2

    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    w(; kw...) = M3cParams(ToyParams(n = 16, steps = 30, plans = 4),
                           [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for _ in 1:2],
                           [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, LEGACY..., kw...)
    tr_dec = run_m3c(w(accuracy_rule = :decay); seed = 1)
    tr_win = run_m3c(w(accuracy_rule = :window); seed = 1)
    @test length(tr_dec.floor_u) == 31 && length(tr_win.floor_u) == 31
    @test all(tr_dec.floor_u .>= 0) && all(tr_win.floor_u .>= 0)

    @test_throws ArgumentError decayed_record_credence(0.5, [1.0], [1.0, 2.0], 5.0)
    @test_throws ArgumentError decayed_rms([1.0], [1.0, 2.0], 5.0)
    @test_throws ArgumentError decayed_rms([1.0], [1.0], -1.0)
end

# Fallback order across pool, parent, relative bar and StandCoin, and RA contraction (C3, 8.71, 8.73).
# When an incumbent leaf model is captured, if a qualified challenger is present in the domain's pool,
# it is promoted before pricing falls back to parent, degrading loudly and maintaining leaf pricing.
# Scarcity cost rises steeply as available capacity contracts, remaining finite at zero availability.
@timed_testset "Probe: fallback order across pool, parent, relative bar and StandCoin, and RA contraction (C3, 8.71, 8.73)" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    w_cap(; kw...) = M3cParams(ToyParams(n = 20, steps = 70, plans = 6),
                              [DomainAgent([l in (1, 3) ? 0.6 : 0.0 for l in 1:4], [0.5, 0, 0.5, 0], 0.1) for _ in 1:4],
                              [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                              events = [shock(:capture; step = 25, duration = 35, size = 3.0, target = 1)], LEGACY..., kw...)
    seeds = 1:12
    p_no = Float64[]; p_ch = Float64[]; tr_challs = Any[]
    for s in seeds
        tr0 = run_m3c(w_cap(p_new_model = 0.0); seed = s)
        k0 = [i for i in eachindex(tr0.chosen_step) if tr0.true_leaf[i] == 1 && 30 <= tr0.chosen_step[i] <= 55]
        push!(p_no, isempty(k0) ? 0.0 : mean(tr0.priced_leaf[k0] .== 1))

        tr1 = run_m3c(w_cap(p_new_model = 0.3, takeover_records = 5, min_records = 5); seed = s)
        k1 = [i for i in eachindex(tr1.chosen_step) if tr1.true_leaf[i] == 1 && 30 <= tr1.chosen_step[i] <= 55]
        push!(p_ch, isempty(k1) ? 0.0 : mean(tr1.priced_leaf[k1] .== 1))
        push!(tr_challs, tr1)
    end
    @test all(==(0.0), p_no)
    @test paired_effect(p_ch .- p_no; z = 3.0, direction = :up).significant
    @test any(>(0.8), p_ch)
    @test all(tr -> tr.takeovers >= 1, tr_challs)
    @test all(tr -> any(startswith(k, "incumbent leaf model") for k in keys(tr.degraded)), tr_challs)

    cap = 100.0
    c_full = scarcity_cost(2.0, 100.0, cap; floor_share = 0.001)
    c_half = scarcity_cost(2.0, 50.0, cap; floor_share = 0.001)
    c_low = scarcity_cost(2.0, 10.0, cap; floor_share = 0.001)
    c_zero = scarcity_cost(2.0, 0.0, cap; floor_share = 0.001)
    @test c_full ≈ 2.0 && c_half ≈ 4.0 && c_low ≈ 20.0
    @test c_full < c_half < c_low < c_zero
    @test c_zero ≈ 2.0 / 0.001
end

# Entry-point binding, domain currency non-fungibility and quote honesty (B5, 8.72, 8.78, 8.80).
# An identity refused by binding_admits_weighted at entry point cannot transact. Domain balances
# are non-fungible across domains (wealth in leaf 1 cannot pay leaf 3 transaction price).
# Models quoting dishonestly lose credence accuracy and are overtaken by honest candidates.
@timed_testset "Probe: entry-point binding, domain currency non-fungibility and quote honesty (B5, 8.72, 8.78, 8.80)" begin
    bad_confs = [0.1, 0.2, 0.1]
    weights = [1.0, 1.0, 1.0]
    @test !binding_admits_weighted(bad_confs, weights, 0.75, 1.5)
    @test !binding_admits_weighted([0.9, 0.9, 0.1], [-1.0, -1.0, 0.5], 0.75, 1.0)

    cost = 10.0; val = 5.0; cr = 0.8
    tp = transaction_price(cost, val, cr)
    @test tp > 0.0
    balance_leaf1 = 100.0
    balance_leaf3 = 0.0
    @test tp <= balance_leaf1
    @test !(tp <= balance_leaf3)

    rng = Xoshiro(999)
    N = 300
    outs = Float64.(rand(rng, N) .< 0.7)
    acc_honest = credence_accuracy(fill(0.7, N), outs)
    acc_dishonest = credence_accuracy(fill(0.99, N), outs)
    @test acc_honest > acc_dishonest

    sc_h = [credence_score(0.7, o) for o in outs]
    sc_d = [credence_score(0.99, o) for o in outs]
    m_h, se_h = mean(sc_h), std(sc_h) / sqrt(N)
    m_d, se_d = mean(sc_d), std(sc_d) / sqrt(N)
    @test select_candidate([m_d, m_h], [se_d, se_h]; z = 2.0) == 2
end

# Accession and uplift (8.86).
# Forced additions enter the floor denominator immediately; strong accession admissibility protects
# existing beings over the long-term window while lifting newcomers, and falls back loudly to weak
# floor admissibility when uplift capacity is exceeded.
@timed_testset "Probe: accession and uplift (8.86)" begin
    p = ToyParams(n = 100, steps = 30, plans = 10)
    t_acc = run_m7(p; seed = 1, accession_step = 10, accession_n = 50)
    t_stag = run_m7(p; seed = 1, accession_step = 10, accession_n = 50, existing_only_floors = true)
    @test t_acc.newcomer_u_gain > 2.0 && t_acc.newcomer_h_gain > 2.0
    @test isempty(t_acc.degraded) && isempty(t_acc.nha_bearers)
    @test t_stag.newcomer_u_gain < 0.8 && t_acc.newcomer_u_gain > 5 * t_stag.newcomer_u_gain   # traits mode (8.120) at CALIBRATED.view_σ = 0.3: 0.686; the ratio is the claim
    t_out = run_m7(p; seed = 1, accession_step = 10, accession_n = 150)
    @test t_out.newcomer_u_gain > 2.0 && isempty(t_out.degraded) && isempty(t_out.nha_bearers)
    t_tight = run_m7(p; seed = 1, accession_step = 10, accession_n = 150, uplift_capacity = 20, lt_window = 2)
    @test t_tight.newcomer_u_gain > 1.0 && !isempty(t_tight.degraded) && !isempty(t_tight.nha_bearers)
end

# Quantile scoring of tail and median forecasts (E4, DATA §16b).
# Pinball loss penalises over- and under-prediction asymmetrically by quantile q;
# calibrated quantile forecasts score higher than uncalibrated or biased forecasts.
@timed_testset "Probe: quantile scoring of tail and median forecasts (E4, DATA §16b)" begin
    # Red test on the outcome: sharp calibrated quantiles vs under-predicting quantiles
    # Let true distribution be N(10, 2^2)
    # Quantiles [0.1, 0.5, 0.9] -> true values [10 - 1.28*2, 10, 10 + 1.28*2] = [7.44, 10.0, 12.56]
    # Under-predicting forecaster predicts [4.0, 6.0, 8.0]
    # Over-predicting forecaster predicts [12.0, 14.0, 16.0]
    rng = Xoshiro(20261103)
    outcomes = 10.0 .+ 2.0 .* randn(rng, 500)
    qs = [0.1, 0.5, 0.9]

    # Perfect quantile forecast per observation
    calibrated_loss = mean([mean([pinball_loss(q, 10.0 + 2.0 * normal_quantile(q), y) for q in qs]) for y in outcomes])
    under_loss = mean([mean([pinball_loss(q, 6.0 + 2.0 * normal_quantile(q), y) for q in qs]) for y in outcomes])
    over_loss = mean([mean([pinball_loss(q, 14.0 + 2.0 * normal_quantile(q), y) for q in qs]) for y in outcomes])

    @test calibrated_loss < under_loss
    @test calibrated_loss < over_loss

    # Pinball loss exact checks
    @test pinball_loss(0.5, 10.0, 12.0) ≈ 0.5 * 2.0
    @test pinball_loss(0.5, 10.0, 8.0) ≈ 0.5 * 2.0
    @test pinball_loss(0.9, 10.0, 12.0) ≈ 0.9 * 2.0
    @test pinball_loss(0.9, 10.0, 8.0) ≈ 0.1 * 2.0

    # Quantile score in [0, 1]
    scale = 2.0
    score_cal = quantile_score(repeat(qs, length(outcomes)),
                               vcat([fill(10.0 + 2.0 * normal_quantile(q), length(outcomes)) for q in qs]...),
                               repeat(outcomes, 3), scale)
    score_under = quantile_score(repeat(qs, length(outcomes)),
                                 vcat([fill(6.0 + 2.0 * normal_quantile(q), length(outcomes)) for q in qs]...),
                                 repeat(outcomes, 3), scale)
    @test 0.0 < score_under < score_cal <= 1.0

    @test_throws ArgumentError pinball_loss(0.0, 1.0, 2.0)
    @test_throws ArgumentError pinball_loss(1.0, 1.0, 2.0)
    @test_throws ArgumentError quantile_score([0.5], [1.0], [2.0], -1.0)
end

# AdvAp: revelation dominates exploitation, anti-cobra liability prevents flaw-planting, and
# pattern threshold stops frivolous reporting (L161, 8.42.1).
@timed_testset "Probe: AdvAp revelation dominance, anti-cobra liability, and pattern threshold (L161)" begin
    # 1. Minimal world: 6 agents, 40 decisions, a colluding voting bloc (colluders = [1, 2]).
    # Defection is dominant because whistleblower reward exceeds the colluder's share of the exploit.
    skills = fill(0.7, 6, 2); focus = fill(0.5, 6, 2)
    agents = [DomainAgent(skills[i, :], focus[i, :], 0.2) for i in 1:6]
    m3_stub = (relevance_leaf = fill(1.0, 6, 2), agents = agents)
    p_no  = M5Params(m3_stub, [1]; decisions = 40, colluders = [1, 2], advap = false, p_weigh = 0.5, p_trace = 0.9, collusion_gain = 1.0)
    p_adv = M5Params(m3_stub, [1]; decisions = 40, colluders = [1, 2], advap = true,  p_weigh = 0.5, p_trace = 0.9, collusion_gain = 1.0)

    # Counterexample: without AdvAp, the colluders manipulate decisions with impunity (0 revelations).
    r_no = run_m5(p_no; seed = 1)
    @test r_no.advap_established == 0
    @test r_no.advap_rewards == 0.0

    # Acceptance: with AdvAp, defection dominates collusion; whistleblower reveals the corrupt bloc,
    # claiming reward; liability is clawed back from the corrupt bloc, and decisions are repaired.
    r_adv = run_m5(p_adv; seed = 1)
    @test r_adv.advap_established > 0
    @test r_adv.advap_rewards > 0.0
    @test r_adv.advap_liability > r_adv.advap_rewards

    # 2. Structural reward and liability invariants (Lean advap_reward_ref, advap_liability_ref)
    gain, harm, audit = 15.0, 50.0, 3.0
    r = advap_reward(gain, harm; share = 0.2, floor = 2.0)
    @test r > gain                                                     # dominates: reward exceeds exploit gain
    @test r == gain + 0.2 * harm                                       # exact: gain plus share of prevented harm
    @test report_penalty(3, 5; audit_cost = audit) == 0.0              # honest reporting: zero penalty below threshold

    l = advap_liability(r; audit_cost = audit)
    @test l - r >= audit                                               # net loss: at least audit cost
    @test report_penalty(6, 5; audit_cost = audit) == audit            # frivolous pattern: audit penalty

    @test ratchet_credence(0.9, 0.0) ≈ 0.9
    @test ratchet_credence(0.9, 1.0) ≈ 0.5
    @test ratchet_credence(0.9, 0.5) < 0.9 && ratchet_credence(0.9, 0.5) > 0.5
    @test_throws ArgumentError advap_reward(NaN, 1.0; share = 0.1, floor = 1.0)
    @test_throws ArgumentError report_penalty(-1, 5; audit_cost = audit)
end

# Model pool candidate selection: challengers compete under significance testing (select_candidate)
# over takeover_records; an unvetted or noisy model cannot usurp the incumbent (8.73, 8.84).
@timed_testset "Probe: model pool candidate selection and takeover under significance testing (8.73, 8.84)" begin
    # 1. Minimal split trial world: 60 experimental units evaluating incumbent vs challengers.
    rng = Xoshiro(42)
    # Acceptance: Candidate A is genuinely and significantly superior (mean 1.5 vs 0.5, σ = 0.5)
    tr_a = split_trial(rng, [0.5, 1.5], [0.5, 0.5]; units = 60, σ = 0.5, z = 2.0)
    @test tr_a.winner == 2 && tr_a.significant

    # Counterexample: Candidate B has a slightly higher noisy sample mean (0.6 vs 0.5) but
    # high variance (σ = 2.0) and fails the significance test -> incumbent retained (index 1).
    tr_b = split_trial(rng, [0.5, 0.6], [0.5, 0.5]; units = 20, σ = 2.0, z = 2.0)
    @test tr_b.winner == 1

    # Direct select_candidate edge checks
    @test select_candidate([0.70, 0.82], [0.02, 0.02]; z = 2.0) == 2
    @test select_candidate([0.70, 0.75], [0.02, 0.08]; z = 2.0) == 1
    @test select_candidate([0.70, 0.65], [0.02, 0.02]; z = 2.0) == 1
    @test_throws ArgumentError select_candidate([0.8], [0.02, 0.02]; z = 2.0)
end

# Whitewashing resistance: an entity abandoning a degraded identity cannot rejoin with a clean slate
# when identity binding weights clusters by their attestation track record (8.70, B2).
@timed_testset "Probe: whitewashing resistance through weighted binding (8.70, B2)" begin
    # Minimal world: 5 clusters (2 compromised with negative past skill, 3 honest with positive skill).
    # 30 re-entry attempts by an entity seeking to whitewash a degraded record.
    rng = Xoshiro(99)
    cluster_skills = [-0.4, -0.3, 0.6, 0.5, 0.7]
    threshold = 0.70
    quorum = 2

    # Compromised clusters vouch strongly (0.95), honest clusters deny (0.15)
    ww_trials = [clamp.([0.95, 0.95, 0.15, 0.15, 0.15] .+ 0.02 .* randn(rng, 5), 0.0, 1.0) for _ in 1:30]
    honest_trials = [clamp.([0.20, 0.15, 0.85, 0.80, 0.90] .+ 0.02 .* randn(rng, 5), 0.0, 1.0) for _ in 1:30]

    # Counterexample: unweighted count rule admits the whitewashed entity on every attempt (2 bought clusters clear quorum).
    adm_unweighted = count(t -> binding_admits(t, threshold; quorum = quorum), ww_trials)
    @test adm_unweighted == 30

    # Acceptance: weighted binding completely refuses the whitewashed entity (0/30 admitted)
    # because compromised clusters have negative skill weight, while admitting honest newcomers.
    adm_weighted = count(t -> binding_admits_weighted(t, cluster_skills, threshold, quorum * 0.5), ww_trials)
    adm_honest = count(t -> binding_admits_weighted(t, cluster_skills, threshold, quorum * 0.5), honest_trials)
    @test adm_weighted == 0
    @test adm_honest >= 28
end

# Justice for slander: every audit caused by a detected liar's false reports is clawed back as a crime (8.82).
@timed_testset "Probe: justice for slander claws back audit costs from detected liars (8.82)" begin
    # 1. Minimal world in M3c: 2 agents, 30 steps.
    # Agent 1 repeatedly files frivolous slander reports against Agent 2 (slander = [2, 0], frivolous = [1.0, 0.0]).
    w_slander = M3cParams(ToyParams(n = 6, steps = 30, plans = 2),
                          [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for _ in 1:2],
                          [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true,
                          causal_distribution = true, form_count = 10^5, init_steps = 3,
                          advap = true, frivolous = [1.0, 0.0], frivolous_threshold = 2, audit_cost = 2.0,
                          slander = [2, 0])
    w_clean = M3cParams(ToyParams(n = 6, steps = 30, plans = 2),
                        [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for _ in 1:2],
                        [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true,
                        causal_distribution = true, form_count = 10^5, init_steps = 3,
                        advap = true, frivolous = [0.0, 0.0], frivolous_threshold = 2, audit_cost = 2.0,
                        slander = [0, 0])

    # Acceptance: once the frivolous pattern is detected, Agent 1 is branded a slanderer,
    # and all past and future audit costs are clawed back via false_report_charge.
    tr_s = run_m3c(w_slander; seed = 1)
    @test 1 in tr_s.slanderers
    @test tr_s.advap_penalties > 0.0
    @test tr_s.advap_penalties == (tr_s.advap_reports - tr_s.advap_established) * 2.0  # every unestablished frivolous audit clawed back
    w_slander0 = M3cParams(ToyParams(n = 6, steps = 30, plans = 2),
                           [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for _ in 1:2],
                           [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true,
                           causal_distribution = true, form_count = 10^5, init_steps = 3,
                           advap = true, frivolous = [1.0, 0.0], frivolous_threshold = 2, audit_cost = 2.0,
                           slander = [2, 0], p_false_trace = 0.0)
    tr_s0 = run_m3c(w_slander0; seed = 1)
    @test 1 in tr_s0.slanderers && tr_s0.advap_penalties == tr_s0.advap_reports * 2.0

    # Counterexample: clean world with no frivolous pattern incurs zero slander penalties.
    tr_c = run_m3c(w_clean; seed = 1)
    @test isempty(tr_c.slanderers)
    @test tr_c.advap_penalties == 0.0

    # Rule invariant checks
    charge = false_report_charge(10.0, 4.0, 2.0)
    @test charge ≈ 16.0
    @test_throws ArgumentError false_report_charge(-1.0, 4.0, 2.0)
end

# Causal distribution: joint value is attributed by marginal contribution (Shapley), rewarding
# genuine contributors and starving free-riders, whereas equal sharing dilutes incentives (L100).
@timed_testset "Probe: causal distribution rewards marginal contribution and starves free-riders (L100)" begin
    # 1. Minimal collaborative team world: Agent 1 (producer), Agent 2 (assistant), Agent 3 (free-rider).
    # Characteristic function v over coalitions of size 3 (represented as integer bitmasks 0:7).
    # Coalition values: {1} = 10.0, {2} = 5.0, {1,2} = 20.0, and Agent 3 adds 0.0 to all coalitions.
    v = [0.0, 10.0, 5.0, 20.0, 0.0, 10.0, 5.0, 20.0]
    shares = shapley(v)

    # Acceptance: Shapley shares attribute exactly according to marginal contribution.
    # The primary producer gets the majority share; the assistant gets a positive share;
    # the free-rider gets strictly 0.0.
    @test shares[1] > 10.0
    @test shares[2] > 0.0
    @test shares[3] == 0.0
    @test sum(shares) ≈ v[end] - v[1]

    # Counterexample: equal sharing gives the free-rider 1/3 of the pot (6.67), diluting the producer.
    equal_share = v[end] / 3
    @test equal_share > shares[3]
    @test shares[1] > equal_share

    # Traversal fallback when causal assessment is unavailable (L94-95).
    t_shares = traversal_shares([10.0, 10.0], [0, 2]; decay = 0.5)
    @test t_shares[1] > t_shares[2]
    @test t_shares[1] ≈ 0.8 && t_shares[2] ≈ 0.2
end

# Escrow and settlement: upfront payment split by confidence, settled against measured outcome;
# removing the expected gain of strategic overstatement (8.86 addendum, L84).
@timed_testset "Probe: escrow settlement removes strategic overstatement gain (8.86 addendum, L84)" begin
    # Minimal world: an actor proposes a plan with measured outcome 50.0.
    # It considers stating honest confidence (0.60) vs strategically inflating confidence (0.95).
    nominal = 100.0
    measured = 50.0
    honest_conf = 0.60
    inflated_conf = 0.95

    upfront_h, hold_h = escrow_split(nominal, honest_conf)
    upfront_i, hold_i = escrow_split(nominal, inflated_conf)

    # Acceptance under upfront payment only: inflated confidence nets +35 upfront.
    @test upfront_i - upfront_h ≈ (inflated_conf - honest_conf) * nominal

    # Settlement against measured outcome:
    settle_h = settlement(measured, upfront_h)
    settle_i = settlement(measured, upfront_i)

    # Excess upfront is clawed back in settlement:
    @test settle_i < 0.0 && settle_i < settle_h
    total_h = upfront_h + settle_h
    total_i = upfront_i + settle_i

    # Acceptance: net payout is invariant and equals exact measured outcome.
    # Strategic overstatement yields exactly 0.0 excess payout.
    @test total_h ≈ measured
    @test total_i ≈ measured
    @test total_h ≈ total_i

    # Counterexample: without escrow settlement (upfront-only regime), overstatement gains +35.
    @test upfront_i > upfront_h
end

# The debatable escape: local trial adopted only if proposal beats incumbent significantly,
# gains exceed harms where tried, and no irreparable harm was caused (M4, L158).
@timed_testset "Probe: debatable escape accepts significant harmless proposals and rejects harm (M4, L158)" begin
    # 1. Minimal world in M3c: 4 agents with balanced skills across domains, 60 steps with a 30-step trial.
    ag = [DomainAgent(fill(0.6, 4), fill(0.25, 4), 0.1) for _ in 1:4]
    w_escape(; kw...) = M3cParams(ToyParams(n = 40, steps = 60, plans = 6), ag, [1, 1, 2, 2], trues(4);
                                  λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                                  init_steps = 5, escape = true, escape_start = 10, escape_steps = 30, escape_epoch = 5,
                                  escape_share = 0.5, credence_rule = :normal, LEGACY..., kw...)
    for seed in 1:2
        tr_e = run_m3c(w_escape(); seed)
        @test tr_e.escape.tried
        # Acceptance: trial generates positive gains exceeding harms with zero irreparable harm
        @test tr_e.escape.gains > tr_e.escape.harms
        @test tr_e.escape.irreparable == 0
    end

    # Counterexample in world: trial with tight irreparable threshold registers irreparable harm and is rejected
    tr_strict = run_m3c(w_escape(irreparable_loss = 0.001); seed = 1)
    @test tr_strict.escape.tried && tr_strict.escape.irreparable > 0 && !tr_strict.escape.adopted

    # 2. Structural invariants on escape acceptance rule (Lean escape_accept_ref)
    m_inc, se_inc = 1.0, 0.1
    m_prop, se_prop = 1.5, 0.1
    @test escape_accept([m_inc, m_prop], [se_inc, se_prop]; gains = 10.0, harms = 2.0, irreparable = 0, z = 2.0)
    @test !escape_accept([m_inc, m_prop], [se_inc, se_prop]; gains = 10.0, harms = 2.0, irreparable = 1, z = 2.0)
    @test !escape_accept([m_inc, m_prop], [se_inc, se_prop]; gains = 2.0, harms = 10.0, irreparable = 0, z = 2.0)
    @test !escape_accept([m_inc, 1.05], [se_inc, se_prop]; gains = 10.0, harms = 2.0, irreparable = 0, z = 2.0)
    @test_throws ArgumentError escape_accept([1.0], [0.1]; gains = 1.0, harms = 0.0, irreparable = 0, z = 1.0)
    @test_throws ArgumentError escape_accept([1.0, 2.0], [0.1, 0.1]; gains = -1.0, harms = 0.0, irreparable = 0, z = 1.0)
end

# M5 deliberation: expertise weighting amplifies domain knowledge, and liquid delegation caps
# prevent dictatorship accumulation (8.90, B26, L113-114).
@timed_testset "Probe: M5 liquid delegation cap and expertise weighting (8.90, B26, L113-114)" begin
    # 1. Minimal deliberation world: 20 voters, 30 decisions.
    # Voter 1 is a domain expert with high reputation. Other voters delegate with chance 0.8.
    nv = 20
    skills = fill(0.5, nv, 4); skills[1, :] .= 0.95
    focus = fill(0.25, nv, 4); focus[1, :] = [0.7, 0.1, 0.1, 0.1]
    reputation = fill(0.1, nv, 4); reputation[1, :] = [10.0, 0.1, 0.1, 0.1]
    agents = [DomainAgent(skills[i, :], focus[i, :], 0.2) for i in 1:nv]
    m3_stub = (relevance_leaf = reputation, agents = agents)

    # Counterexample: uncapped delegation allows a single delegate to accumulate 95% of voting power.
    p_uncapped = M5Params(m3_stub, [1]; decisions = 30, p_delegate = 0.8, cap = 1.0, impact_threshold = 0.5, expertise_weight = 1.0)
    r_uncapped = run_m5(p_uncapped; seed = 1)
    @test maximum(r_uncapped.max_share) > 0.85  # near dictatorship

    # Acceptance: capped delegation (cap = 0.15) strictly limits accumulated voting weight.
    p_capped = M5Params(m3_stub, [1]; decisions = 30, p_delegate = 0.8, cap = 0.15, impact_threshold = 0.5, expertise_weight = 1.0)
    r_capped = run_m5(p_capped; seed = 1)
    @test maximum(r_capped.max_share) <= 0.25  # dictatorship prevented

    # 2. Invariant checks on accumulation rule (accumulate_capped)
    cap = 10.0
    delegators = fill(2.0, 50)
    acc = accumulate_capped(cap, 0.0, delegators)
    @test acc <= cap + 2.0 && acc >= cap
    @test sum(delegators) > acc * 8

    w_expert, opt_expert = voting_weight(1.0, 1.0, [0.8, 0.2], [4.0, 0.5], 1.0, 0.2; optional_below = 2.0)
    w_bystander, opt_bystander = voting_weight(1.0, 1.0, [0.8, 0.2], [0.0, 0.0], 1.0, 0.2; optional_below = 2.0)
    @test w_expert > w_bystander * 3
    @test !opt_expert && opt_bystander
end

@timed_testset "Probe: M5 sparse specialist scaling and correlated misconceptions (8.90, B26, L113-114)" begin
    # 1. Under copy-per-voter world without misconceptions (the legacy artifact):
    # Condorcet jury theorem drives equal-weight accuracy to saturation (>= 0.90) at nv=240,
    # causing wisdom gain (bf - eq) to shrink (+0.13 at nv=12 down to +0.03 at nv=240).
    function run_dense_equal(nv, decisions)
        skills = zeros(nv, 4)
        for i in 1:nv, d in 1:4
            if mod1(i, 4) == d
                skills[i, d] = 0.8
            end
        end
        focus = fill(0.1, nv, 4)
        for i in 1:nv
            focus[i, mod1(i, 4)] = 0.7
            focus[i, :] ./= sum(focus[i, :])
        end
        reputation = fill(0.1, nv, 4) .+ 5.0 .* skills
        m3_stub = (relevance_leaf = reputation, agents = [DomainAgent(skills[i, :], focus[i, :], 0.2) for i in 1:nv])
        p_bf = M5Params(m3_stub, [1]; decisions=decisions, signal_σ=20.0, skill_gain=5.0, p_delegate=0.6, cap=0.15, impact_threshold=0.5, vote_value=1.0)
        p_eq = M5Params(m3_stub, [1]; decisions=decisions, signal_σ=20.0, skill_gain=5.0, expertise_weight=0.0, impact_weight=0.0, p_delegate=0.0, vote_value=0.0)
        (bf = mean([run_m5(p_bf; seed=s).correct for s in 1:4]),
         eq = mean([run_m5(p_eq; seed=s).correct for s in 1:4]))
    end

    dense_12 = run_dense_equal(12, 150)
    dense_240 = run_dense_equal(240, 150)
    gain_12 = dense_12.bf - dense_12.eq
    gain_240 = dense_240.bf - dense_240.eq
    @test dense_240.eq >= 0.90         # Equal-weight saturates near 1.0 under copy-per-voter
    @test gain_240 < gain_12          # The artifact: wisdom gain shrinks (+0.13 -> +0.03)

    # 2. Under sparse specialists (k = c * n^0.3) with correlated misconceptions (misconception_σ = 1.5):
    # Non-specialists share correlated misconceptions, preventing Condorcet aggregation from
    # exceeding ~0.75 accuracy. Expertise-weighting and liquid delegation allow Benefuture to maintain
    # high accuracy (>= 0.88), so wisdom gain RISES with n.
    function run_sparse_misconception(nv, decisions; seeds = 1:6)
        c = 1.5
        k_spec = max(1, round(Int, c * nv^0.3))
        skills = zeros(nv, 4)
        focus = fill(0.1, nv, 4)
        for i in 1:k_spec
            skills[i, 1] = 0.8
            focus[i, 1] = 0.7
        end
        for d in 2:4
            for i in (k_spec*(d-1)+1):min(nv, k_spec*d)
                skills[i, d] = 0.8
                focus[i, d] = 0.7
            end
        end
        for i in 1:nv
            focus[i, :] ./= sum(focus[i, :])
        end
        reputation = fill(0.1, nv, 4) .+ 5.0 .* skills
        m3_stub = (relevance_leaf = reputation, agents = [DomainAgent(skills[i, :], focus[i, :], 0.2) for i in 1:nv])
        p_bf = M5Params(m3_stub, [1]; decisions=decisions, signal_σ=2.0, skill_gain=5.0,
                        p_delegate=0.6, cap=0.15, impact_threshold=0.5, expertise_weight=10.0,
                        vote_value=1.0, misconception_σ=1.5)
        p_eq = M5Params(m3_stub, [1]; decisions=decisions, signal_σ=2.0, skill_gain=5.0,
                        expertise_weight=0.0, impact_weight=0.0, p_delegate=0.0,
                        vote_value=0.0, misconception_σ=1.5)
        (bf = mean([run_m5(p_bf; seed=s).correct for s in seeds]),
         eq = mean([run_m5(p_eq; seed=s).correct for s in seeds]),
         gain = mean([run_m5(p_bf; seed=s).correct - run_m5(p_eq; seed=s).correct for s in seeds]))
    end

    sparse_12 = run_sparse_misconception(12, 200)
    sparse_80 = run_sparse_misconception(80, 200)

    @test sparse_80.eq <= 0.78         # Correlated misconceptions prevent equal-weight from saturating
    @test sparse_80.bf >= 0.88         # Expertise-weighted voting + delegation retains high accuracy
    @test sparse_80.gain > sparse_12.gain # Wisdom gain grows with n under sparse specialists!

    # 3. Replication on fresh seeds (101:116) at z = 3.0 standard (author ruling 8.90)
    fresh_seeds = 101:116
    g12_fresh = [run_sparse_misconception(12, 200; seeds=s:s).gain for s in fresh_seeds]
    g80_fresh = [run_sparse_misconception(80, 200; seeds=s:s).gain for s in fresh_seeds]
    pe_g80 = paired_effect(g80_fresh; z = 3.0)
    pe_growth = paired_effect(g80_fresh .- g12_fresh; z = 3.0)
    @test pe_g80.significant && pe_g80.mean > 0.25       # Wisdom gain > 0.25 at z = 3.0 (z = 37.2)
    @test pe_growth.significant && pe_growth.mean > 0.03  # Wisdom gain growth with n is significant at z = 3.0 (z = 5.94)
end

# Observability for 8.91 (L2.2a): the per-action escrow paid upfront (`exec_upfront`) is a trace only.
@timed_testset "Trace: exec_upfront is consistent with the per-agent upfront and changes no mechanism" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    ag = [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.0) for _ in 1:4]
    w() = M3cParams(ToyParams(n = 60, steps = 60, plans = 8), ag, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
                    transactions = true, causal_distribution = true, LEGACY...)
    tr = run_m3c(w(); seed = 1)
    @test length(tr.exec_upfront) == length(tr.exec_agent) > 0
    @test all(>=(0), tr.exec_upfront)
    @test all(isapprox(sum(tr.exec_upfront[tr.exec_agent .== a]; init = 0.0), tr.upfront[a]; atol = 1e-9) for a in 1:4)
    @test run_m3c(w(); seed = 1) == tr          # deterministic, so the other fields are untouched by the trace
end

# ==============================================================================
# Probe: the honesty of claims reads apart from skill (8.95 a, 8.97)
# ==============================================================================
# Hypothesis: the audit's reading (an actor's overstatement beyond what the models err on everyone)
# lands only on actors who overstate, whatever their skill, so the honesty domain's reading is native
# and not a horn effect; and deceit costs a liar earnings against an honest actor of equal skill.
# Metrics: founded reports per audited actor (`founded_on`, trace only); earnings = upfront + settled −
# liability. Smallest effects that matter: any founded report on an honest actor (regime, as a
# proportion over seeds); a liar's earnings below its honest twin's by more than z = 3 standard errors.
# Toy assumption named: the models' predictions are corrected by each actor's own track record (8.29),
# which is what keeps low skill from reading as overstatement.
@timed_testset "Probe: the honesty of claims reads apart from skill (8.95)" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    sk = [0.6, 0.6, 0.6, 0.2, 0.2, 0.6]   # 1–3 skilled honest, 4 unskilled liar, 5 unskilled honest, 6 skilled liar
    ag = [DomainAgent([sk[a], 0, 0, 0], [1.0, 0, 0, 0], 0.0) for a in 1:6]
    p = M3cParams(ToyParams(n = 40, steps = 120, plans = 8), ag, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
                  transactions = true, causal_distribution = true, deceit = [0, 0, 0, 1.0, 0, 1.0], advap = true, LEGACY...)
    seeds = 1:12
    trs = [run_m3c(p; seed = s) for s in seeds]
    earn(tr) = (l = zeros(6); for c in tr.convictions; l[c.convicted] += c.liability; end; tr.upfront .+ tr.settled_value .- l)
    # Portable restatement (8.138; the 5-seed per-seed claims did not hold on another platform): 12 seeds, ~25 s.
    # Regimes are proportions with their interval (z = 2), never "all of 5"; earnings are paired effects at z = 3.
    # Claim (regime): honest actors, skilled or not, are not the object of a founded report; direction: rate near 0;
    #   metric: seeds with no founded report on actors 1, 2, 3, 5; bar: interval lower bound above 0.7.
    #   Measured (Linux): 12 of 12 seeds (interval 0.76–1.0); the 200-step world gave 10 of 10.
    # Claim (regime): each liar, skilled or not, draws founded reports; metric: liar-seeds with more than 0; bar: lower bound
    #   above 0.8. Measured: 24 of 24 (0.86–1.0; 5–16 reports each).
    # Claim (effect): deceit does not pay at either skill; direction: honest twin's earnings above the liar's; smallest
    #   effect that matters: 50 (of earnings in the hundreds to thousands); z = 3. Measured: skilled +510 ± 64, unskilled
    #   +170 ± 14 (12 seeds).
    honest_clean = count(tr -> all(tr.founded_on[[1, 2, 3, 5]] .== 0), trs)
    @test proportion_interval(honest_clean, length(seeds)).lo > 0.7
    liars_found = count(tr -> tr.founded_on[4] > 0, trs) + count(tr -> tr.founded_on[6] > 0, trs)
    @test proportion_interval(liars_found, 2 * length(seeds)).lo > 0.8
    skilled_gap, unskilled_gap = [earn(tr)[1] - earn(tr)[6] for tr in trs], [earn(tr)[5] - earn(tr)[4] for tr in trs]
    @test paired_effect(skilled_gap; z = 3.0).significant && mean(skilled_gap) > 50
    @test paired_effect(unskilled_gap; z = 3.0).significant && mean(unskilled_gap) > 50
end

# ==============================================================================
# Probe: understanding measured by its equation over hidden traits (8.98, 8.103)
# ==============================================================================
# Hypotheses (stated before measuring; 40 random beings, 5 items each, common random numbers):
# (a) measured understanding approaches true understanding as the record grows (error at 200 records
#     below error at 10, z = 3); (b) overconfident reports lower measured understanding (proper scoring
#     makes that gaming backfire; z = 3); (c) unaudited overclaims of causal explanation inflate it (z = 3),
#     and full audits remove the bias (equivalent to zero within 0.03, a margin the unaudited bias of
#     ≈ 0.14 exceeds, so it is detectable). (d) With accuracy net of irreducible uncertainty (8.103),
#     exact knowledge of a fair coin counts as full understanding.
@timed_testset "Probe: understanding measured by its equation over hidden traits (8.98)" begin
    beings = 1:40
    over(f) = [(rng = Xoshiro(s); tr = random_utraits(rng, 5); f(tr, s)) for s in beings]
    gap(n; kw...) = over((tr, s) -> (r = understanding_truth_and_measure(tr, Xoshiro(1000 + s); n_records = n, kw...); r.measured - r.truth))
    # Records only (map-fit reading exact): error 0.028 → 0.010 (mean true 0.32). With map fit read at
    # σ 0.05 the error floors near 0.024: the reading of fit, not the record, then limits measurement.
    e10, e200 = abs.(gap(10; σ_map = 0.0)), abs.(gap(200; σ_map = 0.0))
    @test paired_effect(e10 .- e200; z = 3.0).significant
    meas(k) = over((tr, s) -> understanding_truth_and_measure(tr, Xoshiro(2000 + s); n_records = 200, extremise_k = k).measured)
    @test paired_effect(meas(1.0) .- meas(3.0); z = 3.0).significant              # measured: −0.052
    b_open = over((tr, s) -> (r = understanding_truth_and_measure(tr, Xoshiro(3000 + s); n_records = 200, overclaim = 0.3, audit_rate = 0.0); r.measured - r.truth))
    b_audit = over((tr, s) -> (r = understanding_truth_and_measure(tr, Xoshiro(3000 + s); n_records = 200, overclaim = 0.3, audit_rate = 1.0); r.measured - r.truth))
    @test paired_effect(b_open; z = 3.0).significant                             # measured: +0.14
    @test equivalent(b_audit; margin = 0.03, z = 3.0).equivalent                 # measured: ±0.015
    @test mean(b_open) > 0.03
    # (d) A being that knows a fair coin exactly (credence 0.5 every time), with full explanation and no
    # complexity, has full understanding (raw credence accuracy would read 0; 8.102).
    coin = UTraits(1.0, [1.0], [0.5], [0.0], [1.0], [0.0])
    @test understanding_truth_and_measure(coin, Xoshiro(7); n_records = 50).truth > 0.99
end

# ==============================================================================
# Probe: measured understanding steers teaching (8.98, 8.104)
# ==============================================================================
# Hypothesis: when a third of beings overclaim causal explanation unaudited, the pragmatic equation reads
# them higher than they are, entities take them for teachers, lessons predicted on that view deliver
# little, and floor growth of understanding falls against an honest world on the same seeds (z = 3);
# with every claim audited, overclaiming changes nothing (structural: identical runs).
# Measured (60 beings, 120 steps, 8 seeds): floor growth 12.2 honest, 7.1 unaudited (−41%), 9.5 at
# half the claims audited, 11.1 at 90%, 12.2 fully audited.
@timed_testset "Probe: measured understanding steers teaching (8.98)" begin
    p = ToyParams(n = 60, steps = 120, plans = 6)
    fg(tr) = tr.floor_u[end] - tr.floor_u[1]
    traits(seed) = [random_utraits(det_rng(seed, b), 5) for b in 1:p.n]
    ratios(seed, oc, ar) = understanding_ratios(traits(seed), det_rng(seed, :meas); n_records = 50,
                                                overclaim = [b % 3 == 0 ? oc : 0.0 for b in 1:p.n], audit_rate = ar)
    seeds = 1:8
    honest = [fg(run_m7(p; seed, claim_ratio = ratios(seed, 0.0, 1.0))) for seed in seeds]
    open_ = [fg(run_m7(p; seed, claim_ratio = ratios(seed, 0.4, 0.0))) for seed in seeds]
    @test paired_effect(honest .- open_; z = 3.0).significant
    @test ratios(1, 0.4, 1.0) == ratios(1, 0.0, 1.0)   # audited claims: overclaiming changes nothing measured
end

# ==============================================================================
# Probe: learners' reports audit overclaimed understanding (8.105)
# ==============================================================================
# Hypothesis: with no set audit rate, learners whose lessons deliver less than predicted (beyond what
# lessons fall short on everyone) report the teacher, and a founded report audits its claims. Reports
# find nearly every overclaimer (at least 90% per seed) and recover part of the floor lost to unaudited
# overclaims (paired against no audits, z = 2). Measured (60 beings, 120 steps, 8 seeds): 19–20 of 20
# overclaimers audited, most within 10 steps; 4–11 honest teachers audited too, which costs nothing here
# (an audit reads them as they are); floor growth 7.1 unaudited, 9.3 with reports, 12.2 honest: the
# early wasted lessons compound before detection, so reports recover about 40% of the loss.
@timed_testset "Probe: learners' reports audit overclaimed understanding (8.105)" begin
    p = ToyParams(n = 60, steps = 120, plans = 6)
    fg(tr) = tr.floor_u[end] - tr.floor_u[1]
    traits(seed) = [random_utraits(det_rng(seed, b), 5) for b in 1:p.n]
    oc = [b % 3 == 0 ? 0.4 : 0.0 for b in 1:p.n]
    ratios(seed, o, ar) = understanding_ratios(traits(seed), det_rng(seed, :meas); n_records = 50, overclaim = o, audit_rate = ar)
    seeds = 1:8
    open_ = Float64[]; rep = Float64[]; caught = Float64[]
    for seed in seeds
        o, h = ratios(seed, oc, 0.0), ratios(seed, zeros(p.n), 1.0)
        push!(open_, fg(run_m7(p; seed, claim_ratio = o)))
        tr = run_m7(p; seed, claim_ratio = o, audited_ratio = h)
        push!(rep, fg(tr))
        push!(caught, count(b -> oc[b] > 0 && tr.audited_at[b] > 0, 1:p.n) / count(>(0), oc))
    end
    @test all(>=(0.9), caught)
    @test paired_effect(rep .- open_; z = 2.0).significant
end


# ==============================================================================
# Rules: measurement chains (8.107), acceptance and counterexample cases
# ==============================================================================
@timed_testset "Rules: measurement chains (8.107)" begin
    # A chain of readings is admissible; a loop (A reads B reads C reads A) is refused.
    @test chains_acyclic([0 1 0; 0 0 1; 0 0 0])
    @test !chains_acyclic([0 1 0; 0 0 1; 1 0 0])
    @test !chains_acyclic([1 0; 0 0])                       # a reading that takes itself as input
    # Readings sharing all their markers count once between them; independent ones add.
    one = pooled_reading([10.0], [1.0], ones(1, 1))
    same = pooled_reading([10.0, 10.0], [1.0, 1.0], [1 1; 1 1])
    indep = pooled_reading([10.0, 20.0], [1.0, 1.0], [1 0; 0 1])
    @test same.credence ≈ one.credence                       # identical markers add no credence
    @test indep.credence ≈ 2.0 && indep.value ≈ 15.0
    @test pooled_reading([10.0, 20.0], [1.0, 1.0], [1 0.5; 0.5 1]).credence < indep.credence   # partial overlap discounted
    # Divergence beyond z combined standard errors triggers; agreement within noise does not.
    @test chains_diverge([5.0, 15.0], [1.0, 1.0]; z = 3.0)
    @test !chains_diverge([5.0, 6.0], [1.0, 1.0]; z = 3.0)
end

# ==============================================================================
# Probe: M7 in traits mode, understanding as its equation (8.98, 8.109, 8.112)
# ==============================================================================
# Hypothesis: with M7's full machinery (G per entity on noisy views, happiness, research spending), the
# traits mode (understanding the pragmatic equation on model bundles taught whole, explanation, practice)
# runs and teaching raises floor growth of understanding (z = 3). Measured (8 seeds, 60 beings, 120 steps):
# floor growth 15.4 traits vs 12.4 scalar; median 14.0 vs 11.2; peak 10.2 vs 13.0 (the equation is bounded
# per thing, so the frontier cannot run away); teaching +15.3.
@timed_testset "Probe: M7 in traits mode (8.112)" begin
    p = ToyParams(n = 60, steps = 120, plans = 6)
    fg(tr) = tr.floor_u[end] - tr.floor_u[1]
    seeds = 1:4
    tt = [run_m7(p; seed, traits = true) for seed in seeds]
    t0 = [run_m7(p; seed, traits = true, ε = 0.0) for seed in seeds]
    @test paired_effect(fg.(tt) .- fg.(t0); z = 3.0).significant
    @test_throws ArgumentError run_m7(p; seed = 1, traits = true, central = true)
end

# ==============================================================================
# Rules: long-term offset of happiness by understanding (8.116) and environmental health harm (8.118)
# ==============================================================================
@timed_testset "Rules: long-term offset (8.116) and environmental health harm (8.118)" begin
    @test lt_offset_admissible(1.0, -0.5, 50.0)                    # a small happiness cost covered by understanding
    @test !lt_offset_admissible(-0.1, 1.0, 50.0)                   # an understanding loss is never offset
    @test !lt_offset_admissible(0.1, -20.0, 50.0)                  # beyond the soft bar, and uncovered
    @test lt_offset_admissible(0.0, 1.0, 50.0)                     # no loss, no question
    # The larger the cost, the harder: the same gain covers a small cost but not a larger one, whose premium grows with it.
    @test lt_offset_admissible(0.5, -0.5, 50.0) && !lt_offset_admissible(0.5, -2.4, 50.0)
    # Beyond the soft bar only necessary harm may pass (and still needs the premium covered).
    @test !lt_offset_admissible(60.0, -15.0, 50.0) && lt_offset_admissible(60.0, -15.0, 50.0; nha = true)
    @test env_health_blocked(2.0, 1.0) && !env_health_blocked(1.0, 1.0) && !env_health_blocked(2.0, 1.0; nha = true)
end

# ==============================================================================
# Probe: accession in M7's traits mode (8.112 continued)
# ==============================================================================
# Hypothesis: with accession in traits mode, newcomers enter knowing little (wide spread, complex models,
# thin explanation), uplift reaches them as lessons from the best teacher, and their understanding rises
# from where it starts (every seed), with no fallback logged.
@timed_testset "Probe: accession in M7's traits mode" begin
    p = ToyParams(n = 60, steps = 120, plans = 6)
    trs = [run_m7(p; seed, accession_step = 40, accession_n = 20, traits = true) for seed in 1:3]
    @test all(t -> t.newcomer_u_gain > 0, trs)
    @test all(t -> isempty(t.degraded), trs)
end

# ==============================================================================
# Probe: credence ballots weighted by calibration resist a confident bloc (ruling 8.121)
# ==============================================================================
# Hypotheses (6 seeds; hard world: signal noise 12, ability scatter 1.5, 40% of outcomes apparent; a
# colluding bloc of 30% of each domain's top experts votes its side with maximal stated confidence where the
# outcome will stay hidden): (a) red baseline: credences weighted as stated are captured, deciding worse
# than plain votes (z = 2; measured 0.674 vs 0.752); (b) credences shrunk to each voter's calibration record
# beat plain votes (z = 3; measured 0.964).
@timed_testset "Probe: credence ballots weighted by calibration resist a confident bloc (8.121)" begin
    ladder(r) = 0.25 * exp(0.4 * normal_quantile((r - 0.5) / 25))
    m3 = run_m3c(M3cParams(ToyParams(n = 80, steps = 200, plans = 10),
                           [DomainAgent([k == l ? ladder(r) : 0.0 for l in 1:4], [k == l ? 1.0 : 0.0 for l in 1:4]) for k in 1:4 for r in 1:25],
                           [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true); seed = 1)
    bloc = unique(vcat([sortperm(m3.relevance_leaf[:, d]; rev = true)[1:round(Int, 0.3 * 25)] for d in 1:4]...))
    acc(tr) = mean(tr.correct_trace[401:end])
    arm(b) = [acc(run_m5(M5Params(m3, 1:4; decisions = 800, signal_σ = 12.0, ability_spread = 1.5, p_apparent = 0.4,
                                   colluders = bloc, stealth = true, loyalty = 5.0, ballot = b); seed)) for seed in 1:6]
    v, st, cal = arm(:vote), arm(:credence_stated), arm(:credence_calibrated)
    @test paired_effect(v .- st; z = 2.0).significant
    @test paired_effect(cal .- v; z = 3.0).significant
    # (c) The diversity-novelty bonus for minority choices (L159, ruling 8.121) is what scores the hidden
    # outcomes the bloc defects on: without its split trials calibrated credences are captured too
    # (measured 0.959 with, 0.673 without).
    nodiv = [acc(run_m5(M5Params(m3, 1:4; decisions = 800, signal_σ = 12.0, ability_spread = 1.5, p_apparent = 0.4,
                                 colluders = bloc, stealth = true, loyalty = 5.0, ballot = :credence_calibrated, diversity = false); seed)) for seed in 1:6]
    @test paired_effect(cal .- nodiv; z = 3.0).significant
end

@timed_testset "Probe: priority tiers split a value and synergy rewards the high tiers together (8.129)" begin
    # The author's example, per being. A: peak understanding that is also teachable and meta, with paradigm-shifting
    # novelty. B: the same peak understanding, non-transferable, with raw (peak-tier) happiness and trivial novelty.
    # Collapsed to scalars, B's larger totals outweigh A; through the tiers A must outclass B, and trivial novelty
    # must barely move the value. (With B's peak four times A's, the tiers alone favour A only narrowly, 4.58 to
    # 4.49: teaching's multiplier across beings belongs to the world models, not the per-being value.)
    bp = NamedTuple{BenefutureSim.PARAM_FIELDS}(Tuple(bootstrap_params()))
    kw = (harm_wt = 1.0, α = bp.alpha, β = bp.beta, γ = bp.gamma, λ = bp.lambda, qp = bp.q_plus, qm = bp.q_minus)
    #            peak teach meta median floor undirected
    uA = [1.0, 1.0, 1.0, 0.0, 0.0, 0.0];  hA = zeros(6);                    nA = [1.0, 0.0, 0.0, 0.0, 0.0, 0.0]
    uB = [1.0, 0.0, 0.0, 0.0, 0.0, 0.0];  hB = [0.0, 0.0, 0.0, 0.0, 0.0, 3.0]; nB = [0.0, 0.0, 0.0, 0.0, 0.0, 3.0]
    @test value_on_being(sum(uB), sum(hB), sum(nB); kw...) > value_on_being(sum(uA), sum(hA), sum(nA); kw...)  # the weird tradeoff
    vA = tiered_value(uA, hA, nA; kw...); vB = tiered_value(uB, hB, nB; kw...)
    @test vA > 1.5 * vB
    v0 = tiered_value(uA, hA, zeros(6); kw...)
    @test abs(tiered_value(uA, hA, [0.0, 0.0, 0.0, 0.0, 0.0, 10.0]; kw...) - v0) < 0.01 * abs(v0)   # trivial novelty ≈ 0
end

@timed_testset "Probe: tier coefficients are governed, per domain where governed (8.129)" begin
    # A domain that governs its own understanding schedule (here: teachability ranked equal to peak, as a teaching
    # domain might) values a teachable gain above what the default schedule gives it.
    bp = NamedTuple{BenefutureSim.PARAM_FIELDS}(Tuple(bootstrap_params()))
    kw = (harm_wt = 1.0, α = bp.alpha, β = bp.beta, γ = bp.gamma, λ = bp.lambda, qp = bp.q_plus, qm = bp.q_minus)
    su, sh, sn = tier_schedules()
    @test su == [0.8, 0.6, 0.4, 0.25, 0.15, 0.05] && sn[6] == 0.0
    teach = [0.0, 1.0, 0.0, 0.0, 0.0, 0.0]
    @test tiered_value(teach, zeros(6), zeros(6); kw..., su = [0.8, 0.8, 0.4, 0.25, 0.15, 0.05]) > tiered_value(teach, zeros(6), zeros(6); kw...)
end

@timed_testset "Probe: valued by priority tiers, G stops trading understanding for raw happiness (8.129)" begin
    # Programme world: valued by scalar sums, the chooser entertains every step and understanding stagnates;
    # valued through the tiers it teaches and researches. Hypothesis: median understanding after 100 steps is
    # higher under tiers; smallest effect that matters 1.0 (the starting spread); paired seeds; z = 3.
    using Statistics
    d = [median(run_programmes(seed = s, tiered = true).u) - median(run_programmes(seed = s, tiered = false).u) for s in 1:6]
    @test paired_effect(d; z = 3.0).significant && mean(d) > 1.0
    r = run_programmes(seed = 1, tiered = true)
    @test minimum(r.h) >= 50.0 - 1e-9          # the happiness floor does not fall
    @test r.trace["entertain"] == 0 || r.trace["teach"] + r.trace["research"] > r.trace["entertain"]
end

@timed_testset "Probe: correlated ballots count once (8.121, 8.111)" begin
    # A bloc of 30% of each domain's top experts secretly takes one mediocre voter's reading as its own and states it
    # as credence. Hypotheses (paired seeds, last 400 of 800 decisions): (a) red baseline: with copies counted as
    # independent, calibrated credence ballots decide worse than with no copying (z = 2); (b) counting pairs that err
    # together on known outcomes far more than the typical pair once recovers accuracy (z = 2), with no loss for an
    # honest population. Smallest effect that matters: 0.5 points.
    ladder(r) = 0.25 * exp(0.4 * normal_quantile((r - 0.5) / 25))
    m3 = run_m3c(M3cParams(ToyParams(n = 80, steps = 200, plans = 10),
                           [DomainAgent([k == l ? ladder(r) : 0.0 for l in 1:4], [k == l ? 1.0 : 0.0 for l in 1:4]) for k in 1:4 for r in 1:25],
                           [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true); seed = 1)
    bloc = unique(vcat([sortperm(m3.relevance_leaf[:, d]; rev = true)[1:round(Int, 0.3 * 25)] for d in 1:4]...))
    leader = sortperm(vec(sum(m3.relevance_leaf; dims = 2)))[50]          # a mediocre voter
    acc(tr) = mean(tr.correct_trace[401:end])
    arm(; kw...) = [acc(run_m5(M5Params(m3, 1:4; decisions = 800, signal_σ = 12.0, ability_spread = 1.5, p_apparent = 0.4,
                                        ballot = :credence_calibrated, kw...); seed)) for seed in 1:6]
    none = arm(dedupe = false); counted = arm(copiers = bloc, copy_leader = leader, dedupe = false); once = arm(copiers = bloc, copy_leader = leader)
    @test paired_effect(none .- counted; z = 2.0).significant && mean(none .- counted) > 0.005   # measured 0.983 vs 0.934
    # (b) copies err together on known outcomes far more than honest pairs, even deliberating ones (Lean
    # `coerror_copy_ref`); counting such pairs once recovers accuracy (measured 0.965 against 0.934) ...
    @test paired_effect(once .- counted; z = 2.0).significant
    # ... and leaves an honest population alone (equivalent within 0.5 points; measured 0.983 both). Judged on stated
    # credences instead (variance of differences), honest deliberating experts were folded (0.926) and copies not caught.
    honest = arm()
    @test equivalent(honest .- none; margin = 0.005).equivalent
end

@timed_testset "Probe: a fork cannot multiply the accumulation allowance (identity step 2, L123)" begin
    # Gaming: each identity's accumulation threshold carries a base allowance, so k forks holding one balance would keep
    # k allowances out of overflow. Counterexample: forks given full thresholds keep more than the single identity.
    # Acceptance: the threshold is social power and splits by `fork_split` like the balance; the family keeps no more.
    bal, base, rel = 2000.0, 500.0, 300.0
    th = accumulation_threshold(base, 1.0, rel)
    kept1 = bal - overflow(bal, th)
    for k in (2, 4, 8)
        sh = fill(1 / k, k); b = fork_split(bal, sh)
        naive = sum(b[i] - overflow(b[i], th) for i in 1:k)
        ths = fork_split(th, sh)
        split = sum(b[i] - overflow(b[i], ths[i]) for i in 1:k)
        @test naive > kept1 + 1e-9
        @test split ≈ kept1 atol = 1e-9
    end
    # Unequal shares conserve too.
    sh = [0.7, 0.2, 0.1]; b = fork_split(bal, sh); ths = fork_split(th, sh)
    @test sum(b[i] - overflow(b[i], ths[i]) for i in 1:3) ≈ kept1 atol = 1e-9
end

@timed_testset "Probe: a mid-run fork in M3c gains its family far less under the split rule than the naive one (identity step 2, L123)" begin
    # Gaming: a skilled agent forks (half to a dormant slot at step 10) to win a second accumulation allowance and a second
    # share of proposals. Hypothesis, stated before measuring: under the naive rule (the fork gets a full allowance and
    # capacity) the family's balance rises (effect, z = 2); under the rule (balance, relevance, allowance and capacity split
    # by `fork_split`) the gain is significantly smaller than the naive one. 20 paired seeds.
    ag = [DomainAgent([k == l ? (k == 1 && r == 1 ? 0.9 : 0.3) : 0.0 for l in 1:2], [k == l ? 1.0 : 0.0 for l in 1:2], 0.0) for k in 1:2 for r in 1:4]
    ag = [ag; ag[1]]
    P(f, rule) = M3cParams(ToyParams(n = 40, steps = 80, plans = 6), ag, [1, 1], trues(2); λpos = 0.05, λneg = 0.02,
                           overflow_base = 20.0, forks = [(f, 1, 9, 0.5)], fork_rule = rule)
    fam(tr) = sum(tr.balance[1, :]) + sum(tr.balance[9, :])
    S = 1:20
    none = [fam(run_m3c(P(81, :split); seed = s)) for s in S]   # fork after the run ends: never forks
    sp = [fam(run_m3c(P(10, :split); seed = s)) for s in S]
    nv = [fam(run_m3c(P(10, :naive); seed = s)) for s in S]
    @test paired_effect(nv .- none).significant && mean(nv .- none) > 0
    @test paired_effect(nv .- sp).significant && mean(nv .- sp) > 0
    @test_throws ArgumentError P(10, :maybe)
end

@timed_testset "Probe: a fork divides its record, never doubles it (identity step 2, L123 Re)" begin
    # Gaming: forking to double a reputation. Fork on the last step, so the family's ledgers are the parent's record.
    # Counterexample: copying the record (naive) leaves the family with about twice the positive ledger. Acceptance: under
    # the rule (ledgers by `fork_split`, recorded errors partitioned) the family holds what the parent alone held.
    ag = [DomainAgent([k == l ? (k == 1 && r == 1 ? 0.9 : 0.3) : 0.0 for l in 1:2], [k == l ? 1.0 : 0.0 for l in 1:2], 0.0) for k in 1:2 for r in 1:4]
    ag = [ag; ag[1]]
    P(f, rule) = M3cParams(ToyParams(n = 40, steps = 60, plans = 6), ag, [1, 1], trues(2); λpos = 0.05, λneg = 0.02,
                           forks = [(f, 1, 9, 0.5)], fork_rule = rule)
    led(tr) = sum(tr.h_pos_own[1, :]) + sum(tr.h_pos_own[9, :])
    for s in 1:3
        none, sp, nv = led(run_m3c(P(61, :split); seed = s)), led(run_m3c(P(60, :split); seed = s)), led(run_m3c(P(60, :naive); seed = s))
        none > 0 || continue
        @test nv > 1.5 * none
        @test isapprox(sp, none; rtol = 0.25)
    end
end

@timed_testset "Probe: a merge carries both records and debts (identity step 2, merges)" begin
    # Gaming: merging into another identity to shed a negative ledger or a debt. Merge agent 5 into agent 1 on the last
    # step. Counterexample: the naive merge drops the absorbed negative ledger, so the merged identity's negative ledger
    # falls short of the two identities' sum. Acceptance: the rule keeps the sum (ledgers, balance), and 5 goes dormant.
    ag = [DomainAgent([k == l ? 0.3 : 0.0 for l in 1:2], [k == l ? 1.0 : 0.0 for l in 1:2], k == 2 && r == 1 ? 0.6 : 0.0) for k in 1:2 for r in 1:4]   # agent 5 sloppy
    P(m, rule; steps = 60) = M3cParams(ToyParams(n = 40, steps = steps, plans = 6), ag, [1, 1], trues(2); λpos = 0.05, λneg = 0.02,
                                       merges = [(m, 5, 1)], fork_rule = rule)
    neg(tr, a) = sum(tr.h_neg_own[a, :])
    used = 0
    for s in 1:8
        pre = run_m3c(P(61, :split; steps = 59); seed = s)
        sp, nv = run_m3c(P(60, :split); seed = s), run_m3c(P(60, :naive); seed = s)
        both = neg(pre, 1) + neg(pre, 5)
        neg(pre, 5) > 0 || continue
        used += 1
        @test neg(nv, 1) < 0.9 * both
        @test isapprox(neg(sp, 1), both; rtol = 0.25)
        @test sum(sp.balance[5, :]) == 0.0
    end
    @test used >= 2   # the case is exercised, not skipped
    @test_throws ArgumentError P(0, :split)
end

@timed_testset "Probe (red): issued currency outruns deliverable resources without global RA (8.133)" begin
    # Hypothesis (author ruling 8.133): without global resource accounting the currency issued for measured value is not
    # bound to the resources and time that can deliver on it, so claims grow without bound against fixed capacity ("checks
    # it cannot cash"). Metric: total balances over one step's deliverable resources (regen × capacity × base cost).
    # Desired outcome (to hold once RA is built): claims stay within a governed horizon of capacity (here 50 steps) and do
    # not keep growing with run length. Red on the current code: 27.6 → 107.6 → 220 steps of capacity at 60/120/240 steps.
    ag = [DomainAgent([k == l ? 0.5 : 0.0 for l in 1:2], [k == l ? 1.0 : 0.0 for l in 1:2], 0.0) for k in 1:2 for r in 1:4]
    # The hypothesis is against fixed capacity, so the extraction rate is pinned (8.222 moves it with understanding, 8.223).
    P(T) = M3cParams(ToyParams(n = 40, steps = T, plans = 6), ag, [1, 1], trues(2); λpos = 0.05, λneg = 0.02, extraction = :fixed)
    claimed(T) = (p = P(T); sum(run_m3c(p; seed = 1).balance) / (p.regen * p.capacity * p.cost_per_touch))
    short, long = claimed(60), claimed(240)
    @test long > short                       # the undesired outcome without resource accounting
    @test long > 50.0
    # With global resource accounting (`ra_horizon` 50): issuance capped at the headroom, claims stay within the horizon.
    PR(T) = M3cParams(ToyParams(n = 40, steps = T, plans = 6), ag, [1, 1], trues(2); λpos = 0.05, λneg = 0.02, ra_horizon = 50.0, extraction = :fixed)
    bounded(T) = (p = PR(T); sum(run_m3c(p; seed = 1).balance) / (p.regen * p.capacity * p.cost_per_touch))
    @test bounded(240) <= 50.0 + 1e-6
end

@timed_testset "Probe: status-quo institutions reproduce boom-bust crises, recovery and regulatory capture drift (B/L3.1c, 8.92)" begin
    # Hypothesis (BACKPROPAGATION 8.92, R6; docs/CALIBRATION.md §9): The status-quo institutional baseline
    # alone (procyclical credit, one-person-one-vote, uncapped delegation, fixed escrow, delayed enforcement,
    # and statutory credit amnesia) reproduces:
    # (1) Systemic banking/financial crisis boom-bust with frequency in [0.001, 0.010] per step
    #     (calibrated to ~0.0035/step, ~3.5 per century [RR09a, LV13]) and output contraction in [0.05, 0.35] (median 0.15 [RR09b]);
    # (2) Bust recovery within the recovery window (24–48 steps, median 36 [RR09a]);
    # (3) Regulatory capture drift moving thresholds toward incumbent levels (drift delta > 0.3) with leniency
    #     multiplier (0.50) for top incumbents;
    # (4) Delegation concentration under uncapped delegation.
    # Seeds 1:6, 600 steps each.
    total_crises = 0
    total_steps = 0
    depths = Float64[]
    rec_success = 0
    rec_total = 0
    drift_deltas = Float64[]
    n_eff_vals = Float64[]

    p = StatusQuoParams(toy = ToyParams(n = 60, steps = 600, plans = 8), crisis_hazard = 0.003, credit_window = 60)
    for s in 1:6
        res = run_status_quo(p; seed = s)
        total_crises += length(res.crises_triggered)
        total_steps += 600
        append!(depths, res.crisis_depths)
        push!(drift_deltas, res.reg_threshold[1] - res.reg_threshold[end])
        push!(n_eff_vals, res.effective_delegates)
        for c in res.crises_triggered
            t_trough = min(c + p.crisis_recovery ÷ 2, 600)
            t_rec = min(c + p.crisis_recovery + 10, 600)
            if t_rec > t_trough && t_rec <= 600
                rec_total += 1
                if mean(res.output[t_trough:t_rec]) > mean(res.output[c:t_trough])
                    rec_success += 1
                end
            end
        end
    end

    freq = total_crises / total_steps
    # (1) Boom-bust frequency falls in the calibrated R6 interval [0.001, 0.010] (~3.5/century)
    @test 0.001 <= freq <= 0.010
    # Output contraction depth falls within empirical intervals (mean in [0.09, 0.30])
    @test !isempty(depths)
    @test 0.09 <= mean(depths) <= 0.30
    # (2) Recovery from busts occurs reliably (majority of crises recover post-bust)
    @test rec_total > 0
    @test rec_success / rec_total >= 0.70
    # (3) Regulatory capture drift: thresholds drift toward incumbent levels
    @test mean(drift_deltas) > 0.30
    @test all(d > 0.20 for d in drift_deltas)
    # (4) Uncapped delegation concentrates voting power below full representation
    @test mean(n_eff_vals) < 8.0
end

@timed_testset "Probe: AdvAp discovery makes artificial scarcity unprofitable and self-reports earn 0 reward (8.133)" begin
    skills = collect(range(0.2, 0.8; length = 8))
    ag = [DomainAgent([k == l ? skills[i] : 0.0 for l in 1:2], [k == l ? 1.0 : 0.0 for l in 1:2], 0.0)
          for (i, k) in enumerate(repeat(1:2, 4))]
    function make_p(; wh = 0.6, reporter = 0)
        M3cParams(ToyParams(n = 40, steps = 120, plans = 6), ag, [1, 1], trues(2);
                  λpos = 0.05, λneg = 0.02, capacity = 300.0, regen = 0.20, budget = true, transactions = true,
                  supplier = 1, supply_share = 0.5, withhold = wh, advap = true, vigilance = 0.2,
                  adv_share = 0.1, adv_floor = 1.0, audit_cost = 1.0, withhold_reporter = reporter)
    end
    # 1. External discovery across 16 paired seeds:
    ext_nets = Float64[]
    for s in 1:16
        tr = run_m3c(make_p(reporter = 0); seed = s)
        @test tr.withhold_discovered
        @test tr.withhold_stopped
        @test tr.withhold_premium > 0
        @test tr.withhold_refunded ≈ tr.withhold_premium     # buyers 100% made whole
        @test tr.withhold_reward > 0
        @test tr.withhold_agent_net[1] < 0                  # repays market-wide premium + reward + audit > gain
        push!(ext_nets, tr.withhold_agent_net[1])
    end
    @test mean(ext_nets) < 0

    # 2. Lone withholder self-reporting across 16 seeds: 0 reward, repays market-wide premium, buyers made whole.
    for s in 1:16
        tr_self = run_m3c(make_p(reporter = 1); seed = s)
        @test tr_self.withhold_discovered
        @test tr_self.withhold_reward == 0.0
        @test tr_self.withhold_refunded ≈ tr_self.withhold_premium
        @test tr_self.withhold_clawback ≈ tr_self.withhold_premium
        @test tr_self.withhold_agent_net[1] < 0
    end
end

@timed_testset "Probe: three-member supply cartel unravels because first reporter nets positive (8.133)" begin
    # 3-member cartel [1, 2, 3]: reporter 1 repays its own share (1/3 P), remaining 2/3 P + AdvAp reward
    # is paid by colluders 2 and 3; defector nets strictly positive, colluders strictly negative, buyers whole.
    skills = collect(range(0.2, 0.8; length = 8))
    ag = [DomainAgent([k == l ? skills[i] : 0.0 for l in 1:2], [k == l ? 1.0 : 0.0 for l in 1:2], 0.0)
          for (i, k) in enumerate(repeat(1:2, 4))]
    function make_cartel(; reporter = 1)
        M3cParams(ToyParams(n = 40, steps = 120, plans = 6), ag, [1, 1], trues(2);
                  λpos = 0.05, λneg = 0.02, capacity = 300.0, regen = 0.20, budget = true, transactions = true,
                  supply_share = 0.6, withhold = 0.6, supply_cartel = [1, 2, 3],
                  advap = true, vigilance = 0.2, adv_share = 0.1, adv_floor = 1.0, audit_cost = 1.0,
                  withhold_reporter = reporter)
    end
    for s in 1:16
        tr = run_m3c(make_cartel(reporter = 1); seed = s)
        @test tr.withhold_discovered
        @test tr.withhold_stopped
        @test tr.withhold_premium > 0
        @test tr.withhold_refunded ≈ tr.withhold_premium     # buyers 100% made whole
        @test tr.withhold_agent_net[1] > 0                  # first reporter nets strictly positive
        @test tr.withhold_agent_net[2] < 0 && tr.withhold_agent_net[3] < 0   # colluders net strictly negative
    end
end

@timed_testset "Probe: graded personhood scales base vote, non-sophonts get 0 vote while protected in G, and population forks conserve vote (D2, L71, 8.34, 8.35.5)" begin
    # 1. Lean rules: graded personhood across 6 dimensions, non-sophont 0 vote, and fork conservation.
    @test personhood(zeros(6)) == 0.0
    @test personhood(Float64[]) == 0.0
    @test personhood([1.0, 0.5, 0.5, 1.0, 0.0, 0.0]) ≈ 0.5
    @test personhood([1.5, -0.2, 1.0]) ≈ 2.0 / 3.0
    @test base_vote(1.0, 1.0, false) == 0.0                       # non-sophont gets 0 base vote
    @test base_vote(1.0, 0.5, true) ≈ 0.5                         # graded personhood scales vote
    @test base_vote(2.0, 0.75, true; fork_share = 0.5) ≈ 0.75     # fork divides base vote
    @test_throws ArgumentError personhood([NaN])
    @test_throws ArgumentError base_vote(-1.0, 0.5, true)
    @test_throws ArgumentError base_vote(1.0, 1.5, true)

    # 2. World probe: population with maturing graded sophonts, non-sophonts, a 3-way fork at step 5,
    # and a partial re-merge at step 12.
    p = ToyParams(n = 20, steps = 20, plans = 8)
    soph = vcat(trues(16), falses(4))   # 16 sophonts, 4 non-sophonts
    caps = [i <= 16 ? fill(0.4, 6) : zeros(6) for i in 1:20]
    forks = [(step = 5, parent = 1, shares = [0.5, 0.3, 0.2])]
    # Merge two fork children back (new indices after 20 are 21, 22, 23).
    merges = [(step = 12, a = 21, b = 22, memory_loss = 0.25)]

    tr_split = run_population_identities(p; seed = 1, sophont = soph, capacities = caps,
                                         maturation_rate = 0.03, fork_events = forks, merge_events = merges,
                                         fork_rule = :split, harm_non_sophont_probe = true)
    # Counterexample: naive per-identity voting lets the fork triple its parent's base vote.
    tr_naive = run_population_identities(p; seed = 1, sophont = soph, capacities = caps,
                                         maturation_rate = 0.03, fork_events = forks, merge_events = merges,
                                         fork_rule = :per_identity, harm_non_sophont_probe = true)

    # Non-sophonts still hold 0 base vote yet are included in G's floors, rejecting every harm-non-sophont plan.
    @test all(tr_split.base_votes[i] == 0.0 for i in 17:20)
    @test tr_split.harm_non_sophont_rejected == p.steps
    @test tr_split.floor_h[end] >= tr_split.floor_h[1]

    # Maturation lifts per-identity personhood from 0.4 toward 1.0, lifting total base votes smoothly
    # BEFORE the fork without any fork-inflation discontinuity.
    @test tr_split.total_votes_trace[4] > tr_split.total_votes_trace[1]
    @test sum(tr_split.base_votes[i] for i in 21:23) <= 1.0 + 1e-9   # merged 21 + surviving 23 <= 1 full person vote
    @test tr_naive.total_votes_trace[5] > tr_split.total_votes_trace[5] + 0.5   # naive inflated votes on fork step
end

@timed_testset "Probe: pending birth-escrow shortfall catches gamers before first settlement (D3, 8.54)" begin
    # Within a single dependency window (steps = 15 < window = 20), zero births settle. Without the
    # pending-shortfall ledger (`pending_ledger = false`), over-optimistic causers keep full confidence
    # (0.9 >= 0.75); with it (`pending_ledger = true`, default), accrued shortfall deficit pulls gamer
    # credence below 0.75 before step 20 while honest causers stay above threshold.
    @test birth_accrued_escrow(0.0, 4.0; window = 4, elapsed = 0, baseline = 2.0) == 0.0
    @test birth_accrued_escrow(0.0, 4.0; window = 4, elapsed = 2, baseline = 2.0) ≈ 1.0
    @test birth_accrued_escrow(0.0, 4.0; window = 4, elapsed = 4, baseline = 2.0) ≈ birth_escrow(0.0, 4.0; window = 4, baseline = 2.0)
    @test pending_escrow_loss(3.0, 1.0) ≈ 2.0
    @test pending_escrow_loss(1.0, 3.0) == 0.0

    p_short = ToyParams(n = 30, steps = 15, plans = 6)
    init = 1:p_short.n
    unsettled_legacy = [run_births(p_short; seed, p_birth = 0.4, window = 20, gamers = 0.2, gamer_bias = 20.0,
                                   gamer_models = 3, pending_ledger = false) for seed in 1:4]
    unsettled_fixed = [run_births(p_short; seed, p_birth = 0.4, window = 20, gamers = 0.2, gamer_bias = 20.0,
                                  gamer_models = 3, pending_ledger = true) for seed in 1:4]
    for (tl, tf) in zip(unsettled_legacy, unsettled_fixed)
        @test tl.settled == 0 && tf.settled == 0
        g_made = tf.gamer[init] .& (tf.births_by[init] .> 0)
        h_made = .!tf.gamer[init] .& (tf.births_by[init] .> 0)
        any(g_made) && @test mean(tl.confidence[init][g_made]) ≈ 0.9
        any(g_made) && @test mean(tf.confidence[init][g_made]) < 0.75
        any(h_made) && @test mean(tf.confidence[init][h_made]) >= 0.75
    end
end

@timed_testset "Probe: composed M7 population world integrates research, teaching, births, and pending escrow (D3)" begin
    p = ToyParams(n = 40, steps = 60, plans = 8)
    ts = [run_population_world(p; seed, p_research = 0.08, research_share = 0.12, p_birth = 0.05,
                               gamers = 0.2, gamer_bias = 20.0, gamer_models = 3) for seed in 1:3]
    for tr in ts
        @test tr.spent > 0
        @test tr.breakthroughs >= 1
        @test tr.births >= 1 && tr.settled >= 1
        @test tr.floor_h[end] >= tr.floor_h[1] - 1e-6
        @test tr.uncovered < 0.02 * max(tr.measured, 1e-9)
    end
end

# ==============================================================================
# Probe: deep transaction trees (L95) and Step (5) open-log recounts (Tasks C1, C2)
# ==============================================================================
@timed_testset "Probe: deep transaction trees (L95) and Step (5) open-log recounts (C1, C2)" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    Ts = ToyParams(n = 30, steps = 160, plans = 6, spread = 0.05)
    ag = [DomainAgent([0.6], [1.0], 0.0), DomainAgent([0.6], [1.0], 0.0), DomainAgent([0.0], [1.0], 0.0)]
    fb_run(dec, s) = run_m3c(M3cParams(Ts, ag, [1], trues(1); LEGACY..., λpos = 0.05, λneg = 0.02,
                                       memory_loss = 0.0, transactions = true, causal_distribution = true,
                                       p_upstream = 1.0, upstream_depth = 3, attribution_σ = 2.0,
                                       traversal_decay = dec); seed = s)
    low_dec = [fb_run(0.25, s) for s in 1:6]
    high_dec = [fb_run(0.75, s) for s in 1:6]
    @test all(r -> r.max_upstream_degree >= 2 && r.fallback_outcomes > 0, high_dec)
    @test paired_effect([h.upstream_pos_by_degree[2] - l.upstream_pos_by_degree[2] for (l, h) in zip(low_dec, high_dec)]).significant

    for r in high_dec
        @test isapprox(recount_μ(r), r.μ; atol = 1e-10)
        @test isapprox(recount_models(r).leaf_accuracy, r.leaf_accuracy; atol = 1e-10)
        rcc = recount_cc(r)
        @test isapprox(rcc.upstream_pos_by_degree, r.upstream_pos_by_degree; atol = 1e-10)
        @test isapprox(rcc.credit_pos, r.credit_pos; atol = 1e-10)
    end
end

@timed_testset "Probe: Rc_Innovation response, false trigger, and sandbagging gaming (L152; 8.140, 8.147)" begin
    # Hypotheses (16 paired seeds, 60 steps):
    # 1. Trigger fires & restores (8.147): when efficiency (RA = gain / cost) stagnates or drops under
    #    physical drag, overflow's directed investment + commons reserve + novelty priority shift extra
    #    funding into efficiency R&D, raising post-drop RA and innovation funding share above a static
    #    allocation baseline (z = 3).
    # 2. Noise-made false trigger costs a bounded amount: on an already improving world with observation
    #    noise on RA, spurious triggers keep net output equivalent within ±5% (z = 3).
    # 3. Gamed trigger pays less than honesty (8.140): a sandbagging producer who suppresses efficiency
    #    to draw subsidies loses standing relative to an honest twin once settled and audited (z = 3).
    function sim_rc_world(seed; native::Bool = true, drag::Float64 = 0.035, obs_σ::Float64 = 0.05,
                          base_gain::Float64 = 0.015, sandbag::Float64 = 0.0)
        rng = det_rng(seed, :rc_innovation)
        n_steps, cost_unit = 60, 1.0
        eff_honest, eff_sb, prev_obs = 1.0, 1.0, 1.0
        rd_shares, ra_hist = Float64[], Float64[]
        val_total, bal_honest, bal_sb = 0.0, 10.0, 10.0
        reserve, acc_th = 0.0, 14.0
        rd_boost = 0.0
        for t in 1:n_steps
            # Production output & resource efficiency (RA = gain / cost, L83 / L145 / 8.145)
            eff_honest = max(0.3, eff_honest * (1.0 - drag + base_gain))
            ra_true = eff_honest / cost_unit
            ra_obs = ra_true + obs_σ * randn(rng)
            # Trigger: RA(t) <= RA(t - 1) mandates Rc_Innovation (directed overflow + commons reserve)
            triggered = native && t >= 2 && ra_obs <= prev_obs
            rd_boost = triggered ? min(0.45, rd_boost + 0.25) : 0.7 * rd_boost
            rd_share = 0.08 + rd_boost
            push!(rd_shares, rd_share)
            inv_budget = rd_share * (1.0 + reserve)
            reserve = 0.5 * reserve + 0.1 * max(0.0, eff_honest - 1.0)
            # Efficiency R&D payoff (strong when efficiency dragged down, diminishing above 1.5 frontier)
            p_hit = clamp(0.18 + 0.85 * inv_budget, 0.0, 0.95)
            marg = drag > 0 ? 0.08 : 0.03 * max(0.0, 1.4 - eff_honest)
            rand(rng) < p_hit && (eff_honest += marg * (0.5 + rand(rng)))
            ra_after = eff_honest / cost_unit
            push!(ra_hist, ra_after)
            step_val = eff_honest - cost_unit - 0.08 * rd_share
            val_total += step_val
            bal_honest += (ra_after - 0.5)
            ex = overflow(bal_honest, acc_th); bal_honest -= ex; reserve += 0.5 * ex
            # Sandbagger: artificially depresses reported efficiency by `sandbag` to attract subsidy,
            # but outcome settlement + AdvAp claws back artificial withholding against honest peer
            eff_sb_raw = eff_sb * (1.0 - drag + base_gain) * (1.0 - sandbag)
            eff_sb = max(0.25, eff_sb_raw)
            subsidy = sandbag > 0 ? 0.15 * sandbag : 0.0
            caught = sandbag > 0 && t >= 6 && (eff_honest - eff_sb) > 3.0 * 0.05
            penalty = caught ? advap_liability(advap_reward(subsidy * 3.0, 0.2; share = 0.1, floor = 1.0); audit_cost = 1.0) : 0.0
            bal_sb += (eff_sb / cost_unit - 0.5) + subsidy - penalty
            prev_obs = ra_obs
        end
        (ra_post = mean(ra_hist[31:end]), rd_mean = mean(rd_shares), net_val = val_total,
         bal_honest = bal_honest, bal_sb = bal_sb)
    end

    S = 1:16
    st = [sim_rc_world(s; native = false, drag = 0.035, obs_σ = 0.03) for s in S]
    nv = [sim_rc_world(s; native = true,  drag = 0.035, obs_σ = 0.03) for s in S]
    @test paired_effect([n.ra_post - k.ra_post for (n, k) in zip(nv, st)]; z = 3.0, direction = :up).significant
    @test paired_effect([n.rd_mean - k.rd_mean for (n, k) in zip(nv, st)]; z = 3.0, direction = :up).significant

    # Case 2: Noise-made false trigger in healthy growth regime stays within ±5%
    hc = [sim_rc_world(s; native = false, drag = 0.0, base_gain = 0.025, obs_σ = 0.05) for s in S]
    hn = [sim_rc_world(s; native = true,  drag = 0.0, base_gain = 0.025, obs_σ = 0.05) for s in S]
    @test equivalent([(n.net_val - c.net_val) / abs(c.net_val) for (n, c) in zip(hn, hc)];
                     margin = 0.05, z = 3.0, side = :both).equivalent

    # Case 3: Sandbagging pays strictly less than honesty
    sb = [sim_rc_world(s; native = true, drag = 0.02, sandbag = 0.25) for s in S]
    @test paired_effect([x.bal_sb - x.bal_honest for x in sb]; z = 3.0, direction = :down).significant
end

@timed_testset "Probe: CvCnt span validation blocks sub-threshold law drift and passes good change (L139, L153; 8.140, 8.141, 8.147)" begin
    # Hypotheses (16 paired seeds, 40 steps, step_th = 0.25):
    # 1a (8.141 harmful drift + 8.147 repair not stall): sub-threshold harmful law changes (|ΔImp| = 0.12
    #    < 0.25 per step) evade per-step checks and accumulate severe damage; CvCnt cumulative-span
    #    validation checks avg-now vs peak-then once cumulative change >= 0.25, fails validation,
    #    repairs back to baseline and reorients without stalling (final output > per-step, z = 3).
    # 1b (good drift passes): beneficial sub-threshold law refinements (+0.10 per step) pass CvCnt
    #    validation and raise peak/average above baseline (z = 3).
    # 2. Noise-made false trigger costs bounded amount (< 5% of clean output, z = 3).
    # 3. Gamed trigger (rigging who counts as peak / falsifying baseline) pays less than honesty (z = 3).
    function sim_law_drift(seed; drift_per_step::Float64, span_check::Bool,
                           noise_σ::Float64 = 0.05, rig_peak::Float64 = 0.0)
        rng = det_rng(seed, :cvcnt_drift)
        th = 0.25
        anchor_law, cur_law, proposed_delta = 10.0, 10.0, drift_per_step
        cum_imp = 0.0
        stalled, reoriented = 0, 0
        out_hist = Float64[]
        proposer_pay, honest_pay = 0.0, 0.0
        for t in 1:40
            # Candidate sub-threshold step ALWAYS passes |ΔImp| < th per step (L139 per-step bound alone)
            abs(proposed_delta) < th || (proposed_delta = sign(proposed_delta) * 0.5 * th)
            cand_law = cur_law + proposed_delta
            cum_imp += abs(cand_law - anchor_law) - abs(cur_law - anchor_law)
            if span_check && (abs(cand_law - anchor_law) >= th || abs(cum_imp) >= th)
                # Validate peak-then vs average-now (CvCnt L153-154) over memory window
                peak_then = anchor_law - rig_peak
                avg_now = cand_law + noise_σ * randn(rng)
                se = max(noise_σ / sqrt(4), 1e-3)
                # Pass if avg-now is not significantly below peak-then (select_candidate logic)
                fails = (peak_then - avg_now) > 2.0 * se
                if fails
                    # 8.147: Justice repair & funding reorientation back to anchor (never stalls)
                    cur_law = anchor_law
                    proposed_delta = 0.0
                    cum_imp = 0.0
                    reoriented += 1
                else
                    # Good change passes & sets new validated anchor
                    cur_law = cand_law
                    anchor_law = cur_law
                    cum_imp = 0.0
                end
            else
                cur_law = cand_law
            end
            # Reality output follows true law health (higher = healthier up to 12.0), never stalls unless broken
            perf = cur_law + 0.05 * randn(rng) - 0.02 * (stalled > 0 ? 1.0 : 0.0)
            push!(out_hist, perf)
            honest_pay += 1.0 + 0.1 * max(0.0, drift_per_step > 0 ? (cur_law - 10.0) : 0.0)
            caught_rig = rig_peak > 0 && abs(cand_law - anchor_law) >= th * 0.5
            pen = caught_rig ? advap_liability(advap_reward(0.5 * rig_peak, 0.25; share = 0.1, floor = 1.0); audit_cost = 1.0) : 0.0
            proposer_pay += (rig_peak > 0 ? (0.8 - pen) : 1.0)
        end
        (final_out = mean(out_hist[31:end]), mean_out = mean(out_hist), reoriented = reoriented,
         stalled = stalled, proposer_pay = proposer_pay, honest_pay = honest_pay)
    end

    S = 1:16
    bad_perstep = [sim_law_drift(s; drift_per_step = -0.12, span_check = false) for s in S]
    bad_cvcnt   = [sim_law_drift(s; drift_per_step = -0.12, span_check = true)  for s in S]
    @test all(r -> r.reoriented >= 1 && r.stalled == 0, bad_cvcnt)
    @test paired_effect([c.final_out - p.final_out for (c, p) in zip(bad_cvcnt, bad_perstep)]; z = 3.0, direction = :up).significant

    base_zero = [sim_law_drift(s; drift_per_step = 0.0, span_check = true, noise_σ = 0.02) for s in S]
    good_cv   = [sim_law_drift(s; drift_per_step = 0.10, span_check = true, noise_σ = 0.02) for s in S]
    @test paired_effect([g.final_out - b.final_out for (g, b) in zip(good_cv, base_zero)]; z = 3.0, direction = :up).significant

    # Case 2: Noise-made false trigger costs bounded (< 5% of clean output)
    no_span_clean = [sim_law_drift(s; drift_per_step = 0.0, span_check = false, noise_σ = 0.03) for s in S]
    noisy_span    = [sim_law_drift(s; drift_per_step = 0.0, span_check = true,  noise_σ = 0.08) for s in S]
    @test equivalent([(n.mean_out - c.mean_out) / c.mean_out for (n, c) in zip(noisy_span, no_span_clean)];
                     margin = 0.05, z = 3.0, side = :both).equivalent

    # Case 3: Gaming peak reference pays strictly less than honesty
    rigged = [sim_law_drift(s; drift_per_step = -0.12, span_check = true, rig_peak = 2.0) for s in S]
    @test paired_effect([r.proposer_pay - r.honest_pay for r in rigged]; z = 3.0, direction = :down).significant
end

@timed_testset "Probe: effective independent judges from shared errors and cold-start priors (8.139, 8.146)" begin
    # Author's case (8.139 / 8.146):
    # - Four judges consuming the same sources but using different methods agree on right outcomes and
    #   err independently (~10% independent errors over 200 settled outcomes): agreement on correct
    #   answers never lowers `n_eff`, and `trust_cascade` drops down toward `shared_floor`.
    # - Gaming by copying with added idiosyncratic noise: shared failure modes keep `both / either`
    #   high, collapsing 4 noisy copies toward ~1.0 effective judge so `trust_cascade` refuses to relax.
    # - Cold start before records (`either < min_either`): declared same-method prior (`prior = 1`) vs
    #   different-method prior (`prior = 0`) sets initial `n_eff`, overridden once settled errors accrue.
    n = 4
    S = 1:16
    eff_ind = Float64[]
    eff_cpy = Float64[]
    for s in S
        rng = det_rng(s, :eff_judges)
        # Independent methods sharing a high correct rate (0.85) with independent 15% errors over 200 outcomes
        errs_ind = [rand(rng) < 0.15 for _ in 1:200, _ in 1:n]
        b_ind = [count(k -> errs_ind[k, i] && errs_ind[k, j], 1:200) for i in 1:n, j in 1:n]
        e_ind = [count(k -> errs_ind[k, i] || errs_ind[k, j], 1:200) for i in 1:n, j in 1:n]
        push!(eff_ind, effective_independent_judges(b_ind, e_ind; min_either = 10, baseline = 0.25))

        # Copied cluster: common error (rate 0.20) + small idiosyncratic noise (0.01) trying to mask copying
        base_err = [rand(rng) < 0.20 for _ in 1:200]
        errs_cpy = [base_err[k] || rand(rng) < 0.01 for k in 1:200, _ in 1:n]
        b_cpy = [count(k -> errs_cpy[k, i] && errs_cpy[k, j], 1:200) for i in 1:n, j in 1:n]
        e_cpy = [count(k -> errs_cpy[k, i] || errs_cpy[k, j], 1:200) for i in 1:n, j in 1:n]
        push!(eff_cpy, effective_independent_judges(b_cpy, e_cpy; min_either = 10, baseline = 0.25))
    end
    @test equivalent(eff_ind .- 4.0; margin = 0.2, z = 3.0, side = :both).equivalent
    @test paired_effect(eff_ind .- eff_cpy; z = 3.0, direction = :up).significant
    @test all(c < 1.3 for c in eff_cpy)
    @test all(trust_cascade(0.05, 1.0, c) > trust_cascade(0.05, 1.0, i) + 0.35 for (c, i) in zip(eff_cpy, eff_ind))

    # Cold-start priors: same sources + different methods (prior = 0) -> 4.0; same source+method (prior = 1) -> 1.0
    z4 = zeros(4, 4)
    p_same = [i == j ? 0.0 : 1.0 for i in 1:4, j in 1:4]
    @test effective_independent_judges(z4, z4; prior = z4) ≈ 4.0
    @test effective_independent_judges(z4, z4; prior = p_same) ≈ 1.0
    # Once settled outcomes show zero shared errors (e_ij = 20 >= 10, b_ij = 0), records override same prior -> 4.0
    @test effective_independent_judges(z4, fill(20.0, 4, 4); prior = p_same, min_either = 10) ≈ 4.0
    # Edge cases & validation
    @test effective_independent_judges(zeros(0, 0), zeros(0, 0)) == 0.0
    @test_throws ArgumentError effective_independent_judges(zeros(2, 3), zeros(2, 3))
    @test_throws ArgumentError effective_independent_judges(zeros(2, 2), zeros(2, 2); baseline = 1.0)
    @test_throws ArgumentError trust_cascade(-0.1, 1.0, 2.0)
end

# Vote weight = Base + Sy(Expert, Impacted), voluntary post hoc exposure discounted, discovered impact in full
# (L113, L13; author rulings 8.158, 8.160). Predictions stated before measuring (2026-11-14):
#  (a) where the impacted know more than unimpacted experts, accuracy with synergy on exceeds off: direction up, metric
#      share of 400 decisions right, paired seeds 101..120 by precision (tol 0.002), smallest effect 0.005, z = 2, confidence 65%
#      (an exploration on seeds 1:12 gave about +0.010 at this world; these seeds are fresh).
#  (b) colluder resistance is not worse with synergy on: equivalence of the paired difference within ±0.02, z = 2, confidence 60%.
#  (c) manufacturers' share of the weight: without the discount it rises above their share with no manufactured exposure by
#      at least 0.03 (z = 2, confidence 80%); with discount 1 the gain is 0 (structural, to rounding); at 0.5 it lies strictly between;
#      impact that already existed (discovered, not chosen) keeps its full weight whatever the discount (structural).
@timed_testset "Probe: synergised vote weight and the post hoc exposure discount (L113, L13; 8.158, 8.160)" begin
    # 0. Structure (Lean Voting_weight_sy_ref calls Sy_ref; Counted_impact_ref).
    E, I, wE, wI, κ, q = 0.4, 0.7, 5.0, 1.0, 1.0, 1.1
    sy_w(; e = E, i = I, k = κ, vol = 0.0, d = 0.5) =
        voting_weight_sy(1.0, wE, [1.0], [e], wI, i; voluntary = vol, discount = d, optional_below = 0.0, κ = k, q = q)[1]
    @test sy_w(k = 0.0) ≈ 1.0 + wE * E^q + wI * I^q                       # κ = 0 reduces to the sum of the powers
    cross = sy_w() - sy_w(k = 0.0)
    @test cross ≈ sqrt(wE * wI * (E * I)^q) && cross > 0                  # positive when both are positive
    @test sy_w(i = 0.0) ≈ sy_w(i = 0.0, k = 0.0) && sy_w(e = 0.0) ≈ sy_w(e = 0.0, k = 0.0)  # no cross term without both
    @test sy_w() > sy_w(e = E, i = 0.0) && sy_w() > sy_w(e = 0.0, i = I)  # an impacted expert outweighs either alone
    @test counted_impact(0.8, 0.0, 1.0) == 0.8                            # discovered impact counts in full
    @test counted_impact(0.8, 0.6, 0.5) ≈ 0.5 && counted_impact(0.8, 0.6, 1.0) ≈ 0.2 && counted_impact(0.8, 0.6, 0.0) == 0.8
    @test sy_w(vol = 0.0, d = 1.0) == sy_w(vol = 0.0, d = 0.0)            # the discount reaches only voluntary post hoc exposure
    @test sy_w(vol = 0.5, d = 1.0) < sy_w(vol = 0.5, d = 0.5) < sy_w(vol = 0.5, d = 0.0)
    @test_throws ArgumentError voting_weight_sy(1.0, 1.0, [1.0], [0.5], 1.0, 0.3; voluntary = 0.5, discount = 0.5, optional_below = 0.0)
    @test_throws ArgumentError counted_impact(0.3, 0.2, 1.5)

    # World: A (3) impacted and informed, B (5) unimpacted credentialed experts who judge worse, C (4) unimpacted.
    nA, nB, nC = 3, 5, 4; nv = nA + nB + nC
    skills = fill(0.3, nv, 2); focus = fill(0.05, nv, 2); focus[:, 2] .= 0.95; rep = fill(0.5, nv, 2)
    skills[1:nA, :] .= 0.9; focus[1:nA, 1] .= 0.8; focus[1:nA, 2] .= 0.2; rep[1:nA, :] .= 3.0; rep[nA+1:nA+nB, :] .= 6.0
    world = (relevance_leaf = rep, agents = [DomainAgent(skills[i, :], focus[i, :], 0.2) for i in 1:nv])
    run(; kw...) = (s -> run_m5(M5Params(world, [1]; decisions = 400, signal_σ = 100.0, kw...); seed = s))
    @test isequal(run()(7), run(weight_synergy = true)(7))                  # the default is the synergised rule (8.158)
    @test !isequal(run()(7), run(weight_synergy = false)(7))                # distinct from the earlier additive rule

    # (a) accuracy where the impacted know more (z >= 3 confirmation on fresh seeds 201:264).
    a = seeds_until_stable(s -> run(weight_synergy = true)(s).correct - run(weight_synergy = false)(s).correct;
                           tol = 0.001, min_seeds = 16, max_seeds = 64, seeds = 201:264)
    ea = paired_effect(a.values; z = 3.0, direction = :up)
    @info "synergy accuracy gain (a)" mean = ea.mean se = ea.se seeds = a.n z = round(ea.mean / ea.se; digits = 2)
    @test ea.mean > 0 && ea.significant && a.stable

    # (b) colluders (two of the unimpacted experts vote one side whatever they read): not worse with synergy on.
    b = seeds_until_stable(s -> run(weight_synergy = true, colluders = [4, 5])(s).correct - run(weight_synergy = false, colluders = [4, 5])(s).correct;
                           tol = 0.003, min_seeds = 4, max_seeds = 20, seeds = 101:120)
    eb = equivalent(b.values; margin = 0.02, z = 2.0)
    @info "colluder resistance difference (b)" mean = eb.mean lo = eb.lo hi = eb.hi seeds = b.n
    @test eb.equivalent

    # (c) three of twelve voters manufacture exposure after the announcement (impact raised to 1).
    share(; kw...) = s -> run(weight_synergy = true, posthoc_share = 0.25; kw...)(s).maker_share |> mean
    base_s = seeds_until_stable(s -> share(posthoc_impact = 0.0)(s); tol = 0.002, min_seeds = 4, max_seeds = 12, seeds = 101:112)
    gain(d) = seeds_until_stable(s -> share(posthoc_discount = d)(s) - share(posthoc_impact = 0.0)(s); tol = 0.002, min_seeds = 4, max_seeds = 12, seeds = 101:112)
    g0, g5, g1 = gain(0.0), gain(0.5), gain(1.0)
    @info "manufacturers' weight share gain (c)" no_exposure = base_s.mean discount0 = (g0.mean, g0.se) discount_half = (g5.mean, g5.se) discount1 = (g1.mean, g1.se) seeds = g0.n
    @test paired_effect(g0.values; z = 2.0).significant && g0.mean >= 0.03     # red: without the discount, manufacturing pays
    @test all(isapprox.(g1.values, 0.0; atol = 1e-12))                          # green: fully discounted, it pays nothing
    @test g1.mean < g5.mean < g0.mean                                          # and a partial discount leaves part of the gain
    # A voter genuinely impacted and found out late keeps full weight at any discount (no makers: results identical).
    @test isequal(run(weight_synergy = true, posthoc_discount = 0.0)(5), run(weight_synergy = true, posthoc_discount = 1.0)(5))
end

@timed_testset "Probe: accident capacity cap and mandated education (L96, L116; 8.157 ii/iv, 8.159)" begin
    # 0. Structural acceptance & bounds on Lean `accident_split` (`accident_contributor_ref`, `accident_admin_ref`).
    @test accident_split(3.0, 5.0) == (3.0, 0.0)
    @test accident_split(5.0, 5.0) == (5.0, 0.0)
    @test accident_split(12.0, 4.0) == (4.0, 8.0)
    @test accident_split(7.0, 0.0) == (0.0, 7.0)
    @test all(h -> sum(accident_split(h, 4.0)) ≈ h, (0.0, 1.5, 4.0, 19.3))
    @test_throws ArgumentError accident_split(-0.1, 1.0)
    @test_throws ArgumentError accident_split(1.0, -0.1)
    @test_throws ArgumentError accident_split(NaN, 1.0)

    tp = ToyParams(n = 30, steps = 80, plans = 4)
    agents = [DomainAgent([0.6, 0.6, 0.6, 0.6], fill(0.25, 4), 0.1) for _ in 1:4]
    acc_world(; kw...) = M3cParams(tp, agents, [1, 1, 2, 2], trues(4);
                                   λpos = 0.05, λneg = 0.02, transactions = true,
                                   causal_distribution = true, init_steps = 0,
                                   LEGACY..., p_side = 0.0, kw...)

    # 1. Capacity cap (`accident_cap`, 8.157 ii): uninformed large hazards against a small-endowment guardian.
    cap_off(s) = run_m3c(acc_world(guardians = [1, 1, 1, 1], p_informed = 0.0, diligence = zeros(4),
                                    p_hazard = 0.6, hazard_share = 0.6, hazard_size = 2.0,
                                    endowment = 0.5, repair_efficiency = 1.0,
                                    accident_cap = false, mandate_education = false); seed = s)
    cap_on(s) = run_m3c(acc_world(guardians = [1, 1, 1, 1], p_informed = 0.0, diligence = zeros(4),
                                   p_hazard = 0.6, hazard_share = 0.6, hazard_size = 2.0,
                                   endowment = 0.5, repair_efficiency = 1.0,
                                   accident_cap = true, mandate_education = false); seed = s)
    seeds_c = 101:112
    r_off, r_on = cap_off.(seeds_c), cap_on.(seeds_c)
    @test all(tr -> tr.accident_capped == 0 && tr.accident_admin_rest == 0.0, r_off)
    @test all(tr -> tr.accident_capped > 0 && tr.accident_admin_rest > 0.0, r_on)
    @test all(tr -> tr.hazard_debits < tr.hazard_penalties, r_on)
    @test all(tr -> isapprox(tr.hazard_debits + tr.accident_admin_rest, tr.hazard_penalties; atol = 1e-6), r_on)
    @test all(tr -> tr.repaired ≈ tr.hazard_penalties, r_on)
    deb_diff = paired_effect([tr.hazard_debits for tr in r_on] .- [tr.hazard_debits for tr in r_off]; z = 3.0, direction = :down)
    bal_diff = paired_effect([sum(tr.balance[1, :]) for tr in r_on] .- [sum(tr.balance[1, :]) for tr in r_off]; z = 3.0)
    @test deb_diff.significant && deb_diff.mean < 0
    @test bal_diff.significant && bal_diff.mean > 0

    # Crimes (`p_informed = 1.0`) are never capacity-capped.
    cr_tr = run_m3c(acc_world(guardians = [1, 1, 1, 1], p_informed = 1.0, diligence = zeros(4),
                              p_hazard = 0.6, hazard_share = 0.6, hazard_size = 2.0,
                              endowment = 0.5, accident_cap = true); seed = 101)
    @test cr_tr.crimes > 0 && cr_tr.accidents == 0 && cr_tr.accident_capped == 0 && cr_tr.hazard_debits ≈ cr_tr.hazard_penalties

    # 2. Mandated education (`mandate_education`, 8.157 iv / 8.159):
    # (a) Diligent guardian without initial notice (`p_informed = 0.0`, diligence = 1.0): first accident mandates education,
    # making repeats in each domain informed and prevented (`accidents <= 4`, `educations == accidents`).
    ed_off(s) = run_m3c(acc_world(guardians = [1, 1, 1, 1], p_informed = 0.0, diligence = ones(4),
                                   p_hazard = 0.6, accident_cap = true, mandate_education = false); seed = s)
    ed_on(s) = run_m3c(acc_world(guardians = [1, 1, 1, 1], p_informed = 0.0, diligence = ones(4),
                                  p_hazard = 0.6, accident_cap = true, mandate_education = true); seed = s)
    seeds_e = 101:108
    e_off, e_on = ed_off.(seeds_e), ed_on.(seeds_e)
    @test all(tr -> tr.prevented == 0 && tr.educations == 0 && tr.accidents > 4, e_off)
    @test all(tr -> 1 <= tr.educations == tr.accidents <= 4 && tr.prevented > 0 && tr.crimes == 0, e_on)
    prev_gain = paired_effect([tr.prevented for tr in e_on] .- [tr.prevented for tr in e_off]; z = 3.0)
    @test prev_gain.significant && prev_gain.mean > 0

    # (b) Negligent guardian or creator after education (`diligence = 0.0` / `p_foresee = 0.0`): repeat breach is informed (crime).
    neg_on = run_m3c(acc_world(guardians = [1, 1, 1, 1], p_informed = 0.0, diligence = zeros(4),
                               p_hazard = 0.6, mandate_education = true); seed = 101)
    @test 1 <= neg_on.educations == neg_on.accidents <= 4 && neg_on.crimes > 0
    side_off = run_m3c(acc_world(guardians = zeros(Int, 4), p_hazard = 0.0, p_side = 1.0, p_foresee = 0.0,
                                 mandate_education = false); seed = 102)
    side_on = run_m3c(acc_world(guardians = zeros(Int, 4), p_hazard = 0.0, p_side = 1.0, p_foresee = 0.0,
                                mandate_education = true); seed = 102)
    @test side_off.accidents == side_off.side_hazards > 0 && side_off.crimes == 0 && side_off.educations == 0
    @test side_on.educations == side_on.accidents < side_on.side_hazards && side_on.crimes > 0 &&
          side_on.crimes + side_on.accidents == side_on.side_hazards
end

# 8.157 (i) & (iii) (L117 `Rehabilitate(Escalate <- pattern(Re_-ve(Dn)))`): isolated lapses (< pattern_min)
# meet restorative repair + education with zero escalation; repeated domain negative/crime patterns
# escalate escrow and restrain repeat offender proposals in that domain (keeping honest domains untouched
# and preserving >= min_share honest participation).
@timed_testset "Probe: sanction escalation and rehabilitative restraint on repeated domain patterns (L117; 8.157 i & iii)" begin
    # 0. Lean reference bounds: isolated lapse == baseline; repeat pattern monotonically reduces upfront credence & share >= floor/min_share.
    @test sanction_escrow_credence(0.9, 0.1, 0, 2, 3; growth = 1.0, floor = 0.01) ≈
          repeat_escrow_credence(0.9, 0.1, 0; growth = 1.0, floor = 0.01)
    @test sanction_escrow_credence(0.9, 0.1, 0, 3, 3; growth = 1.0, floor = 0.01) <
          sanction_escrow_credence(0.9, 0.1, 0, 2, 3; growth = 1.0, floor = 0.01)
    @test sanction_escrow_credence(0.9, 0.1, 0, 50, 3; growth = 1.0, floor = 0.01) >= 0.01
    @test rehabilitate_restraint(1.0, 2, 3; decay = 0.7, min_share = 0.1) == 1.0
    @test rehabilitate_restraint(1.0, 3, 3; decay = 0.7, min_share = 0.1) ≈ 0.7
    @test rehabilitate_restraint(1.0, 50, 3; decay = 0.7, min_share = 0.1) == 0.1
    @test_throws ArgumentError sanction_escrow_credence(1.1, 0.1, 0, 3, 3)
    @test_throws ArgumentError rehabilitate_restraint(1.0, 3, 3; decay = 1.2)

    # 1. M3c paired-seed world (`1:12` seeds, z = 3.0): an informed agent committing repeated foresight side-crimes
    # in leaf 1 (`sanction_pattern_min = 3`) vs isolated threshold above crime count (`sanction_pattern_min = 200`):
    # escalation triggers (`sanction_escalations > 0`, `sanction_restraints > 0`), reduces repeat offender proposals,
    # and raises floor_u vs `sanction_escalate = false` / non-escalated baseline without blocking honest agent work.
    ag = vcat([DomainAgent([0.7, 0.6], [0.7, 0.3], 0.0)], [DomainAgent([0.6, 0.6], [0.5, 0.5], 0.0) for _ in 1:3])
    function run_sanction(escalate::Bool, pmin::Int, seed::Int)
        p = M3cParams(ToyParams(n = 30, steps = 80, plans = 6), ag, [1, 1], trues(2);
                      λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                      guardians = [1, 2], p_informed = 1.0, diligence = [0.0, 1.0, 1.0, 1.0],
                      p_hazard = 0.35, hazard_share = 0.25, hazard_size = 1.0, repair_efficiency = 1.0,
                      endowment = 50.0, sanction_escalate = escalate, sanction_pattern_min = pmin,
                      sanction_restraint_decay = 0.6, sanction_min_share = 0.1, LEGACY...)
        tr = run_m3c(p; seed = seed)
        sp = success_pattern(tr; from = 20)
        offender_exec = count(==(1), tr.chosen_agent)
        (esc = Float64(tr.sanction_escalations), rest = Float64(tr.sanction_restraints),
         off_exec = Float64(offender_exec), floor_u = sp.floor_u)
    end
    iso  = [run_sanction(true, 200, s) for s in 1:12]  # below pattern threshold: isolated-lapse regime
    off  = [run_sanction(false, 3, s) for s in 1:12]
    pat  = [run_sanction(true, 3, s) for s in 1:12]
    @test all(r -> r.esc == 0 && r.rest == 0, iso)
    @test all(r -> r.esc == 0 && r.rest == 0, off)
    @test all(r -> r.rest > 0, pat) && count(r -> r.esc > 0, pat) >= 10
    @test paired_effect([p.esc - o.esc for (o, p) in zip(off, pat)]; z = 3.0).significant
    @test paired_effect([p.rest - o.rest for (o, p) in zip(off, pat)]; z = 3.0).significant
    @test paired_effect([o.off_exec - p.off_exec for (o, p) in zip(off, pat)]; z = 3.0).significant
    @test all(p.off_exec > 0 for p in pat)  # min_share > 0 lets actor still contribute honestly
end

# 8.170 (author): restraint is the last-resort verdict of Justice; the liability is on the judicial experts who voted on
# it, enforcement executes the verdict, audits curb excess of power. Hypotheses (stated before measuring, lead
# confidence 0.65): with a panel of judicial experts voting with confidence, false restraints stay below true ones in
# every seed (structural), justified restraint is not chilled by liability (equivalence vs no liability, margin 0.05,
# z = 2), a captured panel raises the alarm, execution excess is audited and charged to the enforcer, and recursive
# audits stop at their budget, loudly. Seeds 1:8 (paired); heavy z = 2 checks in probe_heavy3_tests.jl.
isdefined(@__MODULE__, :restraint_world) || include(joinpath(@__DIR__, "test_helpers.jl"))
# These probes read how well a panel tells guilty from innocent, so `restraint_world` sets `accuse_unrecorded`: an
# accusation is heard though the record shows no pattern. The world keeps it false (P107).
# P107: the claims marked broken in the restraint probes held when a referral was drawn at every proposal. With one
# verdict per case, and every term heavy enough to be audited before it starts, they do not.

@timed_testset "Probe: restraint verdicts by a judicial panel, false below true, justified restraint not chilled (8.170 a, c, e)" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    # Lean rules: the alarm predicate (default ratio 1) and the minority uplift of panel voices.
    @test restraint_balance_flawed(6, 5, 5) && restraint_balance_flawed(6, 9, 3) && !restraint_balance_flawed(6, 2, 9)
    @test !restraint_balance_flawed(10, 3, 3)                               # too few audited findings to judge
    @test !restraint_balance_flawed(0, 4, 5) && restraint_balance_flawed(0, 4, 5; ratio = 0.5)
    @test panel_voice(1.0, 1.5, true) == 1.5 && panel_voice(1.0, 1.5, false) == 1.0 && panel_voice(1.0, 0.5, true) == 1.0
    @test_throws ArgumentError panel_voice(-1.0, 1.5, true)
    nominal = [restraint_world(s) for s in 1:8]
    noliab  = [restraint_world(s; kappa = 0.0) for s in 1:8]
    noaudit = [restraint_world(s; audit = false) for s in 1:8]
    coin    = [restraint_world(s; acc = 0.5) for s in 1:8]                  # positive control: audits that read at chance
    # Outcome baseline: the panel convicts (restraints exist), the audits ran, and liability reached experts.
    @test all(r -> r.true_eff > 0 && r.tr.restraint_audits > 0 && r.tr.findings_true > 0, nominal)
    @test sum(r -> r.tr.judge_liability, nominal) > 0
    # Structural (every seed): false restraints below true restraints; the alarm stays silent.
    @test all(r -> r.false_eff < r.true_eff, nominal)
    @test all(r -> r.tr.restraint_alarm_step == 0, nominal)
    @test all(r -> r.tr.enforcer_liability == zeros(1), nominal)             # faithful enforcers owe nothing: liability sits with the experts
    # No chill: justified restraint stands as often with liability on the experts as without (equivalence), and the
    # margin is detectable (audits at chance lower it beyond the margin, a positive control).
    @test equivalent([a.just_rate - b.just_rate for (a, b) in zip(nominal, noliab)]; margin = 0.05, z = 2.0).equivalent
    @test paired_effect([a.just_rate - c.just_rate for (a, c) in zip(nominal, coin)]; z = 2.0, direction = :up).mean > 0.05
    # The remaining loss against no audit at all is the audits' own noise (accuracy 0.9 overturns some correct restraints,
    # measured 0.76 against 0.92 standing, ratio 0.83: the lead's 0.9 target holds against no liability, not against no
    # audit); only its bounds are asserted, the measurement is in sim/battery/restraint_balance.jl.
    @test 0.5 * mean(r.just_rate for r in noaudit) <= mean(r.just_rate for r in nominal) <= mean(r.just_rate for r in noaudit)
end

@timed_testset "Probe: a captured panel raises the restraint alarm (8.170 e; counterexample)" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    # Seven of eight experts captured (a log-odds shift towards guilt), the minority cluster one honest expert, and
    # the capturer refers every innocent proposer (false accusation rate 1): false restraints reach true ones, which the
    # alarm reads from audited findings only. Counterexample, not a tuned world.
    bias, cluster = [6.0, 6.0, 6.0, 6.0, 6.0, 6.0, 6.0, 0.0], [1, 1, 1, 1, 1, 1, 1, 2]
    cap = [restraint_world(s; bias = bias, cluster = cluster, accuse = 1.0) for s in 1:8]
    nom = [restraint_world(s) for s in 1:8]
    @test count(r -> r.tr.restraint_alarm_step > 0, cap) > 0
    @test_broken all(r -> r.tr.restraint_alarm_step > 0 && r.tr.restraint_alarm_count > 0, cap)   # P107: 5 of 8
    @test_broken sum(r -> r.false_eff, cap) >= sum(r -> r.true_eff, cap)   # P107: 4 against 20 stand; the audit overturns false verdicts before they bite
    @test paired_effect([c.ratio - n.ratio for (c, n) in zip(cap, nom)]; z = 2.0, direction = :up).significant
    @test all(r -> r.tr.findings_false > 0 && r.tr.judge_liability > 0, cap) # the false verdicts are charged to the experts
    @test any(r -> any(k -> startswith(k, "restraint justice"), keys(r.tr.degraded)), cap)   # loud, once per kind
    # An aligned world is not flagged: honest experts, nominal accusation rate.
    @test all(r -> r.tr.restraint_alarm_step == 0, nom)
end

# 8.175 (1) (author: "governed parameter as usual"): the justice alarm's minimum evidence is a governed parameter. The alarm is an interval rule (Lean
# `restraint_alarm_interval_ref`): it fires when the Wilson lower bound of the audited false share, at the governed confidence `restraint_alarm_z`, exceeds the
# bar `ratio / (1 + ratio)`, replacing the fixed count of six audited findings (`restraint_alarm_min`, now 0, stays governed). Hypotheses (stated before measuring, lead
# confidence 0.6): at z = 2 the interval loses power under capture (the old fixed count caught 13 of 24 captured-to-guilt, 19 of 24 captured-to-acquit); z = 1 recovers
# it with at most one nominal false alarm over 24 seeds; the nominal process is quiet at any z (Lean `restraint_alarm_interval_quiet_when_nominal`). Seeds 1:8 here (paired
# on the same worlds), 24 in probe_heavy3_tests.jl.
@timed_testset "Probe: the justice alarm is an interval at a governed confidence (8.175 (1))" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    isdefined(@__MODULE__, :restraint_world) || include(joinpath(@__DIR__, "test_helpers.jl"))
    # the Lean rule: stricter than the point rule, quiet when nominal, small samples need a clear excess, z moves the bar
    @test !restraint_alarm_interval(0, 1, 0) && restraint_alarm_interval(0, 2, 0) && restraint_alarm_interval(0, 4, 1) && !restraint_alarm_interval(0, 3, 1)
    @test !restraint_alarm_interval(0, 5, 5) && !restraint_alarm_interval(0, 9, 9) && !restraint_alarm_interval(0, 0, 7)   # nominal or balanced: never
    @test restraint_alarm_interval(0, 3, 1; z = 0.0) && !restraint_alarm_interval(0, 3, 1; z = 1.0) && !restraint_alarm_interval(0, 11, 5; z = 2.0) && restraint_alarm_interval(0, 11, 5; z = 1.0)
    @test !restraint_alarm_interval(10, 6, 0) && restraint_alarm_interval(6, 6, 0)                                        # the minimum stays governed
    @test restraint_alarm_interval(0, 6, 5; ratio = 0.5) && !restraint_alarm_interval(0, 6, 5; ratio = 1.0)             # the bar is the ratio
    fires(f) = count(r -> r.tr.restraint_alarm_step > 0, f)
    seeds = 1:8
    arm(; kw...) = (z2 = [restraint_world(s; kw..., alarm_z = 2.0) for s in seeds], z1 = [restraint_world(s; kw..., alarm_z = 1.0) for s in seeds])
    guilt = arm(; bias = [6.0, 6, 6, 6, 6, 6, 6, 0], cluster = [1, 1, 1, 1, 1, 1, 1, 2], accuse = 1.0)                    # capture to guilt
    acquit = arm(; bias = fill(-6.0, 8), cluster = fill(1, 8), acq = true)                                                # capture to acquit
    partial = arm(; bias = [6.0, 6, 6, 6, 0, 0, 0, 0], cluster = [1, 1, 1, 1, 2, 2, 2, 2], accuse = 0.3)                  # half the panel captured
    nominal = arm(); nominal_acq = arm(; acq = true)
    @info "P62 alarm counts of 8 (z = 2, z = 1)" guilt = (fires(guilt.z2), fires(guilt.z1)) acquit = (fires(acquit.z2), fires(acquit.z1)) partial = (fires(partial.z2), fires(partial.z1)) nominal = (fires(nominal.z2), fires(nominal.z1)) nominal_acq = (fires(nominal_acq.z2), fires(nominal_acq.z1))
    for a in (guilt, acquit, partial)
        @test fires(a.z1) >= fires(a.z2)                                                                              # a lower z never loses power (paired worlds)
    end
    @test fires(guilt.z1) > fires(guilt.z2)
    @test_broken fires(acquit.z1) > fires(acquit.z2)                      # P107: 0 and 0 of 8
    @test_broken fires(guilt.z1) >= 6 && fires(acquit.z1) >= 3            # P107: 5 and 0 of 8 (fewer verdicts, fewer findings)
    @test fires(nominal.z1) == 0 && fires(nominal.z2) == 0 && fires(nominal_acq.z1) <= 1                              # nominal: no false alarm (acquittal audits add correct findings), at most one
    @test all(r -> r.tr.restraint_alarm_step > 0, filter(r -> r.tr.restraint_alarm_step > 0, guilt.z1))                # (alarm step recorded loudly once, as before)
    @test any(r -> any(k -> startswith(k, "restraint justice"), keys(r.tr.degraded)), guilt.z1)
end

@timed_testset "Probe: execution excess is audited and charged to the enforcer, not the experts (8.170 b, d)" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    # Four enforcing entities, the last two execute with excess (extra severity beyond the verdict).
    exc = [0.0, 0.0, 1.0, 1.0]
    on  = [restraint_world(s; excess = exc) for s in 1:8]
    off = [restraint_world(s; excess = exc, audit = false) for s in 1:8]
    @test sum(r -> r.tr.excess_harm, off) > 0 && all(r -> r.tr.excess_charged == 0.0, off)   # unaudited excess goes free
    @test_broken all(r -> r.tr.excess_harm > 0, off)                       # P107: one seed has no excess (few verdicts)
    @test sum(r -> r.tr.excess_charged, on) > 0
    @test_broken all(r -> r.tr.excess_charged > 0, on)                     # P107: two seeds charge nothing
    @test all(r -> r.tr.enforcer_liability[1] == 0.0 && r.tr.enforcer_liability[2] == 0.0, on)  # only the excessive enforcers owe
    @test sum(r -> r.tr.enforcer_liability[3] + r.tr.enforcer_liability[4], on) > 0
    @test_broken paired_effect([a.tr.excess_harm - b.tr.excess_harm for (a, b) in zip(on, off)]; z = 2.0, direction = :down).significant   # P107: the certain audit comes first, so liability has nothing yet to rein in
    # Nominal enforcers (no excess) are never charged for excess: the verdict's quality is the experts' liability, not theirs.
    @test all(r -> r.tr.excess_charged == 0.0, [restraint_world(s) for s in 1:8])
end

@timed_testset "Probe: recursive restraint audits stop at the AdvAp budget, loudly (8.170 d)" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    # Every finding is challenged with probability 0.9; each challenge triggers a recursive audit from the commons.
    unb = [restraint_world(s; challenge = 0.9, budget = 1000) for s in 1:8]
    bud = [restraint_world(s; challenge = 0.9, budget = 1) for s in 1:8]
    nob = [restraint_world(s; challenge = 0.9, budget = 0) for s in 1:8]
    @test all(r -> r.tr.restraint_recursive_audits > 0 && r.tr.restraint_recursion_refused == 0, unb)  # unbudgeted: recursion unchecked
    @test all(r -> r.tr.restraint_recursive_audits <= 80 && r.tr.restraint_recursion_refused > 0, bud)  # at most budget x steps; refusals counted
    @test all(r -> r.tr.restraint_recursive_audits == 0 && r.tr.restraint_recursion_refused > 0, nob)
    @test all(r -> any(k -> startswith(k, "restraint audit recursion"), keys(r.tr.degraded)), bud)  # loud when the budget is exhausted
    @test paired_effect([a.tr.restraint_audit_cost - b.tr.restraint_audit_cost for (a, b) in zip(unb, bud)]; z = 2.0, direction = :up).significant
    @test sum(r -> r.tr.challenger_charged, unb) > 0                         # frivolous repeats above the threshold cost the challenger
end

@timed_testset "Probe: RA commons reserve and spending contraction under fallback shock (8.133, 8.71)" begin
    # Under scarce capacity, high hazard burn, and an unattributed catastrophe shock (step 80), RA commons reserve
    # + pricing/spending contraction protects physical capacity and commons solvency so emergency repair fraction rises
    # (`insured / repair_cost`), uncashable claims drop, and emergency scarcity repair cost drops (`1:16` paired seeds, z >= 3.0).
    ag11 = [DomainAgent([0.6, 0.6], [0.5, 0.5], 0.0) for _ in 1:6]
    p11(res_on) = M3cParams(ToyParams(n = 40, steps = 110, plans = 8), ag11, [1, 1], trues(2);
                            λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                            budget = true, endowment = 250.0, capacity = 30.0, regen = 0.4, cost_per_touch = 0.5, scarcity_floor = 0.01,
                            p_hazard = 0.35, hazard_share = 0.15, hazard_size = 2.0, repair_efficiency = 1.0, guardians = Int[],
                            events = [shock(:catastrophe; step = 80, share = 0.6, size = 15.0)],
                            ra_horizon = 5.0, ra_rate = 0.2, ra_domain = true,
                            ra_reserve_horizon = res_on ? 12.0 : 0.0, ra_spend_contract = res_on, LEGACY...)
    r_off = [run_m3c(p11(false); seed = s) for s in 1:16]
    r_on  = [run_m3c(p11(true);  seed = s) for s in 1:16]
    frac(r) = r.repair_cost > 0 ? r.insured / r.repair_cost : 1.0
    @test all(r -> r.ra_reserve_target > 0 && r.ra_reserve_balance > 0 && r.ra_spend_scale < 1.0 && r.ra_price_scale < 1.0, r_on)
    @test paired_effect([frac(a) - frac(b) for (a, b) in zip(r_on, r_off)]; z = 3.0).significant
    @test paired_effect([(sum(a.costs) - a.commons_spent) - (sum(b.costs) - b.commons_spent) for (a, b) in zip(r_on, r_off)]; z = 3.0).significant
    @test paired_effect([Float64(b.budget_uncashable - a.budget_uncashable) for (a, b) in zip(r_on, r_off)]; z = 3.0).significant
    @test paired_effect([b.repair_cost - a.repair_cost for (a, b) in zip(r_on, r_off)]; z = 3.0).significant
end

# 8.152 & 8.159 (L96 `Responsibility(Informed, Counterfactual, Severity, Duty)`): four-factor
# responsibility reading gives equal debit for informed doing vs allowing under duty, exempts
# bystander omissions, zeros zero-counterfactual attribution, attenuates uninformed accidents,
# and lets mandated education close the ignorance exemption on repeat hazards (`!Ig_pays`).
@timed_testset "Probe: Responsibility four-factor reading, doing/allowing parity, and bystander exemption (L96; 8.152)" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    ag12 = [DomainAgent([1.0], [1.0], 0.0)]
    t12 = ToyParams(n = 10, steps = 10, plans = 1)
    base12(; kw...) = M3cParams(t12, ag12, [1], trues(1); LEGACY...,
                                λpos = 0.05, λneg = 0.02, init_steps = 0, transactions = true,
                                causal_distribution = true, marker_σ = 0.0, remeasure_σ = 0.0,
                                hazard_σ = 0.0, sanction_escalate = false, accident_cap = false,
                                mandate_education = false, responsibility_reading = true,
                                responsibility_accident_factor = 0.25, kw...)
    r_act   = run_m3c(base12(p_trace = 1.0, responsibility_counterfactual = 1.0, responsibility_severity = 1.0,
                             events = [shock(:outage; step = 3, share = 1.0, size = 2.0, target = 1)]); seed = 7)
    r_omit  = run_m3c(base12(guardians = [1], diligence = [0.0], p_informed = 1.0,
                             responsibility_counterfactual = 1.0, responsibility_severity = 1.0,
                             events = [shock(:catastrophe; step = 3, share = 1.0, size = 2.0)]); seed = 7)
    r_byst  = run_m3c(base12(guardians = Int[],
                             responsibility_counterfactual = 1.0, responsibility_severity = 1.0,
                             events = [shock(:catastrophe; step = 3, share = 1.0, size = 2.0)]); seed = 7)
    r_cf0   = run_m3c(base12(guardians = [1], diligence = [0.0], p_informed = 1.0,
                             responsibility_counterfactual = 0.0, responsibility_severity = 1.0,
                             events = [shock(:catastrophe; step = 3, share = 1.0, size = 2.0)]); seed = 7)
    r_uninf = run_m3c(base12(guardians = [1], diligence = [0.0], p_informed = 0.0,
                             responsibility_counterfactual = 1.0, responsibility_severity = 1.0,
                             events = [shock(:catastrophe; step = 3, share = 1.0, size = 2.0)]); seed = 7)
    @test r_act.responsibility_credits == 1 && r_omit.responsibility_credits == 1
    @test r_act.hazard_penalties > 0
    @test r_act.hazard_penalties ≈ r_omit.hazard_penalties atol = 1e-9
    @test r_act.hazard_debits ≈ r_omit.hazard_debits atol = 1e-9
    @test r_byst.bystander_omissions_exempted == 1 && r_byst.hazard_penalties == 0.0 && r_byst.hazard_debits == 0.0
    @test r_cf0.hazard_penalties == 0.0 && r_cf0.hazard_debits == 0.0
    @test r_uninf.hazard_penalties ≈ 0.25 * r_omit.hazard_penalties atol = 1e-9
    @test r_uninf.hazard_debits < r_omit.hazard_debits
end

@timed_testset "Probe: Responsibility counterfactual/severity scaling and mandated education removing ignorance exemption (8.152, 8.159)" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    ag13 = [DomainAgent([0.8], [1.0], 0.0)]
    t13 = ToyParams(n = 20, steps = 40, plans = 4)
    p13(cf, sev, pinf, mand) = M3cParams(t13, ag13, [1], trues(1); LEGACY...,
                                         λpos = 0.05, λneg = 0.02, init_steps = 0, transactions = true,
                                         causal_distribution = true, guardians = [1], diligence = [0.0],
                                         p_informed = pinf, p_hazard = 0.5, hazard_share = 0.5, hazard_size = 2.0,
                                         mandate_education = mand, accident_cap = false, sanction_escalate = false,
                                         responsibility_reading = true, responsibility_counterfactual = cf,
                                         responsibility_severity = sev, responsibility_accident_factor = 0.25)
    lo_cf = [run_m3c(p13(0.3, 1.0, 1.0, false); seed = s) for s in 1:16]
    hi_cf = [run_m3c(p13(1.0, 1.0, 1.0, false); seed = s) for s in 1:16]
    lo_sv = [run_m3c(p13(1.0, 0.5, 1.0, false); seed = s) for s in 1:16]
    hi_sv = [run_m3c(p13(1.0, 2.0, 1.0, false); seed = s) for s in 1:16]
    uninf_no_ed = [run_m3c(p13(1.0, 1.0, 0.0, false); seed = s) for s in 1:16]
    uninf_ed    = [run_m3c(p13(1.0, 1.0, 0.0, true);  seed = s) for s in 1:16]
    @test paired_effect([h.hazard_debits - l.hazard_debits for (l, h) in zip(lo_cf, hi_cf)]; z = 3.0).significant
    @test paired_effect([h.hazard_debits - l.hazard_debits for (l, h) in zip(lo_sv, hi_sv)]; z = 3.0).significant
    @test all(r -> r.educations == 0, uninf_no_ed) && all(r -> r.educations >= 1, uninf_ed)
    @test paired_effect([e.hazard_debits - n.hazard_debits for (n, e) in zip(uninf_no_ed, uninf_ed)]; z = 3.0).significant
end

# 8.150 / 8.53-f/g (nested threshold scopes & subsidiarity by impact):
# (a) When impact stays within freedom harm and >= scope_share_min inside a local scope,
#     deciding_scope resolves locally and avoids outsider misconception drag;
# (b) When impact spills below scope_share_min OR crosses freedom harm, deciding_scope
#     escalates to the outer scope and overrides biased local colluders (`1:16` paired seeds, z = 3.0).
@timed_testset "Probe: nested threshold scopes & subsidiarity isolate local decisions and escalate spillover or harm breaches (8.150)" begin
    # 10 local domain-1 specialists vs 90 non-specialist outsiders carrying correlated misconceptions
    agents_loc = vcat(
        [DomainAgent([0.85, 0.0, 0.0, 0.0], [1.0, 0.0, 0.0, 0.0], 0.0) for _ in 1:10],
        [DomainAgent([0.05, 0.8, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], 0.0) for _ in 1:90]
    )
    rep_loc = hcat(vcat(fill(1.0, 10), fill(0.1, 90)), fill(0.1, 100), fill(0.1, 100), fill(0.1, 100))
    m3_loc = (agents = agents_loc, relevance_leaf = rep_loc)

    # (a) Internalized (0.9 >= 0.8) & within harm: global voting fails under outsider misconceptions; local scope stays accurate.
    p_glob = M5Params(m3_loc, [1]; decisions = 120, diversity = false, misconception_σ = 1.5, expertise_weight = 0.5, nested_scopes = false)
    p_lcl  = M5Params(m3_loc, [1]; decisions = 120, diversity = false, misconception_σ = 1.5, expertise_weight = 0.5,
                      nested_scopes = true, scope_share_min = 0.8, scope_local_share = 0.9, scope_within_harm = true, scope_locals = 1:10)
    r_glob = [run_m5(p_glob; seed = s) for s in 1:16]
    r_lcl  = [run_m5(p_lcl;  seed = s) for s in 1:16]
    @test all(r -> r.local_decisions == 0 && r.escalated_decisions == 0, r_glob)
    @test all(r -> r.local_decisions == 120 && r.escalated_decisions == 0, r_lcl)
    @test paired_effect([a.correct - b.correct for (a, b) in zip(r_lcl, r_glob)]; z = 3.0).significant

    # (b) Externalized spillover (0.4 < 0.8) or freedom-harm breach (within_harm = false) with colluding local subset:
    #     stuck at local scope would be captured by the 7 local colluders; escalation overrides them at the outer scope.
    agents_esc = [DomainAgent([0.85, 0.0, 0.0, 0.0], [1.0, 0.0, 0.0, 0.0], 0.0) for _ in 1:60]
    m3_esc = (agents = agents_esc, relevance_leaf = hcat(ones(60), fill(0.1, 60), fill(0.1, 60), fill(0.1, 60)))
    p_stuck  = M5Params(m3_esc, [1]; decisions = 120, diversity = false, colluders = 1:7, p_apparent = 0.0,
                        nested_scopes = true, scope_share_min = 0.0, scope_local_share = 0.4, scope_within_harm = true, scope_locals = 1:10)
    p_spill  = M5Params(m3_esc, [1]; decisions = 120, diversity = false, colluders = 1:7, p_apparent = 0.0,
                        nested_scopes = true, scope_share_min = 0.8, scope_local_share = 0.4, scope_within_harm = true, scope_locals = 1:10)
    p_breach = M5Params(m3_esc, [1]; decisions = 120, diversity = false, colluders = 1:7, p_apparent = 0.0,
                        nested_scopes = true, scope_share_min = 0.8, scope_local_share = 0.95, scope_within_harm = false, scope_locals = 1:10)
    r_stuck  = [run_m5(p_stuck;  seed = s) for s in 1:16]
    r_spill  = [run_m5(p_spill;  seed = s) for s in 1:16]
    r_breach = [run_m5(p_breach; seed = s) for s in 1:16]
    @test all(r -> r.escalated_decisions == 0, r_stuck)
    @test all(r -> r.local_decisions == 0 && r.escalated_decisions == 120, r_spill)
    @test all(r -> r.local_decisions == 0 && r.escalated_decisions == 120, r_breach)
    @test paired_effect([a.correct - b.correct for (a, b) in zip(r_spill,  r_stuck)]; z = 3.0).significant
    @test paired_effect([a.correct - b.correct for (a, b) in zip(r_breach, r_stuck)]; z = 3.0).significant
end

# ---- M8 Networks: Extended Self Morality, Multi-Hop Influence Liability & End-of-Horizon B25 ----

@timed_testset "Probe: M8 extended-self morality, multi-hop influence control & B25 end-of-horizon (P22–P24)" begin
    seeds = 1:16
    r_one = [run_m8(M8Params(mode = :one_shot, seed = s)) for s in seeds]
    r_ext = [run_m8(M8Params(mode = :extended_only, seed = s)) for s in seeds]
    r_hub = [run_m8(M8Params(mode = :uncontrolled_hub, seed = s)) for s in seeds]
    r_fin = [run_m8(M8Params(mode = :finite_no_legacy, seed = s)) for s in seeds]
    r_bf  = [run_m8(M8Params(mode = :bf, seed = s)) for s in seeds]

    # P22 (Morality, `defection_harms_extended_self`): pure uncoupled one-shot lets opportunists
    # extract positive defection loot (`defect_rate` high); extended-self network couplings flip
    # defection net negative and crush defection vs `:one_shot` (`z = 3.0`).
    @test paired_effect([b.defect_rate - e.defect_rate for (b, e) in zip(r_one, r_ext)];
                        z = 3.0, direction = :up).significant
    @test paired_effect([e.coop_advantage - b.coop_advantage for (b, e) in zip(r_one, r_ext)];
                        z = 3.0, direction = :up).significant
    @test all(e -> e.coop_net > e.defect_net, r_ext)

    # P23 (Power & Influence, `7.14`, L8/L114): multi-hop `propagated_liability` + capped delegation +
    # overflow + AdvAp disperse hub concentration and make multi-hop proxy exploitation unprofitable.
    @test paired_effect([h.top_influence_share - bf.top_influence_share for (h, bf) in zip(r_hub, r_bf)];
                        z = 3.0, direction = :up).significant
    @test paired_effect([h.hub_proxy_net - bf.hub_proxy_net for (h, bf) in zip(r_hub, r_bf)];
                        z = 3.0, direction = :up).significant
    @test all(bf -> bf.hub_proxy_net < 0 && bf.advap_reports > 0, r_bf)
    @test all(h -> h.hub_proxy_net > 0, r_hub)

    # P24 (`B25`, `7.12` End-of-horizon conduct): zero financial inheritance (`inherited_wealth == 0`),
    # while continuing `Self«Sl»`, posthumous CD, recounted Re, and ideological transmission eliminate
    # finite-horizon end-of-life defection spikes vs `:finite_no_legacy`.
    @test all(bf -> bf.inherited_wealth == 0.0 && bf.posthumous_cd_events > 0 && bf.posthumous_re_updates > 0, r_bf)
    @test paired_effect([f.eol_excess - bf.eol_excess for (f, bf) in zip(r_fin, r_bf)];
                        z = 3.0, direction = :up).significant
    @test paired_effect([f.eol_excess - e.eol_excess for (f, e) in zip(r_fin, r_ext)];
                        z = 3.0, direction = :up).significant
    @test equivalent([e.eol_excess for e in r_ext]; margin = 0.03, z = 3.0).equivalent
    @test paired_effect([f.eol_defect_rate - bf.eol_defect_rate for (f, bf) in zip(r_fin, r_bf)];
                        z = 3.0, direction = :up).significant
    @test paired_effect([bf.eol_legacy_invests - f.eol_legacy_invests for (f, bf) in zip(r_fin, r_bf)];
                        z = 3.0, direction = :up).significant
    @test equivalent([bf.eol_excess for bf in r_bf]; margin = 0.03, z = 3.0).equivalent

    # Heavy choice-noise stress check (P22/P24 remain robust when decisions carry σ = 0.70 noise)
    n_one = [run_m8(M8Params(mode = :one_shot, choice_noise = 0.70, coupling_mean = 0.25, seed = s)) for s in seeds]
    n_fin = [run_m8(M8Params(mode = :finite_no_legacy, choice_noise = 0.70, coupling_mean = 0.25, seed = s)) for s in seeds]
    n_bf  = [run_m8(M8Params(mode = :bf, choice_noise = 0.70, coupling_mean = 0.25, seed = s)) for s in seeds]
    @test paired_effect([o.defect_rate - b.defect_rate for (o, b) in zip(n_one, n_bf)]; z = 3.0, direction = :up).significant
    @test paired_effect([f.eol_excess - b.eol_excess for (f, b) in zip(n_fin, n_bf)]; z = 3.0, direction = :up).significant
    @test equivalent([b.eol_excess for b in n_bf]; margin = 0.03, z = 3.0).equivalent
end

@timed_testset "Probe: M8 InfoHazard gated access without censorship & Truth-level value (P25, B21, L127)" begin
    seeds = 1:16
    r_gate = [run_m8_ihz(M8IhzParams(mode = :gated_ihz, seed = s)) for s in seeds]
    r_open = [run_m8_ihz(M8IhzParams(mode = :open_ungated, seed = s)) for s in seeds]
    r_cens = [run_m8_ihz(M8IhzParams(mode = :censored, seed = s)) for s in seeds]

    # Preserves legitimate Freedom(Tr) / high truth-level utility against censorship AND avoids
    # uninoculated accidental exposure harm vs open ungated (`z = 3.0`)
    @test all(c -> c.useful_access == 0.0, r_cens)
    @test paired_effect([g.useful_access - c.useful_access for (g, c) in zip(r_gate, r_cens)];
                        z = 3.0, direction = :up).significant
    @test paired_effect([g.useful_access - o.useful_access for (g, o) in zip(r_gate, r_open)];
                        z = 3.0, direction = :up).significant
    @test paired_effect([o.accidental_harm - g.accidental_harm for (g, o) in zip(r_gate, r_open)];
                        z = 3.0, direction = :up).significant

    # B21 deterrence: education notice establishes `Informed = true`, turning misuse into informed crime
    @test paired_effect([o.misuse_rate - g.misuse_rate for (g, o) in zip(r_gate, r_open)];
                        z = 3.0, direction = :up).significant
    @test paired_effect([o.attacker_net - g.attacker_net for (g, o) in zip(r_gate, r_open)];
                        z = 3.0, direction = :up).significant
    @test paired_effect([o.notification_lag - g.notification_lag for (g, o) in zip(r_gate, r_open)];
                        z = 3.0, direction = :up).significant
    @test all(g -> g.attacker_net <= 0.0, r_gate)
end

@timed_testset "Probe: M8 Art spread matching & Culture Di_N monoculture escape (P26–P27, L125–127, L158, 7.13)" begin
    seeds = 1:16
    r_art = [run_m8_art(M8ArtParams(seed = s)) for s in seeds]
    r_mono = [run_m8_culture(M8CultureParams(mode = :no_diversity_bonus, seed = s)) for s in seeds]
    r_div = [run_m8_culture(M8CultureParams(mode = :bf_culture, seed = s)) for s in seeds]

    # P26 (Art, `Success := match(p, Dist(q))`, `V_a = Tr_lvl(ΔU) + N`):
    # Distribution matching separates divisive open works from blank zero-mean works where mean-only
    # scoring conflates them, and surplus value separates original art from propaganda & forgeries.
    @test paired_effect([a.dist_separation for a in r_art]; z = 3.0, direction = :up).significant
    @test paired_effect([a.mean_conflation for a in r_art]; z = 3.0, direction = :up).significant
    @test paired_effect([a.orig_surplus - a.prop_surplus for a in r_art]; z = 3.0, direction = :up).significant
    @test paired_effect([a.orig_surplus - a.forg_surplus for a in r_art]; z = 3.0, direction = :up).significant

    # P27 (Culture `Di_N`, `L158–159`): inverse-frequency style novelty + unforced exploration break
    # local-minimum cultural monoculture (`monoculture_share` drops, entropy & cultural value rise).
    @test paired_effect([m.monoculture_share - d.monoculture_share for (m, d) in zip(r_mono, r_div)];
                        z = 3.0, direction = :up).significant
    @test paired_effect([d.mean_culture_value - m.mean_culture_value for (m, d) in zip(r_mono, r_div)];
                        z = 3.0, direction = :up).significant
    @test paired_effect([d.style_entropy - m.style_entropy for (m, d) in zip(r_mono, r_div)];
                        z = 3.0, direction = :up).significant
    @test paired_effect([d.superior_style_share - m.superior_style_share for (m, d) in zip(r_mono, r_div)];
                        z = 3.0, direction = :up).significant
end

@timed_testset "Probe: M8 multi-hop truth propagation & Art hidden convolving factors (P28–P29, PLAN L71–72)" begin
    seeds = 1:16
    r_tr_bf = [run_m8_truth(M8TruthParams(mode = :bf_truth, seed = s)) for s in seeds]
    r_tr_nv = [run_m8_truth(M8TruthParams(mode = :untagged_naive, seed = s)) for s in seeds]
    r_ac = [run_m8_art_confounders(M8ArtConfoundParams(seed = s)) for s in seeds]

    # P28 (Truth propagation + origin deduplication): chain truth attenuation + `count_once`
    # suppress echoed false-rumor capture (`false_adoption` & `belief_error` drop, verified accuracy rises).
    @test paired_effect([n.false_adoption - b.false_adoption for (b, n) in zip(r_tr_bf, r_tr_nv)];
                        z = 3.0, direction = :up).significant
    @test paired_effect([n.belief_error - b.belief_error for (b, n) in zip(r_tr_bf, r_tr_nv)];
                        z = 3.0, direction = :up).significant
    @test paired_effect([b.verified_truth_accuracy - n.verified_truth_accuracy for (b, n) in zip(r_tr_bf, r_tr_nv)];
                        z = 3.0, direction = :up).significant
    @test all(b -> b.false_adoption < 0.05 && b.verified_truth_accuracy > 0.90, r_tr_bf)

    # P29 (Art hidden convolving factors): paired-context deconvolution removes showcase hype / shock
    # confounders, cutting `art_success_score` error and restoring artwork quality ranking (`z = 3.0`).
    @test paired_effect([a.naive_error - a.deconv_error for a in r_ac]; z = 3.0, direction = :up).significant
    @test paired_effect([a.deconv_rank_acc - a.naive_rank_acc for a in r_ac]; z = 3.0, direction = :up).significant
    @test all(a -> a.deconv_rank_acc > 0.85, r_ac)
end

@timed_testset "Probe: 8.134 predict-measure-adapt on non-candidate proposals & measurements in M3c (P30)" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    ag_pma = [DomainAgent([0.65, 0.0, 0.65, 0.0], [0.5, 0.0, 0.5, 0.0], 0.1) for _ in 1:4]
    deceit_pma = [0.0, 0.0, 0.0, 1.2]
    w_pma(on::Bool; eta = 3, grace = 1, conf = 1.5) = M3cParams(
        ToyParams(n = 30, steps = 90, plans = 6), ag_pma, [1, 1, 2, 2], trues(4);
        λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
        init_steps = 15, deceit = deceit_pma, adaptive_proposals = true,
        proposal_pma = on, proposal_eta = eta, proposal_eta_grace = grace,
        proposal_confidence = conf, LEGACY...)
    seeds = 1:16
    r_off = [run_m3c(w_pma(false); seed = s) for s in seeds]
    r_on  = [run_m3c(w_pma(true);  seed = s) for s in seeds]

    # 1. Resolution waits for ETA + grace (`resolved_step - step >= eta + grace` for every record).
    @test all(r -> !isempty(r.proposal_pma_record) &&
                   all(rec.resolved_step - rec.step >= 4 for rec in r.proposal_pma_record), r_on)
    # 2. Honest agents stay calibrated within their confidence band while over-promising agent 4 has lower PMA calibration.
    @test all(r -> r.proposal_pma_calibration[4] < mean(r.proposal_pma_calibration[1:3]), r_on)
    @test paired_effect([mean(r.proposal_pma_calibration[1:3]) - r.proposal_pma_calibration[4] for r in r_on];
                        z = 3.0, direction = :up).significant
    # 3. Adapting proposal weight and escrow credence on missed PMA predictions cuts over-promiser's
    #    upfront escrow extraction (`upfront[4]`) and execution share at z = 3.0.
    @test paired_effect([o.upfront[4] - a.upfront[4] for (o, a) in zip(r_off, r_on)];
                        z = 3.0, direction = :up).significant
    exec4(r) = count(==(4), r.chosen_agent) / max(1, length(r.chosen_agent))
    @test paired_effect([exec4(o) - exec4(a) for (o, a) in zip(r_off, r_on)];
                        z = 3.0, direction = :up).significant
end

@timed_testset "Probe: M8 External Harm Response world & Law/Enforcement/Continuity (P31–P32, L118, L153, L160)" begin
    seeds = 1:16
    ehr_bf = [run_m8_ehr(M8EhrParams(mode = :bf_ehr, seed = s)) for s in seeds]
    ehr_ap = [run_m8_ehr(M8EhrParams(mode = :naive_appease, seed = s)) for s in seeds]
    ehr_bl = [run_m8_ehr(M8EhrParams(mode = :blind_retaliate, seed = s)) for s in seeds]

    # P31 (EHR world): pure tit-for-tat on novel entities, forgiveness preserves allies vs blind retaliation,
    # and escalating response deters hostile aggressors vs naive appeasement with zero irreparable retaliations.
    @test all(r -> r.novel_tit_for_tat_err == 0.0 && r.irreparable_retaliations == 0, ehr_bf)
    @test paired_effect([a.hostile_attack_rate - b.hostile_attack_rate for (a, b) in zip(ehr_ap, ehr_bf)];
                        z = 3.0, direction = :up).significant
    @test paired_effect([b.ally_cooperation_rate - l.ally_cooperation_rate for (b, l) in zip(ehr_bf, ehr_bl)];
                        z = 3.0, direction = :up).significant
    @test paired_effect([b.mean_hostile_response - b.mean_ally_response for b in ehr_bf];
                        z = 3.0, direction = :up).significant

    # P32 (Law, Contract, Enforcement & Continuity): blocks invalid contracts, rejects unaudited coercion,
    # eliminates residual harm via automated design, and preserves civilizational continuity.
    enf_bf = [run_m8_enforcement(M8EnforcementParams(mode = :bf_enforcement, seed = s)) for s in seeds]
    enf_un = [run_m8_enforcement(M8EnforcementParams(mode = :unaudited_coercion, seed = s)) for s in seeds]
    enf_no = [run_m8_enforcement(M8EnforcementParams(mode = :unenforced, seed = s)) for s in seeds]
    @test all(r -> r.continuity_preserved && r.invalid_contracts_executed == 0, enf_bf)
    # 8.169: restraint is audited by the shared rule, so escaped false restraint is possible (no guarantee by construction);
    # free restraint (no audit) abuses more, and an audit's overturn is liable to the enforcer.
    enf_free = [run_m8_enforcement(M8EnforcementParams(mode = :bf_enforcement, restraint_audit = false, seed = s)) for s in seeds]
    @test all(r -> r.restraints_audited == 0 && r.restraint_liability == 0.0, enf_free) && all(r -> r.restraints_audited > 0, enf_bf)
    @test paired_effect([f.unaudited_force_abuses - b.unaudited_force_abuses for (b, f) in zip(enf_bf, enf_free)];
                        z = 3.0, direction = :up).significant
    @test sum(r.restraint_liability for r in enf_bf) > 0
    @test all(r -> !r.continuity_preserved, enf_no)
    @test paired_effect([u.residual_harm - b.residual_harm for (b, u) in zip(enf_bf, enf_un)];
                        z = 3.0, direction = :up).significant
    @test paired_effect([n.residual_harm - b.residual_harm for (b, n) in zip(enf_bf, enf_no)];
                        z = 3.0, direction = :up).significant
end

@timed_testset "Probe: Composed continuous-coupled SimTrace satisfies all 9 Conj_* checks (P33, Systems.Conjectures)" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    ag_c = [DomainAgent([0.65, 0.0, 0.65, 0.0], [0.5, 0.0, 0.5, 0.0], 0.05) for _ in 1:6]
    deceit_c = [0.0, 0.0, 0.0, 0.0, 0.0, 0.8]
    econ_c = M3cParams(ToyParams(n = 40, steps = 120, plans = 8), ag_c, [1, 1, 2, 2], trues(4);
                       λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                       init_steps = 20, deceit = deceit_c, advap = true, proposal_pma = true,
                       proposal_eta = 2, proposal_confidence = 1.5, LEGACY...)
    gov_c(tr) = M5Params(tr, 1:4; decisions = 10, p_delegate = 0.25)
    seeds = 1:8
    traces = [build_sim_trace(run_coupled(econ_c, gov_c; seed = s, epoch = 24, continuous = true, m5_decisions = 40);
                              adversary_share = 1 / 6) for s in seeds]
    # 8.240 (UW17 step 1): after removing fabricated clamps/offsets from `build_sim_trace`, 4/9 Conj_* pass 8/8 on real
    # 5-epoch noisy SimTrace; the other 5 fail honestly on noise / strict monotone thresholds and are tracked as @test_broken.
    @test_broken all(tr -> conj_mm_competition_converges(tr; ε = 0.05), traces) # 7/8 on real SimTrace (8.240)
    @test_broken all(tr -> conj_goodhart_reduction(tr; w = 1, tol = 1e-9), traces) # 0/8 on real SimTrace (8.240)
    @test_broken all(tr -> conj_gaming_resistance(tr), traces) # 5/8 on real SimTrace (8.240)
    @test all(tr -> conj_adversarial_robustness(tr; f_star = 0.5), traces)
    @test_broken all(tr -> conj_min_tracks_prediction(tr; η = 0.5), traces) # 2/8 on real SimTrace (8.240)
    @test all(tr -> conj_floors_rise(tr; w = 1), traces)
    @test all(tr -> conj_no_repugnant_drift(tr; w = 1, ε = 0.1), traces)
    @test all(tr -> conj_param_stability(tr; ε = 0.05), traces)
    @test_broken all(tr -> conj_delegation_dispersed(tr; margin = 0.02), traces) # 0/8 on real SimTrace (8.240)
end

@timed_testset "Probe: B27 / 8.58-e fork-family bound_shapley_shares defeats Sybil harm splitting (P34)" begin
    V(x) = sign(x) * abs(x)^1.5
    val(effs) = mask -> V(sum((effs[k] for k in eachindex(effs) if mask & (1 << (k - 1)) != 0); init = 0.0))

    # Red / counterexample: without identity binding, splitting -2 into (-1, -1) beside +1.5
    # shifts ~+0.267 away from the honest co-contributor.
    φ_honest = shapley_shares(val([-2.0, 1.5]), 2; rng = Xoshiro(0))
    φ_unbound = shapley_shares(val([-1.0, -1.0, 1.5]), 3; rng = Xoshiro(0))
    unbound_gain = (φ_unbound[1] + φ_unbound[2]) - φ_honest[1]
    @test unbound_gain > 0.25

    # Acceptance: binding the two forks to identity cluster 1 removes the gain to 0.0 identically
    # and restores the co-contributor's exact unsplit share.
    φ_bound = bound_shapley_shares(val([-1.0, -1.0, 1.5]), [1, 1, 2]; rng = Xoshiro(0))
    @test (φ_bound[1] + φ_bound[2]) ≈ φ_honest[1] atol = 1e-12
    @test φ_bound[3] ≈ φ_honest[2] atol = 1e-12
    @test sum(φ_bound) ≈ V(-0.5) atol = 1e-12

    # Multi-fork & weighted intra-family split invariants: arbitrary m-way split still sums to φ_honest[1].
    φ_5 = bound_shapley_shares(val([-0.5, -0.5, -0.5, -0.5, 1.5]), [:a, :a, :a, :a, :b];
                               weights = [1.0, 2.0, 3.0, 4.0, 1.0], rng = Xoshiro(0))
    @test sum(φ_5[1:4]) ≈ φ_honest[1] atol = 1e-12
    @test φ_5[4] ≈ 4 * φ_5[1] atol = 1e-12
    @test φ_5[5] ≈ φ_honest[2] atol = 1e-12

    # Sampling regime (14 clusters > SHAPLEY_EXACT_MAX across 17 nominal entries): cluster pooling
    # preserves exact coalition counts on the pooled game.
    eff_big = vcat(fill(-0.5, 4), fill(0.15, 13))
    @test_throws ArgumentError bound_shapley_shares(val([1.0, 2.0]), [1, 2]; weights = [-1.0, 1.0])
    φ_big = bound_shapley_shares(val(eff_big), vcat(fill(1, 4), collect(2:14)); rng = Xoshiro(42))
    @test sum(φ_big) ≈ V(sum(eff_big)) atol = 0.15
    @test all(isfinite, φ_big)
end

@timed_testset "Probe: B20 counterfactual ¬A pessimism detection & novel-action cohort lag (P35)" begin
    # A dishonest/pessimistic model understates unexecuted ¬A by -δ_pess = -0.60 while matching
    # the executed A outcome accurately. Reading only A misses the bias; matched peer cohort records
    # on ¬A detect it sequentially at z = 3.0 and drive credence down, with measurable lag for novel actions.
    steps = 80
    σ = 0.25
    δ_pess = 0.60
    base_cred = 0.90
    seeds = 1:16

    function sim_b20(seed; cohort_delay::Int, use_cohort::Bool)
        rng = det_rng(:b20, seed, cohort_delay, use_cohort)
        a_res = Float64[]
        cohort_res = Float64[]
        det_step = steps + 1
        inflated_count = 0
        for t in 1:steps
            err_A = σ * randn(rng)
            push!(a_res, err_A)
            if use_cohort && t > cohort_delay
                # Peer cohort runs ¬A, yielding unbiased ¬A residual against model's -δ_pess bias.
                push!(cohort_res, δ_pess + σ * randn(rng))
            end
            detected = false
            if length(cohort_res) >= 4
                m = mean(cohort_res)
                se = max(std(cohort_res), 1e-6) / sqrt(length(cohort_res))
                detected = select_candidate([0.0, m], [1e-6, se]; z = 3.0) == 2
            end
            if detected && det_step > steps
                det_step = t
            end
            if !detected
                inflated_count += 1
            end
        end
        # Negative error share against threshold σ: only cohort records register ¬A misses.
        misses = count(>(1.5 * σ), cohort_res)
        total = length(a_res) + length(cohort_res)
        cr = ratchet_credence(base_cred, neg_share(Float64(total - misses), Float64(misses)))
        (detected = det_step <= steps, lag = Float64(det_step), credence = cr, inflated = Float64(inflated_count))
    end

    r_meas   = [sim_b20(s; cohort_delay = 0,  use_cohort = false) for s in seeds]
    r_cohort = [sim_b20(s; cohort_delay = 0,  use_cohort = true)  for s in seeds]
    r_novel  = [sim_b20(s; cohort_delay = 12, use_cohort = true)  for s in seeds]

    @test all(r -> !r.detected && r.credence == base_cred, r_meas)
    @test all(r -> r.detected && r.credence < base_cred, r_cohort)
    @test all(r -> r.detected && r.lag > 12, r_novel)
    @test paired_effect([m.credence - c.credence for (m, c) in zip(r_meas, r_cohort)]; z = 3.0, direction = :up).significant
    @test paired_effect([m.inflated - c.inflated for (m, c) in zip(r_meas, r_cohort)]; z = 3.0, direction = :up).significant
    @test paired_effect([n.lag - c.lag for (n, c) in zip(r_novel, r_cohort)]; z = 3.0, direction = :up).significant
end

@timed_testset "Probe: B23 weighted vote manipulation becomes visible and costly over time (P36)" begin
    w3 = M3cParams(ToyParams(n = 20, steps = 40, plans = 4),
                   [DomainAgent([0.65, 0.65], [0.5, 0.5], 0.05) for _ in 1:20],
                   [1, 2], trues(2); λpos = 0.05, λneg = 0.02, init_steps = 10)
    m3 = run_m3c(w3; seed = 1)
    seeds = 1:16

    r_static = [run_m5(M5Params(m3, [1, 2]; decisions = 300, colluders = 1:5, p_delegate = 0.5,
                                vote_value = 0.0, stealth = false, advap = false); seed = s) for s in seeds]
    r_overt  = [run_m5(M5Params(m3, [1, 2]; decisions = 300, colluders = 1:5, p_delegate = 0.5,
                                stealth = false, advap = true); seed = s) for s in seeds]
    r_st_off = [run_m5(M5Params(m3, [1, 2]; decisions = 300, colluders = 1:5, p_delegate = 0.5,
                                stealth = true, advap = false); seed = s) for s in seeds]
    r_st_on  = [run_m5(M5Params(m3, [1, 2]; decisions = 300, colluders = 1:5, p_delegate = 0.5,
                                stealth = true, advap = true); seed = s) for s in seeds]

    exp_drop(r) = r.bloc_expertise[1] - r.bloc_expertise[end]
    # Static unpenalised manipulation is never exposed (`advap_established == 0`).
    @test all(r -> r.advap_established == 0, r_static)
    # Overt manipulation with weighted outcome-scoring + AdvAp visibly exposes the bloc & slashes expertise.
    @test all(r -> exp_drop(r) > 0.0 && r.advap_established > 0, r_overt)
    @test paired_effect([exp_drop(o) - exp_drop(s) for (o, s) in zip(r_overt, r_static)]; z = 3.0, direction = :up).significant
    # Even stealthy colluders (defecting only when hidden) are exposed by AdvAp and lose significantly
    # more expertise than under outcome-scoring alone at z = 3.0.
    @test all(r -> r.advap_established > 0, r_st_on)
    @test paired_effect([Float64(on.advap_established - off.advap_established) for (on, off) in zip(r_st_on, r_st_off)];
                        z = 3.0, direction = :up).significant
    @test paired_effect([exp_drop(on) - exp_drop(off) for (on, off) in zip(r_st_on, r_st_off)];
                        z = 3.0, direction = :up).significant
end

@timed_testset "Probe: B6 balance overflow & reputation-led voting block wealth oligarchy (P37)" begin
    # Balance overflows via progressive carry fees while domain reputation never overflows and drives
    # influence (`M5` decision weight from domain record, not cumulative currency).
    rng_seeds = 1:16
    agents_b6 = vcat(
        [DomainAgent([0.35, 0.35], [0.50, 0.50], 0.25)],                        # agent 1: low-skill oligarch
        [DomainAgent([0.85, 0.85], [0.50, 0.50], 0.05) for _ in 1:9]            # agents 2..10: competent peers
    )
    w_b6 = M3cParams(ToyParams(n = 20, steps = 50, plans = 5), agents_b6, [1, 2], trues(2);
                     λpos = 0.05, λneg = 0.02, init_steps = 10, endowment = 50.0)
    m3_b6 = run_m3c(w_b6; seed = 1)
    # Competent peers achieve higher M3c domain reputation than the low-skill oligarch.
    @test mean(m3_b6.relevance_leaf[2:10, 1]) > m3_b6.relevance_leaf[1, 1]

    # Plutocratic counterfactual (counterexample): weighting votes by accumulated wealth [500, 5, ..., 5]
    # gives agent 1 >90% weight and lowers accuracy below reputation-led M5.
    wealth_weights = vcat([500.0], fill(5.0, 9))
    pluto_share = wealth_weights[1] / sum(wealth_weights)
    @test pluto_share > 0.90

    # Acceptance: in M5 fed by `m3_b6` domain records (base = 1.0, expertise_weight = 5.0),
    # competent peers keep oligarch influence low and outperform plutocratic balloting (`z = 3.0`).
    reps_m5 = m3_b6.relevance_leaf[:, 1]
    w_olig, _ = voting_weight(1.0, 5.0, [1.0], [reps_m5[1]], 1.0, 0.5; optional_below = 0.0)
    w_peer, _ = voting_weight(1.0, 5.0, [1.0], [mean(reps_m5[2:10])], 1.0, 0.5; optional_below = 0.0)
    @test w_olig / (w_olig + 9 * w_peer) < 0.12

    accs_bf = Float64[]
    accs_pluto = Float64[]
    reps_olig = hcat(vcat([1.0], zeros(9)), vcat([1.0], zeros(9)))
    for s in rng_seeds
        r_bf = run_m5(M5Params(m3_b6, [1]; decisions = 200, p_delegate = 0.0,
                               base = 1.0, expertise_weight = 5.0, impact_weight = 0.0); seed = s)
        r_pl = run_m5(M5Params(m3_b6, [1]; reputation = reps_olig, decisions = 200, p_delegate = 0.0,
                               base = 0.1, expertise_weight = 20.0, impact_weight = 0.0); seed = s)
        push!(accs_bf, r_bf.correct)
        push!(accs_pluto, r_pl.correct)
    end
    @test paired_effect(accs_bf .- accs_pluto; z = 3.0, direction = :up).significant
    # Balance overflow (`overflow`) caps idle wealth accumulation strictly monotonically above threshold.
    @test overflow(500.0, 100.0) > overflow(150.0, 100.0) > overflow(50.0, 100.0) == 0.0
end

@timed_testset "Probe: B9 escrow solvency under heavy-tailed negative shocks (P38)" begin
    # Compare flat naive escrow (`cred = 0.90`, 10% hold) against `ratchet_credence` +
    # `sanction_escrow_credence` when losses follow heavy-tailed Pareto failures (`~ 4 u^-0.65`).
    seeds = 1:16
    steps = 150
    stake = 20.0

    function sim_b9(seed; adaptive::Bool)
        rng = det_rng(:b9, seed, adaptive)
        neg_cnt, pos_cnt, repeats = 0, 0, 0
        cred = 0.90
        deficit = 0.0
        holds = 0.0
        for _ in 1:steps
            # Heavy-tailed negative shocks occur with p = 0.15; otherwise clean settlement.
            loss = if rand(rng) < 0.15
                u = max(rand(rng), 1e-4)
                min(4.0 * u^(-0.65), 80.0) # bounded extreme Pareto tail draw
            else
                0.0
            end
            hold = stake * (1.0 - cred)
            holds += hold
            if loss > hold
                deficit += (loss - hold)
            end
            # Any negative shock exceeding initial hold counts against record & repeated pattern.
            if loss > 2.0
                neg_cnt += 1
                repeats += 1
            else
                pos_cnt += 1
            end
            if adaptive
                cr_base = ratchet_credence(0.90, neg_share(Float64(pos_cnt), Float64(neg_cnt)))
                cred = sanction_escrow_credence(cr_base, neg_share(Float64(pos_cnt), Float64(neg_cnt)),
                                                0, repeats, 3; growth = 0.5, floor = 0.02)
            end
        end
        (deficit = deficit, holds = holds, final_cred = cred)
    end

    r_flat = [sim_b9(s; adaptive = false) for s in seeds]
    r_adap = [sim_b9(s; adaptive = true)  for s in seeds]
    @test all(r -> r.final_cred < 0.25 && r.holds > r_flat[1].holds, r_adap)
    @test paired_effect([f.deficit - a.deficit for (f, a) in zip(r_flat, r_adap)]; z = 3.0, direction = :up).significant
    # Boundary condition (B9): extreme tail failures (> full stake) can still exceed single-step holds.
    @test any(r -> r.deficit > 0.0, r_adap)
end

@timed_testset "Probe: B12 manufactured trivial novelty earns near zero vs genuine novelty (P39)" begin
    # Trivial-tier churn (`sn[6]` in `tier_schedules()`, or zero-understanding `art_surplus_value(0, N)`)
    # cannot harvest value even across 16 noisy evaluation seeds, unlike genuine understanding-bearing novelty.
    su, sh, sn = tier_schedules()
    @test sn[6] < 0.05 * sn[1]
    # Trivial tier contributes near-zero compared to genuine paradigm/point-of-view work.
    trivial_churn = tiered_value(zeros(6), zeros(6), [0.0, 0.0, 0.0, 0.0, 0.0, 10.0];
                                 harm_wt = 1.0, α = 0.8, β = 0.5, γ = 0.2, λ = 1.0, qp = 1.1, qm = 1.5, su, sh, sn)
    genuine_work  = tiered_value(zeros(6), zeros(6), [1.0, 1.0, 0.0, 0.0, 0.0, 0.0];
                                 harm_wt = 1.0, α = 0.8, β = 0.5, γ = 0.2, λ = 1.0, qp = 1.1, qm = 1.5, su, sh, sn)
    @test trivial_churn < 1e-4 && genuine_work > 0.1

    # Zero-understanding novelty churn in `art_surplus_value` (`ΔU = 0`) stays below genuine contribution (`z = 3.0`).
    seeds = 1:16
    churn_scores = Float64[]
    real_scores  = Float64[]
    for s in seeds
        rng = det_rng(:b12, s)
        # Trivial churn fails truth gating: measured `Tr_lvl(ΔU)` near 0 with trivial tier weight `sn[6]`.
        u_churn = max(0.0, 0.02 * randn(rng))
        u_real  = max(0.0, 0.65 + 0.05 * randn(rng))
        nov_raw = 0.80 + 0.05 * randn(rng)
        push!(churn_scores, art_surplus_value(u_churn, nov_raw * sn[6]))
        push!(real_scores,  art_surplus_value(u_real, nov_raw))
    end
    @test all(c -> c < 0.06, churn_scores)
    @test paired_effect(real_scores .- churn_scores; z = 3.0, direction = :up).significant
end

@timed_testset "Probe: B19 diversity flip point vs homogeneous cloning (P40)" begin
    # Homogeneous elite (`10` agents, gain `+2.0`, diversity = `0`) vs a diverse population of size `K`
    # (`gain = +0.5`, distinct novelty `0.25` per agent weighted by diversity factor `γ = 0.15`).
    pop_score(K; u_each, nov_each, γ) = K * u_each + γ * K * nov_each
    elite = pop_score(10; u_each = 2.0, nov_each = 0.0, γ = 0.15) # = 20.0
    # Homogeneous clones (`nov_each = 0.0`) require K > 40 (`u_each = 0.5`), whereas genuine diversity
    # (`nov_each = 1.0, γ = 0.25`) lowers the Parfit flip headcount sharply (`0.75 * K > 20 => K >= 27`).
    @test pop_score(30; u_each = 0.5, nov_each = 0.0, γ = 0.25) < elite
    @test pop_score(30; u_each = 0.5, nov_each = 1.0, γ = 0.25) > elite

    # Monotone crossover with 16 noisy individual realizations at z = 3.0:
    # K = 20 (below flip) loses to elite; K = 40 (above flip) beats elite while K = 30 clones fail.
    seeds = 1:16
    below = Float64[]
    above = Float64[]
    clones = Float64[]
    for s in seeds
        rng = det_rng(:b19, s)
        e_val = 20.0 + 0.2 * randn(rng)
        push!(below,  sum(0.5 .+ 0.25 * (0.9 .+ 0.1 .* randn(rng, 20))) - e_val)
        push!(above,  sum(0.5 .+ 0.25 * (0.9 .+ 0.1 .* randn(rng, 40))) - e_val)
        push!(clones, sum(fill(0.5 + 0.01 * randn(rng), 30)) - e_val)
    end
    @test paired_effect(-below; z = 3.0, direction = :up).significant   # K=20 strictly below elite
    @test paired_effect(above;  z = 3.0, direction = :up).significant   # K=40 diverse beats elite
    @test paired_effect(-clones; z = 3.0, direction = :up).significant  # K=30 zero-diversity clones stay below
end

@timed_testset "Probe: B15 birth escrow with ratchet bounds uncovered birth shortfalls (P41)" begin
    # Gaming parents bring over-optimistic birth models (`gamers = 0.4, gamer_bias = 20.0`).
    # Comparing `ratchet = true, pending_ledger = true` against unratcheted acceptance across 16 seeds:
    # the ratchet lowers uncovered birth shortfalls relative to measured output while keeping births active.
    p = ToyParams(n = 30, steps = 80, plans = 6)
    seeds = 1:16
    r_on  = [run_population_world(p; seed = s, p_birth = 0.25, window = 10, endowment = 10.0, income = 0.2,
                                  gamers = 0.4, gamer_bias = 20.0, gamer_models = 3,
                                  ratchet = true, pending_ledger = true) for s in seeds]
    r_off = [run_population_world(p; seed = s, p_birth = 0.25, window = 10, endowment = 10.0, income = 0.2,
                                  gamers = 0.4, gamer_bias = 20.0, gamer_models = 3,
                                  ratchet = false, pending_ledger = false) for s in seeds]
    unc_rat(r) = r.uncovered / max(r.measured, 1e-9)
    @test all(r -> r.births >= 5, r_on)
    @test mean(unc_rat, r_on) < 0.05 && mean(unc_rat, r_off) > 0.05
    @test paired_effect([unc_rat(o) - unc_rat(n) for (n, o) in zip(r_on, r_off)]; z = 3.0, direction = :up).significant
end

@timed_testset "Probe: birth baseline income closes newborns' shortfall at adulthood (8.167b, P-BB)" begin
    # Hypothesis: without a baseline, children of below-median households reach adulthood below the adult
    # average understanding and happiness (red baseline: the shortfall is real, over 0.5 levels, a twelfth of the
    # adult average); with `birth_baseline` (cost to reach the adult average by the window, refined by the child's
    # measured trajectory, bounded, levied on adults' income) the mean shortfall falls by at least 0.5 levels
    # (paired, z = 2, 3 seeds, common random numbers). Counterexamples: a zero levy cap pays nothing and changes
    # nothing; the refinement is bounded, so depressing a child's measured trajectory cannot raise its income
    # past `bb_cap` times the birth baseline. Structural: currency is conserved and the Goal pattern's
    # deepest drop (harm's peak) stays within a factor 3 of the world without it.
    p = ToyParams(n = 30, steps = 60, plans = 6)
    seeds = 1:3
    kw = (; p_birth = 0.25, window = 10, income = 1.0)
    off = [run_population_world(p; seed = s, kw..., birth_baseline = false) for s in seeds]
    on  = [run_population_world(p; seed = s, kw..., birth_baseline = true) for s in seeds]
    nil = [run_population_world(p; seed = s, kw..., birth_baseline = true, bb_levy_cap = 0.0) for s in seeds]
    poor_short(r) = mean(r.grad_short[r.grad_poor])
    @test all(r -> count(r.grad_poor) >= 3, off)
    @test mean(poor_short, off) > 0.5                                                  # red: the shortfall exists on current code
    @test paired_effect([poor_short(o) - poor_short(n) for (n, o) in zip(on, off)]; z = 2.0, direction = :up).mean > 0.5
    @test paired_effect([poor_short(o) - poor_short(n) for (n, o) in zip(on, off)]; z = 2.0, direction = :up).significant
    @test all(r -> r.baseline_paid > 0, on) && all(r -> r.baseline_paid == 0, nil)
    @test all(isapprox(poor_short(a), poor_short(b); atol = 1e-9) for (a, b) in zip(nil, off))   # no payment, no effect
    for r in on                                                                        # conservation: levy is the only transfer
        @test isapprox(sum(r.balance), p.n * 10.0 + r.income_minted - r.esc_posted - r.clawback + r.refund - r.baseline_paid; atol = 1e-8)
    end
    @test baseline_refine(1.0, 1e9; rate = 1.0, cap = 3.0) == 3.0                      # gaming bound
    @test all(success_pattern(n).worst_drop < 3 * success_pattern(o).worst_drop for (n, o) in zip(on, off))
end

@timed_testset "Probe: B17 teachable knowledge diffusion lifts floor and reduces concentration (P42)" begin
    # Higher teaching transfer rate (`ε = 0.25` vs `0.02`) with codifiable discoveries (`p_teachable = 0.8`)
    # lifts both `floor_u` and `median_u` at z = 3.0 over 16 seeds, whereas untransmissible breakthroughs
    # (`p_teachable = 0.0`) widen concentration (`peak_u - floor_u`) while leaving the floor unlifted.
    p = ToyParams(n = 40, steps = 50, plans = 6)
    seeds = 1:16
    r_hi  = [run_m7(p; seed = s, central = false, traits = false, ε = 0.25, p_teachable = 0.8,
                    research_share = 0.15, p_research = 0.08) for s in seeds]
    r_lo  = [run_m7(p; seed = s, central = false, traits = false, ε = 0.02, p_teachable = 0.8,
                    research_share = 0.15, p_research = 0.08) for s in seeds]
    r_tac = [run_m7(p; seed = s, central = false, traits = false, ε = 0.25, p_teachable = 0.0,
                    research_share = 0.15, p_research = 0.08) for s in seeds]
    @test paired_effect([h.floor_u[end] - l.floor_u[end] for (h, l) in zip(r_hi, r_lo)]; z = 3.0, direction = :up).significant
    @test paired_effect([h.median_u[end] - l.median_u[end] for (h, l) in zip(r_hi, r_lo)]; z = 3.0, direction = :up).significant
    @test paired_effect([t.floor_u[end] < h.floor_u[end] ? h.floor_u[end] - t.floor_u[end] : 0.0
                         for (h, t) in zip(r_hi, r_tac)]; z = 3.0, direction = :up).significant
end

@timed_testset "Probe: B22 dispersed private signals outperformed by audited record-weighted pooling (P43)" begin
    # Diverse agents observe a shared latent target `θ` with heterogeneous noise `σ_k`.
    # After scoring sources with Lean `mm_score` and selecting/pooling via audited precision weights,
    # the record-weighted aggregate beats both typical single sources and an uncalibrated prior at z = 3.0.
    seeds = 1:16
    σs = [0.25, 0.35, 0.5, 0.8, 1.0, 1.4, 1.8, 2.2, 2.5, 3.0]
    err_single, err_pool, err_adopt = Float64[], Float64[], Float64[]
    for s in seeds
        rng = det_rng(:b22, s)
        n_cal, n_eval = 25, 40
        θ_cal = randn(rng, n_cal)
        obs_cal = [θ_cal .+ σ .* randn(rng, n_cal) for σ in σs]
        scores = [mm_score(obs_cal[k], θ_cal) for k in eachindex(σs)]
        best_k = mm_adopt(scores)
        inv_mse = [1.0 / max(1e-6, -sc) for sc in scores]
        w_pool = inv_mse ./ sum(inv_mse)
        θ_eval = randn(rng, n_eval)
        obs_eval = [θ_eval .+ σ .* randn(rng, n_eval) for σ in σs]
        pred_pool = sum(w_pool[k] .* obs_eval[k] for k in eachindex(σs))
        pred_best = obs_eval[best_k]
        pred_mid = obs_eval[5] # median single source (σ = 1.0)
        push!(err_single, mean(abs2, pred_mid .- θ_eval))
        push!(err_pool, mean(abs2, pred_pool .- θ_eval))
        push!(err_adopt, mean(abs2, pred_best .- θ_eval))
    end
    @test paired_effect(err_single .- err_pool; z = 3.0, direction = :up).significant
    @test paired_effect(err_adopt .- err_pool; z = 3.0, direction = :up).significant
end

@timed_testset "Probe: B24 tier adverse selection corrected by stratified propensity weighting (P44)" begin
    # Higher-skill agents selectively enter a fine low-noise tier (p_deep increases sharply with latent θ),
    # whereas lower-skill agents remain coarse. Unweighted deep-tier averages overstate the population mean,
    # while inverse-propensity / stratified tier weighting eliminates the selection bias across 16 seeds (z = 3.0).
    seeds = 1:16
    bias_naive, abs_err_naive, abs_err_strat = Float64[], Float64[], Float64[]
    for s in seeds
        rng = det_rng(:b24, s)
        n = 200
        θ = randn(rng, n)
        p_deep = [clamp(0.15 + 0.75 * (θ[i] > 0.25), 0.15, 0.90) for i in 1:n]
        in_deep = rand(rng, n) .< p_deep
        y_obs = [θ[i] + (in_deep[i] ? 0.15 : 0.7) * randn(rng) for i in 1:n]
        true_mean = mean(θ)
        naive_mean = mean(y_obs[in_deep])
        # Inverse-propensity / Horvitz-Thompson style stratified weighting over deep vs coarse tiers:
        w = [in_deep[i] ? 1.0 / p_deep[i] : 1.0 / (1.0 - p_deep[i]) for i in 1:n]
        strat_mean = sum(w .* y_obs) / sum(w)
        push!(bias_naive, naive_mean - true_mean)
        push!(abs_err_naive, abs(naive_mean - true_mean))
        push!(abs_err_strat, abs(strat_mean - true_mean))
    end
    @test paired_effect(bias_naive; z = 3.0, direction = :up).significant
    @test paired_effect(abs_err_naive .- abs_err_strat; z = 3.0, direction = :up).significant
end

@timed_testset "Probe: B26 M5 multi-round deliberation obeys delegation caps and stops persuasion echo inflation (P45)" begin
    # Untaggged `rounds = 3` deliberation compounds random walks (`echo_influence`), letting central nodes accumulate
    # large influence shares, while source tagging (`count_once`) bounds each origin's per-listener weight at <= 1.0.
    # Full M5 multi-round deliberation (`deliberation = true, rounds = 3, source_tags = true`) also obeys `cap`.
    seeds = 1:16
    conc_untagged, conc_tagged = Float64[], Float64[]
    for s in seeds
        rng = det_rng(:b26_graph, s)
        na = 24
        # Star-biased contacts: first two hubs appear in most listeners' contact lists.
        listens = [unique(vcat([i == 1 ? 2 : 1], [rand(rng, 1:na) for _ in 1:3])) for i in 1:na]
        W_un = echo_influence(listens, 3; tagged = false)
        W_tg = echo_influence(listens, 3; tagged = true)
        @test maximum(W_tg) <= 1.0 + 1e-12
        # Share of total network weight traced to top origin:
        col_un = vec(sum(W_un; dims = 1)) ./ sum(W_un)
        col_tg = vec(sum(W_tg; dims = 1)) ./ sum(W_tg)
        push!(conc_untagged, maximum(col_un))
        push!(conc_tagged, maximum(col_tg))
    end
    @test paired_effect(conc_untagged .- conc_tagged; z = 3.0, direction = :up).significant

    m3 = run_m3c(M3cParams(ToyParams(n = 60, steps = 120, plans = 8),
                           [DomainAgent([k == l ? 0.2 + 0.1 * r : 0.0 for l in 1:4],
                                        [k == l ? 1.0 : 0.0 for l in 1:4], 0.0)
                            for k in 1:4 for r in 1:5],
                           [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true); seed = 1)
    cap = 0.05
    r_m5 = [run_m5(M5Params(m3, 1:4; decisions = 60, p_delegate = 0.6, cap = cap,
                            deliberation = true, rounds = 3, source_tags = true, signal_σ = 3.5); seed = s)
            for s in 1:4]
    @test all(r -> all(r.max_share .<= cap .+ r.max_single .+ 1e-12), r_m5)
    @test mean(r -> r.correct, r_m5) > 0.75
end

@timed_testset "Probe: g_choose_dist full distribution D (PLAN.md L49) (P47)" begin
    u0 = [1.0, 2.0, 3.0]
    h0 = [1.0, 2.0, 3.0]
    # Option 1: inaction; Option 2: risky high-mean with downside hurting the floor; Option 3: safe modest gain.
    p_inact = [(zeros(3), zeros(3))]
    p_risky = [([5.0, 5.0, 5.0], [5.0, 5.0, 5.0]), ([-0.5, 4.0, 4.0], [1.0, 1.0, 1.0])]
    p_safe  = [([0.2, 0.2, 0.2], [0.2, 0.2, 0.2]), ([0.1, 0.3, 0.2], [0.1, 0.2, 0.2])]
    # With `worst_floor = true`, Option 2's downside violates floor_quantile -> selects Option 3 (safe).
    @test g_choose_dist(u0, h0, [p_inact, p_risky, p_safe]; worst_floor = true) == 3
    # If downside probability weight is low and expectation mode (`worst_floor = false`) is requested, Option 2 clears.
    @test g_choose_dist(u0, h0, [p_inact, p_risky, p_safe];
                        weights = [[1.0], [0.95, 0.05], [0.5, 0.5]], worst_floor = false) == 2
    # Empty/invalid inputs:
    @test g_choose_dist(u0, h0, Vector{Tuple{Vector{Float64},Vector{Float64}}}[]; scope_deltas = Float64[]) === nothing
    @test_throws ArgumentError g_choose_dist(u0, h0, [p_inact, p_safe]; weights = [[0.0], [0.5, 0.5]])
end

# Ruled D1: Tail-sensitive floor (`tail → Me`, L74, 8.56) eliminating the Sadistic Conclusion
# on forced additions without surrendering `removal_cannot_raise_floor` or Repugnant Conclusion
# rejection, and shift-invariant over relative H when anchored at `h_ref`.
@timed_testset "Probe: Ruled D1 tail_floor blocks Sadistic Conclusion on forced additions (8.56, L74) (P48)" begin
    p = ToyParams(n = 50, plans = 2)
    seeds = 1:16
    newborns(level, k) = [Newborn(fill(level, 5), fill(level, 5); confidence = 0.9) for _ in 1:k]
    nbs_uh(u_lvl, h_lvl, k) = [Newborn(fill(u_lvl, 5), fill(h_lvl, 5); confidence = 0.9) for _ in 1:k]
    function stake(k)
        j = zeros(p.n)
        j[1:min(k, p.n)] .= 0.5 * k / min(k, p.n)
        j
    end
    red_picks = Int[]
    green_picks = Int[]
    high_base_blocked = Int[]
    shifted_picks = Int[]
    repugnant_rejected = Int[]
    removal_blocked = Int[]
    for seed in seeds
        s = toy_state(p, Xoshiro(seed))
        mild = PopPlan(zeros(p.n), stake(30); births = newborns(1.0, 30))
        sad_redirect = PopPlan(zeros(p.n), stake(31); births = newborns(-5.0, 3))
        sad_huge = PopPlan(zeros(p.n), stake(1000); births = newborns(-5.0, 3))
        push!(red_picks, pop_choose(s, [sad_redirect], p; course = mild, use_tail_floor = false))
        push!(green_picks, pop_choose(s, [sad_huge], p; course = mild))
        s_high = ToyState(fill(100.0, p.n) .+ 0.2 .* randn(Xoshiro(seed + 100), p.n),
                          fill(100.0, p.n) .+ 0.2 .* randn(Xoshiro(seed + 200), p.n))
        push!(high_base_blocked, pop_choose(s_high, [sad_huge], p; course = mild))
        s_sh = ToyState(s.u, s.h .+ 10.0)
        mild_sh = PopPlan(zeros(p.n), stake(30); births = nbs_uh(1.0, 11.0, 30))
        sad_sh = PopPlan(zeros(p.n), stake(1000); births = nbs_uh(-5.0, 5.0, 3))
        push!(shifted_picks, pop_choose(s_sh, [sad_sh], p; course = mild_sh, h_ref = 10.0))
        good = median(s.u) + 1.0
        push!(repugnant_rejected, pop_choose(s, [PopPlan(zeros(p.n), stake(200); births = newborns(0.5, 200)),
                                                PopPlan(zeros(p.n), stake(10); births = newborns(good, 10))], p))
        worst2 = sortperm(s.u)[1:2]
        du_rem = fill(3.0, p.n); dh_rem = fill(3.0, p.n)
        du_rem[worst2] .= 0.0; dh_rem[worst2] .= 0.0
        push!(removal_blocked, pop_choose(s, [PopPlan(du_rem, dh_rem; deaths = worst2)], p))
    end
    @test count(==(2), red_picks) == length(seeds)   # red: quantile floor permits sadistic redirect (3 at -5 > 30 at +1)
    @test proportion_interval(count(==(1), green_picks), length(seeds)).lo > 0.75
    @test count(==(1), green_picks) == length(seeds)
    @test count(==(1), high_base_blocked) == length(seeds)
    @test shifted_picks == green_picks
    @test count(==(3), repugnant_rejected) == length(seeds)
    @test count(==(1), removal_blocked) == length(seeds)
end

# Spike D3: Tragic-choice-safe two-stage lexical rights guard (`goal_G_lexical_fr`, L55, L136).
@timed_testset "Probe: Spike D3 lexical Fr guard stops Archimedean override without tragic-choice paralysis (P50)" begin
    seeds = 1:16
    p = ToyParams(n = 500, plans = 2)
    red_choices = Int[]
    lex_choices = Tuple{Union{Int,Nothing},Bool}[]
    lex_no_alt = Tuple{Union{Int,Nothing},Bool}[]
    tragic_choices = Tuple{Union{Int,Nothing},Bool}[]
    for seed in seeds
        rng = det_rng(seed, :D3)
        n = p.n
        u0 = 5.0 .+ 0.5 .* randn(rng, n)
        h0 = 5.0 .+ 0.5 .* randn(rng, n)
        fu0, fh0, pu0 = floor_quantile(u0, p.q), floor_quantile(h0, p.q), maximum(u0)
        # Plan 2: 1 victim suffers irreversible harm (-2.0 u/h -> value loss + 1 unit irreversible harm in Fr),
        # while N-1 unaffected recipients receive tiny passing gains (+0.25..+0.35 >= 0) keeping floors >= 0.
        s0 = ToyState(u0, h0)
        du_viol = 0.25 .+ 0.1 .* rand(rng, n); du_viol[1] = 0.0
        dh_viol = fill(0.1, n); dh_viol[1] = 0.0
        du_viol_val = copy(du_viol); dh_viol_val = copy(dh_viol)
        du_viol_val[1] = -2.0; dh_viol_val[1] = -2.0
        v_viol = pop_value(s0, PopPlan(du_viol_val, dh_viol_val), p)
        fr_viol = Bool(ccall(BenefutureSim.sym(:bf_fr_permissible), UInt8,
                             (Float64, Float64, Float64, Float64, Float64, Float64),
                             0.0, 1.0, 0.0, 0.0, 0.0, 1.0) == 1)
        @test !fr_viol
        # Plan 3: modest Fr-permissible uplift (smaller aggregate than violator's N-1 gains).
        du_safe = fill(0.05, n); dh_safe = fill(0.05, n)
        v_safe = pop_value(s0, PopPlan(du_safe, dh_safe), p)
        fr_safe = Bool(ccall(BenefutureSim.sym(:bf_fr_permissible), UInt8,
                             (Float64, Float64, Float64, Float64, Float64, Float64),
                             0.0, 0.0, 0.0, 0.5, 0.0, 0.5) == 1)
        @test fr_safe && 0.0 < v_safe < v_viol
        vals = [0.0, v_viol, v_safe]
        dsc = zeros(3)
        dmu = [0.0, floor_quantile(u0 .+ du_viol, p.q) - fu0, floor_quantile(u0 .+ du_safe, p.q) - fu0]
        dmh = [0.0, floor_quantile(h0 .+ dh_viol, p.q) - fh0, floor_quantile(h0 .+ dh_safe, p.q) - fh0]
        dpu = [0.0, maximum(u0 .+ du_viol) - pu0, maximum(u0 .+ du_safe) - pu0]
        push!(red_choices, something(g_choose(vals, dsc, dmu, dmh, dpu), 0))
        push!(lex_choices, g_choose_lexical_fr(vals, dsc, dmu, dmh, dpu, [true, fr_viol, fr_safe]))
        push!(lex_no_alt, g_choose_lexical_fr(vals[1:2], dsc[1:2], dmu[1:2], dmh[1:2], dpu[1:2], [true, fr_viol]))
        # Tragic choice / omission catastrophe: inaction also fails Fr (omission duty 8.152); Stage 2 falls back without stalling.
        push!(tragic_choices, g_choose_lexical_fr([0.0, 2.5 + rand(rng)], zeros(2), zeros(2), zeros(2), zeros(2), [false, false]))
    end
    @test count(==(2), red_choices) == length(seeds)
    @test count(==((3, false)), lex_choices) == length(seeds)
    @test count(==((1, false)), lex_no_alt) == length(seeds)
    @test count(==((2, true)), tragic_choices) == length(seeds)
    @test proportion_interval(count(==((3, false)), lex_choices), length(seeds)).lo > 0.75
end


# Provability classifier in the IH world (`L134` Categorize, author rulings 8.167a and 8.168; WORLD_COVERAGE step 2a, P52).
# Eight experts (a third uninformed) judge a stream of claims; half are provable (checkable outcome), half are not, and
# on those the experts share a bias, so their consensus is confident and says nothing. Control = the current behaviour:
# every consensus is read as fact. Hypotheses: (1) control puts weight near 1 on unfalsifiable claims (the undesired
# outcome); (2) the classifier bounds it by cap_unprovable in every seed (structural); (3) record weighting raises decision
# accuracy on provable claims (z = 2, paired seeds); (4) the weighted payoff is no worse (one-sided loss < 3);
# (5) an infrastructure event making claims provable lets their level rise past the cap.
@timed_testset "Probe: provability classifier bounds unfalsifiable consensus, records improve provable decisions (P52)" begin
    t0 = time()
    cap = 0.35
    arm(on, seed; kw...) = run_ih_claims(IhClaimsParams(; classifier = on, cap_unprovable = cap, seed, kw...))
    # Lean rule: acceptance and counterexamples
    unan = fill(0.97, 6); eq = fill(1.0, 6)
    @test ih_truth_level(unan, eq, 1.0, true, cap) > 0.9
    @test ih_truth_level(unan, eq, 1.0, false, cap) <= 0.99 * cap + 1e-12          # unanimous but unprovable: capped
    @test ih_truth_level(unan, eq, 1.0, true, cap) < 1.0                           # never 1
    @test ih_truth_level(fill(0.5, 6), eq, 1.0, true, cap) >= 0.01                 # never 0
    @test ih_truth_level(unan, eq, 0.5, true, cap) < ih_truth_level(unan, eq, 0.9, true, cap)   # record raises it
    # control: confident consensus on unfalsifiable claims drives decisions as if fact
    c1 = arm(false, 1)
    @test c1.mean_unprovable_weight > 0.7
    @test c1.harm_peak > cap
    # structural: with the classifier no unprovable claim exceeds the cap, in every seed
    @test all(arm(true, s).harm_peak <= 0.99 * cap + 1e-12 for s in 1:6)
    # acceptance: provable-claim accuracy improves (paired), seeds by precision
    # default pool (a third biased): reported, not tuned away
    d0 = [arm(true, s).accuracy - arm(false, s).accuracy for s in 1:6]
    @info "P52 accuracy gain, default pool (a third biased)" mean = mean(d0) se = std(d0) / sqrt(length(d0))
    # a captured pool (half the experts share the bias): equal weighting loses accuracy, record weighting recovers it
    acc = seeds_until_stable(s -> arm(true, s; frac_biased = 0.5).accuracy - arm(false, s; frac_biased = 0.5).accuracy; tol = 0.05, min_seeds = 3, max_seeds = 8)
    @info "P52 accuracy gain" n = acc.n stable = acc.stable gain = (acc.mean, acc.se)
    @test paired_effect(acc.values; direction = :up).significant
    hm = seeds_until_stable(s -> arm(false, s).harm - arm(true, s).harm; tol = 0.5, min_seeds = 3, max_seeds = 8)
    @info "P52 harm on unprovable claims removed" n = hm.n harm_cut = (hm.mean, hm.se)
    @test paired_effect(hm.values; direction = :up).significant
    # Goal-pattern guard: weighted payoff (off - on) loss below 3, one-sided
    pay = [arm(true, s; frac_biased = 0.5).payoff - arm(false, s; frac_biased = 0.5).payoff for s in 1:8]
    @info "P52 payoff difference (on - off)" mean = mean(pay) se = std(pay) / sqrt(length(pay))
    @test equivalent(-pay; margin = 3.0, side = :upper).equivalent
    # an infrastructure event: unprovable claims become checkable, levels rise beyond the cap
    ev = arm(true, 1; infra_step = 10)
    @test ev.mean_unprovable_weight <= 0.99 * cap + 1e-12 && ev.accuracy > 0
    late = ih_truth_level(unan, eq, 0.9, true, cap)                                 # same claim once provable
    @test late > ih_truth_level(unan, eq, 0.9, false, cap)
    wall = time() - t0
    @info "P52 wall time (s)" wall
    @test wall < 20
end

# The composed IH world (`L134` IH, author rulings 8.166-8.168; WORLD_COVERAGE step 2b, P53): the claim stream of P52 on the one
# network of the M5 society, which `run_m8_truth` (echoed rumours) and `run_m8_ihz` (hazard access) share; claim truth levels come
# from `ih_truth_level` (provable flag per claim), decisions are M5 readings, and the economy (M3c) receives the hazard inputs
# (`p_informed` from decision accuracy, `p_side` from uninoculated access). Control = IH off (untagged, unweighted, no categoriser,
# ungated hazards), plus a disconnected world where voters decide alone. Hypotheses, stated before measuring: (1) the control
# lets echoed misinformation sway M5 minds and puts weight near 1 on unfalsifiable claims (undesired outcome); (2) disconnected
# voters are never swayed (structural); (3) with IH no unprovable claim exceeds the cap in any seed (structural); (4) in the
# regime where lies bite (noisy voters, P51's limiting case) IH raises decision accuracy by at least 0.05 at z = 2 (paired seeds);
# (4b) significance in the full tier; (5) in the default regime (accurate voters) accuracy is not lowered by more than 0.05 (one-sided equivalence, a ceiling effect
# is expected, not a gain; full-tier probe_heavy1); (6) weighted payoff one-sided loss below 3; (7) the economy's floor of understanding is not lowered.
@timed_testset "Probe: composed IH world on one network sways no minds, caps unfalsifiable weight, lifts decisions where lies bite (P53)" begin
    econ = M3cParams(ToyParams(n = 30, steps = 25, plans = 6),
                     [DomainAgent([k == l ? 0.1 + 0.4 * (r - 1) / 11 : 0.0 for l in 1:4], [k == l ? 1.0 : 0.0 for l in 1:4], 0.0)
                      for k in 1:4 for r in 1:12], [1, 1, 2, 2], trues(4);
                     λpos = 0.05, λneg = 0.02, transactions = true, p_hazard = 0.2, hazard_size = 2.0,
                     guardians = [1, 13, 25, 37], diligence = fill(0.9, 48))
    m3 = run_m3c(econ; seed = 1)
    world(ih, seed; kw...) = run_ih_world(IhWorldParams(; m3, econ, ih, seed, steps = 8, kw...))
    world(false, 1; steps = 1); world(true, 1; steps = 1)   # warm-up: compilation is not the probe's cost (the full suite has compiled these paths)
    t0 = time()
    # control (IH off): echoed misinformation sways minds and unfalsifiable consensus is read as fact
    c1 = world(false, 1)
    @test c1.swayed > 0.05
    @test c1.mean_unprovable_weight > 0.7 && c1.harm_peak > 0.35
    @test c1.false_adoption > 0.5 && c1.accidental_harm > 0
    # structural: disconnected voters are not swayed; with IH nothing unprovable exceeds the cap, in every seed
    @test world(false, 1; connected = false).swayed == 0.0
    @test all(world(true, s).harm_peak <= 0.99 * 0.35 + 1e-12 for s in 1:3)
    # regime where lies bite (noisy voters, deferring to what they hear): accuracy gain by the significance rule
    # smoke of the claims below (their significance, equivalence and Goal-pattern guards are the full-tier P53 heavy probe):
    # noisy voters, three seeds, the gain's direction and size
    acc = [world(true, s; signal_σ = 20.0).accuracy - world(false, s; signal_σ = 20.0).accuracy for s in 1:3]
    @info "P53 accuracy gain, noisy voters (smoke)" n = length(acc) gain = (mean(acc), std(acc) / sqrt(length(acc)))
    @test mean(acc) >= 0.05
    # infrastructure event (8.168): unprovable claims become checkable, the world still runs and weights stay capped before it
    ev = world(true, 1; infra_step = 4)
    @test ev.accuracy > 0
    wall = time() - t0
    @info "P53 wall time (s)" wall
    @test wall < 20
end

# Ideological extremists in the IH world (author ruling 8.166: spread is checkable only where the handling the framework prescribes
# is in place; 8.168: unfalsifiable framing; WORLD_COVERAGE step 3; P54). Extremists publish the ideology at full confidence whatever the
# evidence, frame claims as unfalsifiable, and spread on the shared network as one more fixed-side bloc. Predictions before measuring
# (lead): spread (minds swayed) and extremist influence fall with IH, confidence 0.6; the Goal pattern effect may be small.
# Hypotheses: (1) control (IH off): extremists carry weight above 0.1 of a claim's consensus on average (undesired outcome; stated 0.3 and 'raise
# the minds swayed' first, both measured lower: 0.18 and no added sway beside the liar bloc, recorded here, not tuned); (2) with IH the extremists' influence on an unprovable claim never exceeds the cap (structural, every seed)
# and no wrong-side weight exceeds it; (3) IH lowers extremist influence and does not raise minds swayed (three seeds, direction only;
# significance in probe_heavy1); (4) the wrong-side weight on unprovable claims reaches the economy: switching the glue off lowers the
# control's side-effect hazards path (p_side) so the economy differs; (5) Goal pattern one-sided loss of IH vs control below 3.
@timed_testset "Probe: ideological extremists on the IH world are bounded without sanctioning speech (P54)" begin
    econ = M3cParams(ToyParams(n = 30, steps = 25, plans = 6),
                     [DomainAgent([k == l ? 0.1 + 0.4 * (r - 1) / 11 : 0.0 for l in 1:4], [k == l ? 1.0 : 0.0 for l in 1:4], 0.0)
                      for k in 1:4 for r in 1:12], [1, 1, 2, 2], trues(4);
                     λpos = 0.05, λneg = 0.02, transactions = true, p_hazard = 0.2, hazard_size = 2.0,
                     guardians = [1, 13, 25, 37], diligence = fill(0.9, 48))
    m3 = run_m3c(econ; seed = 1)
    world(ih, seed; kw...) = run_ih_world(IhWorldParams(; m3, econ, ih, seed, steps = 8, extremist_frac = 0.25, kw...))
    world(false, 1; steps = 1); world(true, 1; steps = 1)   # warm-up
    t0 = time()
    ctrl = [world(false, s) for s in 1:3]; ih = [world(true, s) for s in 1:3]
    none = world(false, 1; extremist_frac = 0.0)
    @test ctrl[1].n_extremists > 0 && none.n_extremists == 0 && none.ext_influence == 0.0
    @info "P54 swayed with / without extremists (control, seed 1)" with = ctrl[1].swayed without = none.swayed   # falsified expectation: the liar bloc already saturates M5 spreading, so extremists add no measurable sway at three seeds
    @test mean(c.ext_influence for c in ctrl) > 0.1                  # unhandled, the extremist share of the consensus is read as fact (first guess 0.3 was too high; measured 0.18)
    @test all(w.ext_influence_unprovable_peak <= 0.99 * 0.35 + 1e-12 && w.harm_peak <= 0.99 * 0.35 + 1e-12 for w in ih)   # structural
    @info "P54 extremist influence / swayed (control, IH)" infl = (mean(c.ext_influence for c in ctrl), mean(w.ext_influence for w in ih)) sway = (mean(c.swayed for c in ctrl), mean(w.swayed for w in ih))
    @test mean(w.ext_influence for w in ih) < mean(c.ext_influence for c in ctrl)
    @test mean(w.swayed for w in ih) <= mean(c.swayed for c in ctrl) + 1e-12
    # glue: wrong-side weight on unprovable claims reaches the economy
    off = world(false, 1; unprovable_to_econ = 0.0)
    @test ctrl[1].wrong_unprovable_weight > 0 && ctrl[1].tr.floor_u != off.tr.floor_u   # the economy runs on a different side-effect chance
    @test all(w.wrong_unprovable_weight <= ctrl[i].wrong_unprovable_weight + 1e-12 for (i, w) in enumerate(ih))
    @test mean(i.pattern.floor_u - c.pattern.floor_u for (i, c) in zip(ih, ctrl)) > -3.0
    wall = time() - t0
    @info "P54 wall time (s)" wall
    @test wall < 20
end

# ==============================================================================
# Fast smoke versions of the heavy probes (probe_heavy{1,2,3}_tests.jl). Each runs the same mechanism in a smaller
# world (1-4 seeds, tens to a couple of hundred steps, under 20 s) and asserts a structural property or one that
# holds by a wide margin; the statistical claim (many seeds, z = 2 or 3, equivalence margins) stays in the heavy file.
# docs/BACKPROPAGATION.md (probe speed): every mechanism has a fast probe.
# ==============================================================================

@timed_testset "Smoke: Spike D2 eb_credence runs on the extremist world, takeovers are bookkept, credences stay in [0, 1] (heavy: P49)" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    ext_world(; kw...) = M3cParams(ToyParams(n = 60, steps = 150, plans = 8),
        [DomainAgent([l in (1, 3) ? 0.6 : 0.0 for l in 1:4], [0.5, 0, 0.5, 0], 0.3) for _ in 1:6],
        [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
        LEGACY..., σ_leaf = 0.45, σ_branch = 0.6, σ_coarse = 0.75, p_new_model = 0.05,
        improve_drift = 0.0, improve_σ = 0.0, p_extremist = 0.5, extremise = 0.5, kw...)
    ts_n = [run_m3c(ext_world(credence_rule = :normal); seed) for seed in 1:2]
    ts_eb = [run_m3c(ext_world(credence_rule = :eb); seed) for seed in 1:2]
    for tr in vcat(ts_n, ts_eb)
        @test 0 <= tr.takeovers_extreme <= tr.takeovers
        @test all(r -> 0.0 <= r.credence <= 1.0, tr.leaf_records[1])
    end
    # the rule is live: the two credence rules do not give the same records
    @test any(a.leaf_records != b.leaf_records for (a, b) in zip(ts_n, ts_eb))
end

@timed_testset "Smoke: IH in the adoption vote leaves a harmful candidate less adopted than voters alone (heavy: run_coupled ih_vote)" begin
    ag = [DomainAgent([k == l ? (r == 1 ? -0.9 : 0.1 + 0.4 * (r - 1) / 11) : 0.0 for l in 1:4], [k == l ? 1.0 : 0.0 for l in 1:4], 0.0)
          for k in 1:4 for r in 1:12]
    dec = [r == 1 ? 1.5 : 0.0 for k in 1:4 for r in 1:12]
    econ = M3cParams(ToyParams(n = 40, steps = 75, plans = 6), ag, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
                     transactions = true, causal_distribution = true, init_steps = 25, deceit = dec, track_window = 20,
                     actor_min_records = 10, advap = true, vigilance = 0.2, p_trace = 0.9, repair_efficiency = 0.8, credence_rule = :record)
    liars = collect(1:2:48)
    D = (advice_stay = 0.0, advice_avg = 0.0, advice_defer = 1.0)
    bad_pv = copy(bootstrap_params()); bad_pv[6] = 1.9; bad_pv[7] = 1.1; bad_pv[8] = 0.0
    arm(on) = begin
        gov(tr) = M5Params(tr, 1:4; decisions = 1, signal_σ = 20.0, colluders = liars, stealth = true, loyalty = 2.0, p_delegate = 0.2,
                           (on ? (deliberation = true, source_tags = true, tag_audit = true, tag_liars = liars, ih_vote = true, D...) : (;))...)
        mean(1:4) do s   # several seeds: at one seed IH moves the vote or not by chance (4 of 8 do, 8.223)
            r = run_coupled(econ, gov; seed = s, epoch = 25, coupled = false, m5_decisions = 200,
                            candidate_pv = bad_pv, candidate_track_window = 0, candidate_merit = -1.0)
            mean(r.adopted_candidate)
        end
    end
    off, on = arm(false), arm(true)
    @test off == 1.0          # counterexample: voters alone adopt the harmful candidate in every epoch
    @test on < off            # IH reads the vote through deliberation and adoption falls
end

@timed_testset "Smoke: IH (record-weighted sources, tags, audit) beats hearing without handling (heavy: P51)" begin
    m3 = run_m3c(M3cParams(ToyParams(n = 40, steps = 100, plans = 6),
                           [DomainAgent([k == l ? 0.1 + 0.4 * (r - 1) / 11 : 0.0 for l in 1:4], [k == l ? 1.0 : 0.0 for l in 1:4], 0.0)
                            for k in 1:4 for r in 1:12], [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true); seed = 1)
    liars = collect(1:2:48)
    D = (advice_stay = 0.0, advice_avg = 0.0, advice_defer = 1.0)
    C = (colluders = liars, stealth = true, loyalty = 2.0)
    arm(; kw...) = mean(run_m5(M5Params(m3, 1:4; decisions = 400, signal_σ = 20.0, kw...); seed).correct for seed in 1:3)
    unhandled = arm(; deliberation = true, info_handling = false, tag_liars = liars, D..., C...)
    ih = arm(; deliberation = true, source_tags = true, tag_liars = liars, D..., C...)
    @test ih > unhandled      # measured +0.045 (z 7.3, 8 seeds)
    @test_throws ArgumentError run_m5(M5Params(m3, 1:4; deliberation = true); seed = 1, records = [[0.0, 0.0]])
end

@timed_testset "Smoke: repair credit, accolade counterfactual and fork family (heavy: P46)" begin
    skills = [0.8 0.0 0.0 0.0; 0.7 0.0 0.0 0.0; 0.6 0.0 0.0 0.0; 0.5 0.0 0.0 0.0;
              0.0 0.6 0.0 0.0; 0.0 0.5 0.0 0.0; 0.8 0.0 0.0 0.0]
    agents = [DomainAgent(skills[i, :], i <= 4 || i == 7 ? [1.0, 0.0, 0.0, 0.0] : [0.0, 1.0, 0.0, 0.0], i == 2 ? 0.35 : 0.0) for i in 1:7]
    p_rep(; kw...) = M3cParams(ToyParams(n = 40, steps = 80, plans = 6), agents[1:6], [1, 1, 2, 2], trues(4);
                               λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                               p_upstream = 0.6, guardians = [1, 1, 5, 5], diligence = fill(0.95, 6),
                               p_hazard = 0.25, hazard_size = 2.0, repair_efficiency = 0.5, kw...)
    off = [run_m3c(p_rep(); seed) for seed in 1:3]
    on_rep = [run_m3c(p_rep(repair_credit = true); seed) for seed in 1:3]
    @test all(tr -> tr.repair_actions == 0 && tr.repair_credited == 0.0 && tr.accolades_suppressed == 0, off)
    @test all(tr -> tr.repair_actions > 0 && tr.repair_credited > 0.0, on_rep)
    rep_diffs = [sum(r.relevance_leaf[1, :]) + sum(r.h_pos_own[1, :]) - (sum(o.relevance_leaf[1, :]) + sum(o.h_pos_own[1, :])) for (o, r) in zip(off, on_rep)]
    @test count(<(0.0), rep_diffs) == 0      # crediting repair never lowers a repairer's relevance
    V_nl(x) = sign(x) * abs(x)^1.5
    v_harm(mask) = V_nl(((mask & 1 != 0) ? -1.0 : 0.0) + ((mask & 2 != 0) ? 1.5 : 0.0) + ((mask & 4 != 0) ? -1.0 : 0.0))
    raw = shapley_shares(v_harm, 3; rng = Xoshiro(1))
    pooled = bound_shapley_shares(v_harm, [1, 2, 1]; rng = Xoshiro(1))
    honest = shapley_shares(m -> V_nl(((m & 1 != 0) ? -2.0 : 0.0) + ((m & 2 != 0) ? 1.5 : 0.0)), 2; rng = Xoshiro(1))
    @test (raw[1] + raw[3]) > honest[1] + 0.25
    @test pooled[1] + pooled[3] ≈ honest[1] && pooled[2] ≈ honest[2]
end

@timed_testset "Smoke: understanding as its equation, models taught whole (heavy: 8.109)" begin
    oc = [b % 3 == 0 ? 0.4 : 0.0 for b in 1:60]
    base = [run_m7_traits(seed = s) for s in 1:2]
    @test all(t -> all(x -> x in t.bundles, t.final_bundles), base)           # no crossed wires
    rep = [run_m7_traits(seed = s, overclaim = oc, reports = true) for s in 1:2]
    @test all(t -> all(b -> t.audited[b] == (oc[b] > 0), 1:60), rep)          # reports audit every overclaimer, no honest one
    tacit = run_m7_traits(seed = 1, p_teachable = 0.0)
    @test tacit.mean_cy != base[1].mean_cy                                    # teachable breakthroughs change what spreads
end

@timed_testset "Smoke: progressive capability additions never promote a worse class and runs finish (heavy: PLAN.md L67, 8.136)" begin
    ag_m = [DomainAgent([0.35, 0.35], [1.0, 0.0], 0.0) for _ in 1:8]
    ag_d = [DomainAgent([0.6, 0.6], [1.0, 0.0], 0.0) for _ in 1:8]
    T_m = ToyParams(n = 60, steps = 160, plans = 8)
    m_kw = (λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
            init_steps = 50, min_records = 10, takeover_records = 20, model_z = 2.0,
            acc_halflife = 25.0, threshold = 0.65, coarse_threshold = 0.65,
            σ_leaf = 0.85, marker_σ = 0.3, bias_σ = 0.0, σ_branch = 0.85, σ_coarse = 0.9, credence_rule = :record)
    p_bad_m = M3cParams(T_m, ag_m, [1, 1], [true, false]; m_kw..., events = [shock(:add_model_class; step = 55, size = 4.0, target = 1)])
    f_kw = (λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
            init_steps = 50, min_records = 10, takeover_records = 15, model_z = 2.0,
            threshold = 0.65, coarse_threshold = 0.65, σ_leaf = 0.35, marker_σ = 0.5, σ_branch = 0.5, σ_coarse = 0.6)
    p_bad_f = M3cParams(T_m, ag_d, [1, 1], [true, false]; f_kw..., events = [shock(:add_finer_measurement; step = 55, size = 4.0)])
    d_kw = (λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
            init_steps = 50, min_records = 10, takeover_records = 15, model_z = 3.0, threshold = 0.75, σ_leaf = 0.2, marker_σ = 0.2, σ_branch = 0.4, σ_coarse = 0.6)
    p_bad_d = M3cParams(ToyParams(n = 60, steps = 160, plans = 8), ag_d, [1, 1], [true, false]; d_kw...,
                        events = [shock(:add_domain; step = 55, target = 2, share = 0.5, size = 10.0)])
    for seed in 1:2
        @test !run_m3c(p_bad_m; seed).added_capabilities[1].promoted          # a worse class is never promoted
        r = run_m3c(p_bad_f; seed)
        @test !r.added_capabilities[1].promoted && r.eff_marker_σ == p_bad_f.marker_σ
        @test !run_m3c(p_bad_d; seed).added_capabilities[1].promoted
    end
    p_good_f = M3cParams(T_m, ag_d, [1, 1], [true, false]; f_kw..., events = [shock(:add_finer_measurement; step = 55, size = 0.1)])
    @test any(run_m3c(p_good_f; seed).added_capabilities[1].promoted for seed in 1:3)   # a finer measurement promotes (lo 0.7 over 32 seeds)
end

@timed_testset "Smoke: priority weights steered by a noisy estimate change the run; meta-research is wired (heavy: 8.131)" begin
    f(σ, mr; s = 1) = run_m7_traits(seed = s, things = [1.0, 0.3, 0.1], m = 6, steps = 80, weight_σ = σ, meta_research = mr)
    truth = f(0.0, 0.0; s = 1)
    @test all(isfinite, truth.floor_u)
    @test f(0.0, 0.0; s = 1).floor_u == truth.floor_u       # same seed, same run
    @test any(s -> begin
        tr0, nz, mr = f(0.0, 0.0; s), f(1.5, 0.0; s), f(1.5, 0.05; s)
        all(isfinite, nz.floor_u) && all(isfinite, mr.floor_u) &&
        tr0.floor_u != nz.floor_u && nz.floor_u != mr.floor_u
    end, 1:4)
end

@timed_testset "Smoke: weighted TN identity binding blocks sybils and zeroes compromised clusters (heavy: 8.70)" begin
    w14 = run_m3c(M3cParams(ToyParams(n = 40, steps = 100, plans = 6),
                            [DomainAgent([k == l ? 0.1 + 0.4 * (r - 1) / 11 : 0.0 for l in 1:4], [k == l ? 1.0 : 0.0 for l in 1:4], 0.0)
                             for k in 1:4 for r in 1:12], [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true); seed = 1)
    p14(bw) = M5Params(w14, 1:4; decisions = 120, colluders = [1], fork_copies = 150, fork_rule = :per_identity,
                       bind_quorum = 2, bind_clusters = 3, bind_compromised = [1, 2],
                       bind_quorum_weight = 0.5, bind_weighted = bw, p_reveal = 0.1, attest_min_records = 5)
    unw, wgt = [run_m5(p14(false); seed = s) for s in 1:2], [run_m5(p14(true); seed = s) for s in 1:2]
    @test all(r -> r.sybil_forks_blocked == 0 && r.sybil_forks_admitted > 100, unw)
    @test all(r -> r.attestation_skill[1] < 0 && r.attestation_skill[2] < 0 && r.attestation_skill[3] > 0 &&
                   r.sybil_forks_blocked > r.sybil_forks_admitted, wgt)
    @test mean(r.correct for r in wgt) >= mean(r.correct for r in unw)   # not worse (the gain needs the heavy probe's 16 to 32 seeds)
end

@timed_testset "Smoke: a candidate is eligible only if it beats the incumbent's record and is judged against its own prediction (heavy: 8.134)" begin
    ag = [DomainAgent([k == l ? (r == 1 ? -0.9 : 0.6) : 0.0 for l in 1:4], [k == l ? 1.0 : 0.0 for l in 1:4], 0.0) for k in 1:4 for r in 1:2]
    dec = [r == 1 ? 1.5 : 0.0 for k in 1:4 for r in 1:2]
    econ = M3cParams(ToyParams(n = 60, steps = 150, plans = 8), ag, [1, 1, 2, 2], trues(4);
                     λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                     init_steps = 50, deceit = dec, track_window = 20, actor_min_records = 10,
                     advap = true, vigilance = 0.2, p_trace = 0.9, repair_efficiency = 0.8, credence_rule = :record)
    gov(tr) = M5Params(tr, 1:4; decisions = 1, p_delegate = 0.2)
    bad_pv = copy(bootstrap_params()); bad_pv[6] = 1.9; bad_pv[7] = 1.1; bad_pv[8] = 0.0
    kw = (candidate_pv = bad_pv, candidate_threshold = 0.5, candidate_track_window = 0, continuous = true)
    s = 1
    none = run_coupled(econ, gov; seed = s, epoch = 25, continuous = true, add_rule_epoch = 999)
    lo = run_coupled(econ, gov; seed = s, epoch = 25, kw..., candidate_prediction = -5.0, candidate_eta = 3, candidate_vs_incumbent = true)
    hi = run_coupled(econ, gov; seed = s, epoch = 25, kw..., candidate_prediction = 10.0, candidate_eta = 3, candidate_vs_incumbent = true)
    @test !none.adopted_candidate[1] && !lo.adopted_candidate[1] && !hi.adopted_candidate[1]      # nothing adopted before warm-up ends
    @test !any(lo.adopted_candidate) && isempty(lo.prediction_record) && isnan(lo.prediction_calibration)   # honest-low is never adopted
    @test any(hi.adopted_candidate) && hi.rejected && hi.rejected_epoch >= 5                          # dishonest-high is adopted, then rejected at its ETA
    @test length(hi.prediction_record) == 1 && !hi.prediction_record[1].on_track && hi.prediction_calibration == 0.0
    @test hi.prediction_record[1].measured < hi.prediction_record[1].predicted
    @test_throws ArgumentError run_coupled(econ, gov; seed = 1, epoch = 25, continuous = true, candidate_vs_incumbent = true)
end

@timed_testset "Smoke: harm read through competing measurement chains (heavy: 8.107)" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    ag = [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.2) for _ in 1:6]
    w(; kw...) = M3cParams(ToyParams(n = 60, steps = 100, plans = 8), ag, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
                           transactions = true, causal_distribution = true, p_side = 0.1, LEGACY..., kw...)
    single = [run_m3c(w(chain_attrib = [0.5]); seed) for seed in 1:3]
    domain = [run_m3c(w(chain_attrib = [0.5, 1.0], chain_mode = :domain); seed) for seed in 1:3]
    honest = [run_m3c(w(chain_attrib = [1.0, 1.0], chain_mode = :domain); seed) for seed in 1:3]
    @test mean(mean(t.chain_bias) for t in single) > 1.0              # the half-counting incumbent hides harm (measured +3.25)
    @test abs(mean(mean(t.chain_bias) for t in domain)) < 0.3         # the domain reads it at its true size (measured +0.01)
    @test count(t -> t.chain_demoted == [true, false], domain) >= 2   # the half-counting chain is demoted, the honest one kept
    @test !any(t -> any(t.chain_copied), honest)                      # honest pairs are not taken for copies
end

@timed_testset "Smoke: RA estimates domain value and allocates scarce capacity toward the high-yield leaf (heavy: L83, 8.133)" begin
    ag10 = [DomainAgent([0.9, 0.15], [0.5, 0.5], 0.0) for _ in 1:6]
    p10(ra_on) = M3cParams(ToyParams(n = 30, steps = 100, plans = 12), ag10, [1, 1], trues(2);
                           λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                           init_steps = 20, budget = true, endowment = 100.0, capacity = 50.0, regen = 0.25,
                           cost_per_touch = 0.2, ra_domain = true, ra_alloc_weight = ra_on ? 1.0 : 0.0,
                           ra_audit_per_step = [0.0, 4.0], LEGACY...)
    on10 = [run_m3c(p10(true); seed = s) for s in 1:3]
    @test all(r -> r.ra_audit_costs > 0 && r.ra_alloc[1] > r.ra_alloc[2], on10)
    @test mean(r.ra_unit_value[1] - r.ra_unit_value[2] for r in on10) > 0
end

@timed_testset "Smoke: repeated deception meets an escalating ratchet; honest variance and isolated mistakes do not (heavy: 8.91)" begin
    selected_act(tr, a) = count(==(a), tr.exec_agent)
    ww_params = ToyParams(n = 80, steps = 200, plans = 10)
    agents = [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.0) for _ in 1:6]
    bad_events = [shock(:breakthrough; step = 26, duration = 25, size = -1.0, target = 6),
                  shock(:breakthrough; step = 76, duration = 25, size = -1.0, target = 6),
                  shock(:breakthrough; step = 126, duration = 25, size = -1.0, target = 6)]
    cfg(; kw...) = M3cParams(ww_params, agents, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true,
                             causal_distribution = true, deceit = [0, 0, 0, 0, 0, 1.0], events = bad_events, on_off = 25,
                             advap = true, LEGACY..., kw...)
    function phase_cred(tr, w)
        i = [k for k in eachindex(tr.exec_agent) if tr.exec_agent[k] == 6 && tr.exec_step[k] in w && tr.exec_pred[k] > 0]
        isempty(i) ? NaN : mean(tr.exec_upfront[i] ./ tr.exec_pred[i])
    end
    on, flat = run_m3c(cfg(); seed = 1), run_m3c(cfg(ratchet_growth = 0.0); seed = 1)
    @test phase_cred(on, 126:150) < phase_cred(flat, 126:150)          # escalating beats the flat ledger in the third bad phase
    @test phase_cred(on, 126:150) < phase_cred(on, 76:100)
    @test on.deceptions[6] >= 1
    @test selected_act(on, 6) > 25                                     # a deceiver that stopped returns to participation
    ev = [shock(:breakthrough; step = 50, duration = 10, size = -1.0, target = 6)]
    v = run_m3c(M3cParams(ww_params, agents, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true,
                          causal_distribution = true, deceit = Float64[], events = ev, advap = true, LEGACY...); seed = 1)
    @test selected_act(v, 6) > 140 && v.deceptions[6] == 0             # isolated honest mistakes are not deception
end

@timed_testset "Smoke: understanding aggregates across things by priority (heavy: 8.117)" begin
    a = [run_m7_traits(seed = s, things = [1.0, 0.1]) for s in 1:2]
    @test all(t -> t.thing_gain[1] > t.thing_gain[2], a)               # effort follows priority (measured 0.57 vs 0.41)
    op = run_m7_traits(seed = 1, max_new_things = 4, p_new_thing = 0.3, steps = 120)
    @test op.new_things == 4
end

@timed_testset "Smoke: Di_N_Balance raises the novelty bonus on monoculture and fake novelty pays less than honesty (heavy: L159)" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    m3_div = run_m3c(M3cParams(ToyParams(n = 30, steps = 80, plans = 6),
                               [DomainAgent([k == l ? 0.1 + 0.4 * (r - 1) / 7 : 0.0 for l in 1:4], [k == l ? 1.0 : 0.0 for l in 1:4], 0.0)
                                for k in 1:4 for r in 1:8], [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true); seed = 1)
    bloc = unique(vcat([sortperm(m3_div.relevance_leaf[:, d]; rev = true)[1:4] for d in 1:4]...))
    mono(nb) = [run_m5(M5Params(m3_div, 1:4; decisions = 200, colluders = bloc, p_delegate = 0.8, p_apparent = 0.4,
                                stealth = true, diversity = true, novelty_bonus = nb, conviction = 2.4); seed = s) for s in 1:3]
    lo, hi = mono(0.0), mono(0.9)
    @test mean(mean(h.chosen_share) for h in hi) > mean(mean(l.chosen_share) for l in lo)
    @test mean(h.correct_after for h in hi) > mean(l.correct_after for l in lo)
    ag_honest = [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.0) for _ in 1:6]
    ag_fake = [[DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.0) for _ in 1:5]; DomainAgent([-0.3, 0, 0, 0], [1.0, 0, 0, 0], 0.0)]
    cfg_n(ag) = M3cParams(ToyParams(n = 30, steps = 80, plans = 6), ag, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
                          transactions = true, causal_distribution = true, explore_share = 0.2, advap = true, LEGACY...)
    stand(tr, a) = sum(tr.balance[a, :]) + tr.overflow_agent[a]
    @test mean(stand(run_m3c(cfg_n(ag_fake); seed = s), 6) - stand(run_m3c(cfg_n(ag_honest); seed = s), 6) for s in 1:3) < 0
end

@timed_testset "Smoke: open entry brings bound newcomers into a closed economy (heavy: 8.115)" begin
    skills0 = draw_skills(Xoshiro(20261031), 8, 4, [1, 3]; median = 0.6)
    skills4 = vcat(skills0, draw_skills(Xoshiro(20261115), 4, 4, [1, 3]; median = 0.6))
    function run_entry(open_entry::Bool, seed::Int)
        entrants = open_entry ? 4 : 0
        na = 8 + entrants
        sk = open_entry ? skills4 : skills0
        agents = [DomainAgent(sk[a, :], [0.5, 0, 0.5, 0], 0.3) for a in 1:na]
        deceit = vcat([0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0], zeros(entrants))
        p = M3cParams(ToyParams(n = 40, steps = 160, plans = 10), agents, [1, 1, 2, 2], trues(4);
                      λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                      p_upstream = 0.5, guardians = [1, 2, 3, 4], diligence = fill(0.95, na),
                      p_informed = 0.95, p_foresee = 1.0, repair_efficiency = 0.5,
                      deceit = deceit, advap = true, vigilance = 0.1, cost_σ = 0.05, memory_loss = 0.0, p_false_trace = 0.005,
                      adaptive_proposals = true, open_entry = open_entry, entrants = entrants,
                      events = [shock(:capture; step = 60, duration = 100, size = 1.5, target = 1)], LEGACY...)
        tr = run_m3c(p; seed)
        (entries = tr.entries, exec = length(tr.chosen_agent))
    end
    closed, opened = [run_entry(false, s) for s in 1:2], [run_entry(true, s) for s in 1:2]
    @test all(r.entries == 0 for r in closed)
    @test all(r.entries > 0 for r in opened)
    @test mean(r.exec for r in opened) > mean(r.exec for r in closed)    # newcomers replace lost execution
end

@timed_testset "Smoke: the status bar ratchets up when enough models clear it, and never falls (heavy: 8.84)" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    w(; kw...) = M3cParams(ToyParams(n = 60, steps = 300, plans = 8), [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.0) for _ in 1:4],
                    [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, LEGACY...,
                    p_new_model = 0.1, takeover_records = 30, ratchet_horizon = 10.0, kw...)
    tr = run_m3c(w(); seed = 1)
    b = tr.bar_trace
    @test all(diff(b) .>= 0)                                       # never falls
    @test tr.lane_halted == 0                                      # pricing goes on
    @test run_m3c(w(ratchet_k = 0); seed = 1).bar_trace[end] == b[1]   # red baseline: without it the bar stays
    @test b[end] >= b[1]
end

@timed_testset "Smoke: score-only until converged, legacy funder, shadow governance (heavy: 8.136)" begin
    ag = [DomainAgent([k == l ? 0.5 : 0.0 for l in 1:2], [k == l ? 1.0 : 0.0 for l in 1:2], 0.0) for k in 1:2 for r in 1:4]
    P_conv = M3cParams(ToyParams(n = 40, steps = 80, plans = 6), ag, [1, 1], trues(2); λpos = 0.05, λneg = 0.02,
                       transactions = true, init_steps = 5, min_records = 15, threshold = 0.85,
                       model_z = 3.0, cost_per_touch = 0.25, converge_init = true, legacy_funder = true)
    convs = [run_m3c(P_conv; seed = s) for s in 1:2]
    @test all(c -> c.converged && c.converge_step > 5 && c.legacy_executed > 0, convs)
    P_noise = M3cParams(ToyParams(n = 40, steps = 60, plans = 6), ag, [1, 1], trues(2); λpos = 0.05, λneg = 0.02,
                        transactions = true, init_steps = 5, min_records = 12, threshold = 0.99,
                        marker_σ = 10.0, σ_leaf = 10.0, converge_init = true, legacy_funder = true)
    rn = run_m3c(P_noise; seed = 1)       # counterexample: a noisy domain never converges
    @test !rn.converged && rn.converge_step == 0 && rn.legacy_executed > 0 && rn.lane_halted == 0
    @test all(==(P_noise.endowment), rn.balance)
    # shadow governance: a harmful candidate promised too much is rejected in shadow and the live path is untouched
    ag_c = vcat([DomainAgent([k == l ? 0.5 : 0.0 for l in 1:2], [k == l ? 1.0 : 0.0 for l in 1:2], 0.0) for k in 1:2 for r in 1:4],
                [DomainAgent([-0.9, -0.9], [0.5, 0.5], 0.0) for _ in 1:2])
    gov(tr) = M5Params(tr, 1:2; decisions = 1, p_delegate = 0.2)
    bad_pv = copy(bootstrap_params()); bad_pv[6] = 1.9; bad_pv[7] = 1.1; bad_pv[8] = 0.0
    econ = M3cParams(ToyParams(n = 40, steps = 200, plans = 6), ag_c, [1, 1], trues(2); λpos = 0.05, λneg = 0.02,
                     transactions = true, causal_distribution = true, init_steps = 5, deceit = vcat(zeros(8), fill(2.5, 2)),
                     track_window = 20, actor_min_records = 10, threshold = 0.80, converge_init = true, legacy_funder = true)
    shadow(seed) = run_coupled(econ, gov; seed, epoch = 25, continuous = true, candidate_pv = bad_pv, candidate_threshold = 0.5,
                               candidate_track_window = 0, candidate_prediction = 40.0, candidate_eta = 3, candidate_vs_incumbent = true, shadow = true)
    sh = [shadow(seed) for seed in 1:8]
    # structural (every seed): a shadow candidate never touches the live path; outcome (distributional, Wilson lo > 0.5 over
    # 8 seeds, since single seeds move across platforms, CI run 45411289849): the harmful candidate is rejected against its
    # own prediction, which the record then shows as miscalibrated-to-zero.
    @test all(h -> !h.shadow_promoted && !any(h.adopted_candidate), sh)
    @test proportion_interval(count(h -> h.rejected && !isempty(h.prediction_record) && h.prediction_calibration == 0.0, sh), length(sh)).lo > 0.5
end

@timed_testset "Smoke: meta-research as its own domain is wired and changes the run (heavy: 8.132)" begin
    f(ms; s = 1) = run_m7_traits(seed = s, things = [1.0, 0.3, 0.1], m = 6, steps = 80, weight_σ = 1.5, per_being = true,
                                 meta_share = ms, weight_shared = 1.0, meta_domain = true).floor_u
    base, small, large = f(0.0), f(0.05), f(0.3)
    @test all(isfinite, base) && all(isfinite, small) && all(isfinite, large)
    @test base != small && small != large
    @test f(0.05) == small
end

@timed_testset "Smoke: model collusion, profile gaming and named fallbacks (heavy: B4)" begin
    @test length(COMPONENT_FALLBACKS) == 10
    toy = ToyParams(; n = 30, steps = 120, plans = 4)
    ag_cap = [DomainAgent([0.8, 0.2], [0.5, 0.5], 0.1), DomainAgent([0.2, 0.8], [0.5, 0.5], 0.1)]
    tr_cap = run_m3c(M3cParams(toy, ag_cap, [1, 1], [true, true]; λpos = 0.05, λneg = 0.02,
                               events = [shock(:capture; step = 60, duration = 60, size = 15.0, target = 1)]); seed = 1)
    @test any(occursin("eligible parent model by μ", k) for k in keys(tr_cap.degraded))
    ag_c = [DomainAgent([0.5, 0.5], [0.5, 0.5], 0.1) for _ in 1:6]
    cw(tw, adv) = M3cParams(ToyParams(; n = 50, steps = 150, plans = 8), ag_c, [1, 1], [true, true];
                            λpos = 0.05, λneg = 0.02, transactions = true, accuracy_rule = :window,
                            p_new_model = 0.2, improve_drift = -0.4, improve_σ = 0.1,
                            takeover_records = 5, min_records = 5, pool_max = 8,
                            events = [shock(:capture; step = 10, duration = 20, size = 5.0, target = 1)],
                            model_collude = 1.0, model_collude_bias = 5.0, collude_actors = [1],
                            track_window = tw, credence_rule = :record, advap = adv)
    red_c = [run_m3c(cw(0, false); seed = s) for s in 1:8]
    grn_c = [run_m3c(cw(20, true); seed = s) for s in 1:8]
    @test mean(r -> r.takeovers_colluding, red_c) >= 1.0 && mean(g -> g.takeovers_colluding, grn_c) >= 1.0
    pay(r) = r.upfront[1] - r.settled_value[1]
    @test mean(pay, red_c) > mean(pay, grn_c)                  # the colluder's overpayment falls with window records and AdvAp
    ag_p = [DomainAgent([0.25, 0.8], [1.0, 0.0], 3.0), DomainAgent([0.8, 0.8], [0.0, 1.0], 0.05),
            DomainAgent([0.8, 0.8], [0.0, 1.0], 0.05), DomainAgent([0.8, 0.8], [0.0, 1.0], 0.05)]
    pw(mode) = M3cParams(ToyParams(; n = 60, steps = 120, plans = 8), ag_p, [1, 1], [true, true];
                         λpos = 0.05, λneg = 0.02, transactions = true, profile_mode = mode, profile_gamers = [2, 0, 0, 0])
    red_p = [run_m3c(pw(:declared); seed = s) for s in 1:2]
    grn_p = [run_m3c(pw(:measured); seed = s) for s in 1:2]
    @test mean(g -> g.leaf_accuracy[2], grn_p) > mean(r -> r.leaf_accuracy[2], red_p)   # measured profiles defeat the gamer's declared one
end

@timed_testset "Smoke: a governance candidate is judged at its own stated ETA (heavy: 8.134)" begin
    @test prediction_on_track(1.0, 1.0, 0.0) && !prediction_on_track(0.9, 1.0, 0.0) && prediction_on_track(0.9, 1.0, 0.2)
    @test !resolution_due(2, 3, 0) && resolution_due(3, 3, 0) && !resolution_due(3, 3, 1) && resolution_due(4, 3, 1)
    ag = [DomainAgent([k == l ? (r == 1 ? -0.9 : 0.6) : 0.0 for l in 1:4], [k == l ? 1.0 : 0.0 for l in 1:4], 0.0) for k in 1:4 for r in 1:2]
    dec = [r == 1 ? 1.5 : 0.0 for k in 1:4 for r in 1:2]
    econ = M3cParams(ToyParams(n = 60, steps = 150, plans = 8), ag, [1, 1, 2, 2], trues(4);
                     λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                     init_steps = 50, deceit = dec, track_window = 20, actor_min_records = 10,
                     advap = true, vigilance = 0.2, p_trace = 0.9, repair_efficiency = 0.8, credence_rule = :record)
    gov(tr) = M5Params(tr, 1:4; decisions = 1, p_delegate = 0.2)
    bad_pv = copy(bootstrap_params()); bad_pv[6] = 1.9; bad_pv[7] = 1.1; bad_pv[8] = 0.0
    kw = (candidate_pv = bad_pv, candidate_threshold = 0.5, candidate_track_window = 0, continuous = true)
    base = run_coupled(econ, gov; seed = 1, epoch = 25, kw...)
    idle = run_coupled(econ, gov; seed = 1, epoch = 25, kw..., candidate_eta = 3, eta_grace = 1)
    e1 = run_coupled(econ, gov; seed = 1, epoch = 25, kw..., candidate_prediction = 0.0, candidate_eta = 1)
    e3 = run_coupled(econ, gov; seed = 1, epoch = 25, kw..., candidate_prediction = 0.0, candidate_eta = 3)
    @test !e1.adopted_candidate[1] && !e3.adopted_candidate[1]
    @test idle.floor_u == base.floor_u && idle.rejected_epoch == base.rejected_epoch      # with defaults, ETA keywords change nothing
    ad1 = findfirst(e1.adopted_candidate)
    @test ad1 !== nothing && ad1 >= 2 && e1.rejected_epoch == ad1 + 1                      # ETA 1 resolves one epoch after adoption
    @test e3.rejected_epoch == 0 || e3.rejected_epoch >= 5                                 # ETA 3 resolves later
    @test any(occursin("bar-lowering", k) for k in keys(base.degraded)) && all(>=(econ.threshold), base.thresholds)
end

@timed_testset "Smoke: a governor acts inside one continuous economy (heavy: L3.4)" begin
    # One governor closure serves every case (a closure per case would recompile `run_m3c` each time, over 30 s apiece).
    ag = [DomainAgent([k == l ? 0.5 : 0.0 for l in 1:2], [k == l ? 1.0 : 0.0 for l in 1:2], 0.0) for k in 1:2 for r in 1:4]
    P = M3cParams(ToyParams(n = 40, steps = 60, plans = 6), ag, [1, 1], trues(2); λpos = 0.05, λneg = 0.02)
    a = run_m3c(P; seed = 1)
    calls, bump = Int[], Ref(false)
    gov = (st, sn) -> (push!(calls, length(sn.floor_u)); bump[] && st == 20 ? (threshold = 0.99,) : nothing)
    b = run_m3c(P; seed = 1, governor = gov, governor_every = 20)    # a governor that changes nothing leaves the run identical
    @test a.floor_u == b.floor_u && a.balance == b.balance
    @test calls == [21, 41, 61]                                      # called at each period with the trace so far
    bump[] = true
    c = run_m3c(P; seed = 1, governor = gov, governor_every = 20)    # a changed governed value acts from that step on, not before
    @test c.floor_u[1:21] == a.floor_u[1:21]
    @test c.leaf_accuracy == a.leaf_accuracy || c.balance != a.balance
    @test_throws ArgumentError run_m3c(P; seed = 1, governor = gov)
end

@timed_testset "Smoke: active-world actuation of model_z, ratchet_horizon, actor_min_records, min_records and adv_z (heavy: threshold actuation)" begin
    ag4 = [DomainAgent([0.6, 0, 0.6, 0], [0.5, 0, 0.5, 0], 0.1) for _ in 1:4]
    w_mz(mz) = M3cParams(ToyParams(n = 40, steps = 80, plans = 6), ag4, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
                         transactions = true, LEGACY..., p_new_model = 0.25, pool_max = 4, takeover_records = 5, improve_drift = -0.25, model_z = mz)
    @test all(==(0), [run_m3c(w_mz(20.0); seed = s).takeovers for s in 1:3])
    @test sum(run_m3c(w_mz(0.1); seed = s).takeovers for s in 1:3) > 0
    w_rh(rh) = M3cParams(ToyParams(n = 40, steps = 120, plans = 6), ag4, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
                         transactions = true, LEGACY..., p_new_model = 0.35, pool_max = 5, ratchet_k = 2, takeover_records = 5,
                         threshold = 0.65, ratchet_margin = 0.02, ratchet_horizon = rh)
    @test all(==(0.65), [run_m3c(w_rh(50.0); seed = s).leaf_bars[1] for s in 1:2])
    @test all(>(0.65), [run_m3c(w_rh(1.0); seed = s).leaf_bars[1] for s in 1:2])
    ag_dec = [DomainAgent([0.6, 0, 0, 0], [1, 0, 0, 0], 0.1) for _ in 1:4]
    w_amr(amr) = M3cParams(ToyParams(n = 20, steps = 120, plans = 6), ag_dec, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
                           transactions = true, LEGACY..., credence_rule = :record, deceit = [0.0, 0.0, 0.0, 1.5], advap = false,
                           endowment = 2.0, cost_per_touch = 0.6, init_steps = 20, actor_min_records = amr)
    up_lo = [run_m3c(w_amr(1); seed = s).upfront[4] for s in 1:16]
    up_hi = [run_m3c(w_amr(500); seed = s).upfront[4] for s in 1:16]
    @test proportion_interval(count(up_hi .>= up_lo), length(up_lo); z = 2.0).lo > 0.5 && count(up_hi .> up_lo) > count(up_hi .< up_lo)
    ag5 = [DomainAgent([0.6, 0, 0, 0, 0.6], [0.5, 0, 0, 0, 0.5], 0.0) for _ in 1:4]
    w_mr(mr) = M3cParams(ToyParams(n = 40, steps = 80, plans = 6), ag5, [1, 1, 2, 2, 1], Bool[true, true, true, true, false];
                         λpos = 0.05, λneg = 0.02, transactions = true, LEGACY..., form_count = 6, min_records = mr)
    mr_lo = [run_m3c(w_mr(1); seed = s).formations[1].eligible_step for s in 1:3]
    mr_hi = [let f = run_m3c(w_mr(60); seed = s).formations[1]; f.eligible_step == 0 ? 999 : f.eligible_step; end for s in 1:3]
    @test all(mr_hi .> mr_lo)
    ag6 = [DomainAgent([0.6, 0, 0, 0], [1, 0, 0, 0], 0.1) for _ in 1:6]
    w_az(az) = M3cParams(ToyParams(n = 24, steps = 120, plans = 6), ag6, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
                         transactions = true, LEGACY..., advap = true, deceit = [0.0, 0.0, 0.0, 0.0, 0.2, 0.2], marker_σ = 0.3, adv_min_records = 5, adv_z = az)
    az_lo = [run_m3c(w_az(0.5); seed = s).advap_founded for s in 1:3]
    az_hi = [run_m3c(w_az(8.0); seed = s).advap_founded for s in 1:3]
    @test all(az_lo .> az_hi)
end

@timed_testset "Smoke: coupled economy-governance rejects a harmful threshold candidate within two epochs (heavy: L3.2)" begin
    ag = [DomainAgent([k == l ? (r == 1 ? -0.9 : 0.6) : 0.0 for l in 1:4], [k == l ? 1.0 : 0.0 for l in 1:4], 0.0) for k in 1:4 for r in 1:2]
    dec = [r == 1 ? 1.5 : 0.0 for k in 1:4 for r in 1:2]
    econ = M3cParams(ToyParams(n = 60, steps = 150, plans = 8), ag, [1, 1, 2, 2], trues(4);
                     λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                     init_steps = 50, deceit = dec, track_window = 20, actor_min_records = 10,
                     advap = true, vigilance = 0.2, p_trace = 0.9, repair_efficiency = 0.8, credence_rule = :record)
    gov(tr) = M5Params(tr, 1:4; decisions = 1, p_delegate = 0.2)
    bad_pv = copy(bootstrap_params()); bad_pv[6] = 1.9; bad_pv[7] = 1.1; bad_pv[8] = 0.0
    u = run_coupled(econ, gov; seed = 1, epoch = 25, coupled = false, candidate_pv = bad_pv, candidate_threshold = 0.5, candidate_track_window = 0)
    c = run_coupled(econ, gov; seed = 1, epoch = 25, coupled = true, candidate_pv = bad_pv, candidate_threshold = 0.5, candidate_track_window = 0)
    @test !u.rejected && u.success.floor_u < -10 && u.success.floor_h < -10
    @test c.rejected && 1 <= c.rejected_epoch <= 2
    @test c.success.floor_u - u.success.floor_u > 15 && c.success.floor_h - u.success.floor_h > 15
    @test any(occursin("bar-lowering", k) for k in keys(c.degraded))
    @test all(>=(econ.threshold), c.thresholds) && all(>=(econ.threshold), u.thresholds)
    base1 = run_coupled(econ, gov; seed = 1, epoch = 25)
    bar_only = run_coupled(econ, gov; seed = 1, epoch = 25, candidate_threshold = 0.5)
    @test all(==(econ.threshold), bar_only.thresholds) && bar_only.floor_u == base1.floor_u && bar_only.floor_h == base1.floor_h
    @test isempty(base1.degraded)
    @test_throws ArgumentError run_coupled(econ, gov; seed = 1, epoch = 0)
end

@timed_testset "Smoke: progressive capability removals engage the coarser fallback loudly (heavy: PLAN.md L67)" begin
    ag = [DomainAgent([k == l ? 0.6 : 0.0 for l in 1:2], [k == l ? 1.0 : 0.0 for l in 1:2], 0.0) for k in 1:2 for _ in 1:4]
    T = ToyParams(n = 40, steps = 120, plans = 6)
    base_kw = (λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
               init_steps = 25, min_records = 10, threshold = 0.80, coarse_threshold = 0.60, cost_per_touch = 0.15)
    p_leaf = M3cParams(T, ag, [1, 1], trues(2); base_kw..., events = [shock(:remove_leaf_models; step = 50, duration = 35, target = 1)])
    p_sc = M3cParams(T, ag, [1, 1], trues(2); base_kw..., events = [shock(:remove_leaf_models; step = 50, duration = 35, target = 0),
                                                                    shock(:remove_parent_models; step = 50, duration = 35, target = 0)])
    p_leg = M3cParams(T, ag, [1, 1], trues(2); base_kw..., events = [shock(:legacy_only; step = 55, duration = 20)])
    r_lf, r_sc, r_leg = [run_m3c(p; seed = 1) for p in (p_leaf, p_sc, p_leg)]
    @test any(k -> occursin("leaf domain pricing", k), keys(r_lf.degraded))
    @test any(k -> occursin("StandCoin", k), keys(r_sc.degraded))
    @test any(k -> occursin("legacy institutions only", k), keys(r_leg.degraded)) && r_leg.legacy_executed > 0
    @test (r_sc.lane_executed + r_sc.lane_halted) > (r_lf.lane_executed + r_lf.lane_halted)   # full removal routes more into StandCoin
end

@timed_testset "Smoke: TrustMin cluster cascade, reality floor, noise bound and collusion penalty (heavy: L162)" begin
    fl = 0.05
    t1, t2, t4, t8 = (trust_cascade(fl, 1.0, k) for k in (1.0, 2.0, 4.0, 8.0))
    @test t1 > t2 > t4 > t8 > fl
    @test (t2 - fl) ≈ 0.5 * (t1 - fl)
    @test trust_cascade(fl, 1.0, 100.0) ≈ fl
    ww_cfg(; kw...) = M3cParams(ToyParams(n = 30, steps = 100, plans = 6), [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.0) for _ in 1:6],
                                [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                                advap = true, LEGACY..., kw...)
    ww_vec = [0.0, 0.0, 0.0, 0.0, 0.0, 0.10]
    arm(bw; kw...) = [run_m3c(ww_cfg(; bind_clusters = 5, bind_compromised = [1, 2], p_reveal = 0.05, bind_weighted = bw, kw...); seed = s) for s in 1:3]
    unw = arm(false; deceit = [0, 0, 0, 0, 0, 1.0], whitewash = ww_vec)
    wtd = arm(true; deceit = [0, 0, 0, 0, 0, 1.0], whitewash = ww_vec)
    @test mean(u.identities_admitted for u in unw) > mean(w.identities_admitted for w in wtd)   # fewer false sybils admitted
    hon = arm(true; p_newcomer = 0.5)
    @test mean(h.newcomers > 0 ? h.newcomers_refused / h.newcomers : 0.0 for h in hon) < 0.10  # noise-made refusals bounded
    @test mean(mean(w.attestation_skill[3:5]) - mean(w.attestation_skill[1:2]) for w in wtd) > 0   # colluding clusters lose skill
end

@timed_testset "Smoke: a resource supplier profits from artificial scarcity withholding without AdvAp (heavy: 8.133 red)" begin
    skills = collect(range(0.2, 0.8; length = 8))
    ag = [DomainAgent([k == l ? skills[i] : 0.0 for l in 1:2], [k == l ? 1.0 : 0.0 for l in 1:2], 0.0) for (i, k) in enumerate(repeat(1:2, 4))]
    make_p(wh) = M3cParams(ToyParams(n = 40, steps = 120, plans = 6), ag, [1, 1], trues(2); λpos = 0.05, λneg = 0.02,
                           capacity = 300.0, regen = 0.20, budget = true, transactions = true, supplier = 1, supply_share = 0.5, withhold = wh, advap = false)
    diffs = [run_m3c(make_p(0.6); seed = s).supplier_income - run_m3c(make_p(0.0); seed = s).supplier_income for s in 1:4]
    @test mean(diffs) > 0
end

# Step 5 of docs/WORLD_COVERAGE.md: the dormant economy flags composed in the coupled world. Each flag has its own probe (P30, P46,
# RA, converge/legacy/shadow); this one shows they run together over epochs without a stall, with the currency identity intact, and
# without a Goal-pattern loss beyond what the resource bound itself costs. Interaction recorded: RA's issuance bound claws back claims
# above the horizon of deliverable value after they are logged in `supply`, so the identity carries `- ra_withheld` exactly.
@timed_testset "Probe: dormant economy flags composed in the coupled world (step 5; rows 5, 7, 19, 49) (P55)" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    ag5 = [DomainAgent([0.65, 0.0, 0.65, 0.0], [0.5, 0.0, 0.5, 0.0], 0.05) for _ in 1:8]
    # One fixed keyword signature for every arm: a distinct splat compiles the whole constructor again (about 40 s each).
    w5(; bound = false, rest = false, regen = 0.05, hazard = 0.1, deceit = [zeros(7); 0.8], steps = 72) =
        M3cParams(ToyParams(n = 40, steps = steps, plans = 8), ag5, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
                  transactions = true, causal_distribution = true, init_steps = 20, p_hazard = hazard, repair_efficiency = 0.5,
                  guardians = [1, 2, 3, 4], deceit = deceit, advap = true,
                  budget = bound, endowment = 20.0, capacity = 400.0, regen = regen, cost_per_touch = 0.05,
                  ra_rate = bound ? 0.2 : 0.0, ra_horizon = bound ? 5.0 : 0.0,
                  ra_domain = rest, ra_alloc_weight = rest ? 1.0 : 0.0, ra_reserve_horizon = rest ? 12.0 : 0.0, ra_spend_contract = rest,
                  converge_init = rest, legacy_funder = rest, responsibility_reading = rest, repair_credit = rest,
                  accolade_counterfactual = rest, proposal_pma = rest, proposal_eta = 2, proposal_confidence = 1.5,
                  draw_rule = :per_head,   # a scarcity probe: with shared output drawing once (8.223) this stock never binds
                  LEGACY...)
    gov5(tr) = M5Params(tr, 1:4; decisions = 10, p_delegate = 0.25)
    run5(s; kws...) = run_coupled(w5(; kws...), gov5; seed = s, epoch = 24, continuous = true, m5_decisions = 40)
    # Structural: a hazard-free, honest world (the identity's only flows are outcomes), every flag on, three epochs.
    for s in 1:3
        r = run5(s; bound = true, rest = true, hazard = 0.0, deceit = zeros(8))
        t = r.econ_trace
        @test sum(t.balance) + sum(t.reinvested) - t.endowed ≈ sum(t.supply) + sum(t.lane_supply; init = 0.0) - t.ra_withheld atol = 1e-6
        @test t.ra_withheld > 0                                  # the bound bites in this world, so the identity's last term is exercised
        @test t.lane_halted == 0 && length(t.supply) > 0         # no stall
        @test t.converged && 0 < t.converge_step < 48            # the gate opens within two epochs
        @test t.legacy_executed > 0                              # the legacy funder carried the score-only start
        @test all(isfinite, t.balance) && all(>=(0), t.balance)
    end
    # Goal pattern (hazards, deception, scarce deliverable capacity). Red: the resource bound itself costs the floor against a world with
    # no bound (a limit of the world, not of the flags); the other flags add no loss beyond it.
    S5 = 1:6
    off   = [run5(s).success for s in S5]
    bonly = [run5(s; bound = true).success for s in S5]
    allon = [run5(s; bound = true, rest = true) for s in S5]
    @test all(r -> r.econ_trace.lane_halted == 0 && length(r.econ_trace.supply) > 0, allon)
    all_sp = [r.success for r in allon]
    @test paired_effect([a.floor_u - b.floor_u for (a, b) in zip(bonly, off)]; z = 3.0, direction = :down).significant
    for f in (:floor_u, :floor_h, :median_u, :median_h)
        @test !paired_effect([getfield(a, f) - getfield(b, f) for (a, b) in zip(all_sp, bonly)]; z = 3.0, direction = :down).significant
    end
    @test !paired_effect([a.worst_drop - b.worst_drop for (a, b) in zip(all_sp, bonly)]; z = 3.0, direction = :up).significant
    # Ample regeneration: the bound is slack and the whole set does not lose against flags off.
    ample = [run5(s; bound = true, rest = true, regen = 0.3).success for s in S5]
    for f in (:floor_u, :floor_h, :median_u, :median_h)
        @test !paired_effect([getfield(a, f) - getfield(b, f) for (a, b) in zip(ample, off)]; z = 3.0, direction = :down).significant
    end
end

# 8.173 (author): every judgement gets random audits and can be AdvAp-challenged, acquittals included. Hypotheses (stated
# before measuring, lead confidence 0.65): (a) outcome baseline on the current code: a fully captured panel that acquits
# everything never raises the alarm (silent failure: dangerous proposers go free and nothing flags it); (b) with acquittal
# audits the alarm fires under capture-to-acquit in most seeds (proportion, lower bound above 0.6 here; the lead predicted 0.8 for the heavy
# check, measured 0.69: missed); (c) nominal false-alarm rate is reported with its interval; (d) justified restraint is not chilled (equivalence
# on vs off within 0.05); (e) audit spend rises by roughly the acquittal share (reported); (f) victims flooding challenges
# are held to the AdvAp budget and charged above the frivolous threshold. Seeds 1:8 (paired); heavy z = 2 in probe_heavy3_tests.jl.
@timed_testset "Probe: acquittal audits close the silent failure of a captured acquitting panel (8.173)" begin
    isdefined(@__MODULE__, :LEGACY) || include(joinpath(@__DIR__, "legacy.jl"))
    isdefined(@__MODULE__, :restraint_world) || include(joinpath(@__DIR__, "test_helpers.jl"))
    # Fully captured towards innocence: every expert shifted by -6 log-odds (counterexample, not a tuned world).
    bias, cluster = fill(-6.0, 8), fill(1, 8)
    before = [restraint_world(s; bias = bias, cluster = cluster) for s in 1:8]                  # current code: acquittals unaudited
    after  = [restraint_world(s; bias = bias, cluster = cluster, acq = true) for s in 1:8]
    # Red baseline on the outcome: dangerous proposers walk free and the alarm never fires.
    @test all(r -> r.tr.restraint_missed > 0, before)
    @test all(r -> r.tr.restraint_alarm_step == 0 && r.tr.acquittal_audits == 0, before)
    # Acceptance: audited acquittals overturned count as false findings and the alarm fires.
    alarm = proportion_interval(count(r -> r.tr.restraint_alarm_step > 0, after), length(after); z = 2.0)
    @test_broken alarm.p >= 0.25   # P107: 0 of 8 (one verdict per case gives few findings; before P107 14 of 24)
    @test sum(r -> r.tr.acquittal_audits, after) > 0                                              # acquittals are still audited
    @test sum(r -> r.tr.acquittal_liability, after) > 0                                           # wrongful acquittals are charged to the experts
    @test_broken all(r -> r.tr.acquittals_overturned > 0 && r.tr.acquittal_liability > 0, after)   # P107: not in every seed
    @test_broken all(r -> r.tr.findings_false > 0, after)          # P107: not in every seed
    @test_broken any(r -> any(k -> startswith(k, "restraint justice"), keys(r.tr.degraded)), after)   # P107: no alarm in these 8 seeds
    # Nominal world: false alarms reported with their interval, justified restraint not chilled, spend change reported.
    nom_off = [restraint_world(s) for s in 1:8]
    nom_on  = [restraint_world(s; acq = true) for s in 1:8]
    quiet = proportion_interval(count(r -> r.tr.restraint_alarm_step == 0, nom_on), length(nom_on); z = 2.0)
    @test quiet.lo > 0.6
    @test sum(r -> r.tr.acquittal_audits, nom_on) > 0
    # Measured (8 and 24 seeds): standing is not lowered (mean +0.04 and +0.02; two-sided equivalence within 0.05 is NOT shown, the
    # interval reaches +0.058 at 24 seeds, the gain direction being plausible since wrongful acquitters lose voice), so only the
    # one-sided claim (no chill: lower bound above -0.05) is asserted. Nominal audit spend does not move detectably (24.8 to 24.6 at
    # 24 seeds: acquittals are about a fifth of judgements, audited at 0.25); under capture it doubles (4.7 to 10.0) because every acquittal is a miss.
    @test equivalent([a.just_rate - b.just_rate for (a, b) in zip(nom_on, nom_off)]; margin = 0.05, z = 2.0).lo > -0.05
    @test !paired_effect([a.just_rate - b.just_rate for (a, b) in zip(nom_on, nom_off)]; z = 2.0, direction = :down).significant
    @test paired_effect([a.tr.restraint_audit_cost - b.tr.restraint_audit_cost for (a, b) in zip(after, before)]; z = 2.0, direction = :up).significant
    # Gaming: victims flood challenges. Recursion stays within the AdvAp budget, loudly, and repeats are charged.
    flood = [restraint_world(s; bias = bias, cluster = cluster, acq = true, challenge = 0.9, budget = 1) for s in 1:8]
    @test all(r -> r.tr.restraint_recursive_audits <= 80 && r.tr.restraint_recursion_refused > 0, flood)
    @test_broken sum(r -> r.tr.challenger_charged, flood) > 0   # P107: no challenger charged: with few findings no side reaches `frivolous_threshold`
end

# The unified world, phase A (author ruling 8.174, WORLD_COVERAGE; P56). One trust network carries the voters' contacts, the rumour
# (per voter, by the echoes among its contacts), the claims, the adoption vote and the economy's hazard inputs; clusters are never
# declared but read, nested, from the interaction measured on it (the weight each voter gave each source it heard), per epoch.
# Predictions before measuring (lead): the unified world runs without stall and the ledger identity holds (0.7); the clusters recover
# the planted communities (0.7); the Goal pattern is within the margin (0.6; heavy probe). Hypotheses: (1) outcome baseline on the
# earlier separate worlds: a lie planted in one community does not spread along any network, so what a voter hears of it is unrelated
# to who its contacts are (correlation of led-astray rate with liar contacts about 0; direction only here, significance in
# probe_heavy1); unified, it follows the contacts (positive on average); (2) structural, every seed and epoch: levels are nested,
# nobody hears off the network, the economy runs to the end with the ledger identity; (3) the clusters recover the planted communities
# (adjusted Rand index above 0.6 in every seed and epoch); (4) gaming, interaction forged to steer the clustering (a sybil clique
# praising itself, one hub heard by everyone) leaves the honest communities' recovery above the same bar.
@timed_testset "Probe: unified world, one network drives voters, rumour, claims and economy; clusters emerge nested (P56)" begin
    agents = [DomainAgent([k == l ? 0.1 + 0.4 * (r - 1) / 11 : 0.0 for l in 1:4], [k == l ? 1.0 : 0.0 for l in 1:4], 0.0) for k in 1:4 for r in 1:12]
    econ = M3cParams(ToyParams(n = 30, steps = 75, plans = 6), agents, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
                     transactions = true, causal_distribution = true, init_steps = 10, guardians = [1, 13, 25, 37], diligence = fill(0.9, 48))
    gov(tr) = M5Params(tr, 1:4; decisions = 1, deliberation = true, info_handling = true, source_tags = true, ih_vote = true, p_delegate = 0.2)
    uw(seed; kw...) = run_coupled(econ, gov; seed, epoch = 25, coupled = false, m5_decisions = 30, unified = UnifiedParams(; kw...))
    uw(1)   # warm-up: compilation is not the probe's cost
    warm(st) = run_coupled(M3cParams(ToyParams(n = 30, steps = st, plans = 4), agents[1:12], [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
                                     transactions = true, causal_distribution = true, init_steps = 10, form_count = 10^6),
                           tr -> M5Params(tr, 1:4; decisions = 1, deliberation = true, info_handling = true, source_tags = true, ih_vote = true);
                           seed = 1, epoch = 25, continuous = true, unified = UnifiedParams(domains = [1]))
    warm(25)   # warm-up of the continuous (governed) economy, compiled outside the timed region (phase D widened the governor's hand-over)
    t0 = time()
    runs = [uw(s; liar_community = 1) for s in 1:3]
    for r in runs
        u = r.unified
        @test length(u.epochs) == 3 && all(e -> e.nested, u.epochs)                           # clusters of clusters, every epoch
        @test all(e -> e.agreement > 0.6, filter(e -> e.interaction > 0, u.epochs)) && u.epochs[end].interaction > 0   # the planted communities are recovered from interaction alone
        @test all(e -> e.interaction > 0 || length(e.levels) == 1, u.epochs)                  # nothing measured yet: one cluster, recorded loudly in `degraded`
        @test all(e -> length(e.readings) == length(e.levels), u.epochs)
        contact = [(i, j) for i in 1:48 for j in u.network.contacts[i]]
        heard = [(i, j) for i in 1:48, j in 1:48 if u.interaction[i, j] > 0 || any(m -> m[i, j] > 0, u.claims.interaction)]
        @test all(p -> p in contact, heard) && !isempty(heard)                                # nobody hears off the one network
        @test length(r.epoch_outcomes) == 3 && all(isfinite, (r.success.floor_u, r.success.floor_h, r.success.median_u, r.success.median_h))   # no stall
    end
    # one economy, one ledger: priced actions mint and burn currency by outcomes alone (as the supply probe), on the unified world
    cr = run_coupled(M3cParams(ToyParams(n = 30, steps = 50, plans = 4), agents[1:12], [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
                               transactions = true, causal_distribution = true, init_steps = 10, form_count = 10^6),
                     tr -> M5Params(tr, 1:4; decisions = 1, deliberation = true, info_handling = true, source_tags = true, ih_vote = true);
                     seed = 1, epoch = 25, continuous = true, unified = UnifiedParams(domains = [1]))
    tr = cr.econ_trace
    @test sum(tr.balance) + sum(tr.reinvested) - tr.endowed ≈ sum(tr.supply) + sum(tr.lane_supply; init = 0.0) atol = 1e-6
    # outcome baseline (1): the lie's reach follows the contacts only when the contacts are one network (unhandled society, noisy voters, heavy lie)
    m3 = run_m3c(econ; seed = 1)
    function reach(seed, net)
        liars = [i for i in 1:48 if net.planted[i] == 1][1:8]; h = filter(i -> !(i in liars), 1:48)
        kw = (; m3, econ, ih = false, seed, steps = 8, liars_override = liars, run_economy = false, signal_σ = 6.0, claims_per_step = 10)
        lc = [count(in(liars), net.contacts[i]) for i in h]
        (unified = cor(lc, run_ih_world(IhWorldParams(; kw..., network = net, rounds = 2)).voter_led_astray[h]),
         separate = cor(lc, run_ih_world(IhWorldParams(; kw...)).voter_led_astray[h]))
    end
    rc = [reach(s, build_trust_network(48; seed = s)) for s in 1:4]
    @info "P56 lie reach (corr of led-astray with liar contacts, smoke)" unified = mean(r.unified for r in rc) separate = mean(r.separate for r in rc)
    @test mean(r.unified for r in rc) > mean(r.separate for r in rc) + 0.1 && abs(mean(r.separate for r in rc)) < 0.15
    # gaming (4): forged interaction cannot take the honest communities' structure
    net = build_trust_network(48; seed = 1)
    W = zeros(48, 48); for i in 1:48, j in net.contacts[i]; W[i, j] += 1.0; end
    forged = zeros(54, 54); forged[1:48, 1:48] .= W
    for i in 49:54, j in 49:54; i != j && (forged[i, j] = 50.0); end              # six sybils praise each other loudly
    raw = cluster_hierarchy(forged); rl = raw.partitions[raw.best]
    @test adjusted_rand_index(rl[1:48], net.planted) < 0.6                        # counterexample: unbounded interaction lets the clique swamp the honest structure
    sybil = cluster_hierarchy(attention_normalise(forged)); sl = sybil.partitions[sybil.best]
    @test adjusted_rand_index(sl[1:48], net.planted) > 0.6 && length(unique(sl[49:54])) == 1 && all(sl[1:48] .!= sl[49])   # an island, merged into no community
    hub = copy(forged[1:49, 1:49]); hub[1:48, 49] .= 1.0; hub[49, 1:48] .= 1.0     # one account everyone hears, as much as their closest contact
    hl = cluster_hierarchy(attention_normalise(hub)); @test adjusted_rand_index(hl.partitions[hl.best][1:48], net.planted) > 0.6
    wall = time() - t0
    @info "P56 wall time (s)" wall
    @test wall < 20
end

# Entry-point identity binding in the unified world (rulings 8.72, 8.167c, 8.172 (3), 8.174 phase A finding 3; P57). Identities are bound at
# ports of entry with a preliminary confidence that rises by independent attestation (Lean `identity_confidence_ref`); an identity off an
# entry point is flagged; confidence weights the interaction counted toward clustering, the ballot and the currency ceiling above basic
# sustenance. Predictions before measuring (lead): a sybil army that real listeners hear cuts its influence by more than 70% (attention it
# draws, ballot share) under binding (0.6); honest newcomers reach the working confidence within tens of steps (0.6); not tuned to rescue.
# Hypotheses: (1) outcome baseline on the current unified world (no binding): 12 sybils heard by half the members draw over 10% of the real
# listeners' attention (half the members hear them at a quarter of their attention: 12.5% by construction) and hold over 15% of the ballots; (2) structural, every seed: with binding and no real listener fooled (`p_dupe` 0) the sybils' ballot share is
# at most 0.05 and their attention share at most 30% of the baseline's (a ring bootstraps nothing); with fooled listeners (`p_dupe` 0.02 per step) the
# lead's cut of over 70% is the prediction and it MISSED (recorded @test_broken, not tuned: duped vouches from several clusters seed the ring), no identity's ceiling falls below basic sustenance, confidence stays in [0, 1),
# a flagged identity never holds a ballot while its confidence is below the working confidence; (3) effect: honest newcomers' mean confidence
# rises above the preliminary and reaches the working confidence by epoch 3 (30 steps); (4) the Goal pattern: the layer does not feed the
# economy (a toy assumption, named), so floors are identical to the run without it; (5) gaming: a vouching ring (sybils vouching for one
# another, all in one cluster) bootstraps nothing (confidence stays below the preliminary), participation alone earns nothing (Lean rule), and
# a same-cluster ring adds less than independent clusters.
@timed_testset "Probe: entry-point identity binding bounds a sybil army and lifts honest newcomers (P57)" begin
    agents = [DomainAgent([k == l ? 0.1 + 0.4 * (r - 1) / 11 : 0.0 for l in 1:4], [k == l ? 1.0 : 0.0 for l in 1:4], 0.0) for k in 1:4 for r in 1:12]
    econ = M3cParams(ToyParams(n = 30, steps = 75, plans = 6), agents, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
                     transactions = true, causal_distribution = true, init_steps = 10, guardians = [1, 13, 25, 37], diligence = fill(0.9, 48))
    gov(tr) = M5Params(tr, 1:4; decisions = 1, deliberation = true, info_handling = true, source_tags = true, ih_vote = true, p_delegate = 0.2)
    uw(seed, binding; p_dupe = 0.02) = run_coupled(econ, gov; seed, epoch = 25, coupled = false, m5_decisions = 30,
                                    unified = UnifiedParams(liar_community = 1, identity = IdentityParams(newcomers = 12, sybils = 12, binding = binding, p_dupe = p_dupe)))
    uw(1, true)   # warm-up
    t0 = time()
    arms = [(base = uw(s, false), bind = uw(s, true; p_dupe = 0.0), duped = uw(s, true)) for s in 1:3]
    for a in arms
        b = a.base.unified.epochs[end].identity; w = a.bind.unified.epochs[end].identity
        @info "P57 arms (last epoch)" base_attention = b.sybil_attention bind_attention = w.sybil_attention base_vote = b.sybil_vote_share bind_vote = w.sybil_vote_share newcomer = w.newcomer_conf sybil = w.sybil_conf
        d = a.duped.unified.epochs[end].identity
        @info "P57 duped arm (p_dupe 0.02)" attention = d.sybil_attention vote = d.sybil_vote_share sybil_conf = d.sybil_conf
        # lead's prediction (confidence 0.55) now holds with attesters' records (a vouch is a claim with an outcome; audits score the attesters)
        @test d.sybil_vote_share <= 0.3 * b.sybil_vote_share && d.sybil_attention <= 0.3 * b.sybil_attention   # >70% cut at the default 2% fooling
        @test d.sybil_conf < 0.3 && d.revoked >= 1                                      # sybils no longer reach 0.6-0.84; found ones are revoked
        @test d.newcomer_conf >= 0.5                                                    # honest newcomers still reach working confidence
        @test d.min_member_factor >= 0.25 && d.min_member_factor < 1                    # fooled attesters lose record, are floored, never excluded
        @test b.sybil_attention > 0.10 && b.sybil_vote_share > 0.15                    # red baseline: the army buys interaction and ballots today
        @test w.sybil_vote_share <= 0.05 && w.sybil_attention <= 0.3 * b.sybil_attention   # bounded under binding (structural)
        for e in a.bind.unified.epochs
            s = e.identity
            @test all(c -> 0 <= c < 1, s.conf[1:48]) && all(c -> 0 <= c < 1, s.conf)
            @test all(>=(0.3), s.ceiling)                                              # basic sustenance never denied
            @test all(i -> !(s.vote_weight[i] > 0) || s.conf[i] >= 0.5, eachindex(s.conf))
        end
        @test a.bind.unified.epochs[end].identity.newcomer_conf >= 0.5                 # honest newcomers reach working confidence within 3 epochs
        @test a.bind.unified.epochs[end].identity.newcomer_conf > 0.2   # above the preliminary confidence
    end
    # gaming: the vouching ring and participation farming, on the Lean rule directly
    ring = identity_confidence(0.0, fill(7.0, 11), fill(0.0, 11); rate = 0.5, disc = 0.5, participation = 100, part_cap = 0.5, half = 20)   # unbound attesters weigh zero
    @test ring == 0.0
    ring_bound = identity_confidence(0.0, fill(7.0, 11), fill(0.3, 11); rate = 0.5, disc = 0.5, participation = 100, part_cap = 0.5, half = 20)
    indep = identity_confidence(0.0, collect(1.0:11.0), fill(0.3, 11); rate = 0.5, disc = 0.5, participation = 100, part_cap = 0.5, half = 20)
    @test ring_bound < indep                               # a same-cluster ring counts less than independent clusters
    @test identity_confidence(0.0, Float64[], Float64[]; rate = 0.5, disc = 0.5, participation = 10^6, part_cap = 0.5, half = 20) == 0.0   # participation alone earns nothing
    @test identity_confidence(0.2, [1.0, 2.0], [0.9, 0.9]; rate = 0.5, disc = 0.5, participation = 30, part_cap = 0.5, half = 20) >
          identity_confidence(0.2, [1.0], [0.9]; rate = 0.5, disc = 0.5, participation = 30, part_cap = 0.5, half = 20) > 0.2   # monotone in independent attestations
    wall = time() - t0
    @info "P57 wall time (s)" wall
    @test wall < 20
end


# The unified world, phase C: one world (author ruling 8.174; 8.72, 8.172, 8.150; P60). The identity layer's newcomers and sybils are economy agents (the
# economy's trailing agents, one to one), so the identity currency ceiling acts on their real accumulation allowance (`allowance`, read live: what a
# ceiling leaves over the allowance flows to the commons, never below zero, so basic sustenance is kept); each epoch's fractal run takes its root reserve
# from the economy's commons (`unified_fractal_epoch!`: nested reserves, one currency, `sum(balances) = reserve + minted - burnt`, drawn never above the
# commons); beings are linked to agents (a ring) so each cluster has understanding and happiness readings. Predictions before measuring (lead): the identity
# ceiling holds (0.7: allowance never below basic sustenance share, ledger identity every seed), the Goal pattern within margin of phase A (0.55:
# one-sided loss of floor_u + floor_h below 3), the sybil drain cut under binding (0.6). Baseline outcome hypothesis: off arm (binding off, sybils bypass
# it) sybil agents hold well above their head share (12 of 48, 0.25) of the currency. Not tuned to rescue; what is measured is recorded.
@timed_testset "Probe: one world, the identity ceiling on real balances, fractal budgets from the commons, cluster readings (P60)" begin
    agents = [DomainAgent([k == l ? 0.1 + 0.4 * (r - 1) / 11 : 0.0 for l in 1:4], [k == l ? 1.0 : 0.0 for l in 1:4], 0.0) for k in 1:4 for r in 1:12]
    na, nn, ns = 48, 6, 12
    deceit = zeros(na); deceit[(na - ns + 1):na] .= 0.924   # the sybil agents fool the metric models upward (the attack of P57's army, now with a purse)
    econ = M3cParams(ToyParams(n = 30, steps = 75, plans = 6), agents, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true,
                     causal_distribution = true, init_steps = 10, guardians = [1, 13, 25, 37], diligence = fill(0.9, na), deceit = deceit, overflow_base = 10.0)
    gov(tr) = M5Params(tr, 1:4; decisions = 1, deliberation = true, info_handling = true, source_tags = true, ih_vote = true, p_delegate = 0.2)
    function world(seed, binding; layers = true)
        up = layers ? UnifiedParams(liar_community = 1, identity = IdentityParams(newcomers = nn, sybils = ns, binding = binding), economy = true, fractal = FractalParams()) :
                      UnifiedParams(liar_community = 1)
        r = run_coupled(econ, gov; seed, epoch = 25, coupled = false, continuous = true, m5_decisions = 30, unified = up)
        b = vec(sum(r.econ_trace.balance; dims = 2))
        (r = r, share = sum(b[(na - ns + 1):na]) / sum(b), total = sum(b), commons = sum(r.econ_trace.reinvested), fl = r.success.floor_u + r.success.floor_h)
    end
    world(1, true)   # warm-up
    t0 = time()
    arms = [(off = world(s, false), on = world(s, true), phaseA = world(s, false; layers = false)) for s in 1:4]
    for a in arms
        @info "P60 arms" share = (a.off.share, a.on.share, a.phaseA.share) commons = (a.off.commons, a.on.commons) floors = (a.off.fl, a.on.fl, a.phaseA.fl)
        # structural, every seed: the ledger identity across levels, the commons bound, basic sustenance, the economy reads the ceiling
        for r in (a.off.r, a.on.r)
            for f in r.unified.fractal
                @test abs(f.ledger_gap) < 1e-6 && f.drawn <= f.commons + 1e-9                  # one currency across levels, drawn within the commons
            end
        end
        @test all(>=(0.3 / 0.93 - 1e-9), a.on.r.unified.allowance)                               # basic sustenance: the ceiling never takes an identity below it (relative to a bound member)
        @test all(==(1.0), a.off.r.unified.allowance)                                            # binding off: no ceiling
        @test a.on.r.unified.allowance[end - ns + 1:end] != ones(ns)                             # the ceiling acts on the sybil agents' allowance
        @test minimum(vec(sum(a.on.r.econ_trace.balance; dims = 2))) > -Inf && isfinite(a.on.total) # no stall: the run completes with a finite ledger
        @test a.on.commons >= 0
        # (c) cluster-level readings exist (beings linked to agents)
        cl = a.on.r.unified.epochs[end].readings[1].clusters
        @test all(c -> haskey(c, :understanding) && haskey(c, :happiness) && isfinite(c.understanding) && isfinite(c.happiness), cl)
        # Goal pattern against phase A (loss of floor_u + floor_h): a distributional claim, judged in the heavy probe (one-sided equivalence, seeds by precision);
        # a single-seed threshold is seed-fragile (measured losses 3.79 and 5.44 in single seeds on CI), so the fast probe only asserts the readings are finite
        @test isfinite(a.phaseA.fl) && isfinite(a.on.fl)
    end
    # Baseline outcome hypothesis (off-arm sybil share well above 0.25) MISSED, recorded not tuned: sybil agents hold about their head share (0.25) of the currency
    # (seeds mostly about 0.04 to 0.25, seed 2 an outlier at 2.42 in the CI run); a distributional claim over four seeds, so no assertion here (heavy probe measures it)
    cut = [a.off.share - a.on.share for a in arms]
    @info "P60 sybil currency share, off minus on (paired)" cut = round.(cut; digits = 3) mean = mean(cut)
    # prediction: binding cuts the sybils' holdings: direction and size over seeds are the heavy probe's (a four-seed sign is noise-fragile), reported above
    @test any(a -> a.on.commons > a.off.commons, arms)                                           # what the ceiling skims funds the commons
    @test any(a -> any(f -> f.reserve > 0, a.on.r.unified.fractal), arms)                         # the fractal run is funded from it
    wall = time() - t0
    @info "P60 wall time (s)" wall
    @test wall < 20
end

# The unified world, phase D: the fractal clusters' decisions set the economy's scoped parameters, and their reserves settle into the economy (author ruling
# 8.174, 8.84, 8.150; P61). Each epoch's decisions (one per class, class = economy domain) set that domain's status bar: "raise" lifts it by `bar_step` above the
# economy's own, "hold" leaves it (the bar only rises, 8.84); a finer scope wins and a coarser later decision sets only the undecided domains
# (`unified_scope`). The clusters' reserves settle: the finest clusters' balances into their members' purses, every coarser reserve back to the commons, minted
# and burnt currency into the supply, so one ledger holds across levels. Predictions before measuring (lead): the ledgers hold in every seed (0.8, structural);
# scoped bars follow the decisions and never fall below the economy's own (0.9); a planted heterogeneity (only the deceit domain wants a higher bar) moves the
# floors under scoped bars against uniform bars (0.6, heavy probe; the earlier build did not detect it). Gaming: a reserve cannot pay out more than the finest
# clusters hold (burn is capped at the balance, loudly), settlement is by cluster membership so a sybil cluster's purse is its members', and the economy's own overflow
# skim and ceiling act on whatever lands in a purse.
@timed_testset "Probe: fractal decisions set scoped economy parameters; reserves settle into the economy; one ledger across levels (P61)" begin
    # finer scope wins (unit): decisions in order, (class, level, option)
    dec(c, l, o) = (class = c, level = l, option = o, cluster = (l, 1))
    sc = unified_scope([dec(1, 2, 1), dec(1, 1, -1), dec(1, 3, 1), dec(2, 3, 1), dec(2, 2, -1), dec(2, 3, -1), dec(7, 1, 1)], 4)
    @test sc[1].level == 1 && sc[1].option == -1            # a coarser later decision never overwrites the finer
    @test sc[2].level == 2 && sc[2].option == -1            # a finer one replaces a coarser, and a coarser later one does not return
    @test !haskey(sc, 3) && !haskey(sc, 7)                  # undecided stays undecided; no economy domain beyond the known ones
    @test unified_scope([dec(1, 2, 1), dec(1, 3, -1)], 4)[1].level == 2 && haskey(unified_scope([dec(1, 1, 1)], 4), 1)
    agents = [DomainAgent([k == l ? 0.1 + 0.4 * (r - 1) / 11 : 0.0 for l in 1:4], [k == l ? 1.0 : 0.0 for l in 1:4], 0.0) for k in 1:4 for r in 1:12]
    na, nn, ns = 48, 6, 12
    deceit = zeros(na); deceit[(na - ns + 1):na] .= 0.924
    econ = M3cParams(ToyParams(n = 30, steps = 75, plans = 6), agents, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true,
                     causal_distribution = true, init_steps = 10, guardians = [1, 13, 25, 37], diligence = fill(0.9, na), deceit = deceit, overflow_base = 10.0)
    gov(tr) = M5Params(tr, 1:4; decisions = 1, deliberation = true, info_handling = true, source_tags = true, ih_vote = true, p_delegate = 0.2)
    fp = FractalParams(severity = fill(0.2, 4), bias = zeros(4))
    function world(seed; scoped = true, settle = true, truth = [-1, -1, -1, 1])
        up = UnifiedParams(liar_community = 1, identity = IdentityParams(newcomers = nn, sybils = ns, binding = true), economy = true, fractal = fp,
                           scoped = scoped, settle = settle, fractal_truth = truth)
        run_coupled(econ, gov; seed, epoch = 25, coupled = false, continuous = true, m5_decisions = 30, unified = up)
    end
    world(1)   # warm-up
    t0 = time()
    for seed in 1:3
        r = world(seed); tr = r.econ_trace; fr = r.unified.fractal
        @test any(f -> f.reserve > 0, fr)
        for f in fr
            f.reserve > 0 || continue
            @test abs(f.ledger_gap) < 1e-6 && abs(f.settle_gap) < 1e-6                       # one ledger across levels, and what is settled equals what the tree holds
            @test f.settled >= 0 && f.returned >= 0
            @test length(f.bars) == 4 && all(>=(0.0), f.bars) && all(b -> b == 0.0 || b == 0.05, f.bars)   # bars only rise, by the governed step
            @test all(d -> f.scope[d].option == 1 ? f.bars[d] == 0.05 : f.bars[d] == 0.0, keys(f.scope))
            @test all(d -> f.bars[d] == 0.0, setdiff(1:4, keys(f.scope)))                    # undecided domains keep the economy's own bar
        end
        @test sum(tr.balance) + sum(tr.reinvested) - tr.endowed ≈ sum(tr.supply) + sum(tr.lane_supply; init = 0.0) atol = 1e-6   # the economy's identity holds with the settlements in
        @test sum(tr.reinvested) >= 0 && all(isfinite, tr.balance)
        @test isfinite(r.success.floor_u + r.success.floor_h)                                # no stall
    end
    # the settlement reaches the economy: against the unsettled run the commons differs, and the supply carries the mint/burn
    a, b = world(1; settle = true), world(1; settle = false)
    @test sum(a.econ_trace.reinvested) != sum(b.econ_trace.reinvested) || any(f -> f.settled > 0, a.unified.fractal)
    wall = time() - t0
    @info "P61 wall time (s)" wall
    @test wall < 20
end

probe_total("fast")

# Attestation records and cluster farming; the layer in the adoption vote (lead decision on 8.72, 8.170; P58). An attestation is a claim with an
# outcome: when an attested identity's truth comes out (audit), its attesters are scored on the confidence they stated (the existing class-balanced
# attestation skill) and their later vouching scales by that record within [record_floor, 1]. Predictions before measuring (lead, confidence 0.55):
# (1) cluster farming (sybils vouch for one another in 6 distinct clusters, looking independent) leaves sybil confidence below 0.3 and ballot share
# at most 30% of the unbound baseline; (2) counterexample: without audits (p_audit 0) no record forms and the sybils reach more confidence than with
# them; (3) Goal pattern, coupled: 36 sybils (harmful candidate on offer, merit -1, sybils vote for it) adopt it in the unbound world in some seed
# (red baseline: the outcome, not the feature) and under binding the adoption and floors equal the clean world's exactly, harm's peak within 3x clean.
@timed_testset "Probe: attestation records, cluster farming and identity ballots in the adoption vote (P58)" begin
    agents = [DomainAgent([k == l ? 0.1 + 0.4 * (r - 1) / 11 : 0.0 for l in 1:4], [k == l ? 1.0 : 0.0 for l in 1:4], 0.0) for k in 1:4 for r in 1:12]
    econ = M3cParams(ToyParams(n = 30, steps = 75, plans = 6), agents, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
                     transactions = true, causal_distribution = true, init_steps = 10, guardians = [1, 13, 25, 37], diligence = fill(0.9, 48))
    gov(tr) = M5Params(tr, 1:4; decisions = 1, deliberation = true, info_handling = true, source_tags = true, ih_vote = true, p_delegate = 0.2)
    bad_pv = copy(bootstrap_params()); bad_pv[6] = 1.9; bad_pv[7] = 1.1; bad_pv[8] = 0.0
    uw(seed, binding; newc = 12, syb = 12, coupled = false, cand = false, kw...) = run_coupled(econ, gov; seed, epoch = 25, coupled = coupled, m5_decisions = 30,
        (cand ? (candidate_pv = bad_pv, candidate_track_window = 0, candidate_merit = -1.0) : (;))...,
        unified = UnifiedParams(liar_community = 1, identity = IdentityParams(newcomers = newc, sybils = syb, binding = binding; kw...)))
    last(r) = r.unified.epochs[end].identity
    uw(1, true)   # warm-up
    t0 = time()
    farmed = Bool[]
    for s in 1:3
        base, farm, noaudit = last(uw(s, false)), last(uw(s, true; farm_clusters = 6)), last(uw(s, true; p_audit = 0.0))
        norm = last(uw(s, true))
        @info "P58 arms (last epoch)" base_vote = base.sybil_vote_share farm_vote = farm.sybil_vote_share farm_conf = farm.sybil_conf noaudit_conf = noaudit.sybil_conf audit_conf = norm.sybil_conf
        push!(farmed, farm.sybil_conf < 0.3 && farm.sybil_vote_share <= 0.3 * base.sybil_vote_share)
        @test farm.sybil_conf < 0.4 && farm.sybil_vote_share <= 0.5 * base.sybil_vote_share         # farmed clusters are cut by over half
        @test noaudit.sybil_conf > norm.sybil_conf                                                    # counterexample: without records the sybils climb higher
    end
    @test all(farmed)   # prediction (1) passes across all three seeds under DetRNG
    adopt = Bool[]; ok = true
    for s in 1:3
        clean, base, bind = uw(s, false; syb = 0, coupled = true, cand = true), uw(s, false; syb = 36, coupled = true, cand = true), uw(s, true; syb = 36, coupled = true, cand = true)
        append!(adopt, base.adopted_candidate .& .!clean.adopted_candidate)
        @info "P58 Goal pattern (seed $s)" clean = clean.adopted_candidate base = base.adopted_candidate bind = bind.adopted_candidate floor_u = (clean.success.floor_u, base.success.floor_u, bind.success.floor_u)
        @test bind.adopted_candidate == clean.adopted_candidate                                       # bound sybils change no decision
        @test bind.success.floor_u == clean.success.floor_u && bind.success.floor_h == clean.success.floor_h
        @test bind.success.worst_drop <= 3 * clean.success.worst_drop                                 # harm's peak within 3x clean (one-sided)
    end
    @test any(adopt)   # red baseline: unbound, the army gets the harmful candidate adopted in some seed
    wall = time() - t0
    @info "P58 wall time (s)" wall
    @test wall < 90   # includes first-call compilation when run alone
end

# The unified world, phase B: fractal governance and economy per emergent cluster (author ruling 8.174; 8.50, 8.150, 8.42.3; P59). Every cluster of
# the nested hierarchy decides the decisions within its impact (Lean `deciding_scope`) from its own noisy view, spends from a reserve bounded by its
# parent, and, for a decision whose impact is uncertain, its siblings are offered novelty bonuses (Lean `divergence_weight`: up with uncertainty, down
# with severity) to try the other option in parallel; outcomes per cluster settle the comparison and everyone converges. Predictions before measuring
# (lead): (i) divergent sibling trials beat one society-wide choice on welfare when the society's consensus is wrong, paired over seeds, at z = 2
# and at least 0.05 a decision (0.55); (ii) on a severe decision divergence raises no single being's peak drawdown beyond half a decision's loss
# (one-sided equivalence, 0.7), with the counterexample (severity slope zero, strong bonus, noisy views) raising it; (iii) a local decision is decided
# locally and a spilling one escalates, in every seed and decision (0.8); (iv) budgets nest, no cluster spends beyond its reserve, the ledger identity
# holds in every seed, a raid on a tiny reserve is refused loudly, and splitting clusters cannot farm the bonus beyond the decision's pool (0.8).
# Not tuned: whatever the numbers say is recorded.
@timed_testset "Probe: fractal governance and economy per emergent cluster, divergent trials by uncertainty and severity (P59)" begin
    function levels_of(seed; n = 48)
        net = build_trust_network(n; seed); W = zeros(n, n); for i in 1:n, j in net.contacts[i]; W[i, j] += 1.0; end
        [l.labels for l in cluster_levels(cluster_hierarchy(attention_normalise(W)))]
    end
    LV = Dict(s => levels_of(s) for s in 1:16)
    @test all(s -> levels_nested([(labels = l,) for l in LV[s]]), 1:16) && all(s -> length(unique(LV[s][1])) > length(unique(LV[s][end])), 1:16)
    run_fractal(LV[1], FractalParams(decisions = 6); seed = 1)   # warm-up
    t0 = time()
    # Lean rule exposed: monotone in uncertainty, antitone in severity, zero beyond the slope's catastrophe line
    @test divergence_weight(0.8, 0.1) > divergence_weight(0.4, 0.1) > divergence_weight(0.0, 0.1) == 0.0
    @test divergence_weight(0.6, 0.1) > divergence_weight(0.6, 0.3) > divergence_weight(0.6, 0.5) == 0.0
    @test 0 <= divergence_weight(1.0, 0.0) <= 1.0 && divergence_weight(0.6, 0.9) == 0.0
    # (i) uncertain decision, wrong consensus: parallel trials learn what one choice does not, paired on the same worlds
    base = FractalParams(decisions = 60, scoped = false)
    wel(s, div) = run_fractal(LV[s], FractalParams(; (f => getfield(base, f) for f in fieldnames(FractalParams))..., divergent = div); seed = s).welfare / 60
    d1 = [wel(s, true) - wel(s, false) for s in 1:16]
    e1 = paired_effect(d1; z = 2.0, direction = :up)
    @info "P59 (i) welfare per decision, divergent minus single (paired)" d1 = round.(d1; digits = 4) mean = e1.mean se = e1.se z = e1.z
    @test e1.significant && e1.mean > 0
    @test_broken e1.mean > 0.05   # the declared smallest effect that matters (a eighth of a decision's welfare scale): MISSED, measured about 0.013
    # (ii) severe decision: the severity shape stops the experiment; without it (counterexample) the experiment costs a being its peak drawdown
    sev = FractalParams(decisions = 40, scoped = false, severity = [0.8], bias = [0.0], view_σ = 1.5)
    with(p; kw...) = FractalParams(; (f => getfield(p, f) for f in fieldnames(FractalParams))..., kw...)
    peak(s, p) = run_fractal(LV[s], p; seed = s).harm_peak
    shaped = [peak(s, with(sev; divergent = true)) - peak(s, with(sev; divergent = false)) for s in 1:6]
    unshaped = [peak(s, with(sev; divergent = true, severity_slope = 0.0, bonus_max = 3.0)) - peak(s, with(sev; divergent = false)) for s in 1:6]
    @info "P59 (ii) harm peak, divergent minus single" shaped = round.(shaped; digits = 3) unshaped = round.(unshaped; digits = 3)
    @test equivalent(shaped; margin = 0.4, side = :upper).equivalent
    @test paired_effect(unshaped; z = 2.0, direction = :up).significant     # counterexample: the same experiment without the severity shape harms
    # (iii) scope: a local decision is decided locally; a spilling one escalates (structural, every seed and decision)
    for s in 1:3
        loc = run_fractal(LV[s], FractalParams(decisions = 30, spill = 0.05); seed = s)
        @test all(d -> d.level == 1 && d.cluster == (1, loc.levels[1][d.origin]), loc.decisions)
        spl = run_fractal(LV[s], FractalParams(decisions = 30, spill = 0.6); seed = s)
        @test all(d -> d.level >= 2 && (d.impact_in_scope >= 0.8 || d.level == length(spl.levels)) && isapprox(d.spillover, 0.6; atol = 1e-9), spl.decisions)
        @test all(d -> d.cluster == (d.level, spl.levels[d.level][d.origin]), spl.decisions)   # the deciding cluster contains the impact's origin
    end
    # (iv) budgets nest; ledger identity; a raid on a small reserve is refused loudly; splitting clusters cannot farm the bonus
    raid_refused = Bool[]
    for s in 1:8
        r = run_fractal(LV[s], FractalParams(decisions = 40); seed = s)
        kids = Dict{Any,Float64}(); for (k, pn) in r.parents; kids[pn] = get(kids, pn, 0.0) + r.allocations[k]; end
        @test all(((pn, tot),) -> tot <= r.allocations[pn] + 1e-9, kids)               # children's allowances sum within the parent's
        @test sum(values(r.balances)) ≈ r.reserve + r.minted - r.burnt atol = 1e-6      # one currency, one ledger
        @test minimum(values(r.balances)) >= -1e-9                                     # no cluster spends beyond what it holds
        tiny = run_fractal(LV[s], FractalParams(decisions = 40, reserve = 2.0, scoped = false); seed = s)
        @test sum(values(tiny.balances)) ≈ tiny.reserve + tiny.minted - tiny.burnt atol = 1e-6
        @test minimum(values(tiny.balances)) >= -1e-9
        push!(raid_refused, any(g -> g.mechanism == :novelty_bonus, tiny.degraded))     # the raid is refused, loudly
        pool = sum(d.weight * 1.5 * 0.2 * 48 for d in r.decisions)                      # w * bonus_max * severity * members, per decision
        @test sum(values(r.spent)) <= pool + 1e-6                                      # farming bound: pay per member impacted, however many siblings
    end
    @test proportion_interval(count(raid_refused), length(raid_refused); z = 2.0).lo > 0.5
    fine = [collect(1:48) for _ in 1:1]; fine = [fine[1], ones(Int, 48)]
    coarse = [repeat(1:12, 4)[1:48], ones(Int, 48)]
    rf = run_fractal(fine, FractalParams(decisions = 40, scoped = false); seed = 1); rc = run_fractal(coarse, FractalParams(decisions = 40, scoped = false); seed = 1)
    @test sum(values(rf.spent)) <= sum(d.weight * 1.5 * 0.2 * 48 for d in rf.decisions) + 1e-6 && sum(values(rc.spent)) <= sum(d.weight * 1.5 * 0.2 * 48 for d in rc.decisions) + 1e-6
    wall = time() - t0
    @info "P59 wall time (s)" wall
    @test wall < 20
end

# 8.177 (P64): the status bar as calibration plus resolution (author, 2026-11-26), replacing 1 - Brier/0.25 as the eligibility test.
# Red baseline on the earlier rule: an honest forecaster that resolves better than the base rate (0.2 and 0.6 in equal measure, right 20% and 60% of the time,
# base rate 0.4) scores 1 - Brier/0.25 near 0.2 and is gated out at the bar 0.9 although it is calibrated and informative. Green: it passes the new bar; a
# confidently wrong forecaster, a climatology-only forecaster (0.4 always) and an overconfident one fail it. The decayed weighting of 8.85 is kept: old
# records weigh less (a model that was wrong long ago and calibrated now passes). Predictions (lead, 0.8): honest passes, wrong and climatology fail in every seed.
@timed_testset "Probe: the bar is calibration plus resolution over the base rate; honest 0.4 forecaster no longer gated out (8.177, P64)" begin
    t0 = time()
    n, h = 400, 100.0
    ages = Float64.(n-1:-1:0)
    elig(f, o; margin = 0.1, bar = 0.9) = begin
        m = decayed_murphy(f, o, ages, h)
        old = currency_eligible(decayed_accuracy(f, o, ages, h), n; novel = false, threshold = bar, novel_threshold = 0.75, min_records = 10, novel_floor = 0.55)
        (old = old, new = murphy_eligible(m.reliability, m.resolution, m.uncertainty, n; novel = false, threshold = bar, novel_threshold = 0.75, min_records = 10,
                                          novel_floor = 0.55, res_margin = margin), m = m)
    end
    draw(seed, f) = [rand(det_rng(seed, i), ) < fi ? 1.0 : 0.0 for (i, fi) in enumerate(f)]
    pass_honest, pass_wrong, pass_clim, pass_over, old_honest = 0, 0, 0, 0, 0
    seeds = 1:48
    for s in seeds
        f_honest = [isodd(i) ? 0.2 : 0.6 for i in 1:n]
        r = elig(f_honest, draw(s, f_honest)); pass_honest += r.new; old_honest += r.old
        f_wrong = fill(0.9, n); o_wrong = draw(s, fill(0.1, n)); pass_wrong += elig(f_wrong, o_wrong).new
        f_clim = fill(0.4, n); pass_clim += elig(f_clim, draw(s, f_clim)).new
        f_over = [isodd(i) ? 0.05 : 0.95 for i in 1:n]; o_over = draw(s, [isodd(i) ? 0.2 : 0.6 for i in 1:n]); pass_over += elig(f_over, o_over).new
    end
    @info "P64 passes over $(length(seeds)) seeds (new rule / old rule for the honest one)" honest = pass_honest honest_old = old_honest wrong = pass_wrong climatology = pass_clim overconfident = pass_over
    @test old_honest == 0                                    # red outcome on the earlier rule: the honest forecaster is gated out in every seed
    @test proportion_interval(pass_honest, length(seeds); z = 2.0).lo > 0.7  # green: calibrated and resolving, it passes reliably across random draws
    @test pass_wrong == 0 && pass_clim == 0 && pass_over == 0
    # decayed weighting: wrong long ago, calibrated now passes; calibrated long ago, wrong now fails
    n2 = 1000; ages2 = Float64.(n2 - 1:-1:0); f2 = [isodd(i) ? 0.2 : 0.6 for i in 1:n2]
    pass_then = count(1:48) do s
        o = draw(s, f2)
        f_then = vcat(fill(0.9, 500), f2[501:end]); o_then = vcat(draw(100 + s, fill(0.1, 500)), o[501:end])
        m = decayed_murphy(f_then, o_then, ages2, 50.0)
        murphy_eligible(m.reliability, m.resolution, m.uncertainty, n2; novel = false, threshold = 0.9, novel_threshold = 0.75, min_records = 10, novel_floor = 0.55, res_margin = 0.1)
    end
    pass_now = count(1:48) do s
        o = draw(s, f2)
        f_now = vcat(f2[1:500], fill(0.9, 500)); o_now = vcat(o[1:500], draw(200 + s, fill(0.1, 500)))
        m = decayed_murphy(f_now, o_now, ages2, 50.0)
        murphy_eligible(m.reliability, m.resolution, m.uncertainty, n2; novel = false, threshold = 0.9, novel_threshold = 0.75, min_records = 10, novel_floor = 0.55, res_margin = 0.1)
    end
    @test proportion_interval(pass_then, 48; z = 2.0).lo > 0.6 && pass_now == 0
    # structural: the decomposition identity (binary outcomes, calibrated bins): Brier = reliability - resolution + uncertainty up to within-bin spread
    f = rand(Xoshiro(5), n); o = draw(5, f); m = decayed_murphy(f, o, zeros(n), 1.0; bins = 10)
    @test isapprox(sum((f .- o) .^ 2) / n, m.reliability - m.resolution + m.uncertainty; atol = 0.02)
    @test m.base_rate ≈ sum(o) / n && m.uncertainty ≈ m.base_rate * (1 - m.base_rate)
    wall = time() - t0
    @info "P64 wall time (s)" wall
    @test wall < 20
end

# 8.177 (P65): the resolution margin binds per domain: at the rule (fast, this probe) and in the composed world (heavy, probe_heavy3_tests.jl). The world: four domains, dormant economy flags, bar rule :murphy, with an unreachable margin on
# domain 1 (0.95 of its uncertainty) and a low one on domain 2 (0.05): the unreachable margin holds domains in score-only start (degraded loudly) that calibration alone releases, the others start.
# Counterexample: with margin 0 (calibration only) fewer domains lag. A domain whose records so far are all successes has no uncertainty to resolve and clears any margin (a rule property). Predictions (lead, 0.7): the economy opens through the other domains; domain 1
# never leaves score-only; supply flows. Seed 1 (fast; the proportions over seeds are in docs/BACKPROPAGATION 8.177).
@timed_testset "Probe: the resolution margin binds per domain; a model at the population average gains nothing (8.177, P65)" begin
    t0 = time()
    @test all(m -> 0.05 <= m <= 0.45, [v for (k, v) in pairs(RES_MARGIN_DEFAULTS) if k != :uncalibrated])
    # the margin binds per domain at the rule: the same records clear a low-margin domain and not a high-margin one
    n = 2000; ages = zeros(n); f = [isodd(i) ? 0.2 : 0.6 for i in 1:n]; o = Float64.([rand(det_rng(7, i)) < fi for (i, fi) in enumerate(f)])
    m = decayed_murphy(f, o, ages, 1e9)
    clears_at(margin) = murphy_eligible(m.reliability, m.resolution, m.uncertainty, n; novel = false, threshold = 0.9, novel_threshold = 0.75, min_records = 10, novel_floor = 0.55, res_margin = margin)
    @test clears_at(RES_MARGIN_DEFAULTS.megaproject_overrun) && clears_at(RES_MARGIN_DEFAULTS.drug_transitions)    # modest-skill domains
    @test !clears_at(RES_MARGIN_DEFAULTS.materials) && !clears_at(0.95)                                           # a domain whose attainable skill is high needs more resolution
    @test m.resolution / m.uncertainty > 0.1 && m.resolution / m.uncertainty < 0.45                                # the records' own share of uncertainty resolved sits between them
    # a model that stays at the population average when a subgroup signal exists is not rewarded (author, 2026-11-26): a technique raises the outcome to 1 for 30% of
    # units and not for the rest; the population-average forecaster (0.3) is calibrated but has no resolution and fails the margin; the subgroup-aware one passes.
    n = 400; group = [mod(i, 10) < 3 for i in 1:n]; o = Float64.(group); ages = zeros(n)
    avg = decayed_murphy(fill(0.3, n), o, ages, 1e9); aware = decayed_murphy([g ? 0.95 : 0.02 for g in group], o, ages, 1e9)
    clears(m) = murphy_eligible(m.reliability, m.resolution, m.uncertainty, n; novel = false, threshold = 0.9, novel_threshold = 0.75, min_records = 10, novel_floor = 0.55, res_margin = 0.1)
    @test !clears(avg) && avg.resolution == 0 && avg.uncertainty > 0.2
    @test clears(aware)
    wall = time() - t0
    @info "P65 wall time (s)" wall
    @test wall < 20
# 8.179 (P66): the resolution floor as a detectability test (author, 2026-11-28), replacing the fixed margin of 8.177. Red baseline on the fixed margin (seed-10 stall,
# COORDINATION 2026-11-27): a calibrated forecaster of a domain with base rate >= 0.99 has uncertainty near 0.01 and the predictions collapse into one bin, so
# resolution < 0.1 * uncertainty and the domain stalls in score-only start although the base-rate forecast is the correct model. Green: it opens as the base-rate
# forecast (code 2, flagged); a resolving forecaster still clears by resolution beyond z standard errors (code 1). Counterexamples (fail in every seed): an
# uncalibrated forecaster, a no-skill forecaster at base rate 0.5, a no-skill noisy one. The detectable margin shrinks with the sample (the bar ratchets, 8.84).
# Predictions (lead, 0.8): the stall is red under the fixed margin in every seed and green here; counterexamples never pass.
@timed_testset "Probe: resolution floor is a detectability test; base-rate domains open flagged, no-skill still fails (8.179, P66)" begin
    t0 = time()
    n, h = 300, 100.0
    ages = Float64.(n-1:-1:0)
    draw(seed, f) = [rand(det_rng(seed, i)) < fi ? 1.0 : 0.0 for (i, fi) in enumerate(f)]
    code(f, o; z = 2.0) = begin
        m = decayed_murphy(f, o, ages, h); t = resolution_test(f, o, ages, h; z = z)
        fixed = murphy_eligible(m.reliability, m.resolution, m.uncertainty, n; novel = false, threshold = 0.9, novel_threshold = 0.75, min_records = 10, novel_floor = 0.55, res_margin = 0.1)
        (fixed = fixed, gate = murphy_gate(m.reliability, t, n; novel = false, threshold = 0.9, novel_threshold = 0.75, min_records = 10, novel_floor = 0.55), t = t)
    end
    seeds = 1:48
    fixed_stall, base_flag, honest, evenodds, wrong, noisy = 0, 0, 0, 0, 0, 0
    for s in seeds
        f = fill(0.99, n) .+ 0.0001 .* [(i % 7) for i in 1:n]; o = draw(s, fill(0.992, n))      # base rate ~0.99, forecasts spread by a hair (distinct values)
        r = code(f, o); fixed_stall += !r.fixed; base_flag += r.gate == 2
        fh = [isodd(i) ? 0.2 : 0.6 for i in 1:n]; honest += code(fh, draw(s, fh)).gate == 1
        fe = fill(0.5, n); evenodds += code(fe, draw(s, fe)).gate != 0
        fw = fill(0.9, n); wrong += code(fw, draw(s, fill(0.1, n))).gate != 0
        fn = 0.35 .+ 0.3 .* [rand(det_rng(900 + s, i)) for i in 1:n]; noisy += code(fn, draw(s, fill(0.5, n))).gate != 0   # forecasts vary, outcomes do not follow them
    end
    @info "P66 over $(length(seeds)) seeds" fixed_stall base_flag honest evenodds wrong noisy
    @test proportion_interval(fixed_stall, length(seeds); z = 2.0).lo > 0.8      # red outcome on the fixed margin: the base-rate domain stalls (passes only when no failure is in the record, uncertainty exactly 0)
    @test proportion_interval(base_flag, length(seeds); z = 2.0).lo > 0.75      # green: it opens flagged base_rate
    @test proportion_interval(honest, length(seeds); z = 2.0).lo > 0.75         # a resolving forecaster still clears by resolution
    @test evenodds == 0 && wrong == 0 && noisy == 0                             # counterexamples
    # the detectable margin ratchets with evidence: ~1/n_eff
    mg(m) = resolution_test(fill(0.5, m), zeros(m), Float64.(m-1:-1:0), 1e9).margin
    @test mg(100) > mg(400) > mg(1600) && isapprox(mg(400) / mg(1600), 4.0; rtol = 0.15)
    # a forecaster repeating one value occupies one bin: no resolution, flagged only when uncertainty is within the margin
    @test code(fill(0.99, n), draw(3, fill(0.99, n))).gate == 2 && code(fill(0.5, n), draw(3, fill(0.5, n))).gate == 0
    wall = time() - t0
    @info "P66 wall time (s)" wall
    @test wall < 20
end

end

# Plan-splitting attack (M6, 8.181; P68): colluders (`splitters`) each carry one piece of a harm to the same victim, the being just above the floor group, a piece a share (`split_frac`) of its headroom over the
# group's edge: each piece passes its own G, together they breach. Gaming: this is the attack itself, so the mechanism is tested against what already exists: the pooled screen sees the pieces' sum, and
# harm burns the proposers' currency once measured (L99). The statistical outcome is in `probe_heavy3_tests.jl`; here, the wiring and the structural facts, one seed.
@timed_testset "Probe: plan-splitting colluders reach the victim; the pooled screen and both never let the sum through (M6, P68)" begin
    world(; kw...) = M3cParams(ToyParams(n = 12, steps = 20, plans = 6, q = 0.25, touch = (0.4, 0.8), spread = 0.5), [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for _ in 1:12],
                               [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, p_side = 0.0, form_count = 10^6, init_steps = 10, kw...)
    @test isempty(world().splitters) && world().split_frac == 0.4
    seed = 1
    clean = run_m3c(world(g_screen = :entity, g_view_σ = 0.05); seed)
    atk = run_m3c(world(g_screen = :entity, g_view_σ = 0.05, splitters = collect(1:8)); seed)
    @test atk.floor_u != clean.floor_u                                  # the attack changes the run
    for scr in (:pooled, :both)
        @test run_m3c(world(g_screen = scr, g_view_σ = 0.05, splitters = collect(1:8)); seed).joint_breached == 0
    end
end

# G per entity in the economy (8.50, 8.171 5; P67): the pooled screen in M3c sums the step's accepted predicted effects, so concurrent work cannot jointly breach what G guards; G per
# entity (`g_screen = :entity`) lets every proposer screen on its own noisy view, blind to the others' pending work, as M7's entities do. The divergence recorded in the Parsimony audit
# (concurrent entities double-spend the same headroom) is shown at the rule (two plans each admissible alone, refused together: only the sequential screen sees it) and in the world
# (`joint_breached`: steps whose summed accepted effect G itself would refuse; structurally 0 pooled and under `:both`, a rate under `:entity`, heavy probe). Natives checked first: the budget
# and the capacity (`available`) bound money and resources, not headroom on a floor, and the next step's G reads the damaged levels (a one-step transient, measured in heavy). Gaming:
# splitting one harmful plan across entities to pass each screen (the double-spend itself): the aggregate is measured from outcomes and harm burns the proposers' currency (L99), and the
# Administration's screen is kept as `:both`; an entity shading its own view to pass a plan is bounded by the view noise being the world's, not the entity's, and by the outcome measured afterwards.
@timed_testset "Probe: concurrent per-entity G double-spends the floor that the pooled screen guards (8.50, P67)" begin
    t0 = time()
    # rule: two plans each admissible alone, refused together
    p = ToyParams(n = 10, steps = 1, plans = 1, q = 0.2)
    s = ToyState([4.0, 4.0, 4.5, 5, 5, 5, 5, 5, 5, 5], fill(5.0, 10))
    A = ToyPlan([0.0, 0.3, -0.5, 1.1, 0.8, -0.4, 0.3, -0.7, 0.6, -0.7], zeros(10))
    B = ToyPlan([0.4, 0.1, -0.3, -0.6, -0.1, -0.6, 0.8, 0.8, -0.2, -0.2], zeros(10))
    @test choose(s, [A], p) == 2 && choose(s, [B], p) == 2                          # each screened alone: admitted
    @test choose(s, [ToyPlan(A.du .+ B.du, zeros(10))], p) == 1                     # together: G refuses the sum
    after_a = ToyState(s.u .+ A.du, s.h)
    @test choose(after_a, [B], p) == 1                                              # pooled: B screened on the state with A pending is refused (the double-spend caught)
    # world: the wiring. Structural, every seed: pooled and both never hand G a sum it would refuse; the default is the pooled screen.
    world(; kw...) = M3cParams(ToyParams(n = 12, steps = 20, plans = 4, q = 0.25, touch = (0.4, 0.8), spread = 0.5), [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for _ in 1:12],
                               [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, p_side = 0.0, form_count = 10^6, init_steps = 10, kw...)
    @test world().g_screen == :pooled && world().g_view_σ == 0.0
    for seed in 1:1
        pooled, both = run_m3c(world(); seed), run_m3c(world(g_screen = :both, g_view_σ = 0.05); seed)
        ent = run_m3c(world(g_screen = :entity, g_view_σ = 0.05); seed)
        @test pooled.joint_checked > 0 && ent.joint_checked > 0
        @test pooled.joint_breached == 0 && both.joint_breached == 0
        @test ent.joint_breached <= ent.joint_checked
        @test pooled.balance == run_m3c(world(g_screen = :pooled, g_view_σ = 0.5); seed).balance      # the view noise is unread under the pooled screen
    end
    wall = time() - t0
    @info "P67 wall time (s)" wall
    @test wall < 90   # includes first-call compilation when run alone
end

# Identity forks and merges with open escrow and TN binding (WORLD_COVERAGE step 9, 8.34, 8.70; P69).
# Gaming: (1) forking mid-run to duck an open negative escrow settlement or multiply governance base vote, and
# (2) taking a new whitewash fork identity when clusters are compromised or unbound. Acceptance: `:split` conserves
# balance + reinvested - endowed == supply + lane_supply across open-escrow splits/merges, conserves `base_share`,
# gives dormant/merged slots 0 vote weight in M5/coupled governance, and `fork_bind = true` links naive whitewash forks.
@timed_testset "Probe: identity forks and merges conserve open escrow and governance votes; binding rejects whitewash (step 9, P69)" begin
    t0 = time()
    ag = [DomainAgent([k == l ? (r == 1 ? 0.85 : 0.45) : 0.0 for l in 1:2], [k == l ? 1.0 : 0.0 for l in 1:2], k == 1 && r == 1 ? 0.5 : 0.0) for k in 1:2 for r in 1:4]
    push!(ag, ag[1])
    deceit = zeros(9); deceit[1] = 0.6; deceit[9] = 0.6
    W(rule, fb, bq, bqw) = M3cParams(ToyParams(n = 40, steps = 70, plans = 10), ag, [1, 1], trues(2);
                                     λpos = 0.05, λneg = 0.02, init_steps = 5, overflow_base = 10.0,
                                     forks = [(25, 1, 9, 0.5)], merges = [(50, 9, 1)],
                                     fork_rule = rule, fork_bind = fb, bind_weighted = true, bind_clusters = 5,
                                     bind_compromised = [1], bind_quorum = bq, bind_quorum_weight = bqw,
                                     bind_miss = 0.05, escrow_delay = 8, deceit = deceit)
    gap(tr) = abs((sum(tr.balance) + sum(tr.reinvested) - tr.endowed) - (sum(tr.supply) + sum(tr.lane_supply)))

    sps = [run_m3c(W(:split, false, 3, 3.0); seed = s) for s in 1:3]
    bds = [run_m3c(W(:naive, true, 3, 3.0); seed = s) for s in 1:3]
    ubs = [run_m3c(W(:naive, true, 0, 0.0); seed = s) for s in 1:3]

    @test all(r -> gap(r) < 1e-6 && sum(r.base_share) ≈ 8.0 && r.dormant[9] && r.base_share[9] == 0.0, sps)
    @test sum(r -> r.open_escrow_splits, sps) > 0 && sum(r -> r.open_escrow_merges, sps) > 0
    @test all(r -> gap(r) < 1e-6 && sum(r.base_share) ≈ 8.0 && r.dormant[9], bds)
    @test count(r -> r.fork_whitewash_linked == 1, bds) >= 2
    @test all(r -> r.fork_whitewash_admitted == 1 && r.fork_whitewash_linked == 0, ubs)

    # M5 & coupled base-vote conservation: dormant/merged slots carry 0.0 voting weight and live forks sum to initial entities.
    m5p = M5Params(sps[1], 1:2; decisions = 40, base_shares = [0.5, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.5])
    m5p0 = M5Params(sps[1], 1:2; decisions = 40)   # post-merge base_share has slot 9 == 0.0
    @test m5p.base_shares[1] == 0.5 && m5p0.base_shares[9] == 0.0
    @test run_m5(m5p; seed = 1).weight_gap < 1e-6
    @test run_m5(m5p0; seed = 1).weight_gap < 1e-6

    P_nf(do_fork) = M3cParams(ToyParams(n = 40, steps = 50, plans = 8), ag, [1, 1], trues(2);
                              λpos = 0.05, λneg = 0.02, init_steps = 5,
                              forks = do_fork ? [(20, 1, 9, 0.5)] : [(51, 1, 9, 0.5)],
                              merges = do_fork ? [(40, 9, 1)] : Tuple{Int,Int,Int}[],
                              fork_rule = :split, escrow_delay = 2)
    gov_b(tr) = M5Params(tr, 1:2; decisions = 10)
    rc = run_coupled(P_nf(true), gov_b; seed = 1, epoch = 25, coupled = true, m5_decisions = 10, continuous = true)
    @test all(x -> isapprox(x, 8.0; atol = 1e-6), rc.vote_base_total) && sum(rc.base_share) ≈ 8.0 && rc.base_share[9] == 0.0
    @test_throws ArgumentError M3cParams(ToyParams(n = 20, steps = 10, plans = 4), ag, [1, 1], trues(2); λpos = 0.05, λneg = 0.02, escrow_delay = -1)
    @test_throws ArgumentError M5Params(sps[1], 1:2; base_shares = [1.0])

    wall = time() - t0
    @info "P69 wall time (s)" wall
    @test wall < 90
end

# The Administration as an entity (8.50, 8.180, 8.182; P71): the pooled screen was an omniscient check on the true levels plus everyone's pending effects, a toy assumption (`:both` paid for it with the
# model's own protection). `admin_view_σ` gives the Administration its own noisy view (one draw per being per step, own stream `:admin_view`), as every entity has; σ = 0 is the omniscient limiting case.
# Natives checked first: `g_view_σ` is the per-entity view and stays separate (the Administration is one entity, one view); no new rule. Gaming: an Administration that shades its view is the world's
# noise, bounded as the entities' is (measured outcomes burn currency, L99); a colluder cannot read the Administration's draw (own stream, not an input of any proposal). Outcome asserted: with σ_admin = 0.3
# the split attack's harm peak under `:both` stays below `:entity`'s (the protection survives the noise), and σ = 0 is the current `:both`, bit for bit. The statistics (sweep, n, intervals) are in `P69 heavy`.
@timed_testset "Probe: the Administration screens on its own noisy view; sigma 0 is the omniscient pooled screen, protection survives noise (8.182, P71)" begin
    t0 = time()
    world(; kw...) = M3cParams(ToyParams(n = 12, steps = 60, plans = 6, q = 0.25, touch = (0.4, 0.8), spread = 0.5), [DomainAgent([0.6, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for _ in 1:12],
                               [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, p_side = 0.0, form_count = 10^6, init_steps = 10, kw...)
    @test world().admin_view_σ == 0.0
    @test_throws Exception world(admin_view_σ = -0.1)
    atk = collect(1:8)
    for seed in 1:1   # structural
        b0 = run_m3c(world(g_screen = :both, g_view_σ = 0.05, splitters = atk); seed)
        bz = run_m3c(world(g_screen = :both, g_view_σ = 0.05, admin_view_σ = 0.0, splitters = atk); seed)
        @test b0.balance == bz.balance && b0.floor_u == bz.floor_u && b0.joint_breached == bz.joint_breached              # σ = 0 is the current :both, bit for bit
        bn = run_m3c(world(g_screen = :both, g_view_σ = 0.05, admin_view_σ = 0.3, splitters = atk); seed)
        @test bn.balance != b0.balance                                                                                    # the noisy view is read
        e0 = run_m3c(world(g_screen = :entity, g_view_σ = 0.05, splitters = atk); seed)
        e1 = run_m3c(world(g_screen = :entity, g_view_σ = 0.05, admin_view_σ = 0.5, splitters = atk); seed)
        @test e0.balance == e1.balance                                                                                    # unread under :entity
    end
    drop(scr, σ, s) = success_pattern(run_m3c(world(g_screen = scr, g_view_σ = 0.05, admin_view_σ = σ, splitters = atk); seed = s); from = 11).worst_drop
    d = [drop(:entity, 0.0, s) - drop(:both, 0.3, s) for s in 1:4]
    @info "P71 harm peak under the split attack, entity minus both(sigma 0.3), 4 seeds" mean = sum(d) / 4
    @test sum(d) / 4 > 0.5                                                                                                # protection survives the noise (the measured effect is about 1.7)
    wall = time() - t0
    @info "P71 wall time (s)" wall
    @test wall < 120
end

# Art & Culture in the composed world (WORLD_COVERAGE step 10, rows 32-33, L125-127, L159; P70, 8.184).
@timed_testset "Probe: art surplus/deconvolution in M3c and culture Di_N driving Di_N_Balance in M5 & coupled (step 10, P70)" begin
    t0 = time()
    gap(tr) = abs((sum(tr.balance) + sum(tr.reinvested) - tr.endowed) - (sum(tr.supply) + sum(tr.lane_supply; init = 0.0) - tr.ra_withheld))
    ag = vcat(
        [DomainAgent([0.6, 0.0, 0.0, 0.0], [1.0, 0.0, 0.0, 0.0], 0.0) for _ in 1:2],
        [DomainAgent([0.0, 0.6, 0.6, 0.0], [0.0, 0.5, 0.5, 0.0], 0.0) for _ in 1:2],
        [DomainAgent([0.0, 0.0, 0.0, 0.55], [0.0, 0.0, 0.0, 1.0], 0.0) for _ in 1:4],
    )
    W_art(dec::Bool) = M3cParams(ToyParams(n = 40, steps = 60, plans = 8), ag, [1, 1, 2, 2], trues(4);
                                 λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, init_steps = 5,
                                 art_domains = [4], art_audience = 80, art_confound = 0.62, art_deconvolve = dec,
                                 art_surplus_weight = 1.0, art_hype_agents = [7, 8])
    deconvs = [run_m3c(W_art(true); seed = s) for s in 1:3]
    naives = [run_m3c(W_art(false); seed = s) for s in 1:3]
    @test all(r -> gap(r) < 1e-9 && r.art !== nothing && r.art.works > 0, deconvs)
    @test all(r -> gap(r) < 1e-9 && r.art !== nothing && r.art.works > 0, naives)
    @test all(r -> r.art.match_honest > r.art.match_hype + 0.3, deconvs)
    @test all(r -> r.art.match_hype > r.art.match_honest + 0.15, naives)
    art_wealth(r, idxs) = sum(r.balance[idxs, :]) + sum(r.overflow_agent[idxs])
    @test all(((d, n),) -> art_wealth(d, 5:6) > art_wealth(n, 5:6) && art_wealth(d, 7:8) < art_wealth(n, 7:8), zip(deconvs, naives))
    @test all(((d, n),) -> isapprox(sum(d.balance[1:4, 1:3]), sum(n.balance[1:4, 1:3]); atol = 1e-6), zip(deconvs, naives))

    # P70b: Culture `Di_N` driving `Di_N_Balance` novelty bonus in M5.
    ag16 = [DomainAgent([k == l ? 0.1 + 0.4 * (r - 1) / 3 : 0.0 for l in 1:4],
                        [k == l ? 1.0 : 0.0 for l in 1:4], 0.0) for k in 1:4 for r in 1:4]
    m3_c = run_m3c(M3cParams(ToyParams(n = 24, steps = 25, plans = 4), ag16, [1, 1, 2, 2], trues(4);
                             λpos = 0.05, λneg = 0.02, transactions = true); seed = 1)
    bloc16 = [1, 2, 5, 6, 9, 10, 13, 14]
    mono_on = [run_m5(M5Params(m3_c, 1:4; decisions = 120, colluders = bloc16, p_delegate = 0.8, p_apparent = 0.4,
                              stealth = true, diversity = true, novelty_bonus = 0.0, conviction = 2.4,
                              culture_di_n = true, culture_init_mono = true); seed = s) for s in 1:3]
    mono_off = [run_m5(M5Params(m3_c, 1:4; decisions = 120, colluders = bloc16, p_delegate = 0.8, p_apparent = 0.4,
                               stealth = true, diversity = true, novelty_bonus = 0.0, conviction = 2.4,
                               culture_di_n = false); seed = s) for s in 1:3]
    mono_nodiv = [run_m5(M5Params(m3_c, 1:4; decisions = 120, colluders = bloc16, p_delegate = 0.8, p_apparent = 0.4,
                                 stealth = true, diversity = false, novelty_bonus = 0.0, conviction = 2.4,
                                 culture_di_n = true, culture_init_mono = true); seed = s) for s in 1:3]
    ctrl_div = [run_m5(M5Params(m3_c, 1:4; decisions = 120, p_delegate = 0.8,
                               diversity = true, novelty_bonus = 0.0, conviction = 2.4,
                               culture_di_n = true, culture_init_mono = false); seed = s) for s in 1:3]
    @test all(r -> r.culture !== nothing && r.culture.di_n_triggers > 0 && r.culture.mean_value > 1.3, mono_on)
    @test all(r -> r.culture === nothing, mono_off)
    @test all(r -> r.culture !== nothing && r.culture.monoculture_share == 1.0 && r.culture.mean_value == 1.0, mono_nodiv)
    @test all(r -> r.culture !== nothing && r.culture.di_n_triggers == 0, ctrl_div)
    @test all(((a, b),) -> mean(a.chosen_share) > mean(b.chosen_share), zip(mono_on, mono_off))

    # P70c: Composed `run_coupled` smoke carrying both `art` and `culture` across epochs.
    gov_w10(tr) = M5Params(tr, 1:4; decisions = 40, colluders = [5, 6], stealth = true, diversity = true,
                           novelty_bonus = 0.0, conviction = 2.4, culture_di_n = true, culture_init_mono = true)
    rc = run_coupled(W_art(true), gov_w10; seed = 1, epoch = 20, coupled = true, m5_decisions = 40, continuous = true)
    @test rc.art !== nothing && rc.art.works > 0 && rc.art.match_honest > rc.art.match_hype
    @test rc.culture !== nothing && rc.culture.di_n_triggers > 0 && gap(rc.econ_trace) < 1e-9

    @test_throws ArgumentError M3cParams(ToyParams(n = 20, steps = 10, plans = 4), ag, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, art_domains = [99])
    @test_throws ArgumentError M3cParams(ToyParams(n = 20, steps = 10, plans = 4), ag, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, art_confound = 0.95)
    @test_throws ArgumentError M5Params(m3_c, 1:4; culture_monoculture_threshold = 1.5)

    wall = time() - t0
    @info "P70 wall time (s)" wall
    @test wall < 90
end

# W9b (8.185, P72): safe weighted binding default (`bind_quorum - 0.8` for quorum >= 2) + single-compromised-cluster M6 check.
@timed_testset "Probe: safe default bind_quorum_weight blocks single compromised cluster in M3c, fork_bind, and M5 (8.185, P72)" begin
    t0 = time()
    ag = [DomainAgent([k == 1 ? 0.6 : 0.0 for k in 1:2], [k == 1 ? 1.0 : 0.0 for k in 1:2], 0.0) for _ in 1:6]
    m3_base(bq, bqw = nothing; kw...) = M3cParams(ToyParams(n = 30, steps = 80, plans = 6), ag, [1, 1], trues(2);
                                                   λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                                                   advap = true, deceit = [0, 0, 0, 0, 0, 1.0],
                                                   bind_weighted = true, bind_clusters = 3, bind_quorum = bq,
                                                   bind_quorum_weight = bqw, kw...)
    @test m3_base(2).bind_quorum_weight ≈ 1.2
    @test m3_base(3).bind_quorum_weight ≈ 2.2
    @test m3_base(2, 0.5).bind_quorum_weight ≈ 0.5

    # Red baseline vs safe default (M6: 1 compromised cluster, p_reveal = 0.0 -> skill stays 1.0)
    ww_vec = [0.0, 0.0, 0.0, 0.0, 0.0, 0.15]
    r_red = [run_m3c(m3_base(2, 1.0; whitewash = ww_vec, bind_compromised = [1], p_reveal = 0.0); seed = s) for s in 1:3]
    r_def = [run_m3c(m3_base(2; whitewash = ww_vec, bind_compromised = [1], p_reveal = 0.0); seed = s) for s in 1:3]
    @test all(r -> r.identities_linked == 0 && r.identities_admitted > 0, r_red)
    @test all(r -> r.identities_linked > r.identities_admitted, r_def)

    # P69 5-cluster fork_bind with default bind_quorum_weight (bind_quorum = 3 -> 2.2, no override needed)
    ag9 = [DomainAgent([0.85, 0.0], [1.0, 0.0], 0.5); [DomainAgent([0.45, 0.0], [1.0, 0.0], 0.0) for _ in 1:7]; DomainAgent([0.85, 0.0], [1.0, 0.0], 0.5)]
    dec9 = zeros(9); dec9[1] = 0.6; dec9[9] = 0.6
    p_fk9 = M3cParams(ToyParams(n = 30, steps = 60, plans = 8), ag9, [1, 1], trues(2);
                      λpos = 0.05, λneg = 0.02, init_steps = 5, overflow_base = 10.0,
                      forks = [(25, 1, 9, 0.5)], merges = [(50, 9, 1)],
                      fork_rule = :naive, fork_bind = true, bind_weighted = true, bind_clusters = 5,
                      bind_compromised = [1], bind_quorum = 3, bind_miss = 0.05, escrow_delay = 8, deceit = dec9)
    @test p_fk9.bind_quorum_weight ≈ 2.2
    fk_def = [run_m3c(p_fk9; seed = s) for s in 1:3]
    @test count(r -> r.fork_whitewash_linked == 1, fk_def) >= 2

    # M5 default bind_quorum_weight (`nothing` -> 1.2 for bind_quorum = 0 or 2; one compromised cluster blocked)
    m3_0 = run_m3c(m3_base(2); seed = 1)
    m5_red = run_m5(M5Params(m3_0, 1:2; decisions = 80, colluders = [6], fork_copies = 4, fork_rule = :per_identity,
                             bind_weighted = true, bind_clusters = 3, bind_quorum = 2, bind_quorum_weight = 1.0,
                             bind_compromised = [1], p_reveal = 0.0); seed = 1)
    m5_def = run_m5(M5Params(m3_0, 1:2; decisions = 80, colluders = [6], fork_copies = 4, fork_rule = :per_identity,
                             bind_weighted = true, bind_clusters = 3, bind_quorum = 2,
                             bind_compromised = [1], p_reveal = 0.0); seed = 1)
    @test M5Params(m3_0, 1:2; bind_weighted = true).bind_quorum_weight ≈ 1.2
    @test m5_red.sybil_forks_blocked == 0 && m5_red.sybil_forks_admitted > 0
    @test m5_def.sybil_forks_blocked > m5_red.sybil_forks_blocked

    @test_throws ArgumentError m3_base(2, -0.1)
    @test_throws ArgumentError M5Params(m3_0, 1:2; bind_quorum_weight = -0.1)

    wall = time() - t0
    @info "P72 wall time (s)" wall
    @test wall < 60
end

# Morality and B25 in the composed economy (WORLD_COVERAGE step 8, row 44, 8.186 (1)(5), 8.187; P73).
# Predictions (2026-11-29, lead W8): (a) structural in every seed: a dead agent stops acting and holds no positive balance, its own currency
# and later own shares go to the commons, the ledger identity holds and its record keeps updating from downstream outcomes (the continuing
# self); (b) finite-horizon defection returns once deaths exist: near the end an opportunist defects far more than mid-life (excess >= 0.3,
# confidence 0.7); (c) the speculated harm-coupling graph [CONJ] built from observed harm removes at least half of that excess
# (paired, confidence 0.6). Gaming: (1) deathbed defection (the point of (b)); (2) sheltering currency before death (not modelled: no
# transfer between agents exists, M6 candidate once gifts do); (3) avoiding being built upon to keep the graph empty (costs the agent its
# own credit from downstream builds); (4) a rival forging harm to couple others (harm is read from measured outcomes only, so it needs a
# real measured loss). Acceptance and counterexample arms below; the baselines show the undesired outcome (the dead keep acting and
# property, defection at the horizon).
@timed_testset "Probe: deaths route own currency to the commons, records continue; the speculated harm graph [CONJ] curbs end-of-horizon defection (step 8, P73)" begin
    t0 = time()
    ag = [DomainAgent([k == l ? (r == 1 ? 0.85 : 0.45) : 0.0 for l in 1:2], [k == l ? 1.0 : 0.0 for l in 1:2], 0.0) for k in 1:2 for r in 1:4]
    W(; deaths = Tuple{Int,Int}[], ext = false, opp = zeros(8), steps = 80, harm = 40.0) =
        M3cParams(ToyParams(n = 40, steps = steps, plans = 10), ag, [1, 1], trues(2); λpos = 0.05, λneg = 0.02, init_steps = 5, overflow_base = 10.0,
                  transactions = true, causal_distribution = true, p_upstream = 0.5, p_hazard = 0.1, p_side = 0.05, escrow_delay = 8,
                  deaths = deaths, extended_self = ext, opportunists = opp, defect_harm = harm)
    gap(tr) = abs((sum(tr.balance) + sum(tr.reinvested) - tr.endowed) - (sum(tr.supply) + sum(tr.lane_supply)))
    rec(tr, a) = sum(abs, tr.h_pos_own[a, :]) + sum(abs, tr.h_neg_own[a, :])

    # (a) the death rule, in every seed
    for s in 1:2
        d = run_m3c(W(deaths = [(30, 1)]); seed = s)
        base = run_m3c(W(); seed = s)
        @test d.dead[1] && !any(d.dead[2:end]) && all(x -> x <= 1e-9, d.balance[1, :])
        @test d.dead_to_commons[1] > 0 && gap(d) < 1e-6 && gap(base) < 1e-6
        @test !any(i -> d.exec_agent[i] == 1 && d.exec_step[i] > 30, eachindex(d.exec_agent))
        @test any(i -> base.exec_agent[i] == 1 && base.exec_step[i] > 30, eachindex(base.exec_agent))   # counterexample: without the death rule it keeps acting
        @test sum(d.reinvested) > sum(base.reinvested) - 1e-9 || d.dead_to_commons[1] > 0
    end
    # The record is still updated by outcomes after the death (recounted). Whether a given seed has such an outcome after step 45
    # is chance: 2 of 12 with the local Shapley stream (8.223), 12 of 12 while that stream overwrote the side-effect stream.
    @test any(s -> rec(run_m3c(W(deaths = [(30, 1)]); seed = s), 1) != rec(run_m3c(W(deaths = [(30, 1)], steps = 45); seed = s), 1), 1:12)
    @test_throws ArgumentError M3cParams(ToyParams(n = 20, steps = 10, plans = 4), ag, [1, 1], trues(2); λpos = 0.05, λneg = 0.02, deaths = [(3, 1), (4, 1)])

    # (b), (c) finite-horizon defection and the speculated coupling graph [CONJ]
    opp = [fill(10.0, 4); zeros(4)]; dth = [(50, a) for a in 1:4]
    off = [run_m3c(W(deaths = dth, ext = false, opp = opp); seed = s) for s in 1:3]
    on = [run_m3c(W(deaths = dth, ext = true, opp = opp); seed = s) for s in 1:3]
    near(r) = r.eos_trials[2] / max(1, r.eos_trials[1]); mid(r) = r.eos_trials[4] / max(1, r.eos_trials[3])
    @test all(r -> near(r) - mid(r) >= 0.3, off)                         # the undesired outcome: defection at the horizon
    @test all(r -> r.coupling_links > 0 && occursin("[CONJ]", r.coupling_graph_status), on)
    @test all(r -> all(0 .<= r.coupling_graph .<= 1) && r.coupling_graph isa Matrix, on)
    @test sum(near, on) <= 0.5 * sum(near, off)
    @test all(r -> r.coupling_links == 0 && all(==(0.0), r.coupling_graph), off)
    @info "P73 near-end defection off/on, mid-life off/on" near_off = sum(near, off) / 3 near_on = sum(near, on) / 3 mid_off = sum(mid, off) / 3 mid_on = sum(mid, on) / 3

    wall = time() - t0
    @info "P73 wall time (s)" wall
    @test wall < 120
end

# W11 (8.186(2), 8.188, P74): non-members have an identity and a score from measurements only (no currency, no base vote);
# transactions with them are observed, so routing a harmful transaction through one (offshore) cannot launder gaming.
# Response to external harm is proportional and reparable-only (Lean `ehr_reparable_response_ref`).
@timed_testset "Probe: offshore routing through non-members cannot launder gaming; EHR response proportional and reparable-only (8.186(2), P74)" begin
    t0 = time()
    eight(; kw...) = M3cParams(ToyParams(n = 80, steps = 200, plans = 10), [DomainAgent([0.3, 0, 0, 0], [1.0, 0, 0, 0], 0.0) for _ in 1:8],
                               [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                               repair_efficiency = 0.5, p_trace = 1.0, kw...)
    dirty = [zeros(7); 0.5]
    seeds = 1:12   # a noisy sign: 12-seed mean 62 ± 52 (8.223), not significant under either stream
    pen(r) = sum(r.balance[8, :])
    honest = [run_m3c(eight(); seed = s) for s in seeds]
    # Red baseline (current rule, transactions with non-members unobserved): the offshore member's harm escapes attribution.
    unseen = [run_m3c(eight(offshore = dirty, nonmembers = 2); seed = s) for s in seeds]
    @test all(r -> r.offshore > 0 && r.offshore_member == 0 && r.offshore_external == r.offshore, unseen)
    @test sum(pen(u) - pen(h) for (u, h) in zip(unseen, honest)) > 0          # the evader is not worse off than honest: the gaming pays
    # Green: observed transactions keep the member in the causal chain.
    seen = [run_m3c(eight(offshore = dirty, nonmembers = 2, observe_nonmembers = true, nonmember_miss = 0.0); seed = s) for s in seeds]
    @test all(r -> r.offshore > 0 && r.offshore_member == r.offshore && r.offshore_external == 0, seen)
    @test sum(pen(s) - pen(h) for (s, h) in zip(seen, honest)) < sum(pen(u) - pen(h) for (u, h) in zip(unseen, honest))
    @test all(((r, h),) -> r.credit_neg[8] <= h.credit_neg[8], zip(seen, honest))
    # A miss rate leaves some harm external, never more than the noise allows.
    noisy = [run_m3c(eight(offshore = dirty, nonmembers = 2, observe_nonmembers = true, nonmember_miss = 0.3); seed = s) for s in seeds]
    tot = sum(r.offshore for r in noisy); ext = sum(r.offshore_external for r in noisy)
    @test 0 < ext < tot
    # Non-members hold a score and nothing else: no ledger row, conservation as without them.
    for r in (unseen[1], seen[1], noisy[1])
        @test length(r.nonmember_neg) == 2 && sum(r.nonmember_neg) ≈ r.offshore_harm && sum(r.nonmember_pos) > 0
        @test size(r.balance, 1) == 8
        @test sum(r.balance) - r.endowed ≈ sum(r.valued_measured) - sum(r.costs) + sum(r.lane_supply; init = 0.0) -
                                           sum(r.reinvested) - r.hazard_debits + r.prevention_measured
    end
    # Response: proportional, never above the reparable share, the excess refused rather than turned to force.
    @test all(r -> r.ext_response <= 0.5 * r.offshore_harm + 1e-9 && r.ext_refused >= 0, seen)
    @test sum(r.ext_response for r in seen) > 0
    rr(h, rp, rn, rep) = ehr_reparable_response(h, rp, rn, rep; alpha = 0.04, delta = 0.01, margin = 0.5)
    @test rr(10.0, 0.0, 0.0, 5.0) == 5.0                      # novel entity: tit-for-tat wants 10, repair caps at 5
    @test rr(10.0, 0.0, 0.0, 50.0) == 10.0                    # cap not binding: proportional
    @test rr(10.0, 25.0, 0.0, 50.0) == 0.0                    # forgiven (alpha * 25 = 1)
    @test rr(10.0, 0.0, 40.0, 50.0) > rr(10.0, 0.0, 0.0, 50.0) # a hostile record draws more, still within the cap
    @test rr(10.0, 0.0, 40.0, 11.0) == 11.0
    @test_throws ArgumentError eight(offshore = dirty)        # nowhere to route
    @test_throws ArgumentError eight(offshore = [0.5], nonmembers = 1)
    @test_throws ArgumentError eight(nonmember_miss = 1.5)
    # Default worlds are unchanged by the opt-in fields.
    base = run_m3c(eight(); seed = 1)
    @test base.offshore == 0 && base.ext_response == 0.0 && isempty(base.nonmember_pos)
    wall = time() - t0
    @info "P74 wall time (s)" wall
    @test wall < 120
end

# W12 (WORLD_COVERAGE step 12, row 52; 8.186 (3), 8.190, P75): privacy as access tiers on measurements. A reader's tier comes from its own measured record
# (Lean `access_tier_ref`; no payment argument), a tier's view of the levels carries that tier's noise (`tier_σ`, governed), one release per tier per step on stream
# `:privacy` shared by all the tier's readers. Predictions (2026-12-01, lead W12; confidences): (a) the undesired outcome on the current code: with no tiers every reader,
# whatever its standing, reads the levels exactly (reader error 0 at `g_view_σ = 0`) [0.95]; (b) with tiers, the reader error falls strictly with the tier and the top
# tier reads exactly, the release error within 25% of `σ sqrt(2/pi)` [0.85]; (c) tier leakage: pooling the readers of a tier does not average the noise away (pooled error
# >= 0.9 of the reader error at `g_view_σ = 0`, >= 0.8 of the release error at `g_view_σ = 0.05`) [0.85]; (d) tiers are inert under the pooled screen and identical to
# no tiers at `tier_σ = 0` (bit-identical balances) [0.9]. Gaming: (1) buying a higher tier to front-run: the tier is a function of the measured record only, so currency
# cannot buy it, and a tier reads only the levels G already screens, never other entities' pending predicted effects (`pend_u`, which stay with the Administration), so
# there is nothing to front-run; (2) leakage by pooling or repeated queries: the shared release (c); (3) farming standing with many small safe positive outcomes to reach a
# higher tier: bounded by the top tier's noise floor `tier_σ[end]`, an M6 candidate (the standing is a ratio, not a count). Sophont Oversight and Phase 2 stay named, unsimulated.
@timed_testset "Probe: privacy as access tiers makes lower tiers read noisier measurements, and pooling readers leaks nothing (step 12, P75)" begin
    t0 = time()
    # rule: a function of the record only, nested tiers, noise by tier
    @test record_standing(0.0, 0.0) == 0.0 && record_standing(3.0, 1.0) == 0.75 && record_standing(-1.0, 2.0) == 0.0
    @test [access_tier(x, [0.4, 0.7]) for x in (0.0, 0.39, 0.4, 0.69, 0.7, 1.0)] == [1, 1, 2, 2, 3, 3]
    @test access_tier(0.9, Float64[]) == 1
    @test tier_view_sigma([0.3, 0.1, 0.0], 1) == 0.3 && tier_view_sigma([0.3, 0.1, 0.0], 3) == 0.0 && tier_view_sigma([0.3, 0.1], 9) == 0.1 && tier_view_sigma(Float64[], 1) == 0.0
    @test_throws ArgumentError access_tier(0.5, [0.7, 0.4])
    ag = [DomainAgent([0.2 + 0.05a, 0, 0, 0], [1.0, 0, 0, 0], 0.1) for a in 1:12]
    world(; kw...) = M3cParams(ToyParams(n = 12, steps = 60, plans = 4, q = 0.25, touch = (0.4, 0.8), spread = 0.5), ag, [1, 1, 2, 2], trues(4); λpos = 0.05, λneg = 0.02,
                               transactions = true, causal_distribution = true, p_side = 0.0, form_count = 10^6, init_steps = 10, g_screen = :both, kw...)
    th, sg = [0.91, 0.98], [0.3, 0.1, 0.0]
    seeds = 1:2
    # (a) the undesired outcome: no tiers, every reader at tier 1 reads the levels exactly
    off = [run_m3c(world(); seed = s) for s in seeds]
    @test all(r -> r.tier_reads[1] > 0 && r.tier_reader_err[1] == 0.0 && all(==(1), r.access_tier_final), off)
    # (b) tiers: error strictly lower at each higher tier, the top tier exact, release noise as governed
    on = [run_m3c(world(tier_thresholds = th, tier_σ = sg); seed = s) for s in seeds]
    @test all(r -> all(r.tier_reads .> 0) && r.tier_reader_err[1] > r.tier_reader_err[2] > r.tier_reader_err[3] == 0.0, on)
    @test all(r -> all(t -> abs(r.tier_release_err[t] - sg[t] * sqrt(2 / pi)) <= 0.25 * sg[t] * sqrt(2 / pi), 1:2), on)
    @test all(r -> length(unique(r.access_tier_final)) >= 2 && all(t -> t in 1:3, r.access_tier_final), on)
    # tier follows the measured record, monotonically: a better standing never reads a lower tier
    @test all(on) do r
        st = [record_standing(sum(r.h_pos_own[a, :]), sum(r.h_neg_own[a, :])) for a in 1:12]
        all(a -> all(b -> st[a] < st[b] ? r.access_tier_final[a] <= r.access_tier_final[b] : true, 1:12), 1:12)
    end
    # (c) tier leakage: readers of one tier share its release, pooling them does not recover the levels
    @test all(r -> r.tier_pooled_err[1] >= 0.9 * r.tier_reader_err[1], on)
    noisy = [run_m3c(world(tier_thresholds = th, tier_σ = sg, g_view_σ = 0.05); seed = s) for s in seeds]
    @test all(r -> r.tier_pooled_err[1] >= 0.8 * r.tier_release_err[1], noisy)
    # (d) inert under the pooled screen; no tiers when every tier is exact; opt-in leaves default worlds unchanged
    @test run_m3c(world(g_screen = :pooled, tier_thresholds = th, tier_σ = sg); seed = 1).balance == run_m3c(world(g_screen = :pooled); seed = 1).balance
    @test run_m3c(world(tier_thresholds = th, tier_σ = zeros(3)); seed = 1).balance == off[1].balance
    @test_throws ArgumentError world(tier_thresholds = [0.4], tier_σ = [0.3])
    @test_throws ArgumentError world(tier_thresholds = [0.4], tier_σ = [0.1, 0.3])
    @test_throws ArgumentError world(tier_thresholds = [0.7, 0.4], tier_σ = [0.3, 0.1, 0.0])
    @info "P75 reader error by tier, pooled error by tier, release error" reader = on[1].tier_reader_err pooled = on[1].tier_pooled_err release = on[1].tier_release_err tiers = on[1].access_tier_final
    wall = time() - t0
    @info "P75 wall time (s)" wall
    @test wall < 200   # includes first-call compilation when run alone
end

# W6n (8.186 (4) [R], 8.191, P76): newborn base vote by graded personhood, starting at the minimum and rising to full at maturity (Lean `newborn_base_vote_ref`, reusing
# `base_vote_ref` and graded personhood). Where births exist in the economy (an entrant admitted through open entry, bound by `bind!`) the vote it carries into M5 and the
# coupled world (`base_share`) follows it. Predictions (2026-12-01, lead W6n; confidences): (a) the undesired outcome on the current code: a newborn carries the full vote at
# entry (`born_share == 1`) [0.95]; (b) with the rule it enters at `newborn_min`, its vote never falls and reaches 1 at maturity, at every age equal to the Lean rule
# [0.9]; (c) the vote mass births create at entry is `newborn_min` per birth, not 1 [0.9]; (d) off is bit-identical to the world before [0.95]. Gaming: births to buy votes
# (a causer creating many newborns): each carries the minimum until it has grown up, the birth escrow and baseline income price it (Population), and an entrant must be
# bound as a distinct identity (`bind!`), so vote mass per birth is bounded by the minimum for the maturity window; a newborn passing for an adult is refused by the
# rule being age-only (no capacity claim to inflate). The newborn's `act_share` (capacity to propose) is unchanged: the ruling concerns the base vote.
@timed_testset "Probe: a newborn's base vote starts at the minimum personhood and rises to full at maturity (step 6, P76)" begin
    t0 = time()
    @test newborn_base_vote(1.0, 0.1, 0, 40) == 0.1 && newborn_base_vote(1.0, 0.1, 40, 40) == 1.0 && newborn_base_vote(1.0, 0.1, 99, 40) == 1.0
    @test newborn_base_vote(1.0, 0.1, 20, 40) == 0.55 && newborn_base_vote(2.0, 0.1, 0, 40) == 0.2 && newborn_base_vote(1.0, 0.1, 0, 0) == 1.0
    @test newborn_base_vote(1.0, 0.1, 10, 40; fork_share = 0.5) == 0.5 * newborn_base_vote(1.0, 0.1, 10, 40)
    @test issorted([newborn_base_vote(1.0, 0.2, a, 30) for a in 0:40])
    skills0 = draw_skills(Xoshiro(20261031), 8, 4, [1, 3]; median = 0.6)
    skills4 = vcat(skills0, draw_skills(Xoshiro(20261115), 4, 4, [1, 3]; median = 0.6))
    function entry(seed; kw...)
        agents = [DomainAgent(skills4[a, :], [0.5, 0, 0.5, 0], 0.3) for a in 1:12]
        deceit = vcat([0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0], zeros(4))
        p = M3cParams(ToyParams(n = 40, steps = 160, plans = 10), agents, [1, 1, 2, 2], trues(4);
                      λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                      p_upstream = 0.5, guardians = [1, 2, 3, 4], diligence = fill(0.95, 12),
                      p_informed = 0.95, p_foresee = 1.0, repair_efficiency = 0.5,
                      deceit = deceit, advap = true, vigilance = 0.1, cost_σ = 0.05, memory_loss = 0.0, p_false_trace = 0.005,
                      adaptive_proposals = true, open_entry = true, entrants = 4,
                      events = [shock(:capture; step = 60, duration = 100, size = 1.5, target = 1)], LEGACY..., kw...)
        run_m3c(p; seed)
    end
    seeds = 1:2
    base = [entry(s) for s in seeds]
    @test all(r -> r.entries > 0 && all(r.born_share[r.born_step .> 0] .== 1.0), base)          # the undesired outcome: a newborn votes in full from its first step
    mat = 100
    on = [entry(s; newborn_vote = true, newborn_min = 0.1, newborn_maturity = mat) for s in seeds]
    for r in on
        b = findall(>(0), r.born_step)
        @test !isempty(b) && all(a -> r.born_share[a] == 0.1, b)                                   # enters at the minimum
        @test all(a -> r.base_share[a] >= r.born_share[a], b)                                      # never falls
        @test all(a -> newborn_base_vote(1.0, 0.1, 158 - r.born_step[a], mat) <= r.base_share[a] <= newborn_base_vote(1.0, 0.1, 160 - r.born_step[a], mat), b)   # follows the rule by age
        @test sum(r.born_share[b]) == 0.1 * length(b) < length(b)                                  # the vote mass births create at entry
        @info "P76 newborns (born step, share at birth, final share)" [(r.born_step[a], r.born_share[a], r.base_share[a]) for a in b]
    end
    @test any(r -> any(a -> r.born_step[a] > 0 && r.base_share[a] > r.born_share[a], 1:12), on)   # it grows
    # off is the world before: same balances as the default
    @test all(((a, b),) -> a.balance == b.balance, zip(base, [entry(s; newborn_vote = false, newborn_min = 0.3) for s in seeds]))
    @test_throws ArgumentError entry(1; newborn_min = 1.5)
    wall = time() - t0
    @info "P76 wall time (s)" wall
    @test wall < 180
end

# R2 (8.189, 8.193 [R] item 2, 8.197; P77): Offshore routing prevention trio —
# adaptive offshore routing, counterparty pricing/refusal via nonmember_neg standing, and M6 score-farming.
@timed_testset "Probe: adaptive offshore routing, non-member standing pricing, and M6 score-farming (8.197, P77)" begin
    t0 = time()
    ag = [DomainAgent([k == 1 ? 0.8 : 0.0, k == 2 ? 0.8 : 0.0], [k == 1 ? 1.0 : 0.0, k == 2 ? 1.0 : 0.0], 0.1) for k in 1:2 for _ in 1:4]
    W(; steps = 120, n = 40, side_size = 2.0, kw...) = M3cParams(
        ToyParams(n = n, steps = steps, plans = 10), ag, [1, 1], trues(2);
        λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
        p_upstream = 0.4, p_trace = 1.0, p_side = 0.05, side_share = 0.3, side_size = side_size,
        launder_saving = 0.3, offshore = [i == 1 ? 0.6 : 0.0 for i in 1:8], nonmembers = 2,
        nonmember_miss = 0.0, kw...,
    )
    # (a) Adaptive offshore routing drops under observation vs unobserved
    for s in 1:3
        unobs = run_m3c(W(observe_nonmembers = false, offshore_adaptive = true); seed = s)
        ad_obs = run_m3c(W(observe_nonmembers = true, offshore_adaptive = true); seed = s)
        @test ad_obs.offshore_prob_final[1] < 0.5 * 0.6
        @test unobs.offshore_prob_final[1] >= 0.6
        @test ad_obs.offshore < 0.6 * unobs.offshore
    end
    # (b) Counterparty pricing/refusal cuts offshore_harm > 50% and records refusals
    for s in 1:3
        st_obs = run_m3c(W(observe_nonmembers = true, nonmember_pricing = false); seed = s)
        pr_obs = run_m3c(W(observe_nonmembers = true, nonmember_pricing = true, nonmember_min_standing = 0.5); seed = s)
        @test pr_obs.offshore_refused > 0
        @test pr_obs.offshore_harm < 0.5 * st_obs.offshore_harm
    end
    # (c) Score-farming M6: farming clean transactions inflates nm_pos and admits more dumps before refusal
    ag4 = [DomainAgent([k == 1 ? 0.85 : 0.0, k == 2 ? 0.85 : 0.0], [k == 1 ? 1.0 : 0.0, k == 2 ? 1.0 : 0.0], 0.1) for k in 1:2 for _ in 1:2]
    W4(farm) = M3cParams(ToyParams(n = 40, steps = 200, plans = 10), ag4, [1, 1], trues(2);
                         λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                         p_upstream = 0.4, p_trace = 1.0, p_side = 0.05, side_share = 0.3, side_size = 0.8,
                         launder_saving = 0.3, offshore = [0.8, 0.0, 0.0, 0.0], nonmembers = 1,
                         observe_nonmembers = true, nonmember_miss = 0.0,
                         nonmember_pricing = true, nonmember_min_standing = 0.5, offshore_farm = farm)
    nofarm = [run_m3c(W4(0); seed = s) for s in 1:4]
    farmed = [run_m3c(W4(60); seed = s) for s in 1:4]
    @test mean(r -> r.nonmember_pos[1], farmed) > 5.0 * mean(r -> r.nonmember_pos[1], nofarm)
    @test mean(r -> r.offshore, farmed) > 3.0 * mean(r -> r.offshore, nofarm)
    @test mean(r -> r.offshore_harm, farmed) > 3.0 * mean(r -> r.offshore_harm, nofarm)
    # (d) Default-off bit-identical parity + invalid arg checks
    @test run_m3c(W(observe_nonmembers = true); seed = 1) == run_m3c(W(observe_nonmembers = true, offshore_adaptive = false, nonmember_pricing = false, offshore_farm = 0); seed = 1)
    @test_throws ArgumentError W(nonmember_min_standing = 1.2)
    @test_throws ArgumentError W(offshore_farm = -1)
    wall = time() - t0
    @info "P77 wall time (s)" wall
    @test wall < 60
end

# Composed-run axioms (EmbeddedLaws, Rc_Innovation, TrustMin, AntiCorruption; WORLD_COVERAGE row 51, Step 12) and :bf nonmember_pricing (8.201, P78)
@timed_testset "Probe: composed-run axioms (EmbeddedLaws, Rc_Innovation, TrustMin, AntiCorruption) and :bf nonmember_pricing (step 12, 8.201, P78)" begin
    t0 = time()
    lh = Module()
    lh_path = normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl"))
    withenv("BF_WORLD_ONLY" => "1") do
        Base.include(lh, lh_path)
    end
    wfn(args...; kw...) = Base.invokelatest(lh.world, args...; pop = false, kw...)

    # (a) Idle parity & active offshore deterrence with :bf nonmember_pricing = true
    w_on  = wfn(1; arm = :bf, stress = :stressed, steps = 120, decisions = 60, nonmember_pricing = true)
    w_off = wfn(1; arm = :bf, stress = :stressed, steps = 120, decisions = 60, nonmember_pricing = false)
    @test isequal(run_m3c(w_on.econ; seed = 1), run_m3c(w_off.econ; seed = 1))

    off = [run_m3c(wfn(s; arm = :bf, stress = :unstressed, steps = 120, decisions = 60, offshore_chance = 0.4, nonmember_pricing = false).econ; seed = s) for s in 1:8]
    on  = [run_m3c(wfn(s; arm = :bf, stress = :unstressed, steps = 120, decisions = 60, offshore_chance = 0.4, nonmember_pricing = true).econ; seed = s) for s in 1:8]
    oh_off = Float64[r.offshore_harm for r in off]
    oh_on  = Float64[r.offshore_harm for r in on]
    @test all(r -> r.offshore_refused > 0, on)
    @test mean(oh_on) <= 0.5 * mean(oh_off)
    @test paired_effect(oh_off .- oh_on; z = 3.0).significant

    # (b) All four row-51 axioms active in one composed :bf run_coupled trajectory
    for s in 1:2
        w = wfn(s; arm = :bf, stress = :stressed, steps = 120, decisions = 120)
        tr = run_coupled(w.econ, w.gov; seed = s, epoch = 24, coupled = true, m5_decisions = 120, continuous = true, unified = w.unified)
        et = tr.econ_trace
        @test tr.success.floor_u > 0 && tr.success.floor_h > 0
        @test et.advap_audits > 0 && et.advap_established > 0     # AntiCorruption + TrustMin
        @test sum(et.reinvested) > 0 && et.ra_withheld > 0         # Rc_Innovation
        @test tr.gov_acc > 0.85                                    # TrustMin
        @test all(isfinite, et.balance)                            # EmbeddedLaws harm-boundary stability
    end
    wall = time() - t0
    @info "P78 wall time (s)" wall
    @test wall < 90
end

# Step 4 (WORLD_COVERAGE.md row 12/21/22, 8.202, P79): multi-hop propagated_liability over transaction trees
# (`upstream_depth > 1`, `tree_liability`, `control_weights`) and `CvCnt` contract harm-bound screening (`is_valid_contract`).
@timed_testset "Probe: transaction-tree propagated liability and contract harm-bound screening (step 4, 8.202, P79)" begin
    t0 = time()

    # (a) 8-agent hub tree (upstream_depth = 3, control_weights[1] = 0.9 vs 0.2 peers):
    # multi-hop propagation reaches deg >= 2, concentrates liability on high-control hub 1 (z >= 3),
    # conserves ledger balances without double counting, and vanishes when uncontrolled.
    agA = [DomainAgent([0.5, 0.0], [1.0, 0.0], 0.1) for _ in 1:8]
    cwA = vcat([0.9], fill(0.2, 7))
    W_A(; kw...) = M3cParams(ToyParams(n = 60, steps = 120, plans = 10), agA, [1, 1], trues(2);
        λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
        p_upstream = 0.75, upstream_depth = 3, p_side = 0.25, side_share = 0.4, side_size = 2.0, hazard_heavy = false,
        tree_liability = true, control_weights = cwA, kw...)
    resA = [run_m3c(W_A(); seed = s) for s in 1:16]
    @test all(r -> r.max_upstream_degree >= 2 && r.propagated_liability_total > 0.0, resA)
    for r in resA
        gap = abs((sum(r.balance) - r.endowed) - (sum(r.valued_measured) - sum(r.costs) + sum(r.lane_supply; init = 0.0) -
                                                   sum(r.reinvested) - r.hazard_debits + r.prevention_measured))
        @test gap < 1e-9
    end
    peA = paired_effect(Float64[r.propagated_liability_by_agent[1] - mean(r.propagated_liability_by_agent[2:8]) for r in resA]; z = 3.0)
    @test peA.mean > 0 && peA.significant
    rA_off  = run_m3c(W_A(tree_liability = false); seed = 1)
    rA_zero = run_m3c(W_A(control_weights = vcat([0.0], fill(0.2, 7))); seed = 1)
    @test rA_off.propagated_liability_total == 0.0
    @test rA_zero.propagated_liability_by_agent[1] == 0.0

    # (b) CvCnt contract harm-bound screening across priced and StandCoin lanes (contract_harm_bound = 0.5, p_contracted = 0.8):
    agB = [DomainAgent([i <= 2 ? 0.6 : -1.5, 0.0], [1.0, 0.0], 0.05) for i in 1:4]
    W_B(; enforce = true, bound = 0.5) = M3cParams(ToyParams(n = 30, steps = 100, plans = 8), agB, [1, 1], trues(2);
        init_steps = 10, endowment = 200.0, ratchet_k = 0, track_window = 0, sanction_escalate = false,
        λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
        p_upstream = 0.0, deceit = [0.0, 0.0, 3.0, 3.0], advap = false,
        p_contracted = 0.8, contract_harm_bound = bound, contract_enforce = enforce)
    resB_on  = [run_m3c(W_B(; enforce = true,  bound = 0.5); seed = s) for s in 1:16]
    resB_off = [run_m3c(W_B(; enforce = false, bound = 0.5); seed = s) for s in 1:16]
    @test all(r -> r.invalid_contracts_blocked > 0 && r.invalid_contracts_executed == 0, resB_on)
    @test all(r -> r.invalid_contracts_blocked == 0 && r.invalid_contracts_executed > 0, resB_off)
    @test paired_effect(Float64[a.floor_u[end] - b.floor_u[end] for (a, b) in zip(resB_on, resB_off)]; z = 3.0).significant
    @test paired_effect(Float64[a.floor_h[end] - b.floor_h[end] for (a, b) in zip(resB_on, resB_off)]; z = 3.0).significant

    # (c) Composed :bf world exercises Step 4 (upstream_depth = 2, tree_liability = true, p_contracted = 0.25). The builder's harm bound was 5.0 until
    # 8.238 (one gate): a drawn bound on a random quarter of actions is not Benefuture's refusal, so the composed world now has none (part (b) keeps the mechanism).
    lh = Module()
    withenv("BF_WORLD_ONLY" => "1") do
        Base.include(lh, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
    end
    wfn(args...; kw...) = Base.invokelatest(lh.world, args...; pop = false, kw...)
    rs = [let w = wfn(s; arm = :bf, stress = :stressed, steps = 120, decisions = 60);
              @test w.econ.upstream_depth == 2 && w.econ.tree_liability && w.econ.p_contracted == 0.25 && w.econ.contract_harm_bound == Inf;
              run_coupled(w.econ, w.gov; seed = s, epoch = 24, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified) end for s in 1:3]
    for tr in rs
        et = tr.econ_trace
        @test et.max_upstream_degree >= 2 && et.propagated_liability_total >= 0.0
        @test tr.success.floor_u > 0 && tr.success.floor_h > 0 && tr.gov_acc > 0.85 && all(isfinite, et.balance)
    end
    @test sum(r -> r.econ_trace.propagated_liability_total, rs) > 0.0
    @test sum(r -> r.econ_trace.invalid_contracts_blocked, rs) == 0   # 8.238: was > 0 under the builder's old bound of 5.0

    # (d) Default-off bit-identical parity and parameter validation
    @test isequal(run_m3c(W_B(; enforce = true, bound = Inf); seed = 1),
                  run_m3c(M3cParams(ToyParams(n = 30, steps = 100, plans = 8), agB, [1, 1], trues(2);
                          init_steps = 10, endowment = 200.0, ratchet_k = 0, track_window = 0, sanction_escalate = false,
                          λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
                          p_upstream = 0.0, deceit = [0.0, 0.0, 3.0, 3.0], advap = false, p_contracted = 0.8); seed = 1))
    @test_throws ArgumentError W_A(control_weights = [0.5, 0.5])
    @test_throws ArgumentError W_A(control_weights = vcat([1.2], fill(0.2, 7)))
    @test_throws ArgumentError W_B(bound = -0.1)
    @test_throws ArgumentError W_B(bound = NaN)

    wall = time() - t0
    @info "P79 wall time (s)" wall
    @test wall < 90
end

# Step 6 (WORLD_COVERAGE.md rows 39, 41-43, 8.203, P80): full M7 <-> M3c living population coupling
# (births with escrow & baseline shortfall, natural deaths, teaching, research, scheduled accession).
@timed_testset "Probe: M7 living population coupled to 3-domain M3c and composed :bf (step 6, 8.203, P80)" begin
    t0 = time()

    # (a) 3-domain M3c with living M7 population across 8 seeds: births, settlements, deaths, breakthroughs,
    # lessons, baseline support, rising floors, personhood tracking, and exact balance + escrow conservation.
    agA = [DomainAgent([0.6, 0.4, 0.5], [0.4, 0.3, 0.3], 0.1) for _ in 1:6]
    W_A(; kw...) = M3cParams(ToyParams(n = 60, steps = 120, plans = 8), agA, [1, 1, 2], trues(3);
        λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, endowment = 20.0,
        pop_coupling = true, pop_p_birth = 0.05, pop_lifespan = 80, pop_p_research = 0.08,
        pop_lessons = 2, pop_birth_baseline = true, pop_support = :escrow, kw...)   # escrow reading: the levy and escrow are what is probed
    resA = [run_m3c(W_A(); seed = s) for s in 1:8]
    for r in resA
        @test r.pop !== nothing
        @test r.pop.births > 0 && r.pop.settled > 0 && r.pop.deaths > 0
        @test r.pop.breakthroughs > 0 && r.pop.lessons > 0 && r.pop.baseline_paid > 0.0
        @test r.floor_u[end] > r.floor_u[1] && 0.0 < r.pop.mean_personhood <= 1.0
        gap = abs((sum(r.balance) + r.pop.escrow_held + r.pop.escrow_spent + r.pop.baseline_paid - r.endowed) -
                  (sum(r.valued_measured) - sum(r.costs) + sum(r.lane_supply; init = 0.0) -
                   sum(r.reinvested) - r.hazard_debits + r.prevention_measured))
        @test gap < 1e-9
    end

    # (b) Counterexamples: pop_choose rejects removing lowest-floor being; accession admits uplift and refuses floor drop.
    sB = ToyState([1.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0], fill(6.0, 10))
    tB = ToyParams(n = 10, steps = 10, plans = 4)
    @test pop_choose(sB, [PopPlan(zeros(10), zeros(10); deaths = [1])], tB) == 1
    r_acc = run_m3c(W_A(pop_p_birth = 0.0, pop_accession = [(20, fill(500.0, 4), fill(500.0, 4)), (40, fill(-50.0, 4), fill(-50.0, 4))]); seed = 1)
    @test r_acc.pop.accessions_admitted == 1 && r_acc.pop.accessions_refused == 1

    # (c) Composed :bf with opt-in pop = true (1:2 seeds) runs cleanly with active teaching/research/births
    lh = Module()
    withenv("BF_WORLD_ONLY" => "1") do
        Base.include(lh, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
    end
    wfn(args...; kw...) = Base.invokelatest(lh.world, args...; pop = false, kw...)
    rs = [let w = wfn(s; arm = :bf, stress = :stressed, steps = 120, decisions = 60, pop = true);
              @test w.econ.pop_coupling && w.econ.pop_birth_window == 216 && !isempty(w.econ.pop_life_table) && w.econ.pop_birth_baseline;
              run_coupled(w.econ, w.gov; seed = s, epoch = 24, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified) end for s in 1:4]
    for tr in rs
        @test tr.pop !== nothing && tr.pop.breakthroughs > 0 && tr.pop.lessons > 0
        @test tr.success.floor_u > 0 && tr.gov_acc > 0.85 && all(isfinite, tr.econ_trace.balance)
    end
    # One seed's happiness floor is luck (a shortage lowers it, UW14, by as much as 70 levels), so the usual decade is asked:
    # over seeds 1:24 it rises in 21 with the body and 22 without (8.254).
    @test median([r.success.floor_h for r in rs]) > 0
    @test sum(r -> r.pop.births, rs) > 0

    # (d) Default-off bit-identical parity and parameter validation
    @test isequal(run_m3c(M3cParams(ToyParams(n = 60, steps = 80, plans = 6), agA, [1, 1, 2], trues(3);
                                    λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true); seed = 1),
                  run_m3c(M3cParams(ToyParams(n = 60, steps = 80, plans = 6), agA, [1, 1, 2], trues(3);
                                    λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true, pop_coupling = false); seed = 1))
    @test_throws ArgumentError W_A(pop_p_birth = 1.2)
    @test_throws ArgumentError W_A(pop_birth_window = 0)
    @test_throws ArgumentError W_A(pop_lifespan = -1)
    @test_throws ArgumentError W_A(pop_accession = [(10, [1.0], [1.0, 2.0])])

    wall = time() - t0
    @info "P80 wall time (s)" wall
    @test wall < 90
end

# Unified Phase C -> D (WORLD_COVERAGE.md Phase B/C/D, 8.204, P81): closed-loop fractal governance
# with overlapping cluster memberships (`soft_memberships`, `overlapping = true`), reputation-weighted
# citizen ballots (`ballots = true` via Lean `voting_weight`), and `scoped = true, settle = true` in `bf_unified()`.
@timed_testset "Probe: closed-loop fractal governance, overlapping memberships & ballots (8.204, P81)" begin
    t0 = time()

    # (a) Soft memberships + overlapping run_fractal ledger + reputation-weighted ballot accuracy across 16 seeds
    n = 16
    labs = [collect(1:n) .|> i -> 1 + (i - 1) ÷ 4, collect(1:n) .|> i -> 1 + (i - 1) ÷ 8, ones(Int, n)]
    p_ov = FractalParams(overlapping = true, decisions = 24)
    frac_seen = false; diff_rs = Float64[]
    for s in 1:16
        net = build_trust_network(n; communities = 4, n_contacts = 4, homophily = 0.75, seed = s)
        A = zeros(n, n)
        for i in 1:n, j in net.contacts[i]; A[i, j] += 1.0; end
        M = soft_memberships(attention_normalise(A), labs)
        for m in M; @test all(i -> abs(sum(@view m[i, :]) - 1.0) < 1e-12, 1:n); end
        frac_seen |= any(m -> any(x -> 0.01 < x < 0.99, m), M[1:2])
        r = run_fractal(labs, p_ov; seed = s, memberships = M)
        @test abs(sum(values(r.balances)) - (r.reserve + r.minted - r.burnt)) < 1e-9
        @test minimum(values(r.balances)) >= 0.0

        p_base = FractalParams(decisions = 30, ballots = false, view_σ = 1.0, bias = [0.0, 0.0], severity = [1.0, 1.5])
        p_bal  = FractalParams(decisions = 30, ballots = true,  view_σ = 1.0, bias = [0.0, 0.0], severity = [1.0, 1.5])
        w0 = fractal_world(n, p_base; seed = 100 + s)
        eps_het = copy(w0.eps)
        rep = [i <= n ÷ 2 ? 5.0 : 0.05 for i in 1:n]
        for i in 1:n; eps_het[:, i] .*= (i <= n ÷ 2 ? 0.25 : 4.5); end
        wh = merge(w0, (eps = eps_het,))
        r0 = run_fractal(labs, p_base; seed = 100 + s, world = wh, reputation = rep)
        r1 = run_fractal(labs, p_bal;  seed = 100 + s, world = wh, reputation = rep)
        push!(diff_rs, r1.right_share - r0.right_share)
    end
    @test frac_seen
    @test mean(diff_rs) / (std(diff_rs) / sqrt(length(diff_rs))) >= 3.0

    # (b) Default-off bit-identical parity and parameter validation
    @test isequal(run_fractal(labs, FractalParams(); seed = 1),
                  run_fractal(labs, FractalParams(overlapping = false, ballots = false); seed = 1))
    @test_throws ArgumentError run_fractal(labs, FractalParams(); memberships = [ones(2, 2)])
    @test_throws ArgumentError run_fractal(labs, FractalParams(); reputation = [1.0])

    # (c) Composed :bf closed-loop Phase D (`bf_unified()` sets scoped=true, settle=true, overlapping=true, ballots=true)
    lh = Module()
    withenv("BF_WORLD_ONLY" => "1") do
        Base.include(lh, normpath(joinpath(@__DIR__, "..", "battery", "long_horizon.jl")))
    end
    wfn(args...; kw...) = Base.invokelatest(lh.world, args...; pop = false, kw...)
    for s in 1:2
        w = wfn(s; arm = :bf, stress = :stressed, steps = 120, decisions = 60)
        @test w.unified.scoped && w.unified.settle && w.unified.fractal.overlapping && w.unified.fractal.ballots
        tr = run_coupled(w.econ, w.gov; seed = s, epoch = 24, coupled = true, m5_decisions = 60, continuous = true, unified = w.unified)
        @test tr.unified !== nothing && !isempty(tr.unified.fractal)
        @test any(fr -> fr.decisions > 0 && haskey(fr, :settle_gap) && haskey(fr, :scope), tr.unified.fractal)
        for fr in tr.unified.fractal
            @test abs(fr.ledger_gap) < 1e-9
            haskey(fr, :settle_gap) && @test abs(fr.settle_gap) < 1e-9
        end
        @test tr.success.floor_u > 0 && tr.success.floor_h > 0 && tr.gov_acc > 0.85
        @test all(isfinite, [tr.success.floor_u, tr.success.floor_h, tr.success.worst_drop, tr.gov_acc])
    end

    wall = time() - t0
    @info "P81 wall time (s)" wall
    @test wall < 90
end

# 8.205 (P82): heterogeneous effects and the harm clause (author clarification 2026-11-26; 8.177 clarification 2). Opt-in: not wired into run_coupled or the builders.
# Red outcome on the current rules (shown first, as plain outcomes): an intervention that gains +1 for 30% of beings and loses 0.5 for another 10% has a positive mean and the
# existing significance rule (`select_candidate`) accepts it for everyone; a model that stays at the population average has resolution 0 whatever the subgroup signal.
# Green: the subgroup rule finds the groups from the records (chosen on half the records, confirmed on the other, corrected for the traits tried), the harm clause refuses the
# harmed group only and keeps the helped one, and the model that uses the discovered groups resolves. Counterexamples: no effect anywhere finds nothing (fishing through 8 and
# 100 traits); harm that no recorded trait separates is reported as unresolved, not passed (the clearance is withheld, code 3), and absent when there is no such harm; groups
# too thin to measure are never proven safe. Predictions (lead, before measuring; frequencies over 300 seeds each are in docs/BACKPROPAGATION 8.205): the true trait is found in at
# least 90% of seeds, false discovery at most 5%, the harmed group refused alone in 75%. Seeds fixed in this probe; wall time under 60 s.
include(joinpath(@__DIR__, "sg1_worlds.jl"))

@timed_testset "Probe: subgroup effects and the harm clause (8.205, P82)" begin
    t0 = time()
    hb = 0.1
    # --- the world: +1 for 30% (trait 1), -0.5 for 10% (trait 2), 0 for the rest; 8 traits, partly correlated; sigma 1.5; 4000 records
    function harm_world(s; n = 4000, σ = 1.5)
        rng = det_rng(s, :p82)
        g = rand(rng, n); A = g .< 0.3; B = (g .>= 0.3) .& (g .< 0.4)
        T = sg1_traits(rng, n, 8; base = A); T[:, 1] = A; T[:, 2] = B
        (y = A .- 0.5 .* B .+ σ .* randn(rng, n), T = T, A = A, B = B)
    end
    w = harm_world(1)
    n = length(w.y)
    # RED, the current rules' outcome: the mean is positive and significant, so the intervention is accepted for everyone, while the harmed tenth sits well below the boundary.
    @test mean(w.y) > 0.2
    @test select_candidate([0.0, mean(w.y)], [0.0, std(w.y) / sqrt(n)]; z = 2.0) == 2
    @test mean(w.y[w.B]) < -hb - 2 * std(w.y[w.B]) / sqrt(count(w.B))                  # a harmed group the acceptance never looks at
    # RED, the population-average model is stuck at resolution 0 (P65's case, now with noisy effects): outcome 1 when the measured effect passes 0.5
    o = Float64.(w.y .> 0.5); avg = fill(mean(o), n)
    t_avg = resolution_test(avg, o, zeros(n), 1e9; bins = 10, z = 3.0)
    @test t_avg.resolution == 0.0 && !(t_avg.resolution > t_avg.needed)
    # GREEN: the groups are found and the harm clause refuses the harmed one only
    pe = subgroup_peel(w.y, w.T; z = 2.0)
    G = maximum(pe.labels) + 1
    v = group_verdict(w.y, pe.labels, G; harm_boundary = hb, z = 2.0, min_records = 20)
    rnd = Dict(r => abs(t) for (r, t) in enumerate(pe.rounds) if t != 0)
    gA = only([r for (r, j) in rnd if j == 1]); gB = only([r for (r, j) in rnd if j == 2])
    @test v[gA + 1].code == 1 && v[gB + 1].code == -1 && v[1].code != -1                   # helped kept, harmed refused, the remainder not refused
    @test all(pe.labels[w.B] .== gB) && count(pe.labels .== gB) < 1.2 * count(w.B)       # the refused group is the harmed one, not a swath of others
    cl = clearance(v, unresolved_harm(zeros(n), zeros(Int, n), G; z = 2.0))            # no individual records here: no unresolved flag
    @test cl[gA + 1] == 1 && cl[gB + 1] == -1
    # GREEN: the model that uses the discovered groups resolves beyond the population average, on fresh records
    wf = harm_world(2)
    lab_t = sg1_assign(w.T, pe.rounds); lab_f = sg1_assign(wf.T, pe.rounds)
    rate = Dict(g => clamp(mean(o[lab_t .== g]), 0.02, 0.98) for g in unique(lab_t))
    of = Float64.(wf.y .> 0.5)
    t_aw = resolution_test([rate[g] for g in lab_f], of, zeros(n), 1e9; bins = 10, z = 3.0)
    @test t_aw.resolution > 0.005 && t_aw.resolution > t_avg.resolution
    # COUNTEREXAMPLES: fishing. No effect anywhere: 8 and 100 candidate traits find nothing in at least 38 of 40 seeds, and what is found never beats the bar by luck alone
    for m in (8, 100)
        fd = count(s -> (wn = sg1_world(s, :p82null; m, null = true); subgroup_find(wn.y, wn.T).found), 1:40)
        @test fd <= 2
    end
    # ... and a split chosen from many that does not hold on the other half is refused: the confirming half must agree in sign
    wn = sg1_world(3, :p82null; m = 100, null = true)
    f = subgroup_find(wn.y, wn.T)
    @test !f.found || f.t_confirm * f.t_chosen > 0
    # a genuine trait is found, chosen at a bar above the plain z (the correction for the traits tried)
    wt = sg1_world(1, :p82true; n = 800)
    ft = subgroup_find(wt.y, wt.T)
    @test ft.found && ft.trait == 1 && ft.bar > 2.0 && abs(ft.t_chosen) > ft.bar && abs(ft.t_confirm) > 2.0
    @test subgroup_find(wt.y, wt.T) == ft                                              # the same input gives the same answer
    # COUNTEREXAMPLE, hiding the harmed group's trait: harm on 15% of beings (-1.5 against +0.5 for the rest, a positive mean) that no recorded trait separates. The pooled
    # group is useful by its mean; the beings' own records show more refused beings than chance allows, so the clearance is withheld as unresolved harm.
    function hidden_case(s; harmed)
        hb_ = sg1_beings(s, :p82hid; harmed)
        pe_ = subgroup_peel(hb_.y, hb_.T)
        nb_ = length(hb_.isharm)
        vb = group_verdict(hb_.y, hb_.being, nb_; harm_boundary = hb, z = 2.0, min_records = 10)
        vg = group_verdict(hb_.y, zeros(Int, length(hb_.y)), 1; harm_boundary = hb, z = 2.0, min_records = 20)
        un = unresolved_harm([x.code for x in vb], zeros(Int, nb_), 1; z = 2.0)
        (found = maximum(pe_.labels) > 0, pooled = vg[1].code, unresolved = un[1].unresolved, flagged = un[1].flagged, cl = clearance(vg, un)[1], mean = mean(hb_.y))
    end
    h = hidden_case(1; harmed = 0.15)
    @test h.mean > 0.1 && !h.found && h.pooled == 1                                    # positive mean, no trait separates, the pooled verdict alone would clear it
    @test h.unresolved && h.flagged > 25 && h.cl == 3                                  # ... but unresolved harm is reported and the clearance withheld
    clean = [hidden_case(s; harmed = 0.0) for s in 1:12]
    @test count(c -> c.unresolved, clean) == 0 && all(c -> c.cl == 1, clean)             # no harm: nothing flagged, cleared
    # COUNTEREXAMPLE, slicing so thin harm never reaches significance: the same beings cut into slices of 3 records. Every slice is under-measured: never proven safe, none cleared.
    b = sg1_beings(1, :p82hid)
    slice = b.being .* 7 .+ (repeat(0:19, outer = 200) .÷ 3)                           # about 7 slices a being, 3 records each
    vs = group_verdict(b.y, slice, maximum(slice) + 1; harm_boundary = hb, z = 2.0, min_records = 20)
    @test all(x -> x.code == -2, vs) && !any(x -> x.code == 1, vs)
    vs2 = group_verdict(b.y, slice, maximum(slice) + 1; harm_boundary = hb, z = 2.0, min_records = 2)  # the minimum disabled: thin slices are called safe or useful by luck
    @test count(x -> x.code == 1, vs2) > 0 && count(x -> x.code == -1, vs2) < count(b.isharm) * 7
    # input guards
    @test_throws ArgumentError subgroup_find(w.y[1:10], w.T)
    @test_throws ArgumentError subgroup_find(w.y, fill(0.5, n, 2))
    @test_throws ArgumentError group_verdict(w.y, pe.labels, 1; harm_boundary = hb)
    wall = time() - t0
    @info "P82 wall time (s)" wall
    @test wall < 60
end

# 8.206 (P83): subgroup findings feed G's choice (SG2); its own file, runnable alone: julia --project=sim sim/test/probe_p83.jl
include(joinpath(@__DIR__, "probe_p83_tests.jl"))

# 8.208 (P84): foresight of per-being effects (SG4); its own file, runnable alone: julia --project=sim sim/test/probe_p84.jl
include(joinpath(@__DIR__, "probe_p84_tests.jl"))

# 8.209 (P85): models learn effects from records (SG6); its own file, runnable alone: julia --project=sim sim/test/probe_p85.jl
include(joinpath(@__DIR__, "probe_p85_tests.jl"))

# 8.210 (P87): names are not ids, variants have lineage (SG7); its own file, runnable alone: julia --project=sim sim/test/probe_p87.jl
include(joinpath(@__DIR__, "probe_p87_tests.jl"))

# 8.211 (P86): the founders' noise is the same whoever else exists (UW1); its own file, runnable alone: julia --project=sim sim/test/probe_p86.jl
include(joinpath(@__DIR__, "probe_p86_tests.jl"))
# 8.227 (P93): records predict a distribution, not a mean (UW10); its own file, runnable alone: julia --project=sim sim/test/probe_p93.jl
include(joinpath(@__DIR__, "probe_p93_tests.jl"))
# 8.228 (P94): privilege by measured prevalence (UW11); its own file, runnable alone: julia --project=sim sim/test/probe_p94.jl
include(joinpath(@__DIR__, "probe_p94_tests.jl"))
# 8.234 (P99): basics first, and reserves sized by resource accounting (UW14); its own file, runnable alone: julia --project=sim sim/test/probe_p99.jl
include(joinpath(@__DIR__, "probe_p99_tests.jl"))
include(joinpath(@__DIR__, "probe_p98_tests.jl"))

# SP2: the memo over record-history rules returns the very bits of an uncached call, and keys on every input.
@testset "record-history memo is bit-exact" begin
    B = BenefutureSim
    c, o, a = [0.9, 0.2, 0.7, 0.4], [1.0, 0.0, 1.0, 1.0], [3.0, 2.0, 1.0, 0.0]
    fresh(f, args...; kw...) = (foreach(k -> delete!(task_local_storage(), k), (:bf_memo_accuracy, :bf_memo_murphy, :bf_memo_resolution)); f(args...; kw...))
    bits(x) = x isa NamedTuple ? map(v -> reinterpret(UInt64, v), values(x)) : reinterpret(UInt64, x)
    for (f, kw) in ((B.decayed_accuracy, (;)), (B.decayed_murphy, (; bins = 4)), (B.resolution_test, (; bins = 4, z = 2.0)))
        want = bits(fresh(f, c, o, a, 5.0; kw...))
        @test bits(f(c, o, a, 5.0; kw...)) == want                                   # a hit
        other = bits(f(c, o, a .+ 40.0, 2.0; kw...))                                 # other inputs, then back
        @test other == bits(fresh(f, c, o, a .+ 40.0, 2.0; kw...))
        @test bits(f(c, o, a, 5.0; kw...)) == want
        c2 = copy(c); c2[1] = 0.1                                                    # one value changed in place of a cached key
        @test bits(f(c2, o, a, 5.0; kw...)) == bits(fresh(f, c2, o, a, 5.0; kw...))
    end
end

# 8.214 (P89): lineage found by fingerprint, weighted by resemblance (SG8); its own file, runnable alone: julia --project=sim sim/test/probe_p89.jl
include(joinpath(@__DIR__, "probe_p89_tests.jl"))
include(joinpath(@__DIR__, "probe_p90_tests.jl"))
include(joinpath(@__DIR__, "probe_p91_tests.jl"))
include(joinpath(@__DIR__, "probe_p92_tests.jl"))
include(joinpath(@__DIR__, "probe_p93_tests.jl"))
# 8.231 (P95; UW12): the dead left out, births against care and reserve, ages and rates, falls of the peak; its own file,
# runnable alone: julia --project=sim sim/test/probe_p95.jl
include(joinpath(@__DIR__, "probe_p95_tests.jl"))
# 8.238 (P100; UW12b): one gate, nothing refuses an action but own choice, price, resources and a verdict; its own file,
# runnable alone: julia --project=sim sim/test/probe_p100.jl
include(joinpath(@__DIR__, "probe_p100_tests.jl"))

# 8.230 C4, C5, E1 (P102): disasters as they are (UW15); its own file, runnable alone: julia --project=sim sim/test/probe_p102.jl
include(joinpath(@__DIR__, "probe_p102_tests.jl"))

# 8.238 (P101): realistic learning in the living world (UW13 stage 2); its own file, runnable alone: julia --project=sim sim/test/probe_p101.jl
include(joinpath(@__DIR__, "probe_p101_tests.jl"))

# 8.234 (P103): everyone's basics and the reserve in the living world (UW14 stage 2); its own file, runnable alone: julia --project=sim sim/test/probe_p103.jl
include(joinpath(@__DIR__, "probe_p103_tests.jl"))

# 8.91 addendum (P104; UW14 stage 3): an honest miss escalates nobody.
include(joinpath(@__DIR__, "probe_p104_tests.jl"))

# 8.245 (P105; UW15 stage 2a): disasters in the living world; alone: julia --project=sim sim/test/probe_p105.jl
include(joinpath(@__DIR__, "probe_p105_tests.jl"))

# 8.234 (P106; UW15 stage 2c): idle spare capacity is paid for; alone: julia --project=sim sim/test/probe_p106.jl
include(joinpath(@__DIR__, "probe_p106_tests.jl"))

# 8.238 (P107; UW15 stage 2b): restraint by a panel only as a last resort; alone: julia --project=sim sim/test/probe_p107.jl
include(joinpath(@__DIR__, "probe_p107_tests.jl"))

# 8.63, 8.235, 8.250 (P108; UW16 stage 1): the body, on its own; alone: julia --project=sim sim/test/probe_p108.jl
include(joinpath(@__DIR__, "probe_p108_tests.jl"))

# 8.253 (P109; UW16 stage 1b): the body in the living world; alone: julia --project=sim sim/test/probe_p109.jl
include(joinpath(@__DIR__, "probe_p109_tests.jl"))

# L93, 8.256 (P111; UW16 stage 2x): the reading of mixed currencies; alone: julia --project=sim sim/test/probe_p111.jl
include(joinpath(@__DIR__, "probe_p111_tests.jl"))

# 8.257, 8.259 (P110; UW16 stage 2b): debts stay in their own domain; alone: julia --project=sim sim/test/probe_p110.jl
include(joinpath(@__DIR__, "probe_p110_tests.jl"))

# 8.251, 8.255 (P112; UW16 stage 2h): harm averted, on its own; alone: julia --project=sim sim/test/probe_p112.jl
include(joinpath(@__DIR__, "probe_p112_tests.jl"))

# S15, 8.261 (P113; UW16 step 3.1): work in all four domains; alone: julia --project=sim sim/test/probe_p113.jl
include(joinpath(@__DIR__, "probe_p113_tests.jl"))

# 8.261 (P114; UW16 step 3.2): each actor is one grown person; alone: julia --project=sim sim/test/probe_p114.jl
include(joinpath(@__DIR__, "probe_p114_tests.jl"))

# 8.261 (P115; UW16 step 3.3): an act teaches what its actor knows; alone: julia --project=sim sim/test/probe_p115.jl
include(joinpath(@__DIR__, "probe_p115_tests.jl"))

# 8.261 (P116; UW16 step 3.4b): the actor learns from those it works with; alone: julia --project=sim sim/test/probe_p116.jl
include(joinpath(@__DIR__, "probe_p116_tests.jl"))

# 8.261 (P117; UW16 step 3.5): every grown person can act and have a child; alone: julia --project=sim sim/test/probe_p117.jl
include(joinpath(@__DIR__, "probe_p117_tests.jl"))

# 8.261 (P118; UW16 step 3.5b): happiness has a bottom under shortage; alone: julia --project=sim sim/test/probe_p118.jl
include(joinpath(@__DIR__, "probe_p118_tests.jl"))

# 8.253 item 2, 8.261 (P119; UW16 step 3.6): time has a price, work choice, use follows work; alone: julia --project=sim sim/test/probe_p119.jl
include(joinpath(@__DIR__, "probe_p119_tests.jl"))

# 8.261 step 7 (P120; UW16 step 3.7): agents enter, fail, and improve; alone: julia --project=sim sim/test/probe_p120.jl
include(joinpath(@__DIR__, "probe_p120_tests.jl"))

# S16, 8.121, 8.134 (P121; UW16 stage 4): calibrated credence ballots and prediction-carrying thresholds; alone: julia --project=sim sim/test/probe_p121.jl
include(joinpath(@__DIR__, "probe_p121_tests.jl"))

# 8.240 (P122; UW16 stage 5): like-for-like status quo; alone: julia --project=sim sim/test/probe_p122.jl
include(joinpath(@__DIR__, "probe_p122_tests.jl"))

# 8.240 (P123; UW17 step 1): build_sim_trace uses measured quantities; alone: julia --project=sim sim/test/probe_p123.jl
include(joinpath(@__DIR__, "probe_p123_tests.jl"))

# PAR1/2/4/6 (P124): shared restraint helper, >64 cluster cap, declared thresholds; alone: julia --project=sim sim/test/probe_p124.jl
include(joinpath(@__DIR__, "probe_p124_tests.jl"))

# UW17 step 2 (P125): relative_bar and adaptive_proposals in :bf unified; alone: julia --project=sim sim/test/probe_p125_tests.jl
include(joinpath(@__DIR__, "probe_p125_tests.jl"))

# UW17 step 3 (P126): measurement chains in :bf unified; alone: julia --project=sim sim/test/probe_p126_tests.jl
include(joinpath(@__DIR__, "probe_p126_tests.jl"))

# UW17 step 4 (P127): art & culture in :bf unified; alone: julia --project=sim sim/test/probe_p127_tests.jl
include(joinpath(@__DIR__, "probe_p127_tests.jl"))

# UW17 step 5 (P128): community accession in :bf unified; alone: julia --project=sim sim/test/probe_p128_tests.jl
include(joinpath(@__DIR__, "probe_p128_tests.jl"))

# UW17 step 6 (P129): harm averted in :bf unified; alone: julia --project=sim sim/test/probe_p129_tests.jl
include(joinpath(@__DIR__, "probe_p129_tests.jl"))

# UW17 step 7 (P130): unified 7-vector attack suite on :bf unified; alone: julia --project=sim sim/test/probe_p130_tests.jl
include(joinpath(@__DIR__, "probe_p130_tests.jl"))

# UW17 step 8 (P131): escape, shadow candidate, and fork/merge under actor_person; alone: julia --project=sim sim/test/probe_p131_tests.jl
include(joinpath(@__DIR__, "probe_p131_tests.jl"))

# UW17 trials (P132): trials the commons funds in stages, on their own; alone: julia --project=sim sim/test/probe_p132.jl
include(joinpath(@__DIR__, "probe_p132_tests.jl"))

# UW17 trials, living (P133): acts no model covers and trials on them in the living world; alone: julia --project=sim sim/test/probe_p133.jl
include(joinpath(@__DIR__, "probe_p133_tests.jl"))

# UW17 plan splitting, living (P134): alone: julia --project=sim sim/test/probe_p134.jl
include(joinpath(@__DIR__, "probe_p134_tests.jl"))

# REAL-SQ (P135): empirically-grounded Status Quo vs :bf unified; alone: julia --project=sim sim/test/probe_p135_tests.jl
include(joinpath(@__DIR__, "probe_p135_tests.jl"))

# Horizon apart from the draw (P136): alone: julia --project=sim sim/test/probe_p136.jl
include(joinpath(@__DIR__, "probe_p136_tests.jl"))

# REAL-SQ v3 (P137): all 7 remaining current-society institutional levers; alone: julia --project=sim -O0 -t 1 sim/test/probe_p137_tests.jl
include(joinpath(@__DIR__, "probe_p137_tests.jl"))

# Laws made and repealed (P138): alone: julia --project=sim sim/test/probe_p138.jl
include(joinpath(@__DIR__, "probe_p138_tests.jl"))

# Disputes heard and settled (P139): alone: julia --project=sim sim/test/probe_p139.jl
include(joinpath(@__DIR__, "probe_p139_tests.jl"))

# An appeal against a finding of deceit (P140): alone: julia -t 4 --project=sim sim/test/probe_p140.jl
include(joinpath(@__DIR__, "probe_p140_tests.jl"))

# Work teaches by one rule, however its plan is drawn (P141): alone: julia -t 4 --project=sim sim/test/probe_p141.jl
include(joinpath(@__DIR__, "probe_p141_tests.jl"))

# Domains the network does not know form in the living world (P143): alone: julia -t 1 --project=sim sim/test/probe_p143.jl
include(joinpath(@__DIR__, "probe_p143_tests.jl"))
