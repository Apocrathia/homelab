# ruff: noqa: S101
"""Runnable checks for the agent-self-improve runner (pure logic, no network).

Run from src/: uv run python selfcheck.py
"""

from datetime import UTC, datetime, timedelta

import invoke as inv

# --- iteration block parse + validate -------------------------------------------

agent_text = """
Iteration complete.

```json
{
  "summary": "picked the doc-line-length issue; MR opened, pipeline green",
  "iteration": {
    "outcome": "opened",
    "item": "doc-line-length cleanup",
    "source": "docs/issues/doc-line-length-slop.md",
    "branch": "agent/docs-line-length-cleanup",
    "mr": "6249",
    "note": "trimmed 3 files | pipeline 9871 passed"
  },
  "escalations": [
    {"item": "main pipeline failed", "why": "post-merge lint gate", "action": "operator", "evidence": "pipeline 12345"}
  ],
  "next_actions": ["review the failed pipeline", "kick a prime session for the talos bump"]
}
```
"""
iteration = inv.validate_iteration(inv.parse_iteration_block(agent_text))
assert iteration["summary"].startswith("picked the doc-line")
it = iteration["iteration"]
assert it["outcome"] == "opened"
assert it["mr"] == 6249  # int-coerced from string
assert it["branch"] == "agent/docs-line-length-cleanup"
assert iteration["escalations"][0]["action"] == "operator"
assert len(iteration["next_actions"]) == 2

# empty-pass shape; mr null; padding rows dropped; routing fallback
empty = inv.validate_iteration(
    inv.parse_iteration_block(
        'noise```json{"summary": "nothing eligible", "iteration": '
        '{"outcome": "empty-pass", "item": "no AFK-safe rows", "source": "", '
        '"branch": "", "mr": null, "note": "tier 1-2 all need cluster mutation"}, '
        '"escalations": ['
        '{"item": "x", "why": "y", "action": "spaceship", "evidence": "z"},'
        '{"item": 1, "why": "bad", "action": "operator", "evidence": "e"}],'
        '"next_actions": []}```'
    )
)
assert empty["iteration"]["outcome"] == "empty-pass"
assert empty["iteration"]["mr"] is None
assert empty["escalations"][0]["action"] == "operator"
assert len(empty["escalations"]) == 1

for bad in [
    None,
    [],
    {"no": "summary"},
    {"summary": ""},
    {"summary": "s"},
    {"summary": "s", "iteration": {"outcome": "winged it"}},
]:
    try:
        inv.validate_iteration(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(f"validate_iteration accepted {bad!r}")
assert inv.parse_iteration_block("no json here") is None
assert inv.parse_iteration_block("```json\n[1,2]\n```") is None  # list, not object
print("ITERATION PARSE/VALIDATE CHECKS PASS")

# --- body render + state round-trip ------------------------------------------

t1 = datetime(2026, 11, 22, 21, 11, 2, tzinfo=UTC)
body = inv.render_log_body(iteration, [], t1)
assert inv.LOG_MARKER in body
assert inv.parse_checked_at(body) == t1
claim = inv.parse_claim(body)
assert claim == {"branch": "agent/docs-line-length-cleanup", "mr": 6249, "taken_at": t1}
rows = inv.parse_log_rows(body)
assert len(rows) == 1 and rows[0]["outcome"] == "opened" and "!6249" in rows[0]["mr"]
assert "!6249" in body

# second tick: prior rows carried, capped; claim moves with the iteration
t2 = t1 + timedelta(hours=1)
advanced = {
    "summary": "pushed the lint fix; pipeline green",
    "iteration": {
        "outcome": "advanced",
        "item": "doc-line-length cleanup",
        "source": "MR !6249",
        "branch": "agent/docs-line-length-cleanup",
        "mr": 6249,
        "note": "yamllint clean",
    },
    "escalations": [],
    "next_actions": [],
}
body2 = inv.render_log_body(advanced, inv.parse_log_rows(body), t2)
assert inv.parse_checked_at(body2) == t2
rows2 = inv.parse_log_rows(body2)
assert len(rows2) == 2 and rows2[0]["outcome"] == "advanced" and rows2[1]["outcome"] == "opened"
assert inv.parse_claim(body2)["taken_at"] == t2

# empty-pass drops the claim line
body3 = inv.render_log_body(empty, inv.parse_log_rows(body2), t2 + timedelta(hours=1))
assert inv.parse_claim(body3) is None
rows3 = inv.parse_log_rows(body3)
assert len(rows3) == 3 and rows3[0]["outcome"] == "empty-pass"

# row cap: 15 max, oldest dropped
many = [
    {"at": f"2026-11-01T0{i}:00:00+00:00", "outcome": "opened", "item": f"item {i}", "mr": "-", "note": "n"}
    for i in range(20)
]
body4 = inv.render_log_body(iteration, many, t2)
assert len(inv.parse_log_rows(body4)) == inv.MAX_LOG_ROWS

pending = inv.pending_body("first iteration pending")
assert inv.LOG_MARKER in pending
assert inv.parse_checked_at(pending) is None  # pending -> first-run window
assert inv.parse_claim(pending) is None
assert inv.parse_log_rows(pending) == []
assert inv.parse_checked_at("") is None
assert inv.parse_checked_at("checked-at: not-a-date") is None
print("BODY RENDER/STATE CHECKS PASS")
