# Vendored `tenzir-ocsf` skill (subset)

Pruned copy of the `tenzir-ocsf` schema skill from
[github.com/tenzir/skills](https://github.com/tenzir/skills) @
`568c838d6d32bfc734e0dd09967768f7eb54be9f` (2026-11-20), Apache-2.0:
the OCSF (Open Cybersecurity Schema Framework) reference — classes,
objects, attributes, profiles, extensions, event normalization. Entry
point: [`SKILL.md`](./SKILL.md).

**Subset vendoring.** Upstream ships every OCSF version (1.0.0 through
1.9.0, 1.10.0-dev) as one YAML schema tree per version, plus the
version-neutral `docs/` (articles, FAQs, introduction). This copy
keeps only `docs/` and the latest stable version — [v1.9.0/](v1.9.0/),
the OCSF default of the tenzir engine. Retained files stay
byte-identical to upstream at the pinned commit: the prune deletes
files, it never edits them.

Generated upstream — never hand-edit. Refresh from this directory:
re-copy from upstream, then re-apply the prune.

```sh
git clone https://github.com/tenzir/skills "$TMP"
git -C "$TMP" checkout 568c838d6d32bfc734e0dd09967768f7eb54be9f  # or newer
rsync -a --delete --exclude README.md "$TMP/skills/tenzir-ocsf/" .
# Re-apply the prune: git rm every version directory except the latest
# stable (today v1.9.0/).
```

Also re-apply the one local patch:
`docs/articles/representing-process-parentage.md` carries a
doubled-parenthesis link typo upstream (`]((url))`); the local copy
drops the extra pair.

When the tenzir engine's OCSF default moves to a new version, refresh
and re-prune, keeping the new latest stable in place of `v1.9.0/`.

Shared provenance and the sibling skill:
[`README.md`](../README.md), [`tenzir`](../tenzir/README.md).
