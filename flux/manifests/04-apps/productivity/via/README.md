# VIA

Self-hosted [VIA](https://github.com/the-via/app) — the open-source keyboard
configurator for QMK/VIA keyboards: key remapping, macros, lighting, and
layout options, all over WebHID in the browser.

> **Navigation**: [← Back to Productivity README](../README.md)

## Overview

- VIA built from source at deploy time: the init container clones a pinned
  commit of `github.com/the-via/app`, runs the upstream build
  (`npm ci`, `build:kbs`, `tsc`, `vite build`), and writes the static site
  to the Longhorn volume
- nginx serves the result; keyboard definitions are bundled into the build
  (no runtime dependency on usevia.app or any VIA-hosted service)
- Remapping talks to the keyboard directly over WebHID — nothing leaves
  the browser except the optional GitHub Gist sync feature
- Authentik proxy authentication (Productivity category)

## Access

- **External URL**: `https://via.gateway.services.apocrathia.com`
- **Internal Service**: `http://via.via.svc.cluster.local:80`

Requires a Chromium-based browser (WebHID) and HTTPS — both satisfied by
the gateway URL.

## Configuration

The build is pinned by the `VIA_REF` env var in `helmrelease.yaml` (a
commit SHA of `the-via/app`, which publishes no tags or releases).
Renovate tracks it as a github-digest pin against the `main` branch
head and opens an MR when it moves (the `minimumReleaseAge: 1d` policy
delays the bump until the head commit is a day old).

- First deploy / fresh volume: init container builds the site (a few
  minutes for `npm ci` + vite)
- Later restarts: the `.build-ref` guard skips the build when the volume
  already holds the pinned commit's build
- Updates: renovate refreshes the `VIA_REF` commit pin when `main` moves
  (github-digest pin; the per-comment `branch=` token feeds the branch
  name); merging the MR rebuilds on the next rollout

The nginx server block (`nginx.conf`, packaged by the
`configMapGenerator` in `kustomization.yaml`) only adds SPA `try_files`
so client-side routes deep-link correctly.

## Authentication

Authentik proxy provider (terraform-managed by the chart) fronts the app at
the external URL; the dashboard tile lives in the Productivity category.

## Troubleshooting

```bash
# Pod status (first rollout: init 'build-via' runs for a few minutes)
kubectl -n via get pods

# Init container build log
kubectl -n via logs <pod> -c build-via

# Confirm the site is served (expect 200, HTML)
kubectl -n via run curl --rm -it --image=curlimages/curl -- \
  curl -s http://via.via.svc.cluster.local -o /dev/null -w "%{http_code}\n"

# Definitions present? (expect JSON listing vendor product ids)
kubectl -n via run curl --rm -it --image=curlimages/curl -- \
  curl -s http://via.via.svc.cluster.local/definitions/supported_kbs.json | head -c 200
```

If the init container fails: it needs egress to `github.com` and
`registry.npmjs.org`, and ~2 Gi memory for the vite build. If a rebuild is
needed without changing the pin, delete the `.build-ref` marker on the
volume (or delete the PVC) and restart the pod.

## Notes and limits

- VIA supports QMK/VIA keyboards with published definitions; the bundle
  includes 32 Keychron boards (Q, Q Pro, V, K Pro series, S1). Boards
  without a bundled definition can be loaded manually via the Design tab
  (show it in Settings), or by flashing VIA-enabled firmware
- Keychron's Max/HE wireless boards speak their own protocol and only work
  in Keychron's closed Launcher — this deployment does not cover them
- The app's optional Gist save/load calls `api.github.com`; fonts load
  from Google Fonts. Everything else is local

## References

- **[the-via/app](https://github.com/the-via/app)** - Source built here
- **[usevia.app](https://usevia.app/)** - The project's hosted instance
- **[VIA docs](https://caniusevia.com/)** - Supported keyboards and guides
