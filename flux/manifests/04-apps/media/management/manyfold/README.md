# Manyfold

Self-hosted digital asset manager for 3D print files. Indexes the model library on the NAS, renders previews in-browser (STL, 3MF, OBJ, STEP via server-side F3D), and keeps license, creator, and source-link metadata per model.

> **Navigation**: [← Back to Media Management README](../README.md)

## Overview

This deployment includes:

- Manyfold container (Rails + Sidekiq in one image) with PostgreSQL via CNPG
- Valkey for the Sidekiq queue
- Two SMB mounts from the NAS `Library` share: the model library itself and the `.import` intake pen
- Authentik OIDC (native in-app SSO)
- HTTPRoute for external access

## Access

- **URL**: `https://manyfold.gateway.services.apocrathia.com`

## Library wiring

The model files stay on the NAS; Manyfold only indexes them. Two libraries are registered in the web UI after deployment:

- **Main library** at `/libraries`: the curated domain tree (`Games/`, `Firearms/`, `Props/`, `Figures/`, `Tools/`). Its folder structure is the source of truth; Manyfold is the indexed view on top.
- **Intake library** at `/intake`: the library's `.import` pen. Set it as the **default library** so web uploads and URL imports (Thingiverse, Cults3D, MyMiniFactory) drop there for the agent intake pipeline to identify, catalog, and route into the domain tree.

The intake pipeline lives in the library itself (`.agents/context/intake-pipeline.md`). After it routes a drop out of the pen, the matching Manyfold model entry goes missing; delete those stale entries via the UI or API as part of the run.

### Operating rules

- **Never run bulk "organize files."** Manyfold's path template (`{tags}/{modelName}{modelId}`) cannot express the domain tree, and organizing would move models into a tags-based layout, flattening it. Silence the `file_naming` problem category in settings and leave the tree alone.
- **Expect a metadata-flag wall on first scan** (`no_license`, `no_creator`, `no_links`, `no_tags`). Manyfold reads its own database, not the `MODEL.md` cards. Silence those categories or import `INDEX.jsonl` through the REST API.
- **Hold the first scan** until the library restructure punch list is clear; the tree was actively being normalized when this deployment was authored.

## Secrets

Create a 1Password item at `vaults/Secrets/items/manyfold-secrets` with:

- `username`, `password`: PostgreSQL database owner (consumed by CNPG bootstrap and the app)
- `secret-key-base`: Rails session secret (`openssl rand -hex 64`)
- `oidc-client-id`: Authentik OAuth2 client ID (operator-chosen; feeds the tofu-managed provider)
- `oidc-client-secret`: copied from the Authentik provider after creation

## Authentication

Native OIDC against Authentik (`mode: oidc`). The chart creates the provider; the app consumes the credentials above.

- **Issuer**: `https://auth.gateway.services.apocrathia.com/application/o/manyfold/`
- **Redirect URI**: `https://manyfold.gateway.services.apocrathia.com/users/auth/openid_connect/callback`
- `FORCE_OIDC` is intentionally **not** set: upstream bug [#7819](https://github.com/manyfold3d/manyfold/issues/7819) blocks first sign-in on a fresh instance when it is enabled. Keep the local admin account until that is fixed, then set `FORCE_OIDC=true` to disable local logins.

## Nightly scan

`scan-cronjob.yaml` runs a 2am (America/Denver) CronJob that triggers both Manyfold scan types through the app: "scan for new files" (all libraries) followed by "rescan all models" (integrity, problems, datapackage re-parse), plus the orphaned-problem prune the UI path runs. Manyfold has no native scan scheduler or API endpoint, so the job execs a rails runner via a narrowly-scoped ServiceAccount (pods/exec create in this namespace only). Duplicate triggers are safe: the scan uniqueness lock rejects them.

## Troubleshooting

```bash
# Pod status
kubectl get pods -n manyfold

# Application logs
kubectl logs -n manyfold deployment/manyfold -f

# PostgreSQL cluster
kubectl get cluster -n manyfold

# Health check (Rails /up)
kubectl exec -n manyfold deployment/manyfold -- wget -qO- http://127.0.0.1:3214/up

# OIDC discovery (expect HTTP 200)
curl -sS -o /dev/null -w '%{http_code}\n' \
  'https://auth.gateway.services.apocrathia.com/application/o/manyfold/.well-known/openid-configuration'
```

## References

- **[Manyfold](https://manyfold.app)**: documentation
- **[GitHub](https://github.com/manyfold3d/manyfold)**: source, releases, and issues
- **[Docker Hub](https://hub.docker.com/r/manyfold3d/manyfold)**: container image
