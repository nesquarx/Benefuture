# lifeimage-life-cooccurrence (resumable) -- DONE 2026-11-30 (merged into claude/inspiring-cannon-uxvdxq at eea6b16)
Goal: life-level co-occurrence signal for the LI.60 placement clean-up: person-year field-pair counts from the event generator, Dice and lift, combined view with label_cooccurrence_v1 (rolled up). No layout change.
Branch: wip/life-cooccurrence (from 919f565). Files: lifeImage/lifeimage/cooccurrence.py, eventgen/governed.py (cooccurrence.*), tests/test_cooccurrence.py, data/coarse/life_cooccurrence_{v1.json,predictions.md}.
Done: pre-registration.
Done also: module, probe tests, scale run (79 s, 70k), outcome recorded. Next: full pytest, merge, push.
Resume: cd lifeImage && python3 -m pytest -q tests/test_cooccurrence.py ; python3 -m lifeimage.cooccurrence --people 10000
