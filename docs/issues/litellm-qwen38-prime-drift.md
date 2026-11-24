---
title: "litellm qwen3.8-prime model group 404s hourly (upstream model does not exist)"
kind: bug
status: open
severity: low
source: agent
found_at: 2026-11-23
found_by: sustained-run handoff
area: agents
slice: afk
---

# litellm qwen3.8-prime model group 404s hourly (upstream model does not exist)

## Problem / desired state

`litellm.yml` maps model group `qwen3.8-prime` to
`openai/qwen/qwen3.8-max` on Prime Inference (`api.pinference.ai`). The
upstream model does not exist: every call 404s with model_not_found, ~8 log
lines per hour — recurring noise in every broker log window and incident
analysis.

Nothing in the repo consumes the group: no kagent ModelConfig, no task
runner, no gatus probe references it (repo-wide grep). Dead config
generating noise.

## Repro

Read-only: `kubectl logs -n litellm deploy/litellm --since=2h | grep qwen`
shows the hourly 404 probe lines. The upstream 404 is deterministic for the
configured model id.

## Acceptance

- No `model_not_found` 404s for `qwen3.8-prime` in litellm pod logs over a
  multi-hour window after the change rolls, or the entry is gone from
  `litellm.yml`.

## Feedback loop

- `pre-commit run --files` on `litellm.yml`
- `helm template` / Flux local render of the litellm HelmRelease
- Post-merge read-only log check (the window above)

## Implementation hint

Config-only. Drop the `qwen3.8-prime` entry (preferred — nothing consumes
it), or correct the model id if a qwen group on Prime Inference is actually
wanted. Either way the hourly 404 probe noise dies with the entry.

## Notes

The litellm HelmRelease is currently wedged (Ready=False since 2026-11-21 on
the missing `openzim-mcp-secrets` vault item — operator-gated, carried in the
run's escalations). This change lands in git and rolls when the HelmRelease
unwedges; it does not depend on the unwedge to be correct. Evidence:
broker-health investigation 2026-11-23 (hourly exception timeline, provider
map) — Mac-local scratch, not durable.
