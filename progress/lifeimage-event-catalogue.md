# lifeimage-event-catalogue (resumable)
Goal: lifeImage/data/events/catalogue_v1.jsonl (~1500 statements) + heldout 10%; checks in lifeImage/tools/check_event_catalogue.py, test lifeImage/tests/test_event_catalogue.py.
Acceptance: coverage reqs per task brief; near-dup (>=0.9) < 2%.
Branch: wip/event-catalogue (from dc1f659 line). Authored source: lifeImage/data/events/catalogue_v1_src/*.txt
(line: code|fields|text; code = band digit 1-6, optional t|p (trivial|peak), optional ! (harm), optional @lang, optional :spanband digit).
Build: python3 lifeImage/tools/build_event_catalogue.py ; check: python3 lifeImage/tools/check_event_catalogue.py
Status: started; predictions written.
