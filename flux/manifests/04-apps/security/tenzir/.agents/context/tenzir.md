# Tenzir

What the product is, what runs in this homelab, and where the durable
guidance lives.

## The product

Tenzir is a security data pipeline platform: TQL pipelines turn telemetry
into normalized events. In v7 the platform-managed unit is the
deployment: a pod running the engine against a platform workspace,
its configuration tracked from a branch of the workspace's config
repository (pipelines, contexts, packages). There is no distributed
mode and no per-pipeline process isolation inside a deployment; the
platform holds the state (secrets, buffering, context persistence) and
the pod runs the pipelines. (The product gives each deployment an
S3 store; this homelab writes no event data there. Every write INSERTs
to ClickHouse in-stream.)

## This homelab

Synthesized from the subtree's READMEs (sources at the bottom):

- Four v7 deployments (engine pin `v7.0.0-rc.8`, one pod each) in
  namespace `tenzir`, registered into the hosted `homelab` workspace
  on platform.tenzir.com. The [core
  deployment](../../deployments/core/README.md) is the detection plane
  (kube-apiserver audit, authentik, fleet osquery, trivy onto one OCSF
  bus, one sigma pass over it, every write INSERTed to ClickHouse
  in-stream) with the enrichment / intel / introspection factory pipelines
  merged in: the hourly Fleet host inventory as OCSF 5001 events, the
  OpenCTI TAXII intel factory, the attest-verify walks. The
  [tetragon deployment](../../deployments/tetragon/README.md) owns only
  the tetragon export flood and the [netflow
  deployment](../../deployments/netflow/README.md) only the NetFlow
  collector (UniFi exporters behind `tenzir-ingest-lb`), so neither
  feed's behavior can starve detection. The [investigations
  deployment](../../deployments/investigations/README.md) owns the
  agent investigations plane (case/evidence envelopes in,
  `investigations.records` on ClickHouse out).
- Pipeline content lives in
  [`config/`](../../config/README.md) (the source of truth): four
  deployment dirs, one platform branch each, synced by the
  `tenzir-config-sync` CI job; each deployment auto-deploys from its
  branch.
- Three planes (detail in [`architecture.md`](./architecture.md)): live
  detection runs in-deployment; findings and events live in the
  ClickHouse OCSF query store (one `ocsf.events` table, class is a
  value; the record); querying and alerting run in Grafana over its
  ClickHouse datasource. The investigator agent's read path is Grafana
  too (v7 has no node REST query API; operator decision 2026-11-26).
- The retired `nodes/`, `packages/`, and `detections/` trees are
  deleted (upstream ships no in-place v6-to-v7 migration; git history
  is the archive); the live operators ride `config/packages/`.

## Library-first

Durable guidance: before writing any new TQL operator, OCSF mapping, or
detection package in this homelab, check
[github.com/tenzir/library](https://github.com/tenzir/library) first —
leverage its packages wherever possible instead of inventing our own.
Vendored pointers: the package
[guide](../skills/tenzir/guides/manage-packages.md) and
[`tenzir package add`](../skills/tenzir/reference/cli.md#tenzir-package-add)
(installing packages); detail and the netflow precedent in
[`packages.md`](./packages.md).

## DeepWiki

Code-level questions beyond the vendored docs:

- [deepwiki.com/tenzir/tenzir](https://deepwiki.com/tenzir/tenzir) — the
  platform repo (wiki just refreshed)
- [deepwiki.com/tenzir/skills](https://deepwiki.com/tenzir/skills) — this
  skills repo (indexing just requested)
- [deepwiki.com/tenzir/library](https://deepwiki.com/tenzir/library) —
  Tenzir's package library (indexing just requested)

## Pointers

- [Vendored tenzir docs](../skills/tenzir/SKILL.md) — TQL, operators,
  functions, deployment; integrations on tenzir.com
- [Vendored OCSF reference](../skills/tenzir-ocsf/SKILL.md) — classes,
  objects, profiles, versions
- [Upstream docs](https://tenzir.com/docs/)
- [App folder](../../README.md) — topology, three-plane model, secrets,
  content

## Sources

- [`README.md`](../../README.md) — topology, three-plane model, secrets,
  content
- [`deployments/README.md`](../../deployments/README.md) — the four v7
  deployments, bootstrap, what went dark without the metrics
  pipelines
- [`config/README.md`](../../config/README.md) — layout, branch sync,
  the CI job
- [`clickhouse/README.md`](../../clickhouse/README.md) — the 3x1
  S3-only store, `ocsf.events`, cutover runbook
- [`grafana/README.md`](../../grafana/README.md) — the four dashboards
  over `ocsf.events` and `investigations.records`
