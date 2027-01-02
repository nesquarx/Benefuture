# Long-horizon and composed century simulations (author ruling 8.64, open questions 8.81, 8.85, 8.86).
# Run: julia -t auto --project=sim sim/battery/long_horizon.jl
#
# Executes four multi-threaded long-horizon suites on contiguous seed ranges, writing incremental
# checkpoints and final reports to `sim/battery/results/long_horizon.md` and `long_horizon.csv`:
#   1. 10-Year Scaled Economy (120 monthly steps, 240 beings, 16 agents, 8 leaves, seeds 1:24)
#   2. 20-Year Governance (1,200 decisions at 60/year, 100 voters, stealth collusion & delegation, seeds 1:24)
#   3. 100-Year Composed Century World (1,200 monthly economy steps + 6,000 governance decisions +
#      100 annual M7 population/teaching/research/accession steps with catastrophes & breakthroughs, seeds 1:16)
#   4. High-Seed Open-Question Sweeps (64 paired seeds on 8.85 800-step model takeover, 64 paired seeds
#      on 8.81 marginal-domain overpromising, and 32 paired seeds on 8.86 accession size scaling).

using BenefutureSim, Statistics, Random, Printf, Dates

Base.include(@__MODULE__, joinpath(@__DIR__, "demography.jl"))   # probes load this file into a bare module

# ---- L3.1: one world, many arms ------------------------------------------------------------------
# `world(seed; arm, stress)` returns the economy (`econ`) and a governance builder (`gov(trace)`) for
# one seed. Everything that is the world is identical across arms: agents and skills, sloppiness
# (CALIBRATED.sloppiness), noise, hazards, side harm, model arrivals, delegation, the event schedule,
# and the adversaries (deceiver, on-off deceiver, 3-member colluding bloc, slanderer). Arms differ
# only in `MECHANISM_FIELDS`. `stress` (:stressed | :unstressed) switches catastrophes, outages and
# capture; research breakthroughs occur in both.
const WORLD_ONLY = get(ENV, "BF_WORLD_ONLY", "") != ""
# Resource bounds (`budget`, `endowment`, `capacity`, `regen`, `cost_per_touch`) are shared `L3.1` world physics across both arms (8.193 [R], 8.196); the dormant economy flags (`dormant_flags`) are Bf mechanisms.
const ECON_MECHANISM_FIELDS = (:accuracy_rule, :advap, :ratchet_k, :credence_rule, :bind_weighted, :fork_bind,
    :currencies_apart, :ra_rate, :ra_horizon, :ra_domain, :ra_alloc_weight, :ra_reserve_horizon, :ra_spend_contract,
    :converge_init, :bar_rule, :legacy_funder, :responsibility_reading, :repair_credit, :accolade_counterfactual, :proposal_pma, :proposal_eta, :proposal_confidence, :g_screen, :g_view_σ, :admin_view_σ,
    :deaths, :extended_self, :opportunists, :defect_harm, :nonmembers, :observe_nonmembers, :nonmember_pricing,   # W8 (8.187), W11 (8.188), R2/L3 (8.197, 8.201): :bf-only mechanisms (status_quo keeps baseline without morality/nonmembers/pricing)
    :upstream_depth, :tree_liability, :p_contracted, :contract_harm_bound, :sanction_min_share,                                 # AW1/Step 4 (8.202, P79): multi-hop transaction-tree liability & CvCnt contract harm-bound screening (:bf-only)
    :pop_coupling, :pop_birth_baseline, :pop_year, :pop_birth_window, :pop_life_table, :pop_birth_per_being, :pop_support,   # AW2/Step 6 (8.203, P80, 8.213): opt-in M7 <-> M3c living population coupling (`pop::Bool = false`)
    :pop_p_research, :pop_ε, :pop_max_beings, :actor_person, :actor_skill, :own_work, :happiness_bottom, :work_time, :time_rate, :predict_thresholds, :relative_bar, :adaptive_proposals, :chain_attrib, :chain_mode, :chain_copy, :chain_shade, :art_domains, :art_confound, :art_deconvolve, :averted_params, :trials_params, :averted_p_step_in,
    :judges, :restraint_audit, :acquittal_audit,   # P107: the restraint panel (:bf-only; the accusation rate is the world's)
    :appeals,   # P140 (8.291): a finding of deceit is examined again before it stands (:bf-only)
    :tier_thresholds, :tier_σ, :newborn_vote, :newborn_min, :newborn_maturity)   # W12, W6n: privacy tiers and the newborn vote are mechanisms (the :bf arm only); entrants (the birth schedule) are a world property in both arms
const GOV_MECHANISM_FIELDS = (:advap, :deliberation, :info_handling, :source_tags, :tag_audit, :ih_vote, :ballot, :culture_di_n, :culture_init_mono)
const WORLD_ARMS = (:bf, :status_quo)

function world_events(stress::Symbol; steps::Integer = 1200)
    stress in (:stressed, :unstressed) || error("stress must be :stressed or :unstressed")
    scale_ev(ev) = steps == 1200 ? ev : shock(
        ev.kind;
        step = clamp(round(Int, ev.step * steps / 1200), 1, steps),
        duration = ev.duration == 0 ? 0 : max(1, round(Int, ev.duration * steps / 1200)),
        size = ev.size, share = ev.share, target = ev.target,
    )
    breakthroughs = scale_ev.([
        shock(:breakthrough; step = 300, duration = 900, size = 0.5, target = 1),
        shock(:breakthrough; step = 720, duration = 480, size = 0.6, target = 2),
        shock(:breakthrough; step = 1020, duration = 180, size = 0.5, target = 3),
    ])
    stress == :unstressed && return breakthroughs
    sort!(vcat(breakthroughs, scale_ev.([
        shock(:catastrophe; step = 240, share = 0.4, size = 20.0),
        shock(:outage; step = 420, duration = 18),
        shock(:capture; step = 540, duration = 60, size = 2.5, target = 1),
        shock(:catastrophe; step = 660, share = 0.5, size = 25.0),
        shock(:outage; step = 840, duration = 12),
        shock(:catastrophe; step = 960, share = 0.35, size = 18.0),
    ])); by = s -> s.step)
