# Vendored `tenzir` skill

Byte-identical copy of the `tenzir` documentation skill from
[github.com/tenzir/skills](https://github.com/tenzir/skills) @
`fd0b383870f5587954b0f895446f14a94b0572f0` (2026-12-08), Apache-2.0:
the Tenzir product docs — TQL syntax, operators, functions, parsing,
normalization, deployment. Integration setup is not vendored: the skill
routes it to <https://tenzir.com/product/integrations>. Entry point:
[`SKILL.md`](./SKILL.md). Generated upstream (synced from tenzir.com) —
never hand-edit; re-copy on refresh, from this directory:

```sh
git clone https://github.com/tenzir/skills "$TMP"
git -C "$TMP" checkout fd0b383870f5587954b0f895446f14a94b0572f0  # or newer
rsync -a --delete --exclude README.md "$TMP/skills/tenzir/" .
```

Shared provenance and the sibling skill:
[`README.md`](../README.md), [`tenzir-ocsf`](../tenzir-ocsf/README.md).
