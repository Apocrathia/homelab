# Okta federation leg (authentik side): the okta OAuth source. HCL half
# of the canonical file pair.
#
# Pair contract: crossplane.yaml carries the Crossplane objects
# (ProviderConfig + Workspace); authentik.tf is the single source of truth
# for the HCL. kustomization.yaml stitches them at build time:
# configMapGenerator packages this file and the replacements rule copies
# its bytes into spec.forProvider.module (source: Inline, module: ""
# placeholder), so the rendered module stays byte-identical to this file.
# Never render this directory outside kustomize.
#
# UNIT: the Okta <-> authentik federation, both directions. The okta
# OAuth source (slug "okta") is a LIVE upstream object, never
# tofu-created: the API serializer requires consumer_key/consumer_secret
# at create time and the retired blueprint omitted them by design, so
# the source predates this unit and rides the gated import below. Never
# fresh-create: a create would 409 on the slug. The REVERSE edge
# (authentik as SAML IdP for Okta-as-SP: certificate key pair, SAML
# provider, application, admins binding) is tofu-created below: both of
# Okta's endpoints are deterministic, so no adoption is needed. The login-page button binding is NOT here: the identification
# stage belongs to system/webauthn-mfa, which references this source via
# data.authentik_source (one master per object).
#
# CUSTODY: the consumer key/secret ride files materialized by the
# ProviderConfig from the okta-terraform-secrets Secret (secret.yaml
# renders the same 1Password item the CI okta stack reads): never in
# git, but they DO land in this workspace's in-cluster state Secret.
#
# TF MODELS FULL ATTRIBUTES: every field the provider's Read writes into
# state is either declared live-verbatim or provably equal to the TF
# default (omitted, commented inline). Live-verbatim: pkce (S256) and
# user_matching_mode (email_link) differ from the TF defaults (none /
# identifier); the URL set is declared because the provider marks those
# fields Optional, not Computed. authorization_code_auth_method
# (basic_auth), group_matching_mode (identifier), additional_scopes
# (""), enabled (true) match the TF defaults.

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
  # duplicate create set: the adopt-only bar dies right there.
  backend "kubernetes" {}
}

provider "authentik" {
  # House convention for in-cluster Authentik consumers: the public
  # gateway hostname. The provider appends /api/v3 itself.
  url = "https://auth.gateway.services.apocrathia.com"

  # Token file written by the ProviderConfig credentials array.
  token = file("authentik-token")
}

# Upstream source flows (live-verbatim targets of the source): the flows
# every OAuth source's authentication and enrollment point at. Shipped
# with every install; looked up, never created.
data "authentik_flow" "source-authentication" {
  slug = "default-source-authentication"
}

data "authentik_flow" "source-enrollment" {
  slug = "default-source-enrollment"
}

# Provider-authorization (implicit consent) and invalidation flows for
# the reverse-edge SAML provider: the flow Okta's redirect lands on.
data "authentik_flow" "provider-authorization" {
  slug = "default-provider-authorization-implicit-consent"
}

data "authentik_flow" "invalidation" {
  slug = "default-invalidation-flow"
}

# The MANAGED SAML mappings the provider's property_mappings list
# carries (upstream-shipped email/username/name): a provider created
# with no mappings emits a bare assertion, and Okta's inbound profile
# mapping finds no attributes to work with. Looked up by MANAGED
# identifier (stable upstream strings; uuids ride the data sources,
# never git).
data "authentik_property_mapping_provider_saml" "email" {
  managed = "goauthentik.io/providers/saml/email"
}

data "authentik_property_mapping_provider_saml" "username" {
  managed = "goauthentik.io/providers/saml/username"
}

data "authentik_property_mapping_provider_saml" "name" {
  managed = "goauthentik.io/providers/saml/name"
}

# Admins-group binding source for the application below.
# include_users=false keeps the group's member list out of the state
# Secret (membership stays UI-managed, system/app-access contract).
data "authentik_group" "admins" {
  name          = "admins"
  include_users = false
}

resource "authentik_source_oauth" "okta" {
  name          = "Okta"
  slug          = "okta"
  provider_type = "okta"

  consumer_key    = file("okta-consumer-key")
  consumer_secret = file("okta-consumer-secret")

  authentication_flow = data.authentik_flow.source-authentication.id
  enrollment_flow     = data.authentik_flow.source-enrollment.id

  authorization_url   = "https://okta.apocrathia.com/oauth2/v1/authorize"
  access_token_url    = "https://okta.apocrathia.com/oauth2/v1/token"
  profile_url         = "https://okta.apocrathia.com/oauth2/v1/userinfo"
  oidc_well_known_url = "https://okta.apocrathia.com/.well-known/openid-configuration"
  oidc_jwks_url       = "https://okta.apocrathia.com/oauth2/v1/keys"

  pkce               = "S256"
  user_matching_mode = "email_link"
}

# ---------------------------------------------------------------------------
# REVERSE EDGE (tofu-created, no adoption): authentik as SAML IdP for
# Okta-as-SP. The Okta side is terraform/deployments/okta's CI stack
# (okta_idp_saml + okta_idp_saml_key); both sides pin the same public
# cert, read from the same 1Password item, so neither stack depends on
# the other's generated values.
# ---------------------------------------------------------------------------

