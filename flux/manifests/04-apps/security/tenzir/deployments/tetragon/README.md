# Tenzir v7 tetragon

Workload for `tetragon`: the HelmRelease on the shared `generic-app`
chart and its ServiceAccount; the chart's `tetragon` Service exposes
4318 otlp-http. `replicas: 1` is a contract, not a suggestion: one live
instance per S3 store prefix (the deployment keeps its state there;
two instances on one store is undefined behavior).

## Bootstrap (operator, once per deployment)

1. Create the deployment on platform.tenzir.com (self-hosted flow)
   and note the platform-issued `--id` uuid; replace the placeholder
   in [`helmrelease.yaml`](./helmrelease.yaml).
2. Copy the deployment key into the `tenzir-secrets` 1Password item
   as `tetragon-deployment-key`.
3. `tenzir deployment resilience enable` on the deployment (secret
   buffering across platform outages).
4. `tenzir deployment tracker set --branch tetragon --auto-deploy true`.

Pipeline content: [`../../config/deployments/tetragon/`](../../config/deployments/tetragon/).
tetragon-ocsf (the export flood's OCSF mapping + attest), tetragon-ingest-http (the alloy exporter's OTLP listener), tetragon-attest-verify (the record_integrity walk). The deployment exists so the flood's CPU/memory behavior cannot starve the detection plane (the deployment is the isolation unit; resources in [`helmrelease.yaml`](./helmrelease.yaml)).