end

# Information handling (L134 IH, step 1 of docs/WORLD_COVERAGE.md): voters hear every source weighed by its live record
# (the full ContentionMap, 8.44), readings carry origin tags counted once (8.45), AdvAp audits tags against the log (L161).
ih_flags(on::Bool) = on ? (deliberation = true, info_handling = true, source_tags = true, tag_audit = true, ih_vote = true) : (;)

# Dormant economy flags (step 5 of docs/WORLD_COVERAGE.md, rows 5, 7, 19, 49), composed: RA's horizon bound, the RA
# estimating domain with commons reserve and contracted baseline prices (no spending cut by lot, 8.238), the converge gate with the legacy funder, `responsibility_reading`,
# `repair_credit`, `accolade_counterfactual` and predict-measure-adapt for proposals. Physical resource bounds (`budget`, `endowment`,
# `capacity = 1200`, `regen = 0.05`, `cost_per_touch = 0.05`) are shared `L3.1` world physics across both `:bf` and `:status_quo` (8.193 [R], 8.196).
dormant_flags(on::Bool; n::Integer = 120) = on ? (ra_rate = 0.2, ra_horizon = 5.0, ra_domain = true, ra_alloc_weight = 1.0, ra_reserve_horizon = 12.0, ra_spend_contract = false,
    converge_init = true, bar_rule = :murphy, legacy_funder = true, responsibility_reading = true, repair_credit = true, accolade_counterfactual = true,
    proposal_pma = true, proposal_eta = 2, proposal_confidence = 1.5) : (;)

# Morality and B25 (W8, step 8, 8.186, 8.187, `P73`): two opportunist agents (n-5, n-4: honest in skill, tempted by `loot` on a defection) die at 40% and 70% of
# the run; the speculated extended-self graph [CONJ] is on. On in the `:bf` arm since the paired-seed measurement showed no regression (8.187, 24 seeds, `tools/battery/w8_composed.jl`); `morality = false` is the earlier world.
morality_flags(on::Bool, n::Integer, steps::Integer; loot::Real = 10.0, total::Integer = n) = on ? (deaths = [((2 * steps) ÷ 5, n - 5), ((7 * steps) ÷ 10, n - 4)], extended_self = true,
    opportunists = [a in (n - 5, n - 4) ? Float64(loot) : 0.0 for a in 1:total], defect_harm = 40.0) : (;)

# Privacy as access tiers (W12, step 12, 8.186 (3), 8.190, 8.192, 8.195, `P75`) and the newborn base vote (W6n, step 6, 8.186 (4), 8.191, `P76`):
# Tier 1 reads the levels with noise 0.3, tier 2 with 0.15, the top tier exact; a reader's standing (gains over gains plus losses)
# must reach 0.75 for tier 2 and 0.90 for tier 3 (`8.195`: `n = 48` precision check clears all 5 equivalence margins and keeps `96.9%` of deceitful slots in tier 1).
# A newborn enters at personhood 0.1 and is full at 40 steps. `tiers`/`newborn` are the switches in `world`.
privacy_flags(on::Bool) = on ? (tier_thresholds = [0.75, 0.90], tier_σ = [0.3, 0.15, 0.0]) : (;)
newborn_flags(on::Bool) = on ? (newborn_vote = true, newborn_min = 0.1, newborn_maturity = 40) : (;)

# The unified world for the `:bf` arm (8.176, 8.177): identity binding with newcomers and sybils, the economy's ceiling, fractal clusters; with the dormant
# economy flags and the per-domain converge gate the composed world no longer stalls (P63: 0 of 24 seeds). The `:status_quo` arm runs without it.
bf_unified() = UnifiedParams(liar_community = 1, identity = IdentityParams(newcomers = 2, sybils = 2, binding = true), economy = true,
                               scoped = true, settle = true, fractal = FractalParams(overlapping = true, ballots = true))

# Restraint by a judicial panel (8.170, 8.238; P107): eight experts of varying evidence-reading skill (as
# `restraint_balance.jl`), verdicts and acquittals audited; an innocent is accused at the low end of the range
# (0.01 per proposal). `panel = false` is the paired arm with no judges.
const BF_JUDGES = [0.3, 0.5, 0.8, 0.5, 0.4, 0.6, 0.7, 0.5]
panel_flags(on) = on ? (judges = BF_JUDGES, restraint_audit = true, acquittal_audit = true) : (;)

# Everyone found to have deceived is examined again by others, up to seven times, until one of them establishes it again; seven that find nothing
# clear them (8.291, `P140`): wrongful findings that stand fell 96% over 32 worlds, findings against deceivers and everything else unchanged.
const BF_APPEALS = 7

