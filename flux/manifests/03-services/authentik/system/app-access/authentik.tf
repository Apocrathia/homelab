# Application access groups. HCL half of the canonical file pair.
#
# Pair contract: crossplane.yaml carries the Crossplane objects and this
# file is the single source of truth for the HCL; kustomization.yaml
# stitches them at build time, so never render this directory outside
# kustomize.
#
# UNIT: the two IdP-level groups every application binds against: admins
# (bound to every app) and users (bound only to explicitly shared apps).
# Application blueprints and tofu modules NEVER create or delete these
# groups; they reference them as data.authentik_group(name) by NAME, so
# names are the API contract. Membership is UI-managed (group-level
# grants only; user one-offs are UI-only).
#
# ADOPT-ONLY, NEVER CREATE, NEVER DELETE: both groups are LIVE and
# referenced fleet-wide by uuid in every tofu pair's data sources, so
# this workspace ADOPTS them via gated imports. A tofu-managed destroy
# here would sever every app binding in the fleet.
#
# MEMBERSHIP LANDMINE: the provider's group READ never pulls members
# (include_users=false on the API read: members never enter tofu state)
# and the config declares none, so steady state plans No changes and
# members are never touched. But ANY diff on these resources triggers the
# provider's UPDATE call, which re-sends the whole GroupRequest: with
# users omitted that PUT carries users=[] and CLEARS MEMBERSHIP. Never
# edit another field on these resources without first deciding member
# handling.
#
# GATE: the merge-gate varmap sets adoption:true + the witness ids once;
# ids are gate-time only and never in git. If the state Secret is ever
# lost, re-run the gate with fresh ids from the live DB. This pair gates
# first or same-pass with the other system-tier units (they data-source
# these groups by name).

terraform {
  required_providers {
    authentik = {
      source  = "goauthentik/authentik"
      version = "2026.11.0"
    }
  }

  # Partial backend: per-app args come from the ProviderConfig
  # spec.backendFile at tofu init. The empty block must stay: without it
  # tofu falls back to a local backend, reads an empty state, and plans a
  # full duplicate create set.
  backend "kubernetes" {}
}

provider "authentik" {
  # House convention for in-cluster Authentik consumers: the public
  # gateway hostname. The provider appends /api/v3 itself.
  url = "https://auth.gateway.services.apocrathia.com"

  # Token file written by the ProviderConfig credentials array.
  token = file("authentik-token")
}

# Friends group: bound only to explicitly shared applications. Name-only
# resource: is_superuser/attributes stay at the provider defaults (false /
# {}), which match the live rows; the member list deliberately stays OUT
# of config and state (header note).
resource "authentik_group" "users" {
  name = "users"
}

# Operators group: bound to every application. Same name-only contract.
resource "authentik_group" "admins" {
  name = "admins"
}

# ---------------------------------------------------------------------------
# ADOPTION VARIABLES: the generated-id import gate. Defaults (adoption
# false, ids empty) leave the gated imports below inert; the only setter
# is the merge-gate varmap, injected once and cleared after the adoption
# apply. Witness ids never appear in git.
# ---------------------------------------------------------------------------
variable "adoption" {
  description = "Merge-gate switch: adopt the live blueprint-created groups into tofu state (default off)."
  type        = bool
  default     = false

  # Gate 1: adoption=true with any id empty is a miswire: abort loudly.
  # An empty id means tofu silently skips that import and plans a
  # duplicate create.
  validation {
    condition     = !var.adoption || (var.import_group_users_uuid != "" && var.import_group_admins_uuid != "")
    error_message = "ADOPTION GATE: adoption=true requires import_group_users_uuid and import_group_admins_uuid (witness ids from the gate varmap: gate-time only, never in git). An empty id means tofu silently skips the import and plans a duplicate create."
  }

  # Gate 2: witness ids set without adoption=true is a miswire: abort
  # loudly (a stray varmap must never half-arm the imports).
  validation {
    condition     = var.adoption || (var.import_group_users_uuid == "" && var.import_group_admins_uuid == "")
    error_message = "ADOPTION GATE: import ids set with adoption=false is a miswire: clear the ids or set adoption=true."
  }
}

variable "import_group_users_uuid" {
  description = "Live authentik_core_group uuid for the users group (group resources import by uuid)."
  type        = string
  default     = ""
}

variable "import_group_admins_uuid" {
  description = "Live authentik_core_group uuid for the admins group (group resources import by uuid)."
  type        = string
  default     = ""
}

# ---------------------------------------------------------------------------
# ADOPTION IMPORTS: static-literal ids import ungated; generated ids
# ride the for_each gate above (tofu rejects count on import blocks, and
# an empty-id import is silently skipped and a duplicate create
# planned). Imports targeting in-state resources are no-ops.
# ---------------------------------------------------------------------------
import {
  for_each = var.adoption ? toset(["users"]) : toset([])
  to       = authentik_group.users
  id       = var.import_group_users_uuid
}

import {
  for_each = var.adoption ? toset(["admins"]) : toset([])
  to       = authentik_group.admins
  id       = var.import_group_admins_uuid
}
