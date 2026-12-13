---
title: "Tenzir v7.0.0 engine bump readiness (type inference + raw=)"
kind: bug
status: closed
severity: high
source: ci
found_at: 2026-12-09
found_by: tenzir v6 purge lap (slice A validation)
area: security
slice: afk
---

# Tenzir v7.0.0 engine bump readiness (type inference + raw=)

> **Closed by !6622** (the v7.0.0 GA engine bump, branch
> `fix/tenzir-ga-engine-bump`):
> suite 41/41 green on tenzir@7.0.0, both `raw=` sites resolved, all four
> HelmReleases pinned to `v7.0.0-slim`, and the vendored stix/tenzir/netflow
> packages refreshed from tenzir/library @ `fa198af0` (the netflow refresh
> was required: the old map does not compile on GA). Verified against the GA
> engine: no `context_erase`, no `context_update create_timeout` — upstream
> retracts by expiry, and this MR ships that shape. The rc.8 breaks are the
> documented coordinated flip (MR body lists all 14 suite breaks + the live
> breaks resolved by the image pins landing in the same change).

## Problem / desired state

The deployments pin `v7.0.0-rc.8`; Renovate tracks the
`ghcr.io/tenzir/tenzir` v7.0.0 image bump. Bar after the v6-purge MR:
the config tree is rc.8-green (40/40) and v7.0.0-final-parseable
except two documented `raw=` sites. Two things block the bump:

1. **Parser type-inference flip**: 28/40 homelab package tests fail on
   7.0.0-final; rc.8 rejects `infer_types=`, final rejects the old
   inference behavior, and no dual-compatible `read_json` spelling
   exists.
2. **The `raw=` split**: rc.8 requires `raw=`, final forbids it, no
   both-compatible spelling exists; the config stays rc.8-valid until
   the bump. Two pre-existing sites (reviewer-found):
   - `config/packages/stix/operators/ocsf/map.tql`:
     `parse_grok($comparison, raw=true)` — VENDORED package file; final
     engine-errors on it (`named argument 'raw' does not exist`); the
     fix comes from an upstream tenzir/library refresh at bump time,
     never a hand-edit.
   - `config/deployments/core/pipelines/fleet-assets-pull.tql`:
     `read_json raw=true` (load-bearing on rc.8: per-batch inference
     would upcast fields and break the type-correct guards); final
     rejects `raw=` on the reader, and the migration is dropping the
     arg (strings are final's default).

Desired state: the documented suite command runs green on BOTH
`tenzir@7.0.0rc8` and `tenzir@7.0.0`, the two `raw=` sites are
resolved (upstream refresh for stix, arg drop for fleet-assets-pull),
and the engine bump is safe to merge.

## Repro

From `flux/manifests/04-apps/security/tenzir/`:

```sh
TENZIR_BINARY="uvx tenzir@7.0.0 run" \
  uvx 'tenzir-test<3' config/packages/homelab
```

28/40 fail (slice-A run, 2026-12-08; full list in
`.scratch/tenzir-v6-purge-sliceA/v7-results.txt`). Note: PyPI dropped
the 7.0.0rc8 wheel (sdist-only now, so `uvx tenzir@7.0.0rc8` builds
from source); a pinned rc8 venv lives at
`.scratch/tenzir-v6-purge-sliceA/rc8-venv/`.

## Acceptance

- `TENZIR_BINARY=...tenzir@7.0.0rc8... uvx 'tenzir-test<3'
config/packages/homelab` -> 40/40 green.
- `TENZIR_BINARY=...tenzir@7.0.0... uvx 'tenzir-test<3'
config/packages/homelab` -> 40/40 green.
- Zero `raw=` sites in the config tree (stix resolved via upstream
  refresh, not hand-edit).
- The four HelmRelease image tags bump to v7.0.0 only after the above.

## Feedback loop

- The two suite commands above (rc.8 via the pinned venv, 7.0.0 via
  uvx)
- `grep -rn 'raw=' flux/manifests/04-apps/security/tenzir/config/`
  after the migration: zero hits

## Implementation hint

Migration scope (slice-A findings): the `read_json` call sites
(investigations-ingest-http, http-ingest, authentik-pull,
fleet-assets-pull, `stix::taxii::fetch`) plus the maps that rely on
inferred ip/time types (k8s-audit `src_endpoint.ip`, trivy times,
investigations observables); the failing tests cluster exactly on
those feeds. The two `raw=` sites above ride the same lap.

## Notes

**Hard rule: the Renovate `ghcr.io/tenzir/tenzir` v7.0.0 bump must NOT
merge before this migration lands** (blocker for the image MR; agents
never merge, the operator gates it). The deployed rc.8 fleet is
unaffected until the bump.