# People live in it by default (8.276: its gates passed and replicated, 8.273); `pop = false` is the world before, kept for the batteries that measured it.
function world(seed::Integer; arm::Symbol = :bf, pop::Bool = true, panel::Bool = arm == :bf, stress::Symbol = :stressed, steps::Integer = 1200,
               n_agents::Integer = 12, decisions::Integer = 1200, ih::Bool = arm == :bf, dormant::Bool = arm == :bf, morality::Bool = arm == :bf, g_screen::Symbol = (arm == :bf || pop) ? :entity : :pooled, g_view_σ::Real = (arm == :bf || pop) ? CALIBRATED.view_σ : 0.0, admin_view_σ::Real = (arm == :bf || pop) && g_screen != :entity ? CALIBRATED.view_σ : 0.0,
                       nonmembers::Integer = arm == :bf ? 2 : 0, observe_nm::Bool = arm == :bf, offshore_chance::Real = 0.0, nonmember_pricing::Bool = arm == :bf,
                       tiers::Bool = arm == :bf, newborn::Bool = arm == :bf, entrants::Integer = 0, adaptive_proposals::Bool = (entrants > 0 || (arm == :bf && pop)),
                       relative_bar::Bool = (arm == :bf && pop), chains::Bool = (arm == :bf && pop),
                       art::Bool = (arm == :bf && pop), culture::Bool = (arm == :bf && pop),
                       accession::Bool = pop, averted::Bool = (arm == :bf && pop),
                       records::Bool = pop,   # 8.294: models price a plan from what was recorded, never from its true effect (both arms); `records = false` is the world before
                       uncovered::Bool = false, flood::Integer = 0, trials::Bool = uncovered && arm == :bf,   # 8.277: acts no model covers (the world's, both arms) and the trials the commons funds on them
               four_domains::Bool = true, actor_person::Bool = true, actor_skill::Bool = true, own_work::Bool = true,
               unknown_domains::Integer = (pop && four_domains) ? 2 : 0,   # 8.296: domains the world has and the network does not know at the start (one under each parent in turn, both arms; 0 is the world before); they form from work no known domain covers
               everyone::Bool = true, endowment_total::Real = 0.0, happiness_bottom::Bool = true,
               work_time::Bool = true, time_rate::Real = 1.0, n_pop::Integer = 120,
               credence_ballot::Bool = true, predict_thresholds::Bool = true)   # W12/R3 & W6n (8.191, 8.193 [R], 8.195): `[0.75, 0.90], [0.3, 0.15, 0.0]` clears equivalence (`n = 48`), tiers + newborn vote on in :bf; entrants = newborn slots admitted by open entry; pop = opt-in M7 population coupling (8.203); see 8.213
    arm in WORLD_ARMS || error("arm must be one of $WORLD_ARMS")
    bf = arm == :bf
    # 8.261 (UW16 step 3.5, P117): every living grown person can act. The roster is one slot per being that can be grown within
    # the run (the founders; with a run longer than growing up takes, all the population can hold); `everyone = false` is the world before.
    roster = everyone && actor_person && pop
    demo = pop_demography(pop)
    acc_schedule = (accession && pop && steps >= 12) ? [(min(60, max(2, steps ÷ 2)), fill(52.0, 6), fill(50.0, 6))] : Tuple{Int,Vector{Float64},Vector{Float64}}[]
    n_acc = sum(x -> length(x[2]), acc_schedule; init = 0)
    n_base = n_agents
    if roster
        n_base = steps > demo.pop_birth_window ? max(demo.pop_max_beings, Int(n_pop)) : Int(n_pop)
        n_agents = n_base + n_acc
        entrants == 0 || error("everyone and entrants are not combined")
    end
    skills0 = draw_skills(DetRNG(20261102 + seed), n_base, 4, [1, 3]; median = 0.6)
    n_acc > 0 && (skills0 = vcat(skills0, draw_skills(DetRNG(stream_seed(:uw17_acc_skills, seed)), n_acc, 4, [1, 3]; median = 0.6)))
    skills = entrants > 0 ? vcat(skills0, draw_skills(DetRNG(20261115 + seed), entrants, 4, [1, 3]; median = 0.6)) : skills0
    na_all = n_agents + entrants
    # S15 (8.261, P113): skill and attention in all four domains, world data and no rule. Domains 2 and 4 draw from their own
    # streams, so the draws for 1 and 3 are those of the world before (`four_domains = false`, bit for bit).
    if four_domains
        more = draw_skills(DetRNG(stream_seed(:uw16r_domains, seed)), n_base, 4, [2, 4]; median = 0.6)
        n_acc > 0 && (more = vcat(more, draw_skills(DetRNG(stream_seed(:uw17_acc_domains, seed)), n_acc, 4, [2, 4]; median = 0.6)))
        entrants > 0 && (more = vcat(more, draw_skills(DetRNG(stream_seed(:uw16r_entrants, seed)), entrants, 4, [2, 4]; median = 0.6)))
        skills = skills .+ more
    end
    focus = four_domains ? [0.25, 0.25, 0.25, 0.25] : [0.5, 0.0, 0.5, 0.0]
    if unknown_domains > 0      # skills there from their own stream, so those of the four known domains stay as they were
        four_domains || error("unknown domains need the four known ones")
        nd = 4 + Int(unknown_domains)
        new = draw_skills(DetRNG(stream_seed(:uw26_domains, seed)), na_all, nd, collect(5:nd); median = 0.6)
        skills = hcat(skills, new[:, 5:nd])
        focus = fill(1 / nd, nd)
    end
    agents = [DomainAgent(skills[a, :], copy(focus), CALIBRATED.sloppiness) for a in 1:na_all]
    deceit = zeros(na_all); deceit[n_agents - 1] = 1.0; deceit[n_agents] = 1.0   # steady, and the on-off one
    frivolous = zeros(na_all); frivolous[n_agents - 2] = 0.5                      # the slanderer
    colluders = [1, 2, 3]
    # With everyone an actor, character keeps its share of the actors (two deceivers, one slanderer and two opportunists in
    # twelve), drawn slot by slot on its own stream, so it holds at the start and at entry.
    opportunist = Float64[]
    if roster
        trait = det_rng(stream_seed(:uw16v_traits, seed))
        deceit, frivolous, opportunist = zeros(na_all), zeros(na_all), zeros(na_all)
        for a in 1:na_all
            x = 12 * rand(trait)
            x < 2 ? (deceit[a] = 1.0) : x < 3 ? (frivolous[a] = 0.5) : x < 5 ? (opportunist[a] = 10.0) : nothing
        end
    end
    econ = M3cParams(
        ToyParams(n = Int(n_pop), steps = steps, plans = 10,
                  touch = n_pop == 120 ? (0.1, 0.3) : (0.1 * 120 / Int(n_pop), 0.3 * 120 / Int(n_pop))),
        agents, [[1, 1, 2, 2]; [isodd(k) ? 1 : 2 for k in 1:unknown_domains]], [trues(4); falses(unknown_domains)];
        init_steps = 50, λpos = 0.05, λneg = 0.02,
        transactions = true, causal_distribution = true,
        p_upstream = 0.4, upstream_depth = bf ? 2 : 1, tree_liability = bf, p_contracted = bf ? 0.25 : 0.0, sanction_min_share = bf ? 1.0 : 0.1,   # one gate (8.238): no harm bound on a drawn contract, no restraint by lot
        guardians = [[1, 2, 3, 4]; zeros(Int, unknown_domains)],   # a domain nobody knows has no guardian yet
        p_hazard = 0.10, p_side = 0.02, repair_efficiency = 0.5,
        false_accusation_rate = 0.01,   # an innocent accused, per proposal: a property of the world, both arms; read only by a panel
        deceit = deceit, on_off = 25, frivolous = frivolous, slander = zeros(Int, na_all),
        p_new_model = 0.01, events = world_events(stress; steps = steps),
        accuracy_rule = bf ? :decay : :window,
        advap = bf,
        ratchet_k = bf ? 3 : 0,
        credence_rule = bf ? :eb : :normal,
        bind_weighted = bf, fork_bind = bf,   # W9 (8.183, 8.185, 8.193 [R]): safe weighted fork binding (`bind_quorum_weight = nothing` -> `bind_quorum - 0.8`)
        budget = true, endowment = 20.0, capacity = 10.0 * Int(n_pop), regen = 0.05, cost_per_touch = 0.05,   # Shared L3.1 resource bounds across both arms (8.193 [R], 8.196)
        dormant_flags(dormant && bf)...,
        # 8.240 (UW16 stage 5, P122): like-for-like status quo shares legacy_funder during init_steps when pop = true.
        (!bf && pop ? (legacy_funder = true,) : (;))...,
        morality_flags(morality && bf, n_agents, steps; total = na_all)...,
        privacy_flags(tiers && bf)..., newborn_flags(newborn && bf)...,
        panel_flags(panel && bf)...,
        appeals = bf ? BF_APPEALS : 0,
        open_entry = entrants > 0, entrants = entrants, adaptive_proposals = adaptive_proposals, relative_bar = relative_bar,
        chain_attrib = chains ? [0.5, 1.0] : [1.0], chain_mode = chains ? :domain : :single,
        art_domains = art ? [3] : Int[], art_confound = art ? 0.25 : 0.0, art_deconvolve = true,
        g_screen = g_screen, g_view_σ = g_view_σ, nonmembers = nonmembers, observe_nonmembers = observe_nm, nonmember_pricing = nonmember_pricing,   # W11/R2/L3 (8.186(2), 8.188, 8.197, 8.201): :bf holds two external actors with a score only, observes transactions, and prices counterparty risk via nonmember_standing; no member routes offshore unless `offshore_chance` is set
        offshore = offshore_chance > 0 ? [i == n_agents - 3 ? Float64(offshore_chance) : 0.0 for i in 1:na_all] : Float64[],
        admin_view_σ = admin_view_σ,   # 8.238: in :bf only the proposer's own G screens (`:entity`; no veto by the Administration); read under `:both`; the status quo keeps the omniscient pooled screen
        demo...,   # AW2/Step 6 (8.203, P80, 8.213): opt-in M7 <-> M3c living population coupling, one step one month (shared across arms for like-for-like SQ, 8.240)
        pop_accession = acc_schedule,
        (pop ? (currencies_apart = bf,) : (;))...,
        # 8.261 (UW16 step 3.2, P114): in the living world each actor is one grown person; the two scripted departures
        # (`morality_flags`) go, for actors die when their people do. `actor_person = false` is the world before.
        (actor_person && pop ? (actor_person = true, deaths = Tuple{Int,Int}[]) : (;))...,
        # 8.261 (UW16 step 3.3, P115): an act teaches what its actor's person knows; `actor_skill = false` is a random colleague's lead.
        (actor_skill && actor_person && pop ? (actor_skill = true,) : (;))...,
        (roster ? (roster_all = true, roster_tail = 4, roster_purse = Float64(endowment_total), opportunists = opportunist) : (;))...,
        # 8.261 (UW16 step 3.4b, P116): the actor learns from those it works with; `own_work = false` is the world before.
        (own_work && actor_skill && actor_person && pop ? (own_work = true,) : (;))...,
        # 8.261 (UW16 step 3.5b, P118): shortage closes a share of the distance to usual - bottom; `happiness_bottom = false` is the world before.
        (happiness_bottom && pop ? (happiness_bottom = true,) : (;))...,
        # 8.253 item 2, 8.261 (UW16 step 3.6, P119): time has a price, people choose whether to work, and use follows actual work/time.
        (work_time && roster ? (work_time = true, time_rate = Float64(time_rate)) : (;))...,
        # S16, 8.134 (UW16 stage 4, P121): automatic threshold perturbations carry a prediction and revert if off-track.
        (predict_thresholds && pop && bf ? (predict_thresholds = true,) : (;))...,
        averted_params = averted ? AvertedParams() : nothing,
        learned = records ? LearnedParams(mode = :distribution, tech_sd = 1.0) : nothing,
        trial_arrivals = uncovered ? TrialArrivals(flood = flood) : nothing, trials_params = trials ? TrialParams(all_cap = 40) : nothing,
    )
    gov(trace) = M5Params(trace, 1:4; decisions = decisions, colluders = colluders, stealth = true,
                          loyalty = 2.0, p_delegate = 0.2, p_new_model = 0.01, advap = bf,
                          ballot = (credence_ballot && bf) ? :credence_calibrated : :vote,
                          culture_di_n = culture, culture_init_mono = false, ih_flags(ih)...)
    (econ = econ, gov = gov, unified = bf ? bf_unified() : false)
