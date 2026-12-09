# LiteLLM's Authentik stack: HCL half of the canonical file pair.
#
# Pair contract: crossplane.yaml carries the Crossplane objects
# (OnePasswordItem + ProviderConfig + Workspace); authentik.tf is the
# single source of truth for the HCL. kustomization.yaml stitches them at
# build time: configMapGenerator packages this file and the replacements
# rule copies its bytes into spec.forProvider.module (source: Inline,
# module: "" placeholder), so the rendered module stays byte-identical to
# this file. Never render this directory outside kustomize.
#
# ADOPTION (blueprint-created objects, live and NOT in tofu state): the
# provider + application + admins binding are LIVE, minted by the retired
# authentik-blueprint-* ConfigMap: never in tofu state. This workspace
# ADOPTS them, no cleanup companion (every object adopts; the blueprint
# CM prunes away and the live objects survive for tofu to take over):
#   - the application import is UNGATED: authentik_application imports
#     by slug (a static literal, verified against provider 2026.8.0
#     source: CoreApplicationsRetrieve + d.SetId(res.Slug));
#   - every GENERATED id rides GATED import blocks on adoption variables,
#     default off: var.adoption (bool) + var.import_provider_pk (number)
#     + var.import_binding_admins_pk (string).
# Two-way plan-time gate: adoption=true with any id empty FAILS loudly;
# ids set with adoption=false FAILS loudly; defaults validate clean.
# Steady state (varmap absent): imports inert (resources already in
# state: tofu skips import blocks for in-state resources), plan reads No
# changes forever. The merge gate injects the witness varmap once at merge;
# steady state: varmap absent, gated imports inert. Witness ids are
# GATE-TIME ONLY: NEVER in git; if the state
# Secret is ever lost, re-run the gate with fresh ids from the live DB.
#
# OIDC mode: oauth2 provider + application + admins + users bindings.
# SHARED tier: the order-20 users binding is the shared tag: friends
# reach the app over the tailnet door (the litellm HTTPRoute already
# carries both gateway parentRefs). Standard openid/email/profile scopes
# only: no custom mappings. NO outpost (oidc apps run none). The
# litellm-config ConfigMap (litellm.yml) is unrelated to Authentik and
# stays untouched by this migration (witness sheet, litellm anomaly
# note).

terraform {
  required_providers {
    authentik = {
      source  = "goauthentik/authentik"
      version = "2026.11.0"
    }
  }

  # PARTIAL backend (the module's versions.tf shape): the per-app args
  # (secret_suffix/namespace/in_cluster_config) come from the ProviderConfig
  # spec.backendFile: the provider writes them to crossplane.remote.tfbackend
  # and passes them via -backend-config at tofu init. The empty block MUST
  # stay: -backend-config without a backend block falls back to the LOCAL
  # backend (warning only), which reads an EMPTY state and plans a full
  # duplicate create set.
  backend "kubernetes" {}
}

provider "authentik" {
  # House convention for in-cluster Authentik consumers (kagent, the
  # tak LDAP outpost, the kube-apiserver OIDC issuer): the public
  # gateway hostname. The provider appends /api/v3 itself.
  url = "https://auth.gateway.services.apocrathia.com"

  # Token file written by the ProviderConfig credentials array.
  token = file("authentik-token")
}

# Blueprint !Find lookups become data sources. authentik ships these
# three flows with every install, so they pre-exist any apply. The
# authentication flow is unused in oidc mode (the module declares it
# ungated: module-shape parity); unreferenced data sources are fine,
# tofu still reads and stores them.
data "authentik_flow" "provider-authorization" {
  slug = "default-provider-authorization-implicit-consent"
}

data "authentik_flow" "invalidation" {
  slug = "default-invalidation-flow"
}

data "authentik_flow" "authentication" {
  slug = "default-authentication-flow"
}

# Admins-group binding source, order-10 parity with the retired blueprint.
# include_users=false keeps the group's member list out of the state
# Secret.
data "authentik_group" "admins" {
  name          = "admins"
  include_users = false
}

# Users-group binding source: the order-20 users binding is the shared
# tag; friends reach the app over the tailnet door.
# include_users=false keeps the member list out of the state Secret.
data "authentik_group" "users" {
  name          = "users"
  include_users = false
}

# JWT signing key lookup (oidc mode): the house self-signed certificate.
data "authentik_certificate_key_pair" "signing" {
  name = "authentik Self-signed Certificate"
}

