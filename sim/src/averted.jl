# Harm averted (UW16 stage 2h): STUB of the world as it is, where no rule pays for averting another's hazard.

Base.@kwdef struct AvertedParams
    share::Float64 = 0.5
    sig::Float64 = 0.1
    adv_share::Float64 = 0.1
    adv_floor::Float64 = 1.0
    audit_cost::Float64 = 1.0
end

mutable struct Account
    balance::Vector{Float64}
    owed::Vector{Float64}
end
Account(domains::Integer; balance::Real = 0.0, owed::Real = 0.0) = Account(fill(Float64(balance), domains), fill(Float64(owed), domains))

struct AvertClaim
    domain::Int
    reward::Float64
    collected::Float64
    upfront::Float64
    held::Float64
end

avert!(averter, responsible, commons; domain, kw...) = AvertClaim(domain, 0.0, 0.0, 0.0, 0.0)
examine!(claim, averter, responsible, commons; staged, p = AvertedParams()) = (released = 0.0, charge = 0.0, revealer = 0.0)
