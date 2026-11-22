# agent-supervisor prompts

`task.md` is the hourly supervisor turn: triage the MR-board fact sheet,
annotate merged-since-last, escalate failures, carry the queue forward,
and return the queue json block. The constraint set (no merges, no
approvals, no cluster mutation, no implementation) lives in the prompt
text — the runner never grants those actions.

`continuation.md` handles follow-up turns (context rollover, pending
read-only checks).

> **Navigation**: [← Back to agent-supervisor README](../README.md)