# Standard scope mappings, looked up by scope_name (oidc mode): the
# module's for_each form unrolled over this app's fixed scope list. No
# custom mappings.
data "authentik_property_mapping_provider_scope" "openid" {
  scope_name = "openid"
}

data "authentik_property_mapping_provider_scope" "email" {
  scope_name = "email"
}

data "authentik_property_mapping_provider_scope" "profile" {
  scope_name = "profile"
}

# Managed SCIM property mappings (authentik-shipped): standard SCIM 2.0
# user and group schemas, looked up by managed key like the scope
# mappings above.
data "authentik_property_mapping_provider_scim" "user" {
  managed = "goauthentik.io/providers/scim/user"
}

data "authentik_property_mapping_provider_scim" "group" {
  managed = "goauthentik.io/providers/scim/group"
}

# ---------------------------------------------------------------------------
# ADOPTION VARIABLES: the generated-id import gate. Defaults (adoption
# false, ids empty) validate clean and leave the import blocks below
# inert. The ONLY setter is the merge-gate varmap (injected into the
# Workspace once, then cleared): ids never appear in git.
# ---------------------------------------------------------------------------
variable "adoption" {
  description = "Merge-gate switch: adopt the live blueprint-created provider + binding into tofu state (MR recipe §8; default off)."
  type        = bool
  default     = false

  # Gate 1: adoption=true with any id empty is a miswire: abort loudly.
  validation {
    condition     = !var.adoption || (var.import_provider_pk > 0 && var.import_binding_admins_pk != "")
    error_message = "ADOPTION GATE: adoption=true requires import_provider_pk and import_binding_admins_pk (witness ids from the gate varmap — gate-time only, never in git)."
  }

  # Gate 2: witness ids set without adoption=true is a miswire: abort
  # loudly (a stray varmap must never half-arm the imports).
  validation {
    condition     = var.adoption || (var.import_provider_pk == 0 && var.import_binding_admins_pk == "")
    error_message = "ADOPTION GATE: import ids set with adoption=false is a miswire — clear the ids or set adoption=true."
  }
}

variable "import_provider_pk" {
  description = "Live authentik_provider_oauth2 pk for the gated import (provider 2026.8.0 imports providers by pk)."
  type        = number
  default     = 0
}

variable "import_binding_admins_pk" {
  description = "Live authentik_policy_binding admins uuid for the gated import (bindings import by pk)."
  type        = string
  default     = ""
}

# The OIDC provider: the LIVE blueprint-created provider ADOPTED into
# tofu state via the gated import block at the bottom of this file.
resource "authentik_provider_oauth2" "app" {
  name = "litellm-oidc-provider"

  # No authentication_flow: the blueprint omits it too (Optional, no
  # TF default: null is never sent; authentik falls back to the default
  # authentication flow).
  authorization_flow = data.authentik_flow.provider-authorization.id
  invalidation_flow  = data.authentik_flow.invalidation.id

  # client_id is REQUIRED by the TF resource, and the live value is a
  # blueprint-minted credential: it is READ from the oidc-client-id
  # file the ProviderConfig materializes from the SAME 1Password-backed
  # Secret key the HelmRelease consumes (valuesFrom ->
  # litellm-secrets/oidc-client-id -> envVars.GENERIC_CLIENT_ID): the
  # value NEVER appears in git, and tofu and the app stay in lockstep on
  # it. client_secret is never set here (Sensitive, generated),
  # authentik mints it server-side and the operator copy lives in the
  # vault.
  client_id = trimspace(file("oidc-client-id"))

  client_type                = "confidential"
  sub_mode                   = "user_email"
  include_claims_in_id_token = true
  issuer_mode                = "per_provider"
  signing_key                = data.authentik_certificate_key_pair.signing.id

  # Standard scopes (openid/email/profile lookups): blueprint parity.
  property_mappings = [
    data.authentik_property_mapping_provider_scope.openid.id,
    data.authentik_property_mapping_provider_scope.email.id,
    data.authentik_property_mapping_provider_scope.profile.id,
  ]

  allowed_redirect_uris = [
    {
      url           = "https://ai.gateway.services.apocrathia.com/sso/callback"
      matching_mode = "strict"
    }
  ]

  access_code_validity   = "minutes=1"
  # minutes=5: blueprint parity, live matches. Always sent
  # explicitly: the TF schema default is minutes=10.
  access_token_validity  = "minutes=5"
  refresh_token_validity = "days=30"

  # grant_types REPRODUCES LIVE (witness sheet, live-attrs block): the
  # blueprint did NOT declare grant_types, so authentik kept its FULL
  # default set: the live row carries all seven, verbatim here. The value
  # is pinned so no first apply can ever PATCH the row.
  grant_types = [
    "authorization_code",
    "hybrid",
    "implicit",
    "client_credentials",
    "password",
    "urn:ietf:params:oauth:grant-type:device_code",
    "refresh_token",
  ]
}

