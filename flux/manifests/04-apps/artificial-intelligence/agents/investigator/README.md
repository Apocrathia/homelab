# Investigator Agent (Security)

The homelab's security investigator: a kagent agent that triages alerts and
detection findings against the Tenzir OCSF lake, works cases in the
investigations platform, and reports in Discord-ready markdown. Persona:
the [security-analyst](../../../../../../.agents/agents/security-analyst/agent.md)
mold — adversarial, evidence-first, homelab-calibrated.

> **Navigation**: [← Back to Agents README](../README.md)

## Overview

Investigations are a workflow over two surfaces:

- **Write lane** (`:8080` on the `tenzir-node-investigations` Service, the v7
  [investigations
  deployment](../../../security/tenzir/deployments/investigations/README.md),
  in-cluster only) — case open/update/close and evidence-pin envelopes into
  ClickHouse `investigations.records` (append-only; the map operator
  validates and stamps the OCSF spine).
- **Query lane** (Grafana HTTP API, `/api/ds/query` over the
  `ocsf-clickhouse` datasource) — SQL over `ocsf.events` and
  `investigations.records` as the SELECT-only `grafana` ClickHouse user.
  ClickHouse credentials never reach the agent: Grafana holds them, and the
  service-account token is gateway-injected.

The full playbook (endpoints, envelope contract, query examples, the
single-JSON read shape, verdict/status IDs, report format) lives in the Agent CR
system prompt — the prompt is the skill.

## Configuration

The agent is defined by the `Agent` CR in `agent.yaml`; model wiring in
`modelconfig.yaml`. The kagent token bootstrap is covered under
[Secrets bootstrap](#secrets-bootstrap).

## How it gets invoked

```mermaid
sequenceDiagram
    autonumber
    participant G as Grafana
    participant BR as alert-agent-invoke bridge
    participant HA as homelab-agent
    participant IA as investigator-agent
    participant N as investigations deployment
    G->>BR: findings alert webhook (agent_invoke: "true")
    BR->>HA: A2A (alert context prompt)
    HA->>IA: delegate (security alert)
    IA->>G: query lane (lake hunts via /api/ds/query)
    IA->>N: write lane (case open, pins, close)
    IA-->>HA: Discord-ready investigation report
```

- **Alerts**: the [tenzir findings alert rule](../../../../03-services/observability/grafana/alerting/tenzir-findings.yaml)
  (`agent_invoke: "true"`) routes through the existing alert-agent-invoke
  bridge to homelab-agent, which delegates security alerts here.
- **Hermes** (the human front door) lists `investigator-agent` in its
  `a2a_agents` and can call it as a peer.
- **homelab-agent** holds it as an Agent tool and delegates security-finding
  triggers to it.

## Why it lives in the `kagent` namespace

The investigations deployment's NetworkPolicy allows ingress from the `kagent`
and `hermes-agent` namespaces only (the investigations design's in-cluster
callers) — the investigator was designed to land in one of those, so it deploys
next to homelab-agent rather than in a dedicated `agent-*` namespace. No
cluster manifest change was needed on the tenzir side.

## How the token reaches Grafana

The agent never holds the credential. grafana-operator provisions the
`investigator` service account on the Grafana instance and writes its token to
Secret `investigator-token` (ns `prometheus-system`); the ESO
[PushSecret](../../../../03-services/observability/grafana/push-secret-investigator.yaml)
mirrors it into the 1Password item `grafana-investigator-service-account`
(vault `Secrets`, field `token`); the OnePasswordItem in `secret.yaml` renders
it back in-cluster as Secret `grafana-investigator-token` (ns `kagent`). The
agent's runtime sends the query-lane header `Authorization` with a placeholder
value, and the egress gateway (the EgressPolicy in `egresspolicy.yaml`)
replaces it with `Bearer <token>`. The same policy pins sandbox egress to the
investigations deployment's ingest Service and the in-cluster Grafana Service
(kagent denies sandbox egress by default); the write lane needs no auth (the
NetworkPolicy scopes callers).

## Secrets bootstrap

Two 1Password items (fields named here; values added by the operator):

| Item (`vaults/Secrets/items/…`)        | Field             | Consumer                                                                                                                                                                             |
| -------------------------------------- | ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `investigator-agent-secrets`           | `litellm-api-key` | ModelConfig → cluster LiteLLM                                                                                                                                                        |
| `grafana-investigator-service-account` | `token`           | EgressPolicy → Grafana query-lane Authorization (pre-create as `API_CREDENTIAL` with any placeholder value; the ESO PushSecret overwrites it with the grafana-operator-minted token) |

## Access

- **kagent A2A endpoint**: `http://kagent-controller.kagent.svc.cluster.local:8083/agents/kagent/investigator-agent`
- **LiteLLM A2A entry**: `investigator-agent` in `litellm.yml` `agents:`
- **Hermes peer entry**: `a2a_agents.investigator-agent` in hermes `config.yaml`

## Troubleshooting

```bash
kubectl get agent investigator-agent --namespace kagent

# Agent runs execute in the shared kagent-default WorkerPool
kubectl get pods --namespace kagent -l ate.dev/worker-pool=kagent-default
kubectl logs --namespace kagent -l ate.dev/worker-pool=kagent-default --prefix

# EgressPolicy + its backing secret (the gateway reads the token from it;
# injection only happens inside the agent's own sandboxed egress path)
kubectl get egresspolicy investigator-egress -n kagent
kubectl get secret grafana-investigator-token -n kagent \
  -o jsonpath='{.data.token}' | base64 -d | wc -c
```

Assert-WARNINGS from dropped envelopes surface in the investigations
deployment's diagnostics; the findings alert lane surfaces alert-invocation
failures in the bridge logs (`alert-agent-invoke`, namespace `agent-tasks`).

## Known limitations

- **Static Grafana service-account token, no per-caller identity** — the
  token is Viewer-scoped (query-only), and attribution is record-level via the
  envelope `agent` object.
- **High-severity case re-trigger**: case opens with `severity_id >= 4` match
  the findings alert too; the playbook's dedupe step (continue, never re-open)
  is the loop guard.

## References

- **[Investigations deployment README](../../../security/tenzir/deployments/investigations/README.md)** — write-lane workload, Service, NetworkPolicy, bootstrap
- **[Investigations OCSF map](../../../security/tenzir/config/packages/homelab/operators/investigations/ocsf/README.md)** — envelope → OCSF contract
- **[grafana-homelab skill](../../../../03-services/observability/grafana/.agents/skills/grafana-homelab/SKILL.md)** — service accounts and token-to-1Password sync
- **[kagent Agent CRD](https://kagent.dev/docs/kagent/crds)** — Declarative agent schema
