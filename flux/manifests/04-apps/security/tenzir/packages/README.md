# Packages

> **Navigation**: [← Tenzir](../README.md)

**Superseded (v6, frozen):** nothing live reads this tree. The v7
configuration ships its own package source at
[`../config/packages/`](../config/packages/README.md) (the `homelab`
package plus the vendored `netflow` / `stix` / `tenzir` copies), synced
to the platform one branch per lane by the `tenzir-config-sync` CI job.
This tree stays on disk unreferenced, awaiting a teardown MR.

Shared TQL package source for five of the seven nodes, rendered as ConfigMaps by the
root [`kustomization.yaml`](../kustomization.yaml) and mounted read-only
into the node pods at `/etc/tenzir/packages`. One source of truth: the
tenzir-test baselines in [`homelab/tests/`](./homelab/tests/README.md)
pin every operator's output, and the runner must match the deployed
engine version.
