# Tenzir traps

Known gotchas in this subtree, mined from the lane, detection, and
package docs — nothing invented. The vendored troubleshooting guides
are gone (dropped upstream at the 568c838d refresh — delete-on-ship'd,
git history is the archive).

- **Engine-version test pinning.** The tenzir-test runner must match
  the deployed engine version — read the tag from the deployment
  images (the images live in `deployments/*/deployment.yaml`; no
  version is cited here, it rots) — the runner banner confirms the pin
  on every run, and all baselines must stay warning-free.
  ([tests](../../config/packages/homelab/tests/README.md),
  [app README](../../README.md))
- **Sigma skip warnings are expected.** One per rule revision from the
  parked SigmaHQ corpus; they name rules the bus cannot resolve. They
  are a parked-corpus property, not a fault.
  ([constants](../../config/packages/homelab/constants.tql))
- **Findings never publish back onto the bus.** The sigma pass INSERTs
  Detection Findings straight to `ocsf.events`; a publish leg there is
  a self-feedback loop (sigma re-evaluates its own findings, drowns,
  stops consuming, and every publisher blocks on publish mid-INSERT).
  ([sigma-detect](../../config/lanes/core/pipelines/sigma-detect.tql))
- **Tetragon noise is a baseline, not detections.** The
  secret-file-access kprobe stream is mostly operational PAM noise
  (opencti-redis healthcheck loop, firecrawl wrappers). Threshold or
  triage work on these classes starts from the measured residual
  baseline, not from zero.
  ([tetragon lane](../../config/lanes/tetragon/pipelines/README.md))
- **Parallelism emits out of order.** Pipeline parallel instances emit
  in arbitrary order — harmless while pipelines stay per-event; drop
  the directive (or scope it) for windowed or sequence detections.
  ([tetragon lane](../../config/lanes/tetragon/pipelines/README.md))
- **Raw tetragon re-storage is a cost trap.** Re-storing raw tetragon
  events duplicated process objects at ~4.8 KB per event; the unmapped
  residue on mapped events is a selected projection by design, not an
  accident to fix. ([tetragon
  lane](../../config/lanes/tetragon/pipelines/README.md))
- **Class uids by name, not number.** Resolve classes with the lookup
  idiom — `ocsf_class_uid("Network Activity")`, not hard-coded `4001`;
  the numbers exist for the reader.
  ([detections](../../detections/README.md), frozen v6 doc)
- **Unmapped kinds never reach ClickHouse.** The source pipelines drop
  the Base Event fallback (class_uid 0, unknown export kinds) at the
  class gate; fleet osquery rows map to Base Event deliberately and
  INSERT as class-0 rows in `ocsf.events`. Don't expect unknown
  classes in the store, and don't reach for an archive rule to get
  them there — none exists.
  ([detections](../../detections/README.md), frozen v6 doc)
- **Zero findings egress.** Grafana owns notifications and there is no
  other findings egress — the Discord doorbell and the Loki findings
  projection are gone. Do not add another lane.
  ([detections](../../detections/README.md), frozen v6 doc)

## Sources

- [`config/lanes/core/pipelines/README.md`](../../config/lanes/core/pipelines/README.md)
  — sigma pass, bus publishers
- [`config/lanes/tetragon/pipelines/README.md`](../../config/lanes/tetragon/pipelines/README.md)
  — noise baselines, parallelism, residue
- [`detections/README.md`](../../detections/README.md) — class idioms,
  class-gate drop, egress model (frozen v6 doc; superseded note at its
  top)
- [`config/packages/homelab/tests/README.md`](../../config/packages/homelab/tests/README.md)
  — runner pinning
- [`README.md`](../../README.md) — baseline discipline
