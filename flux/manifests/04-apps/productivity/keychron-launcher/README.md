# Keychron Launcher

Self-hosted mirror of Keychron's Launcher web app: remap keys, macros, and
flash firmware for Keychron keyboards, without depending on
`launcher.keychron.com` being up or trusted.

> **Navigation**: [← Back to Productivity README](../README.md)

## Overview

- nginx reverse proxy in front of the live `launcher.keychron.com` SPA
- Two `sub_filter` patches make the closed-source bundle accept our hostname
  (brand check + US endpoint config); see `configmap.yaml`
- Key remapping runs client-side over WebHID; product info and firmware
  still come from Keychron's API, which allows cross-origin calls
- Authentik proxy authentication (Productivity category)

## Access

- **External URL**: `https://launcher.gateway.services.apocrathia.com`
- **Internal Service**: `http://keychron-launcher.keychron-launcher.svc.cluster.local:8080`

Requires a Chromium-based browser (WebHID) and HTTPS — both satisfied by the
gateway URL.

## Configuration

Everything lives in `configmap.yaml` (the nginx server block):

- `resolver` + variable `proxy_pass`: re-resolves Keychron's CDN every 5
  minutes, so IP rotation needs no pod restart
- `Accept-Encoding` is stripped upstream so `sub_filter` can rewrite bodies
- Patch 1 adds our hostname to the bundle's `dev_host` allowlist, bypassing
  the brand-domain check (`brand-domain-mismatch`)
- Patch 2 renames the bundle's `launcher.keychron.com` config-map key to our
  hostname, selecting the US API and branding instead of the China fallback
- Google Analytics is stripped from `index.html`

No environment variables, no secrets, no storage.

## Authentication

Authentik proxy provider (terraform-managed by the chart) fronts the app at
the external URL; the dashboard tile lives in the Productivity category.

## Troubleshooting

```bash
# Pod status and logs
kubectl -n keychron-launcher get pods
kubectl -n keychron-launcher logs deployment/keychron-launcher

# Confirm the proxy serves the SPA (expect 200, HTML)
kubectl -n keychron-launcher run curl --rm -it --image=curlimages/curl -- \
  curl -s http://keychron-launcher.keychron-launcher.svc.cluster.local:8080 -o /dev/null -w "%{http_code}\n"

# Verify the patches still match the current bundle (expect 3: one
# dev_host entry plus two renamed config keys; 0 means re-patch)
kubectl -n keychron-launcher exec deploy/keychron-launcher -- sh -c '
  p=$(wget -qO- http://localhost:8080/ | sed -n "s/.*src=\"\([^\"]*main[^\"]*\.js\)\".*/\1/p")
  wget -qO- "http://localhost:8080/$p" | grep -o launcher.gateway.services.apocrathia.com | wc -l
'
```

If the app suddenly shows a "please visit the official launcher" modal or
Chinese product data, Keychron shipped a bundle where the patch needles no
longer match: pull the current `main.<hash>.js` from
`launcher.keychron.com`, find the new `dev_host:[...]` array and endpoint
map, and update the `sub_filter` needles in `configmap.yaml`.

## Notes and limits

- The SPA itself is closed source; only the shell is mirrored here, and it
  is fetched live, so asset-hash rotation needs no action
- API (`/vapi/`), keyboard definitions, and firmware binaries are fetched
  by the browser directly from `launcher.keychron.com`, which sends
  permissive CORS headers (`Access-Control-Allow-Origin` reflects any
  origin) — that is what makes this deployment possible at all
- The bundle's AI-assist features call `erpapik.keychron.cn`; the Google
  Analytics loader is stripped, everything else runs as upstream ships it
- Web Max/HE boards and mice only work in the official Launcher; this
  mirror serves whatever the official app serves

## References

- **[Keychron Launcher](https://launcher.keychron.com/)** - The app this deployment fronts
- **[Keychron on GitHub](https://github.com/Keychron)** - Firmware sources (the Launcher web app itself is not published)
