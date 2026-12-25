# UW14 stage 1 (8.234): the four predictions fixed before the code. Run from the repository root:
#   julia --project=sim sim/battery/supply.jl cases    # 1: the rule against the best attainable in 45 one-place cases
#   julia --project=sim sim/battery/supply.jl select   # the best fixed reserves, chosen on seeds 101:104
#   julia --project=sim sim/battery/supply.jl study    # 2 to 4: 32 seeds of 1,200 months, paired
#   julia --project=sim sim/battery/supply.jl range    # other basics shares and costs of idle capacity, 8 seeds of 600 months
#   julia --project=sim sim/battery/supply.jl false    # 1b: false reports of supply, 32 seeds of 360 months, paired with honesty
using BenefutureSim, Statistics
include(joinpath(@__DIR__, "..", "test", "supply_exact.jl"))
include(joinpath(@__DIR__, "..", "test", "p99_false.jl"))

const RESULTS = joinpath(@__DIR__, "results")
# chosen by `select`: (place store, society store, place capacity, society capacity)
const BEST_FIXED = (0.5, 0.0, 0.25, 0.2)

function cases(ks = (0.01, 0.03, 0.05), name = "uw14_cases.csv")
    open(joinpath(RESULTS, name), "w") do io
        println(io, "rate,scale,idle,basics,share,gain,rule_store,rule_capacity,best_store,best_capacity")
        shares = Float64[]
        for (rate, scale) in ((0.23, 0.086), (0.3, 0.2), (0.1, 0.03)), k in ks, basics in (0.3, 0.5, 0.7, 0.81, 0.9)
            c = p99_case(; basics, rate, scale, k)
            println(io, join((rate, scale, k, basics, c.share, c.gain, c.rule..., c.best...), ","))
            c.gain > 1e-6 && push!(shares, c.share)
        end
        println("cases with something to gain ", length(shares), "; at least 90% of it in ", count(>=(0.9), shares),
                "; lowest ", minimum(shares), "; median ", median(shares))
    end
end

function select()
    seeds = 101:104
    net(f) = mean(run_supply(; seed = s, rule = :fixed, fixed = f).net for s in seeds)
    grid = [(Sc, S0, ec, es) for Sc in (0.0, 0.25, 0.5, 1.0, 1.5, 2.5) for S0 in (0.0, 0.5, 1.0)
            for ec in (0.0, 0.2, 0.3, 0.6, 1.0) for es in (0.0, 0.1, 0.2, 0.3, 0.5, 1.0)]
    coarse = argmax(net, grid)
    fine = [(Sc, S0, ec, es) for Sc in max.(coarse[1] .+ (-0.2, -0.1, 0.0, 0.2), 0) for S0 in max.(coarse[2] .+ (0.0, 0.2), 0)
            for ec in max.(coarse[3] .+ (-0.05, 0.0, 0.05), 0) for es in max.(coarse[4] .+ (-0.05, 0.0, 0.05), 0)]
    best = argmax(net, unique(fine))
    println("best coarse ", coarse, " ", net(coarse), "; best fine ", best, " ", net(best))
end

"mean and a 95% interval (Student t, 31 degrees of freedom) of one value per seed"
interval(x) = (m = mean(x); h = 2.04 * std(x) / sqrt(length(x)); (m, m - h, m + h))

