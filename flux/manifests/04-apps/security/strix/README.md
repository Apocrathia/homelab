# Strix

Self-hosted autonomous AI pentesting: LLM-driven agents run a full recon and
attack toolkit inside a Kali-based sandbox, validate findings with working
proofs-of-concept, and write reports to disk.

> **Navigation**: [← Back to Security README](../README.md)

## Overview

- The OSS distribution is a pip package (`strix-agent`), not an image: an
  init container installs the CLI into a Longhorn-backed venv (artex
  runtime-assembly pattern) and the main container runs a small wrapper that
  serves the built-in web viewer of the latest run (before the first scan
  it serves the SPA with the viewer's empty-state response on `/api/run`)
- Scans run inside sandbox containers
  (`ghcr.io/usestrix/strix-sandbox`, upstream's official image) spawned
  through the Docker API of the out-of-cluster sandbox VM
  (terraform `terraform/deployments/proxmox/docker-sandbox`, mTLS on
  `docker.services.apocrathia.com:2376`, ansible hardening planned), so
  sandboxes never touch the cluster nodes — the in-cluster rootless podman
  daemon this deployment first shipped could not give sandbox containers
  real networking (pasta needs `/dev/net/tun`, unavailable to unprivileged
  pods), which is what motivated the VM
- The sandbox image is deliberately not pinned in the manifests: the pinned
  `strix-agent` version carries its own compatible default (1.3.0 for
  1.7.0) and pulls it into the daemon on first scan
- No database: every run is a directory under `strix_runs/` (`run.json` +
  `events.jsonl` + transcripts) on the durable `data` volume
- Longhorn volumes for `runtime/` (venv, rebuildable) and `data/` (runs,
  kopia-backed)
- Authentik proxy fronts the viewer (the OSS version has no OIDC/SSO —
  local token auth only); telemetry (PostHog/Scarf/OTEL) is off via
  `STRIX_TELEMETRY=0`, and the viewer's email-verification relay to
  app.strix.ai is never used

## Running scans

Scans are CLI-first: exec into the app pod and point strix at a target
(`cd /data` is unnecessary — the wrapper symlinks `/strix_runs` to the
durable volume, and `HOME` is already `/data`):

```bash
kubectl exec -n strix deploy/strix -c strix -- strix --target https://example.com
```

First scan pulls the ~4 GB sandbox image onto the VM (10-15 min); later
scans start immediately. Results land under `/data/strix_runs/`.

The web viewer follows the newest run automatically; it restarts (with a
new session token) whenever a newer run appears:

```bash
kubectl logs -n strix deploy/strix -c strix | grep 'http://'
```

Open the printed tokened URL through the Authentik-fronted host. Steering a
live scan needs the in-process TUI (interactive exec session), not the
standalone viewer — the web dashboard is read-only.

## Secrets

1Password item `vaults/Secrets/items/strix-secrets` (see `helmrelease.yaml`)
with two fields:

- `llm` — `STRIX_LLM` model string (e.g. `openrouter/z-ai/glm-5.3`;
  any LiteLLM-supported provider id)
- `llm-api-key` — `LLM_API_KEY`, the provider key

The pod stays pending until the item exists. An interactive
`strix config` inside the pod would write `~/.strix/cli-config.json`
(plaintext on the data volume) — prefer the env vars.

## The sandbox VM daemon

Scans spawn through the Docker API of the out-of-cluster sandbox VM
(`docker.services.apocrathia.com:2376`, mTLS; built by terraform in
`terraform/deployments/proxmox/docker-sandbox`, ansible hardening
planned). The strix client (`connect_docker()` → docker-py's `from_env`)
reads `DOCKER_HOST`, `DOCKER_TLS_VERIFY`, and `DOCKER_CERT_PATH` from the
environment; the client certificate materializes from the shared
`vaults/Secrets/items/docker-client-cert` 1Password item via the
`docker-client-cert.yaml` OnePasswordItem and mounts read-only at
`/docker-certs` (`ca.pem` / `cert.pem` / `key.pem` — docker-py requires
exactly those names).

The VM replaces the in-cluster rootless podman daemon: that shape kept
sandboxes off the cluster nodes but could not give them real networking —
pasta/slirp4netns need `/dev/net/tun`, which unprivileged pods cannot
have (the device is not in the runtime allowlist and `CAP_MKNOD` cannot
create it), so sandbox containers had no usable egress. On the VM the
daemon is rootful with normal bridge networking.

## Security notes

- The sandbox VM's client certificate is root-equivalent on that daemon
  (anyone holding it can spawn containers there); it lives in 1Password
  (`docker-client-cert`) and mounts read-only into the app pod. The VM
  daemon itself is hardened separately (ansible lap planned)
- Egress from this namespace to the VM is currently unrestricted like the
  rest of the namespace's egress — an egress CiliumNetworkPolicy
  (app pod → 10.100.1.30:2376 + DNS + the LLM route) is a sensible
  follow-up hardening lap for both sandbox namespaces
- Egress from this namespace is deliberately unrestricted — scanning
  arbitrary in-scope targets is the application's function
- **Authorized targets only.** Apache-2.0, but running offensive tooling
  against systems you do not own or have written permission to test is on
  you
- `data/` loss = all run history; the volume is in the kopia backup set
  (`runtime/` is not — it rebuilds from the pip pin)

## Troubleshooting

```bash
# App pod (init installs the venv on first boot, then serves the viewer)
kubectl get pods -n strix
kubectl logs -n strix deploy/strix -c fetch-strix
kubectl logs -n strix deploy/strix -c strix -f

# Sandbox daemon reachability from the app pod (mTLS round trip); the
# venv python, not the base image's (no docker module there)
kubectl exec -n strix deploy/strix -c strix -- \
  /rt/venv/bin/python -c "import docker; c = docker.from_env(); print(c.version())"

# Viewer session URL
kubectl logs -n strix deploy/strix -c strix | grep 'http://'

# Authentik outpost
kubectl get pods -n authentik | grep strix
```

If the app cannot reach the daemon, check the client cert Secret exists
(`kubectl get secret -n strix strix-docker-client-cert`) — the 1Password
item is a pre-merge dependency — and that the VM is up (its first boot
takes a few minutes for the image download + docker-ce install).
