# Applications

User-facing applications and workloads deployed in the cluster.

> **Navigation**: [← Back to Flux README](../README.md)

## Overview

Applications are organized by functional category:

- **Artificial Intelligence**: LLM interfaces, agents, MCP servers
- **Design**: Open-source creative design and CAD tools
- **Games**: Steam automation, ROM management
- **Home**: Home automation utilities and monitoring
- **Management**: Administrative tools and dashboards
- **Media**: Servers, Arr stack, download clients
- **Productivity**: Workflow automation, search, notes
- **Security**: Threat-intel platforms, honeypot, TAXII feeds
- **Social**: Community and chat services, field coordination

## Components

### [Demo App](demo-app/README.md)

Baseline `generic-app` deployment with Authentik SSO, Gateway API routing, and SMB storage.

### [Design](design/README.md)

PhotoCraft, VectorCraft, FilmCraft, LightCraft, PdfCraft, EffectCraft, DesignCraft, FigCraft, TextureCraft, MaterialCraft, SoundCraft, CADCraft, Craft Anything, SolidCraft, Klecks, and BenchUp3D — thirteen ArtCraft creative tools, an independent CAD app, a browser painter, and a 3D modeler, all in the browser.

### [Artificial Intelligence](artificial-intelligence/README.md)

LiteLLM, OpenWebUI, kagent, Hermes Agent, MCP servers, and related tooling.

### [Games](games/README.md)

ArchiSteamFarm for card farming, ROMM for retro game management, Moonlight Web for browser game streaming, ES-DE CronJobs (Skyscraper scraping, rom-audit, theme mirroring), and the AMP exporter.

### [Home](home/README.md)

Companion, Mealie, Meshtastic, Terminus, and Uptime Kuma.

### [Management](management/README.md)

JetKVM, kuber-ios, UnPoller, LibreSpeed, the CDN, Fleet device management, and operational scripts.

### [Media](media/README.md)

Jellyfin, the Arr stack, download clients, and browser-based media tools.

### [Productivity](productivity/README.md)

ChangeDetection.io, CryptPad, Excalidraw, Kiwix, n8n, rclone, SearXNG, and Wakapi.

### [Security](security/README.md)

MISP and OpenCTI threat-intel platforms, OpenCanary honeypot, OpenTAXII TAXII 2.1 feeds, Prism OSINT scanning, ARTEX/PentAGI/Strix autonomous pentesting, and Tenzir detection pipelines.

### [Social](social/README.md)

Hypermind, Lemmy, Mumble, TAK, and The Lounge.

## Deployment

Applications deploy via the `generic-app` Helm chart, which handles:

- Authentik SSO integration
- Gateway API routing
- Longhorn/SMB storage
- 1Password secrets
- Security contexts

See [generic-app chart](../../../helm/generic-app/README.md) for details.

## Structure

Each application follows one of two patterns:

**Generic-App Chart (preferred):**

```text
app-name/
├── README.md
├── kustomization.yaml
├── helmrelease.yaml
└── namespace.yaml (optional)
```

**Custom Manifests (legacy):**

```text
app-name/
├── README.md
├── kustomization.yaml
├── namespace.yaml
├── deployment.yaml
├── service.yaml
└── ...
```

## Troubleshooting

```bash
# Check application pods
kubectl get pods -n <app-namespace>

# Check deployment status
kubectl describe deployment <app-name> -n <app-namespace>

# Check application logs
kubectl logs -n <app-namespace> deployment/<app-name>

# Check HTTPRoute status
kubectl describe httproute <route-name> -n <app-namespace>

# Check Authentik outpost
kubectl get pods -n <app-namespace> -l app=outpost
```

## References

- **[Generic-App Chart](../../../helm/generic-app/README.md)** - Reusable Helm chart
- **[Authentik Outpost](https://docs.goauthentik.io/docs/outposts/)** - SSO integration
