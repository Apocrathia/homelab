# GitLab

GitLab integration for the cluster, split into the `agent/`,
`runner-operator/`, `runner/`, and `buildkit/` subtrees.
`flux-notifications.yaml` posts Flux Kustomization events to GitLab as
commit statuses, and `secret.yaml` supplies the token through a 1Password
Item.

- **`agent/`** - GitLab Agent for Kubernetes
- **`runner-operator/`** - GitLab runner operator from the upstream tag
  (Runner CRD, `gitlab-runner-system` namespace); CRD + RBAC apply from the
  upstream GitRepository, the manager Deployment is repo-owned, each via its
  own Flux Kustomization
- **`runner/`** - Runner CR, executor config, and secrets; applied by its
  own Flux Kustomization
- **`buildkit/`** - shared rootless buildkitd service for CI image builds;
  job pods connect over plain TCP (own Flux Kustomization)

> **Navigation**: [← Back to Services README](../README.md)