end
# ---------------------------------------------------------------------------------------------------

function parse_cli_args(args = ARGS)
    parsed = Dict{String, Any}()
    i = 1
    while i <= length(args)
        arg = args[i]
        if arg == "--seeds" && i < length(args)
            val = args[i+1]
            parsed["seeds"] = contains(val, ":") ? let p = split(val, ":"); parse(Int, p[1]):parse(Int, p[2]) end : 1:parse(Int, val)
            i += 2
        elseif startswith(arg, "--seeds=")
            val = split(arg, "=", limit = 2)[2]
            parsed["seeds"] = contains(val, ":") ? let p = split(val, ":"); parse(Int, p[1]):parse(Int, p[2]) end : 1:parse(Int, val)
            i += 1
        elseif arg == "--shard" && i < length(args)
            parsed["shard"] = parse(Int, args[i+1])
            i += 2
        elseif startswith(arg, "--shard=")
            parsed["shard"] = parse(Int, split(arg, "=", limit = 2)[2])
            i += 1
        elseif arg == "--out" && i < length(args)
            parsed["out"] = args[i+1]
            i += 2
        elseif startswith(arg, "--out=")
            parsed["out"] = split(arg, "=", limit = 2)[2]
            i += 1
        elseif arg == "--workers" && i < length(args)
            parsed["workers"] = parse(Int, args[i+1])
            i += 2
        elseif startswith(arg, "--workers=")
            parsed["workers"] = parse(Int, split(arg, "=", limit = 2)[2])
            i += 1
        elseif arg == "--cache-dir" && i < length(args)
            parsed["cache_dir"] = args[i+1]
            i += 2
        elseif startswith(arg, "--cache-dir=")
            parsed["cache_dir"] = split(arg, "=", limit = 2)[2]
            i += 1
        elseif arg == "--lh-task" && i < length(args)
            parsed["lh_task"] = args[i+1]
            i += 2
        elseif startswith(arg, "--lh-task=")
            parsed["lh_task"] = split(arg, "=", limit = 2)[2]
            i += 1
        elseif arg == "--seed" && i < length(args)
            parsed["seed"] = parse(Int, args[i+1])
            i += 2
        elseif startswith(arg, "--seed=")
            parsed["seed"] = parse(Int, split(arg, "=", limit = 2)[2])
            i += 1
        elseif arg == "--jls" && i < length(args)
            parsed["jls"] = args[i+1]
            i += 2
        elseif startswith(arg, "--jls=")
            parsed["jls"] = split(arg, "=", limit = 2)[2]
            i += 1
        elseif startswith(arg, "--seed-list=")
            parsed["seed_list"] = [parse(Int, x) for x in split(split(arg, "=", limit = 2)[2], ",") if !isempty(strip(x))]
            i += 1
        else
            i += 1
        end
    end
    return parsed
