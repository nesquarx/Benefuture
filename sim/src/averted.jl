# Harm averted (UW16 stage 2h; BACKPROPAGATION 8.251, 8.255, 8.256, 8.257; probe P112): whoever averts a hazard is paid by
# whoever would have answered for it. A module on its own, not wired into the whole world. The rules are Lean's
# (`BenefutureReference/Averted.lean`); this file holds only the accounts they act on. Every amount is in the one currency of
# the hazard's domain: nothing is read or written in another, nothing grows with time and no obligation moves between beings.

"""
    AvertedParams(; ...)

Governed thresholds (`sim/README.md`): `share` of the liability expected paid to the averter (below 1), `sig` the expected
harm above which a hazard is significant, `adv_share`, `adv_floor` and `audit_cost` the revealer's reward and the audit
(AdvAp's own), and `patterns`: `pattern_min` found stagings before restraint.
"""
Base.@kwdef struct AvertedParams
    share::Float64 = 0.5
    sig::Float64 = 0.1
    adv_share::Float64 = 0.1
    adv_floor::Float64 = 1.0
    audit_cost::Float64 = 1.0
end

function check(p::AvertedParams)
    check(all(x -> isfinite(x) && x >= 0, (p.share, p.sig, p.adv_share, p.adv_floor, p.audit_cost)), "averted thresholds finite and non-negative")
    check(p.share < 1, "the averter's share is below 1")
end

"A being's accounts, one entry a domain: `balance` in that domain's currency, `owed` for harm already done there."
mutable struct Account
    balance::Vector{Float64}
    owed::Vector{Float64}
end
Account(domains::Integer; balance::Real = 0.0, owed::Real = 0.0) = Account(fill(Float64(balance), domains), fill(Float64(owed), domains))

"A reward in domain `domain`: `collected` from the responsible, `upfront` and `held` of what the commons advances."
struct AvertClaim
    domain::Int
    reward::Float64
    collected::Float64
    upfront::Float64
    held::Float64
end

"""
    averted_reward(chances, harms, known, p; informed, under_duty, averter_duty, own) -> reward

The reward read from the records at `known`, the averter's first record of the hazard (Lean `averted_reward_ref`).
"""
function averted_reward(chances, harms, known::Integer, p::AvertedParams; informed::Bool = true, under_duty::Bool = false,
                        averter_duty::Bool = false, own::Real = 0.0)
    check(length(chances) == length(harms) && 1 <= known <= length(chances), "one chance and one harm a record, known among them")
    check(all(x -> 0 <= x <= 1, chances) && all(x -> isfinite(x) && x >= 0, harms) && 0 <= own <= 1, "chances and own share in [0, 1], harms non-negative")
    c, h = floatarray(collect(Float64, chances)), floatarray(collect(Float64, harms))
    @lccall(sym(:bf_averted_reward), Float64, (Ptr{Cvoid}, Ptr{Cvoid}, Csize_t, Float64, Float64, Float64, UInt8, UInt8, UInt8),
            c, h, known - 1, p.share, own, p.sig, informed, under_duty, averter_duty)
end

averted_available(balance::Real, owed::Real) = @lccall(sym(:bf_averted_available), Float64, (Float64, Float64), balance, owed)
averted_release(held::Real, staged::Bool) = @lccall(sym(:bf_averted_release), Float64, (Float64, UInt8), held, staged)
averted_charge(received::Real, reward::Real, p::AvertedParams) =
    @lccall(sym(:bf_averted_charge), Float64, (Float64, Float64, Float64, Float64, Float64), received, reward, p.adv_share, p.adv_floor, p.audit_cost)

"Take `due` from account `a` in domain `d`: standing obligations first, the rest of `due` owed; returns what `due` yielded."
function averted_take!(a::Account, d::Integer, due::Real)
    bal, owed = a.balance[d], a.owed[d]
    paid = accident_split(due, averted_available(bal, owed))[1]
    a.balance[d] = @lccall(sym(:bf_averted_balance), Float64, (Float64, Float64, Float64), bal, owed, due)
    a.owed[d] = @lccall(sym(:bf_averted_owed), Float64, (Float64, Float64, Float64), bal, owed, due)
    paid
