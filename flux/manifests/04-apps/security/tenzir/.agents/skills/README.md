# Vendored tenzir skills

Two documentation skills vendored from
[github.com/tenzir/skills](https://github.com/tenzir/skills) @
`568c838d6d32bfc734e0dd09967768f7eb54be9f` (2026-11-20), Apache-2.0.
Both are generated upstream (synced from tenzir.com docs): never
hand-edit; re-copy on refresh.

| Skill                                     | Covers                                                                                         |
| ----------------------------------------- | ---------------------------------------------------------------------------------------------- |
| [`tenzir/`](./tenzir/README.md)           | Tenzir product docs — TQL syntax, operators, functions, deployment; integrations on tenzir.com |
| [`tenzir-ocsf/`](./tenzir-ocsf/README.md) | OCSF schema reference — classes, objects, attributes, profiles, extensions, normalization      |

## Refresh

From this directory: re-clone upstream, check out the pinned commit (or
newer), and copy both trees over; `--exclude README.md` keeps the
hand-written folder READMEs (and protects them from `--delete`, so
directories upstream dropped survive as README-only husks — remove
those after the copy).

```sh
git clone https://github.com/tenzir/skills /tmp/tenzir-skills
git -C /tmp/tenzir-skills checkout 568c838d6d32bfc734e0dd09967768f7eb54be9f  # or newer
rsync -a --delete --exclude README.md /tmp/tenzir-skills/skills/tenzir/    tenzir/
rsync -a --delete --exclude README.md /tmp/tenzir-skills/skills/tenzir-ocsf/ tenzir-ocsf/
```

After the copy, re-apply the `tenzir-ocsf` prune: keep only the
version-neutral `docs/` tree and the latest stable OCSF version tree
(today `v1.9.0/`, YAML schema files); `git rm` every other `v*/` tree
(upstream dropped the per-version `v*.md` summary pages). Bump the kept
version when the tenzir engine's OCSF default moves. Rationale and
provenance: [`tenzir-ocsf/README.md`](./tenzir-ocsf/README.md).

Also re-apply the one local patch: the
`tenzir/guides/detect/check-sigma-rule-compatibility-with-ocsf.md`
self-link targets `#windows-process-creation`. Upstream pins the
`#sigma-windows-process-creation` anchor with an explicit `<a id>` tag;
`check_links.py` only slugs markdown headings, so the local retarget to
the heading slug stays.
