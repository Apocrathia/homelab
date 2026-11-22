# ruff: noqa: S101
"""Runnable checks for the agent-supervisor runner (pure logic, no network).

Run from src/: uv run python selfcheck.py
"""

from datetime import UTC, datetime

import invoke as inv

# --- queue block parse + validate -------------------------------------------

agent_text = """
Here is the triage.

```json
{
  "summary": "board quiet; main pipeline red on the talos bump",
  "escalations": [
    {"item": "main pipeline failed", "why": "post-merge lint gate", "action": "operator", "evidence": "pipeline 12345"}
  ],
  "watching": [{"item": "!5820", "why": "agent-review:pass, merge window"}],
  "merged_notes": [{"iid": "5818", "title": "policy promotion", "note": "watch Flux roll"}],
  "next_actions": ["review the failed pipeline", "kick a prime session for the lint fix"]
}
```
"""
queue = inv.validate_queue(inv.parse_queue_block(agent_text))
assert queue["summary"].startswith("board quiet")
assert queue["escalations"][0]["action"] == "operator"
assert queue["merged_notes"][0]["iid"] == 5818  # int-coerced from string
assert len(queue["next_actions"]) == 2

# unknown routing falls back to operator; padding rows are dropped
queue2 = inv.validate_queue(
    inv.parse_queue_block(
        'noise```json{"summary": "s", "escalations": ['
        '{"item": "x", "why": "y", "action": "spaceship", "evidence": "z"},'
        '{"item": 1, "why": "bad", "action": "operator", "evidence": "e"}],'
        '"watching": [], "merged_notes": [], "next_actions": []}```'
    )
)
assert queue2["escalations"][0]["action"] == "operator"
assert len(queue2["escalations"]) == 1

for bad in [None, [], {"no": "summary"}, {"summary": ""}]:
    try:
        inv.validate_queue(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"validate_queue accepted {bad!r}")
assert inv.parse_queue_block("no json here") is None
assert inv.parse_queue_block("```json\n[1,2]\n```") is None  # list, not object
print("QUEUE PARSE/VALIDATE CHECKS PASS")

# --- body render + state round-trip ------------------------------------------

t1 = datetime(2026, 11, 22, 21, 11, 2, tzinfo=UTC)
body = inv.render_queue_body(queue, t1)
assert inv.QUEUE_MARKER in body
assert inv.parse_checked_at(body) == t1
assert "!5818" in body and "5818" in body
t2 = datetime(2026, 11, 22, 22, 11, 2, tzinfo=UTC)
assert inv.parse_checked_at(inv.render_queue_body(queue, t2)) == t2

pending = inv.pending_body("first tick pending")
assert inv.QUEUE_MARKER in pending
assert inv.parse_checked_at(pending) is None  # pending -> first-run window
assert inv.parse_checked_at("") is None
assert inv.parse_checked_at("checked-at: not-a-date") is None
print("BODY RENDER/STATE CHECKS PASS")
