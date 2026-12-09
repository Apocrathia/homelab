# -----------------------------------------------------------------------------
# Okta inbound SAML identity providers
# -----------------------------------------------------------------------------
# Okta as SP trusting an external SAML IdP. The signing cert rides an
# ephemeral 1Password item (never in state, never in git): the SAME item
# the authentik-side workspace materializes as files, so both stacks pin
# one public cert and share no generated values. acs_type stays ORG: the
# ACS carries no per-IdP id, so the IdP's authentik counterpart pins it
# without cross-stack coupling. IdPs are inert until an IdP-discovery
# routing rule references them (separate module, operator-gated).

data "onepassword_vault" "secrets" {
  name = var.onepassword_vault_name
}

ephemeral "onepassword_item" "certs" {
  for_each = var.saml_idps
  vault    = data.onepassword_vault.secrets.uuid
  title    = each.value.certificate_item_title
}

locals {
  # PEM -> x5c: strip the armor and the newlines; what remains IS the
  # base64(DER) Okta wants.
  certs_x5c = {
    for k, v in var.saml_idps : k => replace(
      replace(
        replace(
          trimspace(ephemeral.onepassword_item.certs[k][v.certificate_field]),
          "-----BEGIN CERTIFICATE-----", ""
        ),
        "-----END CERTIFICATE-----", ""
      ),
      "\n", ""
    )
  }
}

resource "okta_idp_saml_key" "this" {
  for_each = var.saml_idps
  x5c      = [local.certs_x5c[each.key]]
}

resource "okta_idp_saml" "this" {
  for_each = var.saml_idps

  name            = each.value.name
  acs_type        = "ORG"
  sso_url         = each.value.sso_url
  sso_destination = each.value.sso_destination
  sso_binding     = "HTTP-POST"
  issuer          = each.value.issuer
  kid             = okta_idp_saml_key.this[each.key].id

  # Link-only posture: existing Okta users link by email; no JIT
  # provisioning, no group sync, no profile mastering.
  username_template   = "idpuser.email"
  subject_match_type  = "EMAIL"
  account_link_action = "AUTO"
  provisioning_action = "DISABLED"
  groups_action       = "NONE"
  profile_master      = false

  # Unsigned AuthnRequests (authentik ignores request signing);
  # assertion or response signature required (the uploaded cert).
  request_signature_scope  = "NONE"
  response_signature_scope = "ANY"
}
