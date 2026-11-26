# Tenzir platform configuration

The v7 configuration source for the `homelab` workspace on
platform.tenzir.com. This directory is the **source of truth**; the
platform's config repository is the deploy target.

## Layout

Four lanes, one branch each — every deployment tracks its lane branch
(see [../deployments/README.md](../deployments/README.md)):

- `package.yaml` / `package.lock` — the manifest and lock (shared,
  ships on every branch)
- [`packages/`](./packages/README.md) — local packages: the `homelab`
  package (operators, sigma rule constants, tests) and the vendored
  `netflow` / `stix` / `tenzir` runtime copies (shared, ship on every
  branch)
- `lanes/<lane>/pipelines/` — deployed pipelines (`.tql`, frontmatter
  for name/disabled); the file path under the lane root is the
  pipeline identity
- `lanes/<lane>/contexts/` — the lane's context declarations
  (`.yaml`); contexts are per-deployment, so every consuming lane
  declares its own

Lane contents: `core` (the detection plane plus the enrichment /
intel / introspection factory lanes), `tetragon`, `netflow`,
`investigations`.

## Sync

The `tenzir-config-sync` CI job (`.gitlab/tenzir-config-sync.gitlab-ci.yml`)
assembles the shared root plus each lane dir and pushes one branch per
lane on merge to main, via the platform REST API (draft save +
commit). Each deployment auto-deploys from its lane branch.

Branch bootstrap (operator, once): create the four branches — `core`,
`tetragon`, `netflow`, `investigations` — empty (not from `main`, so
the first sync lands the full tree with no stale pipelines from the
pre-flip config). The sync is put-only: a file deleted from this repo
stays on the branch until removed in the platform UI or the branch is
re-created.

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
lane loop ships with the v7 flip).
