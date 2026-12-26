# GitLab CI/CD Pipeline

This directory contains the GitLab CI/CD configuration files for the homelab project.

## Pipeline Structure

### Main Pipeline File

- **`.gitlab-ci.yml`** - Orchestrates all jobs via includes

### Pipeline Components

| File                              | Stage         | Trigger                          | Purpose                                                                                   |
| --------------------------------- | ------------- | -------------------------------- | ----------------------------------------------------------------------------------------- |
| `chart-tag.gitlab-ci.yml`         | deploy        | `Chart.yaml` changes             | Creates Git tags for Helm chart releases                                                  |
| `chart-oci-publish.gitlab-ci.yml` | deploy        | main (idempotent)                | Publishes generic-app chart to the GitLab OCI registry                                    |
| `rtorrent-image.gitlab-ci.yml`    | test/deploy   | main (idempotent)                | Builds and publishes the vanilla rtorrent image to the container registry                 |
| `kustomize-diff.gitlab-ci.yml`    | verify        | MR (manifest changes)            | Posts rendered manifest diffs to MR comments                                              |
| `mr-change-summary.gitlab-ci.yml` | verify        | MR (any)                         | Invokes mr-summary-agent (A2A) to post a change summary                                   |
| `scorecard.gitlab-ci.yml`         | verify        | MR (manifest changes)            | Runs OpenSSF Scorecard on changed dependencies                                            |
| `tofu.gitlab-ci.yml`              | verify/deploy | MR/main (terraform changes)      | OpenTofu plan/apply for Proxmox VMs                                                       |
| `pages.gitlab-ci.yml`             | deploy        | main/schedule (docs changes)     | Builds and publishes GitLab Pages (MkDocs)                                                |
| `fleet/.gitlab-ci.yml`            | deploy        | MR/main/schedule (fleet config)  | Fleet GitOps (`fleetctl gitops`)                                                          |
| `ansible/.gitlab-ci.yml`          | test/deploy   | MR/main (`ansible/**` changes)   | Ansible validate/check/apply + nightly drift                                              |
| `gitleaks.gitlab-ci.yml`          | test          | MR (all files)                   | Secret scanning on MR commits                                                             |
| `kube-linter.gitlab-ci.yml`       | test          | MR (manifest changes)            | Kubernetes manifest security linting                                                      |
| `trivy.gitlab-ci.yml`             | test          | MR (IaC changes)                 | IaC security scanning for Terraform and K8s                                               |
| `shellcheck.gitlab-ci.yml`        | test          | MR (shell script changes)        | Shell script static analysis                                                              |
| `semgrep.gitlab-ci.yml`           | test          | MR (code changes)                | SAST for Python, Go, JS, TS                                                               |
| `pre-commit.gitlab-ci.yml`        | pre-commit    | MR (any)                         | One CI job per pre-commit repo, generated from `.pre-commit-config.yaml` (child pipeline) |
| `context-links.gitlab-ci.yml`     | test          | MR (AGENTS.md/`.agents` changes) | Checks agent-context markdown links and anchors                                           |

## Stages

```yaml
stages:
  - pre-commit # Per-hook pre-commit checks (generated child pipeline)
  - test # Validation, security scanning
  - verify # Kustomize diff, Scorecard, Tofu plan
  - deploy # Chart tagging, OCI chart publish, rtorrent image publish, Tofu apply (manual)
```

## Pipeline Details

### Kustomize Diff

Runs on MRs that modify `flux/manifests/**/*`. Builds kustomize overlays for both source and target branches, diffs them, and posts results as an MR comment.

**Requirements**:

- `KUSTOMIZE_TOKEN` - Personal access token with API scope for posting comments

### MR Change Summary

Runs on every MR. Builds a prompt from the MR title, description, changed files, per-file change volume (numstat), and a version-pin-filtered diff (pin/digest/Renovate-config hunks only), then invokes the dedicated in-cluster `mr-summary-agent` (kagent) over A2A. The agent fetches upstream context (release notes, PRs, issues) for each version delta and posts a single self-updating comment to the MR via the gitlab-mcp server. Manual (non-version) changes are summarized at file level from the changed-files and change-volume lists.