# SCIM backchannel provider: authentik workers push users and groups
# into LiteLLM's /scim/v2 endpoints. Static-token auth (community
# edition; the OAuth token mode is authentik-enterprise). The token is
# the litellm-secrets/scim-token virtual key, materialized as the
# scim-token file by the ProviderConfig credentials array (same lane
# pattern as oidc-client-id). LiteLLM gates SCIM behind an enterprise
# license (LITELLM_LICENSE via the HelmRelease), so this provider's
# pushes 403 upstream until that key is valid.
resource "authentik_provider_scim" "app" {
  name = "litellm-scim-provider"

  # SCIM tenant URL: the LiteLLM proxy's SCIM v2 base.
  url = "https://ai.gateway.services.apocrathia.com/scim/v2"

  token = trimspace(file("scim-token"))

  property_mappings       = [data.authentik_property_mapping_provider_scim.user.id]
  property_mappings_group = [data.authentik_property_mapping_provider_scim.group.id]

  # Standard SCIM 2.0; no vendor compatibility mode.
  compatibility_mode = "default"

  # Keep service accounts (e.g. the crossplane terraform user) out of
  # LiteLLM. The authentik model default is False; pinned so a first
  # apply never PATCHes the row.
  exclude_users_service_account = true

  # Sync scope: the two groups bound to this application. Unscoped, the
  # provider syncs EVERY authentik group as a LiteLLM team.
  group_filters = [data.authentik_group.admins.id, data.authentik_group.users.id]
}

# Application: blueprint parity. protocol_provider replaces the
# blueprint's provider FK.
#
# meta_launch_url is /ui, not the bare external host: the Admin UI
# mount; live matches; keep. token_validity (blueprint days=30) is dead
# in authentik 2026.8 (no column, not expressible in provider 2026.8.0):
# omitted.
resource "authentik_application" "app" {
  name            = "LiteLLM"
  slug            = "litellm"
  group           = "Artificial Intelligence"
  meta_launch_url = "https://ai.gateway.services.apocrathia.com/ui"
  open_in_new_tab = true

  # Optional metadata: null = attribute omitted: the config must not
  # invent values (live rows verified field-by-field in the witness
  # sheet).
  meta_icon        = "https://cdn.gateway.services.apocrathia.com/homelab/flux/manifests/04-apps/artificial-intelligence/litellm/icon.png"
  meta_description = "LiteLLM Proxy Admin UI - Unified LLM API Gateway Management"
  meta_publisher   = "BerriAI"

  protocol_provider = authentik_provider_oauth2.app.id

  # SCIM backchannel (authentik_provider_scim.app above): the
  # application carries the OIDC front door and the SCIM push lane.
  backchannel_providers = [authentik_provider_scim.app.id]
}

# IMMEDIATELY after the application: an application without policies is
# open to ALL authenticated users until this binding lands. Order-10
# parity with the retired blueprint. No count: the binding always
# exists, so its state address carries no [0] index.
resource "authentik_policy_binding" "admins" {
  target = authentik_application.app.uuid
  group  = data.authentik_group.admins.id
  order  = 10
}

# Order-20: the users binding IS the shared tag: friends reach the app
# over the tailnet door. A NEW create, not an adoption: no blueprint-era
# live row exists, so there is no import block and the first plan reads
# one to add.
resource "authentik_policy_binding" "users" {
  target = authentik_application.app.uuid
  group  = data.authentik_group.users.id
  order  = 20
}

# ---------------------------------------------------------------------------
# ADOPTION IMPORTS. The application import is UNGATED: the slug is a
# static literal (authentik_application imports by slug). The provider
# and binding ids are GENERATED (pk/uuid), so they ride the adoption
# variables above: default off, inert while the resources are in state
# (tofu skips import blocks for in-state resources), armed once at the
# merge gate by the witness varmap and back off after. The witness ids
# NEVER appear in git: the varmap payload lives in the MR recipe only.
# ---------------------------------------------------------------------------
import {
  to = authentik_application.app
  id = "litellm"
}

import {
  to = authentik_provider_oauth2.app
  id = tostring(var.import_provider_pk)
}

import {
  to = authentik_policy_binding.admins
  id = var.import_binding_admins_pk
}
