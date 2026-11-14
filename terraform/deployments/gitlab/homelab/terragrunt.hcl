# -----------------------------------------------------------------------------
# GitLab project: Apocrathia/homelab
# -----------------------------------------------------------------------------
# 1Password Connect ephemeral → gitlab provider (no `op` CLI).
#
# Required env:
#   OP_CONNECT_HOST  - http://onepassword-connect.onepassword-system.svc:8080
#   OP_CONNECT_TOKEN - Connect API token with read on the vault
#   TF_HTTP_*        - state backend (local PAT; CI can use job token)
#
# Do NOT export GITLAB_TOKEN. Do NOT commit vault UUIDs.
# Set onepassword_gitlab_pat_item_title to the item title in vault Secrets.
# GitHub push mirror (env):
#   GITHUB_MIRROR_TOKEN - GitHub PAT (repo scope); masked CI variable

include "root" {
  path = find_in_parent_folders("root.hcl")
}

include "provider" {
  path = "${dirname(find_in_parent_folders("root.hcl"))}/providers/gitlab.hcl"
}

terraform {
  source = "../../../modules/gitlab-project"
}

inputs = {
  onepassword_vault_name            = "Secrets"
  onepassword_gitlab_pat_item_title = "gitlab-terraform-secrets"

  project_path           = "Apocrathia/homelab"
  manage_terraform_label = false

  # Branch protection: adopt the existing rule on main (import block in the
  # module), then enforce no direct pushes; everything through MRs.
  manage_branch_protection = true
  protected_branch         = "main"

  # Chart OCI registry (generic-app): on, members-only. Publishes via CI
  # (job token); Flux and Renovate pull via the gitlab-registry-deploy-token
  # 1Password item. Chart artifacts are immutable per version tag.
  container_registry_access_level = "private"

  # Adopt the project itself and mark it with the managed-by-terraform topic.
  # description / resolve_outdated_diff_discussions are pinned because provider
  # v19 resets optional-only attributes to null when unset.
  manage_project                    = true
  project_description               = "GitOps-managed Kubernetes homelab cluster on Talos Linux with Flux CD, 1Password secrets management, and production-like infrastructure for home services."
  resolve_outdated_diff_discussions = true
  terraform_label_name              = "managed-by-terraform"
  terraform_label_color             = "#428BCA"
  terraform_label_description       = "Owned by OpenTofu under terraform/deployments/gitlab"

  # GitHub push mirror (existing mirror adopted via import; url token from env).
  manage_push_mirror                    = true
  github_mirror_username                = "Apocrathia"
  github_mirror_token                   = get_env("GITHUB_MIRROR_TOKEN", "")
  github_mirror_repo                    = "Apocrathia/homelab"
  github_mirror_only_protected_branches = false
  github_mirror_keep_divergent_refs     = false
}
