# Tenzir platform configuration

The v7 configuration source for the `homelab` workspace on
platform.tenzir.com. This directory is the **source of truth**; the
platform's config repository is the deploy target.

## Layout

Four deployments, one branch each — every deployment tracks its
config branch (see [../deployments/README.md](../deployments/README.md)):

- `package.yaml` / `package.lock` — the manifest and lock (shared,
  ships on every branch)
- [`packages/`](./packages/README.md) — local packages: the `homelab`
  package (operators, sigma rule constants, tests) and the vendored
  `netflow` / `stix` / `tenzir` runtime copies (shared, ship on every
  branch)
- [`deployments/<name>/pipelines/`](./deployments/) — deployed
  pipelines (`.tql`, frontmatter for name/disabled); the file path
  under the deployment root is the pipeline identity
- `deployments/<name>/contexts/` — the deployment's context
  declarations (`.yaml`); contexts are per-deployment, so every
  consuming deployment declares its own

Deployment contents: `core` (the detection plane plus the enrichment
/ intel / introspection factory pipelines), `tetragon`, `netflow`,
`investigations`. The `deployments/` name mirrors
[../deployments/](../deployments/README.md) one to one: workload
manifests and pipeline content for the same deployment live under the
same name in both trees.

## How the repo maps onto a platform config branch

A Tenzir platform config branch (what `tenzir deployment tracker set
--branch <name>` points a deployment at) is a plain tree the engine
clones per deployment. At each branch root the platform expects:

- `pipelines/` — the deployment's pipelines (`.tql`)
- `contexts/` — the deployment's context declarations (`.yaml`)
- `packages/` — the packages the configuration resolves
- `package.yaml` / `package.lock` — the manifest and lock

This repo keeps that shape per deployment under
[`deployments/<name>/`](./deployments/) (`pipelines/` + `contexts/`),
while the shared pieces — `packages/`, `package.yaml`,
`package.lock` — live once at the `config/` root so every deployment
resolves the same package set. The `tenzir-config-sync` CI job
assembles a branch at sync time: the shared root plus the deployment
dir re-rooted at the branch root. Nothing on the platform branch
exists outside those two sources.

## Sync

The `tenzir-config-sync` CI job (`.gitlab/tenzir-config-sync.gitlab-ci.yml`)
assembles the shared root plus each deployment dir and pushes one
branch per deployment on merge to main, via the platform REST API
(draft save + commit). Each deployment auto-deploys from its branch.
A branch whose staged draft has an empty changeset already holds this
repo's content: the job reports in sync and skips the publish (the
platform refuses empty commits, and the hourly schedule runs the job
even when nothing changed).

Branch bootstrap (operator, once; ran with the v7 flip): the four
branches — `core`, `tetragon`, `netflow`, `investigations` — were
created empty (not from `main`, so the first sync landed the full tree
with no stale pipelines from the pre-flip config). The sync is
put-only: a file deleted from this repo stays on the branch until
removed in the platform UI or the branch is re-created.

Editing in the platform UI works for drafts, but treat the UI as
read-only: changes there will be overwritten by the next sync from
here.

## Auth

The CI variable `TENZIR_PLATFORM_API_KEY` (masked, protected) holds an
API key with `WorkspaceBranch.saveDraft` + `WorkspaceBranch.commitDraft`
on the homelab workspace. Rotate it in 1Password
(`Secrets/tenzir-secrets/saas-platform-mcp-api-key`) and GitLab CI
settings together.

CI sync verified: 2026-11-20T18:00:28.897428Z (single-branch era; the
per-deployment loop shipped with the v7 flip).
