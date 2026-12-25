# Transmission with VPN

Torrent client with VPN routing via a Gluetun init container.

> **Navigation**: [← Back to Media README](../../README.md)

## Overview

This deployment includes:

- Transmission torrent client with web UI
- Gluetun VPN init container for traffic routing
- VPN-only traffic with kill switch protection
- Authentik SSO integration for web access
- SMB mounts for download storage

## Configuration

### 1Password Secrets

The app's own **transmission-secrets** item
(`vaults/Secrets/items/transmission-secrets`) — PIA VPN credentials copied
from qbittorrent-secrets via op (same shared PIA account). The chart renders
a per-namespace `transmission-secrets` OnePasswordItem from it:

- `vpn-provider`: VPN service provider name
- `vpn-type`: VPN protocol type
- `vpn-username`: VPN service username
- `vpn-password`: VPN service password
- `vpn-region`: VPN server region

### Storage

- **Configuration Volume**: Longhorn persistent volume for Transmission
  configuration (first run generates `settings.json` here with
  LinuxServer.io defaults)
- **Downloads Volume**: SMB mount to shared storage location
  (`/downloads/complete` and `/downloads/incomplete`)
- **Gluetun Data**: EmptyDir volume for Gluetun runtime configuration

### Access

- **External URL**: `https://transmission.gateway.services.apocrathia.com`
  (the web UI is served under the `/transmission/web/` path)
- **Internal Service**: `http://transmission.transmission.svc.cluster.local:80`

## Authentication

Authentik SSO via a proxy provider managed by the chart's terraform
(tofu) workspace; the HTTPRoute and outpost are created automatically. First-run `settings.json`
ships with LinuxServer.io defaults: RPC authentication disabled and no
whitelist (Authentik is the auth layer).

## Security Considerations

- **VPN-only Traffic**: All torrent traffic routes through encrypted VPN tunnel
- **Kill Switch**: Gluetun blocks non-VPN traffic with built-in firewall
- **SSO Integration**: Authentication through the Authentik proxy
- **Network Policy**: A CiliumNetworkPolicy restricts ingress to the
  Authentik outpost, gatus probes, and the node (kubelet probes,
  port-forward); everything else is denied

## Troubleshooting

### Common Issues

1. **VPN Connection Issues**

   ```bash
   # Check Gluetun logs
   kubectl -n transmission logs -l app=transmission -c gluetun

   # Check VPN status (public IP through the gluetun sidecar)
   kubectl -n transmission exec -it deployment/transmission -c gluetun -- wget -qO- ifconfig.me
   ```

2. **Download Storage Issues**

   ```bash
   # Check downloads volume mount
   kubectl -n transmission exec -it deployment/transmission -- mount | grep storage

   # Test download directory access
   kubectl -n transmission exec -it deployment/transmission -- ls -la /downloads
   ```

### Health Checks

```bash
# Overall status
kubectl -n transmission get pods,svc,pvc

# Transmission application status
kubectl -n transmission get pods -l app=transmission

# Gluetun VPN status (sidecar container in the app pod)
kubectl -n transmission logs -l app=transmission -c gluetun
```

## References

- **[Transmission Documentation](https://github.com/transmission/transmission)** - Primary documentation source
- **[Gluetun VPN](https://github.com/qdm12/gluetun)** - VPN container documentation
- **[LinuxServer.io Transmission](https://docs.linuxserver.io/images/docker-transmission)** - Container documentation
