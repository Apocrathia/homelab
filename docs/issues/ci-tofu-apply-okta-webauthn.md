---
title: "tofu-apply red on every terraform-touching merge: Okta WebAuthn 400"
kind: bug
status: open
severity: medium
source: ci
found_at: 2026-11-21
found_by: sustained-run handoff
area: flux
slice: afk
---

# tofu-apply red on every terraform-touching merge: Okta WebAuthn 400

## Problem / desired state

Since 2026-11-20, every push pipeline on main that ran `tofu-apply` failed
the same way: the `okta/authenticator` unit dies updating
`okta_authenticator_method_webauthn.this` (main.tf:35) with "Error updating
WebAuthn authenticator method" / 400 Bad Request. Verified identical traces
on four consecutive terraform-touching merges:

- `e81648bec` (tailscale split-dns device lookup, pipeline 3096509058)
- `9c31b9d8a` (remove controld-dns, pipeline 3097497654)
- `6c2e5e657` (tailnet-tagowners, pipeline 3098730747)
- `1e94d4720` (revert/tagowners-admin, pipeline 3098864869)

No terraform-touching merge has landed since, so the failure is standing and
the next one goes red again. This is one of the two failure classes behind
the board's standing "failed default-branch pipelines" count (the other,
the hourly `tenzir-config-sync` apk failure, is owned by open !6159).

## Repro

Any merge touching `terraform/` runs `tofu-apply` in CI; the job log ends
with the Okta 400 above (12 of 13 terragrunt units succeed; only the okta
authenticator unit fails).

## Acceptance

- A terraform-touching MR pipeline on main runs `tofu-apply` green.
- The okta authenticator unit applies or plans clean against the live Okta
  org.

## Feedback loop

- CI: the `tofu-apply` job on a branch touching `terraform/`
- Local render/lint where applicable (`pre-commit run --files`)

## Implementation hint

Read the full failure context in any of the four job traces above (e.g. job
18253834701). Likely angles: provider version drift against the Okta API,
a field the API now rejects on update, or drift between tofu state and the
live authenticator. The purge-damage audit (2026-11-20) also queued tofu
follow-ups around gatus-authentik / kopia-authentik workspace Synced state —
check whether the same lap should confirm those.

## Notes

The hourly scheduled-pipeline reds are a different failure
(`tenzir-config-sync`, apk denied under the non-root runner) already owned by
open MR !6159 (pure-Python rewrite, blocked by its own semgrep finding).
Evidence paths are GitLab pipeline/job ids above — durable. Scratch reports
are Mac-local and not durable.
