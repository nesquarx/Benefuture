"""Migrates data/library/event_types_v3.jsonl to the migration fixture tests/fixtures/event_types_v4_v3_migration.jsonl and writes bank_v4_gaps.json (LI.120). Idempotent; invents nothing.
The migrated entries have no domains, so they are never written to the bank (`event_types_v4.jsonl`) or the candidates: a bank entry must be drawable (domains), and the final matcher fills the bank."""
import json
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lifeimage import bank_v4 as b  # noqa: E402

v3 = b.load(b.V3)
migrated = [b.validate_event_type_v4(b.migrate_v3(e)) for e in v3]
v4, cands = b.admit_bank(migrated)  # LI.121: below-floor or confidence-less entries go to the candidates file, never the bank
FIXTURE = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "event_types_v4_v3_migration.jsonl"
FIXTURE.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in v4), encoding="utf-8")
gaps = b.gap_report(v4, cands)
gaps["map_ready"] = b.map_ready_counts(v4)
b.GAPS.write_text(json.dumps(gaps, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
for d in gaps["degraded"]:
    warnings.warn(f"DEGRADED {d['mechanism']}: {d['substitute']} ({d['entries']} entries): {d['reason']}")
print(json.dumps(gaps["map_ready"]))
