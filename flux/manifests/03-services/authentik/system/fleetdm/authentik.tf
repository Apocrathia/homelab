# Fleet DM's SAML + SCIM stack. HCL half of the canonical file pair.
#
# Pair contract: crossplane.yaml carries the Crossplane objects and this
# file is the single source of truth for the HCL; kustomization.yaml
# stitches them at build time, so never render this directory outside
# kustomize.
#
# UNIT: the staff SAML provider (console SSO; JIT role sync via the
# Console Role mapping, Fleet Premium; ACS/audience/issuer must match
# Fleet's sso_settings), the MDM end-user provider (macOS Setup Assistant
# via ADE, Windows MDM, Linux Orbit enrollment; audience must equal
# fleet/default.yml org_settings.mdm.end_user_authentication.entity_id
# or device-setup auth breaks), the SCIM provider (backchannel on the
# fleetdm app), the custom SCIM user mapping (Fleet's SCIM schema 400s
# on authentik's default mapping), both applications (slugs are the SAML
# metadata URLs; never rename), and the admins bindings. ADOPT-ONLY,
# NEVER CREATE, NEVER DELETE: a delete/recreate window kills staff SSO,
# device enrollment, and the SCIM mapping mid-flight. The Fleet-side
# config (fleet/default.yml sso_settings + entity_id) is not authentik
# state and does not move.
#
# BYTE-PARITY: every attr is either declared live-verbatim or provably
# equal to the TF default (omitted, commented inline). The plan staying
# at No changes is the correctness contract: any diff triggers the
# provider's UPDATE, which re-sends the full SAML/SCIMProviderRequest.
#
# LIVE-HELD COLUMNS: the SAML providers' default_name_id_policy and the
# SCIM provider's discovery_enabled + verify_certificates are API-exposed
# but absent from the provider schema, so tofu never sends them and they
# persist untouched on every apply; model them when the provider schema
# grows the fields.
#
# SCIM TOKEN: UI-held, omitted by design. authentik's SCIM serializer
# keeps token write_only, so it never enters the tofu state Secret and an
# omitted token is never sent on UPDATE: the token pasted in the UI
# (fleet/README.md SCIM steps 1-2) survives every apply.
#
# If Fleet SCIM sync throws ResultTimeout, debug the Fleet SCIM
# endpoint, not this file.
#
# GATE: the merge-gate varmap sets adoption:true + the witness ids once;
# ids are gate-time only and never in git. If the state Secret is ever
# lost, re-run the gate with fresh ids from the live DB. The two applications
# import ungated by slug.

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

# authentik ships these flows with every install, so they pre-exist any
# apply.
data "authentik_flow" "provider-authorization" {
  slug = "default-provider-authorization-implicit-consent"
}

data "authentik_flow" "invalidation" {
  slug = "default-invalidation-flow"
}

# Admins-group binding source (both apps carry an admins@10 binding).
# include_users=false keeps the group's member list out of the state
# Secret (membership stays UI-managed).
data "authentik_group" "admins" {
  name          = "admins"
  include_users = false
}

# Signing key lookup: the house self-signed certificate, by NAME (the
# uuid rides the data source, never git).
data "authentik_certificate_key_pair" "signing" {
  name = "authentik Self-signed Certificate"
}

# The three managed SAML mappings both providers' property_mappings lists
# carry (upstream-shipped email/username/name), looked up by managed
# identifier (a stable upstream string; name lookups would also match the
# friendly names upstream ships).
data "authentik_property_mapping_provider_saml" "email" {
  managed = "goauthentik.io/providers/saml/email"
}

data "authentik_property_mapping_provider_saml" "username" {
  managed = "goauthentik.io/providers/saml/username"
}

data "authentik_property_mapping_provider_saml" "name" {
  managed = "goauthentik.io/providers/saml/name"
}

# The managed SCIM group mapping the SCIM provider syncs groups through
# (the user side is the custom mapping below).
data "authentik_property_mapping_provider_scim" "group" {
  managed = "goauthentik.io/providers/scim/group"
}

