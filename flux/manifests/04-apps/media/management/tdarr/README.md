# Tdarr

> **Navigation**: [← Back to Media README](../../README.md)

## Overview

This deployment includes Tdarr, a distributed transcoding system for audio and video libraries:

- Server-node architecture for distributed media processing across the cluster
- Rules-based transcoding with a plugin system
- Direct access to media libraries via SMB mounts
- Authentik SSO integration for secure web access
- Longhorn persistent storage for configuration and cache

## Configuration

### Security Configuration

The deployment follows the standard container pattern:

- Starts as root to initialize user/group mappings
- Switches to PUID/PGID (1000:1000) after initialization
- Privilege escalation enabled for container init system
- Required capabilities: SETUID, SETGID, CHOWN, DAC_OVERRIDE
- Writable root filesystem for container compatibility

### Storage

- **Config volume**: Longhorn persistent volume for server configuration
- **Logs volume**: Longhorn persistent volume for server logs
- **Cache volume**: Longhorn persistent volume for server cache
- **Media volumes**: SMB mounts for TV shows, movies, anime, and music libraries
- **Scratch volume**: SMB mount for transcoding workspace

### Access

Tdarr is accessible through:

- **Web UI**: `https://tdarr.gateway.services.apocrathia.com`
- **Authentication**: Managed by Authentik SSO

## Technical Notes

### Distributed Processing

Tdarr consists of two main components:

1. **Tdarr Server**: Central orchestration component that manages libraries and coordinates transcoding tasks
2. **Tdarr Nodes**: Distributed processing units that execute transcoding tasks assigned by the server

The nodes automatically connect to the server using internal Kubernetes service DNS at `tdarr-server.tdarr.svc.cluster.local:8266`.

## Troubleshooting

```bash
# Pod status
kubectl get pods -n tdarr

# Server logs
kubectl logs -n tdarr deployment/tdarr-server -f

# Node logs
kubectl logs -n tdarr daemonset/tdarr-node -f

# Check Authentik outpost
kubectl get pods -n authentik | grep tdarr
```

## References

- **[Tdarr Documentation](https://docs.tdarr.io/)** - Official documentation
- **[GitHub Repository](https://github.com/HaveAGitGat/Tdarr)** - Source code and issues
