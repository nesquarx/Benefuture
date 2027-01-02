# Coupled economy and governance (L3.2; L113 BfDm, L114 LqdBfDm, L158 SigThGv, L74 Goal).
#
# Steps an M3c economy in epochs of `epoch` steps. At each epoch end:
# (a) governance decides on the economy's governed thresholds through the existing M4 path
#     (SigThGv perturbation candidates) with voters weighted by their reputation from the
#     economy's records so far (`voting_weight`, `relative_reputation`, `accumulate_capped`,
#     `audited_out`), and the adopted thresholds apply to the next epoch;
# (b) when `coupled = true`, each decision resolves by the economy's measured outcome over the
#     next epoch (`success_pattern`) and feeds voters' records (`vote_reputation`) and candidate
#     evaluation (`select_candidate`); when `coupled = false` (uncoupled), governance never sees
#     the economy's measured outcomes, so a harmful threshold candidate on offer cannot be
#     rejected by outcomes.

# using Random, Statistics provided selectively by BenefutureSim

const COUPLED_GOV_FIELDS = [1, 2, 3, 6, 7, 8]

function _with_param_vector(t::ToyParams, v::AbstractVector{<:Real})
    ToyParams(n = t.n, steps = t.steps, plans = t.plans, q = t.q, th = t.th, touch = t.touch,
              shift = t.shift, spread = t.spread,
              gp = (α = v[1], β = v[2], γ = v[3], λ = v[8], qp = v[6], qm = v[7]))
end

function _with_econ_epoch(p::M3cParams, pv::AbstractVector{<:Real}, epoch_steps::Integer;
                          threshold::Union{Nothing,Real} = nothing,
                          track_window::Union{Nothing,Integer} = nothing,
                          init_steps::Integer = p.init_steps,
                          step_offset::Integer = 0)
    t = _with_param_vector(p.toy, pv)
    t_ep = ToyParams(n = t.n, steps = epoch_steps, plans = t.plans, q = t.q, th = t.th,
                     touch = t.touch, shift = t.shift, spread = t.spread, gp = t.gp)
    th = threshold === nothing ? p.threshold : Float64(threshold)
    tw = track_window === nothing ? p.track_window : Int(track_window)
    ep_events = Shock[]
    for ev in p.events
        ev_end = ev.step + max(1, ev.duration) - 1
        if ev.step <= step_offset + epoch_steps && ev_end >= step_offset + 1
            s0 = max(1, ev.step - step_offset)
            dur = ev.duration == 0 ? 0 : (min(ev_end, step_offset + epoch_steps) - max(ev.step, step_offset + 1) + 1)
            push!(ep_events, shock(ev.kind; step = s0, duration = dur, size = ev.size, share = ev.share, target = ev.target))
        end
    end
    # Copy every field, overriding these five: positional lists break whenever M3cParams gains a field.
    over = Dict{Symbol,Any}(:toy => t_ep, :threshold => th, :track_window => tw, :init_steps => Int(init_steps), :events => ep_events)
    M3cParams((get(over, f, getfield(p, f)) for f in fieldnames(M3cParams))...)
end

# The adoption vote's own M5 call: one decision in domain `k` on the economy's reputation, over a given truth.
function _with_m5_vote(gp::M5Params, rep::AbstractMatrix{<:Real}, k::Int; base_shares = gp.base_shares)
    over = Dict{Symbol,Any}(:reputation => Float64.(rep), :decisions => 1, :domains => [k], :base_shares => base_shares, :culture_di_n => false)
    M5Params((get(over, f, getfield(gp, f)) for f in fieldnames(M5Params))...)
end

"Each voter's skill with its person's understanding at that month as a factor (8.261, `actor_scale`)."
function _with_skills(gp::M5Params, scale::Vector{Float64})
    check(length(scale) == size(gp.skills, 1), "one scale a voter")
    M5Params((f === :skills ? gp.skills .* scale : getfield(gp, f) for f in fieldnames(M5Params))...)
end

function _with_m5_rep_dec(gp::M5Params, rep::AbstractMatrix{<:Real}, dec::Int; base_shares = gp.base_shares)
    over = Dict{Symbol,Any}(:reputation => Float64.(rep), :decisions => dec, :base_shares => base_shares)
    M5Params((get(over, f, getfield(gp, f)) for f in fieldnames(M5Params))...)
end

