# Tenzir v7 investigations

Workload manifests for `tenzir-v7-investigations`: the Deployment, its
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
   as `investigations-deployment-key`.
3. `tenzir deployment resilience enable` on the deployment (secret
   buffering across platform outages).
4. `tenzir deployment tracker set --branch investigations --auto-deploy true`.

Pipeline content: [`../config/lanes/investigations/`](../config/lanes/investigations/).
investigations-ingest-http (the agent write lane on :8080) and investigations-attest-verify (the per-case record_integrity walk). The lane keeps the agent-written plane's blast radius off the detection plane; the NetworkPolicy scopes ingress to the kagent and hermes-agent namespaces. Resources carry the v6 node envelope (2 CPU / 2 Gi limits).
