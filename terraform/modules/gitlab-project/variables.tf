variable "project_path" {
  type        = string
  description = "GitLab project path_with_namespace (e.g. Apocrathia/homelab)"

  validation {
    condition     = length(var.project_path) > 0 && can(regex(".+/.+", var.project_path))
    error_message = "project_path must look like group/project."
  }
}

variable "manage_terraform_label" {
  type        = bool
  description = "When true, create/manage the managed-by-terraform project label."
  default     = false
}

variable "terraform_label_name" {
  type        = string
  description = "Name of the project label that marks Terraform ownership"
  default     = "managed-by-terraform"
}

variable "terraform_label_description" {
  type        = string
  description = "Description for the managed-by-terraform label"
  default     = "Resources in this project are managed by OpenTofu/Terragrunt in-repo"
}

variable "terraform_label_color" {
  type        = string
  description = "Label color (hex with leading # or a CSS color name)"
  default     = "#428BCA"
}

variable "manage_branch_protection" {
  type        = bool
  description = "When true, adopt and manage branch protection for protected_branch"
  default     = false
}

variable "protected_branch" {
  type        = string
  description = "Branch to protect"
  default     = "main"
}

variable "branch_protection_push_access_level" {
  type        = string
  description = "allowed_to_push access level (no one | developer | maintainer)"
  default     = "no one"

  validation {
    condition     = contains(["no one", "developer", "maintainer"], var.branch_protection_push_access_level)
    error_message = "branch_protection_push_access_level must be one of: no one, developer, maintainer."
  }
}

variable "branch_protection_merge_access_level" {
  type        = string
  description = "allowed_to_merge access level (no one | developer | maintainer)"
  default     = "maintainer"

  validation {
    condition     = contains(["no one", "developer", "maintainer"], var.branch_protection_merge_access_level)
    error_message = "branch_protection_merge_access_level must be one of: no one, developer, maintainer."
  }
}

variable "branch_protection_allow_force_push" {
  type        = bool
  description = "Allow force push to the protected branch"
  default     = false
}

variable "container_registry_access_level" {
  type        = string
  description = "Container registry visibility: enabled (on, public read), private (on, members only), disabled (off). Optional-only in provider v19; pin explicitly so applies don't null it."
  default     = "disabled"

  validation {
    condition     = contains(["enabled", "private", "disabled"], var.container_registry_access_level)
    error_message = "container_registry_access_level must be one of: enabled, private, disabled."
  }
}

variable "manage_project" {
  type        = bool
  description = "When true, adopt and manage the project itself (required for topics)"
  default     = false
}

variable "project_description" {
  type        = string
  description = "Project description. Must be set when manage_project is true: provider v19 resets optional-only attributes to null when unset"
  default     = null
}

variable "resolve_outdated_diff_discussions" {
  type        = bool
  description = "Automatically resolve outdated MR diff discussions. Optional-only in provider v19: set explicitly when manage_project is true if enabled on the project"
  default     = null
}

variable "project_topics" {
  type        = set(string)
  description = "Extra topics for the project (terraform_topic_name is always added when manage_project is true)"
  default     = []
}

variable "terraform_topic_name" {
  type        = string
  description = "Topic marking the project as Terraform-managed"
  default     = "managed-by-terraform"
}

# -- GitHub push mirror ------------------------------------------------------

variable "manage_push_mirror" {
  type        = bool
  description = "When true, adopt/manage the GitHub push mirror for this project"
  default     = false
}

variable "github_mirror_username" {
  type        = string
  description = "GitHub username or account for the push mirror URL. Required when manage_push_mirror is true."
  default     = null
}

variable "github_mirror_token" {
  type        = string
  description = "GitHub PAT with repo scope for the push mirror. Required when manage_push_mirror is true."
  default     = null
  sensitive   = true
}

variable "github_mirror_repo" {
  type        = string
  description = "GitHub owner/repo to push-mirror to (e.g. Apocrathia/homelab). Required when manage_push_mirror is true."
  default     = null
}

variable "github_mirror_only_protected_branches" {
  type        = bool
  description = "When true, only push protected branches to GitHub"
  default     = false
}

variable "github_mirror_keep_divergent_refs" {
  type        = bool
  description = "When true, keep branches on GitHub that don't exist in GitLab (non-destructive). When false, delete them (exact mirror). GitLab provider default is true; set explicitly to match intent."
  default     = false
}
