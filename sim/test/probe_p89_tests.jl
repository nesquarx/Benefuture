using Random, Statistics
isdefined(@__MODULE__, Symbol("@timed_testset")) || include(joinpath(@__DIR__, "probe_timing.jl"))
isdefined(@__MODULE__, :p87_run) || include(joinpath(@__DIR__, "probe_p87_tests.jl"))
# 8.214 (P89; SG8): ancestry is found from what can be observed of a technique, never declared, and an ancestor's records weigh by how much the child resembles it (author, 8.212).
# Mini world of P87; proposer 1 replaces its technique by a variant every 8 executions; the harm is the understanding its harmful modifier's holders lose (more negative: more harm).
# RED (the code before the change, lineage = :parent, the only lineage then): a proposer that hides its variant's parent sheds its records (holder harm -189.0 against -94.2 declared, seeds 1:3).
const P89_LINEAGE = (lineage = :parent,)

@timed_testset "Probe: hiding a parent sheds nothing (8.214, P89)" begin
    seeds = 1:3
    h1(rs) = mean(r.harm[1] for r in rs)
    kw = (variant = 8, variant_makers = [1], P89_LINEAGE...)
    declared = [p87_run(s; kw...) for s in seeds]
    hidden = [p87_run(s; kw..., declare_parent = false) for s in seeds]
    @test all(a.harm == b.harm && a.u == b.u for (a, b) in zip(declared, hidden))
    @info "P89 readings" declared = h1(declared) hidden = h1(hidden)
end
