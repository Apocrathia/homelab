# Vendored `tenzir` skill

Byte-identical copy of the `tenzir` documentation skill from
[github.com/tenzir/skills](https://github.com/tenzir/skills) @
`568c838d6d32bfc734e0dd09967768f7eb54be9f` (2026-11-20), Apache-2.0:
the Tenzir product docs — TQL syntax, operators, functions, parsing,
normalization, deployment. Integration setup is not vendored: the skill
routes it to <https://tenzir.com/product/integrations>. Entry point:
[`SKILL.md`](./SKILL.md). Generated upstream (synced from tenzir.com) —
never hand-edit; re-copy on refresh, from this directory:

```sh
git clone https://github.com/tenzir/skills "$TMP"
git -C "$TMP" checkout 568c838d6d32bfc734e0dd09967768f7eb54be9f  # or newer
rsync -a --delete --exclude README.md "$TMP/skills/tenzir/" .
```

Shared provenance and the sibling skill:
[`README.md`](../README.md), [`tenzir-ocsf`](../tenzir-ocsf/README.md).
