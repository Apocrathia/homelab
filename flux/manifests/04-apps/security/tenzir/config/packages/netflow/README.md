# Vendored netflow package

> **Navigation**: [← Configuration packages](../README.md)

The official `netflow` TQL package, vendored byte-for-byte from
[github.com/tenzir/library](https://github.com/tenzir/library) @
`c6bba5f894455ce113f47e923605460b1b720edc` (2026-10-13). It maps
`read_netflow` v5/v9/IPFIX records to OCSF 1.9.0 Network Activity
through the `netflow::ocsf::*` operators; the netflow lane's
netflow-ingest pipeline calls `netflow::ocsf::normalize`
([wiring](../../lanes/netflow/pipelines/netflow-ingest.tql)). The
upstream repo carries no license file; vendored as-is with provenance
recorded here.

## Runtime subset

Only `package.yaml` and `operators/` are runtime content; this copy
ships exactly that plus this README. `tests/`, `examples/`, and
`changelog/` stay repo-side under the v6
[`packages/`](../../../../packages/netflow/README.md) tree until its
teardown; re-copy the whole directory from a pinned-or-newer upstream
commit when refreshing, then prune back to the runtime subset.
