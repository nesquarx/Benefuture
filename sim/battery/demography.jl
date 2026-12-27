using BenefutureSim: LearningParams, LivingSupply, DisasterParams, BodyParams, DebtParams

# Demography of the living population on the monthly clock (8.213, 8.231; `docs/CALIBRATION.md`, Demography): one step is one month.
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

# Source: UN World Population Prospects 2024, population by single year of age, World, both sexes, 1 July 2023, thousands (ages 0 to
# 99, then 100+; file WPP2024_PopulationBySingleAgeSex_Medium_1950-2023.csv.gz, column PopTotal, https://population.un.org/wpp/).
const WPP2024_WORLD_2023_AGES = [
    129244.1, 129030.8, 129676.6, 131844.3, 134232.6, 136256.7, 138149.8, 138177.0, 138052.3, 138229.6,
    138592.9, 137819.9, 136014.9, 135181.3, 134080.0, 132227.1, 130175.6, 128334.2, 126875.9, 125581.3,
    124454.0, 123764.4, 123593.8, 122466.1, 120913.9, 120375.5, 120133.5, 120039.1, 119796.5, 119477.9,
    119531.2, 120137.1, 122770.8, 123947.1, 121942.0, 120805.8, 119442.7, 116626.4, 113715.7, 110961.0,
    109775.5, 108046.0, 104884.0, 102155.4, 98928.2, 96235.6, 95055.7, 94399.3, 94158.7, 94360.2,
    93959.6, 93335.4, 92908.8, 91468.7, 89414.0, 86034.2, 83016.2, 82438.6, 81545.4, 81146.9,
    77984.6, 69666.0, 64326.3, 62817.1, 62087.1, 62269.7, 60297.1, 57747.9, 55728.4, 52610.8,
    50107.4, 47085.1, 43854.8, 40987.2, 37398.7, 34444.5, 31504.6, 27617.4, 24506.8, 22632.4,
    20921.8, 19401.6, 17867.7, 16106.2, 14328.3, 12722.5, 11132.5, 9576.6, 8079.9, 6690.6,
    5513.8, 4476.3, 3574.8, 2781.0, 2098.4, 1543.2, 1103.2, 776.0, 530.4, 349.0,
    549.8,
]

# Source: the same, Demographic Indicators, World, 2023: crude birth rate 16.327 per 1,000 (death rate 7.619, not used).
const WPP2024_WORLD_2023_BIRTH_RATE = 16.327
# Reproductive ages 15 to 49 (UN); maturity here is 18, so parents are 18 to 49 full years.
const PARENT_LAST_AGE = 49

# Source: the equivalence scale of the National Transfer Accounts, which counts what a child uses against an adult (Lee, Lee and Mason 2008,
# "Charting the Economic Life Cycle", https://pmc.ncbi.nlm.nih.gov/articles/PMC4551437/, after Deaton 1997): 0.4 to age 4, rising evenly
# to 1 at 20. It leaves out education and health care; lessons are teaching here. Back-test: `docs/CALIBRATION.md` 0.4.
nta_share(age::Integer) = clamp(0.4 + 0.6 * (age - 4) / 16, 0.4, 1.0)
const NTA_CHILD_SHARE = [nta_share(a) for a in 0:17]

"What an adult uses in a normal month when a population of these ages uses `per_head` a month per person."
adult_month(per_head::Real, ages) = per_head * foldl(+, ages) / foldl(+, (ages[i] * nta_share(i - 1) for i in eachindex(ages)))

"Births per living being per month that hold a stationary population: one birth per lifetime, over the mean lifespan (replacement)."
function replacement_births(table, year::Integer)
    total = foldl(+, table)
    total / foldl(+, (table[y] * ((y - 1) * year + (year + 1) / 2) for y in eachindex(table)))
end

"""
The `pop_*` fields of the unified `:bf` world with its living population on (`(;)` when off). Maturity 18 years (UN Convention on
the Rights of the Child, article 1); lifespans from the life table, at every age; no upfront birth escrow (8.216); research and
teaching per month from annual figures, `1 - (1 - p)^(1/12)`: research 0.05 a year, a lesson's share of the teacher's lead 0.2 a
year. A child takes its age's share of an adult's normal month (8.239); `per_head` is the flow a person a month that the world's normal
use matches (capacity times regeneration over founders, 0.5 in the composed world). `start = :world` (default) takes founders' ages and births from the world of 2023; `:stationary` is the limiting case of a
stationary population under the life table, with births at replacement.
"""
function pop_demography(on::Bool; start::Symbol = :world, per_head::Real = 0.5)
    on || return (;)
    start in (:world, :stationary) || error("start is :world or :stationary")
    world = start == :world
    (pop_coupling = true, pop_birth_baseline = true, pop_support = :priced,   # 8.216: no upfront birth escrow (UW3)
     pop_mixed_start = true,  # 8.218: founders below maturity start on the newborn path (UW4)
     pop_year = 12, pop_birth_window = 18 * 12, pop_fertile_end = PARENT_LAST_AGE,
     pop_support_units = adult_month(per_head, WPP2024_WORLD_2023_AGES), pop_support_ages = NTA_CHILD_SHARE,
     pop_life_table = WPP2024_WORLD_2023_DEATHS, pop_founder_ages = world ? WPP2024_WORLD_2023_AGES : Float64[],
     pop_birth_per_being = world ? WPP2024_WORLD_2023_BIRTH_RATE / 1000 / 12 : replacement_births(WPP2024_WORLD_2023_DEATHS, 12),
     pop_p_research = 0.0042653, pop_ε = 0.018423,
     pop_max_beings = 480,              # cap: four times the founders, so headcount is read uncensored
     pop_learning = LearningParams(),   # 8.238: understanding is learned, never lost to an action, hazard or repair (UW13)
     pop_supply = LivingSupply(),       # 8.234: basics first and a reserve sized by resource accounting (UW14 stage 2)
     pop_body = BodyParams(),           # 8.253: hunger, ageing and forgetting; a property of bodies, the same in every arm
     debts = DebtParams(),              # 8.133, 8.193, L117 (UW16 stage 2, P110): debts bind, with rehabilitation
     # 8.245 (UW15 stage 2a): disasters at sourced rates. They take no supply of their own here: supply.jl's sourced losses
     # already hold the production they destroy, and the sources cannot separate them.
     pop_disasters = DisasterParams(local_supply = 0.0, catastrophe_supply = 0.0))
end
