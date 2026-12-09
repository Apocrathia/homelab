variable "routing_rules" {
  description = "IdP-discovery routing rules. idp keys into saml_idps; exclude_apps lists app LABELS that stay on native auth (break-glass surfaces, e.g. the admin console). Rules are user- and network-agnostic: every sign-in to a non-excluded app routes to the IdP."
  type = map(object({
    name         = string
    idp          = string
    priority     = number
    exclude_apps = list(string)
  }))
  default = {}
}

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
