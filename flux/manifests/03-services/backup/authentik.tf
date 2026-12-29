# Kopia's Authentik stack. HCL half of the canonical file pair.
#
# Pair contract: crossplane.yaml carries the Crossplane objects and this
# file is the single source of truth for the HCL; kustomization.yaml
# stitches them at build time, so never render this directory outside
# kustomize.
#
# ADOPTION: the live objects are adopt-only (never create, never
# delete); the gated import blocks at the bottom of this file take them
# over with uuids intact. Witness ids ride the merge-gate varmap only,
# never git; steady state (varmap absent) leaves the gated imports
# inert and the plan reads No changes.
#
# Proxy mode: provider + application + admins binding + outpost. NOT
# shared: live carries only the admins binding (no users binding, no
# tailnet parentRef on the outpost). The outpost provisions its own HTTPRoute
# (no hand-written route under backup/).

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

# Blueprint !Find lookups become data sources. authentik ships these
# three flows with every install, so they pre-exist any apply.
data "authentik_flow" "provider-authorization" {
  slug = "default-provider-authorization-implicit-consent"
}

data "authentik_flow" "invalidation" {
  slug = "default-invalidation-flow"
}

data "authentik_flow" "authentication" {
  slug = "default-authentication-flow"
}

# Admins-group binding source
# include_users=false keeps the group's member list out of the state
# Secret.
data "authentik_group" "admins" {
  name          = "admins"
  include_users = false
}

# The service connection the outpost runs through: the one authentik
# creates on install, looked up by name.
data "authentik_service_connection_kubernetes" "local" {
  name = "Local Kubernetes Cluster"
}

# Proxy provider.
resource "authentik_provider_proxy" "app" {
  name                = "kopia-proxy-provider"
  mode                = "proxy"
  authorization_flow  = data.authentik_flow.provider-authorization.id
  invalidation_flow   = data.authentik_flow.invalidation.id
  authentication_flow = data.authentik_flow.authentication.id

  internal_host = "http://nas-rustfs-kopia-ui.kopiur-system.svc.cluster.local:51515"
  external_host = "https://kopia.gateway.services.apocrathia.com"

  # FALSE is the live value: the TF resource default is
  # TRUE, so an omitted attribute would PATCH the live row to true on the
  # first apply after the gate.
  intercept_header_auth = false

  # skip_path_regex omitted: live row is empty; an explicit value would
  # PATCH it on the first apply.

  # hours=1 is the authentik model default the live row sits at: the TF
  # resource default minutes=10 would PATCH the live row on the first
  # apply, so it is always sent explicitly.
  access_token_validity = "hours=1"
}

# Application: protocol_provider replaces the
# blueprint's provider FK.
resource "authentik_application" "app" {
  name            = "Kopia"
  slug            = "kopia"
  group           = "Infrastructure"
  meta_launch_url = "https://kopia.gateway.services.apocrathia.com"
  open_in_new_tab = true

  meta_icon        = "https://cdn.gateway.services.apocrathia.com/homelab/flux/manifests/03-services/backup/icon.svg"
  meta_description = "Kopia backup repository (kopiur pilot)"
  meta_publisher   = "Kopia Project"

  protocol_provider = authentik_provider_proxy.app.id
}

# IMMEDIATELY after the application: a proxy app without policies is open
# to ALL authenticated users until this binding lands. Admins-only by
# design: backups are operator-only. No count: the binding always
# exists, so its state address carries no [0] index.
resource "authentik_policy_binding" "admins" {
  target = authentik_application.app.uuid
  group  = data.authentik_group.admins.id
  order  = 10
}