# Custom SCIM user mapping. Fleet's SCIM schema rejects authentik's
# default mapping (displayName/photos/locale/name.formatted 400s);
# userName=email matches the SAML NameID so MDM enrollment maps to the
# SCIM user; familyName non-empty is a Fleet hard requirement.
resource "authentik_property_mapping_provider_scim" "fleetdm_user" {
  name = "Fleet DM SCIM User"

  expression = <<EOT
# Fleet requires non-empty givenName and familyName.
givenName = request.user.name or request.user.username
familyName = " "
if " " in (request.user.name or ""):
    givenName, _, familyName = request.user.name.partition(" ")

emails = []
if request.user.email:
    emails = [{
        "value": request.user.email,
        "type": "other",
        "primary": True,
    }]

return {
    "userName": request.user.email or request.user.username,
    "name": {
        "givenName": givenName,
        "familyName": familyName,
    },
    "active": request.user.is_active,
    "emails": emails,
}
EOT
}

# SCIM backchannel provider. Declared: url, the custom user mapping,
# the managed group mapping, and exclude_users_service_account (the TF
# schema has no default for it: omitting sends false on UPDATE and wipes
# the live true). Omitted == TF defaults: auth_mode token,
# compatibility_mode default, dry_run false, sync_page_size 100,
# sync_page_timeout minutes=30, service_provider_config_cache_timeout
# hours=1, auth_oauth_params {}, group_filters []. Token: omitted (header
# note). discovery_enabled + verify_certificates: live-held (header
# note).
resource "authentik_provider_scim" "fleetdm" {
  name = "fleetdm-scim-provider"
  url  = "https://fleet.gateway.services.apocrathia.com/api/v1/fleet/scim"

  exclude_users_service_account = true

  property_mappings = [
    authentik_property_mapping_provider_scim.fleetdm_user.id,
  ]

  property_mappings_group = [
    data.authentik_property_mapping_provider_scim.group.id,
  ]
}

# Fleet JIT role sync (Fleet Premium): on every SSO login Fleet updates
# the user's global role from FLEET_JIT_USER_ROLE_GLOBAL (accepted:
# admin, maintainer, observer, observer_plus, technician). admins →
# admin; everyone else gets no attribute (expression returns None,
# authentik omits it: existing roles stay, new JIT accounts default to
# observer). Staff provider only.
resource "authentik_property_mapping_provider_saml" "console_role" {
  name       = "Fleet DM Console Role"
  saml_name  = "FLEET_JIT_USER_ROLE_GLOBAL"
  expression = <<EOT
if ak_is_group_member(request.user, name="admins"):
    return "admin"
return None
EOT
}

# Staff SAML provider (Fleet's console login path).
# Declared: acs_url/audience (Fleet's SSO config), issuer_override
# "authentik" (the Fleet Authentik-guide EntityID), sp_binding post (TF
# default redirect), sign_response true (TF default false), signing_kp
# (blank would wipe it), name_id_mapping (the managed email mapping:
# NameID=email so SCIM userName matches), property_mappings
# (through-table order: email, username, name, Console Role).
# Omitted == TF defaults: sign_assertion true, assertion_valid_not_before
# minutes=-5, assertion_valid_not_on_or_after minutes=5,
# session_valid_not_on_or_after minutes=86400, digest_algorithm
# http://www.w3.org/2001/04/xmlenc#sha256, signature_algorithm
# http://www.w3.org/2001/04/xmldsig-more#rsa-sha256, logout_method
# frontchannel_iframe, sls_binding redirect; live false == default:
# sign_logout_request, sign_logout_response. Live NULL: authentication_flow
# (authentik falls back to the default authentication flow),
# default_relay_state, verification_kp, encryption_kp,
# authn_context_class_ref_mapping, sls_url. default_name_id_policy
# (urn:...unspecified) is live-held: header note.
resource "authentik_provider_saml" "fleetdm_staff" {
  name = "fleetdm-saml-provider"

  authorization_flow = data.authentik_flow.provider-authorization.id
  invalidation_flow  = data.authentik_flow.invalidation.id

  acs_url         = "https://fleet.gateway.services.apocrathia.com/api/v1/fleet/sso/callback"
  audience        = "https://fleet.gateway.services.apocrathia.com"
  issuer_override = "authentik"

  sp_binding    = "post"
  sign_response = true
  signing_kp    = data.authentik_certificate_key_pair.signing.id

  name_id_mapping = data.authentik_property_mapping_provider_saml.email.id

  property_mappings = [
    data.authentik_property_mapping_provider_saml.email.id,
    data.authentik_property_mapping_provider_saml.username.id,
    data.authentik_property_mapping_provider_saml.name.id,
    authentik_property_mapping_provider_saml.console_role.id,
  ]
}

