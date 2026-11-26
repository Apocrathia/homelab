# `tenzir/.agents/context/`

Sixty-second model of the Tenzir subtree, plus the map of context
modules. Repo-wide context lives in the root
[`.agents/context/`](../../../../../../../.agents/context/README.md); this
is the subtree-local mirror, scoped to tenzir work only.

## What this is

Four Tenzir v7 deployments in namespace `tenzir` (engine pin
`v7.0.0-rc.8`, one pod each) on the hosted `homelab` workspace at
platform.tenzir.com; the deployment is the isolation unit. Core is the
detection plane with the enrichment / intel / introspection factory
lanes merged in; tetragon owns the export flood; netflow owns the
NetFlow collector; investigations owns the agent case/evidence plane.
Pipeline content lives in `config/` (four lanes, one platform branch
each, synced by the `tenzir-config-sync` CI job). Telemetry normalizes
onto one OCSF bus, sigma evaluates live, and everything INSERTs to the
ClickHouse OCSF query store (one `ocsf.events` table, class is a
value) that Grafana queries over its ClickHouse datasource. Full
topology and secrets: the app folder's [`README.md`](../../README.md).

## Shape of the subtree

| Path              | What lives there                                                                |
| ----------------- | ------------------------------------------------------------------------------- |
| `config/`         | v7 source of truth: `lanes/<lane>/` pipelines + contexts, shared `packages/`    |
| `deployments/`    | The four v7 platform workloads (one S3 store prefix each)                       |
| `clickhouse/`     | The ClickHouse datalake: 3x1 shards on the S3-only rustfs policy, the OCSF lake |
| `grafana/`        | The five Tenzir dashboards (OCSF + investigations panels over ClickHouse)       |
| `packages/`       | Frozen v6 tree, unreferenced, awaiting teardown MR                              |
| `detections/`     | Frozen v6 tree, unreferenced, awaiting teardown MR                              |
| `.agents/skills/` | Vendored tenzir + tenzir-ocsf doc skills (generated upstream, never edited)     |

## Module map

| Module                                 | Open when…                                                          |
| -------------------------------------- | ------------------------------------------------------------------- |
| [`tenzir.md`](./tenzir.md)             | You need what Tenzir the product is, or what runs in this homelab   |
| [`architecture.md`](./architecture.md) | You touch the detection/landing planes, bus, write path, or metrics |
| [`packages.md`](./packages.md)         | You add or edit a TQL operator, OCSF map, or package test           |
| [`traps.md`](./traps.md)               | Before trusting a pipeline, test, or detection result               |