**Energy gate**: before invoking the agent, the job hashes the filtered diff and changed-files list and compares against the `<!-- hash:... -->` trailer on the existing change-summary comment. If the hash matches, the agent is **not invoked** at all (no energy spent on local inference). Rebases that don't change the actual diff — and prose-only edits that leave the pin hunks untouched — become 0-cost no-ops.

**How it works**:

- `.gitlab/scripts/mr_change_summary_prompt.py` renders the prompt from `CI_*` env vars, filters the diff to version-pin hunks, and writes the filtered diff to a sidecar for hashing (avoids shell-quoting hazards).
- `.gitlab/scripts/mr_change_summary_invoke.py` computes the input hash (filtered diff + changed-files list), checks for an existing comment via the GitLab API (`JOB-TOKEN` read), and either skips the agent entirely or runs the multi-turn A2A SDK loop modelled on `flux/manifests/04-apps/artificial-intelligence/tasks/scheduled-agent-invoke/src/invoke.py`.
- After the agent posts/updates the comment, CI rewrites the body to append a `<!-- hash:abcdef... -->` trailer. The trailer is the cache key for the next run and the verification token for this run.
- Trailer writes use `AGENT_TOKEN` (a project PAT with `api` scope); GitLab.com rejects `CI_JOB_TOKEN` for MR note PUTs. See "Required CI/CD Variables" below.
- To force a refresh after a prompt-engineering change, manually delete the existing change-summary comment on the affected MR(s); the next pipeline will write a fresh one.
- Jobs run un-serialized (no `resource_group`); concurrency is bounded downstream by the substrate WorkerPool (4) and GitLab API rate limits (the official MCP server is remote).
- Hard A2A failures (transport errors / `failed` state) abort after `MAX_CONSECUTIVE_FAILURES` instead of burning the full turn budget.

**Requirements**:

- The runner must be able to reach `kagent-controller.kagent.svc.cluster.local:8083` (in-cluster runner; already true for the runner manager in `gitlab-runner-system`).
- `mr-summary-agent` must be deployed and have the gitlab-mcp tools `gitlab-get_merge_request` (notes via `include: ["notes"]`), `gitlab-save_note`, `gitlab-save_merge_request_review` whitelisted (LiteLLM prefixes every tool name with the server alias).
- The official-server token (`litellm-secrets` field `gitlab-mcp-pat`, held by LiteLLM's `mcp_servers.gitlab`) must be a fine-grained PAT with the MCP tool resource and Execute permission; used by the agent to post comments.
- `AGENT_TOKEN` must be set as a project CI variable with `api` scope.

**Tunables (job-level CI variables)**:

- `MAX_TURNS`: A2A turn cap (default `30`; the low-effort agent takes more, faster turns)
- `MAX_CONSECUTIVE_FAILURES`: abort after this many consecutive transport/`failed` turns (default `3`)
- `HTTP_TIMEOUT_S`: per-request HTTP timeout to kagent (default `600`)
- `AGENT_BUDGET_S`: overall wall-clock budget for the whole agent invocation (default `900`); streaming keep-alive events can hold a single request open, so this is what bounds a wedged agent
- `DEBUG_TRACEBACKS`: set to `1` to print full Python tracebacks on failure (default off; failures log one clean tagged line instead)
- `DIFF_MAX_BYTES`: cap on the filtered (version-pin) diff fed to the agent (default `120000`)
- `CHANGED_FILES_MAX_LINES`: file-list cap (default `500`)
- `FORCE_RECOMPUTE`: set to `1` in a manual pipeline run to bypass the hash skip and re-invoke the agent

**Exit codes**: `0` means skipped or verified success. `1` means an invocation-side failure (`agent-unreachable`, `budget-exhausted`, `transport-failures`, `no-completion`, `note-missing`). `2` means a verification-side failure (`trailer-write-failed`, `bad-input`). Every failure path logs exactly one tagged line, `=== mr-change-summary failed: <reason> — <detail> ===`, as its last log line. The job is `allow_failure: true`, so neither `1` nor `2` blocks merges.

### OpenSSF Scorecard

Runs on MRs that modify manifests or `renovate.json`. Extracts GitHub/GitLab repository references from changed files and runs Scorecard security analysis.

**Requirements**:

- `SCORECARD_GITHUB_AUTH_TOKEN` - GitHub auth for the Scorecard CLI (mapped to `GITHUB_AUTH_TOKEN` in the job)
- `SCORECARD_GITLAB_AUTH_TOKEN` - GitLab auth for the Scorecard CLI (mapped to `GITLAB_AUTH_TOKEN` in the job)
- `SCORECARD_TOKEN` - Personal access token for posting MR comments

### OpenTofu/Terragrunt

Manages Proxmox VM infrastructure. Runs validation and plan on MRs, drift check on schedule, manual apply on main branch.

**Jobs**:

- `tofu-validate` - Validates Terragrunt configuration
- `tofu-plan` - Runs plan and posts output to MR
- `tofu-drift` - Scheduled drift detection; notifies only, does not apply (`allow_failure: true`, does not block Pages/scorecard)
- `tofu-apply` - Manual apply on main branch (uses `resource_group` to prevent concurrent applies)

**Requirements**:

- `TOFU_TOKEN` - Personal access token for posting MR comments
- `TF_HTTP_ADDRESS`, `TF_HTTP_USERNAME`, `TF_HTTP_PASSWORD` - GitLab HTTP remote state backend (see `terraform/README.md`)
- `OP_CONNECT_HOST` - 1Password Connect URL (CI default set in tofu YAML)
- `OP_CONNECT_TOKEN` - 1Password Connect API token for tofu (see the "OpenTofu secrets via 1Password provider" plan, delete-on-ship'd; git history is the archive)
- `TOFU_DRIFT_WEBHOOK_URL` (optional) - Discord webhook for drift notifications

### Chart Tagging

Creates Git tags when `helm/generic-app/Chart.yaml` version changes. Tag format: `generic-app-X.Y.Z`. The tags are release markers; chart delivery to the cluster is the OCI publish below.

**Requirements**:

- `GITLAB_TOKEN` - Token with push access for creating tags

### Chart OCI Publish

Publishes `helm/generic-app` to the project container registry (`oci://registry.gitlab.com/apocrathia/homelab/generic-app`) on every default-branch pipeline; schedule pipelines skip it. Release flow: a `Chart.yaml` version bump merges to main, CI packages and pushes the chart as an OCI tag (tag = version, immutable; chart edits without a bump never reach the cluster), then Renovate opens one grouped MR bumping the version pins on every `generic-app` HelmRelease. The job is idempotent (exits 0 when the tag already exists) and orders after `tofu-apply` (optional), which enables the registry on first landing.

Registry login uses the pipeline's built-in `CI_REGISTRY_USER`/`CI_REGISTRY_PASSWORD`; no extra CI variables.

### rtorrent Image Publish

Builds and publishes the vanilla (rakshasa) rtorrent image (Alpine's community-repo package; see `images/rtorrent/Dockerfile`) to the project container registry (`registry.gitlab.com/apocrathia/homelab/rtorrent`) on every default-branch pipeline; schedule pipelines skip it. `rtorrent-image-version` (test) installs the rtorrent package on the Dockerfile's pinned alpine base to resolve the version and checks whether its registry tag already exists (the registry challenges with Bearer auth, so the job exchanges the pipeline credentials for a pull-scoped token before probing the manifest), exporting `RTORRENT_PKG`/`RTORRENT_TAG_EXISTS` to `publish-rtorrent-image` (deploy) as a dotenv artifact. The publish job builds with kaniko and pushes the version tag plus `latest`, exiting 0 when the tag already exists; image content is immutable per rtorrent version, so a base-image digest bump alone does not republish. Orders after `tofu-apply` (optional), which enables the registry on first landing.

Registry login uses the pipeline's built-in `CI_REGISTRY_USER`/`CI_REGISTRY_PASSWORD`; no extra CI variables.

### Fleet GitOps

Applies Fleet org/team YAML via `fleetctl gitops`. Job definition lives next to the config tree at `fleet/.gitlab-ci.yml` (included from the root pipeline).

**Jobs**:

- `fleet-gitops`: dry-run on MRs that touch `fleet/**`; apply on default-branch pushes to that tree and on the Fleet hourly schedule

**Requirements**:

- `FLEET_URL`: Fleet server URL
- `FLEET_API_TOKEN`: API-only user token (GitOps role)
- `FLEET_GLOBAL_ENROLL_SECRET`: global enroll secret referenced in `default.yml`
- `FLEET_HOME_ENROLL_SECRET`: Home fleet enroll secret referenced in `fleets/home.yml`
- `FLEET_GITOPS_SCHEDULE=true`: set only on the Fleet pipeline schedule; other scheduled jobs (`pages`, `tofu-drift`, `scorecard-badge`) skip when this is set

See `flux/manifests/04-apps/management/fleet/README.md` for layout and schedule setup.

### Ansible host GitOps

Applies Ansible playbooks for non-Kubernetes Linux hosts. Job definition lives at `ansible/.gitlab-ci.yml` (included from the root pipeline).

**Jobs**:

- `ansible-validate`: syntax-check + ansible-lint on MRs / main when `ansible/**` changes
- `ansible-check`: `--check --diff` on MRs when `OP_CONNECT_TOKEN` is set
- `ansible-apply`: apply on default-branch pushes when `OP_CONNECT_TOKEN` is set

**Requirements**:

- `OP_CONNECT_TOKEN`: 1Password Connect token that can read vault `Secrets` item `ansible-secrets` (shared with tofu)
- `OP_CONNECT_HOST`: optional; CI defaults to the in-cluster Connect Service

Deploy SSH + become material lives in 1Password fields `ansible_gitops_ed25519`, `ansible_gitops_known_hosts`, and `sudo-password` (not GitLab CI variables). See `ansible/README.md`.

### Pre-commit Hooks

Runs the repo's pre-commit hooks in CI as one job per pre-commit repo (all of that repo's hooks). `generate` (`.gitlab/scripts/pre_commit_jobs.py`) parses `.pre-commit-config.yaml` and emits a child pipeline with a job per repo that has pre-commit-stage hooks; `hooks` triggers it with `strategy: depend`, so the MR blocks on every hook; each repo job fails, retries, and can be re-run on its own. Adding a hook to the config automatically adds a CI job. Hooks scoped to other stages (`no-force-push`, pre-push) stay local-only, matching `pre-commit run --all-files`. Each job caches its repo's hook environment (cache key `pre-commit-bookworm-<repo-slug>` on the config file), so a cold pipeline pays the slowest single env build, not the sum. The child config carries a `workflow:rules` workaround for [gitlab-org/gitlab#594093](https://gitlab.com/gitlab-org/gitlab/-/issues/594093), where MR-parent child pipelines drop all rule-less jobs.

### Security Scanning

Five security scanning jobs run on MRs to catch issues before merge:

| Job           | Tool        | Scope                          | Blocks Merge |
| ------------- | ----------- | ------------------------------ | ------------ |
| `gitleaks`    | Gitleaks    | MR commits (diff only)         | Yes          |
| `kube-linter` | kube-linter | `flux/`, `helm/` manifests     | Yes          |
| `trivy`       | Trivy       | Changed Terraform, Flux, Helm  | Yes          |
| `shellcheck`  | ShellCheck  | `scripts/*.sh` (errors only)   | Yes          |
| `semgrep`     | Semgrep     | `*.py`, `*.go`, `*.js`, `*.ts` | Yes          |

**Configuration files**:

- `.gitleaks.toml` - Gitleaks allowlist for false positives
- `.kube-linter.yaml` - kube-linter check configuration

**Notes**:

- Gitleaks scans only commits in the MR, not full repo history
- Trivy scans only files changed in the MR, fails on CRITICAL/HIGH issues
- ShellCheck only fails on errors (ignores warnings/info/style)
- Semgrep uses auto-detected rulesets based on detected languages

## GitLab Agent

The `agents/homelab/config.yaml` configures the GitLab Kubernetes Agent for:

- CI/CD access from this project
- Flux integration
- User access to the cluster

## Required CI/CD Variables

| Variable                      | Purpose                                                                                                                  | Scope                                 |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------ | ------------------------------------- |
| `KUSTOMIZE_TOKEN`             | MR comment access                                                                                                        | kustomize-diff                        |
| `SCORECARD_TOKEN`             | MR comment access                                                                                                        | scorecard                             |
| `TOFU_TOKEN`                  | MR comment access                                                                                                        | tofu-plan, tofu-drift                 |
| `TF_HTTP_ADDRESS`             | GitLab remote state base URL                                                                                             | tofu-drift, tofu-plan, tofu-apply     |
| `TF_HTTP_USERNAME`            | GitLab username for state backend                                                                                        | tofu-drift, tofu-plan, tofu-apply     |
| `TF_HTTP_PASSWORD`            | GitLab token (`api` scope) for state backend                                                                             | tofu-drift, tofu-plan, tofu-apply     |
| `OP_CONNECT_HOST`             | 1Password Connect URL (optional override; CI YAML has lab default)                                                       | tofu-\*, ansible-check, ansible-apply |
| `OP_CONNECT_TOKEN`            | 1Password Connect API token (Secrets vault for tofu + ansible-secrets)                                                   | tofu-\*, ansible-check, ansible-apply |
| `TOFU_DRIFT_WEBHOOK_URL`      | Discord webhook for drift notifications (optional)                                                                       | tofu-drift                            |
| `SCORECARD_GITHUB_AUTH_TOKEN` | Scorecard CLI GitHub auth (mapped to `GITHUB_AUTH_TOKEN`)                                                                | scorecard, scorecard-badge            |
| `SCORECARD_GITLAB_AUTH_TOKEN` | Scorecard CLI GitLab auth (mapped to `GITLAB_AUTH_TOKEN`)                                                                | scorecard, scorecard-badge            |
| `GITLAB_TOKEN`                | Git tag push access                                                                                                      | chart-tag                             |
| `AGENT_TOKEN`                 | Project PAT (`api` scope) for change-summary skip-cache trailer writes; `CI_JOB_TOKEN` cannot PUT MR notes on GitLab.com | mr-change-summary                     |
| `FLEET_URL`                   | Fleet server URL                                                                                                         | fleet-gitops                          |
| `FLEET_API_TOKEN`             | Fleet API-only user token (GitOps role)                                                                                  | fleet-gitops                          |
| `FLEET_GLOBAL_ENROLL_SECRET`  | Global osquery enroll secret                                                                                             | fleet-gitops                          |
| `FLEET_HOME_ENROLL_SECRET`    | Home team osquery enroll secret                                                                                          | fleet-gitops                          |
| `FLEET_GITOPS_SCHEDULE`       | Set to `true` on the Fleet hourly schedule only                                                                          | fleet-gitops (schedule)               |

Configure in **Settings > CI/CD > Variables**.

## Troubleshooting

### Pipeline Not Starting

- Verify `.gitlab-ci.yml` syntax: **CI/CD > Editor > Validate**
- Check that file change patterns match the modified files
- Empty stages are skipped automatically

### MR Comments Not Posting

- Verify token has `api` scope
- Check **Settings > CI/CD > Token Access** for job token permissions
- Look for curl errors in job logs

### Tofu Apply Stuck

- Only one apply runs at a time (resource group)
- Check for existing running/pending jobs
- Manual jobs require clicking "Play" in the UI
