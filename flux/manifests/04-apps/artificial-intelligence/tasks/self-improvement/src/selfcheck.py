# ruff: noqa: S101
"""Runnable checks for the self-improvement runner (pure logic, no network).

Run from src/: uv run python selfcheck.py
"""

import asyncio
import io
import json
import logging
from datetime import UTC, datetime, timedelta

from a2a.utils.errors import UnsupportedOperationError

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
    "mr": "4242",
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
assert it["mr"] == 4242  # int-coerced from string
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

# --- reply-parse robustness (2026-11-23 19:11Z format-fail lessons) -----------
# Both pod attempts exited "no iteration json block" on replies that ENDED in
# a valid-looking block: the parsed text is every turn joined together, and
# the old first-match fence regex let an earlier turn's draft shadow the
# final block; tag-case variance and fences inside string values broke it too.

final_obj = {
    "summary": "blocked: gitlab route dead, mirror reads only",
    "iteration": {
        "outcome": "blocked",
        "item": "refresh the github mirror",
        "source": "signal",
        "branch": "",
        "mr": None,
        "note": "mirror stale behind !5941",
    },
    "escalations": [],
    "next_actions": ["refresh the mirror"],
}
final_block = "```json\n" + json.dumps(final_obj, indent=1) + "\n```"
stale_draft = (
    "```json\n"
    + json.dumps(
        {
            "summary": "draft from turn 3",
            "iteration": {
                "outcome": "blocked",
                "item": "old item",
                "source": "s",
                "branch": "",
                "mr": None,
                "note": "n",
            },
            "escalations": [],
            "next_actions": [],
        }
    )
    + "\n```"
)

# an earlier turn's fenced draft — invalid json — must not shadow the final block
draft_shadow = (
    "Working the queue; draft so far:\n\n```json\n"
    '{"summary": "wip", "iteration": {"outcome": ..., "item": "x"},}\n```.\n\nTurn 8, final:\n\n' + final_block + "\n"
)
assert inv.parse_iteration_block(draft_shadow) == final_obj
# a VALID but stale earlier draft loses to the final block too
assert inv.parse_iteration_block(stale_draft + "\n" + final_block + "\n") == final_obj

# `}` + whitespace + a fence INSIDE a string value truncated the old lazy capture
nested = inv.parse_iteration_block(
    "Checked the row format.\n\n```json\n"
    '{"summary": "blocked", "iteration": {"outcome": "blocked", "item": "mirror", "source": "signal", '
    '"branch": "", "mr": null, "note": "row ends with } ``` per the format"}, "escalations": [], '
    '"next_actions": ["x"]}\n```\n'
)
assert nested is not None and nested["iteration"]["note"].endswith("per the format")

# fence info tags: case and spelling variance
for tag in ("JSON", "jsonc", "json5"):
    assert inv.parse_iteration_block(f"```{tag}\n{json.dumps(final_obj)}\n```") == final_obj

# a json-tagged block beats a later bare fence (its own closer) adopting prose
assert inv.parse_iteration_block(final_block + '\n{"at": "2026-11-23T21:11:00+00:00"}\n') == final_obj

# trailing commas inside the block: the chronic near-miss shape
trailing = inv.parse_iteration_block(
    "```json\n"
    '{"summary": "blocked", "iteration": {"outcome": "blocked", "item": "mirror", "source": "s", '
    '"branch": "", "mr": null, "note": "n",}, "escalations": [], "next_actions": [],}\n```\n'
)
assert trailing is not None and inv.validate_iteration(trailing)["iteration"]["outcome"] == "blocked"

# the robust shapes still feed the schema unchanged
shadowed = inv.validate_iteration(inv.parse_iteration_block(draft_shadow))
assert shadowed["iteration"]["item"] == "refresh the github mirror"
# unfenced json stays a loud failure (the 18:11Z prose-dump class is a prompt bug, not a parser one)
assert inv.parse_iteration_block(json.dumps(final_obj)) is None

# parse failure logs the FULL reply at ERROR (the 300-char window hid the defect twice)
buf = io.StringIO()
handler = logging.StreamHandler(buf)
handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
inv.LOG.addHandler(handler)
try:
    inv.log_unparsed_reply(draft_shadow)
finally:
    inv.LOG.removeHandler(handler)
logged = buf.getvalue()
assert logged.startswith("ERROR no iteration json block in agent reply (full reply, ")
assert draft_shadow[:80] in logged and draft_shadow[-80:] in logged  # both ends of the reply
print("REPLY-PARSE ROBUSTNESS CHECKS PASS")

# --- body render + state round-trip ------------------------------------------

