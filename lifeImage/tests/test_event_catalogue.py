"""Coverage and schema tests for the wave-1 event statement catalogue (LI.76, LI.77): see tools/check_event_catalogue.py for the requirements."""
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))

import check_event_catalogue as chk  # noqa: E402


def rows():
    dev, held = chk.load("catalogue_v1.jsonl"), chk.load("catalogue_v1_heldout.jsonl")
    return dev, held, dev + held


def test_coverage_requirements():
    dev, held, union = rows()
    assert chk.coverage_problems(dev) == []
    assert chk.coverage_problems(union) == []


def test_schema_and_ids():
    dev, held, union = rows()
    assert chk.schema_problems(union) == []
    assert not {r["id"] for r in dev} & {r["id"] for r in held}
    assert all(r["wave"] == 1 for r in union)


def test_heldout_is_ten_percent_with_recorded_seed():
    dev, held, union = rows()
    assert abs(len(held) / len(union) - 0.1) < 0.005
    assert len({r["heldout_seed"] for r in held}) == 1


def test_languages_and_harm_and_duplicates():
    dev, held, union = rows()
    langs = Counter(r["lang"] for r in union)
    assert set(langs) - {"en"} == chk.LANGS
    assert 0.035 <= sum(v for k, v in langs.items() if k != "en") / len(union) <= 0.07
    assert sum(r["harm"] for r in union) / len(union) >= 0.15
    assert chk.dup_rate(union) < 0.02


def test_seeded_rows_record_their_source_record():
    dev, held, union = rows()
    seeded = [r for r in union if r["source"] == "seeded"]
    assert {r["seed"]["db"] for r in seeded} >= {"atus", "esco_isco", "onet", "candidates_v0"}
    assert all(r["seed"]["record"] for r in seeded)


def test_build_is_deterministic(tmp_path):
    import build_event_catalogue as b
    a, errs = b.load_authored()
    assert not errs
    first = [r["id"] for r in a]
    assert first == [r["id"] for r in b.load_authored()[0]]
