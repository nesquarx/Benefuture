# Privilege by measured prevalence (author ruling 8.220, BACKPROPAGATION 8.228; probe P94): thin wrappers over the Lean reference
# (`BenefutureReference/Privilege.lean`) and the reading of the simulation's events. Measurement only: nothing is allocated, priced or
# chosen from it. Events and circumstances come from observed levels and records; true levels serve only to judge group floors.

function privilege_args(events, circumstances::AbstractMatrix, beings)
    n, m = size(circumstances)
    check(n == length(events) == length(beings) && n >= 1 && 1 <= m <= 12, "one event, one row of circumstances and one being per record; 1 to 12 circumstances")
    check(all(x -> x == 0 || x == 1, events) && all(x -> x == 0 || x == 1, circumstances), "events and circumstances are 0 or 1")
    check(all(b -> b >= 1, beings), "beings are positive indices")
    (floatarray(collect(Float64, events)), floatarray(traits_flat(circumstances)), floatarray(Float64[b - 1 for b in beings]), m, maximum(beings))
end

"""
    privilege(events, circumstances, beings; z = 2, tries = m, min_beings = 10) -> per circumstance
        (counted, log_ratio, t, bar, with, without, beings_with, beings_without, matched)

Each circumstance's shift of the event's prevalence among otherwise identical circumstances (Lean `privilege_ref`): `log_ratio` is the
log of the event's novelty without it over its novelty with it, positive when the circumstance makes the event commoner. `counted` when
significant at the bar for `tries` comparisons with `min_beings` beings on each side; `matched` is the share of records compared.
"""
function privilege(events, circumstances::AbstractMatrix, beings; z::Real = 2.0, tries::Real = size(circumstances, 2), min_beings::Real = 10)
    check(z >= 0 && tries >= 1 && min_beings >= 1, "z non-negative, tries and min_beings at least 1")
    ev, C, id, m, G = privilege_args(events, circumstances, beings)
    r = lean_floats(@lccall(sym(:bf_privilege), Ptr{Cvoid}, (Ptr{Cvoid}, Ptr{Cvoid}, Ptr{Cvoid}, Csize_t, Csize_t, Float64, Float64, Float64),
                            ev, C, id, m, G, z, tries, min_beings))
    [(counted = r[9j-8] > 0.5, log_ratio = r[9j-7], t = r[9j-6], bar = r[9j-5], with = r[9j-4], without = r[9j-3],
      beings_with = Int(r[9j-2]), beings_without = Int(r[9j-1]), matched = r[9j]) for j in 1:m]
end

"""
    surprise(events, circumstances, beings) -> per being (z, observed, expected, compared)

How far a being's event count is from what other beings with its full pattern of circumstances show (Lean `surprise_ref`).
"""
function surprise(events, circumstances::AbstractMatrix, beings)
    ev, C, id, m, G = privilege_args(events, circumstances, beings)
    r = lean_floats(@lccall(sym(:bf_surprise), Ptr{Cvoid}, (Ptr{Cvoid}, Ptr{Cvoid}, Ptr{Cvoid}, Csize_t, Csize_t), ev, C, id, m, G))
    [(z = r[4g-3], observed = r[4g-2], expected = r[4g-1], compared = Int(r[4g])) for g in 1:G]
end

const PRIVILEGE_EVENTS = (:u_rise, :u_fall, :h_rise, :h_fall)
const PRIVILEGE_CIRCUMSTANCES = (:trait, :rich, :low_u, :low_h, :care_deficit, :child, :older)
"circumstances that are a level themselves: a group defined by one has a lower floor by construction"
const PRIVILEGE_LEVELS = (:low_u, :low_h)

