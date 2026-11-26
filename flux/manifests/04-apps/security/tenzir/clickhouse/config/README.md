# ClickHouse cluster configuration

> **Navigation**: [← ClickHouse datalake](../README.md)

The two XML files here are the source of truth for the tenzir
ClickHouse cluster's `config.d` content; the cluster CR
([`../cluster.yaml`](../cluster.yaml)) carries only placeholder keys (the replacements stitch overwrites them).

| File                                                 | Role                                                                                                                                                                                                                                       |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| [`00-storage-s3.xml`](./00-storage-s3.xml)           | S3-only storage policy: `rustfs` disk (S3, `tenzir` bucket under `clickhouse/{shard}/` per-pod prefixes, credentials from the `tenzir-secrets` item via `CH_S3_*` env) wrapped in the bounded `rustfs_cache` read cache; policy `s3_only`. |
| [`10-startup-scripts.xml`](./10-startup-scripts.xml) | Boot-time DDL: the `investigations` database + `investigations.records_local`/`records` (single-JSON shape, Distributed front) and `ocsf.events_local`/`events`. **Ordering is load-bearing**, see the ordering note inside.               |

## Stitch contract

These files are packaged by the `tenzir-clickhouse-config` configMap
(`disableNameSuffixHash: true`, stable name) and byte-copied into the
ClickHouseInstallation's `spec.configuration.files` by the two
`replacements` rules in
[`../kustomization.yaml`](../kustomization.yaml), the same
configMapGenerator + replacements idiom the tenzir pipelines use for their
TQL. The `files` entries in `cluster.yaml` are empty-string
placeholders the replacements overwrite; edit the XML files here, never
`cluster.yaml`.

One operator-side macro runs over both files before they land in a pod
(`spec.reconcile.macros.sections.files.enabled: true` in
`cluster.yaml`): the `clickhouse/{shard}/` endpoint token in
`00-storage-s3.xml` is expanded per pod to the shard's prefix. Keep any
future edits free of `{...}` tokens unless a per-pod value is intended -
ClickHouse itself does not expand server macros inside disk endpoints.

Table-shape doctrine (single-JSON column, vendor decision rule, the
typed-column failure story) lives in
[`../README.md`](../README.md).
