# ClickHouse datalake: the OCSF lake and investigations store

The custom resources behind the `ocsf` query store and the investigations
`records` table: the ClickHouseInstallation (CHI) `tenzir` and the
extracted server config (the CHI runs in the `tenzir` namespace; the
credential renders it consumes live one level up in
[`../secret.yaml`](../secret.yaml)). The cluster is nested under the
tenzir tree because its dedication is structural, it exists to be this
stack's datalake, and nothing else writes here. The Altinity operator
itself stays at the services root
([`03-services/clickhouse`](../../../../03-services/clickhouse/README.md));
this layer is its own Flux Kustomization (`services-clickhouse-cluster`)
gated on it.

**The shape (fallback A, operator-ratified 2026-11-26)**: 3 shards x 1
replica, plain `MergeTree` per shard on an **S3-only rustfs storage
policy**, a `Distributed` front table per store, sharding key `rand()`.
No replication, no Keeper, no ReplicatedMergeTree — one copy of every
row lives in rustfs, durability is the object store's job, and the three
shard pods spread query and ingest load. Why not the SMT
(SharedMergeTree) shape the plan originally wanted: it does not exist in
the open-source `clickhouse-server` build (Cloud-only engine; the scout
engine-registry check at the v26.10.3.7-stable tag is the evidence
and the operator's decision on it). The Kubernetes congruence is the
point: a cloud provider bucket replaces rustfs in production, the NAS
is the congruent lab backend, and compute scales without copying data.

> **Navigation**: [← Tenzir](../README.md) |
> [config/](./config/README.md) |
> [Operator layer](../../../../03-services/clickhouse/README.md)

## Objects

- `cluster.yaml`, the CHI: users, the files placeholders, the 3x1
  cluster layout, pod template, and the CR-level service template
  (below); `files:` holds placeholder keys stitched at build time
- `config/00-storage-s3.xml`, the S3-only storage policy: `rustfs` disk
  (per-shard endpoint prefixes) wrapped in a bounded read cache, policy
  `s3_only` (the stitched source of truth)
- `config/10-startup-scripts.xml`, schema bootstrap: investigations DDL
  first, then the ocsf lake tables (the stitched source of truth)
- `flux-kustomization.yaml`: Flux Kustomization
  `services-clickhouse-cluster` (this layer's gate)
- `kustomization.yaml`, kustomize assembly: configMapGenerator +
  replacements stitch for the two config files

The stitch is the authentik.tf / chaos-mesh build-time shape:
`kustomization.yaml` packages `config/` into a ConfigMap
(`tenzir-clickhouse-config`, `disableNameSuffixHash`), and replacements
rules byte-copy each key into the CHI's `spec.configuration.files`
entries. `config/` is the single source of truth, never edit the
placeholder keys in `cluster.yaml`, never render this directory outside
kustomize. One operator-side macro runs over the stitched bytes before
they land in a pod: the per-shard endpoint token in the storage policy
(`spec.reconcile.macros.sections.files.enabled` in `cluster.yaml` gates
it — ClickHouse itself does not expand server macros inside disk
endpoints, the operator does).

There is no `keeper.yaml` anymore. Nothing is replicated, so nothing
needs Keeper: the ClickHouseKeeperInstallation CR is deleted and Flux
prunes it on merge (the operator chart at `03-services/clickhouse`
still installs the keeper CRD — harmless, unused).

## Front door: the load-balanced service

Everything in-cluster dials `clickhouse-tenzir.tenzir.svc.cluster.local`
(HTTP 8123 / native 9000), the CR-level Service the operator renders
from the `serviceTemplates` block in
[`cluster.yaml`](./cluster.yaml). The template pins it to a **real
ClusterIP**: kube-proxy spreads every connection across the three
shards (per-connection random), and a dead shard drops out of the
endpoint list on its own. Before the template existed, the operator
rendered the service headless, DNS returned all pod IPs, native
drivers latched per-resolution, and the hourly record_integrity walks
piled onto one pod (sustained ~1270m CPU while the siblings idled at
~150m; found with a live walk query in `system.processes`). An INSERT
landing on any shard is fine — the Distributed engine re-shards it by
`rand()` to all three.

The operator's own maintenance contract rides this too: shard pods
carry `clickhouse.altinity.com/ready: yes|no`, maintained on healthy
pods and flipped off on paused/failed ones, the documented mechanism
for external load balancers to exclude unhealthy nodes (operator
[CHANGELOG](https://github.com/Altinity/clickhouse-operator/blob/master/CHANGELOG.md)).
The per-shard services (`chi-tenzir-ocsf-<shard>-<replica>`:
`chi-tenzir-ocsf-0-0`, `-1-0`, `-2-0`) stay headless, the operator's
own rendering, used when a specific shard is wanted.

Operator docs: service templates are specified in
[`custom_resource_explained.md`](https://github.com/Altinity/clickhouse-operator/blob/master/docs/custom_resource_explained.md)
(`.spec.templates.serviceTemplates`, note the warning there: the
template `spec` is not merged with operator defaults, so ports must be
stated), and the operator-created services pattern (CHI-level
load-balanced + per-shard) is shown in
[`quick_start.md`](https://github.com/Altinity/clickhouse-operator/blob/master/docs/quick_start.md).

## Apply order

The operator chart installs the
`clickhouse.altinity.com` CRD through its pre-install hook job - the
CHI applied before that hook completes fails
with "no matches for kind". `services-clickhouse-cluster` applies only
after its gates clear:

- `services-clickhouse` - the Altinity operator itself (installs the
  CRD).
- `apps-security` - the tenzir namespace plus the `tenzir-secrets`
  OnePasswordItem render in
  [`../secret.yaml`](../secret.yaml) that the CHI consumes (one render per
  item since the store relocated into the tenzir namespace; this layer's
  own `secret.yaml` is gone).
- `infrastructure-longhorn` - the CHI provisions Longhorn PVCs.

This is the house pattern (services-tetragon-policies /
services-chaos-mesh-experiments / services-renovate-operator-config).

## The datalake shape: one JSON column

`investigations.records` is the single-JSON-column contract (the
Distributed front over `investigations.records_local`):

```sql
CREATE TABLE IF NOT EXISTS investigations.records_local
(
    `time` DateTime64(9, 'UTC') CODEC(Delta, ZSTD),
    `event` JSON COMMENT 'tenzir:catch_all' CODEC(ZSTD(3))
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(time)
ORDER BY (time)
SETTINGS storage_policy = 's3_only', ttl_only_drop_parts = 1;

CREATE TABLE IF NOT EXISTS investigations.records AS investigations.records_local
ENGINE = Distributed('ocsf', 'investigations', 'records_local', rand());
```

One typed column (`time`, the partition/sort spine) and one
[`tenzir:catch_all`](https://tenzir.com/integrations/clickhouse#catch-all-columns)
JSON column that absorbs the entire OCSF record. Nothing else is typed.
The vendor's own decision rule governs when to promote a typed column:

> "Choose typed columns for fields you filter, sort, or aggregate. Keep
> the rest in the catch-all until you need a dedicated column."
> Source: [Tenzir ClickHouse integration](https://tenzir.com/integrations/clickhouse),
> [to_clickhouse reference](https://tenzir.com/docs/reference/operators/to_clickhouse)

The case plane currently filters, sorts, and aggregates on nothing
beyond time, so the shape types nothing beyond time. When a real query
path needs `metadata.correlation_uid` (say) as a typed column, promote
it with an operator-led live `ALTER` in the same lap as the DDL edit
(the pairing gate below).

### Attestations on every record

Every record both write paths store carries the OCSF `record_integrity`
profile: `metadata.profiles` claims it, and `attestation_list[0]` holds
a SHA-256 fingerprint over the record's canonical serialization,
sorted-key strict JSON with null fields, null list elements, and
emptied records/lists stripped (`serialization:
"tenzir-sorted-json-snn"` — the round-trip-stable form). The
fingerprint covers the record exactly as stored — minus exactly what
the write path drops — so a reader can recompute it from the row
alone. `raw_data` is the one deliberate content exclusion on top:
its column expires at 30 days while the chain must verify for the
row's full horizon, so both the stamp and the recompute null it out
(the same treatment `prev_tail` gets) — after day 30 the row's
`raw_data` is NULL and a fingerprint that hashed it in would flag
`fingerprint_mismatch` on every expired row a full-store walk reads.
The normalized event is the attested content; `raw_data` is
provenance with a shorter memory than the chain. The walk's
read-back never merges the column back
([`record_integrity/ocsf/read.tql`](../config/packages/homelab/operators/record_integrity/ocsf/read.tql)),
and the round-trip tests pin the exclusion end to end (stamp with
`raw_data`, read back without it, zero findings).
The generalized operators live in the homelab package
([`config/packages/homelab/operators/record_integrity/`](../config/packages/homelab/operators/record_integrity/README.md));
the chain-scoping detail (per case on the investigations plane, per
node on the detection plane), the honest limits (node-restart gaps,
chain-tail deletions), and the verify-walk mechanics are the tenzir
subtree's story — see [`../README.md`](../README.md). What matters
here: the chains are stamped upstream of the INSERT, `rand()` sharding
scatters a chain's rows across shards, and every walk reads the whole
scope through the Distributed table and reconstructs order in the query
(`ORDER BY`), never from storage locality. Chain-break findings ride
back into `ocsf.events` as class-2004 rows, inside the unchanged
Grafana tenzir-findings rule's WHERE clauses
([`../../../../03-services/observability/grafana/alerting/tenzir-findings.yaml`](../../../../03-services/observability/grafana/alerting/tenzir-findings.yaml));
tamper evidence pages through the agent_invoke bridge instead of
waiting for a human to read pod logs.

## The typed-column trap (the failure class the shape kills)

`startup_scripts` executes sequentially and aborts at the FIRST
failing query. Every typed column is a place where the DDL in git and
the live table structure can diverge; when they do, the whole file
aborts at boot and NOTHING gets created, including
`investigations.records`.

A table whose only typed column is `time` cannot diverge: envelope
evolution and OCSF schema churn land inside the JSON where ClickHouse's
JSON type absorbs them without DDL. `ocsf.events` keeps its tuned typed
columns (the consolidation of the old per-class tables' query-hot
columns — it pays the convergence tax for dashboard hot paths), and
that is now ONE table's worth of tax instead of eleven. `raw_data` is
the one typed column that is not query-hot: it carries the original
source document every feed map stamps before projection (the OCSF
attribute's own definition — "the event data as received from the
source"), in its own column because it is bulky, self-contained, and
expires on its own clock (below). The old live
convergence residue (per-class drift, the `null` stray, the flood-row
prune) all died at the cutover (runbook below) — the fresh slate
re-created both databases from this DDL; the tracking issue
[`docs/issues/ocsf-live-monthly-cutover.md`](../../../../../../docs/issues/ocsf-live-monthly-cutover.md)
is superseded by it.

## Storage layout

```mermaid
flowchart LR
    subgraph SHARDS["CHI tenzir: 3 shards x 1 replica"]
        S0["shard 0<br/>chi-tenzir-ocsf-0-0-0<br/>10Gi PVC: S3 metadata + cache"]
        S1["shard 1<br/>chi-tenzir-ocsf-1-0-0<br/>10Gi PVC"]
        S2["shard 2<br/>chi-tenzir-ocsf-2-0-0<br/>10Gi PVC"]
    end
    subgraph RUSTFS["rustfs (NAS)"]
        B["tenzir bucket<br/>clickhouse/0/ 1/ 2/<br/>storage.services.apocrathia.com:9009"]
    end
    S0 -->|"MergeTree parts<br/>single copy"| B
    S1 -->|"single copy"| B
    S2 -->|"single copy"| B
```

- **Bucket layout**: each shard writes its own prefix in the `tenzir`
  rustfs bucket (`clickhouse/0/`, `clickhouse/1/`, `clickhouse/2/` —
  the endpoint's shard token is expanded per pod by the operator, see
  the stitch note above). Creds come from the `tenzir-secrets` item
  (`aws-access-key-id` / `aws-secret-access-key`, rendered by
  [`../secret.yaml`](../secret.yaml), the same single render the Tenzir
  nodes read). Per-shard prefixes keep parts disjoint by construction
  (no reliance on table-UUID luck) and make a shard's data addressable
  for inspection or reset.
- **Single copy**: exactly one copy of every row exists, in rustfs.
  The old shape uploaded three (each replica ran the tiered policy and
  pushed its own copy) — the bucket now grows 1x the stream, not ~3x.
- **The PVC is a metadata + cache disk, not a data disk**: the S3-disk
  metadata (the part listings mapping this shard's rustfs objects,
  `/var/lib/clickhouse/disks/rustfs/`) and the bounded `rustfs_cache`
  read cache (LRU, 5Gi) live on the 10Gi Longhorn PVC. Losing a shard's
  PVC **orphans that shard's rustfs parts** — data is single-copy AND
  its metadata pointer is node-local; that is the ratified trade. A
  pod restart on the same PVC reattaches cleanly; there is no
  kopia/snapshot wiring on these PVCs by design.
- **Retention** (`ocsf.events_local` only): per-class `DELETE` horizons
  via `TTL time + INTERVAL multiIf(class_uid = 4001, 90, 400) DAY
DELETE` — 400 days on everything, 90 on Network Activity (netflow +
  tetragon flows). No hot-to-cold move exists (S3-only policy, no
  second volume). One column-level TTL rides on top: `raw_data` keeps
  the original source document for 30 days only
  (`TTL toDateTime(time) + INTERVAL 30 DAY`, the tutorial's
  expire-raw-early pattern), then expires to NULL via a part-rewrite
  merge — honored under `ttl_only_drop_parts = 1` because that setting
  only gates row-delete TTLs (ClickHouse `MergeTreeSettings.cpp`: "A
  column `TTL` can only be honoured by rewriting the part, so the
  merges that clear expired columns are still assigned when this
  setting is enabled"). Operator-tunable: change the `INTERVAL`s in
  `config/10-startup-scripts.xml` for fresh installs, `ALTER TABLE ...
MODIFY TTL` server-side for live tables.
  `investigations.records_local` has NO TTL by design, a case record
  is a durable audit record.
- **Partition layout**: `PARTITION BY (class_uid, toYYYYMM(time))`.
  Putting the class in the partition key keeps each partition uniform
  in its TTL horizon, so `ttl_only_drop_parts = 1` stays a cheap
  whole-partition drop despite the per-class `multiIf` TTL. Steady
  state is ~a dozen partitions per class per shard — comfortably in
  the hundreds overall (the tetragon node's 50,747-partition ENOSPC is
  the fleet's measured lesson in partition bloat). Consequence to
  know: a `DELETE` horizon lands whole-month late at most.
- **What is NOT here**: no ReplicatedMergeTree, no Keeper, no
  `TO VOLUME` moves, no per-class tables, no `ocsf.fleet_assets`
  (fleet inventory became OCSF 5001 events in `ocsf.events`), no
  `ocsf.null` stray.

## raw_data: the original document, kept 30 days

Every feed map stamps the original source document into `raw_data`
before any projection consumes it — the k8s audit event JSON, the
authentik event JSON, the fleet osquery result row, the Fleet host row
(stamped in the pull pipeline ahead of its projection), the trivy
report document, the tetragon export event, and the OpenCTI TAXII
bundle record (through `homelab::intel::ocsf::normalize`, a wrapper
around the vendored stix map — vendored packages are never
hand-edited). The OCSF attribute's own definition is the contract:
"the event data as received from the source", unparsed, as a string.
The stamping point is pinned per feed by the package tests
(`tests/*-raw-data.tql`).

The column is `Nullable(String)`; the tutorial's own table uses
`String DEFAULT ''` instead, deliberately non-Nullable because token
and n-gram indexes (`hasToken(raw_data, ...)`) only build on
non-Nullable columns — flip the column (and add the index) in a
future lap if that search lane is wanted.

The cost is the tutorial's exact trade: `raw_data` is usually the
largest field of an event, and it duplicates the source on top of the
normalized event. On this lake the flood classes pay it — the tetragon
export event measured ~4.8 KB/event of raw source (live rate
diagnosis, 2026-10-15), on Network Activity (90-day row horizon) and
the process/file classes — and the tutorial's sample shows the same
shape (`raw_data` alone was 17.39 of ~25 MiB compressed; expiring it
early shrank the table to 16 MiB). The 30-day column TTL is what
makes the duplication affordable: past a month the column expires to
NULL (a part-rewrite merge, not a row delete), the normalized event
keeps its full class horizon, and the flood's raw copy is a month of
disk, not 400 days.

**The netflow exception**: netflow events carry no `raw_data`. The
UniFi collector emits parsed flow records and `read_netflow` consumes
the binary UDP datagram directly — no wire-format line ever exists as
a document in the pipeline, so there is nothing original to keep;
re-serializing the parsed flow record would fake a source document
that never was. The normalized record IS the source on that feed.

## Schema at a glance

Canonical definition: `config/10-startup-scripts.xml`. Writers and
readers dial the Distributed fronts (`ocsf.events`,
`investigations.records`); each shard holds the `_local` MergeTree
tables. Live tables were re-created wholesale at the cutover (runbook
below) — fresh slate, data forfeit by plan.

```mermaid
erDiagram
    ocsf_events {
        DateTime64 time PK "partition (class_uid, month) + sort spine"
        Int32 class_uid "class as a value: 0, 1001, 1007, 2002, 2004, 3001, 3002, 4001, 5001, 5021, 6003"
        String class_name "LowCardinality Nullable"
        Int8 severity_id
        Int8 status_id "Nullable"
        Int8 activity_id "Nullable"
        String actor_user_name "actor.user.name"
        String metadata_product_name "metadata.product.name"
        String device_hostname "device.hostname"
        IPv6 src_endpoint_ip "src_endpoint.ip"
        IPv6 dst_endpoint_ip "dst_endpoint.ip"
        String uid "Nullable"
        String finding_info_title "finding_info.title"
        String raw_data "Nullable: original source document, 30-day column TTL"
        JSON unmapped "source residue"
        JSON event "tenzir catch-all"
    }
    investigations_records {
        DateTime64 time PK "partition + sort spine"
        JSON event "tenzir catch-all: the only data column"
    }
```

Class UIDs in play: 6003 API Activity, 3002 Authentication, 3001
Account Change, 0 Base Event, 2004 Detection Finding, 2002
Vulnerability Finding, 4001 Network Activity (90d), 1007 Process
Activity, 1001 File System Activity, 5021 OSINT Inventory Info, 5001
Inventory Info (fleet).

### Adding a class

No DDL needed — that is the point of the single table. Point a pipeline
at `ocsf.events` with the class as a value (`class_uid` +
`class_name`); every other field rides the catch-all. Promote a typed
column only when a real query path filters, sorts, or aggregates on it,
and ship the paired live `ALTER` in the same lap (the pairing gate
below).

## Schema bootstrap

`config/10-startup-scripts.xml` uses ClickHouse `startup_scripts` (the
Altinity-documented bootstrap mechanism; runs on every server start,
per shard, no `ON CLUSTER`): idempotent `CREATE DATABASE/TABLE IF NOT
EXISTS`, plain `MergeTree`, no macros, no coordination. A shard with a
fresh PVC re-CREATEs its local tables under its own rustfs prefix.

- **Ordering is load-bearing**: investigations DDL runs FIRST so a
  failing ocsf CREATE cannot starve `investigations.records` of its
  bootstrap (see the ORDERING comment in the XML).
- **Pairing gate**: init scripts never ALTER existing tables.
  Schema evolution is operator-led: a DDL edit ships its live `ALTER`s
  in the same lap, or the next boot aborts the whole file (the trap
  above).
- **Caveat**: `throw_on_error` stays false (a boot-time DDL failure
  does not block the server from serving reads), so verify after any
  apply:

```bash
kubectl exec -n tenzir chi-tenzir-ocsf-0-0-0 -- \
  clickhouse-client --query "SHOW TABLES FROM ocsf"
```

## Users (all in `cluster.yaml`, `spec.configuration.users`)

The operator renders these into `users.d` and injects the passwords as
env vars from the `tenzir-secrets` Secret; git only ever names
fields:

- `tenzir` (`clickhouse-password`): SELECT, INSERT on `ocsf.*`
- `grafana` (`clickhouse-grafana-password`): SELECT on `ocsf.*` +
  `investigations.*`
- `investigations-writer` (`clickhouse-investigations-writer-password`):
  INSERT, SELECT on `investigations.*`
- `investigations-reader` (`clickhouse-investigations-reader-password`):
  SELECT on `investigations.*` + `ocsf.*`

All four are pod CIDR + localhost only. With a `grants` block present,
access is exactly what is granted (ClickHouse `<grants>` users.xml
semantics); neither investigations user can ALTER, TRUNCATE, or DROP,
wipe is not a permitted operation on this database. The `default` user
stays network-restricted to the CHI's own service FQDNs + localhost by
the operator's `host_regexp` default (empty password, per the operator
source).

**How INSERT into a Distributed table works under these grants.** The
initiator checks privileges on the table the client names:
`GRANT INSERT, SELECT ON ocsf.*` covers `ocsf.events` (the Distributed
front), so the `tenzir` user inserts fine. The shard-side leg is a
separate story: without an inter-server `<secret>` in the cluster
config (our shape — the CHI does not set one), ClickHouse connects to
the sibling shards as the per-replica cluster user, which defaults to
`default` with an empty password, and the shard executes the work as
that user. That wire path was verified live on this cluster
(2026-11-26, read-only probe: `clickhouse-client` from
`chi-tenzir-ocsf-0-0-0` to the `chi-tenzir-ocsf-0-1` service as
`default` — accepted, the operator's `host_regexp` network restriction
covers sibling CH pods). Net effect: the grants gate the front door;
shard-side work runs as the operator's network-restricted `default`
user, reachable only from this CHI's own pods. If identity forwarding
is wanted later, the operator supports a per-cluster secret
(`spec.configuration.clusters[].secret`, switches distributed
processing to `initial_user` mode) — a deliberate non-goal of this
rebuild, noted here so the next lap does not rediscover it.

## In-cluster endpoints

The operator creates the Services; name prefixes are fixed by its
namer:

- `clickhouse-tenzir.tenzir.svc.cluster.local` - CR-level service,
  load-balanced across the three shards (the front door, see above).
  HTTP 8123 + native TCP 9000 (Grafana's datasource plugin and the
  Tenzir writers' `to_clickhouse`/`from_clickhouse` legs both dial it).
- `chi-tenzir-ocsf-<shard>-<replica>` services - per-shard, headless
  (`chi-tenzir-ocsf-0-0`, `-1-0`, `-2-0`); ad-hoc `clickhouse-client`
  targets when you need a specific shard (pods are
  `chi-tenzir-ocsf-0-0-0`, `-1-0-0`, `-2-0-0`).

## Cutover runbook (operator-gated; never run from an agent lap)

Fresh slate, data forfeit by plan. Every step is a live mutation — the
operator runs it, this section only records the order. Read-only probes
(`SHOW TABLES`, `SELECT`) are fine any time.

1. **Stop the writers.** The v7 flip had the writer pipelines down
   anyway; confirm nothing is inserting (the front door's
   `system.processes` or the pipelines' own status).
2. **Drop both databases on the old cluster** (1 shard x 3 replicas,
   `ReplicatedMergeTree`: a `DROP DATABASE` is per-replica-local, so
   hit every pod — this also deletes each replica's rustfs cold parts
   and cleans the per-PVC S3-disk metadata):

   ```bash
   for p in chi-tenzir-ocsf-0-0-0 chi-tenzir-ocsf-0-1-0 chi-tenzir-ocsf-0-2-0; do
     kubectl exec -n tenzir "$p" -- clickhouse-client \
       --query "DROP DATABASE IF EXISTS ocsf SYNC; DROP DATABASE IF EXISTS investigations SYNC"
   done
   ```

3. **Tear down the old CRs.** `kubectl delete chi -n tenzir tenzir`
   (the operator removes its StatefulSets and services). The keeper CR
   goes either via Flux prune on merge (this layer's Kustomization has
   `prune: true` and `keeper.yaml` is gone from git) or explicitly:
   `kubectl delete chk -n tenzir tenzir`.
4. **Delete the leftover PVCs** — they survive CR deletion, the new
   claim size is 10Gi (PVCs cannot shrink, and the surviving
   shard-0-named PVC would carry old residue):

   ```bash
   kubectl -n tenzir delete pvc \
     data-chi-tenzir-ocsf-0-0-0 data-chi-tenzir-ocsf-0-1-0 data-chi-tenzir-ocsf-0-2-0 \
     keeper-data-chk-tenzir-ocsf-0-0 keeper-data-chk-tenzir-ocsf-0-1 keeper-data-chk-tenzir-ocsf-0-2
   ```

   (List first: `kubectl get pvc -n tenzir` — match the
   `data-chi-*` / `keeper-data-chk-*` names actually present.)

5. **Wipe the old rustfs prefixes**: the whole `tenzir/clickhouse/`
   prefix (stale 3x-era parts + any metadata orphans the drops missed —
   the new layout writes `clickhouse/0/`, `1/`, `2/` from scratch) and
   the retired `tenzir/ocsf/` parquet archive prefix. Whatever S3
   client the operator uses against rustfs
   (`storage.services.apocrathia.com:9009`) is fine; verify empty with
   a listing.
6. **Apply the new CHI**: merge to main and let Flux reconcile, or
   `kubectl apply -k` the kustomize render from the operator's
   checkout. The three shard pods come up, each running the startup
   scripts (idempotent, no Keeper dependency).
7. **Verify** (all read-only):

   ```bash
   # front door answers and the schema is what git says:
   kubectl exec -n tenzir chi-tenzir-ocsf-0-0-0 -- clickhouse-client -h clickhouse-tenzir \
     --query "SHOW TABLES FROM ocsf; SHOW TABLES FROM investigations"
   # every shard (not just the front door's lucky one) has the local tables:
   for s in 0-0 1-0 2-0; do
     kubectl exec -n tenzir chi-tenzir-ocsf-$s-0 -- clickhouse-client \
       --query "SELECT hostName(), count() FROM clusterAllReplicas('ocsf', system.tables) WHERE database IN ('ocsf','investigations') GROUP BY hostName()"
   done
   # one Distributed read + the cache layer the prototype never validated:
   kubectl exec -n tenzir chi-tenzir-ocsf-0-0-0 -- clickhouse-client -h clickhouse-tenzir \
     --query "SELECT count() FROM ocsf.events; SELECT name, type, path FROM system.disks; SELECT * FROM system.storage_policies"
   ```

   Expected: `events` + `events_local` in `ocsf`, `records` +
   `records_local` in `investigations`; three hostnames in the
   clusterAllReplicas read; `count() = 0`; `rustfs` (s3) +
   `rustfs_cache` (cache) disks and the `s3_only` policy on every
   shard. The cache-disk layer is the one piece of this rebuild with
   no prior prototype validation — if a shard fails to boot on it, the
   symptom is a `BAD_ARGUMENTS` disk error in the pod logs and the
   fallback is dropping the `rustfs_cache` disk from
   `config/00-storage-s3.xml` (point the policy volume at `rustfs`
   directly), not a revert of the whole shape.

8. **Resume the pipelines.** Writers dial the front door unchanged;
   inserts shard by `rand()` across the three shards.

## OCSF references

- Vendored schema docs in-tree: the
  [`tenzir-ocsf` skill](../.agents/skills/tenzir-ocsf/SKILL.md)
  (classes, objects, attributes, profiles; version pages under
  [`.agents/skills/tenzir-ocsf/v1.9.0/`](../.agents/skills/tenzir-ocsf/v1.9.0/)).
- Upstream schema explorer: [ocsf-schema.com](https://ocsf-schema.com)
  (the vendored docs' own reference for browsing classes and objects).
- Tenzir's OCSF normalization and lake guidance:
  [`tenzir` skill](../.agents/skills/tenzir/SKILL.md)
  ([map-to-ocsf](../.agents/skills/tenzir/guides/normalize/map-to-ocsf.md),
  [build-an-ocsf-lake-with-clickhouse](../.agents/skills/tenzir/tutorials/build-an-ocsf-lake-with-clickhouse.md)).

## Validation

```bash
kustomize build flux/manifests/03-services/clickhouse > /dev/null
kustomize build flux/manifests/04-apps/security/tenzir/clickhouse > /dev/null
xmllint --noout flux/manifests/04-apps/security/tenzir/clickhouse/config/*.xml
helm repo add altinity https://helm.altinity.com
helm template altinity-operator altinity/altinity-clickhouse-operator \
  --version 0.27.4 -n clickhouse \
  -f <(yq '.spec.values' flux/manifests/03-services/clickhouse/operator.yaml)
```

The CRs match the operator chart 0.27.4 CRD schemas. The S3 disk shape
(endpoint + `from_env` creds), JSON types, dotted columns, and
`startup_scripts` run live on the pinned `clickhouse-server:26.10.3.7`
in this cluster; the sharded Distributed layout, the
`spec.reconcile.macros` files substitution, and the cache-disk layer
are new with this rebuild and got their first live validation at the
cutover runbook's verify step (see step 7 for the cache-disk
fallback). The pod-to-pod `default`-user wire path the Distributed
engine depends on was probed live, read-only, 2026-11-26.