# Signing key for the Okta-bound assertions: a dedicated keypair (CN
# authentik-okta-saml, 10y) so rotation never touches authentik's
# built-ins and Okta's pinned cert stays explicit. PEMs ride
# ProviderConfig files from the okta-authentik-secrets Secret; the
# private key lands in this workspace's in-cluster state Secret, never
# in git.
resource "authentik_certificate_key_pair" "okta" {
  name             = "okta-saml-signing"
  certificate_data = file("okta-saml-cert.pem")
  key_data         = file("okta-saml-key.pem")
}

# acs_url is Okta's stable ORG-type endpoint (carries no per-IdP id, so
# the two stacks share no generated values). The audience is the one
# Okta-generated value this side pins: each inbound IdP gets its own SP
# audience at creation, so this is the live okta/idp deployment's value. NameID is emailAddress for Okta's EMAIL subject matching and
# account linking. sign_assertion stays true (Okta requires a
# signature).
resource "authentik_provider_saml" "okta" {
  name = "Okta"

  authorization_flow = data.authentik_flow.provider-authorization.id
  invalidation_flow  = data.authentik_flow.invalidation.id

  acs_url  = "https://integrator-5477892.okta.com/sso/saml2"
  audience = "https://www.okta.com/saml2/service-provider/spvibtuofvlqrrurahxw"

  issuer_override        = "https://auth.gateway.services.apocrathia.com/application/okta/"
  default_name_id_policy = "urn:oasis:names:tc:SAML:1.1:nameid-format:emailAddress"

  # Okta's ACS is POST-only (its SP metadata declares no redirect
  # binding); the authentik default is redirect, which lands the
  # SAMLResponse in a query string and Okta 404s it.
  sp_binding = "post"

  # Where the IdP-initiated hop (the portal tile) lands: without a
  # RelayState Okta picks the destination itself and drops the operator
  # into the admin console, and the org root does the same for an
  # admin session. The UserHome app URL with fromAdmin=true is the one
  # path that lands on the end-user dashboard.
  default_relay_state = "https://okta.apocrathia.com/app/UserHome?fromAdmin=true"

  signing_kp = authentik_certificate_key_pair.okta.id

  property_mappings = [
    data.authentik_property_mapping_provider_saml.email.id,
    data.authentik_property_mapping_provider_saml.username.id,
    data.authentik_property_mapping_provider_saml.name.id,
  ]
}

# Portal tile: the launch URL is authentik's own IdP-initiated SSO
# start, so the tile performs the federated hop directly (works with or
# without Okta's routing rule).
resource "authentik_application" "okta" {
  name  = "Okta"
  slug  = "okta"
  group = "Platform"

  meta_launch_url = "https://auth.gateway.services.apocrathia.com/application/saml/okta/init/"
  meta_icon       = "https://cdn.gateway.services.apocrathia.com/homelab/flux/manifests/03-services/authentik/federation/okta/icon.svg"
  open_in_new_tab = true

  protocol_provider = authentik_provider_saml.okta.id
}

resource "authentik_policy_binding" "okta_admins" {
  target = authentik_application.okta.uuid
  group  = data.authentik_group.admins.id
  order  = 10
}

# ---------------------------------------------------------------------------
# ADOPTION VARIABLES: the generated-id import gate. Defaults (adoption
# false, id empty) validate clean and leave the import block below
# inert. The ONLY setter is the merge-gate varmap: injected into the
# Workspace once, cleared after the adoption apply. The id itself NEVER
# appears in git.
# ---------------------------------------------------------------------------
variable "adoption" {
  description = "Merge-gate switch: adopt the live okta OAuth source into tofu state (default off)."
  type        = bool
  default     = false

  # Gate 1: adoption=true with the id empty is a miswire: abort loudly.
  # An empty id means tofu silently skips the import and plans a
  # duplicate create: the slug-409 kind, and worse on other objects.
  validation {
    condition     = !var.adoption || var.import_source_okta_uuid != ""
    error_message = "ADOPTION GATE: adoption=true requires import_source_okta_uuid (witness id from the gate varmap: gate-time only, never in git). An empty id means tofu silently skips the import and plans a duplicate create."
  }

  # Gate 2: witness id set without adoption=true is a miswire: abort
  # loudly (a stray varmap must never half-arm the import).
  validation {
    condition     = var.adoption || var.import_source_okta_uuid == ""
    error_message = "ADOPTION GATE: import ids set with adoption=false is a miswire: clear the ids or set adoption=true."
  }
}

variable "import_source_okta_uuid" {
  description = "Slug of the okta OAuth source. OAuth sources import by slug (/api/v3/sources/oauth/{slug}/); a pk value 404s as a slug lookup."
  type        = string
  default     = ""
}

# ---------------------------------------------------------------------------
# ADOPTION IMPORT. The import id is the source's slug (the variable
# note above), generated, so it rides the adoption variable above: for_each-gated (the jetkvm rule: plain
# variable-id imports blink: tofu silently skips an empty-id import and
# plans a duplicate create; count is rejected on import blocks). Default
# off (toset([])), armed once at the merge gate by the witness varmap
# and inert again while the resource is in state (tofu skips import
# blocks for in-state resources). Witness ids NEVER appear in git.
# ---------------------------------------------------------------------------
import {
  for_each = var.adoption ? toset(["okta"]) : toset([])
  to       = authentik_source_oauth.okta
  id       = var.import_source_okta_uuid
}
