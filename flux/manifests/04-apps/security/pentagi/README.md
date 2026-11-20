# PentAGI

PentAGI is an open-source (MIT) autonomous AI penetration-testing platform:
multi-agent pentester, coder, installer, and assistant roles that plan,
execute, and verify real attack workflows inside docker sandboxes, with
search, scraper, and knowledge-base tooling wired in.

> **Navigation**: [← Back to Security README](../README.md)

## Overview

- One generic-app workload running the official upstream image
  (`vxcontrol/pentagi`, digest-pinned) — no in-pod assembly needed
- Agent sandboxes run on a dedicated unprivileged rootless podman daemon
  (`podman.yaml`, Docker-compat API on TCP 2375); the app Fatals without a
  reachable daemon. A CiliumNetworkPolicy pins the unauthenticated 2375
  port to the app pod and kubelet probes
- CloudNativePG PostgreSQL 17 (`postgres.yaml`, standalone cluster because
  pgvector must be created by a superuser via `postInitApplicationSQL`;
  the CNPG system image ships the extension files) with nightly barman
  backups to the NAS rustfs bucket
- Longhorn volume for `data/` (flow data, files, knowledge uploads); kopia
  snapshots nightly. The podman image cache (25Gi PVC) is deliberately not
  backed up — it re-pulls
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

- Published sandbox ports (`DOCKER_PORTS_BASE` 28000+) bind inside the
  podman pod, not through the gateway; compose-style browser access to
  agent-spawned services needs a follow-up (NodePort or `DOCKER_NETWORK`
  tuning)
- The podman daemon keeps `seccompProfile: RuntimeDefault` and grants its
  uid-1000 process three capabilities (SYS_ADMIN + SETUID + SETGID,
  everything else dropped): containerd's default seccomp profile only
  allows the user-namespace syscalls (clone/clone3/unshare/setns/mount)
  for containers with CAP_SYS_ADMIN in their bounding set, and the
  multi-line userns mapping (the image's two subuid ranges around uid 1000) additionally requires the file-capped newuidmap/newgidmap
  helpers — `allowPrivilegeEscalation: true` lets their file caps work
  (NO_NEW_PRIVS neutralizes file caps; caught live on the first merge).
  Still no privileged mode, no host paths, no devices. If
  `podman run --rm alpine true` inside the daemon pod fails after merge,
  see the MR test plan (fallback: revert to the dind shape)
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

# Sandbox daemon (first flow pulls the kali image, minutes on first run)
kubectl logs -n pentagi deployment/pentagi-podman -f

# Verify the nested user namespace actually works (post-merge check from
# the MR test plan; prints "alpine" on success)
kubectl exec -n pentagi deploy/pentagi-podman -c podman -- podman run --rm alpine true

# Health endpoint
kubectl exec -n pentagi deploy/pentagi -- wget -qO- http://localhost:8443/api/v1/info

# Database
kubectl get cluster -n pentagi pentagi-postgres
```

## References

- [Upstream repository](https://github.com/vxcontrol/pentagi) — README
  (install/config), `backend/docs/config.md` (every env var)
- [Docker Hub](https://hub.docker.com/r/vxcontrol/pentagi) — official image
