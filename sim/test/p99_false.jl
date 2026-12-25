# Shared by P99 and `sim/battery/supply.jl`: one place in ten reports less supply than it has, or idles its capacity.

"""
Means a month over `months` of one world with place 1 reporting as `kind`: what place 1 got (`pay`, less the value of what it
still owes at the end), the others' harm, and society's held store and spare capacity.
"""
function p99_false_run(kind; seed, months = 600, p = SupplyParams())
    w = supply_world(p; seed)
    w.false_report[1] = kind
    pay = others = society = 0.0
    for t in 1:months
        r = supply_month!(w)
        pay += r.pay[1]
        others -= sum(r.pay[2:end]) / (w.p.places - 1)
        society += w.society_target + w.society_capacity
        t % 12 == 0 && supply_year!(w)
    end
    (pay = (pay - w.p.value_use * w.debt[1]) / months, others = others / months, society = society / months, world = w)
end
