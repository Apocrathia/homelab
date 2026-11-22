# homelab package tests

> **Navigation**: [← homelab package](../README.md)

tenzir-test baselines for every operator in
[`../operators/`](../operators/README.md). From
`flux/manifests/04-apps/security/tenzir/`:

```sh
TENZIR_BINARY="uvx tenzir@<deployed-engine-version>" \
TENZIR_NODE_BINARY="uvx --from tenzir@<deployed-engine-version> tenzir-node" \
  uvx 'tenzir-test<3' packages/homelab packages/netflow packages/stix packages/tenzir
```

Pin both binaries to the deployed engine version (the node images live in
the node HelmReleases); the baselines currently regenerate clean at
v6.20.1 — engines 6.21+ emit ocsf_derive/ocsf_cast deprecation warnings
the baselines predate, so a future engine bump regenerates them. `tenzir-test<3`
and the positional package dirs are suite-wide invocation contracts
([why](../../../README.md#running-the-package-tests)).
