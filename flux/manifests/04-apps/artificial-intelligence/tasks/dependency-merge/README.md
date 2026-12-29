# dependency-merge-sweep

> **Navigation**: [← Back to Agent Tasks README](../README.md)

## Overview

Second stage of the dependency-review pipeline, 24 minutes behind the
[:23 review sweep](../dependency-review) (`git-agent`) and acting on its
output (schedules live in each CronJob manifest):

```text
:23  dependency-review-sweep  (git-agent)     verdicts, labels, approvals
:47  dependency-merge-sweep    (homelab-agent) merge green, triage the rest
```

## Phase A: merge what the review passed

Mechanical gates (runner, no LLM), in order:

1. **infra-class hard block**, branch/title match against `INFRA_KEYWORDS`
   (talos, siderolabs, kubelet, authentik, tailscale, litellm, cnpg,
   longhorn, rabbitmq, redis, kube-prometheus). Label-independent: a
   Talos-class bump can reboot the cluster these agents run on, so it never
   reaches the merge list even if mislabeled.
2. `agent-review:pass` label present (the sweep recomputes the whole
   `agent-review:*` set every run, stale flags come off automatically)
3. **no** `agent-review:major` / `agent-review:infra` flag; those merges
   stay with the operator, always
4. review note's `reviewed-sha` matches the current MR head, retargeted MRs
   go back to the review sweep, never merged stale
5. update type in `MERGE_UPDATE_TYPES` (default `digest,patch,minor`)
6. `detailed_merge_status` mergeable, no conflicts
7. head-sha pipeline `success`
8. approved (if the approvals API says otherwise)

Only then does the **homelab-agent** get the candidate list for go/no-go:
cluster health check via its tools, package-sanity pass, skip-on-doubt. The
runner executes the merges it approves (`should_remove_source_branch`).
With `A2A_URL` unreachable, nothing merges, no unjudged merges, ever.

## Phase B: daily triage digest → Discord

Everything NOT merged gets handed to the homelab-agent once a day. It posts
one digest to Discord `#notifications` (its own discord-mcp tools, guild
`996790779257290772`, same channel as the other scheduled reports):
ready-to-merge / decide / waiting / stuck.

The gate is `DIGEST_HOUR_UTC = 13` in `src/invoke.py`: the digest fires on
the sweep run that lands in UTC hour 13. With the every-6h Denver schedule
(`47 */6 * * *`, `timeZone: America/Denver`) that is the 06:47
America/Denver run while Denver is on MST (13:47 UTC); under MDT no run
lands in UTC hour 13 and the digest goes quiet until the clocks change
(code-side gap, carried from the pre-slowdown hourly schedule). The runner only accepts the
merge as delivered when the agent's `send_message` actually succeeded and
the confirmation JSON says so.

## Configuration

Values live in `cronjob.yaml` (or `invoke.py` defaults); notes here:

| env                  | notes                                                          |
| -------------------- | -------------------------------------------------------------- |
| `MERGE_UPDATE_TYPES` | the auto-merge line; majors/infra are hard-excluded regardless |
| `DRY_RUN`            | log actions, mutate nothing                                    |
| `A2A_URL`            | empty = no merges (review-only)                                |

## Secrets

Reuses the sibling task's OnePasswordItem
(`dependency-review-secrets` → `vaults/Secrets/items/gitlab-mcp-secrets`).
The token must hold merge rights on the project; if protected-branch rules
reject the merge, the job logs the 403 and the MR lands in the digest.

## Troubleshooting

```bash
kubectl get cronjob dependency-merge-sweep -n agent-tasks
kubectl get jobs -n agent-tasks
kubectl logs -n agent-tasks job/<job-name>
```
