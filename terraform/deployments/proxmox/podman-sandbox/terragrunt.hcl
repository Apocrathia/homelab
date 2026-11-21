# -----------------------------------------------------------------------------
# Podman Sandbox VM
# -----------------------------------------------------------------------------
# Bare VM only: the out-of-cluster sandbox host for the strix/pentagi
# workloads (their in-cluster rootless-podman sandboxes cannot get real
# nested-container networking on containerd/Talos: no /dev/net/tun for
# pasta, and crun cannot mount a fresh /proc for userns containers sharing
# a netns). Machine config - rootless podman, the mTLS Docker-compat API on
# tcp/2376, PKI, hardening, firewall - is ansible's job
# (playbooks/podman-sandbox.yml, roles/podman_api_service, roles/hardening);
# terraform stops at day-0 bootstrap (ansible service account + static IP).
#
# No DNS record: the host is addressed by IP (ansible_host and the k8s
# apps' DOCKER_HOST both use 10.100.1.30).
#
# Auth (1Password Connect, no PROXMOX_VE_API_TOKEN in env):
#   OP_CONNECT_HOST / OP_CONNECT_TOKEN + TF_HTTP_*
#   Item: proxmox-terraform-secrets (credential field)

include "root" {
  path = find_in_parent_folders("root.hcl")
}

include "provider" {
  path = "${dirname(find_in_parent_folders("root.hcl"))}/providers/proxmox.hcl"
}

terraform {
  source = "../../../modules/proxmox-vm"
}

locals {
  # Debian 13 (trixie) generic cloud image, pinned snapshot + sha512
  # from cloud.debian.org. Bumping the snapshot only affects new VMs:
  # the disk import is create-only by design.
  debian_trixie_snapshot = "20261116-2664"
}

inputs = {
  onepassword_vault_name               = "Secrets"
  onepassword_proxmox_token_item_title = "proxmox-terraform-secrets"

  vm_id        = 104
  name         = "Podman"
  initial_node = "node-01"
  mac_address  = "BC:24:11:D4:42:9A"

  cores           = 4
  cpu_type        = "host"
  memory          = 16384
  memory_floating = 8192

  disk_size    = 200
  storage_pool = "zfs"
  disk_ssd     = true
  disk_discard = true

  boot_order     = ["scsi0"]
  network_bridge = "vmbr1"
  firewall       = true

  on_boot    = true
  protection = true
  qemu_agent = true

  tags = ["podman", "sandboxes", "security"]

  # Static address on the services VLAN; the cluster nodes reach it L2.
  cloudinit = {
    ipv4_address = "10.100.1.30/24"
    ipv4_gateway = "10.100.1.1"
    dns_servers  = ["10.100.1.1"]
    dns_domain   = "services.apocrathia.com"
    user_name    = "ansible"
    user_keys    = ["ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIBIFitm0mvFG8mh2BWNzip5SBdrCkHN9hfxNj9ETlBRg ansible-gitops@homelab"]
  }

  # Day-0 only: the ansible service account with NOPASSWD sudo so
  # playbooks can take over (site.yml -> common/hardening/podman_api_service).
  cloudinit_user_data = <<-EOT
    #cloud-config
    ssh_pwauth: false

    users:
      - name: ansible
        sudo: ALL=(ALL) NOPASSWD:ALL
        shell: /bin/bash
        lock_passwd: true
        ssh_authorized_keys:
          - ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIBIFitm0mvFG8mh2BWNzip5SBdrCkHN9hfxNj9ETlBRg ansible-gitops@homelab
  EOT

  boot_image = {
    url                = "https://cloud.debian.org/images/cloud/trixie/${local.debian_trixie_snapshot}/debian-13-generic-amd64-${local.debian_trixie_snapshot}.qcow2"
    checksum           = "e53a93ef33f828ceed0e7278c2cc2753bdc7d5098fbfae15bd64b6d878db350ea3744247763a1c8ecb6b4019a0f623c38caf6038ad6f9c357fb4e01493ddf1a3"
    checksum_algorithm = "sha512"
    file_name          = "debian-13-generic-amd64-${local.debian_trixie_snapshot}.qcow2"
  }
}
