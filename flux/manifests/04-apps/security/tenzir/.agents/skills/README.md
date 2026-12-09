# Vendored tenzir skills

Two documentation skills vendored from
[github.com/tenzir/skills](https://github.com/tenzir/skills) @
`fd0b383870f5587954b0f895446f14a94b0572f0` (2026-12-08), Apache-2.0.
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
git -C /tmp/tenzir-skills checkout fd0b383870f5587954b0f895446f14a94b0572f0  # or newer
rsync -a --delete --exclude README.md /tmp/tenzir-skills/skills/tenzir/    tenzir/
rsync -a --delete --exclude README.md /tmp/tenzir-skills/skills/tenzir-ocsf/ tenzir-ocsf/
```

After the copy, re-apply the `tenzir-ocsf` prune: keep only the
version-neutral `docs/` tree and the OCSF version tree matching the
deployed engine's OCSF default (today `v1.9.0/`, YAML schema files;
upstream's latest stable is v1.10.0); `git rm` every other `v*/` tree.
Bump the kept version when the tenzir engine's OCSF default moves. Rationale and
provenance: [`tenzir-ocsf/README.md`](./tenzir-ocsf/README.md).

Also re-apply the one local patch: the
`tenzir/guides/detect/check-sigma-rule-compatibility-with-ocsf.md`
self-link targets `#windows-process-creation`. Upstream pins the
`#sigma-windows-process-creation` anchor with an explicit `<a id>` tag;
`check_links.py` only slugs markdown headings, so the local retarget to
the heading slug stays.
