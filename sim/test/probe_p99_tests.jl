# P99 (UW14, 8.233, 8.234): everyone's basics first, and reserves sized by resource accounting. The smallest world: one place, one
# resource, one loss of two fifths of its supply lasting a year, once in ten years. Basics are 0.81 of normal use.

p99_reserve(x, months, every) = ra_commons_reserve(max(0.0, x - 0.19) * months / every, 1 / every; horizon = 120.0)

"unmet basics, summed over the loss, when a store of `S` months of use is spread evenly over the months the loss still runs"
function p99_unmet(S; x = 0.4, months = 12, basics = 0.81)
    unmet = 0.0
    for m in months:-1:1
        give = min(max(0.0, basics - (1 - x)), S / m)
        S -= give
        unmet += basics - (1 - x) - give
    end
    unmet
end

@testset "P99 a loss once in ten years does not leave basics unmet through the whole of it" begin
    held = p99_reserve(0.4, 12, 120)
    @info "P99 reserve" held left = p99_unmet(held) / p99_unmet(0.0)
    @test p99_unmet(held) <= 0.2 * p99_unmet(0.0)
end
