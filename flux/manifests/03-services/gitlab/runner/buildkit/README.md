# BuildKit (rootless CI build daemon)

Rootless buildkitd deployment for CI image builds. CI jobs connect as
buildctl clients over TCP; nothing in this deployment runs privileged or as
root.

> **Navigation**: [← Back to Runner README](../README.md)

## What this is

A single `moby/buildkit:rootless` pod (generic-app HelmRelease) in
`gitlab-runner-system`, listening on `tcp://buildkitd.gitlab-runner-system.svc:1234`.
Job pods extend the `.buildkit-build` template from
[`.gitlab/buildkit.gitlab-ci.yml`](../../../../../../.gitlab/buildkit.gitlab-ci.yml)
and push with `CI_JOB_TOKEN` credentials (see that file's header for the job
contract).

Security posture:

- Pod and container run as the image user (1000:1000), `runAsNonRoot`, all
  capabilities dropped, no privilege escalation.
- `seccompProfile: Unconfined` (via `postRenderers` in `helmrelease.yaml`):
  the default seccomp profile blocks the user-namespace syscalls rootless
  buildkit needs. This is the documented upstream rootless pattern.
- `--oci-worker-no-process-sandbox`: Kubernetes cannot unmask `/proc` per
  ExecOp the way rootless Docker does; this is the upstream k8s workaround.
  Tradeoff: a runaway `RUN` process cannot be force-killed by buildkit
  itself (pod termination still can).

## Registry auth

buildkitd has no daemon-side registry credentials; auth flows through the
client session of each build. The CI template writes a Docker config from
`CI_REGISTRY_USER`/`CI_REGISTRY_PASSWORD` (CI job token) before invoking
buildctl, which covers both pushes and `registry.gitlab.com` base-image
pulls. Docker Hub base-image pulls during builds are anonymous; this repo
has no Dockerfiles today, and if Docker Hub rate limits ever bite, the
follow-ups are a docker.io `mirrors` entry in `buildkitd.toml` or docker.io
credentials in the client `DOCKER_CONFIG`.

## Known tradeoffs

- Build cache lives in an `emptyDir` (pod-local, lost on restarts and
  rollouts). A PVC-backed cache is a possible follow-up; not in scope.
- `apparmorProfile: Unconfined` (in the upstream example) is not set: the
  cluster does not enforce an AppArmor profile on these pods. If buildkit
  fails with mount permission errors, that is the knob to revisit.

## Troubleshooting

```bash
kubectl get pods -n gitlab-runner-system -l app=buildkitd
kubectl logs -n gitlab-runner-system deployment/buildkitd -f
# from any pod in the namespace:
buildctl --addr tcp://buildkitd.gitlab-runner-system.svc:1234 debug workers
```

## References

- **[BuildKit rootless docs](https://github.com/moby/buildkit/blob/master/docs/rootless.md)** -
  seccomp/apparmor rationale, UID mapping
- **[Kubernetes examples](https://github.com/moby/buildkit/tree/master/examples/kubernetes)** -
  upstream rootless deployment this is based on
