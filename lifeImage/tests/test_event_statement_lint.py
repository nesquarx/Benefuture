"""Unit & regression tests for lifeimage.event_statement_lint (Track A semantic & provenance guard)."""
import json
from pathlib import Path

from lifeimage import event_statement_lint as esl
from lifeimage.render.basemap import load_all_cards

ROOT = Path(__file__).resolve().parent.parent


def _good_record():
    return {
        "id": "li119.r7.test",
        "round": "r7",
        "track": "universal_floor",
        "negative_role": None,
        "statement": "Each weekday evening after work, 38-year-old Sofia prepares a family dinner in her apartment kitchen.",
        "focus": "Sofia",
        "notes": {
            "prevalence": {
                "share_engaged": 0.62,
                "share_pure": 0.62,
                "cohort": "all",
                "confidence": 0.85,
                "basis": "62.0% of EU population on an average diary day (Eurostat HETUS tus_00age AC31A, 2010).",
                "source": {
                    "kind": "survey",
                    "name": "Eurostat HETUS tus_00age AC31A",
                    "url": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/tus_00age?format=JSON&lang=en&unit=PTP_RT&sex=T",
                    "year": 2010,
                    "region": "EU-27",
                },
                "denominator": {
                    "population": "EU population aged 15+",
                    "share_of_population": 0.85,
                    "source": "UN WPP 2024 https://population.un.org/wpp/",
                },
                "age_source": "UN WPP 2024 (https://population.un.org/wpp/)",
                "typical_age": {"value": 38.0, "source": "UN WPP 2024 median adult age"},
                "share_global_by_stage": {"young adulthood": 0.54, "adulthood": 0.72, "older age": 0.70},
                "share_by_relative_age": [[0.5, 0.54], [1.0, 0.72], [1.7, 0.70]],
                "context_rates": {
                    "demographics": {
                        "subpopulation_rate": {
                            "share": 0.7294,
                            "source": "Eurostat HETUS tus_00age AC31A Y20-74",
                            "confidence": 0.85,
                        }
                    }
                },
            },
            "frequency": {"per": "week", "typical": 5, "basis": "Weekday dinner routine", "confidence": 0.85},
            "duration": {"value": 45, "unit": "minute", "confidence": 0.8},
        },
        "intended_domains": [{"id": "c.cooking", "channel": "doing", "reason": "preparing dinner"}],
    }


def test_lint_rejects_semantic_nonsense_examples():
    bad_cases = [
        ("Maria produced an exam at her local college.", "Maria", "semantic.assessment_verb"),
        ("David consumed a birthday with his family last weekend.", "David", "semantic.milestone_verb"),
        ("Elena was a participant in a credential last spring in Madrid.", "Elena", "template.jargon_phrase"),
        ("Sam attended a credential in downtown Berlin on Friday afternoon.", "Sam", "semantic.credential_verb"),
        ("Sam engaged in the activity of cooking dinner for guests.", "Sam", "template.jargon_phrase"),
        ("Nora reported Eurostat code NACE 85 at her morning workshop.", "Nora", "template.taxonomy_acronym"),
        ("Liam completed f.nursing_practice during his hospital shift.", "Liam", "template.placeholder"),
        ("Owen cooked a awesome meal in the community kitchen yesterday.", "Owen", "fluency.article_a_an"),
    ]
    for stmt, focus, expected_prefix in bad_cases:
        errs = esl.lint_statement(stmt, focus)
        codes = [e["code"] for e in errs]
        assert any(c.startswith(expected_prefix) for c in codes), f"{stmt!r} got {codes}, expected prefix {expected_prefix}"


