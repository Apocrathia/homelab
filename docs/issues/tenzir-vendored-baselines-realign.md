---
title: "Vendored tenzir package baselines red at the deployed v6.23.0 engine"
kind: bug
status: open
severity: low
source: agent
found_at: 2026-11-23
found_by: sustained-run handoff
area: security
slice: afk
---

# Vendored tenzir package baselines red at the deployed v6.23.0 engine

## Problem / desired state

!6252 (merged 2026-11-23) regenerated the homelab package baselines at the
deployed engine but left the three vendored trees (`netflow`, `stix`, `tenzir`)
byte-aligned to their upstream pin `c6bba5f89` (the v6.20 alignment). At the
deployed v6.23.0 the vendored trees red on 23 tests — the same
`ocsf_derive`/`ocsf_cast` deprecation-warning shape the homelab baselines
carried. The root README documents this as standing debt: "the vendored
baselines stay byte-aligned to their upstream pins, so they red on engines
past the pin until the vendored refresh realigns them."

Desired state: the documented suite command runs green across all four
packages at the deployed engine, or the trees carry an explicit refreshed pin.

## Repro

From `flux/manifests/04-apps/security/tenzir/`:

```sh
TENZIR_BINARY="uvx tenzir@6.23.0" \
  TENZIR_NODE_BINARY="uvx --from tenzir@6.23.0 tenzir-node" \
  uvx 'tenzir-test<3' packages/homelab packages/netflow packages/stix packages/tenzir
```

homelab 32/32; vendored trees 23 red (the !6252 4-run matrix: vendored green
only at 6.20.1).

## Acceptance

- The documented command is green across all four packages on this repo's
  arm64 host at the deployed engine version.
- Per-package README pins (hash + date) updated to whatever commit the
  refresh lands on.
- The root README's "reds on engines past the pin" sentence updated to the
  new state.

## Feedback loop

- The suite command above (the runner banner confirms the engine pin).
- `pre-commit run --files` on touched files.

## Implementation hint

Each vendored package README has a Refresh section (rsync the whole directory
from a pinned-or-newer `tenzir/library` commit; never hand-edit vendored
files). Known wrinkle from !6246: the arm64 1-ulp score drift (plus the
derived uid pair in `finding-window` and `05-detect`) — upstream x86 baseline
bytes re-redden it on arm64, so the refresh must regenerate or explicitly
re-flag those.

## Notes

Upstream past `01c61419` deletes the `osint` + `detect/behavior/e2e` suites
(the Tenzir-7 port) — a bigger refresh decision, out of scope here; pick the
newest upstream commit that keeps the v6 test shape. Evidence: MRs !6246
(vendored reconcile at v6.20, 80/80 green) and !6252 (homelab at 6.23.0, the
4-run matrix). Scratch reports vb-mr-body.md / hb-mr-body.md are Mac-local
and not durable references.
