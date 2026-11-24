---
title: "self-improvement: a mid-flight scripts ConfigMap roll wedges the k8s retry pod"
kind: bug
status: open
severity: medium
source: agent
found_at: 2026-11-23
found_by: sustained-run handoff
area: agents
slice: afk
---

# self-improvement: a mid-flight scripts ConfigMap roll wedges the k8s retry pod

## Problem / desired state

The self-improvement runner ConfigMap is kustomize-generated with a
hash-suffixed name, and the CronJob's pod template pins that exact name. When
Flux rolls the ConfigMap while a job is active, the old ConfigMap is deleted
and the k8s `backoffLimit` retry pod can never mount it:

`MountVolume.SetUp failed for volume "scripts": configmap
"self-improvement-scripts-877c8cdm2t" not found` — pod stuck
Pending/Init:PodInitializing indefinitely; the job burns to
DeadlineExceeded (90m) counting a failure it can never attempt.

Observed live on the 2026-11-23 22:11Z fire: attempt 1 format-failed on the
old parser, !6269 merged 22:15:56Z, Flux rolled the ConfigMap at 22:25:25Z
(new `5d62tk86h5`, old deleted in the same roll), retry pod `-b8vxb` wedged
on the deleted name, job terminal DeadlineExceeded 23:41:02Z — a full tick
lost plus a dead-weight pod for ~70 minutes.

## Repro

Roll the scripts ConfigMap (any merge touching
`tasks/self-improvement/src/`) while a self-improvement job is mid-run; the
job's retry pod pins the pre-roll ConfigMap name.

## Acceptance

- A ConfigMap roll during an active job no longer orphans the retry: the
  retry pod mounts and runs, or the job fails fast without a wedged pod.
- No pod stuck on `MountVolume.SetUp` across a roll (live check or simulated
  via renders).

## Feedback loop

- `kustomize build flux/manifests/04-apps/artificial-intelligence/tasks/`
  twice with a content change: the scripts ConfigMap name the CronJob
  references must resolve in both builds (stable name), or the job template
  must not pin a hash-suffixed name.
- `pre-commit run --files` on touched files.

## Implementation hint

`disableNameSuffixHash: true` on the self-improvement scripts generator
trades the hash-roll guarantee (running pods keep their mounted content until
replaced) for retry survivability — for an hourly CronJob that re-creates
pods every tick, the trade is fine. Alternatively restructure the retry so it
does not depend on the pinned volume name.

## Notes

Distinct from the parse bugs (!6269 fixed) and the busy-session retry
(!6264 merged): those were runner-logic; this is the k8s object shape.
Evidence: the 22:11Z fire timeline in the 2026-11-23 self-improvement watch
(Mac-local scratch; durable refs: !6269 merge 2026-11-23T22:15:56Z,
ConfigMap `5d62tk86h5` created 22:25:25Z, job `self-improvement-29924531`
Failed 23:41:02Z DeadlineExceeded).
