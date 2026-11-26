# GitLab Runner Operator

Vendored install of the official GitLab runner operator
([gitlab-org/gl-openshift/gitlab-runner-operator](https://gitlab.com/gitlab-org/gl-openshift/gitlab-runner-operator))
for the cluster. The operator watches `Runner` custom resources in
`gitlab-runner-system` (its `WATCH_NAMESPACES` is its own namespace) and
creates the runner manager deployment, executor RBAC, and generated config
for each.

> **Navigation**: [← Back to GitLab README](../README.md)

## What this is

`upstream-render.yaml` is the `kustomize build config/default` output of
upstream tag **v1.55.1** with the `kubernetes` component (no OLM, no Helm
chart): the `Runner` CRD, the manager Deployment (with kube-rbac-proxy
sidecar), RBAC, and the `gitlab-runner-system` namespace. The two patch files
in `kustomization.yaml` add namespace labels (pod-security `baseline`, the
`images/dockerhub` pull-secret injection label) and kube-linter ignore
annotations for the upstream-rendered container spec.

`spec` wiring lives in `../runner/` (Runner CR, secrets, BuildKit); this
directory only installs the operator.

## Why vendored

Upstream's `config/manager/kustomization.yaml` does not exist as-committed:
it is generated from `kustomization.tpl.yaml` by the project's `mage`
template step. Flux cannot `kustomize build` the upstream tag directly, so
the rendered output is vendored here as a single file.

## Upgrades are manual

The image pins in `upstream-render.yaml` are **not** Renovate-managed (the
`# upstream:` marker at the top of the file names the tag). Upgrading the
operator is a manual re-render:

```bash
git clone --depth 1 --branch v<X.Y.Z> \
  https://gitlab.com/gitlab-org/gl-openshift/gitlab-runner-operator.git
cd gitlab-runner-operator

go install github.com/magefile/mage@latest

mage template:ConfigManifest kubernetes \
  "GITLAB_RUNNER_OPERATOR_REGISTRY=registry.gitlab.com/gitlab-org/gl-openshift/gitlab-runner-operator \
  OPERATOR_IMAGE_VERSION=<X.Y.Z> \
  K8S_RBAC_PROXY_IMAGE_REGISTRY=registry.gitlab.com/gitlab-org/gl-openshift/gitlab-runner-operator/openshift4/ose-kube-rbac-proxy \
  K8S_RBAC_PROXY_IMAGE_VERSION=4.13.0"

kustomize build config/default > new-render.yaml

# compare against the vendored copy (skip the three # upstream: marker lines)
diff <(tail -n +4 upstream-render.yaml) new-render.yaml
```

Recorded image values (must match the render):

- operator:
  `registry.gitlab.com/gitlab-org/gl-openshift/gitlab-runner-operator/gitlab-runner-operator:v<X.Y.Z>`
- kube-rbac-proxy:
  `registry.gitlab.com/gitlab-org/gl-openshift/gitlab-runner-operator/openshift4/ose-kube-rbac-proxy:v4.13.0`
  (value from the upstream offline-install table; the repo Makefile default
  differs)

On upgrade: review the diff (CRD and RBAC changes are the risky ones), replace
`upstream-render.yaml` with the new render, re-add the `# upstream:` marker
lines, and update the version in them. The bundled runner version
(`APP_VERSION`) is recorded in the upstream tag's `APP_VERSION` file; the
Runner CR in `../runner/runner.yaml` overrides it with pinned alpine images.

## Troubleshooting

```bash
kubectl get runner -n gitlab-runner-system
kubectl get pods -n gitlab-runner-system
kubectl logs -n gitlab-runner-system deployment/gitlab-runner-gitlab-runnercontroller-manager -c manager
```

## References

- **[Upstream repository](https://gitlab.com/gitlab-org/gl-openshift/gitlab-runner-operator)** -
  source, releases, docs (`doc/` directory)
- **[Runner CRD reference](https://gitlab.com/gitlab-org/gl-openshift/gitlab-runner-operator/-/blob/main/api/v1beta2/runner_types.go)** -
  `Runner` spec fields
