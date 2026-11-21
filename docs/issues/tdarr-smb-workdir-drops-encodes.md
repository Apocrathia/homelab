---
title: "tdarr: SMB-mounted workdir drops full encodes at final file close"
kind: bug
status: open
severity: low
source: review
found_at: 2026-11-21
found_by: agent
area: storage
slice: afk
---

# tdarr: SMB-mounted workdir drops full encodes at final file close

## Problem / desired state

tdarr runs its transcode workdirs AND its library on SMB CSI mounts
(`//storage.services.apocrathia.com/Random`, `/Video`). Full encodes —
hours of CPU — die at the final file close with `EAGAIN` / `Host is down`.
The 2026-11-21 re-triage of tdarr's residual failures counted ~12 such
losses in the fresh sample (see
[tdarr-flows-residual-failures](./tdarr-flows-residual-failures.md) notes).
The work is wasted, not resumed: a requeued retry re-encodes from scratch.

Desired state: transcode scratch lives on local storage (Longhorn), only
the finished artifact crosses to the SMB library. The final-close path
stops being the failure point.

## Repro

Read-only, from the server pod's jobsjsondb (sqlite, mode=ro):

- Error reports ending in `EAGAIN` / `Host is down` at file close, after
  full encode durations (the re-triage's evidence index:
  `.scratch/ledger-clearout/tdarr-retriage-2026-11-21.md`, SMB class).
- Both the workdir and library mounts resolve to the SMB CSI driver
  (`kubectl -n tdarr get pod -o yaml | grep -A2 mounts`).

## Acceptance

- [ ] tdarr transcode workdirs on a Longhorn PVC (local), library unchanged.
- [ ] A fresh sample of jobsjsondb shows no new `EAGAIN` / `Host is down`
      close failures over a multi-week window.
- [ ] Flows/README documents the workdir placement.

## Feedback loop

- `kustomize build flux/manifests/04-apps/media/management/tdarr` (render).
- Read-only jobsjsondb sample (the re-triage's query pattern).
- `kubectl -n tdarr get pvc` (scratch PVC bound, library mounts unchanged).

## Implementation hint

tdarr server HelmRelease values: add a Longhorn-backed scratch volume for
the transcode directory (the generic-app storage pattern), keep the library
on the existing SMB mounts. Check tdarr's config for the transcode-cache
path knob first.

## Notes

- Filed from the 2026-11-21 re-triage (its "SMB reliability" follow-up
  recommendation); the growers fix shipped separately as
  [!6215](https://gitlab.com/Apocrathia/homelab/-/merge_requests/6215).
