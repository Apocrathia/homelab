variable "acl_policy" {
  description = "Tailnet policy file contents (HuJSON or JSON). Managed whole by tailscale_acl."
  type        = string

  validation {
    condition     = length(var.acl_policy) > 0
    error_message = "acl_policy must be non-empty."
  }
}

variable "dns_magic_dns" {
  description = "Enable MagicDNS"
  type        = bool
  default     = true
}

variable "dns_override_local_dns" {
  description = "Prefer configured nameservers over local DNS for non-tailnet queries"
  type        = bool
  default     = false
}

variable "dns_search_paths" {
  description = "Additional DNS search domains"
  type        = list(string)
  default     = []
}

variable "dns_split_zones" {
  description = "Split DNS: domains routed to the split resolver device"
  type        = set(string)
  default     = []

  validation {
    condition     = length(var.dns_split_zones) == 0 || var.dns_split_resolver_device != ""
    error_message = "dns_split_resolver_device is required when dns_split_zones is set."
  }
}

variable "dns_split_resolver_device" {
  description = "Full name of the tailnet device running the split-DNS resolver (e.g. tailnet-dns.<tailnet>.ts.net). Its current IPv4 address becomes the split-zone nameserver, so a recreated device re-points the zones on the next apply."
  type        = string
  default     = ""
}

variable "acls_externally_managed_on" {
  description = "Lock the admin console's policy editor (policy file is managed here)"
  type        = bool
  default     = false
}

variable "acls_external_link" {
  description = "URL shown in the console for the external policy manager"
  type        = string
  default     = null
}