def test_lint_record_rejects_rarity_cadence_and_domain_bugs():
    cards = load_all_cards(ROOT)
    coarse_ids = {c["id"] for c in cards if c["id"].startswith("c.")}
    fine_ids = {c["id"] for c in cards if c["id"].startswith("f.")}

    ok = _good_record()
    assert esl.lint_event_record(ok, coarse_ids=coarse_ids, fine_ids=fine_ids, strict_credentials=True) == []

    # Unconverted share_engaged / bad conversion
    bad_sub = _good_record()
    bad_sub["notes"]["prevalence"]["share_engaged"] = 0.7294
    codes = [e["code"] for e in esl.lint_event_record(bad_sub, coarse_ids=coarse_ids, fine_ids=fine_ids)]
    assert "rarity.unconverted_engaged" in codes

    # Cadence mismatch ("Once a year ..." vs per="day")
    bad_cad = _good_record()
    bad_cad["statement"] = "Once a year in spring, Sofia bakes a traditional holiday loaf."
    bad_cad["notes"]["frequency"]["per"] = "day"
    codes = [e["code"] for e in esl.lint_event_record(bad_cad, coarse_ids=coarse_ids, fine_ids=fine_ids)]
    assert "cadence.annual_mismatch" in codes

    # Invalid domain id
    bad_dom = _good_record()
    bad_dom["intended_domains"] = [{"id": "c.made_up_domain", "channel": "doing"}]
    codes = [e["code"] for e in esl.lint_event_record(bad_dom, coarse_ids=coarse_ids, fine_ids=fine_ids)]
    assert "domain.unknown" in codes


def test_r1_to_r7_events_pass_lint_except_queued_rewrites():
    """The 2026-12-11 events: every record passes the T1 and semantic lint except the statements queued for a Haiku rewrite (S1) and one unsourced flow (r5.043)."""
    cards = load_all_cards(ROOT)
    coarse_ids = {c["id"] for c in cards if c["id"].startswith("c.")}
    fine_ids = {c["id"] for c in cards if c["id"].startswith("f.")}
    rows = [json.loads(l) for l in (ROOT / "data/library/li119/events_r1_r7_2026-12-11.jsonl").read_text().splitlines() if l.strip()]
    queue = {json.loads(l)["id"] for l in (ROOT / "data/library/li119/s1_rewrite_queue.jsonl").read_text().splitlines() if l.strip()}
    unresolved = {"li119.r5.043": {"lifetime.share_flow"}}  # birth: only the crude birth rate is sourced, not the share of people who have given birth
    assert len(rows) == 424
    all_errs = {}
    for r in rows:
        codes = {e["code"] for e in esl.lint_event_record(r, coarse_ids=coarse_ids, fine_ids=fine_ids, strict_credentials=False)}
        codes -= {c for c in codes if c.startswith("class_label.")} if r["id"] in queue else set()
        codes -= unresolved.get(r["id"], set())
        if codes:
            all_errs[r["id"]] = sorted(codes)
    assert all_errs == {}, f"Unexpected lint failures: {list(all_errs.items())[:5]}"
    # the queue lists exactly the class-label failures
    failing = {r["id"] for r in rows if any(e["code"].startswith("class_label.") for e in esl.lint_statement(r["statement"], r["focus"]))}
    assert failing == queue


def test_restated_once_in_a_life_events_are_stock_per_lifetime():
    rows = {json.loads(l)["id"]: json.loads(l) for l in (ROOT / "data/library/li119/events_r1_r7_2026-12-11.jsonl").read_text().splitlines() if l.strip()}
    ids = [f"li119.r7.{n:03d}" for n in range(61, 89)] + ["li119.r6.002", "li119.r6.016"]
    for i in ids:
        n = rows[i]["notes"]
        assert n["frequency"]["per"] == "lifetime" and n["frequency"]["typical"] == 1, i
        assert 0 < n["prevalence"]["confidence"] < 1 and n["prevalence"]["share_pure"] > 0.00005, i  # a flow share (<5e-5 to 1e-3 per graduate type) would be far lower
    # a master's in mechanical engineering is held by about 0.13% of the US population (ACS 2023 PUMS, LI.130), not by the 0.026% who graduate each year
    assert 0.0008 < rows["li119.r7.084"]["notes"]["prevalence"]["share_pure"] < 0.004


# ---- LI.127 class-label pastes and LI.122 flow-as-stock (S1, S5) ---------------------------------

CLASS_LABEL_PASTES = [
    "Amina spent the afternoon working as a physical science or engineering professional conducting laboratory analysis.",
    "Beatrice spent her day working as a legal, social, or cultural professional drafting formal contracts for litigation.",
    "Carlos spends his workday as a business/administrative associate professional managing commercial client accounts.",
    "Ethan works tirelessly working as a hospitality service worker managing guest dining in a busy restaurant.",
    "Marcus spent the entire morning working as a hospital administrator and health-services manager coordinating wards.",
    "Dante spent his morning as a fire/emergency technician inspecting commercial fire suppression alarms on site.",
    "Julian spent the week as a wholesale and/or retail trade manager overseeing regional grocery procurement.",
]

