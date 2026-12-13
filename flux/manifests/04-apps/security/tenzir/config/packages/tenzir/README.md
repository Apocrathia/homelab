# Vendored tenzir package

> **Navigation**: [← Configuration packages](../README.md)

The official `tenzir` utilities TQL package, vendored byte-for-byte
from [github.com/tenzir/library](https://github.com/tenzir/library) @
`fa198af05240c3bb723addc67feab019a15c7a7a` (2026-12-10). The core and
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
`changelog/` are dropped from this copy (git history is the archive);
re-copy the whole directory from a pinned-or-newer upstream commit
when refreshing, then prune back to the runtime subset. The `.tql`
operators land byte-for-byte; `package.yaml` gets the repo's hook
treatment (`---` document start, prettier layout) because pre-commit
enforces it — same conformance the original vendoring applied.

The 2026-12 refresh (the v7.0.0 GA engine bump) also retires the old
sync adaptation: upstream removed the package-level `contexts:`
declaration (lookup tables are declared in the deployment
configuration), so `package.yaml` now lands upstream-clean with no
strip-on-re-vendor step.
