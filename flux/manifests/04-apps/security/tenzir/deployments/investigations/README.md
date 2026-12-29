# Tenzir v7 investigations

Workload for `investigations`: the HelmRelease on the shared
`generic-app` chart, its ServiceAccount, the chart's `investigations`
Service (8080 http-ingest), and the agent-namespace
NetworkPolicy. `replicas: 1` is a contract, not a suggestion: one live
instance per S3 store prefix (the deployment keeps its state there;
two instances on one store is undefined behavior).

## Bootstrap (operator, once per deployment)

1. Create the deployment on platform.tenzir.com (self-hosted flow)
   and note the platform-issued `--id` uuid; replace the placeholder
   in [`helmrelease.yaml`](./helmrelease.yaml).
2. Copy the deployment key into the `tenzir-secrets` 1Password item
   as `investigations-deployment-key`.
3. `tenzir deployment resilience enable` on the deployment (secret
   buffering across platform outages).
4. `tenzir deployment tracker set --branch investigations --auto-deploy true`.

Pipeline content: [`../../config/deployments/investigations/`](../../config/deployments/investigations/).
investigations-ingest-http (the agent write path on :8080) and investigations-attest-verify (the per-case record_integrity walk). The deployment keeps the agent-written plane's blast radius off the detection plane; the NetworkPolicy scopes ingress to the kagent and hermes-agent namespaces (resources in [`helmrelease.yaml`](./helmrelease.yaml)).