end

"""
    avert!(averter, responsible, commons; domain, chances, harms, known, p, informed, under_duty, averter_duty, own, credence) -> AvertClaim

Pay for a hazard averted. The responsible pays what it has beyond its standing obligations and owes the rest; the commons
advances that rest (`commons[domain]` is what it has spent), `credence` of it now and the rest held until the hazard's causes
are examined (`escrow_split`).
"""
function avert!(averter::Account, responsible::Account, commons::Vector{Float64}; domain::Integer, chances, harms, known::Integer,
                p::AvertedParams = AvertedParams(), credence::Real = 0.5, kw...)
    check(p)
    reward = averted_reward(chances, harms, known, p; kw...)
    reward > 0 || return AvertClaim(domain, 0.0, 0.0, 0.0, 0.0)
    collected = averted_take!(responsible, domain, reward)
    upfront, held = escrow_split(accident_split(reward, collected)[2], credence)
    averter.balance[domain] += collected + upfront
    commons[domain] += upfront
    AvertClaim(domain, reward, collected, upfront, held)
end

"""
    examine!(claim, averter, responsible, commons; staged, p) -> (released, charge, revealer)

The hazard's causes examined (`staged`: a staging was established). Not staged, the held part is paid. Staged, it is not, the
averter returns what it received and is charged the revealer's reward and the audit (`averted_charge`), which the commons pays
at once and recovers from the charge: first what it advanced, then the revealer and the audit, then what the responsible paid,
which goes back to it. What the averter cannot pay it owes; the responsible's obligation for the advance falls only by what
was held and what came back.
"""
function examine!(c::AvertClaim, averter::Account, responsible::Account, commons::Vector{Float64}; staged::Bool, p::AvertedParams = AvertedParams())
    d = c.domain
    released = averted_release(c.held, staged)
    averter.balance[d] += released
    commons[d] += released
    examined = staged || c.held + c.upfront > 0
    examined && (commons[d] += p.audit_cost)
    staged || return (released = released, charge = 0.0, revealer = 0.0)
    revealer = advap_reward(c.reward, 0.0; share = p.adv_share, floor = p.adv_floor)
    commons[d] += revealer
    charge = averted_charge(c.collected + c.upfront, c.reward, p)
    paid = averted_take!(averter, d, charge)
    back = @lccall(sym(:bf_averted_commons_back), Float64, (Float64, Float64, Float64, Float64), paid, c.upfront, revealer, p.audit_cost)
    commons[d] -= back
    responsible.balance[d] += @lccall(sym(:bf_averted_responsible_back), Float64, (Float64, Float64, Float64, Float64, Float64),
                                      paid, c.upfront, revealer, p.audit_cost, c.collected)
    responsible.owed[d] = @lccall(sym(:bf_averted_cancel), Float64, (Float64, Float64, Float64, Float64), responsible.owed[d], c.held, paid, c.upfront)
    (released = released, charge = charge, revealer = revealer)
end

"""
    averted_justice(found, acts; credence, pattern_min, term, cap, decay) -> (credence, months)

Justice beyond currency after `found` stagings in `acts` claims, by the existing rules: staging is a crime (`is_crime`), its
record lowers the escrow credence (`sanction_escrow_credence`), and from the `pattern_min`-th finding a panel bars the being's
acts in the domain for a term that grows with each (`rehabilitate_restraint`, as the whole world sets it).
"""
function averted_justice(found::Integer, acts::Integer; credence::Real = 0.5, pattern_min::Integer = 3, term::Integer = 6,
                         cap::Integer = 60, decay::Real = 0.7)
    check(0 <= found <= acts && 0 < term <= cap, "found among the acts, a term within its cap")
    (found > 0 && is_crime(true, true, false)) || return (credence = Float64(credence), months = 0)
    held = sanction_escrow_credence(credence, found / acts, found, found, pattern_min)
    found < pattern_min && return (credence = held, months = 0)
    share = rehabilitate_restraint(1.0, found, pattern_min; decay, min_share = term / cap)
    (credence = held, months = min(cap, ceil(Int, term / share - 1e-9)))
end
