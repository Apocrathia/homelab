# onepassword_vault_name is declared by the deployment's generated
# provider.tf (providers/okta.hcl include); this module reuses it rather
# than redeclaring it.

variable "saml_idps" {
  description = "Inbound SAML IdPs. sso_url is the IdP's SP-initiated SSO endpoint (AuthnRequest target); sso_destination usually matches."
  type = map(object({
    name                   = string
    issuer                 = string
    sso_url                = string
    sso_destination        = string
    certificate_item_title = string
    certificate_field      = string
  }))
}
