"""The fine audit (LI.84): acceptance (what must be flagged, resolved and migrated) and counterexamples (what must stay)."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from lifeimage.fine import audit as au  # noqa: E402
from lifeimage.fine import audit_draft as ad  # noqa: E402
from lifeimage.fine import audit_tasks as at  # noqa: E402
from lifeimage.fine.cards import placement_parents  # noqa: E402
from lifeimage.governed import GOVERNED, governed  # noqa: E402
from lifeimage.validate import validate_answers, validate_task  # noqa: E402

FINE = ROOT / "data" / "fine"


@pytest.fixture(scope="module")
def world():
    cards = au.load_cards()
    coarse = au.load_coarse()
    sup, pairs = au.load_support()
    audit = au.run_audit(cards, coarse, sup, pairs)
    draft, rows = ad.apply_audit(cards, audit)
    return {"cards": cards, "coarse": coarse, "sup": sup, "pairs": pairs, "audit": audit, "draft": draft, "rows": rows}


def rules(audit, i):
    return {f["rule"] for f in audit["domains"][i]["flags"]}


# ---- acceptance ----
def test_known_bad_cursus_honorum_is_flagged_and_pruned(world):
    d = world["audit"]["domains"]["f.cursus_honorum"]
    assert "historical" in d["classes"] and d["verdict"] == "prune"
    assert any(f["rule"] == "cls.historical.ancient_place" and f["severity"] == "prune" and "Ancient Rome" in f["evidence"] for f in d["flags"])
    row = next(r for r in world["rows"] if r["old"] == "f.cursus_honorum")
    assert row["action"] == "pruned" and row["new"] is None and row["reason"]
    assert "f.cursus_honorum" not in {c["id"] for c in world["draft"]}


@pytest.mark.parametrize("fid,cls", [("f.award_science", "honorific"), ("f.theorem", "meta"), ("f.saloon_western", "historical"), ("f.aluminium", "irrelevant")])
def test_other_class_flags_fire(world, fid, cls):
    assert cls in world["audit"]["domains"][fid]["classes"]


def test_every_flag_carries_a_rule_id_and_evidence(world):
    for d in world["audit"]["domains"].values():
        for f in d["flags"]:
            assert f["rule"] and f["evidence"] and f["severity"] in ("prune", "review", "info")


def test_migration_covers_every_v0_id_exactly_once(world):
    ids = [c["id"] for c in world["cards"]]
    assert len(ids) == 1634
    assert sorted(r["old"] for r in world["rows"]) == sorted(ids)
    kept = {c["id"] for c in world["draft"]}
    for r in world["rows"]:
        assert r["action"] in ("keep", "pruned", "merged_into") and r["status"] in ("applied", "pending_review")
        if r["action"] == "keep":
            assert r["new"] == r["old"] and r["old"] in kept
        else:
            assert r["new"] is None and r["old"] not in kept and r["reason"]
        if r["action"] == "merged_into":
            assert r["merged_into"] in kept or r["merged_into"] in world["coarse"]


def test_draft_is_sound_no_cycles_every_domain_has_a_parent(world):
    assert ad.graph_problems(world["draft"], world["rows"], world["coarse"]) == []
    for c in world["draft"]:
        parents, _ = placement_parents(c)
        assert parents and all(p in world["coarse"] for p, _ in parents)
    # no merge chain: a merge target is never itself merged away
    merged = {r["old"] for r in world["rows"] if r["action"] == "merged_into"}
    assert all(r["merged_into"] not in merged for r in world["rows"] if r["action"] == "merged_into")


def test_unparented_are_resolved_or_borderline_never_dropped_silently(world):
    unp = [c["id"] for c in world["cards"] if not au.upstream_ids(c)]
    assert len(unp) == 99
    by_row = {r["old"]: r for r in world["rows"]}
    draft = {c["id"]: c for c in world["draft"]}
    resolved = [i for i in unp if world["audit"]["domains"][i]["resolution"]]
    assert resolved
    for i in unp:
        r = by_row[i]
        if r["action"] == "pruned":
            continue
        if i in resolved:
            assert au.upstream_ids(draft[i]) == [world["audit"]["domains"][i]["resolution"]["field"]]
            assert r["status"] == "applied" or "prune" in r["pending"]
        else:
            assert "reparent" in r["pending"] and draft[i]["audit"]["parent_status"] == "provisional_overlap"


def test_resolution_precision_on_the_hold_out(world):
    cal = au.calibrate_parent(world["cards"], world["coarse"], world["pairs"])
    assert cal["n"] > 1000 and cal["precision"] >= 0.8 and cal["coverage"] >= 0.1


def test_the_53_coarse_duplicates_are_merge_proposals_and_tasks(world):
    from lifeimage import weak_assoc
    props = world["audit"]["coarse_merge_proposals"]
    assert len(props) == len(weak_assoc.duplicate_candidates()) == 53
    tasks = at.build_tasks(world["cards"], world["coarse"], world["audit"], world["sup"])
    keys = {t["_meta"]["key"] for t in tasks if t["_meta"]["question"] == "merge_coarse"}
    assert keys == {f"{p['a']}|{p['b']}" for p in props}


def test_v0_is_untouched_and_the_audit_is_deterministic(world):
    again = au.run_audit(world["cards"], world["coarse"], world["sup"], world["pairs"])
    assert json.dumps(again, sort_keys=True) == json.dumps(world["audit"], sort_keys=True)
    v0 = [json.loads(l) for l in (FINE / "fine_v0.jsonl").read_text(encoding="utf-8").splitlines()]
    assert v0 == world["cards"] and len(v0) == 1634
    assert all("audit" not in c for c in v0)


def test_committed_outputs_match_a_fresh_run(world):
    import fine_audit
    counts = fine_audit.measure(world["audit"])
    stored = json.loads((FINE / "audit_v1.json").read_text(encoding="utf-8"))
    assert stored["counts"] == counts
    draft = [json.loads(l) for l in (FINE / "fine_v2_draft.jsonl").read_text(encoding="utf-8").splitlines()]
    assert draft == json.loads(json.dumps(world["draft"]))
    mig = json.loads((FINE / "fine_v1_to_v2_migration.json").read_text(encoding="utf-8"))
    assert mig["rows"] == json.loads(json.dumps(world["rows"]))


def test_governed_thresholds_are_documented():
    keys = [k for k in GOVERNED if k.startswith("fineaudit.")]
    assert len(keys) >= 9
    for k in keys:
        assert GOVERNED[k]["source"].strip().startswith(("LI.84", "LI.")), k
    assert governed("fineaudit.support_protect") == 5


# ---- batches ----
@pytest.fixture(scope="module")
def batches(world):
    tasks = at.build_tasks(world["cards"], world["coarse"], world["audit"], world["sup"])
    parts, manifest = at.build_batches(tasks)
    return tasks, parts, manifest


def test_batches_are_25_tasks_valid_and_in_the_manifest(batches):
    tasks, parts, manifest = batches
    header = json.loads(parts[0][0])
    assert header["task_type"] == "fine_audit" and header["prefix"] == (ROOT / "prompts" / "fine_audit.v1.md").read_text(encoding="utf-8")
    n = 0
    for p, lines in parts.items():
        assert 1 <= len(lines) - 1 <= 25 and json.loads(lines[0]) == header
        for l in lines[1:]:
            t = validate_task(json.loads(l))
            assert t["task_id"] in manifest and "_meta" not in t and t["allowed_verdicts"]
            n += 1
    assert n == len(tasks) == len(manifest)
    assert all(len(lines) - 1 == 25 for p, lines in parts.items() if p < len(parts) - 1)


def test_committed_batch_inputs_equal_the_built_ones(batches):
    _, parts, manifest = batches
    d = ROOT / "data" / "answers" / "fine_audit_v1" / "inputs"
    for p, lines in parts.items():
        assert (d / f"fine_audit.v1.part{p}.jsonl").read_text(encoding="utf-8") == "\n".join(lines) + "\n"
    assert json.loads((d / "fine_audit.v1.manifest.json").read_text(encoding="utf-8")) == manifest


def test_runner_input_hides_roles_and_rule_evidence_for_prune_questions(batches):
    tasks, _, _ = batches
    for t in tasks:
        assert "role" not in json.dumps(t["input"]) and "probe" not in json.dumps(t["input"])
        if t["input"]["question"] == "prune":
            assert "flags" not in t["input"]


def test_probe_and_check_samples_are_what_they_say(world, batches):
    tasks, _, _ = batches
    dom = world["audit"]["domains"]
    probes = [t for t in tasks if t["_meta"]["role"] == "probe"]
    assert 0 < len(probes) <= at.PROBE_SIZE
    assert all(dom[t["_meta"]["key"]]["verdict"] == "keep" and dom[t["_meta"]["key"]]["support"] == 0 for t in probes)
    checks = [t for t in tasks if t["_meta"]["role"] == "check"]
    assert {t["_meta"]["question"] for t in checks} >= {"prune", "reparent"}
    for t in checks:
        assert t["_meta"]["proposal"] in t["allowed_verdicts"]


def _answers(batch_lines, pick):
    header = json.loads(batch_lines[0])
    out = []
    for l in batch_lines[1:]:
        t = json.loads(l)
        out.append(json.dumps({"task_id": t["task_id"], "task_type": t["task_type"], "input_hash": t["input_hash"], "variant": t["variant"], "model": header["model"],
                               "prompt_version": t["prompt_version"], "verdict": pick(t), "reason": "test"}))
    return out


def test_answers_validate_and_a_bad_verdict_is_rejected(batches):
    _, parts, _ = batches
    ok = _answers(parts[0], lambda t: t["allowed_verdicts"][0])
    assert validate_answers(parts[0], ok) == []
    bad = _answers(parts[0], lambda t: "reparent:c.nonexistent")
    assert any("not in" in e for e in validate_answers(parts[0], bad))


def test_ingest_applies_runner_verdicts(world, batches):
    tasks, parts, manifest = batches
    verdicts = {}
    for t in tasks:
        m = t["_meta"]
        if m["role"] == "borderline" and m["question"] == "reparent":
            verdicts[t["task_id"]] = next((v for v in t["allowed_verdicts"] if v.startswith("reparent:")), "keep_provisional")
        elif m["role"] == "borderline" and m["question"] == "prune":
            verdicts[t["task_id"]] = "prune"
        elif m["role"] == "borderline" and m["question"] == "merge":
            verdicts[t["task_id"]] = t["allowed_verdicts"][0]
        elif m["role"] == "check":
            verdicts[t["task_id"]] = m["proposal"]
        elif m["role"] == "probe":
            verdicts[t["task_id"]] = "keep"
    decisions, check, probe, _ = at.decisions_from(verdicts, manifest)
    assert decisions and all(v.endswith("agree") for v in check) and set(probe) == {"keep"}
    draft, rows = ad.apply_audit(world["cards"], world["audit"], decisions)
    assert ad.graph_problems(draft, rows, world["coarse"]) == []
    assert sum(r["status"] == "pending_review" for r in rows) < sum(r["status"] == "pending_review" for r in world["rows"])
    assert sum(r["action"] == "pruned" for r in rows) > sum(r["action"] == "pruned" for r in world["rows"])
    by = {c["id"]: c for c in draft}
    for (kind, key), v in decisions.items():
        if kind == "reparent" and v.startswith("reparent:") and key in by:
            assert au.upstream_ids(by[key]) == [v.split(":", 1)[1]]


def test_merge_into_a_pruned_domain_is_not_applied(world):
    pairs = [p for p in world["audit"]["duplicates"]["fine_pairs"] if not p["identical"]][:1]
    p = pairs[0]
    decisions = {("prune", p["keep"]): "prune", ("merge", f"{p['keep']}|{p['absorb']}"): f"merge_into:{p['keep']}"}
    draft, rows = ad.apply_audit(world["cards"], world["audit"], decisions)
    by = {r["old"]: r for r in rows}
    assert by[p["keep"]]["action"] == "pruned" and by[p["absorb"]]["action"] == "keep"
    assert ad.graph_problems(draft, rows, world["coarse"]) == []


# ---- counterexamples: what must not be flagged or moved ----
def test_a_well_supported_ordinary_domain_is_not_flagged(world):
    d = world["audit"]["domains"]["f.accident"]
    assert d["support"] >= 5 and d["verdict"] == "keep" and not d["classes"]
    assert not [f for f in d["flags"] if f["severity"] != "info"]
    row = next(r for r in world["rows"] if r["old"] == "f.accident")
    assert row["action"] == "keep" and row["status"] == "applied"


def test_no_heavily_supported_domain_is_pruned(world):
    for i, d in world["audit"]["domains"].items():
        if d["support"] >= governed("fineaudit.support_protect"):
            assert d["verdict"] != "prune", i


def test_a_keyword_on_a_supported_domain_is_review_never_prune():
    card = {"id": "f.x", "label": "thing", "description": "the order of offices in Ancient Rome", "anchors": [{"source": "wikidata", "code": "Q1", "label": "thing"}], "links": []}
    low = au.class_flags(card, 0)
    high = au.class_flags(card, 50)
    assert any(f["class"] == "historical" and f["severity"] == "prune" for f in low)
    assert all(f["severity"] != "prune" for f in high) and any(f["class"] == "historical" for f in high)


def test_structured_sources_are_never_keyword_flagged(world):
    d = world["audit"]["domains"]["f.decoration_interior_maintenance_repair"]
    assert not d["classes"] and d["verdict"] in ("keep", "review")
    for i, x in world["audit"]["domains"].items():
        if set(x["sources"]) <= {"atus", "esco_isco", "esco_skills", "onet", "openalex", "bls_cex"}:
            assert not x["classes"], i


def test_parented_domains_keep_their_field_parents(world):
    v0 = {c["id"]: c for c in world["cards"]}
    for c in world["draft"]:
        old = v0[c["id"]]
        if any(p.startswith("c.") for p in au.upstream_ids(old)):
            assert au.upstream_ids(c) == au.upstream_ids(old), c["id"]


def test_label_style_keeps_acronyms_and_does_not_invent_aliases():
    assert au.label_v2("Sports and exercise as part of job") == "Sports and exercise as part of job"
    assert au.label_v2("airline pilot") == "Airline pilot"
    assert au.label_v2("HH & personal mail") == "Household and personal mail"
    assert au.label_v2("Human Factors and Ergonomics") == "Human factors and ergonomics"
    assert au.label_v2("DNA testing") == "DNA testing"
