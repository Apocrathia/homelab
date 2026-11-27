# Vendored stix package

> **Navigation**: [← Configuration packages](../README.md)

The official `stix` TQL package, vendored byte-for-byte from
[github.com/tenzir/library](https://github.com/tenzir/library) @
`c6bba5f894455ce113f47e923605460b1b720edc` (2026-10-13). It fetches STIX
2.1 objects from TAXII 2.1 collections through `stix::taxii::fetch` and
maps STIX Indicators to OCSF 1.9.0 OSINT Inventory Info through the
`stix::ocsf::*` operators; the core deployment's
opencti-taxii-factory-walk
and opencti-taxii-factory-poll pipelines call them
([wiring](../../deployments/core/pipelines/opencti-taxii-factory-walk.tql)).
The upstream repo carries no license file; vendored as-is with
provenance recorded here.

## Runtime subset

Only `package.yaml` and `operators/` are runtime content; this copy
ships exactly that plus this README. `tests/`, `examples/`,
`fixtures/`, and `changelog/` dropped at the v7 copy (the v6 tree that
carried them is deleted; git history is the archive); re-copy the
whole directory from a pinned-or-newer upstream commit when
refreshing, then prune back to the runtime subset.
