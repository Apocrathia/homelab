# SilverBullet

Self-hosted, browser-based markdown notes app. Space is a folder of plain `.md` files on disk (nested paths supported).

> **Navigation**: [← Back to Productivity](../README.md)

## Overview

Single-container SilverBullet serving a space of plain markdown files
from the NAS `Library/Notes` SMB share; the Authentik proxy is the only
access door. Obsidian and sync metadata stay ignored via `SB_SPACE_IGNORE`.

## Access

- **URL**: <https://notes.gateway.services.apocrathia.com>

## Configuration

SilverBullet v3 multi-space: `config/spaces.json` (kustomize configMapGenerator,
mounted read-only at `/space/spaces.json`) defines one space at `folder: "."` —
the SMB data root serves in place, the v2 layout, no migration-wizard move.
`config/users.json` is empty: accountless, Authentik proxy is the access gate
(`access: write` for visitors). The legacy `SB_*` space env vars in
`helmrelease.yaml` are inert in multi-space mode; `spaceIgnore` now lives in
`spaces.json`. Config changes need a deployment rollout restart (subPath mounts
do not hot-reload).

## Authentication

Authentik proxy SSO. `service_worker.js` and `/.client/` bypass the proxy so the PWA can register its ServiceWorker (static client code only, not notes).

## Storage

NAS SMB share `Library/Notes` mounted at `/space`. SilverBullet may create its own sidecar files under that path (index/auth state). Obsidian and sync metadata (`.obsidian/`, `.stfolder/`, etc.) are ignored via `spaceIgnore` in `config/spaces.json`.

## Troubleshooting

```bash
# Pod status
kubectl get pods -n silverbullet

# Application logs
kubectl logs -n silverbullet deployment/silverbullet -f

# Verify space mount
kubectl exec -n silverbullet deployment/silverbullet -- ls -la /space

# Health check
kubectl exec -n silverbullet deployment/silverbullet -- wget -qO- http://127.0.0.1:3000/.ping
```

## References

- **[Official site](https://silverbullet.md/)** - Project website
- **[Configuration](https://silverbullet.md/Install/Configuration)** - Configuration reference
- **[Docker install](https://silverbullet.md/Install/Docker)** - Container install guide
- **[GitHub](https://github.com/silverbulletmd/silverbullet)** - Source code and issues
- **[Generic-App Chart](../../../../../helm/generic-app/README.md)** - Application deployment template
