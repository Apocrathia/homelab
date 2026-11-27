---
title: "Tenzir v7 + OCSF events-store rebuild"
status: active
found_at: 2026-11-26
updated_at: 2026-11-26
area: apps
---

# Tenzir v7 + OCSF events-store rebuild

## Goal

Rebuild the tenzir detection plane in one shot, data forfeit: flip the
fleet to Tenzir v7.0.0-rc.8 (new deployment model), replace the
per-class ClickHouse tables with a single `ocsf.events` table on a
single-copy SharedMergeTree cluster over rustfs, convert the Fleet
host inventory to OCSF 5001 events, and consolidate the Grafana
dashboards (drafts go away) onto the new schema. The lab validates the
enterprise pattern: one append-only event table on time-partitioned
object storage, class is a value not a DDL object, compute scales
without copying data. A cloud provider bucket replaces rustfs in
production; the NAS is the congruent lab backend.

## Scope

**In scope:**

- ClickHouse: SMT shared-data over rustfs (single copy), multi-node
  compute to spread load, Keeper for metadata; new
  `10-startup-scripts.xml` with `ocsf.events` + `investigations.records`
  only; `ocsf.fleet_assets` and ``ocsf.`null` `` die.
- Tenzir: port all v6 node pipelines to the v7 `config/` tree writing
  `ocsf.events`; fleet-assets-pull maps to OCSF 5001 Inventory Info;
  fleet-assets-loader reads latest-per-uuid; verify walks use a
  single-arm `record_integrity/ocsf/read.tql`; v6 `nodes/` tree and its
  HelmReleases are deleted (the v7 flip completes early, on rc.8).
- Grafana: all OCSF dashboards query `ocsf.events` with `class_uid`
  filters; live draft dashboards are consolidated into the git CRs and
  the drafts disappear.
- Fresh slate at cutover: drop the `ocsf` database, old tables, and the
  retired `s3://tenzir/ocsf/` parquet archive in the rustfs bucket;
  pipelines resume into empty tables (cluster mutations are a separate
  operator-gated step at the end, never from an agent on its own).

**Out of scope:**

- Any data migration or backfill. Everything is expendable.
- Baseline pipelines, new detections, schema work beyond the events table.
- A second copy, replication, or bucket backup (operator accepted
  single-copy on the NAS as the deliberate trade).
- SSD cache tier (enterprise note only).

## Decisions

- Single `ocsf.events` table over per-class tables; chosen for scale
  (class cardinality decoupled from DDL, entity-centric queries, one
  Iceberg-mappable shape); irreversible only in effort, not principle.
- Fleet inventory as OCSF 5001 events; lookup becomes a
  latest-per-uuid read; point-in-time inventory is the win.
- Single-copy SMT on rustfs, multi-node compute; durability is the
  object store's job (congruent with cloud S3 in production).
- v7.0.0-rc.8 now, one shot; the v6 maintenance line is skipped.
- Dashboards consolidate; drafts die; git CRs are the only source.
- Topology ratified (operator 2026-11-26): four deployments (core with
  the factory pipelines merged, tetragon, netflow, investigations).
- SMT unsupported on our pins (Cloud-only engine, scout-verified
  2026-11-26). Operator ratified fallback A: sharded
  non-replicated MergeTree on an S3-only rustfs policy + Distributed
  table, Keeper deleted, CH deployments relatively stateless (small
  metadata PVC per shard). Sharding by rand() for load spread.
- Investigations read path (operator 2026-11-26): the investigator
  agent queries OCSF through Grafana (the ocsf-clickhouse datasource);
  the v6 :5160 node query endpoint dies with the v6 tree.
- Workload pattern (operator 2026-11-27): the four v7 deployments ride
  Flux HelmReleases on the shared generic-app chart, named for their
  deployments (core, tetragon, netflow, investigations; the
  tenzir-v7-\* names rejected). Runtime contract preserved exactly
  (image, tenzir-up wrapper, args, AWS env, deployment-key mount,
  resources); deviations are chart-forced and documented: Recreate
  rollout (honors one-instance-per-store), subPath key mount (no
  live rotation), postRenderers SA binding, sender-facing Services
  and the NetworkPolicy stay kustomize objects. Config dirs rename
  config/lanes/ -> config/deployments/ (mirrors deployments/ 1:1);
  "lane" retired from fresh prose (upstream executor-parallelism
  sense stays).
