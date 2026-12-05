# Matrix (Synapse + MAS)

Self-hosted Matrix homeserver: Synapse with authentication fully delegated to Matrix Authentication Service (MAS), which upstreams

> **Navigation**: [← Back to Social README](../README.md)

## Access

| Hostname                                      | Serves                                                                                                                                                                                          | Route                                                         |
| --------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| `matrix.apocrathia.com`                       | server_name host: client API, `/.well-known/matrix/client` (MAS discovery block), `/.well-known/matrix/server` (federation well-known), `/_matrix/federation/*` (federation traffic), `/health` | `httproute.yaml` (compat paths split to MAS, rest to Synapse) |
| `matrix.gateway.services.apocrathia.com`      | MAS OAuth host: login UI, OIDC endpoints, Authentik callback                                                                                                                                    | `httproute.yaml` (dual parentRefs, litellm pattern)           |
| `element.gateway.services.apocrathia.com`     | Element Web SPA (public OIDC client of MAS)                                                                                                                                                     | `httproute.yaml` (wildcard doors, litellm pattern)            |
| `livekit.gateway.services.apocrathia.com`     | LiveKit SFU signaling websocket (MatrixRTC media plane)                                                                                                                                         | `livekit/httproute.yaml` (wildcard doors, litellm pattern)    |
| `livekit-jwt.gateway.services.apocrathia.com` | lk-jwt MatrixRTC authorization service (rtc_foci target; token minting)                                                                                                                         | `lk-jwt/httproute.yaml` (wildcard doors, litellm pattern)     |

## Overview

```mermaid
flowchart LR
    Element[Element Web] --> GW[Cilium Gateway]
    Sable[Sable] --> GW
    ElementX[Element X] --> GW
    GW -->|client API + federation| Synapse[synapse:8008]
    Synapse --> PG[(matrix-postgres<br/>synapse + mas DBs)]
    GW -->|login/refresh| MAS[mas:8080]
    MAS --> Auth[Authentik OIDC<br/>upstream provider]
    Synapse <-. shared-secret .-> MAS
```

Eight pods: `synapse`, `mas`, `element`, `sable`, `livekit`, `lk-jwt`, `livekit-valkey`, `matrix-postgres-1`. MAS is stateless (Postgres holds everything). Synapse `/data` is a Longhorn PVC (kopia nightly); Postgres holds rooms/accounts in `synapse` + `mas` databases of the hand-rolled CNPG Cluster (`postgres.yaml`).

## Authentication

1. Client fetches `https://matrix.apocrathia.com/.well-known/matrix/client` → MSC2965 block points at the MAS issuer.
2. Client follows to `matrix.gateway.services.apocrathia.com`, MAS redirects to the Authentik provider (`.../application/o/matrix/`).
3. Authentik returns `preferred_username` / `name` / `email` claims; MAS provisions the account (localpart = authentik username) and issues Matrix tokens.
4. Synapse introspects MAS tokens via its own shared-secret channel, `password_config` and registration stay off; Synapse enforces the SSO-only lockdown at startup.

Element Web walks the same OIDC chain one hop downstream of Element X: it fetches `/_matrix/client/v1/auth_metadata` (Synapse proxies MAS discovery), then fronts MAS itself as the statically registered public client from `mas-config.yaml` (`client_auth_method: none`), `oidc_static_clients` in `config/element-config.json` carries the matching client id, so no dynamic client registration happens. Its registered redirect URI is the app root plus `?no_universal_links=true` (Element Web builds its callback URL itself; see `BasePlatform.getOAuthCallbackUrl`), and the authorization code returns in the URL fragment. Element Web's token grant and refresh hit the MAS OAuth host, not Authentik; Authentik only sees the MAS session.

The `matrix` Authentik application (admins-only binding, the Matrix access gate; friends arrive via federation, not tailnet SSO) is created by the tofu Workspace from the canonical file pair: `crossplane.yaml` (OnePasswordItem + ProviderConfig + Workspace) and `authentik.tf` (the HCL stack, OAuth2 provider, application, admins binding). `kustomization.yaml` stitches them at kustomize build time: the `matrix-authentik-module` ConfigMap carries the `authentik.tf` bytes and a replacements rule copies them into the Workspace's inline module, byte-identical to the file. Fresh create, no prior tfstate: the first workspace sync builds the whole Authentik stack.

## MatrixRTC (voice/video)

