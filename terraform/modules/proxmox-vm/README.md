# proxmox-vm: cluster-portable VM module

Owns VM configuration only; node placement is Proxmox's business (HA,
migration). `initial_node` matters for import and bootstrap; placement drift
after that is ignored.

Optional inputs cover cloud-image VMs: `boot_image` (qcow2 imported as the
boot disk at creation), `cloudinit` (DNS/IP/day-0 user), and
`cloudinit_user_data` (raw cloud-config snippet). Machine config beyond
day-0 bootstrap is ansible's job, not this module's.

> **Navigation**: [← Back to modules: shared OpenTofu modules](../README.md)
