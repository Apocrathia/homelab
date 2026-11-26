# homelab package tests

> **Navigation**: [← homelab package](../README.md)

tenzir-test baselines for every operator in
[`../operators/`](../operators/README.md). From
`flux/manifests/04-apps/security/tenzir/`:

```sh
TENZIR_BINARY="uvx tenzir@7.0.0rc8 run" \
  uvx 'tenzir-test<3' config/packages/homelab
```

Pin the runner to the deployed engine version (the v7 deployment
images live in [../../deployments/](../../deployments/)); the
PyPI version string drops the docker tag's dashes
(`7.0.0-rc.8` → `7.0.0rc8`). The `run` suffix is load-bearing on the
v7 PyPI wrapper: it ships without the platform CLI, so every
`tenzir <pipeline>` invocation the harness performs must go through
`tenzir run`; without it the version probe fails with
`tenzir has no flag --bare-mode`. The suite needs no node binary.
Baselines regenerate with `--update`. `tenzir-test<3`
and the positional package dir are suite-wide invocation contracts
([why](../../../../README.md#running-the-package-tests)).

The sigma rule constants are pinned by
[`sigma-rules-constants.tql`](./sigma-rules-constants.tql): the
k8s-audit lane's mapped event trips the homelab secret-created rule
through `sigma rules=homelab::$sigma_rules` — the exact source shape
the sigma-detect pipeline loads. The fleet host inventory map is
pinned by [`fleet-host-inventory.tql`](./fleet-host-inventory.tql).
