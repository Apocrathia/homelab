# GitLab Runner

Shared CI runners for gitlab.com projects, built on the official GitLab
runner operator. All pods run unprivileged; container image builds run on
the shared rootless buildkitd service in the `buildkit` namespace
([`../buildkit/`](../buildkit/README.md)).

> **Navigation**: [← Back to GitLab README](../README.md)

## Architecture

- **Operator** ([`../runner-operator/`](../runner-operator/README.md)): upstream
  `gitlab-runner-operator` v1.55.1 applied from the git tag via Flux
  (CRD + RBAC) with a repo-owned manager Deployment, in
  `gitlab-runner-system`. Owns the `Runner` CRD and generates each runner's
  manager deployment, executor RBAC, and config.
- **Runner CR** (`runner.yaml`): one runner `homelab`, concurrent 40,
  glrt- token from 1Password, pinned alpine runner/helper images
  (19.6.1). The operator provisions the executor ServiceAccount and Role;
  job pods use the namespace default SA and need no API rights.
- **Executor config** (`config.toml`, packaged as the generated
  `gitlab-runner-config` ConfigMap): the template
  template merged into the generated runner config (same semantics as the
  old chart's `runners.config`). Kubernetes executor, unprivileged
  job/helper containers, `ndots=1` DNS fix, `git-config` emptyDir at
  `/home/gitlab-runner` (jobs keep SSH keys there; ansible/fleet CI depend
  on it), and default seccomp on all containers.

The namespace runs pod-security `baseline` and carries the
`images/dockerhub` label (Kyverno injects the Docker Hub imagePullSecret
for pod pulls).

## Image builds

Served by the shared rootless buildkitd service in the `buildkit`
namespace ([`../buildkit/`](../buildkit/README.md)): the daemon carries the
user-namespace work that unprivileged job pods (uid 1000, pod-security
`baseline`) cannot do themselves - no job container carries the
bounding-set SYS_ADMIN the user-namespace syscalls need (helper and
service containers drop all caps; build containers drop only NET_RAW,
the gitlab-runner default) - so jobs need only TCP connectivity and
`BUILDKIT_HOST=tcp://buildkitd.buildkit.svc.cluster.local:1234` — the
five-label FQDN, because job pods run `ndots=1` DNS with no explicit
search domains.
Registry credentials stay client-side; see the buildkit README for the CI
job shape.

## Secrets

| Secret                      | Source                                                                                           | Used for                                                  |
| --------------------------- | ------------------------------------------------------------------------------------------------ | --------------------------------------------------------- |
| `gitlab-runner-token`       | OnePasswordItem `vaults/Secrets/items/gitlab-runner-token` (`secret.yaml`), field `runner-token` | Runner authentication token (glrt-)                       |
| `docker-io-imagepullsecret` | ESO from 1Password `docker-credentials` (`docker-externalsecret.yaml`)                           | Docker Hub auth for pod image pulls (injected by Kyverno) |

## What was dropped (vs the old chart install)

- buildah executor config with privileged build containers; image builds
  moved to the shared [buildkitd](../buildkit/README.md) service
- the Docker Hub secret volume mount in job pods (it existed for buildah
  auth)
- the chart's `HOME` and register workarounds (the operator generates the
  manager config itself)
- 4 replica chart managers at concurrent 10 each; now one manager at
  concurrent 40

## Setup / token rotation

1. In GitLab: **Settings > CI/CD > Runners > New instance runner** (or the
   project/group equivalent), check **Run untagged jobs**, create it
2. Copy the `glrt-` token into 1Password item `gitlab-runner-token`,
   field `runner-token`
3. The OnePasswordItem syncs it into the `gitlab-runner-token` Secret;
   the operator picks it up on the next reconciliation

## Troubleshooting

```bash
kubectl get runner -n gitlab-runner-system
kubectl get pods -n gitlab-runner-system
# operator logs (CRD/RBAC generation, Runner reconciliation):
kubectl logs -n gitlab-runner-system deployment/gitlab-runner-controller-manager -c manager
# runner manager logs (job scheduling):
kubectl logs -n gitlab-runner-system deployment/homelab-runner -f
```

## References

- **[GitLab Runner Documentation](https://docs.gitlab.com/runner/)** - runner
  configuration reference
- **[Kubernetes executor](https://docs.gitlab.com/runner/executors/kubernetes/)** -
  config.toml options carried in `config.toml`
- **[Runner operator](https://gitlab.com/gitlab-org/gl-openshift/gitlab-runner-operator)** -
  `Runner` CR spec
