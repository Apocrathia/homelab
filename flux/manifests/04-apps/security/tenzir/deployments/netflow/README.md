# Tenzir v7 netflow

Workload for `netflow`: the HelmRelease on the shared `generic-app`
chart, its ServiceAccount, and the `tenzir-ingest-lb` ingest
LoadBalancer. `replicas: 1` is a contract, not a suggestion: one live
instance per S3 store prefix (the deployment keeps its state there;
two instances on one store is undefined behavior).

## Bootstrap (operator, once per deployment)

1. Create the deployment on platform.tenzir.com (self-hosted flow)
   and note the platform-issued `--id` uuid; replace the placeholder
   in [`helmrelease.yaml`](./helmrelease.yaml).
2. Copy the deployment key into the `tenzir-secrets` 1Password item
   as `netflow-deployment-key`.
3. `tenzir deployment resilience enable` on the deployment (secret
   buffering across platform outages).
4. `tenzir deployment tracker set --branch netflow --auto-deploy true`.

Pipeline content: [`../../config/deployments/netflow/`](../../config/deployments/netflow/).
netflow-ingest (the UDP collector behind tenzir-ingest-lb), netflow-attest-verify (the record_integrity walk), opencti-osint-loader (the deployment-local ocsf-osint context; resources in [`helmrelease.yaml`](./helmrelease.yaml)).