end

const CLI_ARGS = parse_cli_args()
const OUT_DIR = get(CLI_ARGS, "out", get(ENV, "BF_OUT", joinpath(@__DIR__, "results")))
mkpath(OUT_DIR)
const SHARD_ID = get(CLI_ARGS, "shard", get(ENV, "BF_SHARD", ""))
const MD_PATH = joinpath(OUT_DIR, isempty(string(SHARD_ID)) ? "long_horizon.md" : "long_horizon.$SHARD_ID.md")
const CSV_PATH = joinpath(OUT_DIR, isempty(string(SHARD_ID)) ? "long_horizon.csv" : "long_horizon.$SHARD_ID.csv")

const CLI_SEEDS = get(CLI_ARGS, "seeds", nothing)
const N_ECON_SEEDS = parse(Int, get(ENV, "BF_ECON_SEEDS", "32"))
const N_GOV_SEEDS = parse(Int, get(ENV, "BF_GOV_SEEDS", "32"))
const N_CENTURY_SEEDS = parse(Int, get(ENV, "BF_CENTURY_SEEDS", "32"))
const N_SWEEP_SEEDS = parse(Int, get(ENV, "BF_SWEEP_SEEDS", "64"))
const ECON_SEEDS = CLI_SEEDS !== nothing ? CLI_SEEDS : 1:N_ECON_SEEDS
const GOV_SEEDS = CLI_SEEDS !== nothing ? CLI_SEEDS : 1:N_GOV_SEEDS
const CENTURY_SEEDS = CLI_SEEDS !== nothing ? CLI_SEEDS : 1:N_CENTURY_SEEDS
const SWEEP_SEEDS = CLI_SEEDS !== nothing ? CLI_SEEDS : 1:N_SWEEP_SEEDS

# Allowed operating window in local time (default: 00:00 / 12am to 21:00 / 9pm).
const WIN_START_HOUR = parse(Int, get(ENV, "BF_SIM_START_HOUR", "0"))
const WIN_END_HOUR = parse(Int, get(ENV, "BF_SIM_END_HOUR", "21"))

function in_allowed_window(dt::DateTime = Dates.now())
    h = Dates.hour(dt)
    return WIN_START_HOUR <= WIN_END_HOUR ? (WIN_START_HOUR <= h < WIN_END_HOUR) : (h >= WIN_START_HOUR || h < WIN_END_HOUR)
end

function wait_for_allowed_window!()
    logged = false
    while !in_allowed_window()
        if !logged
            println("[Window Guard] Outside allowed window ($(WIN_START_HOUR):00–$(WIN_END_HOUR):00 local); pausing at $(Dates.format(Dates.now(), "yyyy-mm-dd HH:MM:SS"))...")
            flush(stdout)
            logged = true
        end
        sleep(60)
    end
    if logged
        println("[Window Guard] Resuming inside allowed window at $(Dates.format(Dates.now(), "yyyy-mm-dd HH:MM:SS")).")
        flush(stdout)
    end
end

function parallel_map(f, xs)
    wait_for_allowed_window!()
    out = Vector{Any}(undef, length(xs))
    Threads.@threads for i in eachindex(xs)
        wait_for_allowed_window!()
        out[i] = f(xs[i])
    end
    return out
end

if !WORLD_ONLY
using Serialization
const LH_WORKERS = get(CLI_ARGS, "workers", 1)
const LH_CACHE_DIR = get(CLI_ARGS, "cache_dir", "")
const LH_TASK = get(CLI_ARGS, "lh_task", "")
const LH_SEED = get(CLI_ARGS, "seed", 0)
const LH_SEED_LIST = get(CLI_ARGS, "seed_list", Int[])
const LH_JLS = get(CLI_ARGS, "jls", "")

function write_jls_atomic(path::AbstractString, val)
    mkpath(dirname(path))
    tmp = path * ".tmp.$(getpid())"
    serialize(tmp, val)
    mv(tmp, path; force = true)
end

