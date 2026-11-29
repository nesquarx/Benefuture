"""Runner-strength check: the side-by-side scorer."""
from lifeimage import runner_strength as rs
from lifeimage.label_match import HELD_OUT_FRESH


def _j(item, rel, label, verdict):
    return ({"input": {"item": {"id": item}, "relation": rel, "author_label": label}}, {"verdict": verdict})


def test_cell_share_counts_partial_half_and_skips_rejected_outcomes():
    judged = [_j("cal.s08", "outcome", "journey made", "match"), _j("cal.s08", "outcome", "time spent travelling", "partial"),
              _j("cal.s08", "outcome", "arrival at work", "match"), _j("cal.d01", "form", "sale", "match")]
    assert rs.cell_shares(judged, {"cal.s08"}) == {"cal.s08": {"outcome": 0.75}}


def test_compare_reports_the_rise_against_the_preregistered_ten_points():
    f = sorted(HELD_OUT_FRESH)[0]
    low = [_j(f, "form", "a", "none"), _j(f, "form", "b", "partial")]
    strong = [_j(f, "form", "a", "match"), _j(f, "form", "b", "partial")]
    r = rs.compare(low, strong)
    assert r["cells"][f]["form"] == {"low": 0.25, "strong": 0.75, "diff": 0.5}
    assert r["mean_fresh"]["diff"] == 0.5 and r["prediction_fresh_rise_at_least_0.10"] is True
    same = rs.compare(low, low)
    assert same["prediction_fresh_rise_at_least_0.10"] is False
    assert rs.compare([], [])["prediction_fresh_rise_at_least_0.10"] is None
