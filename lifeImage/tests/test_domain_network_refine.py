"""Tests for Track B network-aware domain-map refinement and Round 7 semantic integrity."""
import json
from pathlib import Path

from lifeimage import event_statement_lint as esl
from lifeimage import validate as val
from lifeimage.render.basemap import load_all_cards
from tools import domain_network_refine as dnr

ROOT = Path(__file__).resolve().parent.parent
REFINE_DIR = ROOT / "data" / "library" / "li119" / "domain_network_refinement"


def test_r7_events_strict_lint_and_dual_rarity():
    p_all = ROOT / "data" / "library" / "li119" / "events_r1_r7_2026-12-11.jsonl"
    assert p_all.exists(), "Round 1-7 events file missing"
    rows = [json.loads(l) for l in p_all.read_text(encoding="utf-8").splitlines() if l.strip() and json.loads(l)["id"].startswith("li119.r7.")]
    assert len(rows) == 130

    cards = load_all_cards(ROOT)
    coarse_ids = {c["id"] for c in cards if c["id"].startswith("c.")}
    fine_ids = {c["id"] for c in cards if c["id"].startswith("f.")}

    for r in rows:
        errs = esl.lint_event_record(r, coarse_ids=coarse_ids, fine_ids=fine_ids, strict_credentials=True)
        assert errs == [], f"{r['id']} failed strict lint: {errs}"

    with_stage = sum("share_global_by_stage" in r["notes"]["prevalence"] for r in rows)
    with_rel_age = sum("share_by_relative_age" in r["notes"]["prevalence"] for r in rows)
    with_fine = {d["id"] for r in rows for d in r["intended_domains"] if d["id"].startswith("f.")}
    assert with_stage >= 100  # the 28 restated stock events (S5) carry no stage shares: Eurostat publishes no attainment by age and field
    assert with_rel_age >= 80
    assert len(with_fine) >= 40


def test_multi_parent_network_proposals_and_card_validity():
    cards = load_all_cards(ROOT)
    net_path = REFINE_DIR / "network_parent_proposals.jsonl"
    alias_path = REFINE_DIR / "alias_proposals_coarse_fine.jsonl"
    rej_path = REFINE_DIR / "alias_collision_rejections.json"
    assert net_path.exists() and alias_path.exists() and rej_path.exists()

    net_props = [json.loads(l) for l in net_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    aliases = [json.loads(l) for l in alias_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    rej = json.loads(rej_path.read_text(encoding="utf-8"))

    # All 216 sector-only fine domains covered
    assert len(net_props) == 216
    assert sum(p["multi_parent"] for p in net_props) >= 180
    roles = {tp["role"] for p in net_props for tp in p.get("typed_parents") or []}
    assert len(roles & {"via_content", "via_purpose", "via_setting", "via_competence"}) >= 3

    # Every proposed upstream sums to 1.0 over c.* parents
    for p in net_props:
        ups = p["proposed_upstream"]
        assert 1 <= len(ups) <= 3
        assert all(u["id"].startswith("c.") for u in ups)
        assert abs(sum(u["weight"] for u in ups) - 1.0) <= 1e-5

    # In-memory staged application passes strict card schema + link invariants for all 1,897 cards
    staged = dnr.apply_staged_to_cards_in_memory(cards, net_props, aliases)
    assert len(staged) == len(cards)
    for c in staged:
        val.validate_card(c)

    # Collision guard blocked ambiguous/generic traps and left zero cross-domain duplicate aliases
    assert rej["rejected_total"] > 0
    seen_alias = {}
    for row in aliases:
        for a in row["proposed_aliases"]:
            na = val.norm_label(a["text"])
            assert na not in seen_alias, f"Duplicate normalized alias {na!r} on {row['id']} and {seen_alias[na]}"
            seen_alias[na] = row["id"]


def test_triage_and_dryrun_eval_outputs():
    triage = json.loads((REFINE_DIR / "leaf_and_draft_triage.json").read_text(encoding="utf-8"))
    dry = json.loads((REFINE_DIR / "dryrun_eval_r1_r7.json").read_text(encoding="utf-8"))

    assert triage["fine_v2_net_new_count"] == 164
    assert triage["li76_leaf_count"] >= 200
    assert dry["det_extract_staged"]["coarse_top1_acc"] >= dry["det_extract_baseline"]["coarse_top1_acc"] - 0.02
    assert dry["li76_with_staged_aliases"]["matched_labels"] >= dry["li76_baseline"]["matched_labels"]
