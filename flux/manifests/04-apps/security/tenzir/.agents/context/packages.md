# The `homelab` TQL package

Anatomy of
[`config/packages/homelab/`](../../config/packages/homelab/README.md),
the local TQL package of the `homelab` configuration (resolved as a
`path` dependency from
[`config/package.yaml`](../../config/package.yaml); the CI sync ships
the whole `packages/` tree on every config branch, so every deployment
can call every operator). Vendored docs: the package
[guide](../skills/tenzir/guides/manage-packages.md) (create /
install / test / publish),
[`tenzir package add`](../skills/tenzir/reference/cli.md#tenzir-package-add)
and [`tenzir package list`](../skills/tenzir/reference/cli.md#tenzir-package-list)
(installing and listing packages; formerly the `package_add` /
`package_list` operators), package testing in the guide's
[test section](../skills/tenzir/guides/manage-packages.md#test-a-package).

## Anatomy

One folder per feed under
[`operators/`](../../config/packages/homelab/operators/README.md), each
operator a self-contained pipeline stage:

- `parse.tql` — raw payload → structured record
- `ocsf/map.tql` — structured record → OCSF event
- `findings/stamp.tql` — Detection Finding (2004) post-processing: the
  stable uid (rule id + subject fingerprint) the ClickHouse dedup and
  the triage lifecycle joins use

Plus `constants.tql`, the sigma rule set as package constants (the v7
sigma operator takes `rules=` inline; one rule per list element,
verbatim YAML).

## Tests

[`tests/`](../../config/packages/homelab/tests/README.md) pins every
operator's output as tenzir-test baselines — `<name>.input` /
`<name>.tql` / `<name>.txt` triplets. Run from
`flux/manifests/04-apps/security/tenzir/`:

```sh
TENZIR_BINARY="uvx tenzir@7.0.0rc8 run" \
  uvx 'tenzir-test<3' config/packages/homelab
```

Pin the runner to the deployed engine version (the images in
`deployments/*/helmrelease.yaml`; the runner banner confirms the pin
on every run). All baselines must stay warning-free.

## Library-first

Durable guidance: before writing any new TQL operator, OCSF mapping, or
detection package here, check
[github.com/tenzir/library](https://github.com/tenzir/library) first —
leverage its packages wherever possible instead of inventing our own.
Precedent: the hand-rolled `homelab` netflow map was retired in favor
of the official library `netflow` package — vendored at
[`config/packages/netflow/`](../../config/packages/netflow/README.md),
wired into the netflow deployment as `netflow::ocsf::normalize`.

## Adding a feed end to end

1. Operators: `operators/<feed>/parse.tql` and `operators/<feed>/ocsf/map.tql`
2. Baselines: `<feed>-parse` and `<feed>-ocsf-map` triplets in
   [`tests/`](../../config/packages/homelab/tests/README.md)
3. A `README.md` for the new operator folder
4. The consuming deployment's pipeline under
   [`config/deployments/<name>/pipelines/`](../../config/README.md) (the
   CI sync ships the shared `packages/` tree with every branch; no
   mount wiring exists to forget)

## Sources

- [`config/packages/README.md`](../../config/packages/README.md) —
  package source of truth, per-package pointers
- [`config/packages/homelab/README.md`](../../config/packages/homelab/README.md)
  — package layout and convention
- [`operators/README.md`](../../config/packages/homelab/operators/README.md)
  and the per-feed READMEs — stage taxonomy
- [`tests/README.md`](../../config/packages/homelab/tests/README.md) —
  runner command and engine-version pin
- [`config/README.md`](../../config/README.md) — layout and the sync
