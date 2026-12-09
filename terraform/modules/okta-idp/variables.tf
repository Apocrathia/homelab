variable "saml_idps" {
  description = "Inbound SAML IdPs. sso_url is the IdP's SP-initiated SSO endpoint (AuthnRequest target); sso_destination usually matches. certificate_x5c is the IdP signing cert, base64 DER (public material)."
  type = map(object({
    name            = string
    issuer          = string
    sso_url         = string
    sso_destination = string
    certificate_x5c = string
  }))
}
