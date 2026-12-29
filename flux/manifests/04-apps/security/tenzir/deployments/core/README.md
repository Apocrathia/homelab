# Tenzir v7 core

Workload for `core`: the HelmRelease on the shared `generic-app` chart
(image, `tenzir-up` wrapper, args, env, key mount, resources) and its
ServiceAccount; the chart's `core` Service exposes 4317 otlp-grpc,
4318 otlp-http, and 8080 http-ingest. `replicas: 1` is a
contract: one live instance per S3 store prefix. Runs non-root without
a service-account token. The envelope carries the detection plane plus
the enrichment, intel, and introspection factory pipelines (resources
in [`helmrelease.yaml`](./helmrelease.yaml)).

## Bootstrap (operator, once)

The `core` deployment already exists. Re-point the tracker to
the `core` branch (`tenzir deployment tracker set --branch core
--auto-deploy true`) and `tenzir deployment resilience enable`.

Pipeline content: [`../../config/deployments/core/`](../../config/deployments/core/).

> **Navigation**: [← Back to Tenzir v7 platform deployments README](../README.md)
