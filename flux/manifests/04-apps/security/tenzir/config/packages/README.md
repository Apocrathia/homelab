# Configuration packages

> **Navigation**: [← Configuration](../README.md)

Local TQL packages of the `homelab` configuration, one folder per
package, resolved as `path` dependencies from
[`../package.yaml`](../package.yaml):

- [`homelab/`](./homelab/README.md) — parse, OCSF mapping, findings,
  and record-integrity operators for the feeds this repo ingests, plus
  the sigma rule constants
- [`netflow/`](./netflow/README.md) — vendored `read_netflow` → OCSF
  Network Activity mapping (the netflow lane)
- [`stix/`](./stix/README.md) — vendored TAXII 2.1 fetch + STIX → OCSF
  OSINT mapping (the core lane's intel factory)
- [`tenzir/`](./tenzir/README.md) — vendored utilities; the OSINT
  context pair the core and netflow lanes load through

Every branch of a lane ships the whole `packages/` tree (the CI sync
assembles `package.yaml`, `package.lock`, and `packages/` into every
lane branch), so a package operator is available to every lane even
though only some lanes call it.