- Full v6 kill (operator 2026-11-27): "completely moving everything to
  v7, killing off everything v6" — the residual v6 packages/ and
  detections/ trees under the tenzir subtree are deleted now, not
  parked for a teardown MR; external references retarget to
  config/packages/.

## The events table schema (strawman ratified in-session)

```sql
CREATE TABLE IF NOT EXISTS ocsf.events
(
    `time` DateTime64(9, 'UTC') CODEC(Delta, ZSTD),
    `class_uid` Int32 DEFAULT 0,
    `class_name` LowCardinality(Nullable(String)),
    `severity_id` Int8 DEFAULT 0,
    `status_id` Nullable(Int8),
    `activity_id` Nullable(Int8),
    `actor.user.name` LowCardinality(Nullable(String)),
    `metadata.product.name` LowCardinality(Nullable(String)),
    `device.hostname` LowCardinality(Nullable(String)),
    `src_endpoint.ip` Nullable(IPv6),
    `dst_endpoint.ip` Nullable(IPv6),
    `uid` Nullable(String),
    `finding_info.title` LowCardinality(Nullable(String)),
    `unmapped` JSON CODEC(ZSTD(3)),
    `event` JSON COMMENT 'tenzir:catch_all' CODEC(ZSTD(3))
)
ENGINE = <SMT flavor per scout verdict>
PARTITION BY (class_uid, toYYYYMM(`time`))
ORDER BY (class_uid, `time`)
TTL `time` + INTERVAL 7 DAY TO VOLUME 'cold',
    `time` + INTERVAL multiIf(class_uid = 4001, 90, 400) DAY DELETE
SETTINGS ttl_only_drop_parts = 1
```

Engine, storage policy, and whether a hot volume survives are decided
by the SMT scout verdict (single-copy SMT may make the tiered move
moot; keep the DELETE horizons either way). Class UIDs in play: 6003
API Activity, 3002 Authentication, 3001 Account Change, 0 Base Event,
2004 Detection Finding, 2002 Vulnerability Finding, 4001 Network
Activity (90d), 1007 Process Activity, 1001 File System Activity, 5021
OSINT Inventory Info, 5001 Inventory Info (new, fleet), 2005 Incident Finding + 6005 Datastore Activity (investigations map, verifier-found).

## Steps

- [x] SMT scout verdict: UNSUPPORTED (Cloud-only engine; session 01a21922, 2026-11-26)
      CH 26.10.3.7 + rustfs; exact DDL flavor, storage config, Keeper
      role; fallback statement if unsupported (report, do not silently
      pick something else).
- [x] v7 deployment-model scout verdict: four deployments (session 01a21922, 2026-11-26)
      maps to v7 deployments on rc.8; what `deployments/` needs; the
      migration-path status; image tag pin.
- [x] ClickHouse slice: cluster.yaml, 00-storage-tiered.xml (or its
      replacement), 10-startup-scripts.xml, README rewrite.
- [x] Pipelines slice: v6 -> v7 config/ port, events writes, 5001 map. (implementer done, reviewer pass 2026-11-26) + loader, single-arm read.tql, package tests.
- [x] Grafana slice: dashboards to ocsf.events, drafts consolidated. (implementer done, reviewer pass 2026-11-26)
- [x] Docs slice: tenzir subtree READMEs, context modules, issue
      `ocsf-live-monthly-cutover.md` closed as superseded; investigator
      read-path issue filed (implementer done; reviewer pass; verifier
      issue round fixed, re-verify pending).
- [x] Reviewer + verifier passes per slice (done: clickhouse, grafana,
      pending: pipelines, docs).
- [x] Cutover runbook section (operator-gated): drop database, bucket
      prefix cleanup, apply DDL, resume, verify.
- [x] MR opened (feature branch, never merged by an agent).

## Go-all-in cutover sequence (ordered)

One ordered run from merge to everything-on-the-live-platform. Detail
lives in the two runbooks: deployments/README.md (platform bootstrap)
and clickhouse/README.md (cluster cutover). Destructive steps are
operator-run per the runbooks; agents verify, never mutate.

1. Operator merges !6313 (the only step that is the operator's alone;
   agents never merge).
2. CI `tenzir-config-sync` fires on the merge and pushes the four
   config branches (after the empty-branch bootstrap in step 5 below
   if the branches do not exist yet — bootstrap them BEFORE the first
   sync lands, per deployments/README).
3. Operator creates the four deployments on the platform; stages the
   issued ids into the `--id` args and the keys into the
   `tenzir-secrets` 1Password item as `<name>-deployment-key`
   (deployments/README bootstrap steps 1-3: ids, keys, resilience).
