---
title: "Restore the comment tails and tenzir HR descriptions clipped by the 01a742033 purge"
kind: bug
status: open
severity: low
source: review
found_at: 2026-11-20
found_by: sustained-run handoff
slice: afk
---

# Restore the comment tails and tenzir HR descriptions clipped by the 01a742033 purge

## Problem / desired state

The 2026-11-19 repo-wide comment purge (`01a742033`) clipped 82 comment tails
mid-sentence and truncated 4 tenzir HelmRelease description fields. The
damage audit (2026-11-20, against pre-image `01a742033^` = `02c0c25af`)
verified the clips and queued a coordinated restore lap; it never ran. The
tails are still on main (checked 2026-11-23): e.g. tenzir
`clickhouse/cluster.yaml` ("operator decision, supersedes..." tail), tenzir
`secret.yaml` ("this is the item's only render" tail), the enrichment
`fleet-assets-pull.tql` comments.

Desired state: clipped comments either restored from the pre-image where the
sentence still carries value, or the stub removed entirely where it does
not. No value changes.

## Repro

Extract `01a742033^` and diff comment lines for the affected files; the
audit's method (language-aware comment stripping + line-diff classification)
found the 82 spots.

## Acceptance

- No comment ends mid-sentence from the purge clip set (spot-check the
  audit's worst offenders plus a sweep of the same shape).
- The 4 tenzir HelmRelease description fields read whole.
- Values and renders unchanged (`kustomize build` diff limited to
  comments/descriptions).

## Feedback loop

- `git diff 02c0c25af -- <files>` shows comment-only restoration
- `pre-commit run --files` on touched files

## Implementation hint

The audit report (Mac-local scratch) indexes the worst offenders; the method
is reproducible from git alone: diff each purge-touched file against
`02c0c25af`, filter comment-only hunks, restore per spot. Judgment per spot:
restore if the sentence explains a load-bearing decision, drop if it was
narration.

## Notes

The audit's other follow-ups (the two `--timeout=3600s` restorations in
`helm/cnpg-data-restore/README.md`) are already fixed on main — do not redo.
Durable refs: purge commit `01a742033`, pre-image `02c0c25af`.
