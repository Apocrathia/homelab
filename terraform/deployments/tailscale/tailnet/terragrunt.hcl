# -----------------------------------------------------------------------------
# Tailscale tailnet
# -----------------------------------------------------------------------------
# Policy file, DNS, and tailnet settings for taila8ef8c.ts.net.
#
# Auth (1Password Connect, no TAILSCALE_* tokens in env):
#   OP_CONNECT_HOST  - http://onepassword-connect.onepassword-system.svc:8080
#   OP_CONNECT_TOKEN - Connect API token with read on the vault
#   TF_HTTP_*       ; state backend
#
# Item: tailscale-terraform-secrets (API Credential: username = OAuth client
# ID, credential = client secret). Do NOT commit vault UUIDs.
#
# Keep policy.hujson byte-identical to intent: tailscale_acl overwrites the
# WHOLE policy file.

include "root" {
  path = find_in_parent_folders("root.hcl")
}

include "provider" {
  path = "${dirname(find_in_parent_folders("root.hcl"))}/providers/tailscale.hcl"
}

terraform {
  source = "../../../modules/tailscale-tailnet"
}

inputs = {
  onepassword_vault_name                 = "Secrets"
  onepassword_tailscale_token_item_title = "tailscale-terraform-secrets"

  acl_policy = file("${get_terragrunt_dir()}/policy.hujson")

  # No global resolvers: devices keep their own OS resolver for non-homelab
  # names; MagicDNS + the split zones below still ride the tailnet resolver.
  dns_magic_dns          = true
  dns_override_local_dns = false
  # No search paths: the tailnet search domain has no backing DNS record.
  dns_search_paths = []
  # Split DNS for the homelab zones (tailnet split DNS plan): all zones
  # resolve via the tailnet-dns resolver device
  # (flux/manifests/03-services/tailnet-dns). The module looks up the
  # device's current IPv4 by name, so a recreated device re-points the
  # zones on the next apply - no hardcoded address to go stale.
  # CoreDNS serves the app zone (gateway.services...) from etcd via
  # longest-suffix match and forwards LAN-only names - services names to
  # the services VLAN resolver (10.100.1.1), the access zone to the access
  # VLAN resolver (10.100.0.1).
  dns_split_zones = [
    # Access VLAN zone: CoreDNS forwards it to that VLAN's own resolver
    # (10.100.0.1; hosts live under <name>.access.apocrathia.com).
    "access.apocrathia.com",
    # Services zone: CoreDNS forwards LAN-only names to the services VLAN
    # resolver (10.100.1.1) - the etcd app zone answers app names, and
    # game.services.apocrathia.com is a static tailnet record
    # (flux/manifests/03-services/tailnet-dns/coredns.yaml).
    "services.apocrathia.com",
    # Game host name: CoreDNS serves it as a static alias of
    # game.services.apocrathia.com in the domain zone
    # (flux/manifests/03-services/tailnet-dns/coredns.yaml).
    "game.apocrathia.com",
    # Synapse server_name: the split zone delegates the bare-zone name
    # here so tailnet members resolve it (CoreDNS serves it via the
    # external-dns-managed etcd record, flux/manifests/03-services/
    # tailnet-dns/coredns.yaml). Deliberately no public DNS record.
    "matrix.apocrathia.com",
  ]
  dns_split_resolver_device = "tailnet-dns.taila8ef8c.ts.net"

  acls_externally_managed_on = true
  acls_external_link         = "https://gitlab.com/Apocrathia/homelab/-/blob/main/terraform/deployments/tailscale/tailnet/policy.hujson"
}
