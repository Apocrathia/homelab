# -----------------------------------------------------------------------------
# Okta inbound SAML identity providers
# -----------------------------------------------------------------------------
# The authentik reverse edge: Okta trusts authentik as a SAML IdP. The
# IdP is INERT until an IdP-discovery routing rule references it (separate
# module, operator-gated on the native-admin break-glass check).
#
# Auth (1Password Connect, no OKTA_API_TOKEN in env):
#   OP_CONNECT_HOST  - http://onepassword-connect.onepassword-system.svc:8080
#   OP_CONNECT_TOKEN - Connect API token with read on the vault
#   TF_HTTP_*       ; state backend
#
# Do NOT export OKTA_API_TOKEN. Do NOT commit vault UUIDs.

include "root" {
  path = find_in_parent_folders("root.hcl")
}

include "provider" {
  path = "${dirname(find_in_parent_folders("root.hcl"))}/providers/okta.hcl"
}

terraform {
  source = "../../../modules/okta-idp"
}

inputs = {
  onepassword_vault_name            = "Secrets"
  onepassword_okta_token_item_title = "okta-terraform-secrets"

  saml_idps = {
    authentik = {
      name            = "authentik"
      issuer          = "https://auth.gateway.services.apocrathia.com/application/okta/"
      sso_url         = "https://auth.gateway.services.apocrathia.com/application/saml/okta/"
      sso_destination = "https://auth.gateway.services.apocrathia.com/application/saml/okta/"
      # Same item the authentik-side workspace reads (federation/okta):
      # public cert in okta-saml-cert; both stacks pin one key.
      certificate_item_title = "okta-authentik-secrets"
      certificate_field      = "okta-saml-cert"
    }
  }
}
