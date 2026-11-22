# agent-supervisor

> **Navigation**: [← Back to Agent Tasks README](../README.md)

## Overview

The hourly **supervisor** of the homelab development loop (the "self-improve
lap"). It watches the MR board, detects what merged since the last check,
triages the work queue, and publishes one ranked snapshot to a durable queue
home every hour. This is the **hybrid** model agreed with the operator:

| Layer             | Owner                                | Does                                                                       |
| ----------------- | ------------------------------------ | -------------------------------------------------------------------------- |
| cluster (this)    | `agent-supervisor` CronJob, hourly   | supervision, triage, read-only API checks                                  |
| laptop / sessions | checkout-backed prime-agent sessions | implementation laps with local gates (worktrees, pre-commit, MR authoring) |

The supervisor automates the babysitting so nobody has to whip an agent (or
the operator) around to check MR states hour by hour.

## Why this shape (the run-loop lesson)

`run-loop-agent-invoke/` is the prior attempt at a constant in-cluster loop:
born suspended and never enabled (123 days, zero fires). Its ceiling was
`mode=scout` — in-cluster A2A has no git checkout, so it could only post
Discord summaries and propose issues the operator had to file by hand. No
durable output, no authority, nothing worth enabling.

This task does not repeat that: it ships **live** with a job that is worth
enabling — API-level supervision the laptop does not need to do — and a
durable, operator-readable output home. Implementation still stays with
checkout-backed sessions; that ceiling is a design line, not a compromise
here.

## What one tick does

1. **Find the queue issue** (GitLab, label `agent-supervisor`); create it on
   first run. The issue body is machine-owned state.
2. **Collect facts** (GitLab REST, deterministic): open MRs with head-pipeline
   status, MRs merged since the last `checked-at:` marker, failed pipelines
   on the default branch.
3. **Judge** (homelab-agent over kagent A2A): triage the board, annotate
   merged-since-last, escalate failures, carry the queue forward. The agent
   may pull extra detail read-only (git-agent, k8s-agent).
4. **Publish**: the runner validates the queue json and rewrites the queue
   issue body in place. Edit history is the archive.

```text
:11  agent-supervisor           (homelab-agent)  queue snapshot, hourly
:23  dependency-review-sweep    (git-agent)      verdicts, labels, approvals
:47  dependency-merge-sweep     (homelab-agent)  merge green, triage the rest
```

## Output (the queue home)

One GitLab issue in `Apocrathia/homelab`, titled **Agent work queue**, label
`agent-supervisor`. Every tick rewrites the body:

- `checked-at:` — state marker; also the merged-since window start
- `Escalations` — act-now items, routed `operator` or `prime-session`
- `Watching` — open MRs and items not yet actionable
- `Merged since last check` — what landed, post-merge verification notes
- `Next actions` — operator-owned steps only

Chosen over the alternatives because it is durable (issue edit history),
readable on the operator's normal surface, and writable with the token the
sweeps already hold. Job logs are not durable (`successfulJobsHistoryLimit: 1`);
Discord is notify-only by repo convention (never the backlog system of
record); a repo file would need MR authoring, which is out of v1 scope. The
repo convention "agents do not create GitLab issues unless the operator
asks" is satisfied by this lap being that ask: one machine-owned ledger
issue, created once.

## Constraints (v1)

The constraint set is carried in the task prompt and enforced by the runner's
single-write surface:

- **Never merge or approve MRs.** Renovate-lane approvals belong to
  dependency-review; the supervisor has no merge authority at all.
- **No cluster mutation.** No `kubectl apply`/`delete`, no `flux reconcile`.
- **No implementation.** No commits, pushes, or MR authoring; those stay
  with checkout-backed prime-agent sessions.
- **No protected-path edits** (`.agents/**`, `.claude/**`, `.prime/agent/**`,
  `AGENTS.md`, `CLAUDE.md`, `talos/**`, `helm/generic-app/**`,
  `flux/manifests/01-bootstrap/**`).
- **Only write**: the queue issue body. On A2A failure the prior queue
  stands and the job fails loudly instead of writing a degraded record.

## Configuration

| env            | default                     | notes                               |
| -------------- | --------------------------- | ----------------------------------- |
| `A2A_URL`      | homelab-agent               | empty = no judgment, job fails      |
| `GITLAB_TOKEN` | `dependency-review-secrets` | needs MR reads + issue read/write   |
| `DRY_RUN`      | `false`                     | log the queue update, write nothing |

## Suspend / resume

```yaml
spec:
  suspend: true # in cronjob.yaml; Flux applies on the next reconcile
```

```bash
kubectl get cronjob agent-supervisor -n agent-tasks
kubectl get jobs -n agent-tasks
kubectl logs -n agent-tasks job/<job-name>
```

Ships `suspend: false` (live) — the point of the lap. The first fire lands
within the hour of the merge rolling out.
