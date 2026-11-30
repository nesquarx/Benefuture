# Life Image label_map dispatch

Status: blocked before launch. No Agent tool is available to the dispatcher, so `lifeimage-runner` subagents could not be started.

Counts (checked 2026-11-30):
- main: 0/204 answered (no `.answers.jsonl` files exist)
- check: 0/21 answered
- total pending: 225

Done: none
Pending: all 225 batches
- main: `label_map.v1.wave1.part0.jsonl` to `label_map.v1.wave1.part203.jsonl`
- check: `label_map.v1.wave1.check.part0.jsonl` to `label_map.v1.wave1.check.part20.jsonl`
Failed: none

Next step for the lead: run the dispatcher from a session that has the Agent tool with `subagent_type "lifeimage-runner"`, launching at most 15 at a time, main batches first, then check batches.
