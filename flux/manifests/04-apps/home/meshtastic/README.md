# Meshtastic

Web application for monitoring Meshtastic mesh networks over IP using [MeshMonitor](https://github.com/Yeraze/meshmonitor).

> **Navigation**: [← Back to Home README](../README.md)

## Overview

Connects to a Meshtastic device via TCP/IP and provides:

- Real-time node discovery and monitoring
- Message sending/receiving with threading and reactions
- Interactive map visualization
- Telemetry graphs and dashboards
- Device configuration interface
- Automation features (auto-announce, auto-respond, etc.)

## Configuration

### Required Configuration

1. **1Password Secrets**: Create a 1Password item at `vaults/Secrets/items/meshtastic-secrets` with:
   - `session-secret`: Random 32+ character string for session encryption
   - `oidc-client-id`: Authentik OIDC client ID (from the Authentik application)
   - `oidc-client-secret`: Authentik OIDC client secret (from the Authentik application)

### Optional Configuration

- **Virtual Node Server**: Enabled by default on port 4404, allows multiple mobile apps to connect
- **Local Auth**: Can be disabled via `DISABLE_LOCAL_AUTH` to force OIDC-only authentication
- **TLS**: Set `MESHTASTIC_USE_TLS=true` if your device requires encrypted connections

## Troubleshooting

```bash
kubectl get pods -n meshtastic
kubectl logs -n meshtastic -l app.kubernetes.io/name=meshtastic --tail=50
```

## References

- **[MeshMonitor Documentation](https://meshmonitor.org)** - MeshMonitor documentation
- **[GitHub Repository](https://github.com/Yeraze/meshmonitor)** - Source code and issues
- **[Meshtastic](https://meshtastic.org)** - Meshtastic project site
