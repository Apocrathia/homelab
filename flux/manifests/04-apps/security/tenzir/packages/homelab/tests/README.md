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
the node HelmReleases); the baselines currently regenerate clean at the
deployed version — engines before 6.21 lack the ocsf_derive/ocsf_cast
deprecation warnings the baselines carry, so the suite reds on older
engines. `tenzir-test<3`
and the positional package dirs are suite-wide invocation contracts
([why](../../../README.md#running-the-package-tests)).
