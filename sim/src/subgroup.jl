# Heterogeneous effects and the harm clause (author clarification 2026-11-26, BACKPROPAGATION 8.177 and 8.205): thin wrappers over the
# Lean reference (`BenefutureReference/Subgroup.lean`). The wrappers guard inputs and hold no rule.

"traits as a records x traits 0/1 matrix, flattened row-major for the reference"
traits_flat(T::AbstractMatrix) = vec(permutedims(Float64.(T)))

function check_effects_traits(effects, T, minGroup)
    check(size(T, 1) == length(effects) && size(T, 2) >= 1, "one row of traits per record, at least one trait")
    check(all(isfinite, effects) && all(x -> x == 0 || x == 1, T), "finite effects, binary traits")
    check(minGroup >= 2, "at least two records per side")
end

"""
    subgroup_find(effects, traits; z = 2, min_group = 20, looks = 1, active = nothing)
        -> (found, trait, t_chosen, bar, t_confirm, mean_in, mean_out, n_in, n_out)

The trait (column of the records x traits 0/1 matrix) whose split shows a significant effect difference, or none (Lean
`subgroup_find_ref`). Chosen on the even-ranked records at a bar corrected for the traits tried (and `looks` earlier rounds),
confirmed on the odd-ranked ones at `z`; `trait` is 0 when none stands.
"""
function subgroup_find(effects, traits::AbstractMatrix; z::Real = 2.0, min_group::Real = 20, looks::Real = 1, active = nothing)
    check_effects_traits(effects, traits, min_group)
    check(z >= 0 && looks >= 1, "z non-negative, looks at least 1")
    act = active === nothing ? ones(length(effects)) : Float64.(active)
    check(length(act) == length(effects), "one active flag per record")
    r = lean_floats(@lccall(sym(:bf_subgroup_find), Ptr{Cvoid}, (Ptr{Cvoid}, Ptr{Cvoid}, Ptr{Cvoid}, Csize_t, Float64, Float64, Float64),
                          floatarray(collect(Float64, effects)), floatarray(traits_flat(traits)), floatarray(act), size(traits, 2), z, min_group, looks))
    (found = r[1] > 0.5, trait = Int(r[2]), t_chosen = r[3], bar = r[4], t_confirm = r[5], mean_in = r[6], mean_out = r[7], n_in = r[8], n_out = r[9])
end

"""
    subgroup_peel(effects, traits; z = 2, min_group = 20, max_groups = 4) -> (labels, rounds)

Repeat `subgroup_find` on what is left, peeling the smaller side of each found split as a group (Lean `subgroup_peel_ref`). `labels`
are 0 for the remainder and 1, 2, ... in discovery order; `rounds[r]` is the trait of round r (negative: the trait = 0 side), 0 for none.
"""
function subgroup_peel(effects, traits::AbstractMatrix; z::Real = 2.0, min_group::Real = 20, max_groups::Integer = 4)
    check_effects_traits(effects, traits, min_group)
    check(z >= 0 && max_groups >= 1, "z non-negative, at least one round")
    r = lean_floats(@lccall(sym(:bf_subgroup_peel), Ptr{Cvoid}, (Ptr{Cvoid}, Ptr{Cvoid}, Csize_t, Float64, Float64, Csize_t),
                          floatarray(collect(Float64, effects)), floatarray(traits_flat(traits)), size(traits, 2), z, min_group, max_groups))
    n = length(effects)
    (labels = Int.(r[1:n]), rounds = Int.(r[n+1:end]))
end

"""
    group_verdict(effects, labels, groups; harm_boundary, z = 2, min_records = 20) -> (code, n, mean, se) per group

The usefulness and harm clause (Lean `group_verdict_ref`; labels 0 .. groups-1). Codes: 1 useful (mean above zero by `z` standard
errors), -1 refused (below minus `harm_boundary` by `z` standard errors), -2 under-measured (never proven safe), 0 neither shown.
"""
function group_verdict(effects, labels, groups::Integer; harm_boundary::Real, z::Real = 2.0, min_records::Real = 20)
    check(length(effects) == length(labels) && groups >= 1 && all(isfinite, effects) && all(l -> 0 <= l < groups, labels), "one label in 0 .. groups-1 per effect")
    check(harm_boundary >= 0 && z >= 0 && min_records >= 2, "non-negative boundary and z, at least two records")
    r = lean_floats(@lccall(sym(:bf_group_verdict), Ptr{Cvoid}, (Ptr{Cvoid}, Ptr{Cvoid}, Csize_t, Float64, Float64, Float64),
                          floatarray(collect(Float64, effects)), floatarray(collect(Float64, labels)), groups, harm_boundary, z, min_records))
    [(code = Int(r[4g-3]), n = Int(r[4g-2]), mean = r[4g-1], se = r[4g]) for g in 1:groups]
end

"""
    unresolved_harm(being_codes, being_group, groups; z = 2) -> (flagged, measured, expected, bar, unresolved) per group

Harm no recorded trait separates (Lean `unresolved_harm_ref`): a group with more individually refused beings than chance allows.
`being_codes` are `group_verdict` codes with each being as a group.
"""
function unresolved_harm(being_codes, being_group, groups::Integer; z::Real = 2.0)
    check(length(being_codes) == length(being_group) && groups >= 1 && all(g -> 0 <= g < groups, being_group) && z >= 0, "one group in 0 .. groups-1 per being")
    r = lean_floats(@lccall(sym(:bf_unresolved_harm), Ptr{Cvoid}, (Ptr{Cvoid}, Ptr{Cvoid}, Csize_t, Float64),
                          floatarray(collect(Float64, being_codes)), floatarray(collect(Float64, being_group)), groups, z))
    [(flagged = Int(r[5g-4]), measured = Int(r[5g-3]), expected = r[5g-2], bar = r[5g-1], unresolved = r[5g] > 0.5) for g in 1:groups]
end

"""
    clearance(verdicts, unresolved) -> codes

The final clearance per group (Lean `clearance_ref`): 1 cleared, 0 not shown, -1 refused, -2 under-measured, 3 useful but with unresolved harm.
"""
function clearance(verdicts, unresolved)
    g = length(verdicts)
    check(length(unresolved) == g && g >= 1, "one unresolved-harm entry per group")
    vflat = Float64[x for v in verdicts for x in (v.code, v.n, v.mean, v.se)]
    uflat = Float64[x for u in unresolved for x in (u.flagged, u.measured, u.expected, u.bar, u.unresolved ? 1.0 : 0.0)]
    Int.(lean_floats(@lccall(sym(:bf_clearance), Ptr{Cvoid}, (Ptr{Cvoid}, Ptr{Cvoid}, Csize_t), floatarray(vflat), floatarray(uflat), g)))
end