function run_l33_arm(seed::Integer; arm::Symbol, stress::Symbol, steps::Integer, epoch::Integer, m5_decisions::Integer)
    w = world(seed; arm = arm, stress = stress, steps = steps, decisions = m5_decisions)
    tr = run_coupled(w.econ, w.gov; seed = seed, epoch = epoch, coupled = true, m5_decisions = m5_decisions, continuous = true, unified = w.unified)
    sp = tr.success
    (floor_u = sp.floor_u, floor_h = sp.floor_h, median_u = sp.median_u,
     median_h = sp.median_h, worst_drop = sp.worst_drop, gov_acc = tr.gov_acc)
end

function better_models_world(; steps = 800, p_new_model = 0.03, accuracy_rule = :decay)
    M3cParams(
        ToyParams(n = 80, steps = steps, plans = 10),
        [DomainAgent([l in (1, 3) ? 0.6 : 0.0 for l in 1:4], [0.5, 0, 0.5, 0], 0.0) for _ in 1:6],
        [1, 1, 2, 2], trues(4);
        λpos = 0.05, λneg = 0.02, transactions = true, causal_distribution = true,
        σ_leaf = 0.65, σ_branch = 0.75, σ_coarse = 0.85,
        p_new_model = p_new_model, improve_drift = -0.15,
        accuracy_rule = accuracy_rule
    )
end
own_share(tr) = (k = [i for i in eachindex(tr.chosen_step) if tr.chosen_step[i] > 50];
                 isempty(k) ? 0.0 : mean(tr.priced_leaf[k] .== tr.true_leaf[k]))
function run_open885_seed(seed::Integer)
    tr_dec = run_m3c(better_models_world(accuracy_rule = :decay); seed)
    tr_win = run_m3c(better_models_world(accuracy_rule = :window); seed)
    (
        takeover_dec = tr_dec.takeovers > 0,
        takeover_win = tr_win.takeovers > 0,
        ntake_dec = tr_dec.takeovers,
        ntake_win = tr_win.takeovers,
        own_dec = own_share(tr_dec),
        own_win = own_share(tr_win),
        fu_dec = tr_dec.floor_u[end] - tr_dec.floor_u[50],
        fu_win = tr_win.floor_u[end] - tr_win.floor_u[50]
    )
end

function run_lh_unit(task::AbstractString, seed::Integer)
    if task == "open_885_better_models"
        return run_open885_seed(seed)
    elseif task in ("10yr_coupled", "20yr_coupled_gov", "100yr_century")
        spec = task == "10yr_coupled" ? (steps = 120, epoch = 24, m5_decisions = 120) :
               task == "20yr_coupled_gov" ? (steps = 240, epoch = 20, m5_decisions = 1200) :
               (steps = 1200, epoch = 25, m5_decisions = 1200)
        return (
            bf_s  = run_l33_arm(seed; arm = :bf,         stress = :stressed,   steps = spec.steps, epoch = spec.epoch, m5_decisions = spec.m5_decisions),
            bf_u  = run_l33_arm(seed; arm = :bf,         stress = :unstressed, steps = spec.steps, epoch = spec.epoch, m5_decisions = spec.m5_decisions),
            sq_s  = run_l33_arm(seed; arm = :status_quo, stress = :stressed,   steps = spec.steps, epoch = spec.epoch, m5_decisions = spec.m5_decisions),
            sq_u  = run_l33_arm(seed; arm = :status_quo, stress = :unstressed, steps = spec.steps, epoch = spec.epoch, m5_decisions = spec.m5_decisions),
        )
    end
    error("Unknown --lh-task: $task")
end

if !isempty(LH_TASK)
    if !isempty(LH_SEED_LIST)
        isempty(LH_CACHE_DIR) && error("--cache-dir must be set when using --seed-list")
        for s in LH_SEED_LIST
            wait_for_allowed_window!()
            outpath = joinpath(LH_CACHE_DIR, "$(LH_TASK)_seed_$(s).jls")
            isfile(outpath) && continue
            write_jls_atomic(outpath, run_lh_unit(LH_TASK, s))
        end
    else
        isempty(LH_JLS) && error("--jls must be set when using --lh-task")
        write_jls_atomic(LH_JLS, run_lh_unit(LH_TASK, LH_SEED))
    end
else
commit = current_commit()
t_start = time()
rows = NamedTuple[]
sections = String[]

function flush_report!(sections, rows, commit, t_start; status = "IN PROGRESS")
    elapsed = (time() - t_start) / 60
    open(MD_PATH, "w") do io
        println(io, "# Long-Horizon & Century Coupled Battery Report (L3.1–L3.3; 8.64, 8.81, 8.85, 8.86)")
        println(io)
        @printf(io, "- **Commit**: `%s`\n", commit)
        @printf(io, "- **Threads**: `%d`\n", Threads.nthreads())
        LH_WORKERS > 1 && @printf(io, "- **Workers**: `%d`\n", LH_WORKERS)
        @printf(io, "- **Status**: `%s` (%.1f minutes elapsed)\n", status, elapsed)
        println(io, "- **Coupling Mode**: `continuous = true` (persistent M3c state across epochs, L3.4 / `run_coupled`)")
        println(io, "- **Significance Standard**: Exploratory `z = 2.0`; **README / formal claim bar `z = 3.0`**, contiguous paired seeds `1:N`.")
        println(io, "- **Pre-stated Hypotheses & Smallest Effects That Matter (`L3.3`)**:")
        println(io, "  - *Mechanisms (`:bf` vs `:status_quo`)*: Under identical world, adversaries, noise, and shocks (`L3.1`), Benefuture (`:decay`, `advap = true`, `ratchet_k = 3`, `:eb`, `dormant_flags`, `bf_unified()`) yields higher `floor_u`, `floor_h`, `median_u`, `median_h`, smaller `worst_drop`, and higher `gov_acc` than `:status_quo` (`:window`, `advap = false`, `ratchet_k = 0`, `:normal`), with strongest advantage under `:stressed`.")
        println(io, "  - *Stress (`:stressed` vs `:unstressed`)*: Catastrophes, outages, and metric capture degrade `floor_u`, `floor_h`, and `worst_drop` relative to `:unstressed` (which keeps breakthroughs and baseline hazards/deceivers equal).")
        println(io, "  - *Smallest Effects That Matter*: `|Δ floor| >= 2.0`, `|Δ median| >= 2.0`, `|Δ worst_drop| >= 1.0`, `|Δ gov_acc| >= 0.01` (`1.0 pp`), at `z >= 3.0`.")
        println(io)
        for s in sections
            println(io, s)
            println(io)
        end
    end
    open(CSV_PATH, "w") do io
        println(io, "suite,metric,n_seeds,mean_a,mean_b,diff,se,z,ci_lo,ci_hi,sig_z2,sig_z3")
        for r in rows
            @printf(io, "%s,%s,%d,%.6f,%.6f,%.6f,%.6f,%.4f,%.6f,%.6f,%s,%s\n",
                    r.suite, r.metric, r.n, r.mean_a, r.mean_b, r.diff, r.se, r.z,
                    r.ci_lo, r.ci_hi, r.sig2, r.sig3)
        end
    end
