---
title: "v7-native OCSF data-arrival monitoring"
kind: feature
status: open
severity: high
source: agent
found_at: 2026-12-09
found_by: tenzir v6 purge lap (slice C)
area: observability
slice: afk
---

# v7-native OCSF data-arrival monitoring

## Problem / desired state

The v7 store has no data-arrival monitoring. The deleted
ocsf-arrival PrometheusRule watched
`chi_clickhouse_table_parts_rows` on the v6 per-class tables
(`Network_Activity`, `API_Activity`, `Detection_Finding`,
`File_System_Activity`, `Process_Activity`, `Vulnerability_Finding`);
the v7 cutover dropped those tables, and the new cluster holds only
`ocsf.events` and `investigations.records` (Distributed fronts over
`*_local` shard tables). A dark ingest lane is currently undetectable.

Two outages say why arrival monitoring must exist and why pipeline
metrics cannot carry the signal:

- **2026-11-05, unifi lane dark 16 days**: the UXG exporter died;
  `ocsf.Network_Activity` froze at 13,574,131 rows while every
  pipeline metric stayed green (`tenzir_pipeline_ingress_events` ticks
  healthy and dark identically; the UDP listener keeps receiving
  non-flow packets). Root cause + re-apply runbook:
  [`unifi-uxg-ipfix-ck-plus-hosting.md`](./unifi-uxg-ipfix-ck-plus-hosting.md).
- **2026-11-22, write stall 9h+**: pod-to-service datapath churn
  black-holed every long-lived tenzir-to-ClickHouse connection from
  05:12Z while sources kept producing and pipeline metrics (including
  the chronic `tenzir_pipeline_errors` noise, 36-120/h background
  since 2026-11-02) stayed green. Root-cause write-up:
  `.scratch/ledger-clearout/tenzir-write-stall.md`. Arrival, not error
  rate, is the signal.

Desired state: per-lane arrival alerting over `ocsf.events`
(per-`class_uid` insert activity) with an absent-arm so a dead
substrate pages instead of silently stopping evaluation (the
metrics-exporter series were fully absent 08:00-15:00Z on 2026-11-22;
a staleness expression over no series is an empty result, not zero).

## Repro

N/A (missing capability).

## Acceptance

- A lane that stops inserting for its calibrated window pages.
- A dead, renamed, or absent substrate pages (absent-arm), not a
  silent gap.
- Alert routing reaches the existing notification path.
- The component README documents the substrate and verify commands
  (rule state, live query, ground-truth row counts in ClickHouse).

## Feedback loop

- `kustomize build flux/manifests/03-services/observability` (exit 0)
- `prettier --check` + `yamllint` on touched files
- Read-only checks: Grafana alert-rule state or the Prometheus rules
  API; `SELECT count() FROM ocsf.events WHERE class_uid = X` ground
  truth via clickhouse-client

## Implementation hint

Candidate substrates: a Grafana alert over the `ocsf-clickhouse`
datasource (same pattern as
[`tenzir-findings.yaml`](../../flux/manifests/03-services/observability/grafana/alerting/tenzir-findings.yaml))
querying per-`class_uid` insert activity, or the altinity
metrics-exporter's `chi_clickhouse_table_parts_rows` on
`ocsf.events_local` for a coarse whole-store write-path check (no
per-class split; aggregate `max by` across shard replicas as before).
Calibration data and the four prior alert arms' design notes: git
history, `flux/manifests/03-services/observability/prometheus/tenzir/`
(deleted at the v6 purge).

## Notes

The 2026-11-05 lane is still on the SSH re-apply workaround (vendor
bug, ticket 2026-09-21); arrival monitoring is the detection layer for
that failure class. Related known gap (pipeline/sigma metrics bridge):
the tenzir `deployments/README.md` "What goes dark" section.
