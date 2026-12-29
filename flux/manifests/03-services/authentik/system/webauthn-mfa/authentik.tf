# WebAuthn MFA for the default authentication flow. HCL half of the
# canonical file pair.
#
# Pair contract: crossplane.yaml carries the Crossplane objects and this
# file is the single source of truth for the HCL; kustomization.yaml
# stitches them at build time, so never render this directory outside
# kustomize.
#
# UNIT: partial updates of the three UPSTREAM-SHIPPED default stages that
# gate every login: the WebAuthn setup stage (roaming + platform +
# passkey-manager authenticators), the MFA validation stage (WebAuthn
# primary, static recovery codes fallback), and the login identification
# stage (passkey autofill from the username field). All three are LIVE
# upstream stages, never tofu-created: this workspace ADOPTS them via
# gated imports. Never fresh-create: a create would fork the default
# login flow's stage set and break every login.
#
# The login stage also declares the Okta source button
# (sources): the source object itself lives in federation/okta (its own
# workspace, its own creds custody); the binding references it via
# data.authentik_source because raw uuids never ride git and
# cross-workspace references do not exist. One master per object.
#
# TF MODELS FULL ATTRIBUTES: tofu updates are not partial. Every field
# the provider's Read writes into state is either declared here
# live-verbatim (friendly_name, configure_flow, case_insensitive_matching)
# or provably equal to the provider default (omitted, commented inline).
# Any field where live != TF default MUST stay declared: an omitted
# non-default value plans a wipe on the first diff, and a bad apply here
# locks every user out of the login flow.
#
# THE DENY-SWITCH IS UNSAFE: active users with no authenticator would be
# locked out the moment not_configured_action flips to "deny".
# not_configured_action stays "configure" (live-verbatim) until every
# active human is enrolled.
#
# GATE: the merge-gate varmap sets adoption:true + the witness ids once;
# ids are gate-time only and never in git. If the state Secret is ever
# lost, re-run the gate with fresh ids from the live DB. Stages
# import by stage_uuid (the authentik_flows_stage pk: the uuid column IS
# the primary key).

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

# The WebAuthn setup stage's configure flow (upstream-shipped): the flow
# the setup stage runs from user settings and first-login enrollment.
# authentik ships it with every install.
data "authentik_flow" "webauthn-setup-configure-flow" {
  slug = "default-authenticator-webauthn-setup"
}

# Static recovery-code setup stage (upstream-shipped): the validate stage's
# fallback configuration target. Looked up by name; never created here.
data "authentik_stage" "static_setup" {
  name = "default-authenticator-static-setup"
}

# The Okta federation source (owned by federation/okta): looked up by
# slug for the login button below, never created here.
data "authentik_source" "okta" {
  slug = "okta"
}

# Upstream WebAuthn setup stage, tuned for discoverable credentials
# (passkeys storable in 1Password, autofill-primary) and both roaming and
# platform authenticators. friendly_name + configure_flow are declared:
# live row values that differ from the TF schema defaults (omitted they
# would plan a wipe). max_attempts, authenticator_attachment and
# device_type_restrictions are omitted: live == omitted zero values.
resource "authentik_stage_authenticator_webauthn" "setup" {
  name = "default-authenticator-webauthn-setup"

  # Live-verbatim: the live row carries the upstream default display name,
  # the TF schema default is "": omitting plans a wipe.
  friendly_name = "WebAuthn device"

  # The live row points at the upstream setup flow; the TF field has no
  # default and must ride explicitly or the first diff would clear it
  # (enrollment from user settings would break).
  configure_flow = data.authentik_flow.webauthn-setup-configure-flow.id

  user_verification        = "preferred"
  resident_key_requirement = "preferred"

  hints = [
    "security-key",
    "client-device",
    "hybrid",
  ]
}

# Upstream MFA validation stage, bound to default-authentication-flow at
# order 30. Gate login on WebAuthn, static recovery codes as fallback;
# users without any authenticator are prompted to enroll on first login
# (configure: the deny-switch stays unsafe, header note). Omitted fields
# all match the TF schema defaults field-for-field: last_auth_threshold
# (live seconds=0 == default), the four otp throttling factors (live 1 ==
# default 1), webauthn_hints (live []).
resource "authentik_stage_authenticator_validate" "mfa_validation" {
  name = "default-authentication-mfa-validation"

  not_configured_action = "configure"

  device_classes = [
    "webauthn",
    "static",
  ]

  configuration_stages = [
    authentik_stage_authenticator_webauthn.setup.id,
    data.authentik_stage.static_setup.id,
  ]

  webauthn_user_verification = "preferred"
}

