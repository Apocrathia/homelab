---
title: "Investigator agent OCSF read path: Grafana, not the dead v6 :5160 node query lane"
kind: feature
status: open
severity: medium
source: agent
found_at: 2026-11-26
area: agents
---

# Investigator agent OCSF read path: Grafana, not the dead v6 :5160 node query lane

## Problem / desired state

The investigator agent
([`flux/manifests/04-apps/artificial-intelligence/agents/investigator/`](../../flux/manifests/04-apps/artificial-intelligence/agents/investigator/README.md))
hunts the Tenzir OCSF lake through the v6 investigations node's `:5160`
REST query lane (`X-Tenzir-Token`, bounded `from_clickhouse` pipelines,
the SELECT-only `investigations-reader` ClickHouse user). The v7 rebuild
deleted the v6 `nodes/` tree and the node REST API has no v7 equivalent,
so that lane is gone. Operator decision 2026-11-26 (recorded in
[`docs/plans/tenzir-v7-ocsf-store-rebuild.md`](../plans/tenzir-v7-ocsf-store-rebuild.md)):
the investigator queries OCSF through Grafana.

Desired state: the investigator queries `ocsf.events` (and
`investigations.records` for case context) through the Grafana API over
the `ocsf-clickhouse` datasource, authenticated by a dedicated Grafana
service account provisioned per the grafana-homelab skill's token-sync
pattern (GrafanaServiceAccount CR, grafana-operator token Secret, ESO
PushSecret mirror to 1Password). The write lane (`:8080` envelopes into
`investigations.records`) is unchanged; the evidence-envelope contract
already matches the new store (the investigations map operator defaults
`database = "ocsf"`, `table = "events"`, so pins name the table the
queries ran against).

## Acceptance

- [ ] A `GrafanaServiceAccount` CR for the investigator exists in the
      grafana tree (git, source of truth), with its token mirrored to
      1Password by an ESO PushSecret (the `mcp-server` / `gcx`
      precedents).
- [ ] The investigator's playbook (Agent CR system prompt) runs lake
      hunts through Grafana datasource queries; no `:5160` or
      `X-Tenzir-Token` references remain in the agent tree.
- [ ] End to end: a findings alert reaches the investigator, its hunt
      query returns rows from `ocsf.events`, and the case record lands
      in `investigations.records` with an evidence pin naming
      `ocsf.events`.
- [ ] The dead `investigations-api-token` field and its EgressPolicy
      injection are removed from the agent tree (v6 teardown rides this
      or the tenzir-side teardown MR, whichever lands first).

## Feedback loop

- Read-only Grafana API probe with the new service account token
  (`gcx` agent mode, or `curl /api/datasources` against the gateway).
- `kubectl get agent investigator-agent --namespace kagent` plus a
  kagent A2A smoke task that answers from lake data.
- `grep -rn '5160' flux/manifests/04-apps/artificial-intelligence/`
  returns nothing.
- `yamllint` + `prettier --check` on touched YAML; Trivy on changed
  paths.

## Implementation hint

The token-sync pattern (GrafanaServiceAccount CR → operator-rendered
token Secret → ESO PushSecret → 1Password item) is documented in the
vendored
[`grafana-homelab` skill](../../flux/manifests/03-services/observability/grafana/.agents/skills/grafana-homelab/SKILL.md).
The investigator README's "Query lane" and "How the token reaches the
node" sections are the surfaces to rewrite; the ClickHouse
`investigations-reader` user stays valid for any direct-SQL future but
is no longer the agent's path.

## Notes

Operator decision 2026-11-26: Grafana is the investigator read path;
the v6 node query lane died with the v6 tree. No secrets here: the
service account token lands in 1Password via the PushSecret, field
names follow the grafana tree's conventions.
