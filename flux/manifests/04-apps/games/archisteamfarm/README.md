# ArchiSteamFarm

C# application for idling Steam cards from multiple accounts simultaneously with web interface.

> **Navigation**: [← Back to Games README](../README.md)

## Overview

This deployment includes:

- ArchiSteamFarm with multi-account Steam card idling
- Web interface for monitoring and control
- IPC API for external integrations
- Authentik SSO integration
- Persistent storage for configuration and plugins

## Configuration

### 1Password Secrets

Create a 1Password item:

**archisteamfarm-secrets** (`vaults/Secrets/items/archisteamfarm-secrets`)

- `ASF.json`: Global configuration with IPC password, Steam owner ID, trade tokens
- `Apocrathia.json`: Bot-specific configuration with Steam credentials
- `IPC.config`: IPC server configuration

### Storage

- **Configuration Volume**: Longhorn persistent volume for ASF configuration (`/app/config`)
- **Plugins Volume**: Longhorn persistent volume for ASF plugins (`/app/plugins`)
- **Temp Volume**: EmptyDir volume for temporary files (`/tmp`)

### Plugins

Plugins are automatically installed via an init container on each pod start. The following plugins are configured:

- **FreePackages** ([Citrinate/FreePackages](https://github.com/Citrinate/FreePackages)): Finds and redeems free Steam packages

Plugins are installed to `/app/plugins` with each plugin in its own subdirectory:

- `/app/plugins/FreePackages/FreePackages.dll`

The init container downloads a pinned release from GitHub: the `V7` asset, matched to the ASF major. ASF's built-in plugin auto-updates are disabled: the copy-config init container forces `PluginsUpdateMode: 0` (Whitelist) plus an empty `PluginsUpdateList` into `ASF.json`, overriding any whitelist in 1Password, so a plugin release targeting a different ASF major can never restart-loop the pod. Plugin upgrades happen by bumping the pinned URL in the HelmRelease.

FreePackages is filtered to `NoCostOnly`: marked-down-to-free and limited-time packages only. The copy-config init container forces `FreePackagesFilters` into `Apocrathia.json`, since the plugin's default also claims free-to-play games (library spam).

ASFFreeGames is not deployed: its Reddit feed claims free-to-play games by default (library flood), and it has no ASF-7-compatible build. The copy-config init purges `/app/config/plugin-staging/` and the old `freegames.json.config` from the volume. The `freegames.json.config` key in the 1Password item is unused and can be deleted whenever.

### Access

- **External URL**: `https://asf.gateway.services.apocrathia.com`
- **Internal Service**: `http://archisteamfarm.archisteamfarm.svc.cluster.local:1242`

## Authentication

Authentik SSO via a proxy provider rendered by the generic-app chart's
authentik block (see `helmrelease.yaml`), with a custom icon and display
name.

## Security Considerations

- **Secret Management**: Configuration files managed via 1Password Item CRs
- **Init Container**: Secrets copied to config volume before ASF starts
- **SSO Integration**: Authentication through the Authentik proxy
- **IPC Security**: IPC API accessible only within cluster

## Troubleshooting

### Common Issues

1. **Configuration Issues**

   ```bash
   # Check configuration files
   kubectl -n archisteamfarm exec -it deployment/archisteamfarm -- ls -la /app/config

   # Check ASF logs
   kubectl -n archisteamfarm logs deployment/archisteamfarm --tail=50
   ```

2. **Steam Connection Issues**

   ```bash
   # Check network connectivity
   kubectl -n archisteamfarm exec -it deployment/archisteamfarm -- nc -zv steamcommunity.com 443

   # Check Steam API access
   kubectl -n archisteamfarm exec -it deployment/archisteamfarm -- curl -s https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v0002/
   ```

### Health Checks

```bash
# Overall status
kubectl -n archisteamfarm get pods,svc,pvc

# ArchiSteamFarm application status
kubectl -n archisteamfarm get pods -l app.kubernetes.io/name=archisteamfarm

# Check Authentik outpost
kubectl -n authentik get pods -l app.kubernetes.io/name=authentik-outpost
```

## References

- **[ArchiSteamFarm Documentation](https://github.com/JustArchiNET/ArchiSteamFarm/wiki)** - Primary documentation source
- **[ArchiSteamFarm GitHub](https://github.com/JustArchiNET/ArchiSteamFarm)** - Source code and issues
- **[ASF Configuration](https://github.com/JustArchiNET/ArchiSteamFarm/wiki/Configuration)** - Configuration reference
