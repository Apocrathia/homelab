# Vendored netflow package

> **Navigation**: [← Configuration packages](../README.md)

The official `netflow` TQL package, vendored byte-for-byte from
[github.com/tenzir/library](https://github.com/tenzir/library) @
`fa198af05240c3bb723addc67feab019a15c7a7a` (2026-12-10). It maps
`read_netflow` v5/v9/IPFIX records to OCSF 1.9.0 Network Activity
through the `netflow::ocsf::*` operators; the netflow deployment's
netflow-ingest pipeline calls `netflow::ocsf::normalize`
([wiring](../../deployments/netflow/pipelines/netflow-ingest.tql)). The
upstream repo carries no license file; vendored as-is with provenance
recorded here.

## Runtime subset

Only `package.yaml` and `operators/` are runtime content; this copy
ships exactly that plus this README. `tests/`, `examples/`, and
`changelog/` are dropped from this copy (git history is the archive);
re-copy the whole directory from a pinned-or-newer upstream commit
when refreshing, then prune back to the runtime subset. The `.tql`
operators land byte-for-byte; `package.yaml` gets the repo's hook
treatment (`---` document start, prettier layout) because pre-commit
enforces it.

The 2026-12 refresh (the v7.0.0 GA engine bump) was required for
compilation: the previously-vendored map used `move` inside
conditional expressions, which the GA parser rejects
("`move` is not allowed in a conditional branch"); upstream replaced
them with `if`-statement moves.
