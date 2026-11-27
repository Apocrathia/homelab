# Tenzir architecture in this homelab

The homelab stack, deployment by deployment and plane by plane. This
module is the local wiring; the deployment and store READMEs are the wiring
manifests' narrative. Vendored docs for the general shapes: node
[configuration](../skills/tenzir/explanations/configuration.md), OCSF
[mapping](../skills/tenzir/guides/normalize/map-to-ocsf.md),
[sigma](../skills/tenzir/guides/detect/execute-sigma-rules.md), pipeline
troubleshooting (the vendored troubleshooting guides dropped upstream at
the 568c838d refresh; delete-on-ship'd, git history is the archive).

## Deployments

Four Tenzir v7 deployments in namespace `tenzir` (engine pin
`v7.0.0-rc.8`, one pod each, `replicas: 1` is a contract: one live
instance per S3 store prefix, `s3://tenzir/deployments/<name>`), all
registered into the hosted `homelab` workspace on platform.tenzir.com.
The deployment is the isolation unit: no per-pipeline subprocess walls
or restart-on-error exist inside one deployment, so the flood and
blast-radius splits stay as pod walls
([core](../../deployments/core/README.md),
[tetragon](../../deployments/tetragon/README.md),
[netflow](../../deployments/netflow/README.md),
[investigations](../../deployments/investigations/README.md); content
per deployment in [`config/deployments/`](../../config/README.md)). Senders keep
their v6 Service names (`tenzir-node-core`,
`tenzir-node-tetragon`, `tenzir-node-investigations`, the netflow
`tenzir-ingest-lb` pool IP): only the selectors retarget to the v7 pod
labels.

- **Core deployment** — the detection plane plus the three v6 factory
  planes folded in (enrichment, intel, introspection:
  low-frequency pulls and walks sharing the detection pod). Kube-apiserver
  audit, authentik, fleet osquery, and trivy normalize onto the unified
  `ocsf` bus and the one sigma pass runs over it; the factory pipelines are
  the hourly Fleet host-inventory pull (OCSF 5001 into `ocsf.events`),
  the OpenCTI TAXII walk/poll pair (5021), the OSINT loader, and the
  hourly attest-verify walk.
- **Tetragon deployment** — owns only the tetragon export flood so its
  CPU and memory behavior cannot starve the detection plane. Process
  Activity 1007, File System Activity 1001, Network Activity 4001;
  `tetragon-ocsf` stamps record_integrity attestations
  (`tetragon-chains`, stream mode) in-stream over a bounded event-time
  sort window before its direct `to_clickhouse` INSERT.
- **Netflow deployment** — owns only the NetFlow collector (UniFi
  exporters behind `tenzir-ingest-lb`). Network Activity 4001 via the
  vendored library package; the in-stream leg stamps record_integrity
  attestations (`netflow-chains`). The verify walk is chain_uid-scoped:
  Network Activity is shared with the tetragon deployment.
- **Investigations deployment** — owns the agent investigations plane:
  case/evidence envelopes in, `investigations.records` on ClickHouse
  out — an isolated blast radius the detection plane never shares.

## Detection plane

Feeds publish OCSF-normalized events onto the `ocsf` topic and the
`sigma-detect` pipeline evaluates rules as events arrive, with
`mapping="auto"`: per-schema behavior, and a rule whose fields do not
resolve for a schema is skipped with one warning per revision, never
weakened. The rules ride as homelab package constants
([`config/packages/homelab/constants.tql`](../../config/packages/homelab/constants.tql)):
the v7 sigma operator takes `rules=` inline because the configuration
archive ships no readable filesystem path for package data files.
Detection Findings (2004) are stamped with a stable uid (rule id +
subject fingerprint) by
[`findings/stamp.tql`](../../config/packages/homelab/operators/findings/README.md)
and INSERTed to `ocsf.events` by sigma's own direct leg; trivy's
ExposedSecretReport findings ride the same stamp. Findings do not
publish back onto the bus (a publish there is a self-feedback loop:
sigma re-evaluates its own findings and drowns).

## Storage plane

The write path to the ClickHouse OCSF query store is CH-only
stateless: every source pipeline attests in-stream and INSERTs directly
with `to_clickhouse` into `ocsf.events` (the Distributed front; inserts
shard by `rand()` across the three shard pods). No deployment-local
event storage, no archive rules. The only in-flight state is in-memory:
the 60-second event-time sort window that orders the attestation chain.
ClickHouse is the record. Unmapped kinds never reach it: the source
pipelines drop them at the class gate; fleet osquery rows map to Base
Event (class 0) deliberately and INSERT as class-0 rows in
`ocsf.events`.

The store is the operator-ratified fallback A (SMT is a Cloud-only
engine; the plan's scout verdict): 3 shards x 1 replica, plain
MergeTree per shard on an S3-only rustfs storage policy, one copy of
every row in the `tenzir` bucket, no Keeper, no replication. Retention
lives in ClickHouse: `(class_uid, month)` partitions with DELETE
horizons of 400 days (90 for Network Activity, class 4001);
`investigations.records` has no TTL by design. The fleet host
inventory is OCSF 5001 events in `ocsf.events`: the factory pipeline
writes one event per host per pull, and the loader reads
latest-per-uuid (LIMIT 1 BY over the class-5001 scope) into its
`fleet_assets` context. Store detail,
the single-copy trade, and the cutover runbook (fresh slate, data
forfeit, operator-gated):
[`clickhouse/README.md`](../../clickhouse/README.md).

Deployment-local contexts (lookup tables: `detection-chains`,
`fleet_assets`, `geo-open`, `ocsf-osint`, the per-deployment chain contexts)
persist through the platform to the deployment's S3 store prefix;
contexts are per-deployment, so every consuming deployment declares its
own.

## SQL plane (Grafana + ClickHouse)

Querying and alerting live in Grafana over the `ocsf-clickhouse`
datasource on the ClickHouse OCSF store, reading `ocsf.events` (class
is a value: per-class panels filter on `class_uid`, shared fields read
the typed columns, class-specific fields read `event.<path>`
subcolumns of the JSON catch-all) and the single-JSON-column
`investigations.records`. Grafana owns notifications; there is no
other findings egress. The five dashboards live in
[`grafana/`](../../grafana/README.md). The investigator agent's read
path is Grafana too (operator decision 2026-11-26): the v6 :5160 node
REST query endpoint died with the v6 tree, and the wiring follow-up is
filed as
[`docs/issues/investigator-ocsf-read-path-grafana.md`](../../../../../../../docs/issues/investigator-ocsf-read-path-grafana.md).

## Metrics plane

Known gap, not a quiet one: the 19 v6 metrics and diagnostics
pipelines have no v7 operator (the v6 `metrics "pipeline"` and
`diagnostics` sources do not exist in v7; telemetry flows to the
platform, not to a local stream). Dark until a platform-API bridge
lands: the Grafana Node Pipelines dashboard's `tenzir_pipeline_*` and
`tenzir_sigma_*` Mimir series, the Loki `job=tenzir-diagnostics` stream,
and the `tenzir_attest_skipped_orphans` pushes from the verify walks
(the metric legs ride `to_prometheus`, which still exists; only the
pipeline/sigma metrics sources are gone). Pipeline state and
diagnostics are visible in the platform UI in the meantime. Bridge
versus accepting the gap is an open operator call
([plan](../../../../../../../docs/plans/tenzir-v7-ocsf-store-rebuild.md)).

## Sources

- [`README.md`](../../README.md) — topology, three-plane model
- [`deployments/README.md`](../../deployments/README.md) — the four
  deployments, bootstrap, what went dark
- [`config/README.md`](../../config/README.md) and
  [`config/deployments/*/README.md`](../../config/deployments/) —
  pipeline content
- [`clickhouse/README.md`](../../clickhouse/README.md) — store shape,
  retention, cutover runbook
- [`grafana/README.md`](../../grafana/README.md) — dashboards, ClickHouse
  datasource