# MDM end-user SAML provider (device-user auth): macOS Setup Assistant
# (ADE), Windows MDM, Linux Orbit enrollment. Fleet treats staff SSO and
# end-user auth as two SAML connections (one ACS URL per provider, hence
# the second provider); audience must equal
# org_settings.mdm.end_user_authentication.entity_id in fleet/default.yml
# or device-setup auth breaks. NameID=email so setup maps to SCIM users;
# the name mapping feeds the local account's full name
# (AccountConfiguration). Same omit-set as the staff provider (see its
# comment); no Console Role (device users are not console users).
resource "authentik_provider_saml" "fleetdm_mdm" {
  name = "fleetdm-mdm-saml-provider"

  authorization_flow = data.authentik_flow.provider-authorization.id
  invalidation_flow  = data.authentik_flow.invalidation.id

  acs_url         = "https://fleet.gateway.services.apocrathia.com/api/v1/fleet/mdm/sso/callback"
  audience        = "https://fleet.gateway.services.apocrathia.com"
  issuer_override = "authentik"

  sp_binding    = "post"
  sign_response = true
  signing_kp    = data.authentik_certificate_key_pair.signing.id

  name_id_mapping = data.authentik_property_mapping_provider_saml.email.id

  property_mappings = [
    data.authentik_property_mapping_provider_saml.email.id,
    data.authentik_property_mapping_provider_saml.username.id,
    data.authentik_property_mapping_provider_saml.name.id,
  ]
}

# The staff application. IdP-initiated SSO launch URL, admins-bound.
# open_in_new_tab true is DECLARED (TF default false). The slug IS the
# metadata URL path (/application/saml/fleetdm/); never rename it.
resource "authentik_application" "fleetdm" {
  name  = "Fleet DM"
  slug  = "fleetdm"
  group = "Home"

  meta_launch_url = "https://auth.gateway.services.apocrathia.com/application/saml/fleetdm/init/"
  open_in_new_tab = true

  meta_icon        = "https://cdn.gateway.services.apocrathia.com/homelab/flux/manifests/04-apps/management/fleet/icon.svg"
  meta_description = "Device management (osquery): inventory, queries, vulnerabilities"
  meta_publisher   = "Fleet"

  protocol_provider     = authentik_provider_saml.fleetdm_staff.id
  backchannel_providers = [authentik_provider_scim.fleetdm.id]
}

# The MDM end-user application: separate app so the device-setup
# connection has its own metadata URL (/application/saml/fleetdm-mdm/
# metadata/) and access surface; hidden from the library, SP-initiated
# only (no launch URL). meta_hide true is DECLARED (TF default false).
resource "authentik_application" "fleetdm_mdm" {
  name  = "Fleet DM Setup"
  slug  = "fleetdm-mdm"
  group = "Home"

  meta_icon        = "https://cdn.gateway.services.apocrathia.com/homelab/flux/manifests/04-apps/management/fleet/icon.svg"
  meta_description = "Fleet MDM end-user authentication (device setup / ADE)"
  meta_publisher   = "Fleet"

  meta_hide = true

  protocol_provider = authentik_provider_saml.fleetdm_mdm.id
}

# Admins-group bindings on both apps (exactly one binding on each app).
resource "authentik_policy_binding" "admins_staff" {
  target = authentik_application.fleetdm.uuid
  group  = data.authentik_group.admins.id
  order  = 10
}

resource "authentik_policy_binding" "admins_mdm" {
  target = authentik_application.fleetdm_mdm.uuid
  group  = data.authentik_group.admins.id
  order  = 10
}

