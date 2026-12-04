# GitLab BuildKit

Shared rootless buildkitd daemon for GitLab CI image builds: one service
pod serves every runner job over plain TCP, so job pods stay unprivileged.

> **Navigation**: [← Back to GitLab README](../README.md)

## Overview

- Job pods in `gitlab-runner-system` (Kubernetes executor, unprivileged
  uid 1000) cannot create user namespaces: only the helper and service
  containers drop all capabilities (build containers drop just NET_RAW,
  the gitlab-runner default), and no job container carries the
  bounding-set SYS_ADMIN containerd's RuntimeDefault seccomp demands
  before allowing the user-namespace syscalls - rootless buildkit inside
  a job pod dies at `unshare` with
  `fork/exec /proc/self/exe: operation not permitted`. Moving the daemon
  into this service carries the user-namespace work once; job pods only
  speak buildkit's TCP protocol.
- One `buildkitd` Deployment + Service + PVC (`buildkitd.yaml`), one
  replica with `Recreate` strategy (RWO Longhorn claim). Build steps (RUN
  instructions) execute inside this pod, hence the 4 CPU / 8Gi headroom.
- Raw manifests, not the generic-app chart: the chart renders no network
  policies, so it cannot express the CiliumNetworkPolicy that gates the
  unauthenticated API to `gitlab-runner-system` - the one control that
  makes the plain-TCP trust model acceptable. Everything workload-level
  (security contexts, caps, probes) the chart's hooks cover; raw also
  follows the in-repo precedent for rootless daemons (strix/pentagi
  podman).
- 30Gi persistent layer cache: the `native` snapshotter stores full layer
  copies, not CoW, because `/dev/fuse` cannot be passed to an
  unprivileged pod (no fuse-overlayfs). The persistent cache is what keeps
  rebuilds fast across pod restarts and jobs.

## Security shape

The pod stays unprivileged - no privileged mode, no host paths or devices,
uid 1000, read-only rootfs - with the same bounding-set recipe as the
strix and pentagi rootless podman daemons, plus `seccompProfile:
Unconfined`:

- `SYS_ADMIN` sits in the container's bounding set but is never held by
  the uid 1000 process (a non-root process cannot gain bounding-set caps
  it has no file-caps or setuid path to) and is inert under this pod's
  `Unconfined` seccomp: nothing filters, so the `CAP_SYS_ADMIN` branch
  never applies. The key is kept for the shared strix/pentagi recipe
  and a future filtering profile (`Localhost`), where containerd keys
  the user-namespace syscalls (`clone`/`clone3`/`unshare`/`setns`/
  `mount`) off the `CAP_SYS_ADMIN` bounding-set branch.
- `SETGID`/`SETUID` back the file-capped `newuidmap`/`newgidmap` helpers
  that map the image's subuid range (`user:100000:65536` in `/etc/subuid`)
  into the user namespace; `allowPrivilegeEscalation: true` keeps
  NO_NEW_PRIVS off so those file caps still function.
- `seccompProfile: Unconfined` (not RuntimeDefault): buildkit's runc
  worker jails every build step and frontend image behind `pivot_root`,
  and containerd's default seccomp profile allowlists `pivot_root`
  nowhere - not unconditionally, not on its `CAP_SYS_ADMIN` branch - so
  under RuntimeDefault every runc run dies at
  `error jailing process inside rootfs: pivot_root .: operation not permitted`.
  `--oci-worker-no-process-sandbox` does not avoid runc or `pivot_root`;
  upstream's rootless Kubernetes example ships exactly this pair
  (Unconfined + `--oci-worker-no-process-sandbox`). The daemon's entire
  job is executing arbitrary build code, so syscall filtering on this
  pod adds little against build content; the compensating controls are
  uid 1000, non-privileged, no ServiceAccount token, read-only rootfs,
  caps otherwise dropped, and the CiliumNetworkPolicy gating TCP 1234.
  Upgrade path: a node-baked `Localhost` seccomp profile that allows
  `pivot_root` on top of the default allowlist (via Talos node config).
- The layer cache is shared across all projects building on this
  service: content-addressed layers from one project's builds are
  reusable by any other. Single-operator homelab: accepted.
- The repo-wide AVD-KSV-0005 Trivy waiver (`.trivyignore.yaml`) covers
  the capability set.

## Network and auth

- The API is plain TCP 1234, unauthenticated - the same trust model as
  strix-podman's 2375. The CiliumNetworkPolicy in `networkpolicy.yaml`
  gates ingress to pods in `gitlab-runner-system`; anyone who can reach
  the API can run arbitrary build steps on the daemon, so nothing else in
  the cluster may. Egress stays open: the daemon pulls base layers from
  public registries (docker.io, public.ecr.aws) and pushes to
  registry.gitlab.com.
- The daemon holds zero registry credentials. `buildctl` attaches the
  client's docker config to the solve session and the daemon asks the
  client for pull and push auth, so each job passes its own credentials.

## Using it from CI

Job pods run `ndots=1` DNS with no explicit search domains, so the address
must be the five-label FQDN:

```yaml
build:
  stage: build
  # any image carrying buildctl works; the daemon does the building
  image: moby/buildkit:v0.35.1-rootless
  variables:
    BUILDKIT_HOST: tcp://buildkitd.buildkit.svc.cluster.local:1234
  before_script:
    - mkdir -p ~/.docker
    - echo "$DOCKER_AUTH_CONFIG" > ~/.docker/config.json
  script:
    - >
      buildctl build
      --frontend dockerfile.v0
      --local context=.
      --local dockerfile=.
      --output type=image,name=$CI_REGISTRY_IMAGE:$CI_COMMIT_SHA,push=true
```

`DOCKER_AUTH_CONFIG` is a GitLab CI/CD variable shaped like
`{"auths":{"registry.gitlab.com":{"username":"...","password":"..."}}}`
(e.g. a project deploy token with `read_registry`/`write_registry`).

## Troubleshooting

```bash
kubectl get pods -n buildkit
kubectl logs -n buildkit deployment/buildkitd -f
# workers visible through the API (same check as the readiness probe):
kubectl exec -n buildkit deployment/buildkitd -c buildkitd -- buildctl
  --addr tcp://127.0.0.1:1234 debug workers
```

## References

- **[moby/buildkit](https://github.com/moby/buildkit)** - buildkitd daemon
  and buildctl client
- **[BuildKit rootless docs](https://github.com/moby/buildkit/blob/master/docs/rootless.md)** -
  user-namespace mechanics and caveats
- **[BuildKit Kubernetes examples](https://github.com/moby/buildkit/tree/master/examples/kubernetes)** -
  upstream rootless Deployment + Service shape
