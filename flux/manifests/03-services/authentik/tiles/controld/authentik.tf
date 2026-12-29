# ControlD's Authentik tile. HCL half of the canonical file pair.
#
# Pair contract: crossplane.yaml carries the Crossplane objects and this
# file is the single source of truth for the HCL; kustomization.yaml
# stitches them at build time, so never render this directory outside
# kustomize.
#
# Tile mode: the Authentik footprint is the dashboard launchpad tile +
# the admins binding ONLY: no provider, no outpost, no flows or scope
# lookups.
#
# CREATED, not adopted: this workspace CREATES the application + binding
# on first reconcile; there are no adoption variables or import
# blocks.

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

# Admins-group binding source. include_users=false keeps the group's
# member list out of the state Secret.
data "authentik_group" "admins" {
  name          = "admins"
  include_users = false
}

resource "authentik_application" "app" {
  name            = "Control D"
  slug            = "controld"
  group           = "Infrastructure"
  meta_launch_url = "https://controld.com/dashboard"
  open_in_new_tab = true

  meta_icon        = "https://cdn.gateway.services.apocrathia.com/homelab/flux/manifests/03-services/authentik/tiles/controld/icon.svg"
  meta_description = "Control D DNS dashboard"
  meta_publisher   = "Control D"
}

# IMMEDIATELY after the application: an application without policies is
# open to ALL authenticated users until this binding lands. Order-10
# parity with every other tile. No count: the binding always exists, so
# its state address carries no [0] index.
resource "authentik_policy_binding" "admins" {
  target = authentik_application.app.uuid
  group  = data.authentik_group.admins.id
  order  = 10
}