# ---------------------------------------------------------------------------
# ADOPTION VARIABLES: the generated-id import gate. Defaults (adoption
# false, ids empty) leave the gated imports below inert; the only setter
# is the merge-gate varmap, injected once and cleared after the adoption
# apply. Witness ids never appear in git.
# ---------------------------------------------------------------------------
variable "adoption" {
  description = "Merge-gate switch: adopt the live blueprint-created Fleet DM SAML + SCIM stack into tofu state (default off)."
  type        = bool
  default     = false

  # Gate 1: adoption=true with any id empty is a miswire: abort loudly.
  # An empty id means tofu silently skips that import and plans a
  # duplicate create.
  validation {
    condition = !var.adoption || (
      var.import_scim_mapping_uuid != "" &&
      var.import_scim_provider_pk != 0 &&
      var.import_saml_mapping_uuid != "" &&
      var.import_saml_provider_staff_pk != 0 &&
      var.import_saml_provider_mdm_pk != 0 &&
      var.import_binding_staff_uuid != "" &&
      var.import_binding_mdm_uuid != ""
    )
    error_message = "ADOPTION GATE: adoption=true requires all seven generated ids (import_scim_mapping_uuid, import_scim_provider_pk, import_saml_mapping_uuid, import_saml_provider_staff_pk, import_saml_provider_mdm_pk, import_binding_staff_uuid, import_binding_mdm_uuid: witness ids from the gate varmap, gate-time only, never in git). An empty id means tofu silently skips the import and plans a duplicate create."
  }

  # Gate 2: witness ids set without adoption=true is a miswire: abort
  # loudly (a stray varmap must never half-arm the imports).
  validation {
    condition = var.adoption || (
      var.import_scim_mapping_uuid == "" &&
      var.import_scim_provider_pk == 0 &&
      var.import_saml_mapping_uuid == "" &&
      var.import_saml_provider_staff_pk == 0 &&
      var.import_saml_provider_mdm_pk == 0 &&
      var.import_binding_staff_uuid == "" &&
      var.import_binding_mdm_uuid == ""
    )
    error_message = "ADOPTION GATE: import ids set with adoption=false is a miswire: clear the ids or set adoption=true."
  }
}

variable "import_scim_mapping_uuid" {
  description = "Live pm_uuid of the Fleet DM SCIM User mapping (property mappings import by pm_uuid)."
  type        = string
  default     = ""
}

variable "import_scim_provider_pk" {
  description = "Live pk of the fleetdm-scim-provider (scim providers import by numeric pk)."
  type        = number
  default     = 0
}

variable "import_saml_mapping_uuid" {
  description = "Live pm_uuid of the Fleet DM Console Role mapping (property mappings import by pm_uuid)."
  type        = string
  default     = ""
}

variable "import_saml_provider_staff_pk" {
  description = "Live pk of the fleetdm-saml-provider (saml providers import by numeric pk)."
  type        = number
  default     = 0
}

variable "import_saml_provider_mdm_pk" {
  description = "Live pk of the fleetdm-mdm-saml-provider (saml providers import by numeric pk)."
  type        = number
  default     = 0
}

variable "import_binding_staff_uuid" {
  description = "Live uuid of the admins policy binding on the fleetdm application (policy bindings import by binding uuid)."
  type        = string
  default     = ""
}

variable "import_binding_mdm_uuid" {
  description = "Live uuid of the admins policy binding on the fleetdm-mdm application (policy bindings import by binding uuid)."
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
  to = authentik_application.fleetdm
  id = "fleetdm"
}

import {
  to = authentik_application.fleetdm_mdm
  id = "fleetdm-mdm"
}

import {
  for_each = var.adoption ? toset(["m"]) : toset([])
  to       = authentik_property_mapping_provider_scim.fleetdm_user
  id       = var.import_scim_mapping_uuid
}

import {
  for_each = var.adoption ? toset(["p"]) : toset([])
  to       = authentik_provider_scim.fleetdm
  id       = tostring(var.import_scim_provider_pk)
}

import {
  for_each = var.adoption ? toset(["m"]) : toset([])
  to       = authentik_property_mapping_provider_saml.console_role
  id       = var.import_saml_mapping_uuid
}

import {
  for_each = var.adoption ? toset(["p"]) : toset([])
  to       = authentik_provider_saml.fleetdm_staff
  id       = tostring(var.import_saml_provider_staff_pk)
}

import {
  for_each = var.adoption ? toset(["p"]) : toset([])
  to       = authentik_provider_saml.fleetdm_mdm
  id       = tostring(var.import_saml_provider_mdm_pk)
}

import {
  for_each = var.adoption ? toset(["b"]) : toset([])
  to       = authentik_policy_binding.admins_staff
  id       = var.import_binding_staff_uuid
}

import {
  for_each = var.adoption ? toset(["b"]) : toset([])
  to       = authentik_policy_binding.admins_mdm
  id       = var.import_binding_mdm_uuid
}
