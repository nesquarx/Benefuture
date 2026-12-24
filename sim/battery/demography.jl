# Demography of the living population on the monthly clock (8.213; `docs/CALIBRATION.md`, Demography): one step is one month.
# Source: UN World Population Prospects 2024, complete life table, World, both sexes, 2023: deaths by single year of age
# among 100,000 born (ages 0 to 99, then everyone left at 100+).
# https://population.un.org/wpp/ (WPP2024_Life_Table_Complete_Medium_Both_1950-2023.csv.gz)
const WPP2024_WORLD_2023_DEATHS = [
    2727.0, 339.0, 231.0, 183.0, 153.0, 130.0, 111.0, 95.0, 82.0, 71.0,
    64.0, 60.0, 61.0, 64.0, 70.0, 79.0, 90.0, 101.0, 111.0, 119.0,
    126.0, 131.0, 134.0, 136.0, 139.0, 141.0, 143.0, 145.0, 148.0, 150.0,
    153.0, 157.0, 159.0, 163.0, 169.0, 176.0, 183.0, 193.0, 205.0, 218.0,
    231.0, 244.0, 262.0, 279.0, 297.0, 316.0, 332.0, 349.0, 368.0, 391.0,
    422.0, 457.0, 496.0, 540.0, 586.0, 635.0, 686.0, 731.0, 781.0, 838.0,
    906.0, 996.0, 1083.0, 1158.0, 1231.0, 1304.0, 1386.0, 1469.0, 1556.0, 1658.0,
    1758.0, 1861.0, 1968.0, 2067.0, 2209.0, 2304.0, 2410.0, 2555.0, 2691.0, 2798.0,
    2907.0, 3013.0, 3089.0, 3136.0, 3174.0, 3163.0, 3117.0, 3049.0, 2944.0, 2811.0,
    2632.0, 2422.0, 2197.0, 1953.0, 1692.0, 1424.0, 1169.0, 934.0, 726.0, 545.0,
    1179.0,
]

"Births per living being per month that hold the population level: one birth per lifetime, over the mean adult lifespan (replacement)."
function replacement_births(table, window::Integer, year::Integer)
    adult = [y for y in eachindex(table) if (y - 1) * year >= window]
    total = foldl(+, (table[y] for y in adult))
    total / foldl(+, (table[y] * ((y - 1) * year + (year + 1) / 2) for y in adult))
end

"""
The `pop_*` fields of the unified `:bf` world with its living population on (`(;)` when off). Maturity 18 years (UN Convention on
the Rights of the Child, article 1); lifespans and founders from the life table; births at replacement; no upfront birth escrow (8.216); research and teaching
per month from annual figures, `1 - (1 - p)^(1/12)`: research 0.05 a year, a lesson's share of the teacher's lead 0.2 a year.
"""
function pop_demography(on::Bool)
    on || return (;)
    (pop_coupling = true, pop_birth_baseline = true, pop_support = :priced,   # 8.216: no upfront birth escrow (UW3)
     pop_mixed_start = true,  # 8.218: founders below maturity start on the newborn path (UW4)
     pop_year = 12, pop_birth_window = 18 * 12,
     pop_life_table = WPP2024_WORLD_2023_DEATHS, pop_birth_per_being = replacement_births(WPP2024_WORLD_2023_DEATHS, 18 * 12, 12),
     pop_p_research = 0.0042653, pop_ε = 0.018423, pop_max_beings = 480)   # cap: four times the founders, so headcount is read uncensored
end
