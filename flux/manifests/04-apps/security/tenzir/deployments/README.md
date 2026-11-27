# Tenzir v7 platform deployments

Kustomization `tenzir-v7-platform` aggregating the platform's workload
manifests. Four deployments in the `homelab` workspace on
platform.tenzir.com, one pod each (`replicas: 1` is a contract: one
live instance per S3 store prefix, `s3://tenzir/deployments/<name>`;
the chart's Recreate rollout strategy honors it — a RollingUpdate
surge would briefly run two pods on one store):

| Deployment                           | Pod              | Branch           | Carries                                                                                                                                         |
| ------------------------------------ | ---------------- | ---------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| [core/](./core/)                     | `core`           | `core`           | the detection plane (k8s-audit, authentik, fleet osquery, trivy, sigma) plus the enrichment / intel / introspection factory pipelines merged in |
| [tetragon/](./tetragon/)             | `tetragon`       | `tetragon`       | the tetragon export flood                                                                                                                       |
| [netflow/](./netflow/)               | `netflow`        | `netflow`        | the UDP NetFlow collector                                                                                                                       |
| [investigations/](./investigations/) | `investigations` | `investigations` | the agent-written case/evidence plane                                                                                                           |

Each deployment dir holds one HelmRelease on the shared
[`generic-app`](../../../../../../helm/generic-app/README.md) chart (the
house pattern: image, `tenzir-up` wrapper command and args, AWS env
from `tenzir-secrets`, the deployment-key secret mount, resources,
preferred pod anti-affinity) plus the kustomize objects the chart
cannot express:

- `serviceaccount.yaml` — the deployment's SA, bound to the rendered
  pod by a Flux `postRenderers` kustomize patch (the chart has no SA
  support; fleet set the precedent).
- `service.yaml` — the sender-facing ingest Service keeping the v6
  name (`tenzir-node-core`, `tenzir-node-tetragon`,
  `tenzir-node-investigations`): the chart names its Service after
  `app.name`, so the v6 identity stays a kustomize object selecting
  the generic-app pod labels (`app: <name>`). The chart's own
  ClusterIP Service (`<name>`) rides along as an in-cluster alias
  with the same ports.
- `service-ingest.yaml` (netflow) — the `tenzir-ingest-lb`
  LoadBalancer on the shared ingest pool IP; the chart's
  loadbalancer block is a different mechanism (L2 announce + /32
  pool), so the pool-IP sharing scheme stays a kustomize object.
- `networkpolicy.yaml` (investigations) — the agent-namespace ingress
  wall; generic-app has no NetworkPolicy template.

The deployment is the isolation unit in v7: no per-pipeline subprocess
walls or restart-on-error exist inside one deployment, so the flood and
blast-radius splits stay as pod walls. The enrichment, intel, and
introspection nodes folded into core (low-frequency factory
pipelines); the v6 `nodes/` tree, its HelmReleases, and the v6
`packages/` + `detections/` trees are all gone.

Senders keep their v6 Service names (`tenzir-node-core`,
`tenzir-node-tetragon`, `tenzir-node-investigations`, the netflow
`tenzir-ingest-lb` pool IP): only the selectors retarget to the
generic-app pod labels, so nothing outside this subtree changes at the
flip.

## Bootstrap (operator, once)

One workspace API key drives the whole bootstrap (Settings -> API keys
or `tenzir platform api-key create`; same permissions as the CLI, so
it can create deployments, mint keys, and set trackers). The runtime
credential stays per-deployment by platform design — a deployment's
key is its identity; there is no shared deployment key — but one API
key plus one pass produces all four.

1. Create the four deployments (app: Deployments -> New deployment ->
   Self-hosted; CLI: `tenzir deployment create <name>`; API:
   `POST .../deployments`). Replace each deployment's placeholder
   `--id` in its `helmrelease.yaml` with the platform-issued uuid.
2. Mint each deployment's key (`tenzir deployment rotate-key` or the
   REST `rotate-key` / `key-link` endpoints) and stage it into the
   `tenzir-secrets` 1Password item as `<name>-deployment-key`.
3. `tenzir deployment resilience enable` on each (secret buffering
   across platform outages).
4. Bootstrap the four config branches (`core`, `tetragon`, `netflow`,
   `investigations`) and set each deployment's tracker:
   `tenzir deployment tracker set --branch <name> --auto-deploy true`.
5. Set the pipeline-facing secrets as platform-managed secrets on the
   `homelab` workspace (`tenzir secret set`): `clickhouse-password`,
   `authentik-events-token`, `opencti-taxii-token`, `fleetdm-token`,
   `investigations-writer-password`, `investigations-reader-password`.

## What goes dark without the metrics/diagnostics pipelines

The 19 v6 metrics and diagnostics pipelines have no v7 operator (the
v6 `metrics "pipeline"` and `diagnostics` sources do not exist in v7;
telemetry flows to the platform, not to a local stream). Until a
platform-API bridge lands, these stay dark: the Grafana _Node
Pipelines_ dashboard's `tenzir_pipeline_*` and `tenzir_sigma_*` Mimir
series, the Loki `job=tenzir-diagnostics` stream, and the
`tenzir_attest_skipped_orphans` pushes from the verify walks (the
metric legs ride `to_prometheus`, which still exists — only the
pipeline/sigma metrics sources are gone). Pipeline state and
diagnostics are visible in the platform UI in the meantime.

Also dead by design: the geo-open-loader pipelines (the v7 `geoip`
context self-loads from the declared URL; see
[`config/deployments/*/contexts/geo-open.yaml`](../config/deployments/core/contexts/geo-open.yaml))
and the investigations node's web-api port 5160 (the node REST API has
no v7 equivalent; the investigator agent's read path is the Grafana
datasource-query lane — see the investigator agent's README).

> **Navigation**: [← Back to Tenzir README](../README.md)
