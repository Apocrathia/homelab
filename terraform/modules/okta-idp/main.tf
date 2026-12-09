# -----------------------------------------------------------------------------
# Okta inbound SAML identity providers
# -----------------------------------------------------------------------------
# Okta as SP trusting an external SAML IdP. The signing cert is PUBLIC
# material and rides each IdP's certificate_x5c input (base64 DER): the
# same keypair the authentik side materializes from the
# okta-authentik-secrets 1Password item (whose private half never
# leaves the vault-to-cluster path). Rotation: new keypair in the vault
# item (authentik re-applies) plus this input (Okta re-applies), same
# change. acs_type stays ORG: the ACS carries no per-IdP id, so the
# IdP's authentik counterpart pins it without cross-stack coupling.
# IdPs are inert until an IdP-discovery routing rule references them
# (separate module, operator-gated).

resource "okta_idp_saml_key" "this" {
  for_each = var.saml_idps
  x5c      = [each.value.certificate_x5c]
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
  # provisioning, no group sync, no profile mastering. The username
  # template is the assertion's NameID (idpuser.subjectNameId): the
  # IdP-side providers send emailAddress-format NameIDs, and the
  # attribute-fed idpuser.email needs property mappings the IdP might
  # not attach (Okta: "Unable to transform email to username").
  username_template   = "idpuser.subjectNameId"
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
