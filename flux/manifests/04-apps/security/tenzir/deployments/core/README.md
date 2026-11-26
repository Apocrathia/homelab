# Tenzir v7 core

Workload manifests for `tenzir-v7-core`: the Deployment, its
ServiceAccount, and the `tenzir-node-core` ingest Service (4317
otlp-grpc, 4318 otlp-http, 8080 http-ingest). `replicas: 1` is a
contract: one live instance per S3 store prefix. Runs non-root without
a service-account token. The envelope absorbs the enrichment, intel,
and introspection factory lanes that shared the v6 core node's
detection pod (requests 500m / 2.5 Gi, limits 4 CPU / 10 Gi; tune
after the flip).

## Bootstrap (operator, once)

The `core` deployment already exists; the v6 node-token and the
`main`-branch tracker die with the v6 tree. Re-point the tracker to
the `core` branch (`tenzir deployment tracker set --branch core
--auto-deploy true`) and `tenzir deployment resilience enable`.

Pipeline content: [`../config/lanes/core/`](../config/lanes/core/).

> **Navigation**: [← Back to Tenzir v7 platform deployments README](../README.md)
