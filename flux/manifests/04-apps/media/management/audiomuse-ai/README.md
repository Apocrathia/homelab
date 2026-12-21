# AudioMuse-AI

Sonic analysis for the music library: clusters sonically similar tracks, builds groove-aware and AI playlists, and maps the collection in 2D, all from local audio (no metadata scraping, no external APIs required). Pairs with Jellyfin, Navidrome, and other subsonic-capable servers.

> **Navigation**: [← Back to Media README](../../README.md)

## Overview

This deployment includes:

- Upstream Helm chart from [NeptuneHub/AudioMuse-AI-helm](https://github.com/NeptuneHub/AudioMuse-AI-helm)
- Flask web frontend and worker (same image, split by `SERVICE_TYPE`) plus the chart's Redis
- CloudNativePG PostgreSQL 15 cluster (upstream builds and tests against PG15) with nightly barman backups
- Authentik proxy outpost for external access (admin-only)

All application configuration (media server, AI providers, local users) lives in the database and is set through the browser setup wizard. Only the database credentials and timezone are env-managed.

## Access

- **URL**: `https://audiomuse.gateway.services.apocrathia.com`
- **Internal**: `http://audiomuse-ai-flask-service.audiomuse.svc.cluster.local:8000`

## Configuration

- **Web UI**: run the setup wizard on first login (media server connection, admin account, optional AI providers)
- **Secrets**: database credentials from 1Password (see `secret.yaml`)
- **Chart**: values pinned in `helmrelease.yaml`; Renovate tracks the chart and image versions

### Secrets

The 1Password item at `vaults/Secrets/items/audiomuse-secrets` holds:

| Field      | Purpose                             |
| ---------- | ----------------------------------- |
| `username` | PostgreSQL owner user (`audiomuse`) |
| `password` | PostgreSQL password                 |
| `db`       | Database name (`audiomuse`)         |

The same item feeds the CNPG bootstrap and the app's `POSTGRES_*` env.

## Authentication

AudioMuse-AI has local JWT auth only (OIDC is an open upstream PR). External access goes through an Authentik **proxy** outpost owned by the `crossplane.yaml` + `authentik.tf` file pair in this directory, bound to the `admins` group. You still create the app's admin account in the setup wizard.

**Local username note**: until upstream PR #1080 (Authentik OIDC) ships, the local admin account must NOT share a username with any Authentik account, or the future OIDC cutover will collide.

## Initial Setup

1. Create the 1Password item with the fields above.
2. Apply the manifests and wait for the pods (first CNPG bootstrap takes a minute).
3. Open the URL, complete the setup wizard: connect Jellyfin, set the admin account (see username note), optionally add AI providers.
4. Run the first analysis from "Analysis and Clustering"; features unlock as it completes.

## Troubleshooting

```bash
# Pod status (web, worker, redis, postgres)
kubectl get pods -n audiomuse

# Application logs
kubectl logs -n audiomuse deployment/audiomuse-ai-flask -f
kubectl logs -n audiomuse deployment/audiomuse-ai-worker -f

# Health endpoint (from a debug pod)
kubectl run -n audiomuse curl --rm -it --image=curlimages/curl -- curl -s http://audiomuse-ai-flask-service.audiomuse.svc.cluster.local:8000/api/health

# Authentik outpost
kubectl get pods -n authentik | grep audiomuse
```

Analysis is CPU-heavy by design: the worker saturates its CPU limit during a library scan. If analysis is slow, check worker resource limits before assuming it is stuck. On CPUs without AVX2 the image fails to start (upstream requirement); the nodes pass host CPU through, so this should not apply.

## References

- **[AudioMuse-AI Documentation](https://github.com/NeptuneHub/AudioMuse-AI/tree/main/docs)**: Setup, parameters, architecture
- **[GitHub Repository](https://github.com/NeptuneHub/AudioMuse-AI)**: Source code
- **[Helm Chart](https://github.com/NeptuneHub/AudioMuse-AI-helm)**: Upstream chart
