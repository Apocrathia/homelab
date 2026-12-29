# Proxmox VE's Authentik tile. HCL half of the canonical file pair.
#
# Pair contract: crossplane.yaml carries the Crossplane objects and this
# file is the single source of truth for the HCL; kustomization.yaml
# stitches them at build time, so never render this directory outside
# kustomize.
#
# Tile mode: the Authentik footprint is the dashboard launchpad tile +
# the admins binding ONLY: no provider, no outpost, no flows or scope
# lookups. This tile is provider-LINKED (not provider-less): the live
# proxmox-oidc-provider stays blueprint-orphaned and unmanaged (see the
# protocol_provider note below).
#
# ADOPTION: the live application + binding(s) are adopt-only (never
# create, never delete): the application imports ungated by slug (a
# static literal) and every generated binding uuid rides the gated import
# below. Witness ids ride the merge-gate varmap only, never git; steady
# state reads No changes.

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

# Admins-group binding source
# include_users=false keeps the group's member list out of the state
# Secret.
data "authentik_group" "admins" {
  name          = "admins"
  include_users = false
}

# OIDC provider linkage: the LIVE proxmox-oidc-provider is unmanaged (an
# orphan authentik keeps serving). The application row points at it
# (provider_id), and tofu would CLEAR the linkage on every apply if the
# config omitted it; so the tile READS the provider by name instead of
# managing it: the oauth2-config data source's id IS the provider pk,
# read fresh at every plan (steady state: config pk == state pk -> No
# changes). If the provider is renamed or deleted in the UI, the plan
# fails loudly instead of silently detaching the app.
data "authentik_provider_oauth2_config" "oidc" {
  name = "proxmox-oidc-provider"
}

# ---------------------------------------------------------------------------
# ADOPTION VARIABLES: the generated-id import gate. Defaults (adoption
# false, ids empty) leave the gated imports below inert; the only setter
# is the merge-gate varmap, injected once and cleared after the adoption
# apply. Witness ids never appear in git.
# ---------------------------------------------------------------------------
variable "adoption" {
  description = "Merge-gate switch: adopt the live blueprint-created binding(s) into tofu state (default off)."
  type        = bool
  default     = false

  # Gate 1: adoption=true with any id empty is a miswire: abort loudly.
  validation {
    condition     = !var.adoption || (var.import_binding_admins_pk != "")
    error_message = "ADOPTION GATE: adoption=true requires var.import_binding_admins_pk (witness ids from the gate varmap: gate-time only, never in git)."
  }

  # Gate 2: witness ids set without adoption=true is a miswire: abort
  # loudly (a stray varmap must never half-arm the imports).
  validation {
    condition     = var.adoption || (var.import_binding_admins_pk == "")
    error_message = "ADOPTION GATE: import ids set with adoption=false is a miswire: clear the ids or set adoption=true."
  }
}

variable "import_binding_admins_pk" {
  description = "Live authentik_policy_binding admins uuid for the gated import (bindings import by pk)."
  type        = string
  default     = ""
}

# Application.
resource "authentik_application" "app" {
  name            = "Proxmox VE"
  slug            = "proxmox"
  group           = "Infrastructure"
  meta_launch_url = "https://node-01.management.apocrathia.com:8006"
  open_in_new_tab = true

  # Optional metadata: null = attribute omitted; the config must not
  # invent values. meta_icon points at the tile's own icon file.
  meta_icon        = "https://cdn.gateway.services.apocrathia.com/homelab/flux/manifests/03-services/authentik/tiles/proxmox/icon.svg"
  meta_description = "Proxmox virtualization management interface"
  meta_publisher   = "Proxmox"

  # protocol_provider: the live row carries the proxmox-oidc-provider FK:
  # always sourced from the data-source read (see the linkage comment
  # above), never a git-pinned id.
  protocol_provider = tonumber(data.authentik_provider_oauth2_config.oidc.id)
}

# IMMEDIATELY after the application: an application without policies is
# open to ALL authenticated users until this binding lands. No count:
# the binding always exists, so its state address carries no [0] index.
resource "authentik_policy_binding" "admins" {
  target = authentik_application.app.uuid
  group  = data.authentik_group.admins.id
  order  = 10
}

# ---------------------------------------------------------------------------
# ADOPTION IMPORTS: static-literal ids import ungated; generated ids
# ride the for_each gate above (tofu rejects count on import blocks, and
# an empty-id import is silently skipped and a duplicate create
# planned). Imports targeting in-state resources are no-ops.
# ---------------------------------------------------------------------------
import {
  to = authentik_application.app
  id = "proxmox"
}
import {
  for_each = var.adoption ? toset(["proxmox"]) : toset([])
  to       = authentik_policy_binding.admins
  id       = var.import_binding_admins_pk
}
