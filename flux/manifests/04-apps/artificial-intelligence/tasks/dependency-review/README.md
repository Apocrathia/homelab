# dependency-review-sweep

> **Navigation**: [← Back to Agent Tasks README](../README.md)

## Overview

Agent sweep over open Renovate MRs (schedule in the CronJob manifest):

- deterministic runner (`src/facts.py`) collects upstream facts: release age
  (GitHub releases → tags → PyPI → Docker Hub/ghcr config dates), superseded
  check, OSV vulnerabilities, upstream issue scan since the release
- hard gates (`src/invoke.py`): superseded → hold, OSV hit → block,
  major → hold, unknown release age → hold. Release staleness is enforced
  before the MR opens by Renovate's `minimumReleaseAge` (see
  `renovate.json`); when Renovate retargets an MR, the gates re-run on the
  new version
- A2A judgment turn via git-agent (`prompts/task.md`): bug storms,
  version-specific regressions, release-note signals, source validation
- posts a verdict note + `agent-review:pass|hold|block` labels on every MR
  and approves passes, one note per MR, created once and updated in place
  each sweep (no reposts). **Merge stays with the operator.**

## Classes

| Update                                                                                             | Gate              | Notes                                                                                                                                                                  |
| -------------------------------------------------------------------------------------------------- | ----------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| digest refresh                                                                                     | none              | same tag, rebuilt image (CVE-rebuild class); Trivy pre-merge scan is the phase-2 gap                                                                                   |
| patch/minor                                                                                        | superseded / OSV  | superseded → hold; OSV hit → block                                                                                                                                     |
| major                                                                                              | human review      | DB-migration risk, `agent-review:major` label                                                                                                                          |
| infra (talos, siderolabs, kubelet, authentik, tailscale, litellm, cnpg, longhorn, rabbitmq, redis) | never auto-merged | `agent-review:infra` label on every infra bump, operator-only; matched on package, title, AND branch so `ghcr.io/siderolabs/installer`-style names cannot slip through |

## Idempotency

Every open Renovate MR is re-reviewed every sweep, no freshness skip: the
sweep's own note/label writes are the MR activity, and cooldown holds must
flip to pass once the gate clears. The verdict note is created once per MR
and updated in place; unchanged bodies skip the write entirely. Labels are
recomputed each sweep, and no-op label writes are skipped so they don't bump
`updated_at`.

Agent hold/block verdicts pin. When the judgment turn downgrades an MR, the
note carries an `agent-pin: hold|block@<sha>` marker, and while the branch sha
is unchanged the MR leaves the judgment sheet and the pin stands: the
effective verdict is the more severe of (deterministic, pin), and the
original agent reason stays in the note, an unchanged branch cannot
flip block→pass between sweeps. A rebase or retarget changes the sha, clears
the pin, and the MR is re-judged fresh; a new downgrade stamps a new pin. The
operator override for a pinned hold is a manual merge, the automated
pipeline will not merge it, and there is no label that lifts a pin.

## Known upstream gotchas (baked in)

- Renovate's declared `[source]` links can be wrong (ghcr.io/trueforge-org/kubectl
  claims a Jackett source via the image's own mislabeled
  `org.opencontainers.image.source`). The runner cross-checks image labels
  and flags mismatches; the agent is told to trust neither on conflict.
- Some apps have dead/renamed GitHub sources (tdarr); release age falls back
  to ghcr manifest config `created` or Docker Hub `last_updated`.
- Helm chart sources point at chart repos (goauthentik/helm, tailscale/k8s);
  the agent resolves the app repo and returns `release_at_corrected`, which
  the runner re-checks against the cooldown gate.

## Secrets

Reuses the existing 1Password vault items (no new secrets):
`vaults/Secrets/items/gitlab-mcp-secrets` (key `gitlab-token`, REST token for
MR verdicts/approvals) and `vaults/Secrets/items/github-mcp-secrets`
(key `authorization`, may carry a Bearer prefix, normalized by the runner).

## Local run

```sh
cd src && uv run python invoke.py   # needs GITLAB_TOKEN, GITHUB_TOKEN, A2A_URL
```

## Troubleshooting

```bash
kubectl get cronjob dependency-review-sweep -n agent-tasks
kubectl get jobs -n agent-tasks
kubectl logs -n agent-tasks job/<job-name>
```
