# 50-year (600-month) REAL-SQ v2 paired battery wrapper for GitHub Actions `battery.yml`.
Base.include(@__MODULE__, joinpath(@__DIR__, "real_sq_comparison.jl"))

if abspath(PROGRAM_FILE) == @__FILE__()
    real_sq_main(ARGS; default_steps = 600, default_name = "real_sq_50y")
end
