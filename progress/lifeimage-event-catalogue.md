# lifeimage-event-catalogue (resumable) -- DONE 2026-11-30 (merged into claude/inspiring-cannon-uxvdxq at a4dd0a6)
Goal: lifeImage/data/events/catalogue_v1.jsonl (+ heldout) per task brief and LI.77 (waves, seed provenance, WAVES.md).
Built: python3 lifeImage/tools/build_event_catalogue.py ; check: python3 lifeImage/tools/check_event_catalogue.py --report ; test: cd lifeImage && python3 -m pytest -q tests/test_event_catalogue.py
Authored source: lifeImage/data/events/catalogue_v1_src/*.txt (code|fields|text).
Result: 2007 rows (1806 dev, 201 held out, seed 20261130); all requirements met; dup rate 0.0; see catalogue_v1_predictions.md outcome.
Status: done; next merge to claude/inspiring-cannon-uxvdxq after full lifeImage pytest green, push, delete wip/event-catalogue.
