# alloy-tetragon

> **Navigation**: [← Observability](../../README.md) | [Tenzir](../../../../04-apps/security/tenzir/) | [Tetragon](../../../tetragon/)

Dedicated Grafana Alloy DaemonSet that tails the tetragon agents' JSON
export files (`/var/run/cilium/tetragon/tetragon.log` on every node) and
pushes them as OTLP/HTTP logs to the dedicated Tenzir tetragon node
(`accept_otlp` 4318). The alloy ships there (HelmRelease
`tenzir-node-tetragon`) so the export flood cannot OOM the core detection
node.

## Why it is not part of the shared Alloy

- tetragon v1.7.x has no TCP export: `--export-connection` does not exist
  (the agent's only sinks are the rotating export file and the pod-local
  `export-stdout` sidecar), so the chart offers no native push path
- The export file is written `0600` root-owned on the host, out of reach
  of the shared Alloy DaemonSet (uid 10001)
- This alloy runs as root with a read-only hostPath mount, all
  capabilities dropped, no privilege escalation, and no Service, ports, or
  cluster access: the same root surface the
  [`kube-audit alloy`](../kube-audit/) carries for the apiserver
  audit log

## Configuration

- Chart: `grafana/alloy` (service disabled)
- River config: [`configmap.yaml`](./configmap.yaml):
  `otelcol.receiver.filelog` (public-preview) tails `tetragon.log` plus the
  lumberjack-rotated `tetragon-*.log`, stamps
  `service.name=tetragon-export` and `k8s.node.name`, and exports to
  `otelcol.exporter.otlphttp` at
  `tenzir-node-tetragon.tenzir.svc:4318`
- No Loki leg: no raw tetragon stream lands in Loki at all; the chart's
  `export-stdout` sidecar is dropped
  ([`../../../tetragon/helmrelease.yaml`](../../../tetragon/helmrelease.yaml))
  and the ClickHouse OCSF store is the record. Pivots use the node_name
  plus exec_id carried inside each event.
- Both legs start at end-of-file: the pre-existing node-local backlog is
  not re-shipped
- No nodeSelector: tetragon agents export on every node

## Tenzir side

The tenzir pipelines filter this stream on
`resource.attributes["service.name"] == "tetragon-export"`
([`homelab::tetragon::parse`](../../../../04-apps/security/tenzir/config/packages/homelab/operators/tetragon/parse.tql))
and map it to OCSF (Process / File / Network Activity); see the
[Tenzir README](../../../../04-apps/security/tenzir/).

## Troubleshooting

```sh
kubectl -n alloy-tetragon-system get pods -o wide
kubectl -n alloy-tetragon-system logs daemonset/alloy-tetragon -c alloy | grep -i error
```
