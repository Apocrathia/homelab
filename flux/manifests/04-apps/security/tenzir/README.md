# Tenzir

> **Navigation**: [← Security](../README.md) | [Core node](./nodes/core/README.md) | [Tetragon node](./nodes/tetragon/README.md) | [Netflow node](./nodes/netflow/README.md) | [Investigations node](./nodes/investigations/README.md) | [Enrichment node](./nodes/enrichment/README.md) | [Introspection node](./nodes/introspection/README.md) | [Intel node](./nodes/intel/README.md) | [ClickHouse datalake](./clickhouse/README.md) | [Detections](./detections/README.md) | [v7 config](./config/README.md) | [v7 deployments](./deployments/README.md) | [.agents](./.agents/README.md) | [Upstream docs](https://tenzir.com/docs/)

Seven standalone Tenzir nodes in namespace `tenzir`; Tenzir has no
distributed mode, so each node is a process with its own pipelines and
no node-local storage, every write attests and INSERTs to ClickHouse
in-stream (per the "Tenzir CH-only stateless migration" plan,
delete-on-ship'd; git history). The [core node](./nodes/core/README.md) is the detection plane:
it normalizes kube-apiserver audit, authentik, fleet, and trivy feeds to
a unified OCSF bus, runs one sigma pass over it, and INSERTs every
write to ClickHouse in-stream. The [tetragon node](./nodes/tetragon/README.md) owns only the
tetragon export flood, and the [netflow node](./nodes/netflow/README.md)
owns only the NetFlow collector (UniFi exporters behind
`tenzir-ingest-lb`), so neither feed's lifecycle can starve or disturb
detection. The [investigations node](./nodes/investigations/README.md)
owns the agent investigations plane: case/evidence envelopes in,
`investigations.records` on ClickHouse out, an isolated blast radius the
detection plane never shares. The [enrichment
node](./nodes/enrichment/README.md) is the internal-reference-data
factory: it builds the curated lookup tables (fleet assets,
baselines) into ClickHouse for the other nodes to pull; its first
lane, the hourly Fleet host-inventory pull into `ocsf.fleet_assets`,
(the core node's loader is the consumer half).
The [introspection
node](./nodes/introspection/README.md) is the introspection plane:
every node ships its own pipeline diagnostics to Loki and Mimir
through its node-config lane pair (the introspection node's pair
covers its own pipelines; there is no central poller), and the node's
charter direction is inward detection:
scheduled volume/freshness passes over the ocsf.\* tables landing
operational findings.
The [intel node](./nodes/intel/README.md) is the CTI factory plane: its
opencti-taxii-factory-walk and opencti-taxii-factory-poll pipelines
pull OpenCTI's TAXII 2.1 indicator collection into the
`ocsf.OSINT_Inventory_Info` ClickHouse table (single pane: all CTI
reaches tenzir via OpenCTI) on the rc engine image, and
the core node's
[opencti-osint-loader](./nodes/core/pipelines/opencti-osint-loader.tql)
is the consumer half.

All seven nodes register into one hosted Tenzir Platform workspace
(app.tenzir.com) over a single outbound WebSocket. Pipelines run entirely
on the nodes; the events flowing through them never route through the
platform.

## The v6→v7 transition

The subtree is mid-migration from v6 (the seven nodes above) to v7:

- [`config/`](./config/README.md) — the **v7 source of truth** for pipeline
  content (pipelines, contexts, packages), synced to the platform by the
  `tenzir-config-sync` CI job. The v6 half (`nodes/`, `packages/`,
  `detections/`) is **frozen** until the GA flip: every change lands in
  `config/`.
- [`deployments/`](./deployments/README.md) — the live v7 platform workloads
  (`tenzir-v7-core`, running against `platform.tenzir.com`).

Host split during the window: v6 nodes register on `app.tenzir.com`, v7
(`config/` + `deployments/`) targets `platform.tenzir.com` — the two hosts
are not interchangeable.

## Architecture

Three planes: live detection runs in-node (feeds publish OCSF events onto
the bus, sigma evaluates them as they arrive); findings and events live in
the ClickHouse OCSF query store (per-class `ocsf.<Class_Name>` tables);
querying and alerting live in Grafana over the `ocsf-clickhouse`
datasource. Grafana owns notifications; there is no other findings
egress. The class taxonomy and the bus semantics live in
[`detections/README.md`](./detections/README.md).

The nodes write ClickHouse alone (in-stream attest + INSERT, no archive
rules), and the existing `s3://tenzir/ocsf/` archive stays untouched in the
rustfs bucket as frozen, unqueried history; deleting it is a separate
operator call. No backfill replays it into ClickHouse (the parquet history
has no value to preserve).

```mermaid
flowchart LR
    SRC["sources"] -->|"OTLP · HTTP · NetFlow"| IN[listener]

    subgraph NODE["tenzir node: one per role"]
        IN --> PARSE["parse (homelab TQL package)"]
        PARSE --> OCSF["normalize to OCSF"]
        OCSF --> BUS["ocsf topic (the bus)"]
        BUS --> SIGMA["sigma detection"]
        OCSF --> WRITE["in-stream attest + INSERT"]
        SIGMA --> WRITE
    end

    WRITE --> CH["ClickHouse ocsf.* tables<br/>(OCSF query store, the record)"]
    CH -.->|"queries"| GRAF["Grafana over ClickHouse<br/>(querying + alerting)"]
    NODE -.-> PLAT["Tenzir Platform"]
```

The chart is the whole topology for detection: feeders, the bus,
sigma, the in-stream attest + INSERT write path, and the Grafana query
plane, no node storage anywhere. The one agent-side consumer
is the [investigator agent](../../artificial-intelligence/agents/investigator/README.md)
(P-3): high-severity findings alert through Grafana with the `agent_invoke`
label ([findings alert rule](../../../03-services/observability/grafana/alerting/tenzir-findings.yaml))
and reach it via the bridge → homelab-agent delegation, and it works cases
against `investigations.records` + `ocsf.*` through the
[investigations node](./nodes/investigations/README.md)'s write and query lanes.

## Secrets

1Password item `tenzir-secrets` (`vaults/Secrets/items/tenzir-secrets`)
renders the `tenzir-secrets` Secret. Vault field labels are kebab-case
and the rendered Secret keys match them:

- `aws-access-key-id` / `aws-secret-access-key`: rustfs bucket-scoped
  user for the `tenzir` bucket; the ClickHouse cold tier reads them as
  `CH_S3_ACCESS_KEY_ID` / `CH_S3_SECRET_ACCESS_KEY` (the relocated store
  in [`clickhouse/`](./clickhouse/) reads them from this render; see the
  [rustfs bucket/user creation
  doc](../../../../../docs/infrastructure/rustfs-bucket-user-creation.md)
  for the original provisioning)
- `discord-webhook-url`: unused by the manifests; the vault field stays
  for the operator's off-repo use
- `authentik-events-token`: the ak-tenzir token for the core node's
  `authentik-pull` pipeline, minted by the tofu pair
  ([`crossplane.yaml`](./crossplane.yaml) +
  [`authentik.tf`](./authentik.tf)); the operator copies the key into the
  vault after the first apply
- `core-node-token` / `tetragon-node-token` / `netflow-node-token` / `investigations-node-token` /
  `enrichment-node-token` / `introspection-node-token` / `intel-node-token`: the
  pre-provisioned Tenzir Platform node tokens, one per node
- `opencti-taxii-token`: the OpenCTI TAXII 2.1 bearer token, written
  by the opencti lane, its SIEM-handoff checklist (the
  "Deploy OpenCTI threat-intelligence platform" issue, delete-on-ship'd;
  git history);
  the intel node's opencti-taxii-factory-walk and
  opencti-taxii-factory-poll pipelines read it
  (`TENZIR_SECRETS__OPENCTI_TAXII_TOKEN` on tenzir-node-intel)

The same item carries the ClickHouse credentials (the store's
`clickhouse-*` fields were consolidated onto this item):
`clickhouse-password` is the ClickHouse `tenzir` writer password six
nodes read as `TENZIR_SECRETS__CLICKHOUSE_PASSWORD`
: the direct `to_clickhouse` INSERT legs on core, tetragon, and
netflow, the factory INSERT legs on enrichment and intel, and
investigations' attest-verify findings leg.
`clickhouse-grafana-password` is the CHI `grafana` user's password, and
`clickhouse-investigations-{writer,reader}-password` carry the
investigations node's two ClickHouse users (see
[`secret.yaml`](./secret.yaml), the [`clickhouse/`](./clickhouse/)
users block, and the node README). The operator stages the values on
the vault item.

## Content

| Path                | Purpose                                                                                                            |
| ------------------- | ------------------------------------------------------------------------------------------------------------------ |
| `packages/homelab/` | TQL mapping package (`homelab`): OTLP parse, OCSF maps, the findings uid stamp, with tests                         |
| `packages/netflow/` | Vendored library `netflow` package: NetFlow v5/v9/IPFIX → OCSF Network Activity (netflow node ingest)              |
| `packages/stix/`    | Vendored library `stix` package: TAXII 2.1 fetch + STIX Indicator → OCSF OSINT Inventory Info (intel node factory) |
| `packages/tenzir/`  | Vendored library `tenzir` utilities: the OSINT pair (`update_context` / `enrich`) this lane wires core-side        |
| `clickhouse/`       | The ClickHouse datalake: CHI + Keeper CRs, extracted server config, the single-JSON-column investigations store    |
| `detections/sigma/` | Sigma rules evaluated over the bus: homelab starters (OCSF field paths) + vendored SigmaHQ kubernetes-audit corpus |
| `detections/yara/`  | YARA scaffold: pinned signature-base submodule plus a vendored subset; no consumer pipeline yet                    |

Everything ships as ConfigMaps (`configMapGenerator` in
[`kustomization.yaml`](./kustomization.yaml)) and mounts read-only into
the nodes' pods. Sigma hot-reloads rule files; mapping-package changes
need a pod restart.

### Running the package tests

From `flux/manifests/04-apps/security/tenzir/`:

```sh
TENZIR_BINARY="uvx tenzir@6.23.0" \
TENZIR_NODE_BINARY="uvx --from tenzir@6.23.0 tenzir-node" \
  uvx 'tenzir-test<3' packages/homelab packages/netflow packages/stix packages/tenzir
```

Pin both binaries to the deployed engine version (the node image lives in
the node HelmReleases); the runner banner confirms the pin on every run.
The homelab baselines regenerate clean at the deployed version (engines
before 6.21 lack the ocsf_derive/ocsf_cast deprecation warnings the
baselines carry, so the suite reds on older engines); the vendored
baselines stay byte-aligned to their upstream pins, so they red on
engines past the pin until the vendored refresh realigns them. Two
invocation contracts:

- `tenzir-test<3`: the 3.x harness line requires Tenzir 7 and drops the
  built-in `node` fixture; the 2.x line runs it for the `tenzir` package's
  `osint` and `detect/behavior/e2e` suites.
- Positional package dirs, not `--root packages`: satellite-project
  selection loads each package's `fixtures/` (the stix TAXII servers);
  `--root` leaves them unregistered and the taxii tests then fail with a
  misleading engine-side `cacert` error.

## Storage lifecycle

There is no node storage. Every mappable OCSF class attests and INSERTs
to the ClickHouse OCSF query store (per-class `ocsf.<Class_Name>`
tables) directly from the source pipeline; ClickHouse is the record.
The only in-flight state is in-memory: the 60s event-time sort window
that orders the attestation chain (batch ordering, not a storage tier)
and the node-local contexts. Core's Base Event fallback INSERTs with
the mappable classes; unmapped kinds never reach ClickHouse, the
source pipelines drop them at the class gate. The retired
`s3://tenzir/ocsf/` parquet archive stays untouched in the rustfs bucket
as frozen history (deleting it is a separate operator call). The
per-node lake PVCs, the `ocsf-archive` compaction rules, and the
15-minute transit window they served are gone with the stateless
migration (plan delete-on-ship'd; git history is the archive).

Detail lives in the node READMEs.
