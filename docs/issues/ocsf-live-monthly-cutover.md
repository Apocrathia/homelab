---
title: "ocsf cutover residue: flood-residue prune (operator-gated) + per-replica spot-check"
kind: feature
status: closed
severity: medium
source: agent
found_at: 2026-10-29
area: observability
slice: hitl
---

# ocsf cutover residue: flood-residue prune (operator-gated) + per-replica spot-check

> **Closed as superseded (2026-11-26).** Successor:
> `docs/plans/tenzir-v7-ocsf-store-rebuild.md` (delete-on-ship'd; git
> history is the archive).
> The plan's fresh-slate cutover (drop the `ocsf` and `investigations`
> databases, wipe the old rustfs prefixes, re-create everything from the
> new DDL on the 3x1 sharded store) makes every open residue item moot:
> the ~3.5M chain-break flood rows die with the dropped database (no
> prune needed), the per-replica spot-check has no replicas left to
> check (the 1x3 ReplicatedMergeTree cluster and Keeper are torn down),
> and the ``ocsf.`null` `` stray dies with the drop. The core-node
> stability gate is moot too: the v6 nodes are deleted, the v7
> deployments run the attest-verify walks.

## Problem / desired state

The monthly-partition cutover ran and the live store now matches the
canonical DDL; engine, TTL horizons, and column parity verified
2026-11-05 (Met, below). What remains is cutover residue:

- `ocsf.Detection_Finding` holds ~3.50M chain-break flood rows
  (`metadata.product.name = 'homelab-detection'`, "Detection record
  chain break") re-emitted by the investigations-attest-verify walk
  while tenzir-node-core crash churn kept breaking the record chain.
  Pruning them is a mutating `ALTER ... DELETE`; operator-gated.
- Core-node stability gate: the churn that re-floods the walk must
  stay resolved, or the prune re-fills the table.
- Per-replica `SHOW CREATE TABLE` spot-check: the 2026-11-05
  verification ran through the `ocsf-clickhouse` datasource, which
  grants neither per-replica DDL nor `system.parts`.
- ``ocsf.`null` `` stray (0 rows); disposition still pending, now
  tracked here (the DDL-convergence issue shipped and was deleted on
  ship).

## Acceptance

Met on the live store (verified 2026-11-05, read-only queries through
the `ocsf-clickhouse` datasource):

- [x] Every live class table: `ReplicatedMergeTree`,
      `PARTITION BY toYYYYMM(time)`, `ttl_only_drop_parts = 1`
      (`system.tables` engine_full).
- [x] Live TTL: `time + toIntervalDay(7) TO VOLUME 'cold'` plus
      `DELETE` at 400d; `ocsf.Network_Activity` alone at 90d
      (`system.tables` engine_full).
- [x] Every table `config/10-startup-scripts.xml` creates (the 10
      named class tables, `ocsf.fleet_assets`, ``ocsf.`null` ``, and
      `investigations.records`) matches live column-for-column
      (`system.columns` diff).
- [x] `SHOW TABLES FROM ocsf`: no `_v2` / `_daily` residue. Per the
      runbook the renamed-out old tables drop only after the
      old-vs-new row-count verify passes, so the cutover reached its
      final step.
- [x] Writers resumed, nodes green: 3 replicas Running
      (`chi-tenzir-ocsf-0-0-0` / `0-1-0` / `0-2-0`, 3d16h, no
      restarts), 3 Keeper pods green, store ~15.6 GiB and ingesting;
      data begins 2026-11-01/02 (retention wipe).
- [x] One Grafana panel over the `ocsf-clickhouse` datasource renders
      the cutover tables: `ocsf-findings.json` reads
      `ocsf.Detection_Finding`, and the 2026-11-05 verification itself
      ran through that same datasource.

Still open:

- [ ] Flood-residue prune: 3,503,910 of 3,507,888 `Detection_Finding`
      rows are chain-break residue (`homelab-detection`), 3,978 real
      findings (`trivy`); count split by `metadata.product.name`,
      2026-11-05. Mutating `ALTER ... DELETE`; needs the operator's
      explicit go.
- [ ] Core-node stability gate: tenzir-node-core churn stays
      resolved; post-prune the attestation verify walks staying
      silent is the pass signal.
- [ ] Per-replica `SHOW CREATE TABLE` spot-check on all three replicas
      plus the `system.parts` monthly-part count read; read-only
      `kubectl exec`; the datasource user is granted neither.
- [ ] ``ocsf.`null` `` disposition decided (currently 0 rows).

## Feedback loop

- Read-only store reads via the `ocsf-clickhouse` datasource:
  `SHOW TABLES FROM ocsf`, `system.tables` engine_full,
  `system.columns`; the path the 2026-11-05 verification used.
- Per-replica `kubectl exec` reads (read-only; lifted from the cutover
  runbook's Verify section before its delete-on-ship):

  ```bash
  for r in 0 1 2; do
    kubectl exec -n tenzir chi-tenzir-ocsf-0-${r}-0 -- \
      clickhouse-client --query "SHOW CREATE TABLE ocsf.Detection_Finding"
  done
  ```

  ```sql
  SELECT partition, count() AS parts
  FROM system.parts
  WHERE database = 'ocsf' AND active AND table = 'Detection_Finding'
  GROUP BY partition ORDER BY partition
  ```

  Monthly `toYYYYMM(time)` partitions (e.g. `202611_*`) are the pass
  shape; the prune mutation needs the operator's explicit go.

- `xmllint --noout flux/manifests/04-apps/security/tenzir/clickhouse/config/10-startup-scripts.xml`

## Implementation hint

The cutover runbook carried a GATE: core-node stability is the live
gate for the prune (runbook delete-on-ship'd 2026-11-20; git history
is the archive). The prune repeats the 2026-10-29 operator-directed
`ALTER ... DELETE` precedent (45,631,490 rows then, ~3.5M now).

## Notes

Store holds a single month slice per table (data begins 2026-11-01/02,
retention wipe). `investigations.records` and `ocsf.fleet_assets`
were already monthly and out of scope.

Introspection charter (scheduled volume/freshness passes over
`ocsf.*`) from the stateless-migration plan never landed; tracked
here.
