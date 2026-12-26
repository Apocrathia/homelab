# rTorrent (Flood Web UI)

rTorrent daemon with the Flood web UI and VPN routing via a Gluetun init
container.

> **Navigation**: [← Back to Media README](../../README.md)

## Overview

This deployment includes:

- rTorrent daemon with the Flood web UI (jesec/flood + jesec/rtorrent)
- Flood talks to rtorrent over pod-local SCGI loopback (127.0.0.1:5000)
- XMLRPC-to-SCGI bridge sidecar (nginx, port 5010) for prowlarr
- Gluetun VPN init container for traffic routing
- VPN-only traffic with kill switch protection
- Authentik SSO integration for web access
- SMB mounts for download storage

## Configuration

### 1Password Secrets

The app's own **rtorrent-secrets** item
(`vaults/Secrets/items/rtorrent-secrets`) — PIA VPN credentials copied from
qbittorrent-secrets via op (same shared PIA account). The chart renders a
per-namespace `rtorrent-secrets` OnePasswordItem from it:

- `vpn-provider`: VPN service provider name
- `vpn-type`: VPN protocol type
- `vpn-username`: VPN service username
- `vpn-password`: VPN service password
- `vpn-region`: VPN server region

### Storage

- **Configuration Volume**: Longhorn persistent volume (flood rundir
  `/config/flood` + rtorrent session `/config/rtorrent`)
- **Downloads Volume**: SMB mount to shared storage location
- **rtorrent Config**: `rtorrent-config` ConfigMap (GitOps source of truth)
- **Gluetun Data**: EmptyDir volume for Gluetun runtime configuration

### Access

- **External URL**: `https://rtorrent.gateway.services.apocrathia.com`
- **Internal Service**: `http://rtorrent.rtorrent.svc.cluster.local:80`

## RPC Bridge (prowlarr)

Prowlarr's rTorrent client speaks XML-RPC over HTTP; rtorrent's RPC is raw
SCGI on pod-local loopback (127.0.0.1:5000). The `rpc-bridge` nginx sidecar
bridges the two: HTTP on port 5010 proxied to the SCGI socket. Only `/RPC2`
is served; every other path returns 403.

- **Endpoint**: `rtorrent-rpc.rtorrent.svc.cluster.local:5010`, path `/RPC2`
- **Prowlarr setup**: Settings -> Download Clients -> Add Client -> rTorrent,
  Host `rtorrent-rpc.rtorrent.svc.cluster.local`, Port `5010`, URL Path
  `/RPC2`, Use SSL off

The XMLRPC surface is unauthenticated by protocol design; that is how the
\*arr rTorrent client works. The CiliumNetworkPolicy gates it to the
prowlarr namespace only.

## Authentication

Flood runs with `auth=none`; Authentik SSO via a proxy provider is the only
auth layer. Flood's `/api/auth/verify` endpoint auto-issues the session
cookie, so the proxied flow needs no local login. The HTTPRoute and outpost
are created automatically.

## Security Considerations

- **No Local Auth**: Flood has no authentication of its own — never expose
  the service outside the Authentik proxy path
- **SCGI Loopback Only**: rTorrent's SCGI interface binds 127.0.0.1:5000
  inside the pod; Gluetun's firewall does not filter loopback
- **Firewall Input Ports**: Gluetun's firewall admits ports 3000 (Flood
  web UI) and 5010 (RPC bridge for prowlarr)
- **No rTorrent Liveness Probe**: Crash recovery is native (rtorrent is
  PID 1; an exit ends the container, which the kubelet restarts). A hung
  rtorrent shows in flood as disconnected; SCGI never leaves loopback
- **VPN-only Traffic**: All torrent traffic routes through the encrypted VPN
  tunnel
- **Kill Switch**: Gluetun blocks non-VPN traffic with its built-in firewall
- **SSO Integration**: Authentication through the Authentik proxy
- **Network Policy**: A CiliumNetworkPolicy restricts ingress to the
  Authentik outpost, gatus probes, the node (kubelet probes,
  port-forward), and the prowlarr namespace on port 5010 (RPC bridge);
  everything else is denied

## Troubleshooting

### Common Issues

1. **VPN Connection Issues**

   ```bash
   # Check Gluetun logs
   kubectl -n rtorrent logs deployment/rtorrent -c gluetun

   # Check VPN status
   kubectl -n rtorrent exec -it deployment/rtorrent -c gluetun -- wget -qO- https://ipinfo.io
   ```

2. **rTorrent Connection Issues**

   ```bash
   # Check rtorrent sidecar logs (SCGI on 127.0.0.1:5000)
   kubectl -n rtorrent logs deployment/rtorrent -c rtorrent

   # Check container status (rtorrent has no liveness probe; a hang shows
   # in flood as disconnected)
   kubectl -n rtorrent get pods -o wide
   ```

3. **Flood Connection Test**

   ```bash
   # Port-forward and check the UI directly
   kubectl -n rtorrent port-forward deployment/rtorrent 3000:3000

   # then open http://localhost:3000 — flood should list rtorrent
   # torrents without a local login (auth=none)
   ```

### Health Checks

```bash
# Overall status
kubectl -n rtorrent get pods,svc,pvc

# Flood and rtorrent container status
kubectl -n rtorrent get pods -o jsonpath='{.items[0].status.containerStatuses[*].name}'

# Gluetun VPN status
kubectl -n rtorrent logs deployment/rtorrent -c gluetun | tail -20
```

## References

- **[Flood](https://github.com/jesec/flood)** - Flood web UI for rTorrent
- **[rTorrent Configuration](https://github.com/rakshasa/rtorrent/wiki/CONFIG-Guide)** - rtorrent.rc reference
- **[Gluetun VPN](https://github.com/qdm12/gluetun)** - VPN container documentation
