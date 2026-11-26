# Tenzir v7 netflow

Workload manifests for `tenzir-v7-netflow`: the Deployment, its
ServiceAccount, and the ingest Service (`service-ingest.yaml` on
netflow; `networkpolicy.yaml` additionally on investigations).
`replicas: 1` is a contract, not a suggestion: one live instance per
S3 store prefix (the deployment keeps its state there; two instances
on one store is undefined behavior).

## Bootstrap (operator, once per lane)

1. Create the deployment on platform.tenzir.com (self-hosted flow)
   and note the platform-issued `--id` uuid; replace the placeholder
   in [`deployment.yaml`](./deployment.yaml).
2. Copy the deployment key into the `tenzir-secrets` 1Password item
   as `netflow-deployment-key`.
3. `tenzir deployment resilience enable` on the deployment (secret
   buffering across platform outages).
4. `tenzir deployment tracker set --branch netflow --auto-deploy true`.

Pipeline content: [`../config/lanes/netflow/`](../config/lanes/netflow/).
netflow-ingest (the UDP collector behind tenzir-ingest-lb), netflow-attest-verify (the record_integrity walk), opencti-osint-loader (the lane-local ocsf-osint context). Resources carry the v6 node envelope (2 CPU / 4 Gi limits).
