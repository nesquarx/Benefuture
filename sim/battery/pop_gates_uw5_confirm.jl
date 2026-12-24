# UW5: the 64-seed confirmation (design and arms in pop_gates_uw5.jl). Arms: every route at 1.0 or more on some statistic at
# 8 seeds (plan, screen, teach, support, hazard; care and gov were not), with the references and the parts of `plan`.
# Usage: julia --project=sim -t 4 sim/battery/pop_gates_uw5_confirm.jl --seeds 1:64 --shard 1 --out results
include(joinpath(@__DIR__, "pop_gates_uw5.jl"))
uw5_main(vcat(ARGS, ["--arms", "nobirth,on,x_pair,x_all,o_pair,x_cost,o_free,o_noprice,o_nodraw,x_plan,o_plan,x_screen,o_screen,x_teach,o_teach,x_support,o_support,x_hazard,o_hazard"]);
         steps = 120, name = "pop_gates_uw5_confirm")
