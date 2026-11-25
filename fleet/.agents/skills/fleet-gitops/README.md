# fleet-gitops

Vendored skill for working the FleetDM MDM GitOps tree under `fleet/`:
org settings, fleets, policies, labels, reports, software, and configuration
profiles — plus the validation ladder (`scripts/validate.py` dry run before
CI's). Usage: [`SKILL.md`](./SKILL.md). Provenance and refresh procedure:
[`../README.md`](../README.md).

## Vendored split

Upstream: `.claude/skills/fleet-gitops` in
[github.com/fleetdm/fleet](https://github.com/fleetdm/fleet) at pinned
commit `53b0c0e4`; full pin, adaptations, and refresh procedure in
[`../README.md`](../README.md). Known superseder: none.

- **Locally owned** (hook-checked, prettier-clean): `SKILL.md`
  (hand-adapted) and this `README.md`.
- **Frozen** (upstream bytes; excluded from prettier, `end-of-file-fixer`,
  `trailing-whitespace`): `references/**` (near-verbatim upstream with two
  documented path fixes) and `scripts/**` (`validate.py` byte-identical,
  sha256-pinned).

Verified against the excludes in `.pre-commit-config.yaml` and
`.prettierignore`, which name exactly `SKILL.md` and the root `README.md` as
checked. `references/README.md` and `scripts/README.md` are hand-authored
navigation stubs; they sit under frozen directories, so they ride the frozen
side of the excludes.
