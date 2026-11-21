# PentAGI

PentAGI is an open-source (MIT) autonomous AI penetration-testing platform:
multi-agent pentester, coder, installer, and assistant roles that plan,
execute, and verify real attack workflows inside docker sandboxes, with
search, scraper, and knowledge-base tooling wired in.

> **Navigation**: [← Back to Security README](../README.md)

## Overview

- One generic-app workload running the official upstream image
  (`vxcontrol/pentagi`, digest-pinned) — no in-pod assembly needed
- Agent sandboxes run on the out-of-cluster Docker daemon on the sandbox
  VM (terraform `terraform/deployments/proxmox/docker-sandbox`, mTLS on
  `docker.services.apocrathia.com:2376`; ansible hardening planned); the
  app Fatals without a reachable daemon, and sandboxes never touch the
  cluster nodes
- CloudNativePG PostgreSQL 17 (`postgres.yaml`, standalone cluster because
  pgvector must be created by a superuser via `postInitApplicationSQL`;
  the CNPG system image ships the extension files) with nightly barman
  backups to the NAS rustfs bucket
- Longhorn volume for `data/` (flow data, files, knowledge uploads); kopia
  snapshots nightly
- Authentik proxy provider fronts the UI (the open-source version has only
  Google/GitHub OAuth, no generic OIDC, so proxy mode is the fit); the app
  keeps its own local accounts
- The update phone-home to update.pentagi.com is disabled
  (`UPDATE_CHECK_INTERVAL=0`)

## Access

- **URL**: `https://pentagi.gateway.services.apocrathia.com` (Authentik
  proxy)
- First login: `admin@pentagi.com` / `admin` (upstream-seeded local admin,
  forced password change) — change it immediately

## Secrets

1Password item `vaults/Secrets/items/pentagi-secrets`:

- `username` / `password` — bootstrap the CNPG cluster (database owner)
- `dsn` — full `DATABASE_URL`:
  `postgres://pentagi:<password>@pentagi-postgres-rw.pentagi.svc.cluster.local:5432/pentagi?sslmode=disable`
- `cookie-signing-salt` (optional but recommended) — cookie signing;
  without it API-token minting is disabled
- `litellm-key` (optional) — the in-cluster LiteLLM gateway's master key;
  wires the OpenAI provider slot to
  `http://litellm.litellm.svc.cluster.local:4000/v1` (see below)
- `anthropic-api-key` / `gemini-api-key` (optional) — direct provider
  fallbacks; leave unset to route everything through LiteLLM (these keys
  are env-only in PentAGI, no web-UI credential editing)

The pod stays pending until the item exists (the DSN key is required).

## Configuration

- **Web UI**: prompts, provider profiles (per-agent model/runtime),
  API tokens, user preferences
- **Env**: DSN, cookie salt, provider keys, docker endpoint, public URL,
  trusted proxies — everything else is upstream default

## LLM models through the LiteLLM gateway

The OpenAI provider slot points at the in-cluster LiteLLM gateway
(`OPEN_AI_SERVER_URL=http://litellm.litellm.svc.cluster.local:4000/v1`,
key `litellm-key` above). Two mechanics matter when picking models:

- The UI's model list is PentAGI's **bundled OpenAI catalog**
  (`backend/pkg/providers/openai/models.yml`, from gpt-6-astra down to
  o1) — it does not query the gateway's live model list, so the UI will
  happily offer names LiteLLM does not know
- Every request sends the exact model string to the gateway, so only
  names LiteLLM has deployments or aliases for actually work. Matching
  the current gateway model list: `gpt-5`, `gpt-5-nano`, `o3-mini`
  (plus `claude-sonnet-4-5` / `claude-4-5-haiku` and the open-weight
  models, usable by setting them as a provider-profile model)

PentAGI's out-of-box per-agent defaults (`gpt-5.4-nano`,
`gpt-5.4-mini`, `gpt-5.6-terra`) are NOT in the gateway's list: either
pick a known model per flow (flow creation lets you choose), or set the
per-agent models in Settings → Providers to a gateway-known name, or add
matching aliases on the LiteLLM side. Anthropic/Gemini direct keys
(above) remain as fallback wiring.

## Limitations / notes

- Published sandbox ports (`DOCKER_PORTS_BASE` 28000+) bind on the sandbox
  VM, not through the gateway; compose-style browser access to
  agent-spawned services needs a follow-up (VM port exposure or
  `DOCKER_NETWORK` tuning)
- The sandbox VM's client certificate is root-equivalent on that daemon
  (anyone holding it can spawn containers there); it lives in the shared
  `vaults/Secrets/items/docker-client-cert` 1Password item, materialized
  per-app as a Secret mounted read-only at `/docker-certs`
  (`docker-client-cert.yaml`). Egress from this namespace to the VM is
  currently unrestricted like the rest of the namespace's egress — an
  egress CiliumNetworkPolicy (app pod → 10.100.1.30:2376 + DNS + CNPG +
  LiteLLM + optional direct providers) is a sensible follow-up hardening
  lap for both sandbox namespaces
- The optional scraper service (`vxcontrol/scraper`) is not deployed; the
  browser tool self-disables without `SCRAPER_*` URLs
- Graphiti/Neo4j knowledge graph and Langfuse/OTel observability stacks
  are not deployed (all optional, off by default)
- **Authorized targets only** — the EULA limits use to systems you own or
  have written permission to test

## Troubleshooting

```bash
# App + sandbox daemon + database
kubectl get pods -n pentagi

# App logs (migrations run at startup; provider warnings are expected
# until keys are set)
kubectl logs -n pentagi deployment/pentagi -f

# Sandbox daemon reachability from the app pod (mTLS round trip; the
# /_ping or /v.../info path should return JSON, not a TLS error)
kubectl exec -n pentagi deploy/pentagi -- \
  wget -qO- --ca-certificate=/docker-certs/ca.pem \
  --client-certificate=/docker-certs/cert.pem \
  --private-key=/docker-certs/key.pem \
  https://docker.services.apocrathia.com:2376/v1.55/_ping

# First flow pulls the kali image on the VM (minutes on first run)

# Health endpoint
kubectl exec -n pentagi deploy/pentagi -- wget -qO- http://localhost:8443/api/v1/info

# Database
kubectl get cluster -n pentagi pentagi-postgres
```

## References

- [Upstream repository](https://github.com/vxcontrol/pentagi) — README
  (install/config), `backend/docs/config.md` (every env var)
- [Docker Hub](https://hub.docker.com/r/vxcontrol/pentagi) — official image