"""
    run_coupled(econ, gov; seed, epoch = 25, coupled = true, candidate_pv = nothing, candidate_threshold = nothing, candidate_track_window = nothing, continuous = false, ..., loud = econ.loud) -> NamedTuple

Step the M3c economy `econ` in epochs of `epoch` steps (default 25), coupled to M5 liquid-democracy
governance (`gov`, an `M5Params` or a builder `tr -> M5Params`). At each epoch end:
(a) governance decides on the economy's governed thresholds through the M4 path (`perturb`,
    `admissible`) with voters weighted by their reputation from the economy's records so far
    (`voting_weight`, `relative_reputation`, `accumulate_capped`, `audited_out`), and the adopted
    thresholds apply to the next epoch;
(b) when `coupled = true`, each decision resolves by the economy's measured outcome over the next
    epoch (`success_pattern`), feeding voters' records (`vote_reputation`) and rejecting candidates
    whose measured outcome degrades the floors (`select_candidate`). When `coupled = false`,
    governance never observes the economy's outcomes.

Candidates that attempt to lower the accuracy eligibility bar below `econ.threshold` violate the
upward-only bar ratchet (8.84): the bar-lowering move is refused loudly at proposal (recorded in
`degraded`, warned if `loud = true`) and clamped to the incumbent bar rather than silently ignored.
"""
function run_coupled(econ::M3cParams, @nospecialize(gov); seed::Integer, epoch::Integer = 25,
                     coupled::Bool = true,
                     candidate_pv::Union{Nothing,AbstractVector{<:Real}} = nothing,
                     candidate_threshold::Union{Nothing,Real} = nothing,
                     candidate_track_window::Union{Nothing,Integer} = nothing,
                     m5_decisions::Integer = 0, continuous::Bool = false,
                     candidate_merit::Union{Nothing,Real} = nothing,
                     candidate_prediction::Union{Nothing,Real} = nothing, candidate_eta::Integer = 1,
                     candidate_confidence::Real = 0.0, eta_grace::Integer = 0,
                     candidate_vs_incumbent::Bool = false,
                     shadow::Bool = false,
                     incumbent_pv::Union{Nothing,AbstractVector{<:Real}} = nothing,
                     add_rule_epoch::Integer = 0,
                     unified::Union{Bool,UnifiedParams} = false,
                     loud::Bool = econ.loud)
    check(epoch >= 1 && econ.toy.steps >= epoch, "epoch must be positive and within total steps")
    check(m5_decisions >= 0 && add_rule_epoch >= 0, "m5_decisions and add_rule_epoch must be non-negative")
    check(candidate_eta >= 1 && eta_grace >= 0 && candidate_confidence >= 0, "eta at least 1, grace and confidence band non-negative")
    check(!shadow || continuous, "shadow requires continuous = true")
    # Predict - measure - adapt (8.134, continuous mode): the candidate states a predicted change in floor_u + floor_h over its
    # horizon, an ETA (epochs), a confidence band and an ETA grace; it is judged at ETA + grace, over the whole window since adoption.
    pm = continuous && candidate_prediction !== nothing
    auto_pm = continuous && econ.predict_thresholds && !pm
    auto_pred, auto_conf = Ref(0.0), Ref(1.0)
    check(!candidate_vs_incumbent || pm, "candidate_vs_incumbent needs continuous = true and a candidate_prediction")
    cvi = candidate_vs_incumbent   # prediction is per epoch and judged against the incumbent's record (8.134 refinement)
    prediction_record = NamedTuple[]   # each resolved prediction: (epoch, predicted, measured, on_track)
    adopt_ep = 0       # epoch boundary at which the held candidate was adopted
    kept = false       # the candidate was judged on track and stays adopted
    shadow_pending = Ref{Any}(nothing)
    shadow_promoted = false
    live_history = NamedTuple[]
    n_epochs = econ.toy.steps ÷ epoch
    check(n_epochs >= 1, "at least one epoch required")
    m5_trace = Float64[]
    src_rec = nothing
    base_dec = m5_decisions ÷ n_epochs
    rem_dec = m5_decisions % n_epochs

    # Unified world (phase A, 8.174): one trust network drives the voters' contacts, the rumour, the claims, the adoption vote and
    # the economy's hazard inputs; clusters are read from the interaction it measured (`unified_record!`).
    U = unified === false ? nothing : unified_setup(econ, unified === true ? UnifiedParams() : unified, n_epochs; seed = seed)
    U === nothing || (econ = U.econ)
    na = length(econ.agents)
    nd = count(econ.known)
    grng = det_rng(seed, :coupled_gov)
    arng = det_rng(seed, :coupled_ability)
    crng = det_rng(seed, :coupled_choice)

    pv_inc = incumbent_pv === nothing ? bootstrap_params() : collect(Float64, incumbent_pv)
    pv_cur = copy(pv_inc)
    th_inc = econ.threshold
    th_cur = th_inc
    tw_inc = econ.track_window
    tw_cur = tw_inc
    degraded = Dict{String,NamedTuple{(:first, :last, :count),Tuple{Int,Int,Int}}}()
    function degrade!(mechanism, substitute, reason, at::Int)
        k = "$mechanism → $substitute ($reason)"
        d = get(degraded, k, nothing)
        if d === nothing
            degraded[k] = (first = at, last = at, count = 1)
            loud && @warn "Degraded at epoch $at: $k"
        else
            degraded[k] = (first = d.first, last = at, count = d.count + 1)
        end
    end
    cand_th_raw = candidate_threshold === nothing ? th_inc : Float64(candidate_threshold)
    th_lowered = candidate_threshold !== nothing && cand_th_raw < th_inc
    if th_lowered
        degrade!("candidate threshold $cand_th_raw", "kept $th_inc",
                 "eligibility bar only rises (8.84): bar-lowering proposal refused", 0)
    end

    # Accumulate continuous floor/median/peak trajectories across epochs.
    s0 = toy_state(econ.toy, Xoshiro(seed))
    floor_u = [floor_quantile(s0.u, econ.toy.q)]
    floor_h = [floor_quantile(s0.h, econ.toy.q)]
    median_u = [median(s0.u)]
    median_h = [median(s0.h)]
    peak_u = [maximum(s0.u)]
    worst_drop = [0.0]

    reputation = zeros(na, nd)
    record = [Bool[] for _ in 1:na, _ in 1:nd]
    params_trace = [copy(pv_cur)]
    thresholds_trace = [th_cur]
    track_windows_trace = [tw_cur]
    adopted_candidate = Bool[]
    epoch_outcomes = NamedTuple[]
    rejected = false
    rejected_epoch = 0
    cand_scores = Float64[]
    inc_scores = Float64[]

    # Pending decision from the end of epoch e-1 to be resolved by epoch e's measured outcome.
    pending_vote = nothing

    prev_rel = zeros(na, nd)
    cur_base_share = ones(na)
    cur_fork_family = collect(1:na)
    vote_base_total = Float64[]; vote_epochs = Int[]   # one entry per epoch whose vote ran (warm-up epochs hold none)
    max_del_trace = Float64[]
    cul_state = nothing; cul_last = nothing; cul_triggers_total = 0; last_ep_art = nothing
    # One epoch's governance: resolve the pending decision by the measured outcome `sp`, then decide the next thresholds.
    function govern_epoch!(ep, tr_ep, sp, win_change = nothing)
        push!(epoch_outcomes, sp)
        outcome_val = sp.floor_u + sp.floor_h
        roster = hasproperty(tr_ep, :actor_person) && tr_ep.actor_person.roster
        hasproperty(tr_ep, :base_share) && (cur_base_share .= tr_ep.base_share)
        hasproperty(tr_ep, :fork_family) && (cur_fork_family .= tr_ep.fork_family)
        hasproperty(tr_ep, :art) && (last_ep_art = tr_ep.art)

        # Accumulate economy reputation from the epoch's records, decayed across epochs.
        rate_g = decay_rate_for(1.0; λpos = econ.λpos, λneg = econ.λneg)
        if continuous   # one economy: add what its (already decayed) relevance gained since the last epoch
            rel_now = tr_ep.relevance_leaf[:, 1:nd]
            gain = rel_now .- reputation_decay.(prev_rel, Float64(epoch); rate = rate_g)
            reputation .= reputation_decay.(reputation, Float64(epoch); rate = rate_g) .+ gain
            prev_rel .= rel_now
        else
            reputation .= reputation_decay.(reputation, Float64(epoch); rate = rate_g) .+ tr_ep.relevance_leaf[:, 1:nd]
        end

        # Build M5 parameters for this epoch using the accumulated economy reputation.
        gp = gov isa M5Params ? gov : gov(tr_ep)
        hasproperty(tr_ep, :actor_scale) && (gp = _with_skills(gp, tr_ep.actor_scale))   # voting skill follows the person (8.261)
        U === nothing || (gp = unified_gp(U, gp); unified_record!(U, ep, reputation, tr_ep);
                              U.epochs[end].interaction > 0 || degrade!("emergent clusters", "one cluster", "no interaction measured yet (no source had a record to be heard)", ep))

        ep_start = (ep - 1) * epoch + 1
        ep_end = ep * epoch
        if any(e -> e.kind == :freeze_governance && e.step <= ep_end && ep_start <= e.step + max(1, e.duration) - 1, econ.events)
            degrade!("governance", "frozen", "progressive removal: governance frozen", ep)
            push!(adopted_candidate, shadow_promoted && kept)
            push!(params_trace, copy(pv_cur)); push!(thresholds_trace, th_cur); push!(track_windows_trace, tw_cur)
            pending_vote = nothing
            return
        end

        # 8.136: evaluate a pending shadow candidate once its ETA (+ grace) resolves while incumbent stayed live.
        if shadow && shadow_pending[] !== nothing
            coupled && pending_vote !== nothing && !pending_vote.chose_cand && push!(inc_scores, outcome_val)
            pend = shadow_pending[]
            if !resolution_due(ep - pend.start_ep, candidate_eta, eta_grace)
                pv_cur = copy(pend.pv_inc); th_cur = pend.th_inc; tw_cur = pend.tw_inc
                push!(adopted_candidate, false)
                push!(params_trace, copy(pv_cur)); push!(thresholds_trace, th_cur); push!(track_windows_trace, tw_cur)
                pending_vote = nothing
                return
            end
            t_b = econ.toy
            econ_sh = M3cParams((f === :toy ? ToyParams(n = t_b.n, steps = ep * epoch, plans = t_b.plans, q = t_b.q, th = t_b.th,
                                                        touch = t_b.touch, shift = t_b.shift, spread = t_b.spread, gp = t_b.gp) :
                                 f === :privilege_log ? nothing : getfield(econ, f) for f in fieldnames(M3cParams))...)
            hist_snap = copy(live_history)
            sh_tr = run_m3c(econ_sh; seed = seed, governor_every = epoch, governor = (st, _) -> begin
                ke = st ÷ epoch
                ke < pend.start_ep ? hist_snap[ke] : pend.cand
            end)
            win_sh = success_pattern(sh_tr; from = pend.start_ep * epoch + 1)
            sh_win = win_sh.floor_u + win_sh.floor_h
            ov_sh = cvi ? sh_win / (ep - pend.start_ep) : sh_win
            floors_held = pm ? prediction_on_track(ov_sh, candidate_prediction, candidate_confidence) :
                               (win_sh.floor_u >= -1e-9 && win_sh.floor_h >= -1e-9)
            pm && push!(prediction_record, (epoch = ep, predicted = Float64(candidate_prediction), measured = Float64(ov_sh), on_track = floors_held))
            sd = [((sh_tr.floor_u[t + 1] - sh_tr.floor_u[t]) + (sh_tr.floor_h[t + 1] - sh_tr.floor_h[t])) -
                  ((tr_ep.floor_u[t + 1] - tr_ep.floor_u[t]) + (tr_ep.floor_h[t + 1] - tr_ep.floor_h[t]))
                  for t in (pend.start_ep * epoch + 1):(ep * epoch)]
            se = length(sd) >= 2 ? std(sd) / sqrt(length(sd)) : 0.0
            beats_inc = !coupled || (length(sd) >= 1 && (se <= 0.0 ? mean(sd) > 0.0 : select_candidate([0.0, mean(sd)], [0.0, se]; z = econ.gov_z) == 2))
            if floors_held && beats_inc
                shadow_promoted = true
                pv_cur = copy(pend.cand.pv); th_cur = pend.cand.threshold; tw_cur = pend.cand.track_window
                pv_inc = copy(pv_cur); th_inc = th_cur; tw_inc = tw_cur
                adopt_ep = ep; kept = true
                push!(adopted_candidate, true)
            else
                rejected = true
                rejected_epoch == 0 && (rejected_epoch = ep)
                pv_cur = copy(pend.pv_inc); th_cur = pend.th_inc; tw_cur = pend.tw_inc
                push!(adopted_candidate, false)
            end
            shadow_pending[] = nothing
            pending_vote = nothing
            push!(params_trace, copy(pv_cur)); push!(thresholds_trace, th_cur); push!(track_windows_trace, tw_cur)
            return
        end

        # 8.136: an explicit candidate already promoted from shadow stays live (do not re-test cand == inc).
        if shadow && kept && (candidate_pv !== nothing || candidate_threshold !== nothing || candidate_track_window !== nothing)
            push!(adopted_candidate, true)
            push!(params_trace, copy(pv_cur)); push!(thresholds_trace, th_cur); push!(track_windows_trace, tw_cur)
            return
        end

        # 8.134: a held candidate is neither resolved nor replaced before its ETA (plus grace); once kept, it stays adopted.
        if pm && pending_vote !== nothing && pending_vote.chose_cand && (kept || !resolution_due(ep - adopt_ep, candidate_eta, eta_grace))
            push!(adopted_candidate, true)
            push!(params_trace, copy(pv_cur)); push!(thresholds_trace, th_cur); push!(track_windows_trace, tw_cur)
            return
        end

        # (b) Resolve the previous epoch's governance decision by the economy's measured outcome.
        if coupled && pending_vote !== nothing
            # A candidate succeeds only if the economy's floors did not fall and it did not underperform the incumbent.
            floors_held = sp.floor_u >= -1e-9 && sp.floor_h >= -1e-9 && outcome_val >= (isempty(inc_scores) ? 0.0 : mean(inc_scores) - 0.5)
            if pm && pending_vote.chose_cand   # judged against its own prediction over the window since adoption
                outcome_val = cvi ? win_change / (ep - adopt_ep) : win_change   # per epoch when judged against the incumbent
                floors_held = prediction_on_track(outcome_val, candidate_prediction, candidate_confidence)
                kept = floors_held
                push!(prediction_record, (epoch = ep, predicted = Float64(candidate_prediction), measured = Float64(outcome_val), on_track = floors_held))
            elseif auto_pm && pending_vote.chose_cand   # S16 (8.134): automatic perturbation judged against its own prediction
                floors_held = sp.floor_u >= -1e-9 && sp.floor_h >= -1e-9 && prediction_on_track(outcome_val, auto_pred[], auto_conf[])
                push!(prediction_record, (epoch = ep, predicted = auto_pred[], measured = Float64(outcome_val), on_track = floors_held))
            end
            if pending_vote.chose_cand
                push!(cand_scores, outcome_val)
            else
                push!(inc_scores, outcome_val)
            end
            right_side = floors_held ? 1.0 : -1.0
            scale_k = max(sum(max.(reputation[:, pending_vote.k], 0.0)) / na, 1e-6)
            for i in 1:na
                pending_vote.delegated[i] && continue
                roster && pending_vote.held[i] == 0 && continue   # no vote cast, none recorded (a slot not yet filled, 8.261)
                right_i = pending_vote.votes[i] == right_side
                reputation[i, pending_vote.k] += vote_reputation(right_i, gp.vote_value, scale_k, na, pending_vote.held[i], pending_vote.total)
                push!(record[i, pending_vote.k], right_i)
                length(record[i, pending_vote.k]) > max(gp.audit_window, 1) && popfirst!(record[i, pending_vote.k])
            end
            # If the candidate degraded the floors or failed `select_candidate` against the incumbent, reject it.
            if (pm || auto_pm) && pending_vote.chose_cand && !floors_held
                rejected = true
                rejected_epoch == 0 && (rejected_epoch = ep)
                pv_cur = copy(pv_inc); th_cur = th_inc; tw_cur = tw_inc
            elseif pending_vote.chose_cand && !floors_held
                ms = [isempty(inc_scores) ? 1.0 : mean(inc_scores), mean(cand_scores)]
                ses = [length(inc_scores) < 2 ? 0.1 : std(inc_scores) / sqrt(length(inc_scores)),
                       length(cand_scores) < 2 ? 0.1 : std(cand_scores) / sqrt(length(cand_scores))]
                if select_candidate(ms, ses; z = econ.gov_z) == 1
                    rejected = true
                    rejected_epoch == 0 && (rejected_epoch = ep)
                    pv_cur = copy(pv_inc)
                    th_cur = th_inc
                    tw_cur = tw_inc
                end
            end
        else
            push!(inc_scores, outcome_val)
        end

        # Keep governance from proposing/adopting while the economy is still in score-only warm-up (`init_steps` or `!converged`; 8.136).
        if continuous && (econ.converge_init ? !tr_ep.converged : ep * epoch < econ.init_steps)
            pv_cur = copy(pv_inc); th_cur = th_inc; tw_cur = tw_inc
            push!(adopted_candidate, false)
            push!(params_trace, copy(pv_cur)); push!(thresholds_trace, th_cur); push!(track_windows_trace, tw_cur)
            pending_vote = nothing
            return
        end

        # (a) At epoch end, governance decides on the next epoch's governed thresholds.
        k = gp.domains[rand(grng, 1:length(gp.domains))]
        rep_k = max.(reputation[:, k], 0.0)
        if sum(rep_k) <= 0
            rep_k .= 1.0
        end
        expertise = gp.relative_expertise ? relative_reputation(rep_k) : rep_k
        has_forks = any(!=(1.0), cur_base_share)
        push!(vote_base_total, has_forks ? sum(cur_base_share) : Float64(na)); push!(vote_epochs, ep)
        w = [begin
            b_i = has_forks ? (cur_base_share[i] == 0.0 ? 0.0 : base_vote(gp.base, 1.0, true; fork_share = cur_base_share[i])) : gp.base
            if has_forks && cur_base_share[i] == 0.0
                0.0
            elseif gp.weight_synergy
                voting_weight_sy(b_i, gp.expertise_weight, (1.0,), (expertise[i],), gp.impact_weight, gp.focus[i, k];
                                 discount = gp.posthoc_discount, optional_below = gp.optional_below, need_optional = false)[1]
            else
                voting_weight(b_i, gp.expertise_weight, [1.0], [expertise[i]], gp.impact_weight, gp.focus[i, k];
                              optional_below = gp.optional_below)[1]
            end
        end for i in 1:na]
        U === nothing || (w = unified_vote_scale(U, w))   # phase C: economy-mapped newcomers and sybils vote at their identity's ballot weight
        total = sum(w)
        held = copy(w)
        delegated, received = falses(na), falses(na)
        out_of_audit(j, dom) = gp.audit_window > 0 && audited_out(count(record[j, dom]), length(record[j, dom]);
                                                                  min_records = gp.audit_min_records, threshold = gp.audit_threshold)
        for i in randperm(grng, na)
            (received[i] || gp.focus[i, k] >= gp.impact_threshold || (has_forks && cur_base_share[i] == 0.0) || rand(grng) >= gp.p_delegate) && continue
            for j in sortperm(rep_k; rev = true)
                (j == i || delegated[j] || rep_k[j] <= rep_k[i] || (has_forks && cur_base_share[j] == 0.0) || out_of_audit(j, k)) && continue
                after = accumulate_capped(gp.cap * total, held[j], [w[i]])
                if after > held[j]
                    held[j] = after; held[i] -= w[i]; delegated[i] = true; received[j] = true
                    break
                end
            end
        end
        push!(max_del_trace, maximum(held) / max(total, 1e-12))

        # Form the perturbation candidate through M4 (`perturb`).
        cand_active = add_rule_epoch <= 0 || ep >= add_rule_epoch
        cand_pv = if cand_active && candidate_pv !== nothing
            perturb(pv_inc, candidate_pv, COUPLED_GOV_FIELDS; δ = max(econ.gov_δ, maximum(abs.(candidate_pv .- pv_inc))))
        else
            c = copy(pv_cur)
            for f in COUPLED_GOV_FIELDS
                c[f] += econ.gov_δ * (2 * rand(grng) - 1)
            end
            perturb(pv_cur, c, COUPLED_GOV_FIELDS; δ = econ.gov_δ)
        end
        cand_th = cand_active && candidate_threshold !== nothing ? max(th_cur, Float64(candidate_threshold)) : th_inc
        cand_tw = cand_active && candidate_track_window !== nothing ? Int(candidate_track_window) : tw_inc

        # Voters receive noisy signals; once coupled outcome evidence shows the candidate failed, voters' signals reflect that record.
        caps = ability_caps(arng, max.(gp.skills, 0.0); base = gp.signal_σ, gain = gp.skill_gain, spread = gp.ability_spread)
        has_offer = cand_active && (candidate_pv !== nothing || (candidate_threshold !== nothing && !th_lowered) || candidate_track_window !== nothing)
        prior_signal = if coupled && rejected
            -2.0
        elseif has_offer
            1.0
        else
            0.0
        end
        # What honest voters' readings centre on: the candidate's merit where the world states it (a harmful one is below 0),
        # else the offer's face value. With `gp.ih_vote` the readings pass through M5's deliberation (IH: sources weighed by
        # their live records, tags counted once, the tag audit), so colluders' republished readings meet record weights.
        read_truth = candidate_merit !== nothing && has_offer && !(coupled && rejected) ? Float64(candidate_merit) : prior_signal
        readings = nothing
        if gp.ih_vote && gp.deliberation
            rep_v = max.(reputation, 0.0)
            sum(rep_v) <= 0 && (rep_v = fill(1e-3, size(rep_v)))
            vote_run = run_m5(_with_m5_vote(gp, rep_v, k; base_shares = has_forks ? cur_base_share : gp.base_shares); seed = stream_int_seed(seed, :coupled_vote, ep),
                              records = src_rec, truths = [read_truth])
            U === nothing || unified_hear!(U, vote_run.heard)
            readings = vote_run.last_signal
        end
        votes = [begin
            s_i = readings === nothing ? read_truth + gp.camp_bias[i] + choice_noise(crng, caps[i, k]) : readings[i]
            U !== nothing && unified_sybil(U, i) ? (read_truth >= 0 ? -1.0 : 1.0) : (i in gp.colluders) ? 1.0 : (s_i >= 0 ? 1.0 : -1.0)
        end for i in 1:na]
        tally = sum((held[i] * votes[i] for i in 1:na if !delegated[i]); init = 0.0)
        # the identity layer's ballots (8.72): bound newcomers vote, sybils vote against the candidate's merit; only with the layer on
        if U !== nothing && U.ident !== nothing && !U.economy && cand_active
            nvoting = count(!, delegated)
            tally += identity_ballots(U.ident, read_truth, sum(held[i] for i in 1:na if !delegated[i]; init = 0.0) / max(1, nvoting),
                                      det_rng(seed, :identity_vote, ep))
        end
        chose_cand = cand_active && tally > 0 && !(coupled && rejected)
        if chose_cand && cvi   # eligible only if its predicted per-epoch outcome beats the incumbent's measured record by the significance rule
            chose_cand = length(inc_scores) >= 2 &&
                select_candidate([mean(inc_scores), Float64(candidate_prediction)], [std(inc_scores) / sqrt(length(inc_scores)), 0.0]; z = econ.gov_z) == 2
        end

        adopted_cand_live = chose_cand && !shadow
        if chose_cand && shadow
            shadow_pending[] = (start_ep = ep,
                                cand = (pv = copy(cand_pv), threshold = cand_th, track_window = cand_tw),
                                pv_inc = copy(pv_inc), th_inc = th_inc, tw_inc = tw_inc)
            pv_cur = copy(pv_inc); th_cur = th_inc; tw_cur = tw_inc
        elseif chose_cand
            adopt_ep = ep
            if auto_pm
                auto_pred[] = isempty(inc_scores) ? 0.0 : mean(inc_scores)
                auto_conf[] = length(inc_scores) >= 2 ? max(0.5, std(inc_scores)) : 1.0
            end
            pv_cur = copy(cand_pv)
            th_cur = cand_th
            tw_cur = cand_tw
        else
            pv_cur = copy(pv_inc)
            th_cur = th_inc
            tw_cur = tw_inc
        end
        push!(adopted_candidate, adopted_cand_live)
        push!(params_trace, copy(pv_cur))
        push!(thresholds_trace, th_cur)
        push!(track_windows_trace, tw_cur)
        pending_vote = (k = k, held = held, delegated = delegated, total = total, votes = votes, chose_cand = adopted_cand_live)
        if m5_decisions > 0
            dec_ep = base_dec + (ep <= rem_dec ? 1 : 0)
            if dec_ep > 0
                rep_m5 = max.(reputation, 0.0)
                if sum(rep_m5) <= 0
                    rep_m5 = fill(1e-3, size(rep_m5))
                end
                tr_m5 = run_m5(_with_m5_rep_dec(gp, rep_m5, dec_ep; base_shares = has_forks ? cur_base_share : gp.base_shares); seed = stream_int_seed(seed, :coupled_m5, ep), records = src_rec, culture_state = cul_state)
                # IH weighs sources by their records: carry them across epochs (live, decayed by their own rule), not a fresh table.
                U === nothing || unified_hear!(U, tr_m5.heard)
                gp.deliberation && gp.info_handling && (src_rec = tr_m5.records)
                if tr_m5.culture !== nothing
                    cul_state = tr_m5.culture.state
                    cul_last = tr_m5.culture
                    cul_triggers_total += tr_m5.culture.di_n_triggers
                end
                append!(m5_trace, tr_m5.final_trace)
            end
        end
    end
    if continuous
        # L3.4: one continuous economy (beings, models, balances and records carry across epochs); governance acts through
        # `run_m3c`'s governor at each epoch boundary and its thresholds apply from the next step.
        tr_all = run_m3c(econ; seed = seed, governor_every = epoch, governor = (step, snap) -> begin
            ep = step ÷ epoch
            win = pm && adopt_ep > 0 ? (w = success_pattern(snap; from = adopt_ep * epoch + 1); w.floor_u + w.floor_h) : nothing
            govern_epoch!(ep, snap, success_pattern(snap; from = max(1, step - epoch + 1)), win)
            ret = (pv = pv_cur, threshold = th_cur, track_window = tw_cur)
            U === nothing || (ret = merge(ret, unified_handover!(U)))   # phase D: scoped status bars and the fractal's settlement
            push!(live_history, (pv = copy(ret.pv), threshold = ret.threshold, track_window = ret.track_window))
            ret
        end)
        floor_u, floor_h, median_u, median_h = tr_all.floor_u, tr_all.floor_h, tr_all.median_u, tr_all.median_h
        peak_u, worst_drop = tr_all.peak_u, tr_all.worst_drop
    else
        for ep in 1:n_epochs
            ep_init = ep == 1 ? min(econ.init_steps, epoch ÷ 2) : 0
            p_ep = _with_econ_epoch(econ, pv_cur, epoch; threshold = th_cur, track_window = tw_cur,
                                    init_steps = ep_init, step_offset = (ep - 1) * epoch)
            tr_ep = run_m3c(p_ep; seed = stream_int_seed(seed, :epoch, ep))

            # Stitch step-by-step deltas onto the running state trace.
            du_fl = diff(tr_ep.floor_u)
            dh_fl = diff(tr_ep.floor_h)
            du_md = diff(tr_ep.median_u)
            dh_md = diff(tr_ep.median_h)
            du_pk = diff(tr_ep.peak_u)
            for s in 1:epoch
                push!(floor_u, floor_u[end] + du_fl[s])
                push!(floor_h, floor_h[end] + dh_fl[s])
                push!(median_u, median_u[end] + du_md[s])
                push!(median_h, median_h[end] + dh_md[s])
                push!(peak_u, peak_u[end] + du_pk[s])
                push!(worst_drop, tr_ep.worst_drop[s + 1])
            end

            sp = success_pattern(tr_ep; from = max(1, ep_init + 1))
            govern_epoch!(ep, tr_ep, sp)
        end
    end

    full_tr = (floor_u = floor_u, floor_h = floor_h, median_u = median_u, median_h = median_h,
               peak_u = peak_u, worst_drop = worst_drop)
    (floor_u = floor_u, floor_h = floor_h, median_u = median_u, median_h = median_h,
     peak_u = peak_u, worst_drop = worst_drop,
     success = success_pattern(full_tr; from = 1),
     epoch_outcomes = epoch_outcomes,
     params = params_trace,
     thresholds = thresholds_trace,
     track_windows = track_windows_trace,
     adopted_candidate = adopted_candidate,
     rejected = rejected,
     prediction_record = prediction_record,
     prediction_calibration = isempty(prediction_record) ? NaN : count(r -> r.on_track, prediction_record) / length(prediction_record),
     rejected_epoch = rejected_epoch,
     reputation = reputation,
     records = record,
     gov_trace = m5_trace,
     gov_acc = isempty(m5_trace) ? NaN : mean(m5_trace[(length(m5_trace) ÷ 2 + 1):end]),
     converged = continuous ? tr_all.converged : false,
     converge_step = continuous ? tr_all.converge_step : 0,
     legacy_executed = continuous ? tr_all.legacy_executed : 0,
     shadow_promoted = shadow_promoted,
     promotion_epoch = shadow_promoted ? adopt_ep : 0,
     promotion_time = shadow_promoted ? (add_rule_epoch > 0 ? adopt_ep - add_rule_epoch : adopt_ep) : 0,
     degraded = degraded,
     unified = U === nothing ? nothing : unified_report(U),
     base_share = copy(cur_base_share), fork_family = copy(cur_fork_family), vote_base_total = vote_base_total, vote_epochs = vote_epochs,
     max_delegate_share = max_del_trace,
     art = continuous ? tr_all.art : last_ep_art,
     pop = continuous ? tr_all.pop : nothing,
     culture = cul_last === nothing ? nothing : (monoculture_share = cul_last.monoculture_share, entropy = cul_last.entropy, mean_value = cul_last.mean_value, superior_share = cul_last.superior_share, di_n_triggers = cul_triggers_total),
     econ_trace = continuous ? tr_all : nothing)
end