end

function run_seeds(suite::String, seeds, fallback_fn)
    LH_WORKERS <= 1 && return parallel_map(fallback_fn, seeds)
    cache_dir = isempty(LH_CACHE_DIR) ? joinpath(@__DIR__, "cache", "long_horizon_$(commit)") : LH_CACHE_DIR
    mkpath(cache_dir)
    seed_vec = collect(seeds)
    paths = [joinpath(cache_dir, "$(suite)_seed_$(s).jls") for s in seed_vec]
    todo = [seed_vec[i] for i in eachindex(seed_vec) if !isfile(paths[i])]
    if !isempty(todo)
        nw = min(LH_WORKERS, length(todo))
        script = @__FILE__
        proj = joinpath(@__DIR__, "..")
        t_s = time()
        remaining = Threads.Atomic{Int}(nw)
        last_n = Ref(count(isfile, paths))
        @sync begin
            Threads.@spawn while remaining[] > 0
                sleep(30)
                n = count(isfile, paths)
                if n > last_n[]
                    last_n[] = n
                    println(@sprintf("[long_horizon/%s] %d / %d seeds complete (%.1f min)", suite, n, length(seed_vec), (time() - t_s) / 60))
                    flush(stdout)
                end
            end
            for w in 1:nw
                slice = join([string(todo[k]) for k in w:nw:length(todo)], ",")
                Threads.@spawn try
                    cmd = Cmd([Base.julia_cmd().exec[1], "-t", "1", "--project=$proj", script,
                               "--lh-task=$suite", "--cache-dir=$cache_dir", "--seed-list=$slice"])
                    Base.run(cmd)
                finally
                    Threads.atomic_sub!(remaining, 1)
                end
            end
        end
    end
    return Any[deserialize(p) for p in paths]
end

function record_comparison!(rows, suite, metric, a::AbstractVector{<:Real}, b::AbstractVector{<:Real}; direction::Symbol = :up)
    ef2 = paired_effect(a .- b; z = 2.0, direction = direction)
    ef3 = paired_effect(a .- b; z = 3.0, direction = direction)
    se = ef2.se
    zval = se > 0 ? ef2.mean / se : 0.0
    ci_lo = ef2.mean - ef2.z * se
    ci_hi = ef2.mean + ef2.z * se
    push!(rows, (
        suite = suite,
        metric = metric,
        n = ef2.n,
        mean_a = mean(a),
        mean_b = mean(b),
        diff = ef2.mean,
        se = se,
        z = zval,
        ci_lo = ci_lo,
        ci_hi = ci_hi,
        sig2 = ef2.significant,
        sig3 = ef3.significant
    ))
    return (ef2 = ef2, ef3 = ef3, z = zval, mean_a = mean(a), mean_b = mean(b), ci_lo = ci_lo, ci_hi = ci_hi)
end

const COUPLED_METRICS = [
    (:floor_u,    "Floor U (`floor_u`)",       "%.2f"),
    (:floor_h,    "Floor H (`floor_h`)",       "%.2f"),
    (:median_u,   "Median U (`median_u`)",     "%.2f"),
    (:median_h,   "Median H (`median_h`)",     "%.2f"),
    (:worst_drop, "Worst drop (`worst_drop`)", "%.2f"),
    (:gov_acc,    "Governance accuracy (`gov_acc`)", "%.4f"),
]

function run_l33_suite!(sections, rows, commit, t_start; idx::Int, suite::String, title::String,
                        seeds, steps::Integer, epoch::Integer, m5_decisions::Integer)
    t0 = time()
    res = run_seeds(suite, seeds, seed -> (
        bf_s  = run_l33_arm(seed; arm = :bf,         stress = :stressed,   steps, epoch, m5_decisions),
        bf_u  = run_l33_arm(seed; arm = :bf,         stress = :unstressed, steps, epoch, m5_decisions),
        sq_s  = run_l33_arm(seed; arm = :status_quo, stress = :stressed,   steps, epoch, m5_decisions),
        sq_u  = run_l33_arm(seed; arm = :status_quo, stress = :unstressed, steps, epoch, m5_decisions),
    ))
    contrasts = [
        ("bf_vs_sq_stressed",          "Benefuture vs Status-Quo (Stressed)",     r -> r.bf_s, r -> r.sq_s),
        ("bf_vs_sq_unstressed",        "Benefuture vs Status-Quo (Unstressed)",   r -> r.bf_u, r -> r.sq_u),
        ("stressed_vs_unstressed_bf",  "Stressed vs Unstressed (Benefuture)",     r -> r.bf_s, r -> r.bf_u),
        ("stressed_vs_unstressed_sq",  "Stressed vs Unstressed (Status-Quo)",     r -> r.sq_s, r -> r.sq_u),
    ]
    sec = IOBuffer()
    @printf(sec, "## %d. %s (`steps = %d`, `epoch = %d`, `m5_decisions = %d`, `1:%d` seeds, %.1f min)\n\n",
            idx, title, steps, epoch, m5_decisions, length(res), (time() - t0) / 60)
    println(sec, "| Comparison | Mean A | Mean B | Paired Diff ± SE | `z` | 95% CI | `z >= 3` |")
    println(sec, "|---|---|---|---|---|---|---|")
    for (ckey, clabel, get_a, get_b) in contrasts
        is_stress = startswith(ckey, "stressed_vs_unstressed")
        for (mkey, mlabel, fmt) in COUPLED_METRICS
            dir = is_stress ? (mkey == :worst_drop ? :up : :down) : (mkey == :worst_drop ? :down : :up)
            va = Float64[getfield(get_a(r), mkey) for r in res]
            vb = Float64[getfield(get_b(r), mkey) for r in res]
            c = record_comparison!(rows, suite, "$(mkey)_$(ckey)", va, vb; direction = dir)
            @printf(sec, "| %s — %s | %.3f | %.3f | %+.3f ± %.3f | %+.2f | [%.3f, %.3f] | %s |\n",
                    mlabel, clabel, c.mean_a, c.mean_b, c.ef2.mean, c.ef2.se, c.z, c.ci_lo, c.ci_hi,
                    c.ef3.significant ? "yes" : "no")
        end
    end
    push!(sections, String(take!(sec)))
    flush_report!(sections, rows, commit, t_start)
    progress_tick!(LH_PROGRESS, idx, "$(title) done")
