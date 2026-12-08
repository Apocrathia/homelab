# -----------------------------------------------------------------------------
# Cloudflare DNS
# -----------------------------------------------------------------------------
# Public DNS RRsets live here (they're public once published).
#
# Auth (1Password Connect, no CLOUDFLARE_API_TOKEN in env):
#   OP_CONNECT_HOST  - http://onepassword-connect.onepassword-system.svc:8080
#   OP_CONNECT_TOKEN - Connect API token with read on the vault
#   TF_HTTP_*       ; state backend
#
# Do NOT export CLOUDFLARE_API_TOKEN. Do NOT commit vault UUIDs.
#
# Leave cert-manager _acme-challenge records for other names out of this map.
# Okta's _acme-challenge.okta is vendor verification for the custom domain.

include "root" {
  path = find_in_parent_folders("root.hcl")
}

include "provider" {
  path = "${dirname(find_in_parent_folders("root.hcl"))}/providers/cloudflare.hcl"
}

terraform {
  source = "../../../modules/cloudflare-dns"
}

inputs = {
  onepassword_vault_name                  = "Secrets"
  onepassword_cloudflare_token_item_title = "cloudflare-terraform-secrets"

  zone_name = "apocrathia.com"

  dns_records = {
    "okta-acme-challenge" = {
      name    = "_acme-challenge.okta"
      type    = "TXT"
      content = "8dvbksPgfWfjfP6szb7Wh3u8bUfnWj5ocnNftBkMMe4"
      ttl     = 3600
      proxied = false
      comment = "Okta custom domain ACME challenge"
    }
    "okta-caa" = {
      name = "okta"
      type = "CAA"
      ttl  = 3600
      data = {
        flags = "0"
        tag   = "issue"
        value = "letsencrypt.org"
      }
      comment = "Okta custom domain CAA"
    }
    "okta-cname" = {
      name    = "okta"
      type    = "CNAME"
      content = "integrator-5477892.customdomains.okta.com"
      ttl     = 3600
      proxied = false
      comment = "Okta custom domain"
    }
    "tailscale-challenge" = {
      name    = "_tailscale-challenge"
      type    = "TXT"
      content = "v2=SzxeEEScysZuRuQbhY7iCJ1zBCuyocxA9xUYb15m7bQ3"
      ttl     = 3600
      proxied = false
      comment = "Tailscale domain verification challenge"
    }
    "spf" = {
      name    = "apocrathia.com"
      type    = "TXT"
      content = "v=spf1 include:_spf.google.com ~all"
      ttl     = 3600
      proxied = false
      comment = "SPF: Google Workspace only; ~all until DMARC reports confirm, then -all"
    }
    "dmarc" = {
      name    = "_dmarc"
      type    = "TXT"
      content = "v=DMARC1; p=none; rua=mailto:dmarc@apocrathia.com"
      ttl     = 3600
      proxied = false
      comment = "DMARC monitor-only: collect aggregate reports, no enforcement"
    }
    # TODO(operator): rua mailbox dmarc@apocrathia.com must exist as a
    # Workspace user or alias before DMARC aggregate reports flow.
    "google-dkim" = {
      name    = "google._domainkey"
      type    = "TXT"
      content = "v=DKIM1; k=rsa; p=MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA3La7I2u7nAhglEba0MjtA0AFbS2x1wjCwAV/FwSsk5DM+8oMFRWWa0bM9spL5Q4oZkRUYayc7rC0wLFYIsKWHF6px6IoFSPfDVyJFNrPKFgPJo0GwJlSv5VMlzlklttJ+mrpOwb8Ek3GMOUcjUF28xRLFQyKxfgba4vekK1GXyzYKIh4GwTQujBYZflHy2hVI9hXvHDO/xJXvjQHtcCBDnHA1xatN5lzmlWB9O3LEGEvrjaOfJncfR86CWDVNe2d2SswOFyogX+hbukkBt9l5w8Pxo/Iw2lARNCH3P2qpu3i75SdAUS+SHyAXYa5cWiWreX+DT0e3MmaMlpgwzGPiQIDAQAB"
      ttl     = 3600
      proxied = false
      comment = "DKIM: Google Workspace signing key (selector google)"
    }
  }
}