"""
    privilege_observations(log; window = 12) -> (events, C, beings, windows, du, dh)

One record per being and window from a `privilege_log` (8.228). Circumstances are read at the window's first step; an event is a change
of the observed level from the second step to the last in the top (rise) or bottom (fall) third of that window's beings.
"""
function privilege_observations(log; window::Integer = 12)
    check(window >= 3 && length(log) >= window, "a window of at least three steps, and at least one window")
    events = NamedTuple{PRIVILEGE_EVENTS}(ntuple(_ -> Float64[], 4))
    cols = [Bool[] for _ in PRIVILEGE_CIRCUMSTANCES]
    beings, windows, dus, dhs = Int[], Int[], Float64[], Float64[]
    for w in 1:(length(log) ÷ window)
        a, b, c = log[window * (w - 1) + 1], log[window * (w - 1) + 2], log[window * w]
        ids = [i for i in eachindex(a.u) if a.alive[i] && c.alive[i]]
        isempty(ids) && continue
        du, dh = c.u[ids] .- b.u[ids], c.h[ids] .- b.h[ids]
        for (up, down, d) in ((:u_rise, :u_fall, du), (:h_rise, :h_fall, dh))
            hi, lo = floor_quantile(d, 2 / 3), floor_quantile(d, 1 / 3)
            append!(events[up], Float64.(d .> hi)); append!(events[down], Float64.(d .< lo))
        end
        mu, mh = floor_quantile(a.u[ids], 0.5), floor_quantile(a.h[ids], 0.5)
        for (k, v) in enumerate((a.trait[ids], a.rich[ids], a.u[ids] .< mu, a.h[ids] .< mh, a.care_deficit[ids], a.child[ids], a.older[ids]))
            append!(cols[k], v)
        end
        append!(beings, ids); append!(windows, fill(w, length(ids))); append!(dus, du); append!(dhs, dh)
    end
    (events = events, C = NamedTuple{PRIVILEGE_CIRCUMSTANCES}(Tuple(cols)), beings = beings, windows = windows, du = dus, dh = dhs)
end

"""
    privilege_reading(obs, final_u, final_h; extra = (;), z = 2, min_beings = 10, q = 0.1)

Every circumstance of `obs` (plus `extra`, one column per record) against every event: the `readings` (one per event and circumstance that
takes both values), the handicapped `groups` of the counted ones (the side with fewer rises or more falls, identified by its value, with the
floors of the final levels over the beings who are in it in the last window) and the `gaps` (fingerprints of the counted circumstances with
more beings surprisingly short of rises, or over in falls, than chance). `final_u`, `final_h` judge floors only.
"""
function privilege_reading(obs, final_u, final_h; extra = (;), z::Real = 2.0, min_beings::Real = 10, q::Real = 0.1)
    all_cols = merge(obs.C, extra)
    names = [k for k in keys(all_cols) if 0 < count(all_cols[k]) < length(all_cols[k])]
    isempty(names) && return (names = names, readings = NamedTuple[], groups = NamedTuple[], gaps = NamedTuple[], floor_u = 0.0, floor_h = 0.0)
    C = reduce(hcat, [Float64.(all_cols[k]) for k in names])
    tries = length(names) * length(PRIVILEGE_EVENTS)
    last = findall(==(maximum(obs.windows)), obs.windows)
    fu, fh = final_u[obs.beings[last]], final_h[obs.beings[last]]
    readings, groups, gaps = NamedTuple[], NamedTuple[], NamedTuple[]
    for ev in PRIVILEGE_EVENTS
        y = obs.events[ev]
        r = privilege(y, C, obs.beings; z, tries, min_beings)
        fall = ev in (:u_fall, :h_fall)
        counted = Int[]
        for (j, name) in enumerate(names)
            push!(readings, merge((event = ev, circumstance = name), r[j]))
            r[j].counted || continue
            push!(counted, j)
            side = fall ? (r[j].log_ratio > 0) : (r[j].log_ratio < 0)     # the handicapped value of the circumstance
            in_g = [i for (i, k) in enumerate(last) if (C[k, j] > 0.5) == side]
            isempty(in_g) && continue
            push!(groups, (event = ev, circumstance = name, value = side, n = length(in_g),
                           floor_u = floor_quantile(fu[in_g], q), floor_h = floor_quantile(fh[in_g], q)))
        end
        # anomalies: beings the circumstances do not explain, grouped by the fingerprint of the counted ones
        s = surprise(y, C, obs.beings)
        codes = [x.compared == 0 ? -2.0 : (fall ? x.z : -x.z) > z ? -1.0 : 0.0 for x in s]
        key = zeros(Int, length(s))
        for k in last
            key[obs.beings[k]] = isempty(counted) ? 0 : sum(Int(C[k, j] > 0.5) << (i - 1) for (i, j) in enumerate(counted))
        end
        u = unresolved_harm(codes, key, 1 << length(counted); z)
        for (g, x) in enumerate(u)
            x.unresolved && push!(gaps, (event = ev, pattern = [names[j] => (((g - 1) >> (i - 1)) & 1 == 1) for (i, j) in enumerate(counted)],
                                         beings = x.flagged, measured = x.measured, expected = x.expected))
        end
    end
    (names = names, readings = readings, groups = groups, gaps = gaps, floor_u = floor_quantile(fu, q), floor_h = floor_quantile(fh, q))
end
