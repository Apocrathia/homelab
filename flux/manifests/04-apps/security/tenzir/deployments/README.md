# Tenzir v7 platform deployments

Kustomization `tenzir-v7-platform` aggregating the platform's workload
manifests. Four deployments in the `homelab` workspace on
platform.tenzir.com, one pod each (`replicas: 1` is a contract: one
live instance per S3 store prefix, `s3://tenzir/deployments/<lane>`):

| Deployment                           | Pod                        | Branch           | Carries                                                                                                                                     |
| ------------------------------------ | -------------------------- | ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| [core/](./core/)                     | `tenzir-v7-core`           | `core`           | the detection plane (k8s-audit, authentik, fleet osquery, trivy, sigma) plus the enrichment / intel / introspection factory lanes merged in |
| [tetragon/](./tetragon/)             | `tenzir-v7-tetragon`       | `tetragon`       | the tetragon export flood                                                                                                                   |
| [netflow/](./netflow/)               | `tenzir-v7-netflow`        | `netflow`        | the UDP NetFlow collector                                                                                                                   |
| [investigations/](./investigations/) | `tenzir-v7-investigations` | `investigations` | the agent-written case/evidence plane                                                                                                       |

The deployment is the isolation unit in v7: no per-pipeline subprocess
walls or restart-on-error exist inside one deployment, so the flood and
blast-radius splits stay as pod walls. The enrichment, intel, and
introspection nodes folded into core (low-frequency factory lanes); the
v6 `nodes/` tree and its HelmReleases are gone.

Senders keep their v6 Service names (`tenzir-node-core`,
`tenzir-node-tetragon`, `tenzir-node-investigations`, the netflow
`tenzir-ingest-lb` pool IP): only the selectors retarget to the v7 pod
labels, so nothing outside this subtree changes at the flip.

## Bootstrap (operator, once)

1. Create the four deployments on platform.tenzir.com (self-hosted
   flow); replace each lane's placeholder `--id` in its
   `deployment.yaml` with the platform-issued uuid.
2. Copy each deployment key into the `tenzir-secrets` 1Password item
   as `<lane>-deployment-key`.
3. `tenzir deployment resilience enable` on each (secret buffering
   across platform outages).
4. Bootstrap the four config branches (`core`, `tetragon`, `netflow`,
   `investigations`) and set each deployment's tracker:
   `tenzir deployment tracker set --branch <lane> --auto-deploy true`.
5. Set the pipeline-facing secrets as platform-managed secrets on the
   `homelab` workspace (`tenzir secret set`): `clickhouse-password`,
   `authentik-events-token`, `opencti-taxii-token`, `fleetdm-token`,
   `investigations-writer-password`, `investigations-reader-password`.

## What goes dark without the metrics/diagnostics lanes

The 19 v6 metrics and diagnostics pipelines have no v7 operator (the
v6 `metrics "pipeline"` and `diagnostics` sources do not exist in v7;
telemetry flows to the platform, not to a local stream). Until a
platform-API bridge lands, these stay dark: the Grafana _Node
Pipelines_ dashboard's `tenzir_pipeline_*` and `tenzir_sigma_*` Mimir
series, the Loki `job=tenzir-diagnostics` lane, and the
`tenzir_attest_skipped_orphans` pushes from the verify walks (the
metric legs ride `to_prometheus`, which still exists — only the
pipeline/sigma metrics sources are gone). Pipeline state and
diagnostics are visible in the platform UI in the meantime.

Also dead by design: the geo-open-loader pipelines (the v7 `geoip`
context self-loads from the declared URL; see
[`config/lanes/*/contexts/geo-open.yaml`](../config/lanes/core/contexts/geo-open.yaml))
and the investigations node's web-api port 5160 (the node REST API has
no v7 equivalent; the investigator agent's read lane needs a redesign
through the platform — operator decision pending).

> **Navigation**: [← Back to Tenzir README](../README.md)