# Upstream login identification stage: passkey autofill offered directly
# from the username field. user_fields restates the live value: the API
# rejects partial updates that omit it ("at least one source must be
# selected"), so the field is load-bearing in both worlds.
# case_insensitive_matching is declared (live true; the TF field has NO
# default: omitting plans a wipe to false). Omitted fields match live ==
# TF defaults: show_matched_user (t), pretend_user_exists (t),
# show_source_labels (f), enable_remember_me (f); password_stage,
# captcha_stage, enrollment/recovery/passwordless flows are all empty on
# the live row; sources is [okta] (the login button).
resource "authentik_stage_identification" "login" {
  name = "default-authentication-identification"

  user_fields = [
    "email",
    "username",
  ]

  webauthn_stage = authentik_stage_authenticator_validate.mfa_validation.id

  # The Okta login button: slug lookup, not a raw uuid (uuids never ride
  # git) and not a resource reference (the source lives in another
  # workspace: federation/okta).
  sources = [data.authentik_source.okta.uuid]

  case_insensitive_matching = true
}

# ---------------------------------------------------------------------------
# ADOPTION VARIABLES: the generated-id import gate. Defaults (adoption
# false, ids empty) leave the gated imports below inert; the only setter
# is the merge-gate varmap, injected once and cleared after the adoption
# apply. Witness ids never appear in git.
# ---------------------------------------------------------------------------
variable "adoption" {
  description = "Merge-gate switch: adopt the live upstream default stages into tofu state (default off)."
  type        = bool
  default     = false

  # Gate 1: adoption=true with any id empty is a miswire: abort loudly.
  # An empty id means tofu silently skips that import and plans a
  # duplicate create.
  validation {
    condition = !var.adoption || (
      var.import_stage_webauthn_setup_uuid != "" &&
      var.import_stage_mfa_validation_uuid != "" &&
      var.import_stage_identification_uuid != ""
    )
    error_message = "ADOPTION GATE: adoption=true requires import_stage_webauthn_setup_uuid, import_stage_mfa_validation_uuid and import_stage_identification_uuid (witness ids from the gate varmap: gate-time only, never in git). An empty id means tofu silently skips the import and plans a duplicate create."
  }

  # Gate 2: witness ids set without adoption=true is a miswire: abort
  # loudly (a stray varmap must never half-arm the imports).
  validation {
    condition = var.adoption || (
      var.import_stage_webauthn_setup_uuid == "" &&
      var.import_stage_mfa_validation_uuid == "" &&
      var.import_stage_identification_uuid == ""
    )
    error_message = "ADOPTION GATE: import ids set with adoption=false is a miswire: clear the ids or set adoption=true."
  }
}

variable "import_stage_webauthn_setup_uuid" {
  description = "Live stage_uuid of default-authenticator-webauthn-setup (stages import by stage_uuid, the authentik_flows_stage pk)."
  type        = string
  default     = ""
}

variable "import_stage_mfa_validation_uuid" {
  description = "Live stage_uuid of default-authentication-mfa-validation (stages import by stage_uuid, the authentik_flows_stage pk)."
  type        = string
  default     = ""
}

variable "import_stage_identification_uuid" {
  description = "Live stage_uuid of default-authentication-identification (stages import by stage_uuid, the authentik_flows_stage pk)."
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
  for_each = var.adoption ? toset(["setup"]) : toset([])
  to       = authentik_stage_authenticator_webauthn.setup
  id       = var.import_stage_webauthn_setup_uuid
}

import {
  for_each = var.adoption ? toset(["mfa_validation"]) : toset([])
  to       = authentik_stage_authenticator_validate.mfa_validation
  id       = var.import_stage_mfa_validation_uuid
}

import {
  for_each = var.adoption ? toset(["login"]) : toset([])
  to       = authentik_stage_identification.login
  id       = var.import_stage_identification_uuid
}
