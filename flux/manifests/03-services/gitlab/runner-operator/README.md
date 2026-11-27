# GitLab Runner Operator

The official GitLab runner operator
([gitlab-org/gl-openshift/gitlab-runner-operator](https://gitlab.com/gitlab-org/gl-openshift/gitlab-runner-operator))
for the cluster, applied from the upstream git tag through Flux. The operator
watches `Runner` custom resources in `gitlab-runner-system` (its
`WATCH_NAMESPACES` is its own namespace) and creates the runner manager
deployment, executor RBAC, and generated config for each.

> **Navigation**: [← Back to GitLab README](../README.md)

## Architecture

Two sources, four Flux objects, split by ownership:

- **Upstream (GitRepository `gitlab-runner-operator`, tag `v1.55.1`)**
  - `services-gitlab-runner-operator-crds`: applies `config/crd` from the
    tag. Renders standalone as exactly the `Runner` CRD
    (`runners.apps.gitlab.com`).
  - `services-gitlab-runner-operator-rbac`: applies `config/rbac` from the
    tag with `targetNamespace: gitlab-runner-system` and
    `namePrefix: gitlab-runner-`, which rewrite upstream's `system`
    placeholders and unprefixed names. Eleven objects: service accounts,
    roles, cluster roles, bindings, and the metrics Service.
- **This repo (`services-gitlab-runner-operator` Kustomization)**
  - `deployment.yaml`: the `gitlab-runner-system` Namespace and the manager
    Deployment (`gitlab-runner-controller-manager`).

The two Flux Kustomizations and the GitRepository are root-wired (applied
from `flux/manifests/kustomization.yaml`), the same pattern as
`renovate-operator/config` and `tailscale/config`.

`spec` wiring lives in [`../runner/`](../runner/README.md) (Runner CR,
secrets, executor config); this directory only installs the operator.

## Why the manager Deployment is ours

Upstream's `config/manager/kustomization.yaml` does not exist as-committed:
it is generated from `kustomization.tpl.yaml` by the project's `mage`
template step, so `kustomize build config/manager` fails on a plain tag
checkout. `config/crd` and `config/rbac` do render standalone, which is why
they can flow from the tag directly. The manager Deployment is the rendered
`config/manager/manager.yaml` + `auth_proxy_patch.yaml` spec, carried here
with house hardening (non-root, read-only rootfs, dropped capabilities,
`seccompProfile: RuntimeDefault`; both images already run as non-root
users — manager uid 1001, kube-rbac-proxy uid 65534).

Couplings that must stay in sync with the upstream rbac render: the metrics
Service selects `app.kubernetes.io/name: gitlab-runner-operator` pods and
targetPort name `https`; `serviceAccountName` is the prefixed name of
upstream `sa` (`gitlab-runner-sa`).

## Upgrades

Renovate drives the whole path:

1. The tag pin in `gitrepository.yaml` (`git-tags` datasource) bumps to a
   new upstream tag. CRD and RBAC then apply from the new tag on their next
   reconciliation — no repo change needed for them.
2. The manager image pin in `deployment.yaml` is a separate `docker` dep
   and should move with the operator version; the kube-rbac-proxy pin moves
   when upstream bumps its offline-install table (rare).
3. On an operator-version bump, diff upstream's `config/manager/manager.yaml`
   and `config/manager/auth_proxy_patch.yaml` (at the new tag) against our
   `deployment.yaml` and port any spec change. Name mapping for the diff: upstream's raw
   `gitlab-runnercontroller-manager` (which their own namePrefix renders as
   `gitlab-runner-gitlab-runnercontroller-manager`) corresponds to our
   unprefixed `gitlab-runner-controller-manager`.

The bundled runner version (`APP_VERSION` in the tag) is irrelevant to job
pods: the Runner CR in `../runner/runner.yaml` overrides runner/helper with
pinned alpine images.

## Troubleshooting

```bash
kubectl get runner -n gitlab-runner-system
kubectl get pods -n gitlab-runner-system
kubectl logs -n gitlab-runner-system deployment/gitlab-runner-controller-manager -c manager
```

## References

- **[Upstream repository](https://gitlab.com/gitlab-org/gl-openshift/gitlab-runner-operator)** -
  source, releases, docs (`doc/` directory)
- **[Runner CRD reference](https://gitlab.com/gitlab-org/gl-openshift/gitlab-runner-operator/-/blob/main/api/v1beta2/runner_types.go)** -
  `Runner` spec fields