4. Operator sets the platform-managed secrets on the workspace
   (deployments/README bootstrap step 5).
5. Operator bootstraps the four empty config branches and sets each
   deployment's tracker (`tenzir deployment tracker set --branch
<name> --auto-deploy true`); the CI sync lands the 23 pipelines.
6. Cluster cutover per the clickhouse README runbook: stop writers,
   drop both databases on every old pod, delete the old CHI + keeper
   CRs (Flux prunes on merge), delete the leftover PVCs, wipe the
   rustfs `tenzir/clickhouse/` and retired `tenzir/ocsf/` prefixes,
   apply the new CHI (Flux reconcile).
7. Flux applies the four generic-app HelmReleases; the deployments
   connect with their keys and start ingesting into empty tables.
8. Verify: `SHOW TABLES` (ocsf.events + investigations.records
   fronts), one Distributed SELECT per front, the four deployments
   green on the platform with all 23 pipelines, Grafana panels render
   (traffic-bytes Int64/UInt64 hint check), the three live draft
   dashboards deleted, the attest verify walks silent on the fresh
   chains, and the investigator lane end to end (a findings alert
   hunts rows through Grafana ds/query and lands a case record with an
   ocsf.events pin).

## Feedback loop

- `kustomize build flux/manifests/04-apps/security/tenzir/clickhouse`
- `kustomize build flux/manifests/04-apps/security/tenzir/deployments`
- `xmllint --noout` on both config XMLs
- Package tests: `tenzir run` over `config/packages/homelab/tests/*.tql`
  per `packages.md`
- `yamllint` + `prettier --check` on touched YAML/JSON
- Trivy scan on changed paths
- Read-only `gcx` listing for live draft dashboards

## Notes

- rc.8 release notes: Node v6 -> v7 migration path is "planned, not
  available yet"; the flip therefore means new v7 deployments (the
  `deployments/core/` precedent), not in-place node upgrades.
- v6.23.x is the maintenance line ("Updates from Tenzir v7"); we skip
  it per operator call.
- Drift to fix in passing: clickhouse/README.md still cites 25.8.33.6
  validation while cluster.yaml pins 26.10.3.7; the storage XML comment
  says 2x cold growth vs README ~3x.
- Worktree: `.worktrees/feat/tenzir-v7-ocsf-rebuild` (absolute paths in
  all child prompts and citations).
- Cutover-verify checklist (accumulating): traffic-bytes panels render
  (grafana slice flagged Int64-vs-UInt64 JSON hint on
  event.traffic.bytes — one-token fix if empty); the three tenzir draft
  dashboards deleted live (list in .scratch/grafana-drafts.md; two
  non-tenzir live-only strays listed there are out of scope);
  sigma-rules package-constants gate result from the pipelines slice.

## Open decisions and follow-ups

- **Observability bridge vs accepting the gap** (operator call,
  queued): the 19 v6 metrics/diagnostics pipelines have no v7
  operator; a platform-API bridge could re-light the Mimir/Loki
  series, or the gap is accepted with the platform UI as the
  diagnostics surface. Gap documented in
  `deployments/README.md`.
- **Chain-context persist-interval** (possible follow-up): the
  deployment-local chain contexts (`detection-chains` and the per-deployment
  chain contexts) persist through the platform to the deployment's S3
  store; how often the platform flushes them bounds how much chain
  state a pod loss can drop. Worth measuring before trusting the
  verify walks across restarts.
- **Distributed identity forwarding via cluster secret** (documented
  option, not wanted now): `spec.configuration.clusters[].secret` on
  the CHI would switch distributed processing to `initial_user` mode;
  deliberate non-goal of this rebuild. Detail:
  `clickhouse/README.md` (Users section).
- **Investigator agent read-path wiring** (shipped in this MR): query
  OCSF through Grafana (ocsf-clickhouse datasource, Viewer service
  account, egress-gateway Bearer injection per the grafana-homelab
  token-sync pattern), not the dead v6 :5160 node endpoint. The
  follow-up issue was delete-on-ship'd with the wiring.
- **raw_data preservation** (shipped in this MR): the events table
  carries `raw_data` Nullable(String) with a 30-day column TTL; six
  feeds stamp the pre-projection source; the attestation hash inputs
  exclude it so the early expiry cannot flag fingerprints. The
  Nullable-vs-DEFAULT '' flip for a future hasToken search lane stays
  a follow-up.
