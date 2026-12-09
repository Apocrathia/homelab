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
      # Public signing cert (CN authentik-okta-saml, expires 2036-12-05),
      # base64 DER. The private half lives only in the
      # okta-authentik-secrets 1Password item the authentik-side workspace
      # reads (federation/okta). Rotation: new keypair in that item plus
      # this value, then both stacks re-apply.
      certificate_x5c = "MIIC/DCCAeSgAwIBAgIUb2xYyW3AvLZ0bghe4Ekm51wXg0UwDQYJKoZIhvcNAQELBQAwHjEcMBoGA1UEAwwTYXV0aGVudGlrLW9rdGEtc2FtbDAeFw0yNjEyMDgyMjM5MjlaFw0zNjEyMDUyMjM5MjlaMB4xHDAaBgNVBAMME2F1dGhlbnRpay1va3RhLXNhbWwwggEiMA0GCSqGSIb3DQEBAQUAA4IBDwAwggEKAoIBAQCxjgxdEX7nF642CQkpwh03A7anpabmbu9EWour3+1ebdmNLPk/cT37Hn1/1VBoeuRzs1Kyn+NtGZfjVaQOldjwUPpH5uEH5wVu4c+YmErjxCLOCz0RA+65JTp3A3DxHch3a/v/i6zg9KKr6NVyw8W/VR9Wq/qJsH0s2AhmhYsGt85Fb/wtak90D8VXS7p9ylzRWTdxiFcDjze8N1zWrCoSsJZAMua6F1e24+Yx4097o3UtfUbIyHbXZh6hN92gCymU57iulYwRza9VSsykecpWwcswIfY6nDsOa6AJqv6LTwcmb/KCjZAE8YB3Cecgx1XFLLajQ8R/CU1Ey3dA50vNAgMBAAGjMjAwMB0GA1UdDgQWBBRKmQDEw7RfwrRbZvJ7SRrDANnpXDAPBgNVHRMBAf8EBTADAQH/MA0GCSqGSIb3DQEBCwUAA4IBAQBuzQ5C0qfiJZJ+4C2dWxnn81ToHdW+0qgf0eekqkFKJVXVzvQwm7l8QIHGLJVXdBOpCtRhLEQtQlSS7qukReqOX8xrNwX+ADs8uDRnf44UG2VgdWevba3ToHEV97Vi6cyvqKDwyvWsGqq2APh2tFrI/rZ711N56wButTcMSMI6B9eINZXg5GHfAHMPHPXCmtvGGyB4Y1qTz0zn/+wYZ4NqqIYLXGoTJ+eihZlBl6uktEPRuF6iPKbJYMkV71glPCLdvo1LlduvQJJQzCo8esnCHjOsawO+2x8d8ah/K5dzAvDEFJ2DpMxVv0RzbEURUxbtSofqz5eDTcgPzQQSGsJJ"
    }
  }

  # No routing_rules: Okta sign-ins stay native. Forced routing broke
  # off-network access to the cloud services chained to Okta (the
  # redirect to tailnet-only authentik dead-ends away from home), and
  # Okta's SP-initiated AuthnRequests carry the per-IdP ACS, which
  # authentik's ORG-type acs_url pin rejects. The federation keeps the
  # equivalence the operator wants: the authentik tile is the federated
  # front door, native Okta login stays a valid entry everywhere, and
  # the okta OAuth source links the two identities. The module keeps
  # the routing_rules capability for scoped use (e.g. zone-gated) if
  # ever wanted.
}
