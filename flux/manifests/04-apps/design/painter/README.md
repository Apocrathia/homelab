# Painter

> **Navigation**: [← Design Apps](../README.md)

## Overview

Miniature-painting toolkit from our own `Apocrathia/painter` repo: color match and mix against a ~4,600-paint catalog, gradients, RYB theory, per-model schemes, inventory with CSV import/export, and shopping lists. Single static Rust binary with the frontend, catalog, and migrations embedded; SQLite on Longhorn for state.

**URL:** `https://painter.gateway.services.apocrathia.com`

## Configuration

None at deploy time. The image sets its own bind (`0.0.0.0:8000`) and database (`/data/painter.db`); the app has no settings beyond what lives in the web UI. Migrations and catalog seeding run on startup.

### Data

SQLite database on a Longhorn volume (`data`, mounted at `/data`). Back up via Longhorn snapshots or restore the file directly; there is no server-side state anywhere else.

## Authentication

Authentik proxy. The app itself is unauthenticated by design — single user behind the outpost, same as the rest of the design apps.

## Troubleshooting

```bash
kubectl get pods -n painter
kubectl logs -n painter deployment/painter -f
# migrations + seeding happen before the listener opens; if the pod
# restarts, check the first log lines, not just the probe status
```

## References

- **[GitLab](https://gitlab.com/Apocrathia/painter)** - Source code, releases, and issues