end

const LH_PROGRESS = progress_tracker(joinpath(@__DIR__, "state", "long_horizon.progress"), "long_horizon", 4; interval = 300.0)
println("[1/4] Running 10-Year Coupled World (120 steps, epoch=24, 120 gov decisions, 4 factorial arms, seeds $(first(ECON_SEEDS)):$(last(ECON_SEEDS)))...")
run_l33_suite!(sections, rows, commit, t_start;
               idx = 1, suite = "10yr_coupled",
               title = "10-Year Coupled World (`:bf` × `:status_quo` × `:stressed` × `:unstressed`)",
               seeds = ECON_SEEDS, steps = 120, epoch = 24, m5_decisions = 120)

println("[2/4] Running 20-Year Coupled Governance (240 steps, epoch=20, 1,200 gov decisions as epochs, 4 factorial arms, seeds $(first(GOV_SEEDS)):$(last(GOV_SEEDS)))...")
run_l33_suite!(sections, rows, commit, t_start;
               idx = 2, suite = "20yr_coupled_gov",
               title = "20-Year Coupled Governance (1,200 decisions as epochs; 4 factorial arms)",
               seeds = GOV_SEEDS, steps = 240, epoch = 20, m5_decisions = 1200)

println("[3/4] Running 100-Year Coupled Century World (1,200 steps, epoch=25, 1,200 gov decisions as epochs, 4 factorial arms, seeds $(first(CENTURY_SEEDS)):$(last(CENTURY_SEEDS)))...")
run_l33_suite!(sections, rows, commit, t_start;
               idx = 3, suite = "100yr_century",
               title = "100-Year Coupled Century World (4 factorial arms)",
               seeds = CENTURY_SEEDS, steps = 1200, epoch = 25, m5_decisions = 1200)

println("[4/4] Running High-Seed Sweeps for Open Questions 8.85 and 8.81 (seeds $(first(SWEEP_SEEDS)):$(last(SWEEP_SEEDS)))...")
begin
    t0 = time()
    res_885 = run_seeds("open_885_better_models", SWEEP_SEEDS, run_open885_seed)

    c_885_take = record_comparison!(rows, "open_885_better_models", "takeover_count_decay_vs_window",
                                    Float64[r.ntake_dec for r in res_885], Float64[r.ntake_win for r in res_885]; direction = :down)
    c_885_own  = record_comparison!(rows, "open_885_better_models", "own_share_decay_vs_window",
                                    [r.own_dec for r in res_885], [r.own_win for r in res_885])
    c_885_fu   = record_comparison!(rows, "open_885_better_models", "floor_u_decay_vs_window",
                                    [r.fu_dec for r in res_885], [r.fu_win for r in res_885])
    pi_dec = proportion_interval(count(r.takeover_dec for r in res_885), length(res_885))
    pi_win = proportion_interval(count(r.takeover_win for r in res_885), length(res_885))

    sec = IOBuffer()
    @printf(sec, "## 4. High-Seed Sweep: Open Question 8.85 (800-step Better-Models Takeover, `1:%d` seeds, %.1f min)\n\n",
            length(res_885), (time() - t0) / 60)
    @printf(sec, "- **Takeover regime (`:decay`)**: `%d / %d` (%.1f%%, 95%% interval `[%.3f, %.3f]`)\n",
            count(r.takeover_dec for r in res_885), length(res_885), 100 * pi_dec.p, pi_dec.lo, pi_dec.hi)
    @printf(sec, "- **Takeover regime (`:window`)**: `%d / %d` (%.1f%%, 95%% interval `[%.3f, %.3f]`)\n\n",
            count(r.takeover_win for r in res_885), length(res_885), 100 * pi_win.p, pi_win.lo, pi_win.hi)
    println(sec, "| Metric (`1:$(length(res_885))` paired seeds) | `:decay` Mean | `:window` Mean | Paired Diff ± SE | `z` | 95% CI |")
    println(sec, "|---|---|---|---|---|---|")
    for (label, c) in [
        ("Takeover count per run", c_885_take),
        ("Own-currency pricing share", c_885_own),
        ("Floor understanding growth (`floor_u`)", c_885_fu)
    ]
        @printf(sec, "| %s | %.3f | %.3f | %+.3f ± %.3f | %+.2f | [%.3f, %.3f] |\n",
                label, c.mean_a, c.mean_b, c.ef2.mean, c.ef2.se, c.z, c.ci_lo, c.ci_hi)
    end
    push!(sections, String(take!(sec)))
    flush_report!(sections, rows, commit, t_start; status = "COMPLETED")
    progress_finish!(LH_PROGRESS, "completed")
end

println("Long-horizon simulation suite completed cleanly in $(round((time() - t_start)/60, digits=1)) minutes.")
end  # isempty(LH_TASK)
end  # !WORLD_ONLY