NATURAL_STATEMENTS = [
    "Amina ran tensile tests on new alloy samples in the materials lab on Tuesday afternoon.",
    "Each weekday evening after work, 38-year-old Sofia prepares a family dinner in her apartment kitchen.",
    "Arthur spent the morning working as an accountant, preparing the year-end statements for three clients.",
    "The shop opens 24/7 during the festival, and Ben restocked the shelves overnight for the early crowd.",
]


def test_lint_rejects_class_label_pastes():
    for stmt in CLASS_LABEL_PASTES:
        focus = stmt.split()[0]
        codes = [e["code"] for e in esl.lint_statement(stmt, focus)]
        assert any(c.startswith("class_label.") for c in codes), f"accepted a class-label paste: {stmt!r} -> {codes}"


def test_lint_accepts_natural_acts_without_class_label_flags():
    for stmt in NATURAL_STATEMENTS:
        focus = stmt.split()[0] if not stmt.startswith(("Each", "The")) else ("Sofia" if "Sofia" in stmt else "Ben")
        codes = [e["code"] for e in esl.lint_statement(stmt, focus)]
        assert not any(c.startswith("class_label.") for c in codes), f"false positive on {stmt!r}: {codes}"


def _lifetime_record(statement, per, typical, basis, share=0.62):
    rec = _good_record()
    rec["statement"] = statement
    rec["focus"] = "Daria"
    pv = rec["notes"]["prevalence"]
    pv["share_pure"] = pv["share_engaged"] = share
    pv["basis"] = basis
    rec["notes"]["frequency"] = {"per": per, "typical": typical, "basis": "x", "confidence": 0.8}
    return rec


def _codes(rec):
    cards = load_all_cards(ROOT)
    coarse = {c["id"] for c in cards if c["id"].startswith("c.")}
    fine = {c["id"] for c in cards if c["id"].startswith("f.")}
    return [e["code"] for e in esl.lint_event_record(rec, coarse_ids=coarse, fine_ids=fine, strict_credentials=False)]


LIFETIME_STATEMENTS = [
    "At this year's summer commencement ceremony, 22-year-old Daria receives her bachelor's degree in accounting.",
    "After a long labour, 29-year-old Daria gave birth to her first child in the maternity ward.",
    "Daria sat by her grandmother's bedside as she died peacefully at home in the early morning.",
    "In a quiet hospice room, 82-year-old Daria received gentle end-of-life comfort care in her final days.",
]


def test_lifetime_once_event_rejects_annual_frequency_and_flow_share():
    for stmt in LIFETIME_STATEMENTS:
        flow = _lifetime_record(stmt, "year", 1, "Annual EU-27 graduation incidence: 76,150 grads / 448.27M, per year (Eurostat educ_uoe_grad02).")
        codes = _codes(flow)
        assert "lifetime.frequency_per" in codes, f"per-year frequency accepted for {stmt!r}: {codes}"
        assert "lifetime.share_flow" in codes, f"annual flow share accepted for {stmt!r}: {codes}"


def test_lifetime_once_event_accepts_stock_share_per_lifetime():
    for stmt in LIFETIME_STATEMENTS:
        stock = _lifetime_record(stmt, "lifetime", 1, "Stock: share of the whole population who have ever held a bachelor's degree (Eurostat edat_lfs_9912, 2023).")
        codes = _codes(stock)
        assert not [c for c in codes if c.startswith("lifetime.")], f"stock record rejected for {stmt!r}: {codes}"
        # an annual ceremony in the wording does not make the person's event yearly
        cad = [c for c in codes if c.startswith("cadence.")]
        assert not cad, cad


def test_recurring_events_are_not_mistaken_for_lifetime_once():
    for stmt in ("Each weekday, 41-year-old Daria delivers a morning undergraduate lecture and advises graduate seminar papers.",
                 "Daria attended a morning university lecture as an enrolled undergraduate degree student on Monday."):
        rec = _lifetime_record(stmt, "week", 5, "Annual share of adults in tertiary education per year (Eurostat).")
        assert not [c for c in _codes(rec) if c.startswith("lifetime.")]
