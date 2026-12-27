# Harm averted (UW16 stage 2h; BACKPROPAGATION 8.251, 8.255, 8.256, 8.257; probe P112): whoever averts a hazard is paid by
# whoever would have answered for it. A module on its own, not wired into the whole world. The rules are Lean's
# (`averted_reward_ref` and the existing ones it names in `BenefutureReference/Averted.lean`); this file holds only the accounts they
# act on. Every amount is in the one currency of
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

"""
A being's accounts: one signed balance a domain, in that domain's currency. Below zero it is what the being owes for harm
done there (8.259): whatever it is paid there lowers that first, by addition.
"""
mutable struct Account
    balance::Vector{Float64}
end
Account(domains::Integer; balance::Real = 0.0) = Account(fill(Float64(balance), domains))

"What the being can spend in domain `d`: its balance above zero."
spendable(a::Account, d::Integer = 1) = max(a.balance[d], 0.0)

"""
A reward in domain `domain`: `collected` from the responsible's positive balance, and the `advance` of the commons, paid
`upfront` and `held`.
"""
struct AvertClaim
    domain::Int
    reward::Float64
    collected::Float64
    advance::Float64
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

"""
    avert!(averter, responsible, commons; domain, chances, harms, known, p, informed, under_duty, averter_duty, own, credence) -> AvertClaim

Pay for a hazard averted. The whole reward is taken from the responsible's balance, which may go below zero; what its
positive balance does not cover the commons advances (`commons[domain]` is what it has spent), `credence` of it now and the
rest held until the hazard's causes are examined (`escrow_split`).
"""
function avert!(averter::Account, responsible::Account, commons::Vector{Float64}; domain::Integer, chances, harms, known::Integer,
                p::AvertedParams = AvertedParams(), credence::Real = 0.5, kw...)
    check(p)
    reward = averted_reward(chances, harms, known, p; kw...)
    reward > 0 || return AvertClaim(domain, 0.0, 0.0, 0.0, 0.0, 0.0)
    collected, advance = accident_split(reward, spendable(responsible, domain))
    responsible.balance[domain] -= reward
    upfront, held = escrow_split(advance, credence)
    averter.balance[domain] += collected + upfront
    commons[domain] += upfront
    AvertClaim(domain, reward, collected, advance, upfront, held)
end

"""
    examine!(claim, averter, responsible, commons; staged, p, revealer, revealer_part, part_traced) -> (charge, revealer)

The hazard's causes examined (`staged`: a staging was established). The escrow settles at the advance, or at nothing when
staged (`settlement`: the upfront is clawed back). Staged, the averter is also charged what it was paid by the responsible,
the revealer's reward and the audit (`caught_charge`), all taken from its balance. The commons pays the revealer
(`advap_reward`) and the audit at once. A revealer that took part in the staging and is traced (`part_traced`) pays its own
share `revealer_part` of the hazard itself (`cause_settlement`); untraced it is paid like any other.

What the averter's positive balance covers goes back: first to the commons (the upfront, the revealer, the audit), then to the
responsible (what it paid). The responsible is also credited what was held and never paid; what the commons advanced and did
not get back stays below zero on its own balance. Nothing moves to another being.
"""
function examine!(c::AvertClaim, averter::Account, responsible::Account, commons::Vector{Float64}; staged::Bool,
                  p::AvertedParams = AvertedParams(), revealer::Union{Nothing,Account} = nothing, revealer_part::Real = 0.0,
                  part_traced::Bool = false)
    d = c.domain
    check(0 <= revealer_part <= 1, "the revealer's part is a share")
    (staged || c.advance > 0) && (commons[d] += p.audit_cost)
    settled = settlement(staged ? 0.0 : c.advance, c.upfront)     # the held part, or the upfront clawed back
    if !staged
        averter.balance[d] += settled
        commons[d] += settled
        return (charge = 0.0, revealer = 0.0)
    end
    reveal = advap_reward(c.reward, 0.0; share = p.adv_share, floor = p.adv_floor)
    part_traced && (reveal = cause_settlement(1.0 - revealer_part, reveal, 0.0))
    revealer === nothing || (revealer.balance[d] += reveal)
    commons[d] += reveal
    charge = -settled + caught_charge(c.collected, reveal, p.audit_cost)
    paid = accident_split(charge, spendable(averter, d))[1]
    averter.balance[d] -= charge
    back = accident_split(paid, c.upfront + reveal + p.audit_cost)[1]
    commons[d] -= back
    responsible.balance[d] += c.held + accident_split(back, c.upfront)[1] + accident_split(paid - back, c.collected)[1]
    (charge = charge, revealer = reveal)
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