t1 = datetime(2026, 11, 22, 21, 11, 2, tzinfo=UTC)
body = inv.render_log_body(iteration, [], t1)
assert inv.LOG_MARKER in body
assert inv.parse_checked_at(body) == t1
claim = inv.parse_claim(body)
assert claim == {"branch": "agent/docs-line-length-cleanup", "mr": 4242, "taken_at": t1}
rows = inv.parse_log_rows(body)
assert len(rows) == 1 and rows[0]["outcome"] == "opened" and "!4242" in rows[0]["mr"]
assert "!4242" in body

# second tick: prior rows carried, capped; claim moves with the iteration
t2 = t1 + timedelta(hours=1)
advanced = {
    "summary": "pushed the lint fix; pipeline green",
    "iteration": {
        "outcome": "advanced",
        "item": "doc-line-length cleanup",
        "source": "MR !4242",
        "branch": "agent/docs-line-length-cleanup",
        "mr": 4242,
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


# --- busy-session wait/retry state machine -------------------------------------

# kagent's -32004 maps to UnsupportedOperationError; the ErrorInfo metadata
# rides along as exc.data.


def _busy_rejection() -> UnsupportedOperationError:
    return UnsupportedOperationError(
        "input was not accepted; retry after the session becomes available",
        data={"reason": "KAGENT_SEND_NOT_ACCEPTED", "retryAfterMs": "100"},
    )


# classifier: reason metadata, message fallback, and the lookalikes that must NOT retry
assert inv.is_busy_rejection(_busy_rejection())
assert inv.is_busy_rejection(
    UnsupportedOperationError("input was not accepted; the runtime is recovering from a crash")
)  # ErrRuntimeRecovering keeps the busy reason: retried
assert inv.is_busy_rejection(Exception("input was not accepted; retry after the session becomes available"))
assert not inv.is_busy_rejection(
    UnsupportedOperationError("resource conflict", data={"reason": "KAGENT_TURN_ACTIVE"})
)  # turn-active: kagent offers RevertSession, not a retry
assert not inv.is_busy_rejection(RuntimeError("connection reset by peer"))
assert not inv.is_busy_rejection(UnsupportedOperationError("this operation is not supported"))


class _Recorder:
    """Scripted A2A stream: per attempt, a list of steps (exception = raise, else yield)."""

    def __init__(self, script: list) -> None:
        self.script = script
        self.attempts = 0
        self.pauses: list[float] = []

    def make_stream(self):
        self.attempts += 1
        step = self.script[min(self.attempts, len(self.script)) - 1]
        steps = step if isinstance(step, list) else [step]

        async def gen():
            for item in steps:
                if isinstance(item, BaseException):
                    raise item
                yield item

        return gen()

    async def sleep(self, s: float) -> None:
        self.pauses.append(s)


async def _collect(rec: _Recorder, **kw) -> list:
    out = []
    async for ev in inv.send_with_busy_retry(rec.make_stream, sleep=rec.sleep, **kw):
        out.append(ev)
    return out


# rejection -> wait -> retry -> accepted
rec = _Recorder([_busy_rejection(), _busy_rejection(), ["e1", "e2"]])
events = asyncio.run(_collect(rec, interval_s=0.5, budget_s=2.0))
assert events == ["e1", "e2"]
assert rec.attempts == 3 and rec.pauses == [0.5, 0.5]

# rejection persisting past the budget -> the loud failure
rec = _Recorder([_busy_rejection()])
try:
    asyncio.run(_collect(rec, interval_s=0.5, budget_s=2.0))
except inv.SessionBusyTimeout as e:
    assert e.budget_s == 2.0 and e.waited_s == 2.0
else:
    raise AssertionError("persistent busy rejection did not raise SessionBusyTimeout")
assert rec.attempts == 5 and rec.pauses == [0.5, 0.5, 0.5, 0.5]

# other errors still fail fast (no blanket retry)
rec = _Recorder([RuntimeError("connection reset by peer")])
try:
    asyncio.run(_collect(rec, interval_s=0.5, budget_s=2.0))
except RuntimeError:
    pass
else:
    raise AssertionError("non-busy error was retried or swallowed")
assert rec.attempts == 1 and rec.pauses == []

# a rejection after events arrived is ambiguous: no restart (kagent's contract)
rec = _Recorder([["e1", _busy_rejection()]])
try:
    asyncio.run(_collect(rec, interval_s=0.5, budget_s=2.0))
except UnsupportedOperationError:
    pass
else:
    raise AssertionError("post-event rejection was retried or swallowed")
assert rec.attempts == 1 and rec.pauses == []
print("BUSY-SESSION RETRY CHECKS PASS")
