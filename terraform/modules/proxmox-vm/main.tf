# -----------------------------------------------------------------------------
# Proxmox VM Module
# -----------------------------------------------------------------------------
# Cluster-portable VMs: node placement is managed by Proxmox (HA, migration).
# Terraform owns VM config, not which node runs the instance.

# Boot image (optional): downloaded to the initial node's local storage and
# imported onto the VM disk at creation. Old resource name on purpose:
# proxmox_download_file only exists from provider 0.123; the 0.93-locked
# units (game, home, talos) share this module and must keep working. Rename
# in one lap once every unit rides >= 0.123.
resource "proxmox_virtual_environment_download_file" "boot_image" {
  count = var.boot_image != null ? 1 : 0

  content_type       = "import"
  datastore_id       = "local"
  node_name          = var.initial_node
  url                = var.boot_image.url
  checksum           = var.boot_image.checksum
  checksum_algorithm = var.boot_image.checksum_algorithm
  file_name          = var.boot_image.file_name
}

# Cloud-init user-data (optional): raw cloud-config string uploaded as a
# snippet. Only the per-node dir storage serves snippets/import content in
# this cluster.
resource "proxmox_virtual_environment_file" "cloud_config" {
  count = var.cloudinit_user_data != null ? 1 : 0

  content_type = "snippets"
  datastore_id = "local"
  node_name    = var.initial_node

  source_raw {
    data      = var.cloudinit_user_data
    file_name = "${var.name}-cloud-config.yaml"
  }
}

resource "proxmox_virtual_environment_vm" "this" {
  vm_id     = var.vm_id
  name      = var.name
  node_name = var.initial_node

  on_boot       = var.on_boot
  protection    = var.protection
  started       = true
  tablet_device = var.tablet_device
  bios          = var.bios
  scsi_hardware = var.scsi_hardware
  boot_order    = var.boot_order
  tags          = var.tags

  cpu {
    cores   = var.cores
    sockets = var.sockets
    type    = var.cpu_type
  }

  memory {
    dedicated = var.memory
    floating  = var.memory_floating
  }

  disk {
    datastore_id = var.storage_pool
    # Cloud image import is create-only; later image refreshes must not
    # rebuild existing VMs (and file_id drift is ignored below).
    import_from = var.boot_image != null ? proxmox_virtual_environment_download_file.boot_image[0].id : null
    interface   = "scsi0"
    size        = var.disk_size
    cache       = var.disk_cache
    discard     = var.disk_discard ? "on" : "ignore"
    iothread    = var.disk_iothread
    ssd         = var.disk_ssd
  }

  dynamic "efi_disk" {
    for_each = var.bios == "ovmf" ? [1] : []

    content {
      datastore_id = coalesce(var.efi_datastore_id, var.storage_pool)
      type         = "4m"
    }
  }

  dynamic "cdrom" {
    for_each = var.cdrom_enabled ? [1] : []

    content {
      file_id   = "none"
      interface = "ide2"
    }
  }

  network_device {
    bridge      = var.network_bridge
    model       = "virtio"
    mac_address = var.mac_address
    firewall    = var.firewall
  }

  dynamic "network_device" {
    for_each = var.additional_network_devices

    content {
      bridge      = network_device.value.bridge
      model       = "virtio"
      mac_address = network_device.value.mac_address
      vlan_id     = network_device.value.vlan_id
      firewall    = network_device.value.firewall
    }
  }

  dynamic "initialization" {
    for_each = var.cloudinit != null ? [1] : []

    content {
      datastore_id = var.storage_pool
      upgrade      = false

      dynamic "dns" {
        for_each = var.cloudinit.dns_servers != null ? [1] : []

        content {
          domain  = var.cloudinit.dns_domain
          servers = var.cloudinit.dns_servers
        }
      }

      dynamic "ip_config" {
        for_each = var.cloudinit.ipv4_address != null ? [1] : []

        content {
          ipv4 {
            address = var.cloudinit.ipv4_address
            gateway = var.cloudinit.ipv4_gateway
          }
        }
      }

      dynamic "user_account" {
        for_each = var.cloudinit.user_name != null ? [1] : []

        content {
          username = var.cloudinit.user_name
          keys     = var.cloudinit.user_keys
        }
      }

      user_data_file_id = var.cloudinit_user_data != null ? proxmox_virtual_environment_file.cloud_config[0].id : null
    }
  }

  agent {
    enabled = var.qemu_agent
  }

  operating_system {
    type = "l26"
  }

  lifecycle {
    ignore_changes = [
      node_name,
      disk[0].file_id,
      tags,
    ]
  }
}

resource "proxmox_haresource" "this" {
  count = var.ha.enabled ? 1 : 0

  resource_id  = "vm:${proxmox_virtual_environment_vm.this.vm_id}"
  group        = var.ha.group
  state        = var.ha.state
  max_restart  = var.ha.max_restart
  max_relocate = var.ha.max_relocate
}
