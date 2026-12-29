# Authentik

Open-source identity and access management with SSO, policy-based authorization, and GitOps-driven configuration.

> **Navigation**: [← Back to Services README](../README.md)

## Overview

This deployment includes:

- **Single Sign-On**: SAML, OAuth2, OIDC, LDAP integration
- **User Management**: Multi-tenant user directory with policy-based access control
- **Application Integration**: Outpost-based application SSO
- **Blueprints**: the one-shot `state: absent` cleanup companion
  (`blueprints/`, ConfigMap-based)
- **Tiles**: Tofu-managed dashboard tiles (`tiles/`), one workspace per
  tile, adopting the blueprint-created application rows
- **System units**: Tofu-managed authentik-internal state (`system/`:
  the access-tier groups, the default login flow's MFA stages)
- **PostgreSQL**: Primary database for user data and configuration
- **Longhorn**: Persistent storage for database

## Access

- **URL**: `https://auth.gateway.services.apocrathia.com`
- **API**: `https://authentik-server.authentik.svc:9443/api/v3/`

## Configuration

Two lanes:

- **Tofu workspaces**: most authentik objects (providers, applications,
  bindings, internal state) live in per-app `authentik.tf` +
  `crossplane.yaml` pairs: `tiles/`, `system/`, `federation/`, and the
  per-app pairs across the tree
- **Blueprints**: `blueprints/` keeps the one-shot openclaw-cleanup
  companion only (the okta source moved to `federation/okta/`);
  ConfigMaps labeled `authentik_blueprint: "true"` are loaded by the
  `kiwigrid/k8s-sidecar` sidecar and changes auto-apply

See `helmrelease.yaml` for deployment configuration.

### Secrets

Create a 1Password item called `authentik-secrets` with the following fields:

- **Field Label**: `authentik-secret-key` | **Value**: `your-secure-secret-key`
- **Field Label**: `postgres-password` | **Value**: `your-postgres-password`

The 1Password Connect Operator will automatically create a Kubernetes secret with these values.

Okta OAuth source client id/secret live in the `okta-terraform-secrets` 1Password item (the same item the CI okta stack reads); the `federation/okta/` unit consumes them as ProviderConfig-materialized files. Not via this item.

### Application access

Group-level only. Groups are tofu-managed in `system/app-access/`; each
app's own config carries its admins binding:

- **admins**: operator group; an admins binding in each application's own
  config (tofu module or chart)
- **users**: friends group; sharing = a users binding in the app's own
  config, or `authentik.shared: true` for chart-rendered apps (mirrors the
  app's tailnet exposure)
- Chart-rendered apps get their admins binding automatically
- One-off user grants are made in the Authentik UI, not GitOps
- Group membership is also UI-managed; the tofu module never touches it
  (see the membership note in `system/app-access/authentik.tf`)

Default-deny is enforced by the tenant flag `core_default_app_access` (operator-led; superusers get no bypass). The flag is a one-time toggle, not chart config; set it **after** joining the admins group in the UI.

UI (preferred): admin interface → Settings (`/if/admin/#/admin/settings`) → switch **"Allow application access with no policies"** off.

CLI (equivalent):

```bash
kubectl exec -n authentik deploy/authentik-server -- ak set_flag core_default_app_access false
```

## Authentication

Authentik uses self-hosted authentication. The first user created on initial access becomes the admin user.

## Initial Setup

1. Access the web UI at `https://auth.gateway.services.apocrathia.com`
2. Create the first admin user account
3. Configure applications and policies through the admin interface or blueprints

## Backup

PostgreSQL backups via CNPG barman to the RustFS `cnpg` bucket
(`s3://cnpg/authentik`):

- WAL archiving: continuous, zstd-compressed (point-in-time recovery window)
- Base backups: nightly, gzip, immediate checkpoint
- Retention: set in the component (14d)
- Credentials: 1Password item `cnpg-backups-secrets` (bucket-scoped S3 user;
  see `docs/infrastructure/rustfs-bucket-user-creation.md`)

The backup objects render from the shared
[`cnpg-backup` component](../../components/cnpg-backup/).

The Longhorn volume is additionally covered by the kopiur volume-backup pilot
once authentik opts in: barman provides PITR, kopia the disk-level copy.

## Troubleshooting

```bash
# Pod status
kubectl get pods -n authentik

# Server logs
kubectl logs -n authentik deployment/authentik-server -f

# Worker logs
kubectl logs -n authentik deployment/authentik-worker -f

# Check blueprint loading
kubectl logs -n authentik deployment/authentik-server -c sidecar-blueprints

# Verify blueprint ConfigMaps
kubectl get configmaps -n authentik -l authentik_blueprint=true

# Check database connectivity
kubectl get pods -n authentik -l app.kubernetes.io/name=postgresql

# Manual blueprint application (if auto-load fails)
kubectl exec -n authentik authentik-worker-<pod-id> -- python manage.py apply_blueprint /blueprints/<blueprint-name>.yaml
```

## References

- **[Authentik Documentation](https://docs.goauthentik.io/)** - Official documentation
- **[Blueprint System](https://docs.goauthentik.io/docs/customize/blueprints/)** - GitOps configuration guide
- **[OAuth2/OIDC](https://docs.goauthentik.io/docs/providers/oauth2/)** - OAuth2/OIDC provider setup
