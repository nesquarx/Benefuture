"""Tests for the Life Image local interactive playground (LI.2, LI.52, LI.53): acceptance and counterexamples."""
import json
import re
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from lifeimage.render import playground as pg


@pytest.fixture(scope="module")
def state():
    return pg.PlaygroundState()


def test_catalog_exposes_entities_credentials_layouts_and_valid_rows(state):
    cat = state.catalog()
    assert len(cat["personas"]) == 40
    assert len(cat["orgs"]) == 6
    assert len(cat["public"]) == 10
    assert len(cat["credentials"]) >= 8
    assert set(cat["layouts"]) >= {"seriation_v0", "axes_v0"}
    assert len(cat["domains"]) == len(state.by)
    for preset in cat["credentials"]:
        rows = state.resolve_patch({"type": "credential", "id": preset["id"]})[0]
        assert rows
        for r in rows:
            state.validate_row(r)


def test_compose_bare_basemap_and_multi_patch_overlay(state):
    bare = state.compose({"patches": [], "disclosure": "full", "layout": "seriation_v0"})
    assert bare["levels"]["ids"] == {}
    assert bare["stats"]["lit_domains"] == 0
    assert len(bare["levels"]["labels"]) == len(state.by)

    single = state.compose({"patches": [{"type": "person", "id": "p023"}], "disclosure": "full"})
    assert single["stats"]["lit_domains"] > 0
    assert single["levels"]["rows"]

    ev = state.search_events(q="cook", limit=1)["events"][0]
    multi = state.compose({
        "patches": [
            {"type": "person", "id": "p023"},
            {"type": "credential", "id": state.catalog()["credentials"][0]["id"]},
            {"type": "event", "id": ev["id"], "channel": "expertise", "tier": "attested", "magnitude": 0.4},
            {"type": "custom", "label": "Custom AI study", "domain": "c.ai_ml", "channel": "knowledge", "tier": "claimed", "magnitude": 0.35},
        ],
        "disclosure": "full",
    })
    assert multi["stats"]["lit_domains"] >= single["stats"]["lit_domains"]
    assert "c.ai_ml" in multi["levels"]["ids"]
    for v in multi["levels"]["ids"].values():
        assert all(0.0 <= x <= 1.0 for x in v)
    ai_rows = multi["levels"]["rows"].get("c.ai_ml", [])
    assert any(r.get("patch") == "Custom AI study" for r in ai_rows)


def test_compose_compare_mode_and_disclosure_none_counterexample(state):
    cmp_res = state.compose({
        "mode": "compare",
        "patches": [{"type": "public", "id": "marie-curie"}],
        "compare_b": [{"type": "public", "id": "srinivasa-ramanujan"}],
        "disclosure": "summary",
    })
    assert cmp_res["mode"] == "compare"
    assert set(cmp_res["views"]) == {"a", "b", "overlap", "a_only", "b_only"}
    assert "c.physics" in cmp_res["views"]["a"]["ids"]
    assert "c.mathematics" in cmp_res["views"]["b"]["ids"]

    hidden = state.compose({
        "patches": [{"type": "person", "id": "p023"}],
        "disclosure": "none",
    })
    assert "labels" not in hidden["levels"]
    assert "parents" not in hidden["levels"]
    assert "rows" not in hidden["levels"]


def test_domain_detail_and_counterexamples(state):
    detail = state.domain_detail("c.physics")
    assert detail["id"] == "c.physics"
    assert detail["ring"] == "field"
    assert detail["parents"]
    assert detail["children"]
    assert detail["slice"] is not None

    with pytest.raises(KeyError):
        state.domain_detail("c.does_not_exist")
    with pytest.raises(ValueError):
        state.compose({"patches": [{"type": "custom", "domain": "c.nonexistent_xyz", "channel": "expertise", "tier": "claimed", "magnitude": 0.5}]})


