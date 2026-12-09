output "idp_ids" {
  description = "Okta IdP ids by map key (routing rules reference these)"
  value       = { for k, v in okta_idp_saml.this : k => v.id }
}

output "audiences" {
  description = "Okta-generated SP audience URIs by map key (the IdP-side providers pin these)"
  value       = { for k, v in okta_idp_saml.this : k => v.audience }
}
