# Tenzir v7 tetragon

Workload manifests for `tenzir-v7-tetragon`: the Deployment, its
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
   as `tetragon-deployment-key`.
3. `tenzir deployment resilience enable` on the deployment (secret
   buffering across platform outages).
4. `tenzir deployment tracker set --branch tetragon --auto-deploy true`.

Pipeline content: [`../config/lanes/tetragon/`](../config/lanes/tetragon/).
tetragon-ocsf (the export flood's OCSF mapping + attest), tetragon-ingest-http (the alloy exporter's OTLP listener), tetragon-attest-verify (the record_integrity walk). The lane exists so the flood's CPU/memory behavior cannot starve the detection plane (v6 charter, carried into v7: the deployment is the isolation unit). Resources carry the v6 node envelope (4 CPU / 12 Gi limits).
