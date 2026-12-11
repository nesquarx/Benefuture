"""LI.136: parent bleed is faint, weighted, log-cumulative; an event's weight is conserved under decomposition.

Red first: each assertion names an outcome (how bright a parent is next to its subdomain, what a thousand events add,
what a PhD weighs next to its five yearly records), never the presence of a function.
"""
import math

import pytest

from lifeimage import governed as gv
from lifeimage import levels as lv
from lifeimage.render import basemap as bmod
from lifeimage.render import image as im

from conftest import make_row, membership

CARDS = bmod.load_all_cards()
BY = {c["id"]: c for c in CARDS}
CHILD = "f.acoustics_ultrasonics"  # one upstream: c.physics, weight 1
PARENT = "c.physics"
TWO = "f.accounting"  # c.business_science 0.313, c.finance_accounting 0.687
SCALE = float(gv.governed("render.parent_bleed_scale"))


def row(domain=CHILD, magnitude=0.5, **over):
    kw = dict(channel="positive", memberships=[membership(domain, "form"), membership(domain, "content")], magnitude=magnitude,
              valid_time="2026-11", tier="attested", relation="causal", production="produced")
    kw.update(over)
    return make_row(**kw)


def solid(rows):
    return im.channel_values(rows, CARDS)["solid"]


def green(rows, d):
    return solid(rows).get(d, {}).get("green", 0.0)


def up_weight(child, parent):
    return dict(lv.upstream(BY[child]))[parent]


def test_parent_bleed_is_faint_next_to_the_subdomains_own_intensity():
    s = solid([row(magnitude=0.8)])
    assert s[CHILD]["green"] > 0.3
    assert 0 < s[PARENT]["green"] < 0.25 * s[CHILD]["green"]


def test_bleed_follows_the_log_form_weighted_by_link_and_event_weight():
    for child, mag in ((CHILD, 0.4), (TWO, 0.4), (TWO, 0.8)):
        s = solid([row(child, mag)])
        for parent, w in lv.upstream(BY[child]):
            assert s[parent]["green"] == pytest.approx(SCALE * math.log1p(w * mag), rel=1e-6), (child, parent, mag)


def test_bleed_is_log_cumulative_not_linear():
    lv_n = {n: green([row(magnitude=1.0)] * n, PARENT) for n in (8, 16, 32)}
    inc1, inc2 = lv_n[16] - lv_n[8], lv_n[32] - lv_n[16]
    assert inc1 > 0 and inc2 > 0
    assert inc2 == pytest.approx(inc1, rel=0.1)  # doubling the events adds a near-constant increment
    assert lv_n[32] < 1.5 * lv_n[8]  # linear growth would be 4x


def test_no_bleed_to_a_non_parent_and_none_sideways():
    s = solid([row(CHILD, 0.8)])
    ups = {p for p, _ in lv.upstream(BY[CHILD])}
    overlap = {l["id"] for l in BY[CHILD]["links"] if l["rel"] != "upstream"} | {l["id"] for l in BY[PARENT]["links"] if l["rel"] == "overlap"}
    assert overlap and not ((set(s) & overlap) - ups - {CHILD})
    assert set(s) <= ups | {CHILD}
    assert "c.chemistry" not in s


# ---------- weight conservation under decomposition ----------

PHD_DOMS = (CHILD, TWO)


def phd(magnitude=0.1):
    return row(CHILD, magnitude, id="phd")


def years(n=5, magnitude=0.1, share=None, **over):
    return [row(CHILD, magnitude, id=f"phd.y{i}", part_of="phd", **({"part_share": share[i]} if share else {}), **over) for i in range(n)]


def all_levels(rows):
    s = solid(rows)
    return {d: {k: v for k, v in ch.items() if k != "saturation"} for d, ch in s.items()}


def assert_same(a, b):
    assert set(a) == set(b)
    for d in a:
        for k in a[d]:
            assert a[d][k] == pytest.approx(b[d][k], abs=1e-9), (d, k)


def test_a_whole_and_its_five_yearly_records_weigh_what_the_whole_alone_does():
    assert_same(all_levels([phd()] + years()), all_levels([phd()]))


def test_the_whole_and_its_parts_count_once_by_stated_shares():
    shares = [0.4, 0.3, 0.1, 0.1, 0.1]
    assert_same(all_levels([phd()] + years(share=shares)), all_levels([phd()]))


def test_parts_without_the_whole_sum_to_the_whole_and_the_reverse_is_conserved():
    parts = [row(CHILD, 0.02, id=f"p{i}", part_of="phd") for i in range(5)]  # the whole is absent: the parts weigh what they state
    assert_same(all_levels(parts), all_levels([phd(0.1)]))
    assert_same(all_levels([phd(0.1)] + parts), all_levels([phd(0.1)]))  # and with the whole present they count once


def test_parts_in_other_domains_carry_the_wholes_weight_across_all_domains():
    parts = [row(TWO, 0.8, id="deg.c1", part_of="deg", part_share=0.25), row(CHILD, 0.8, id="deg.c2", part_of="deg")]
    whole = row(CHILD, 0.8, id="deg")
    imps = lv.imprints([whole] + parts, CARDS)
    total = math.fsum(i["amount"] for i in imps if i["channel"] == "green")
    assert total == pytest.approx(0.8 * 0.5 ** (0 / 15.0), abs=1e-9)  # whole 0.8: 0.25 to c1, 0.75 to c2
    by_dom = {}
    for i in imps:
        for m in i["memberships"]:
            by_dom[m["domain"]] = by_dom.get(m["domain"], 0.0) + i["amount"] * m["weight"]
    assert by_dom[TWO] == pytest.approx(0.8 * 0.25, abs=1e-9)
    assert by_dom[CHILD] == pytest.approx(0.8 * 0.75, abs=1e-9)


def test_nested_decomposition_conserves_and_a_cycle_does_not_mint_weight():
    rows = [row(id="w", magnitude=0.8), row(id="a", magnitude=0.8, part_of="w"), row(id="a1", magnitude=0.8, part_of="a"), row(id="a2", magnitude=0.8, part_of="a")]
    imps = lv.imprints(rows, CARDS)
    assert math.fsum(i["amount"] for i in imps if i["channel"] == "green") == pytest.approx(0.8, abs=1e-9)
    cyc = [row(id="x", magnitude=0.8, part_of="y"), row(id="y", magnitude=0.8, part_of="x")]
    assert math.fsum(i["amount"] for i in lv.imprints(cyc, CARDS) if i["channel"] == "green") <= 1.6 + 1e-9


def test_event_points_count_a_decomposed_event_once():
    bm = bmod.build_tessellation_v1(log=[])
    a = lv.event_points([phd()] + years(), CARDS, bm)
    b = lv.event_points([phd()], CARDS, bm)
    def mass(res):
        return math.fsum(max(p["rgb"]) for p in res["points"] if not p["bleed"])
    assert mass(a) == pytest.approx(mass(b), rel=1e-6)


def test_the_governed_scale_is_listed_in_the_readme():
    text = open(__import__("pathlib").Path(__file__).resolve().parent.parent / "README.md").read()
    assert "render.parent_bleed_scale" in text
