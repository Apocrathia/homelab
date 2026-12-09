# Vendored `tenzir-ocsf` skill (subset)

Pruned copy of the `tenzir-ocsf` schema skill from
[github.com/tenzir/skills](https://github.com/tenzir/skills) @
`fd0b383870f5587954b0f895446f14a94b0572f0` (2026-12-08), Apache-2.0:
the OCSF (Open Cybersecurity Schema Framework) reference — classes,
objects, attributes, profiles, extensions, event normalization. Entry
point: [`SKILL.md`](./SKILL.md).

**Subset vendoring.** Upstream ships every OCSF version (1.0.0 through
1.10.0, 1.11.0-dev) as one YAML schema tree per version, plus the
version-neutral `docs/` (articles, FAQs, introduction). This copy
keeps only `docs/` and the tenzir engine's OCSF default —
[v1.9.0/](v1.9.0/), one stable behind upstream's latest. Retained files stay
byte-identical to upstream at the pinned commit: the prune deletes
files, it never edits them.

Generated upstream — never hand-edit. Refresh from this directory:
re-copy from upstream, then re-apply the prune.

```sh
git clone https://github.com/tenzir/skills "$TMP"
git -C "$TMP" checkout fd0b383870f5587954b0f895446f14a94b0572f0  # or newer
rsync -a --delete --exclude README.md "$TMP/skills/tenzir-ocsf/" .
# Re-apply the prune: git rm every version directory except the
# engine's OCSF default (today v1.9.0/).
```

Also re-apply the one local patch:
`docs/articles/representing-process-parentage.md` carries a
doubled-parenthesis link typo upstream (`]((url))`); the local copy
drops the extra pair.

When the tenzir engine's OCSF default moves to a new version, refresh
and re-prune, keeping the new default in place of `v1.9.0/`.

Shared provenance and the sibling skill:
[`README.md`](../README.md), [`tenzir`](../tenzir/README.md).