Element Web and Sable calls run on [MatrixRTC](https://github.com/matrix-org/matrix-spec-proposals/blob/main/proposals/4143-matrix-rtc.md) with a LiveKit SFU, wired through Synapse:

- **`livekit`** (`livekit/`): the SFU. Signaling websocket on `livekit.gateway.services.apocrathia.com` (HTTPRoute); media is a single-port UDP mux on 7882, attached to the `livekit-media` UDP listeners on both gateways via the hand-written UDPRoutes in `livekit/udproute.yaml`. The SFU advertises `node_ip: 10.100.1.99` (the main-gateway LB IP) as its only ICE candidate, so LAN clients connect directly with no TURN. Config is rendered from the `matrix-livekit-config` ConfigMap by a render-config init container (synapse pattern; secret bytes substituted from `matrix-rtc-secrets`).
- **`lk-jwt`** (`lk-jwt/`): the [lk-jwt-service](https://github.com/element-hq/lk-jwt-service) application service. Mints LiveKit participant tokens, proxies `/rtc/livekit` on the C-S/S-S API (Synapse delegates via MSC4502/4512 and the registration file), and handles delegated delayed leave (MSC4140, `max_event_delay_duration: 24h`). Advertised to clients as the `rtc_foci` entry in `/.well-known/matrix/client`.
- **`livekit-valkey`** (`valkey.yaml`): ephemeral room-state store for the SFU (terminus pattern, no PVC; `--save ""`).

One replica each: the SFU advertises a single node IP, so a second replica would split UDP sessions across pods Envoy never saw. Room creation is lk-jwt's call (`LIVEKIT_FULL_ACCESS_HOMESERVERS=matrix.apocrathia.com`; federated guests can join, not create).

**Remote-tailnet caveat**: phone-on-LTE clients reach `10.100.1.99:7882` only if the tailnet advertises the `10.100.1.0/24` subnet routes. If calls work on LAN but not LTE, check subnet routes first (the tailnet-gateway `livekit-media` listener is the future-proofing for exactly that path).

Homeserver wiring lives in `config/homeserver.yaml` (`matrix_rtc`, `experimental_features`, `app_service_config_files`, `extra_well_known_client_content`); config edits roll the `synapse` deployment via the `reload-synapse-on-configmap-change` kyverno policy.

## Required 1Password item

`vaults/Secrets/items/matrix-secrets` (see `secret.yaml`) with fields:

| Field                        | Used for                                                                                                  |
| ---------------------------- | --------------------------------------------------------------------------------------------------------- |
| `password`                   | Postgres `synapse` owner password (CNPG initdb + homeserver DB URI)                                       |
| `mas-db-password`            | Postgres `mas` role password (MAS `database.password_file`)                                               |
| `init-mas.sql`               | `CREATE ROLE mas LOGIN PASSWORD '<mas-db-password>'; CREATE DATABASE mas OWNER mas;` (CNPG postInit)      |
| `shared-secret`              | MAS ↔ Synapse API secret (MAS `matrix.secret_file` + Synapse `secret_path`)                              |
| `encryption`                 | 32-byte hex (64 chars) for MAS cookie/db field encryption, never change after first start                 |
| `rsa-key.pem`                | MAS OIDC RS256 signing key (from `mas-cli config generate`)                                               |
| `element-oidc-client-secret` | Authentik OAuth2 client secret for the Element provider, copied from Authentik after first workspace sync |
| `sable-oidc-client-secret`   | Authentik OAuth2 client secret for the Sable provider, copied from Authentik after first workspace sync   |
| `signing-key`                | Synapse ed25519 signing key (PEM), copied to `/data/matrix.apocrathia.com.signing.key` at boot            |

`vaults/Secrets/items/matrix-rtc-secrets` (see `rtc-secrets.yaml`) with fields:

| Field                              | Used for                                                                                         |
| ---------------------------------- | ------------------------------------------------------------------------------------------------ |
| `livekit-api-key`                  | LiveKit API key (shared by lk-jwt `LIVEKIT_KEY`, the livekit `keys:` entry, and webhook signing) |
| `livekit-api-secret`               | LiveKit API secret (lk-jwt `LIVEKIT_SECRET`, livekit `keys:` value)                              |
| `lk-jwt-service-registration.yaml` | Full lk-jwt application-service registration file (shape below)                                  |

Registration file content (Synapse reads it from `app_service_config_files`; `as_token`/`hs_token` are opaque secrets, hex works):

```yaml
id: lk-jwt-service
as_token: "<random, e.g. openssl rand -hex 32>"
hs_token: "<random, e.g. openssl rand -hex 32>"
sender_localpart: _lk_jwt_service
namespaces:
  users:
    - exclusive: false
      regex: ".*"
url: null
io.element.msc4502.scopes:
  ["urn:matrix:client:io.element.msc4502:rooms:is_joined"]
io.element.msc4512.proxy_prefix: rtc/livekit
io.element.msc4512.proxy_url: http://lk-jwt.matrix.svc.cluster.local:8080
```

## Initial setup (operator prep)

1. **1Password item**: create `matrix-secrets` with the fields above. Generate keys once:
   ```bash
   docker run --rm ghcr.io/element-hq/matrix-authentication-service:<tag from helmrelease.yaml> config generate
   # → take matrix.secret (shared-secret), secrets.encryption (encryption), keys (rsa-key.pem)
   docker run --rm ghcr.io/element-hq/synapse:<tag from helmrelease.yaml> generate
   # → take /data/matrix.apocrathia.com.signing.key (signing-key)
   ```
2. **DNS**: nothing to add, `matrix.apocrathia.com` deliberately has no public DNS record, and no per-deploy DNS step remains. The name resolves for tailnet members via the tailnet split-DNS zone plus the CoreDNS static record in `03-services/tailnet-dns` (both shipped in the repo by the sibling MR), and `matrix.gateway.services.apocrathia.com` keeps resolving via the existing split DNS.
3. **Apply** and wait: CNPG bootstrap, both HelmReleases, workspace sync (creates the `matrix` Authentik application + OAuth2 provider, client id `matrix`).
4. **Client secrets**: copy the OAuth2 client secrets from the Authentik UI (`element-oidc-provider` and `sable-oidc-provider`) into the `element-oidc-client-secret` and `sable-oidc-client-secret` fields, then restart the `mas` deployment.
5. **First login = JIT provision**. Promote yourself:
   ```bash
   kubectl exec -n matrix deployment/mas -c mas -- /usr/local/bin/mas-cli manage promote-admin <localpart>
   ```

## Post-deploy validation

- Pods: `matrix-postgres-1`, `deployment/synapse`, `deployment/mas` all Running (synapse stays in Init:ContainersNotReady until the 1Password item exists; that is the fail-fast signal, not a bug).
- Routes: both `httproute` objects `Accepted=True` on every parentRef that exists.
- Cert: `kubectl get certificate -n matrix matrix-apocrathia-com-tls` → `Ready=True`.
- Workspace: `kubectl get workspace -n matrix matrix-authentik` → `Synced=True`, and the `matrix` application appears in Authentik (admins binding only).
- First SSO login JIT-provisions the account; `mas-cli doctor` reports no issues.

## Limitations

- **Postgres has no barman/kopia backup in this slice** (recipe scope): the CNPG cluster ships no `barmanObjectStore` block and the kopia policy only covers the synapse Longhorn volume. Rooms/accounts live in the cluster PVC only. Add a `backup:` block + `scheduled-backup` (tak pattern) before trusting it with real data.
- Element Web is registered in `mas-config.yaml` as a static public client: MAS syncs the clients list into its database on startup, and entries are only removed by `mas-cli config sync --prune` (deleting the entry from the file alone does not remove it).
- Element Web listens on container port 8080 via `ELEMENT_WEB_PORT`: containerd denies the unprivileged uid-101 bind on port 80, while its Service stays on port 80, so the route backendRef is untouched.
- MAS config edits (`config/mas-config.yaml` → `matrix-mas-config` ConfigMap) roll the `mas` deployment automatically via the `reload-mas-on-configmap-change` kyverno policy, no manual restart after `mas-cli config sync`.
- Synapse config edits (`config/homeserver.yaml` → `matrix-synapse-config` ConfigMap) roll the `synapse` deployment automatically via the `reload-synapse-on-configmap-change` kyverno policy; the registration-file Secret is read at startup, so token rotations need a manual `kubectl rollout restart`.

## Troubleshooting

```bash
kubectl get pods -n matrix
kubectl logs -n matrix deployment/synapse -f
kubectl logs -n matrix deployment/mas -f
kubectl get cluster -n matrix matrix-postgres
kubectl get httproute -n matrix   # both routes Accepted=True

# rendered config (placeholders must all be substituted)
kubectl exec -n matrix deployment/synapse -c synapse -- cat /data/homeserver.yaml

# MAS self-checks (config validity + upstream wiring)
kubectl exec -n matrix deployment/mas -c mas -- /usr/local/bin/mas-cli doctor

# Element Web: served config.json must show oidc_static_clients with the
# client id that matches the clients entry in the MAS config ConfigMap
kubectl exec -n matrix deployment/element -c element -- cat /tmp/element-web-config/config.json
```

## Federation

Federation is on: `serve_server_wellknown: true` in `config/homeserver.yaml`, remote servers fetch `/.well-known/matrix/server` on 443 (routed to Synapse by the existing HTTPRoute) and send federation traffic to `matrix.apocrathia.com:443` on the tailnet-gateway door. `federation_domain_whitelist` is deny-by-default: only `matrix.ninefoot3.com` may federate, in both directions. The host resolves for tailnet members via the tailnet split-DNS zone (CoreDNS static record), deliberately no public DNS record. Do not change `server_name` after accounts exist, it is baked into every room membership.

## References

- **[Synapse docs](https://element-hq.github.io/synapse/latest/)** - homeserver config reference
- **[MAS docs](https://element-hq.github.io/matrix-authentication-service/)** - config reference + Authentik SSO sample
- **[Element](https://element.io)** - client apps (Element X discovers MAS via the well-known block)
