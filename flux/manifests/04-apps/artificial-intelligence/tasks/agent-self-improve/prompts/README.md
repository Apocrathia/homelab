# agent-self-improve prompts

`task.md` is one full self-improve iteration, ported from
`.agents/skills/self-improve/SKILL.md` for a cluster agent: find work
(debt-first, read-only), pick ONE AFK-safe item, implement it via the
GitLab API (branch `agent/<slug>`, one MR), gate on the MR's CI pipeline,
and return the iteration json block. The authority and constraint set (MR
authoring yes; merge/approve/cluster-mutation/protected-paths/others'
branches never; empty-pass valid) lives in the prompt text — the runner
never grants those actions and verifies the claimed MR exists in the
`agent/*` lane before logging it.

`continuation.md` handles follow-up turns (finish the current step, return
the json block only when the iteration is complete).

> **Navigation**: [← Back to agent-self-improve README](../README.md)
