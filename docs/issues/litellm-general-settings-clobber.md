---
title: "litellm include-merge clobbers chart general_settings (rate limits + UI creds silently dead)"
kind: bug
status: open
severity: medium
source: agent
found_at: 2026-12-05
found_by: litellm-tf lap 1 first apply
area: agents
slice: litellm-tf-config
---

# litellm include-merge clobbers chart general_settings

## Problem / desired state

The litellm HelmRelease renders `general_settings` into config.yaml and
`include:`s `litellm.yml` (models.yaml) for the model config. LiteLLM's
include merge **overrides non-list values**, so the yml's
`general_settings` (header mappings, guardrail skip) replaces the
chart's wholesale. Consequences, all silent until the litellm tofu
workspace made the first-ever `/model/new` call and got
`Set STORE_MODEL_IN_DB='True'`:

- `store_model_in_db: true` was dead (fixed in the store-model-in-db
  MR by moving the flag into litellm.yml)
- `default_max_tokens: 1000000`, `default_tpm_limit: 60000`,
  `default_rpm_limit: 600` are NOT in effect — keys run on LiteLLM's
  internal defaults. The litellm-tf MR body's "wildcards bounded by
  60k TPM / 600 RPM per key" claim is false in practice until these
  are restored.
- `ui_username` / `ui_password` are likewise clobbered; Admin UI basic
  auth likely broken (SSO is the working path, so it went unnoticed).

## Repro

Read-only: `kubectl -n litellm get cm litellm-config -o
jsonpath='{.data.config\.yaml}'` shows the chart-side
`general_settings` including the limits; the included models.yaml
carries its own `general_settings`; LiteLLM v1.108.2
`resolve_includes` docstring: "List values are extended and every other
value is overridden."

## Acceptance

- Operator decision recorded: either move the default\_\* limits (+ UI
  creds handling) into `litellm.yml`'s general_settings so they are
  actually effective, or delete them from helm values as dead config.
- Note: restoring the limits CHANGES live behavior (keys suddenly get
  60k TPM / 600 RPM caps they do not have today) — that is the point,
  but it needs an explicit operator go.

## Notes

Found during the litellm tofu-workspace first apply (workspace
ReconcileError, 9 of 17 resources created before the model-write
rejection). Root-cause chain in the fix MR.
