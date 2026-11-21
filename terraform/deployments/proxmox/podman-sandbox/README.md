# podman-sandbox: rootless podman Docker-compat API VM

Proxmox VM 104 ("Podman", 10.100.1.30): the out-of-cluster sandbox host for
the strix and pentagi deployments, whose in-cluster rootless-podman
sandboxes cannot get real nested-container networking on containerd/Talos
(no /dev/net/tun for pasta; crun cannot mount a fresh /proc for userns
containers sharing a netns).

Terraform owns the bare VM only (cloud-image boot disk, static IP, day-0
`ansible` account). Machine config — rootless podman under a service user,
the mTLS Docker-compat API on tcp/2376 (rootless `podman system service`
behind an stunnel TLS front; podman 5.x has no native TLS on the service),
PKI, devsec hardening, and the ufw lockdown — lives in
[`ansible/playbooks/podman-sandbox.yml`](../../../../ansible/playbooks/podman-sandbox.yml)
(see [`roles/podman_api_service`](../../../../ansible/roles/podman_api_service)).
No DNS record: hosts and clients address the VM by IP; apps keep the
`DOCKER_HOST` env var (Docker-API protocol convention).

> **Navigation**: [← Back to proxmox: Proxmox deployment](../README.md)