def test_http_server_endpoints_range_requests_and_errors(state):
    handler = pg.make_handler(state)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    try:
        with urllib.request.urlopen(f"{base}/") as r:
            html = r.read().decode("utf-8")
            assert r.status == 200 and "<canvas" in html and "<dialog" in html

        req = urllib.request.Request(f"{base}/api/basemap/seriation_v0.pmtiles", headers={"Range": "bytes=0-126"})
        with urllib.request.urlopen(req) as r:
            chunk = r.read()
            assert r.status == 206
            assert r.headers.get("Accept-Ranges") == "bytes"
            assert len(chunk) == 127
            assert chunk.startswith(b"PMTiles")

        with urllib.request.urlopen(f"{base}/api/catalog") as r:
            assert r.status == 200 and len(json.loads(r.read())["personas"]) == 40

        with urllib.request.urlopen(f"{base}/api/events?q=cook&limit=5") as r:
            evs = json.loads(r.read())["events"]
            assert evs

        with urllib.request.urlopen(f"{base}/api/domain/c.physics") as r:
            assert json.loads(r.read())["id"] == "c.physics"

        post = urllib.request.Request(
            f"{base}/api/compose",
            data=json.dumps({"patches": [{"type": "person", "id": "p023"}]}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(post) as r:
            comp = json.loads(r.read())
            assert comp["stats"]["lit_domains"] > 0

        for url in (f"{base}/api/basemap/unknown.pmtiles", f"{base}/api/domain/c.unknown_domain"):
            with pytest.raises(urllib.error.HTTPError) as exc:
                urllib.request.urlopen(url)
            assert exc.value.code == 404

        bad_post = urllib.request.Request(
            f"{base}/api/compose",
            data=json.dumps({"patches": [{"type": "custom", "domain": "c.bad", "channel": "expertise", "tier": "claimed", "magnitude": 0.3}]}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(bad_post)
        assert exc.value.code == 400
    finally:
        server.shutdown()
        server.server_close()


def test_plaintext_event_lines_and_full_details_for_entities(state):
    """LI.85 #2: every sample event renders a human-readable plaintext line and carries expandable details."""
    for patch in (
        {"type": "person", "id": "p023"},
        {"type": "org", "id": state.catalog()["orgs"][0]["id"]},
        {"type": "public", "id": "marie-curie"},
    ):
        res = state.compose({"patches": [patch], "disclosure": "full"})
        rows_by_dom = res["levels"]["rows"]
        assert rows_by_dom
        for items in rows_by_dom.values():
            for item in items:
                txt = item.get("t", "").strip()
                assert txt
                assert not txt.startswith("ev:")
                assert not re.fullmatch(r"L\d+", txt)
                for key in ("src", "span", "mag", "conf", "rel", "prod", "rt", "m"):
                    assert key in item
                assert isinstance(item["m"], list) and item["m"]
                assert all({"id", "l", "r", "w"} <= set(m) for m in item["m"])


def test_dual_domain_learning_physics_preset_and_counterexample(state):
    """LI.83 #6: learning about physics imprints both Learning (form) and Physics (content)."""
    res = state.compose({"patches": [{"type": "credential", "id": "cred:learn-physics"}], "disclosure": "full"})
    ids = res["levels"]["ids"]
    assert "c.physics" in ids and ids["c.physics"][0] > 0.0
    assert "c.self_directed_learning" in ids and ids["c.self_directed_learning"][0] > 0.0
    assert ids["c.physics"][1] == 0.0

    # Counterexample: a single-domain physics patch must not silently add Learning.
    single = state.compose({
        "patches": [{"type": "custom", "label": "Pure physics check", "domain": "c.physics", "channel": "knowledge", "tier": "claimed", "magnitude": 0.4}],
        "disclosure": "full",
    })
    assert "c.physics" in single["levels"]["ids"]
    assert "c.self_directed_learning" not in single["levels"]["ids"]


def test_ui_seamless_grid_expandable_details_and_soft_blur():
    """LI.85 #1, #2, #8: seamless polar grid without tile seams, expandable details, and blur slider."""
    html = pg.render_html()
    assert 'id="blur-px"' in html
    assert "function drawGrid()" in html
    assert "function slicePath(" in html
    assert '<details class="row-card">' in html
    assert "if (GRID_ON) {\n            const gs = GRID_STYLE[L];" not in html


def test_playground_defaults_to_tessellation_v2_profiles_and_presets(state):
    """LI.81/LI.82/LI.146: Playground defaults to tessellation_v2, exposes all 7 layouts, All Humanity, and radial presets."""
    cat = state.catalog()
    assert cat["default_layout"] == "tessellation_v2"
    assert {"tessellation_v2", "harmonious_v2", "tessellation_v1", "seriation_v1", "axes_v1", "seriation_v0", "axes_v0"} <= set(cat["layouts"])

    res = state.compose({"patches": [{"type": "credential", "id": "cred:preschool-science"}, {"type": "credential", "id": "cred:frontier-physics"}], "disclosure": "full"})
    assert res["layout"] == "tessellation_v2"
    assert res["basemap"] == "0.0.0-draft+tessellation_v2"
    bins = res["levels"]["radial"]["solid"]["c.physics"]
    assert bins[0][0] > bins[5][0] and bins[9][1] > bins[5][1]

    all_h = state.compose({"patches": [{"type": "all_humanity"}], "disclosure": "summary"})
    assert all_h["stats"]["lit_domains"] == len(state.by)
    assert all(v[:3] == [1.0, 1.0, 1.0] for v in all_h["levels"]["ids"].values())

    html = pg.render_html()
    assert "function drawCompass()" in html
    for tok in ("Personal", "Public / Global", "Abstract", "Tangible", 'id="shape-sel"', 'id="ch-sec"', 'id="ch-fld"', 'id="ch-fin"', "all-humanity", "preschool-frontier"):
        assert tok in html


def test_playground_borders_off_by_default_and_overlapping_inspector_hit(state):
    """LI.85: domain borders default to off (hover/select only) and tessellation_v1 polar hit-testing powers Inspector."""
    html = pg.render_html()
    assert "let GRID_ON = false;" in html
    assert '<input type="checkbox" id="ch-grid">' in html
    assert "function sliceContainsPolar(" in html
    assert "function hitOverlapping(" in html
    assert "At this point" in html

    detail = state.domain_detail("c.physics")
    assert detail["id"] == "c.physics" and detail["slice"] is not None
    assert detail["slice"]["r0"] == 0.0 and detail["slice"]["r1"] == 1.0


def test_playground_event_points_fuzzy_dots_and_closest_hit(state):
    """LI.89: compose returns event point sets with parent bleed and Playground defaults to closest-event fuzzy-dot mode."""
    html = pg.render_html()
    assert "let SHAPE_MODE = 'points';" in html
    assert '<option value="points" selected>' in html
    assert "createRadialGradient" in html
    assert "function hitEvent(" in html
    assert "function renderEventInspector(" in html

    res = state.compose({"patches": [{"type": "credential", "id": "cred:preschool-science"}, {"type": "credential", "id": "cred:frontier-physics"}], "disclosure": "full"})
    lf = res["levels"]
    assert len(lf["events"]) == 2
    assert lf["hit_px"] > 0
    direct = [p for p in lf["points"] if p["bleed"] == 0]
    bleed = [p for p in lf["points"] if p["bleed"] == 1]
    assert len(direct) == 3 and len(bleed) >= 1
    assert {p["id"] for p in direct if p["ei"] == 0} == {"c.self_directed_learning", "c.physics"}
    assert all(p["r"] < 0.25 for p in direct if p["ei"] == 0)
    assert any(p["id"] == "c.physics" and p["r"] > 0.80 for p in direct if p["ei"] == 1)
    assert "c.cooking_food_prep" not in {p["id"] for p in lf["points"]}

    all_h = state.compose({"patches": [{"type": "all_humanity"}], "disclosure": "summary"})
    assert all_h["levels"]["all_humanity"] is True and all_h["levels"]["points"] == []


def test_playground_learning_channel_emits_dual_imprint_and_points(state):
    """LI4d/LI.83: Playground `learning` channel emits red dual-domain Learning+Subject imprints and points."""
    html = pg.render_html()
    assert html.count('<option value="learning">') == 2

    res = state.compose({
        "patches": [{"type": "custom", "label": "Study Physics", "domain": "c.physics", "channel": "learning", "tier": "attested", "magnitude": 0.5}],
        "disclosure": "full",
    })
    ids = res["levels"]["ids"]
    assert ids["c.self_directed_learning"][0] > 0.0 and ids["c.self_directed_learning"][1] == 0.0
    assert ids["c.physics"][0] > 0.0 and ids["c.physics"][1] == 0.0
    direct_doms = {p["id"] for p in res["levels"]["points"] if p["bleed"] == 0}
    assert direct_doms == {"c.self_directed_learning", "c.physics"}

    # Counterexample: single-domain knowledge channel does not add Learning
    single = state.compose({
        "patches": [{"type": "custom", "label": "Single Physics", "domain": "c.physics", "channel": "knowledge", "tier": "attested", "magnitude": 0.5}],
        "disclosure": "full",
    })
    assert "c.self_directed_learning" not in single["levels"]["ids"]


def test_playground_exterior_333_and_p010_bleed_stays_attached_and_selectable(state):
    """LI.85/LI.89: exterior outside circle is #333, hitEvent includes bleed fallback, and p010 bleed stays near its direct points."""
    html = pg.render_html()
    assert "ctx.fillStyle = '#333';" in html
    assert "function discRadius()" in html
    assert "findClosest(false) || findClosest(true)" in html

    res = state.compose({"patches": [{"type": "person", "id": "p010"}], "disclosure": "full"})
    pts = res["levels"]["points"]
    dir_by_ei = {}
    for p in pts:
        if p["bleed"] == 0:
            dir_by_ei.setdefault(p["ei"], {})[p["id"]] = p
    phys_bleed = [p for p in pts if p["bleed"] == 1 and p["id"] == "c.physical_health"]
    assert phys_bleed
    for b in phys_bleed:
        dpt = dir_by_ei[b["ei"]][b["from"]]
        assert abs(b["r"] - dpt["r"]) <= 0.05


def test_li7c_playground_audit_view_bands_agency_and_reach_pending(state):
    """LI7c: Event Inspector and row cards expose LI.100 radial bands, agency, and reach-pending status."""
    assert pg.radial_band_label(0.0) == "centre (universal)"
    assert pg.radial_band_label(0.05) == "baby (0-2)"
    assert pg.radial_band_label(0.10) == "school child (3-12)"
    assert pg.radial_band_label(0.25) == "teen (13-19)"
    assert pg.radial_band_label(0.50) == "adult (100%-5%)"
    assert pg.radial_band_label(0.72) == "adult rare (5%-1%)"
    assert pg.radial_band_label(0.90) == "exceptional (top 1% -> unique)"
    for bad in (-0.1, 1.2, float("nan"), True):
        with pytest.raises(ValueError):
            pg.radial_band_label(bad)

    res = state.compose({"patches": [{"type": "credential", "id": "cred:preschool-science"}, {"type": "credential", "id": "cred:frontier-physics"}], "disclosure": "full"})
    evs = res["levels"]["events"]
    assert len(evs) == 2
    assert evs[0]["radial_band"] in ("baby (0-2)", "school child (3-12)")
    assert evs[1]["radial_band"] == "exceptional (top 1% -> unique)"
    assert all(isinstance(ev["agency"], str) and isinstance(ev["blue_pending"], bool) and ev["radial_band"] for ev in evs)

    row_items = res["levels"]["rows"]["c.physics"]
    assert row_items and all(
        all(k in it for k in ("depth", "depth_basis", "radial_band", "agency", "blue_pending"))
        for it in row_items
    )

    html = pg.render_html()
    assert "function radialBandLabel(" in html
    assert "reach pending (LI.99)" in html
    assert "Agency:" in html

    # Counterexample: summary disclosure suppresses full audit events and row details
    summ = state.compose({"patches": [{"type": "credential", "id": "cred:preschool-science"}], "disclosure": "summary"})
    assert summ["levels"]["events"] == []
    assert "rows" not in summ["levels"]


def test_blur_default_follows_the_governed_rule_and_granularity(state, monkeypatch):
    """LI.134: the slider's default is `render.blur_per_granularity` x sqrt(pi / N); a finer image defaults to a smaller blur; a manual move overrides."""
    import dataclasses
    import math
    from lifeimage import governed as gv
    from lifeimage.render import shape

    cat = state.catalog()
    n = len(state.bm_default.fine)
    assert cat["granularity"] == n
    assert cat["blur_sigma"] == pytest.approx(float(gv.governed("render.blur_per_granularity")) * math.sqrt(math.pi / n), abs=1e-6)
    coarse = dataclasses.replace(state.bm_default, fine=dict(sorted(state.bm_default.fine.items())[: n // 4]))
    monkeypatch.setattr(state, "bm_default", coarse)
    assert state.catalog()["blur_sigma"] > cat["blur_sigma"]
    html = pg.render_html()
    assert "BLUR_AUTO = true" in html and "BLUR_AUTO = false" in html  # follows the rule until the slider is moved


def test_wikipedia_target_parsing_and_fetch_cleaning():
    assert pg.parse_wikipedia_target("Marie Curie") == ("en", "Marie Curie")
    assert pg.parse_wikipedia_target("https://fr.wikipedia.org/wiki/Marie_Curie#Biographie") == ("fr", "Marie Curie")
    assert pg.parse_wikipedia_target("https://en.m.wikipedia.org/w/index.php?title=Ada_Lovelace") == ("en", "Ada Lovelace")
    for bad in ("", "   ", "https://example.com/wiki/Marie_Curie"):
        with pytest.raises(ValueError):
            pg.parse_wikipedia_target(bad)

    class _FakeResp:
        def __init__(self, obj):
            self._raw = json.dumps(obj).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return self._raw

    class _FakeOpener:
        def __init__(self, payload):
            self.payload = payload

        def open(self, req, timeout=20):
            return _FakeResp(self.payload)

    ok_page = pg.fetch_wikipedia_page(
        "Marie Curie",
        opener=_FakeOpener({
            "query": {
                "pages": {
                    "123": {
                        "pageid": 123,
                        "title": "Marie Curie",
                        "extract": (
                            "Marie Curie was a physicist and chemist[1].\n"
                            "== Early life ==\nShe studied physics and mathematics in Paris.\n"
                            "== References ==\n1. Some ref."
                        ),
                    }
                }
            }
        }),
    )
    assert ok_page["title"] == "Marie Curie"
    assert ok_page["url"] == "https://en.wikipedia.org/wiki/Marie_Curie"
    assert "References" not in ok_page["text"]
    assert "[1]" not in ok_page["text"]
    assert "Early life:" in ok_page["text"]

    with pytest.raises(ValueError):
        pg.fetch_wikipedia_page(
            "Nonexistent Page XYZ",
            opener=_FakeOpener({"query": {"pages": {"-1": {"missing": ""}}}}),
        )

    # action=parse HTML format with <sup class="reference"> preserves [CITED] tag while skipping infobox/references
    html_page = pg.fetch_wikipedia_page(
        "Ian Fleming",
        opener=_FakeOpener({
            "parse": {
                "title": "Ian Fleming",
                "text": {
                    "*": (
                        "<table class='infobox'><tr><td>Born 1908</td></tr></table>"
                        "<p>Ian Fleming served in Britain's Naval Intelligence Division during World War II.<sup class='reference'>[1]</sup></p>"
                        "<p>He also wrote children's stories in his spare time.</p>"
                        "<h2><span class='mw-headline'>References</span></h2>"
                        "<p>1. Lycett, Andrew (1996).</p>"
                    )
                },
            }
        }),
    )
    assert html_page["title"] == "Ian Fleming"
    assert "[CITED]" in html_page["text"]
    assert "Lycett" not in html_page["text"]
    assert "Born 1908" not in html_page["text"]


def test_wikipedia_parser_splits_extracts_and_composes_into_circle(state, fitted_classifier, monkeypatch):
    monkeypatch.setattr(state, "latest_classifier", lambda: fitted_classifier)   # the same fit, without a second copy in memory
    sample_text = (
        "Marie Curie was born in Warsaw in 1867 [CITED].\n"
        "She studied physics, chemistry, and mathematics at the University of Paris [CITED].\n"
        "Marie Curie also taught physics seminars in Paris.\n"
        "She founded the Curie Institute in Paris and directed pioneering research in radiology during World War I [CITED].\n"
    )
    res = state.parse_wikipedia(
        {"query": "Marie Curie", "doc_type": "biography", "use_llm": False},
        fetcher=lambda q: {
            "lang": "en",
            "title": "Marie Curie",
            "url": "https://en.wikipedia.org/wiki/Marie_Curie",
            "text": sample_text,
        },
    )
    assert res["title"] == "Marie Curie"
    assert res["basemap_version"] == state.bm_default.version
    assert res["kept_count"] >= 2
    assert res["bts_count"] >= 2
    assert res["rows"]
    assert any(r["tier"] == "attested" for r in res["rows"])
    assert any(r["tier"] == "claimed" for r in res["rows"])
    for row in res["rows"]:
        state.validate_row(row)
        assert row["basemap_version"] == state.bm_default.version

    composed = state.compose({
        "patches": [{"type": "rows", "label": f"Wiki: {res['title']}", "rows": res["rows"]}],
        "disclosure": "full",
    })
    assert composed["stats"]["lit_domains"] > 0
    assert composed["levels"]["points"]

    # Open Text Parser + Async Job Progress endpoints
    text_res = state.parse_text({
        "subject": "Ada Lovelace",
        "doc_type": "biography",
        "text": "Ada Lovelace wrote the first algorithm intended for a machine and studied mathematics with Augustus De Morgan.",
    })
    assert text_res["title"] == "Ada Lovelace"
    assert text_res["bts_count"] >= 1
    assert all(r["tier"] == "attested" for r in text_res["rows"])

    html = pg.render_html()
    assert 'id="wiki-query"' in html and 'id="wiki-run"' in html
    assert 'id="text-subject"' in html and 'id="text-body"' in html and 'id="text-run"' in html
    assert 'id="parse-progress"' in html and "/api/parse_start" in html and "/api/parse_status/" in html

    handler = pg.make_handler(state)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        bad_req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/wikipedia",
            data=json.dumps({"query": ""}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(bad_req)
        assert exc.value.code == 400

        start_req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/parse_start",
            data=json.dumps({
                "kind": "text",
                "subject": "Ada Lovelace",
                "doc_type": "biography",
                "text": "Ada Lovelace studied mathematics and wrote an algorithm for the Analytical Engine.",
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(start_req) as r:
            job_id = json.loads(r.read())["job_id"]
        import time
        final_job = None
        for _ in range(50):
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/parse_status/{job_id}") as r:
                snap = json.loads(r.read())
            if snap["state"] in ("done", "error"):
                final_job = snap
                break
            time.sleep(0.1)
        assert final_job is not None and final_job["state"] == "done"
        assert final_job["result"]["bts_count"] >= 1
    finally:
        server.shutdown()
        server.server_close()


def test_li146_acts_to_rows_and_determinate_progress_html(state):
    """LI.146 acts convert cleanly to basemap rows, and progress bar is strictly determinate."""
    rec = {
        "acts": [
            {
                "actor": "focus",
                "agency": "producer",
                "status": "occurred",
                "verb": "researched",
                "span": "researched quantum physics",
                "confidence": 0.9,
                "relations": {"form": ["c.science_research_work"], "content": ["c.physics"], "outcome": [], "setting": []},
                "domain_weights": {"c.science_research_work": 0.85, "c.physics": 0.9},
                "domain_confidences": {"c.science_research_work": 0.88, "c.physics": 0.92},
            },
            {
                "actor": "other",
                "agency": "producer",
                "status": "occurred",
                "verb": "praised",
                "span": "colleagues praised the work",
                "relations": {"form": ["c.physics"], "content": [], "outcome": [], "setting": []},
            },
        ]
    }
    rows = pg.li146_acts_to_rows(rec, entity="ada_lovelace", entity_kind="organisation", source="pasted_text")
    assert len(rows) == 1
    assert rows[0]["entity_kind"] == "organisation"
    assert rows[0]["production"] == "produced"
    assert {m["domain"] for m in rows[0]["memberships"]} == {"c.science_research_work", "c.physics"}

    # Strictly monotonic determinate pct mapping
    pcts = [
        pg._compute_parse_pct("starting", 0, 1),
        pg._compute_parse_pct("fetching", 0, 1),
        pg._compute_parse_pct("fetching", 1, 1),
        pg._compute_parse_pct("loading_model", 0, 1),
        pg._compute_parse_pct("splitting", 0, 1),
        pg._compute_parse_pct("extracting", 1, 4),
        pg._compute_parse_pct("extracting", 2, 4),
        pg._compute_parse_pct("extracting", 4, 4),
        pg._compute_parse_pct("normalizing", 1, 1),
        pg._compute_parse_pct("done", 1, 1),
    ]
    assert pcts == sorted(pcts) and pcts[0] >= 0 and pcts[-1] == 100

    html = pg.render_html()
    assert "removeAttribute('value')" not in html
    assert "st.pct" in html
    assert 'id="wiki-extractor"' in html
    assert 'id="text-extractor"' in html
    assert "LI.146 LoRA v5 (MLX)" in html


def test_start_parse_job_determinate_pct_with_li146_runner(state):
    """start_parse_job emits numeric pct reaching 100 for wikipedia, text, and multi_subject."""
    import time

    def _stub_runner(para_row):
        return {
            "id": para_row["id"],
            "life_stage": "adult",
            "acts": [
                {
                    "actor": "focus",
                    "agency": "producer",
                    "status": "occurred",
                    "verb": "studied",
                    "span": para_row["text"][:40],
                    "confidence": 0.9,
                    "relations": {"form": ["c.physics"], "content": [], "outcome": [], "setting": []},
                    "domain_weights": {"c.physics": 0.9},
                    "domain_confidences": {"c.physics": 0.9},
                }
            ],
        }

    def _stub_fetch(query):
        return {
            "title": "Test Subject",
            "url": "https://en.wikipedia.org/wiki/Test_Subject",
            "lang": "en",
            "text": "Paragraph one about physics research and experiments.\n\nParagraph two about teaching university students.",
        }

    for kind, payload in [
        ("wikipedia", {"query": "Test Subject", "extractor": "li146"}),
        ("text", {"subject": "Test Subject", "extractor": "li146", "text": "Paragraph one about physics research and teaching."}),
        ("multi_subject", {"subjects": ["Alice", "Bob"], "extractor": "li146", "text": "Alice and Bob collaborated on physics research together."}),
    ]:
        start = state.start_parse_job(kind, payload, fetcher=_stub_fetch, li146_runner=_stub_runner)
        assert isinstance(start["pct"], int) and 0 <= start["pct"] <= 100
        seen_pcts = [start["pct"]]
        final = None
        for _ in range(50):
            snap = state.get_parse_job(start["job_id"])
            seen_pcts.append(snap["pct"])
            if snap["state"] in ("done", "error"):
                final = snap
                break
            time.sleep(0.05)
        assert final is not None and final["state"] == "done", f"{kind}: {final}"
        assert seen_pcts == sorted(seen_pcts) and final["pct"] == 100
        assert final["result"]["extractor"] == "li146"
        assert final["result"]["bts_count"] >= 1
        if kind == "multi_subject":
            assert final["result"]["subjects"] == ["Alice", "Bob"]


def test_diff_ab_pixel_math():
    assert pg.diff_ab_pixel((0, 0, 0), (0, 0, 0)) == (128, 128, 128)
    assert pg.diff_ab_pixel((255, 0, 0), (0, 0, 0)) == (255, 128, 128)  # light red for A only
    assert pg.diff_ab_pixel((0, 0, 0), (255, 0, 0)) == (128, 0, 0)      # dark red for B only (not cyan)
    assert pg.diff_ab_pixel((255, 0, 0), (255, 0, 0)) == (255, 0, 0)    # saturated red when both
    assert pg.diff_ab_pixel((0, 0, 0), (255, 255, 0)) == (128, 128, 0)  # dark yellow for B only
    assert pg.diff_ab_pixel((255, 255, 255), (255, 255, 255)) == (128, 128, 128)


def test_compare_mode_includes_points_radial_and_diff_flip_html(state):
    res = state.compose({
        "mode": "compare",
        "layout": state.default_layout,
        "disclosure": "full",
        "patches": [{"type": "public", "id": "marie-curie", "label": "Marie Curie"}],
        "compare_b": [{"type": "public", "id": "srinivasa-ramanujan", "label": "Srinivasa Ramanujan"}],
    })
    assert res["mode"] == "compare"
    for side in ("a", "b"):
        assert "points" in res["views"][side] and isinstance(res["views"][side]["points"], list)
        assert "radial" in res["views"][side] and isinstance(res["views"][side]["radial"], dict)
        assert len(res["views"][side]["points"]) > 0
    html = pg.render_html()
    assert 'data-cmp="diff"' in html
    assert 'id="cmp-flip"' in html
    assert "#808080" in html
    assert "function diffPixel" in html

