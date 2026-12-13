# Vendored stix package

> **Navigation**: [← Configuration packages](../README.md)

The official `stix` TQL package, vendored byte-for-byte from
[github.com/tenzir/library](https://github.com/tenzir/library) @
`fa198af05240c3bb723addc67feab019a15c7a7a` (2026-12-10). It fetches STIX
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
ships exactly that plus this README. `tests/`, `examples`,
`fixtures/`, and `changelog/` are dropped from this copy (git history
is the archive); re-copy the whole directory from a pinned-or-newer
upstream commit when refreshing, then prune back to the runtime
subset. The `.tql` operators land byte-for-byte; `package.yaml` gets
the repo's hook treatment (`---` document start, prettier layout)
because pre-commit enforces it — same conformance the original
vendoring applied.