function study(seeds = 1:32)
    arms = (:none, :today, :ra, :each, :fixed)
    R = Dict(a => [] for a in arms)
    path = joinpath(RESULTS, "uw14_study.csv")
    # rows already written are kept, so a stopped study resumes; delete the file after any change to the rules or the world
    done = Dict{Tuple{Symbol,Int},NamedTuple}()
    if isfile(path)
        for line in readlines(path)[2:end]
            f = split(line, ",")
            length(f) == 7 || continue
            done[(Symbol(f[1]), parse(Int, f[2]))] = NamedTuple{(:felt, :unmet, :held, :capacity, :net)}(Tuple(parse.(Float64, f[3:7])))
        end
    end
    isfile(path) || write(path, "arm,seed,felt,unmet,held,capacity,net\n")
    open(path, "a") do io
        for s in seeds, a in arms
            if !haskey(done, (a, s))
                r = run_supply(; seed = s, rule = a, fixed = BEST_FIXED)
                done[(a, s)] = (felt = r.felt, unmet = r.unmet, held = r.held, capacity = r.capacity, net = r.net)
                println(io, join((a, s, values(done[(a, s)])...), ","))
                flush(io)
            end
            push!(R[a], done[(a, s)])
        end
    end
    col(a, f) = [getfield(r, f) for r in R[a]]
    for a in arms
        println(a, " ", [f => round(mean(col(a, f)), sigdigits = 4) for f in (:felt, :unmet, :held, :capacity, :net)])
    end
    fall = 1 .- col(:ra, :unmet) ./ col(:today, :unmet)
    p2 = paired_effect(0.25 .* col(:today, :unmet) .- col(:ra, :unmet))
    println("2: fall in unmet-basics harm ", interval(fall), " seeds at or above 75%: ", count(>=(0.75), fall), "; beyond 75% significant ", p2)
    gain = col(:ra, :net) .- col(:none, :net)
    best = col(:fixed, :net) .- col(:none, :net)
    p3 = paired_effect(gain .- 0.95 .* best)
    println("3: share of best fixed gain ", interval(gain ./ best), " seeds at or above 95%: ", count(>=(0.95), gain ./ best), "; beyond 95% significant ", p3)
    less = col(:each, :held) .- col(:ra, :held)
    println("4: two scales hold less in ", count(>(0), less), " of ", length(less), " seeds; difference ", interval(less),
            "; with capacity ", interval(col(:each, :held) .+ col(:each, :capacity) .- col(:ra, :held) .- col(:ra, :capacity)),
            "; net two minus each ", interval(col(:ra, :net) .- col(:each, :net)), " ", paired_effect(col(:ra, :net) .- col(:each, :net)))
end

function range_()
    for basics in (0.3, 0.6, 0.81), k in (0.03, 0.2, 0.35)
        p = SupplyParams(; basics, idle_cost = k)
        x = Dict(a => [run_supply(p; seed = s, rule = a, months = 600) for s in 1:8] for a in (:none, :today, :ra, :each))
        m(a, f) = mean(getfield(r, f) for r in x[a])
        println("basics ", basics, " idle ", k, ": unmet fall against today ", 1 - m(:ra, :unmet) / m(:today, :unmet),
                "; gain over none ra ", m(:ra, :net) - m(:none, :net), " each ", m(:each, :net) - m(:none, :net),
                "; held ", m(:ra, :held), " / ", m(:each, :held), "; capacity ", m(:ra, :capacity), " / ", m(:each, :capacity))
    end
end

function false_reports(seeds = 1:32)
    path = joinpath(RESULTS, "uw14_false.csv")
    # rows already written are kept, so a stopped run resumes; delete the file after any change to the rules or the world
    done = Dict{Tuple{String,Int},NTuple{5,Float64}}()
    if isfile(path)
        for line in readlines(path)[2:end]
            f = split(line, ",")
            length(f) == 7 && (done[(String(f[1]), parse(Int, f[2]))] = Tuple(parse.(Float64, f[3:7])))
        end
    end
    isfile(path) || write(path, "arm,seed,pay,others,society,audits,charged\n")
    arms = (("honest", :none, SupplyParams()), ("under", :under, SupplyParams()), ("idle", :idle, SupplyParams()),
            ("under_unaudited", :under, SupplyParams(audit_rate = 0.0)), ("idle_unaudited", :idle, SupplyParams(audit_rate = 0.0)),
            ("under_small", :under, SupplyParams(false_share = 0.03)))
    open(path, "a") do io
        for (name, kind, p) in arms
            for s in seeds
                haskey(done, (name, s)) && continue
                x = p99_false_run(kind; seed = s, p)
                done[(name, s)] = (x.pay, x.others, x.society, sum(x.world.audits), sum(x.world.charged))
                println(io, join((name, s, done[(name, s)]...), ","))
                flush(io)
            end
            r = [done[(name, s)] for s in seeds]
            h = [done[("honest", s)] for s in seeds]
            d(k) = [r[i][k] - h[i][k] for i in eachindex(r)]
            println(name, ": pay ", interval(d(1)), "; others' harm ", interval(d(2)), "; society's reserve ", interval(d(3)),
                    " on ", mean(x[3] for x in h), "; charged ", Int(sum(x[4+1] for x in r)), " of ", Int(sum(x[4] for x in r)), " audits")
            flush(stdout)
        end
    end
end

mode = isempty(ARGS) ? "study" : ARGS[1]
mode == "cases" && (cases(); cases((0.2, 0.3, 0.35), "uw14_cases_dear.csv"))
mode == "select" && select()
mode == "study" && study()
mode == "range" && range_()
mode == "false" && false_reports()
