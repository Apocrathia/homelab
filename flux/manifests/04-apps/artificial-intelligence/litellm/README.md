# LiteLLM

Unified proxy for 100+ LLM providers behind a single OpenAI-compatible API.

> **Navigation**: [← Back to AI Applications README](../README.md)

## Overview

This deployment includes:

- Universal LLM proxy supporting 100+ providers with OpenAI-compatible API
- PostgreSQL database for model configurations and usage tracking
- Valkey for exact response caching (Redis protocol; `REDIS_HOST=litellm-valkey`)
- Master key-based API access control
- Chart-native HPA autoscaling (CPU-based; bounds set in `helmrelease.yaml`)

## Configuration

### Model config split

Model deployments (provider wildcards + explicit groups), router fallbacks, the SearXNG search tool, and the kagent A2A agents are tofu-managed: `litellm.tf` is the HCL source of truth, applied by the `litellm-core` provider-opentofu Workspace (`crossplane.yaml`) into the proxy database (Admin UI shows a database badge). `litellm.yml` keeps the config-file stragglers the TF provider cannot express (embeddings, `glm-5.3-prime`'s `model_info` fields, agents with `static_headers`) plus the Prime lane (`prime/*` wildcard + the `glm-5.3-prime` straggler; nested `os.environ/` refs only expand on the config-file path, and the catalog self-lists via `check_provider_endpoint` discovery).

### 1Password Secrets

Create a 1Password item:

**litellm-secrets** (`vaults/Secrets/items/litellm-secrets`)

- `master-key`: Master key for API access control
- `username`: Database and UI username (shared)
- `password`: Database and UI password (shared)
- `model-config`: YAML array containing the model_list configuration
- `ollama-api-base`: Ollama API base URL for local LLM integration
- `prime-api-key`: Prime Inference API key for cloud model routes
- `prime-team-id`: Prime team ID for `X-Prime-Team-ID` billing header
- `redis-password`: Shared password for Valkey (`litellm-valkey`) and LiteLLM `REDIS_PASSWORD`
- `oidc-client-id`: Authentik OIDC provider Client ID (from the provider-opentofu Workspace's provider)
- `oidc-client-secret`: Authentik OIDC provider Client Secret
- `hermes-a2a-authorization`: Full `Bearer <token>` Authorization header value for Hermes Agent inbound A2A (same token as `hermes-agent-secrets`/`a2a-bearer-token`)
- `prime-a2a-authorization`: Full `Bearer <token>` Authorization header value for Prime Agent inbound A2A (same token as `prime-agent-secrets`/`a2a-webhook-token`)
- `gitlab-mcp-pat`: Fine-grained GitLab PAT (MCP tool resource + Execute permission) for the official GitLab MCP server behind `mcp_servers.gitlab` (kagent consumes it via the `/mcp/gitlab` gateway route; classic PATs get 403 insufficient_scope)
- `scim-token`: LiteLLM virtual key (Admin UI, alias "SCIM Access Token") that Authentik's SCIM provider sends as its static bearer token against `/scim/v2`
- `litellm-license`: LiteLLM Enterprise license key (`LITELLM_LICENSE`); SCIM is enterprise-gated and 403s without it

### Storage

- **Database Storage**: CloudNativePG PostgreSQL cluster for model configurations
- **Cache**: Valkey (`litellm-valkey`), in-memory only, no PVC; LRU eviction
- **Configuration Volume**: Model configuration mounted from ConfigMap (`litellm.yml`)

### Access

- **External URL**: `https://ai.gateway.services.apocrathia.com`
- **Internal Service**: `http://litellm.litellm.svc.cluster.local:4000`
- **MCP session-affinity Service**: `http://litellm-mcp.litellm.svc.cluster.local:4000`
  (`mcp-affinity-service.yaml`; `sessionAffinity: ClientIP` over the same
  broker pods). LiteLLM keeps MCP session state in per-worker memory and
  strips unknown session ids on worker hop, which kagent's strict MCP client
  rejects; session-capable clients (kagent's RemoteMCPServers and the
  WorkerPool harness pods) must use this Service instead of the round-robin
  one. Tolerant clients (hermes on the `/mcp` aggregate) can stay on either.
- **Tailnet (shared)**: dual-parented on `tailnet-gateway` in
  `httproute.yaml`; app access is the Authentik `users` group (friends)
  plus `admins` via the policy bindings.

## Authentication

Admin UI uses native LiteLLM SSO (OIDC) with Authentik as the IdP. Traffic is routed directly to LiteLLM via HTTPRoute; no Authentik proxy. API access uses the master key. Username/password remain for fallback login at `/fallback/login`. The provider-opentofu Workspace (`crossplane.yaml` + `authentik.tf`, the canonical file pair) owns the OIDC provider and the launchpad entry; copy the OIDC provider Client ID and Client Secret from Authentik into the 1Password item once (the Workspace reads the live client_id from the same `litellm-secrets` item).

### SCIM provisioning (Authentik → LiteLLM)

Authentik pushes users and groups into LiteLLM over SCIM 2.0: `authentik.tf` declares `authentik_provider_scim` (static-token auth) attached as a backchannel provider on the LiteLLM application. The `scim-token` key is proxy-admin-owned with no route lock — locking it to `/scim/v2` routes at mint time (Admin UI) is recommended hardening. Tenant URL is `https://ai.gateway.services.apocrathia.com/scim/v2`; the bearer token is the `scim-token` virtual key, read by the tofu Workspace from the same `litellm-secrets` item. Sync scope is the `admins` and `users` groups (`group_filters`); authentik groups land as LiteLLM teams, and users outside the application's policy bindings are not synced. SCIM is a LiteLLM Enterprise feature: `/scim/v2` stays 403 until a valid `litellm-license` rides `LITELLM_LICENSE`. If the license lapses, pushes fail but provisioned users/teams remain.

## Security Considerations

- **API Key Management**: All model API keys stored securely in 1Password
- **Master Key Access**: Single master key controls API access
- **Database Security**: PostgreSQL credentials managed through 1Password
- **Network Policies**: Cilium NetworkPolicy for traffic control
- **Prompt secret masking**: two `pre_call` / `default_on` guardrails in
  `litellm.yml`. `secret-mask` (`litellm_content_filter`) redacts
  credential-shaped strings. `hide-secrets` runs detect-secrets
  keyword/format detectors on the same traffic.

## Troubleshooting

### Common Issues

1. **Database Connection Issues**

```bash
 # Check PostgreSQL cluster status
 kubectl -n litellm get cluster litellm-postgres

 # Verify database connectivity
 kubectl -n litellm exec -it litellm-postgres-1 -- psql -U litellm -d litellm -c "SELECT version();"
```

2. **Model Configuration Issues**

```bash
 # Check model config secret
 kubectl -n litellm get secret litellm-secrets -o yaml

 # View LiteLLM logs
 kubectl -n litellm logs -l app.kubernetes.io/name=litellm
```

### Health Checks

```bash
# Overall status
kubectl -n litellm get pods,svc,pvc

# LiteLLM application status
kubectl -n litellm get pods -l app.kubernetes.io/name=litellm

# PostgreSQL cluster status
kubectl get cluster litellm-postgres -n litellm -o wide

# Valkey cache
kubectl get pods,svc -n litellm -l app=litellm-valkey
```

## References

- **[LiteLLM Official Documentation](https://docs.litellm.ai)** - Primary documentation source
- **[LiteLLM Admin UI SSO](https://docs.litellm.ai/docs/proxy/admin_ui_sso)** - SSO setup (Generic OIDC)
- **[LiteLLM GitHub Repository](https://github.com/BerriAI/litellm)** - Source code and issues
- **[MLflow Integration](https://docs.litellm.ai/docs/observability/mlflow)** - Observability setup
