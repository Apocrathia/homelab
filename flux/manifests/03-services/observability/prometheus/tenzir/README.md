# Tenzir OCSF data-arrival monitoring

PrometheusRule alerting on data arrival into the OCSF lake's flow table.
Born from the 2026-11-05 outage: unifi flows went dark for 16 days
(`ocsf.Network_Activity` frozen at 13,574,131 rows) while every pipeline
metric stayed green — the tenzir-pipeline-freshness plane watches metric
presence, not data arrival, and the netflow node kept pushing healthy
pipeline metrics the whole time.

> **Navigation**: [← Back to Observability README](../../README.md)

## Overview

The unifi UXG-Pro exports NetFlow to the tenzir netflow node's
`read_netflow` listener, which writes OCSF Network Activity (class 4001)
records into `ocsf.Network_Activity` on the tenzir ClickHouse cluster.
That export is a manual workaround: the UniFi controller's config renderer
drops the `NETFLOW` section from `udapi-net-cfg.json` on every config push
(vendor bug, ticket 2026-09-21), and when it dies, nothing downstream
fails — the data just stops. These alerts page on the stop itself.

Rules live in `alerts.yaml`. The Prometheus instance selects all
PrometheusRules cluster-wide (`ruleSelectorNilUsesHelmValues: false` in
the kube-prometheus-stack HelmRelease), and Alertmanager routes every
alert to the Discord receiver by default.

## Alerts

- **OcsfWritePathStale** (warning): the five watched ocsf tables
  (API_Activity, Detection_Finding, File_System_Activity,
  Process_Activity, Vulnerability_Finding) have not changed in 2h.
  Live-calibrated: alive lanes tick 27-120 changes/2h; the dark
  state is exactly flat. Fires per-table for the current write-path
  outage on merge (intended) until the datapath repair lands.
- **OcsfWritePathMetricsAbsent** (warning): any watched table's
  row-count series vanished (exporter down / table renamed or
  dropped) — the disarm-hole companion for the stale arm.
- **OcsfNetworkActivityStale** (warning): the `ocsf.Network_Activity` row
  count has not changed in 2h. Live-calibrated: healthy arrival ticks the
  count about once a minute (the netflow pipeline inserts per its 60s
  event-time window; 119-192 changes/2h measured, longest healthy lull
  5m); the dark state is exactly flat. Remediation is the operator's
  SSH re-apply runbook in
  [`docs/issues/unifi-uxg-ipfix-ck-plus-hosting.md`](../../../../../../docs/issues/unifi-uxg-ipfix-ck-plus-hosting.md).
- **OcsfNetworkActivityMetricsAbsent** (warning): the row-count series
  itself is gone for 10m. The staleness expression returns an empty
  result (not zero) when its substrate disappears, so this arm pages on
  exporter outages, ServiceMonitor breakage, or table renames — the same
  silent-gap class the outage exposed.

## Metric basis

`chi_clickhouse_table_parts_rows{database="ocsf", table="Network_Activity", active="1"}`
— the per-replica row total of the exact table, exported by the Altinity
clickhouse-operator metrics-exporter (`job="altinity-clickhouse-operator-metrics"`)
and scraped cluster-wide by kube-prometheus-stack. Series carry
`hostname` per replica and churn with exporter pod restarts; the alert
aggregates with `max by (database, table)` so any replica ticking counts
as arrival and exporter series churn does not page.

Why not the tenzir pipeline metrics: `tenzir_pipeline_ingress_events`
for the netflow-ingest pipeline ticks identically healthy and dark
(live-verified around the 2026-11-05 transition — the UDP listener keeps
receiving non-flow packets), so it cannot carry the data-arrival signal.

## Verification

```sh
# rules loaded and current firing state
kubectl port-forward -n prometheus-system svc/kube-prometheus-stack-prometheus 9090:9090
curl -s localhost:9090/api/v1/rules | jq '.data.groups[] | select(.name=="ocsf.arrival")'

# what the staleness expression returns right now (0 = dark, fires)
curl -s localhost:9090/api/v1/query --data-urlencode \
  'query=max by (database, table) (changes(chi_clickhouse_table_parts_rows{database="ocsf", table="Network_Activity", active="1"}[2h]))' | jq .

# ground truth in the lake
PW=$(kubectl -n tenzir get secret tenzir-secrets -o jsonpath='{.data.clickhouse-password}' | base64 -d)
kubectl -n tenzir exec chi-tenzir-ocsf-0-0-0 -- clickhouse-client --user tenzir --password "$PW" \
  --query "SELECT max(time), count() FROM ocsf.Network_Activity"
```
