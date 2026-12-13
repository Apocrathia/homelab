# ScopeSentry

Attack-surface management scanner: asset discovery, subdomain enumeration, port scanning, directory scanning, vulnerability scanning, subdomain takeover checks, crawling, and page monitoring, with multi-node scan workers and an asset-driven web UI.

> **Navigation**: [← Back to Security README](../README.md)

## Overview

This deployment includes:

- Server (API + SPA) with Authentik proxy SSO in front; no HTTPRoute (the outpost owns routing)
- Scan node (`homelab-scan-1`) as a plain pod pulling tasks from the queue - upstream's host networking is deliberately not used
- MongoDB (the datastore: findings, tasks, users, app config) and password-protected Redis (task queue), both Longhorn-backed
- Upstream ships no Helm chart, so all four components run the upstream images under `generic-app`, mirroring the official single-host compose file

## Access

- **URL**: `https://scopesentry.gateway.services.apocrathia.com`

## Configuration

Environment-first (the names `internal/config/config.go` reads); the web UI holds everything else - modules, targets, nodes, notifications. Tunables live in the manifests: see `helmrelease.yaml` (server), `mongodb.yaml`, `redis.yaml`, and `scan.yaml`.

First boot seeds the admin account: username `ScopeSentry`, password printed to the server pod log and written to `/opt/ScopeSentry/PASSWORD` in the server pod's ephemeral filesystem. The account lives in Mongo, so it survives pod recreation; the log line and file are first-boot only. Change the password after the first login.

### Secrets

**Before applying**, create the 1Password item `vaults/Secrets/items/scopesentry-secrets` with fields:

- `mongodb-username`, `mongodb-password`: Mongo root credentials, shared by the server, the scan node, and the `MONGO_INITDB_ROOT_*` bootstrap
- `redis-password`: the `--requirepass` value for Redis, read by the server, the scan node, and the probes

## Authentication

The app has local accounts only (no OIDC upstream), so Authentik runs a proxy provider: SSO gates the network path, and the app's own login sits behind it. Use the seeded admin account for the first login, then manage users in the app.

## Initial Setup

1. Wait for all four workloads to settle; the server crash-loops until Mongo and Redis pass their probes on a cold install, then boots
2. Read the admin password: `kubectl logs -n scopesentry deploy/scopesentry | grep -A1 "User/Password"` (first boot only)
3. Log in, change the admin password, then configure targets and modules in the UI
4. The scan node appears in the UI node list as `homelab-scan-1` once it registers

## Troubleshooting

```bash
# Pod status
kubectl get pods -n scopesentry

# Server logs (first-boot admin password prints here)
kubectl logs -n scopesentry deploy/scopesentry -f

# Scan node logs
kubectl logs -n scopesentry deploy/scopesentry-scan -f

# Check the authentik outpost
kubectl get pods -n authentik | grep scopesentry
```

Pod restarts regenerate `PLUGINKEY` and `config.yaml` in the server's container filesystem (upstream writes them next to the binary); database state and the three Longhorn volumes persist. A new plugin key invalidates previously installed server-side plugins - reinstall them after a pod recreation if that matters.

## Artex integration

[Artex](../artex/) (v0.7.1+) pulls ScopeSentry assets through its Asset Sync
page, which talks to ScopeSentry's built-in MCP endpoint (http transport,
`X-API-Key` header). No manifest changes needed:

1. Create an API key in the ScopeSentry web UI (API Key page); the `ssk_...`
   value is shown once
2. Artex → Asset Sync: ScopeSentry address
   `http://scopesentry.scopesentry.svc.cluster.local/mcp`, paste the key
3. Pick targets and asset types by project or task; rows merge into Artex's
   company asset graph

The `/mcp` endpoint is served by the app itself (v1.9.4
`internal/mcp/register.go`) and authenticates with `X-API-Key` or
`Authorization: Bearer`, so the cluster-internal service URL works directly -
Authentik only fronts the browser UI. Nothing separates the two namespaces
(no NetworkPolicy in `scopesentry`, unrestricted egress in `artex`).

### LiteLLM MCP gateway route

The same endpoint is also hosted by the LiteLLM MCP gateway (gitlab-mcp
pattern): `litellm.yml` `mcp_servers.scopesentry` with a gateway-held
`ssk_` key (`litellm-secrets` field `scopesentry-api-key` ->
`envVars.SCOPESENTRY_API_KEY`).

- Clients authenticate to the route
  `http://litellm-mcp.litellm.svc.cluster.local:4000/mcp/scopesentry` with
  the LiteLLM fleet key (`Authorization: Bearer ...`; use the
  `litellm-mcp` session-affinity Service, not plain litellm - LiteLLM holds
  MCP session state per worker)
- Artex agent-side MCP rows (System → MCP) work through this route; the
  **Asset Sync page must stay on the direct service URL** above - it
  hardcodes `X-API-Key`, which the LiteLLM route rejects (Bearer only)
- kagent agents: add a `RemoteMCPServer`
  (`api.kagent.dev/v1alpha3`, `protocol: STREAMABLE_HTTP`) pointing at the
  route with `headersFrom` `kagent-secrets/litellm-mcp-authorization`,
  same shape as `agents/git/remotemcpserver.yaml` `gitlab-mcp`

Operator setup: create the API key in the ScopeSentry web UI (API Key page,
`ssk_...` shown once) and add it as `scopesentry-api-key` on the
`litellm-secrets` vault item.

## References

- [Autumn-27/ScopeSentry](https://github.com/Autumn-27/ScopeSentry) - server source, issues
- [ScopeSentry-Scan](https://github.com/Autumn-27/ScopeSentry-Scan) - scan node source
- [single-host-deployment.yml](https://github.com/Autumn-27/ScopeSentry/blob/main/single-host-deployment.yml) - the compose file this deployment mirrors
