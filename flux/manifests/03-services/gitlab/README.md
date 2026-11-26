# GitLab

GitLab integration for the cluster, split into the `agent/`,
`runner-operator/`, and `runner/` subtrees. `flux-notifications.yaml` posts
Flux Kustomization events to GitLab as commit statuses, and `secret.yaml`
supplies the token through a 1Password Item.

- **`agent/`** - GitLab Agent for Kubernetes
- **`runner-operator/`** - vendored GitLab runner operator (Runner CRD,
  `gitlab-runner-system` namespace); applied by its own Flux Kustomization
- **`runner/`** - Runner CR, executor config, secrets, and the rootless
  BuildKit CI build daemon; applied by its own Flux Kustomization

> **Navigation**: [← Back to Services README](../README.md)
