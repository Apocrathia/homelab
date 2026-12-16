# Okta federation, authentik side, both directions. HCL half of the
# canonical file pair: crossplane.yaml carries the Crossplane objects
# (ProviderConfig + Workspace), kustomization.yaml stitches this file
# into the Workspace module at build time, and authentik.tf is the
# single source of truth for the HCL. The rendered module must stay
# byte-identical to this file; never render this directory outside
# kustomize.
#
# The okta OAuth source (slug "okta") predates this unit and is never
# tofu-created. The authentik API requires consumer_key/consumer_secret
# at create time, and the retired blueprint omitted them, so the source
# was created in the UI and adopted into state once at the merge gate.
# The import machinery is since removed from this file; git history
# holds it if state is ever lost. A fresh create would 409 on the slug.
#
# The reverse edge (authentik as SAML IdP for Okta-as-SP: keypair,
# provider, application, binding) is tofu-created. Both of Okta's
# endpoints are deterministic, so no adoption was needed.
#
# The login-page button binding lives in system/webauthn-mfa, which
# references this source via data.authentik_source (one master per
# object).
#
# Custody: the consumer key/secret ride files materialized by the
# ProviderConfig from the okta-terraform-secrets Secret (secret.yaml
# renders the same 1Password item the CI okta stack reads). They never
# appear in git; they do land in this workspace's in-cluster state
# Secret.
#
# Every field the provider's Read writes into state is either declared
# live-verbatim or provably equal to the TF default. pkce (S256) and
# user_matching_mode (email_link) differ from the TF defaults (none and
# identifier). The URL set is declared because the provider marks those
# fields Optional, not Computed. authorization_code_auth_method
# (basic_auth), group_matching_mode (identifier), additional_scopes
# (""), and enabled (true) match the TF defaults.

terraform {
  required_providers {
    authentik = {
      source  = "goauthentik/authentik"
      version = "2026.11.0"
    }
  }

  # Partial backend: the per-app args (secret_suffix, namespace,
  # in_cluster_config) come from the ProviderConfig spec.backendFile,
  # which the provider passes via -backend-config at tofu init. The
  # empty block must stay: -backend-config without a backend block
  # falls back to the local backend (warning only), which reads an
  # empty state and plans a full duplicate create set.
  backend "kubernetes" {}
}

provider "authentik" {
  # House convention for in-cluster Authentik consumers: the public
  # gateway hostname. The provider appends /api/v3 itself.
  url = "https://auth.gateway.services.apocrathia.com"

  # Token file written by the ProviderConfig credentials array.
  token = file("authentik-token")
}

# The flows every OAuth source's authentication and enrollment point
# at. Shipped with every install; looked up, never created.
data "authentik_flow" "source-authentication" {
  slug = "default-source-authentication"
}

data "authentik_flow" "source-enrollment" {
  slug = "default-source-enrollment"
}

# Authorization (implicit consent) and invalidation flows for the
# reverse-edge SAML provider: where Okta's redirect lands.
data "authentik_flow" "provider-authorization" {
  slug = "default-provider-authorization-implicit-consent"
}

data "authentik_flow" "invalidation" {
  slug = "default-invalidation-flow"
}

# Upstream-managed SAML mappings (email, username, name), looked up by
# managed identifier: stable strings, and the uuids ride the data
# sources, never git. A provider created with no mappings emits a bare
# assertion, and Okta's inbound profile mapping finds no attributes.
data "authentik_property_mapping_provider_saml" "email" {
  managed = "goauthentik.io/providers/saml/email"
}

data "authentik_property_mapping_provider_saml" "username" {
  managed = "goauthentik.io/providers/saml/username"
}

data "authentik_property_mapping_provider_saml" "name" {
  managed = "goauthentik.io/providers/saml/name"
}

# Admins group for the application binding. include_users=false keeps
# the member list out of the state Secret; membership stays UI-managed
# (the system/app-access contract).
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

# Reverse edge: authentik as SAML IdP for Okta-as-SP, tofu-created. The
# Okta side is terraform/deployments/okta's CI stack (okta_idp_saml +
# okta_idp_saml_key). Both sides pin the same public cert from the same
# 1Password item, so neither stack depends on the other's generated
# values.

# Signing keypair for Okta-bound assertions (CN authentik-okta-saml,
# 10y). Dedicated, so rotation never touches authentik's built-ins and
# Okta's pinned cert stays explicit. PEMs ride ProviderConfig files from
# the okta-authentik-secrets Secret; the private key lands in the
# in-cluster state Secret, never in git.
resource "authentik_certificate_key_pair" "okta" {
  name             = "okta-saml-signing"
  certificate_data = file("okta-saml-cert.pem")
  key_data         = file("okta-saml-key.pem")
}

# acs_url is Okta's stable ORG-type endpoint: no per-IdP id, so the two
# stacks share no generated values. The audience is the one
# Okta-generated value this side pins; each inbound IdP gets its own SP
# audience at creation, and this is the live okta/idp deployment's
# value. NameID is emailAddress for Okta's EMAIL subject matching and
# account linking. sign_assertion stays true because Okta requires a
# signature.
resource "authentik_provider_saml" "okta" {
  name = "okta-saml-provider"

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

  # Where the IdP-initiated hop (the portal tile) lands. Without a
  # RelayState, Okta picks the destination itself: the admin console,
  # and the org root does the same for an admin session. The UserHome
  # URL with fromAdmin=true is the one path that lands on the end-user
  # dashboard.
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
