# Vendored tenzir package

> **Navigation**: [← Configuration packages](../README.md)

The official `tenzir` utilities TQL package, vendored byte-for-byte
from [github.com/tenzir/library](https://github.com/tenzir/library) @
`c6bba5f894455ce113f47e923605460b1b720edc` (2026-10-13). The core and
netflow pipelines use its OSINT pair: `tenzir::osint::update_context`
loads OCSF OSINT Inventory Info events into the `ocsf-osint` lookup
table (the deployments' opencti-osint-loader pipelines,
[wiring](../../deployments/core/pipelines/opencti-osint-loader.tql)), and
`tenzir::osint::enrich` stamps matched OSINT objects onto in-stream
category-4 events (the netflow deployment's netflow-ingest). The
package's
`detect/` and `ocsf/` operators ride along unreferenced. The upstream
repo carries no license file; vendored as-is with provenance recorded
here.

## Runtime subset

Only `package.yaml` and `operators/` are runtime content; this copy
ships exactly that plus this README. `tests/`, `examples/`, and
`changelog/` dropped at the v7 copy (the v6 tree that carried them is
deleted; git history is the archive); re-copy the whole directory from
a pinned-or-newer upstream commit when refreshing, then prune back to
the runtime subset.