# The outpost itself: every key the
# blueprint set; the parentRef list is the not-shared shape (main-gateway
# only, no tailnet parentRef) and jsonencode key order is tofu-canonical
# (sorted). The outpost provisions its own
# HTTPRoute from kubernetes_httproute_parent_refs: no hand-written route
# under backup/.
resource "authentik_outpost" "app" {
  name = "kopia-outpost"
  type = "proxy"

  service_connection = data.authentik_service_connection_kubernetes.local.id
  protocol_providers = [authentik_provider_proxy.app.id]

  config = jsonencode({
    authentik_host          = "https://auth.gateway.services.apocrathia.com"
    authentik_host_insecure = true
    authentik_host_browser  = ""
    log_level               = "info"
    object_naming_template  = "ak-outpost-%(name)s"
    kubernetes_replicas     = 1
    kubernetes_namespace    = "authentik"
    kubernetes_httproute_parent_refs = [
      {
        name        = "main-gateway"
        namespace   = "envoy-system"
        sectionName = "https"
      }
    ]
    kubernetes_json_patches = {
      deployment = [
        {
          op    = "add"
          path  = "/spec/template/spec/automountServiceAccountToken"
          value = false
        }
      ]
    }
  })
}

# --- adoption machinery (gate-time varmap only; ids never in git) ------

variable "adoption" {
  type        = bool
  description = "Adopt the live blueprint-created authentik objects in place via the import blocks below instead of creating fresh ones. Gate-time varmap only: requires every generated import id for this app's shape; steady state runs with adoption unset (default false) and the gated imports at zero instances."
  default     = false

  validation {
    condition = !var.adoption || (
      var.import_provider_pk != 0 &&
      var.import_binding_admins_pk != "" &&
      var.import_outpost_uuid != ""
    )
    error_message = "adoption=true requires every generated import id for this app's shape (import_provider_pk, import_binding_admins_pk, import_outpost_uuid). An empty id means tofu silently skips the import and plans a duplicate create."
  }
  validation {
    condition = var.adoption || (
      var.import_provider_pk == 0 &&
      var.import_binding_admins_pk == "" &&
      var.import_outpost_uuid == ""
    )
    error_message = "import ids set but adoption=false - either set adoption:true (adopt) or clear the ids (steady state)."
  }
}

variable "import_provider_pk" {
  type        = number
  description = "Live pk of the proxy provider to adopt. Gate-time varmap only; never in git. 0 = unset (steady state)."
  default     = 0
}

variable "import_binding_admins_pk" {
  type        = string
  description = "Live uuid of the admins policy binding to adopt. Gate-time varmap only; never in git. Empty = unset (steady state)."
  default     = ""
}

variable "import_outpost_uuid" {
  type        = string
  description = "Live uuid of the outpost to adopt. Gate-time varmap only; never in git. Empty = unset (steady state)."
  default     = ""
}

# Application import: UNGATED by design: applications import BY SLUG
# and the slug is a static literal here, so no gate variable exists. At
# steady state the target is already in tofu state and the block is a
# no-op; if the state Secret is ever lost, this block re-adopts the
# application row automatically on the next plan.
import {
  to = authentik_application.app
  id = "kopia"
}

# Generated-id imports ride GATED blocks, default off. Gating recipe
# (proven on tofu 1.10.8, module-as-root): count is REJECTED on an
# import block ("Unsupported argument"); an ungated import with an EMPTY
# id is silently skipped by tofu and a fresh create is planned: the
# validation above turns that into a loud failure instead. for_each is a
# pure on/off gate (toset(["g"]) on, toset([]) off) with a STATIC to:
# adoption=false at steady state yields zero import instances, and after
# the gate the blocks are inert because state already holds the targets.
import {
  for_each = var.adoption ? toset(["g"]) : toset([])
  to       = authentik_provider_proxy.app
  id       = tostring(var.import_provider_pk)
}

import {
  for_each = var.adoption ? toset(["g"]) : toset([])
  to       = authentik_policy_binding.admins
  id       = var.import_binding_admins_pk
}

import {
  for_each = var.adoption ? toset(["g"]) : toset([])
  to       = authentik_outpost.app
  id       = var.import_outpost_uuid
}
