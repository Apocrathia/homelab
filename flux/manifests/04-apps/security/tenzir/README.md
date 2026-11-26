# Tenzir

> **Navigation**: [← Security](../README.md) | [v7 config](./config/README.md) | [v7 deployments](./deployments/README.md) | [ClickHouse datalake](./clickhouse/README.md) | [Grafana dashboards](./grafana/README.md) | [.agents](./.agents/README.md) | [Upstream docs](https://tenzir.com/docs/)

Four Tenzir v7 deployments in namespace `tenzir` (engine pin
`v7.0.0-rc.8`), one pod each, registered into the hosted `homelab`
workspace on platform.tenzir.com. The deployment is the isolation unit
in v7: no per-pipeline subprocess walls or restart-on-error exist
inside one deployment, so the flood and blast-radius splits stay as
pod walls ([deployments/](./deployments/README.md)):

- [core](./deployments/core/): the detection plane, kube-apiserver
  audit, authentik, fleet osquery, and trivy feeds normalized onto one
  OCSF bus, one sigma pass over it, every write attested and INSERTed
  to ClickHouse in-stream. The enrichment, intel, and introspection
  factory lanes are merged in (fleet host inventory, OpenCTI TAXII
  intel, the attest-verify walks): low-frequency pulls sharing the
  detection pod.
- [tetragon](./deployments/tetragon/): the tetragon export flood
  alone, so its CPU and memory behavior cannot starve detection.
- [netflow](./deployments/netflow/): the UDP NetFlow collector alone
  (UniFi exporters behind the `tenzir-ingest-lb` pool IP).
- [investigations](./deployments/investigations/): the agent
  investigations plane: case/evidence envelopes in,
  `investigations.records` on ClickHouse out, a blast radius the
  detection plane never shares.

Pipeline content lives in [`config/`](./config/README.md), the source
of truth: four lanes, one platform branch each, assembled by the
`tenzir-config-sync` CI job on merge to main; every deployment
auto-deploys from its lane branch. The v6 world is gone from the
cluster: the seven-node `nodes/` tree and its HelmReleases are
deleted (the v6 to v7 migration path upstream is "planned, not
available yet", so the flip meant fresh v7 deployments, never in-place
node upgrades). The v6 `packages/` and `detections/` trees remain on
disk, unreferenced by anything live, awaiting a teardown MR; their
READMEs carry superseded notes pointing at the v7 sources.

## Architecture

Three planes: live detection runs in-deployment (feeds publish OCSF
events onto the bus, sigma evaluates them as they arrive); findings
and events live in the ClickHouse OCSF query store, one
`ocsf.events` table where class is a value (`class_uid`), not a DDL
object; querying and alerting live in Grafana over the
`ocsf-clickhouse` datasource ([grafana/](./grafana/README.md)).
Grafana owns notifications; there is no other findings egress.

The deployments write ClickHouse alone (in-stream attest + INSERT, no
archive rules). Every mappable event lands in `ocsf.events`; the
Distributed front shards inserts by `rand()` across the CHI's three
shard pods. Store shape, the single-copy rustfs trade, and the
retention horizons: [`clickhouse/README.md`](./clickhouse/README.md).
The one agent-side consumer is the [investigator
agent](../../artificial-intelligence/agents/investigator/README.md)
(P-3): high-severity findings alert through Grafana with the
`agent_invoke` label ([findings alert
rule](../../../03-services/observability/grafana/alerting/tenzir-findings.yaml)),
reach it via the bridge to homelab-agent delegation, and it works
cases against `investigations.records` + `ocsf.events`. Its read path
is Grafana (the ocsf-clickhouse datasource), operator decision
2026-11-26: the v6 node REST query lane died with the v6 tree, and the
wiring follow-up is
[`docs/issues/investigator-ocsf-read-path-grafana.md`](../../../../../docs/issues/investigator-ocsf-read-path-grafana.md).

```mermaid
flowchart LR
    SRC["sources"] -->|"OTLP · HTTP · NetFlow"| IN[listener]

    subgraph DEP["tenzir deployment: one per lane"]
        IN --> PARSE["parse (homelab TQL package)"]
        PARSE --> OCSF["normalize to OCSF"]
        OCSF --> BUS["ocsf topic (the bus)"]
        BUS --> SIGMA["sigma detection"]
        OCSF --> WRITE["in-stream attest + INSERT"]
        SIGMA --> WRITE
    end

    WRITE --> CH["ClickHouse ocsf.events<br/>(OCSF query store, the record)"]
    CH -.->|"queries"| GRAF["Grafana over ClickHouse<br/>(querying + alerting)"]
    DEP -.-> PLAT["Tenzir Platform<br/>(config branches, secrets)"]
```

The chart is the whole topology for detection: feeders, the bus,
sigma, the in-stream attest + INSERT write path, and the Grafana query
plane. No deployment-local storage anywhere; the S3 store prefix per
deployment (`s3://tenzir/deployments/<lane>`) carries platform state
(secret buffering, contexts), not event data.

## Secrets

1Password item `tenzir-secrets` (`vaults/Secrets/items/tenzir-secrets`)
renders the `tenzir-secrets` Secret. Vault field labels are kebab-case
and the rendered Secret keys match them. Fields the manifests consume:

- `aws-access-key-id` / `aws-secret-access-key`: rustfs bucket-scoped
  user for the `tenzir` bucket. Both consumers read this one render:
  the CHI (`CH_S3_ACCESS_KEY_ID` / `CH_S3_SECRET_ACCESS_KEY`, the
  S3-only storage policy) and the four v7 deployments (`AWS_*`, their
  platform S3 store). See the [rustfs bucket/user creation
  doc](../../../../../docs/infrastructure/rustfs-bucket-user-creation.md)
  for the original provisioning.
- `core-deployment-key` / `tetragon-deployment-key` /
  `netflow-deployment-key` / `investigations-deployment-key`: the
  platform deployment keys, one per lane, each mounted read-only at
  `/etc/tenzir/deployment.key` by its pod.
- `clickhouse-password` (the CHI `tenzir` writer),
  `clickhouse-grafana-password` (the CHI `grafana` datasource user),
  `clickhouse-investigations-{writer,reader}-password` (the
  investigations pair): the CHI users block injects these into
  `users.d` ([`clickhouse/cluster.yaml`](./clickhouse/cluster.yaml)).
- `authentik-events-token`: the ak-tenzir token for the core lane's
  `authentik-pull` pipeline, minted by the tofu pair
  ([`crossplane.yaml`](./crossplane.yaml) +
  [`authentik.tf`](./authentik.tf)); the operator copies the key into
  the vault after the first apply.
- `discord-webhook-url`: unused by the manifests; the vault field stays
  for the operator's off-repo use.

The pipeline-facing secrets are platform-managed instead of
env-rendered: the operator sets `clickhouse-password`,
`authentik-events-token`, `opencti-taxii-token`, `fleetdm-token`,
`investigations-writer-password`, and `investigations-reader-password`
as workspace secrets (`tenzir secret set`, values staged from the same
vault item), and pipelines resolve them with `secret(...)`
platform-side. The v6-era node tokens and the `investigations-api-token`
field stay on the vault item unrendered by anything live (operator
state; cleanup rides the v6 teardown).

## Content

| Path           | Purpose                                                                                                         |
| -------------- | --------------------------------------------------------------------------------------------------------------- |
| `config/`      | v7 source of truth: four lane dirs (`lanes/<lane>/pipelines/` + `contexts/`), shared `packages/`, package tests |
| `deployments/` | The four v7 platform workloads (Deployment + Service + SA per lane, one S3 store prefix each)                   |
| `clickhouse/`  | The ClickHouse datalake: CHI (3 shards x 1 replica, S3-only rustfs policy), extracted server config             |
| `grafana/`     | The five Tenzir dashboards over the `ocsf-clickhouse` datasource                                                |
| `packages/`    | Frozen v6 tree, unreferenced, awaiting teardown MR (superseded note at its README)                              |
| `detections/`  | Frozen v6 tree, unreferenced, awaiting teardown MR (superseded note at its README)                              |

Sigma rules are package constants
([`config/packages/homelab/constants.tql`](./config/packages/homelab/constants.tql)):
the v7 sigma operator takes `rules=` inline because the configuration
archive ships no readable filesystem path for package data files.
Edit a rule there and the next lane-branch sync ships it.

### Running the package tests

From `flux/manifests/04-apps/security/tenzir/`:

```sh
TENZIR_BINARY="uvx tenzir@7.0.0rc8 run" \
  uvx 'tenzir-test<3' config/packages/homelab
```

Pin the runner to the deployed engine version (the deployment images
in [`deployments/*/deployment.yaml`](./deployments/) are the source of
truth; the PyPI version string drops the docker tag's dashes).
Invocation contracts, the `run` suffix, and baseline regeneration:
[`config/packages/homelab/tests/README.md`](./config/packages/homelab/tests/README.md).

## Storage lifecycle

There is no deployment-local event storage. Every mappable OCSF class
attests and INSERTs to `ocsf.events` directly from the source
pipeline; ClickHouse is the record. The only in-flight state is
in-memory: the 60s event-time sort window that orders the attestation
chain, and the deployment-local contexts (lookup tables the platform
persists to the deployment's S3 store prefix). Unmapped kinds never
reach ClickHouse: the source pipelines drop them at the class gate.
Retention lives in ClickHouse: `ocsf.events` partitions by
`(class_uid, month)` with DELETE horizons of 400 days (90 for Network
Activity, class 4001); `investigations.records` has no TTL by design.

The retired `s3://tenzir/ocsf/` parquet archive and the v6-era
ClickHouse layout die at the cutover runbook
([`clickhouse/README.md`](./clickhouse/README.md), operator-gated):
fresh slate, data forfeit by plan.

Detail lives in the lane READMEs
([`config/lanes/*/README.md`](./config/lanes/)) and the store README.
