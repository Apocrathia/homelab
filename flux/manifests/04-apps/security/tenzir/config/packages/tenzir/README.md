# Vendored tenzir package

> **Navigation**: [← Configuration packages](../README.md)

The official `tenzir` utilities TQL package, vendored byte-for-byte
from [github.com/tenzir/library](https://github.com/tenzir/library) @
`c6bba5f894455ce113f47e923605460b1b720edc` (2026-10-13). The core and
netflow lanes use its OSINT pair: `tenzir::osint::update_context`
loads OCSF OSINT Inventory Info events into the `ocsf-osint` lookup
table (the lanes' opencti-osint-loader pipelines,
[wiring](../../lanes/core/pipelines/opencti-osint-loader.tql)), and
`tenzir::osint::enrich` stamps matched OSINT objects onto in-stream
category-4 events (the netflow lane's netflow-ingest). The package's
`detect/` and `ocsf/` operators ride along unreferenced. The upstream
repo carries no license file; vendored as-is with provenance recorded
here.

## Runtime subset

Only `package.yaml` and `operators/` are runtime content; this copy
ships exactly that plus this README. `tests/`, `examples/`, and
`changelog/` stay repo-side under the v6
[`packages/`](../../../../packages/tenzir/README.md) tree until its
teardown; re-copy the whole directory from a pinned-or-newer upstream
commit when refreshing, then prune back to the runtime subset.
