# Configuration packages

> **Navigation**: [← Configuration](../README.md)

Local TQL packages of the `homelab` configuration, one folder per
package, resolved as `path` dependencies from
[`../package.yaml`](../package.yaml):

- [`homelab/`](./homelab/README.md) — parse, OCSF mapping, findings,
  and record-integrity operators for the feeds this repo ingests, plus
  the sigma rule constants
- [`netflow/`](./netflow/README.md) — vendored `read_netflow` → OCSF
  Network Activity mapping (the netflow deployment)
- [`stix/`](./stix/README.md) — vendored TAXII 2.1 fetch + STIX → OCSF
  OSINT mapping (the core deployment's intel factory)
- [`tenzir/`](./tenzir/README.md) — vendored utilities; the OSINT
  context pair the core and netflow deployments load through

Every config branch ships the whole `packages/` tree (the CI sync
assembles `package.yaml`, `package.lock`, and `packages/` into every
per-deployment loop), so a package operator is available to every
deployment even
though only some deployments call it.
