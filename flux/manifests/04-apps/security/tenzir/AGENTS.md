# Tenzir subtree router

Seven standalone Tenzir nodes in namespace `tenzir`; the core node is
the detection plane, the tetragon node the flood isolate, the netflow
node the NetFlow collector isolate, the investigations node the agent
investigations plane, the enrichment node the internal-reference-data
factory (builds the fleet-assets and baselines lookup tables into
ClickHouse for the other nodes' loaders; one pipeline so far: the
hourly Fleet asset pull into `ocsf.fleet_assets`), the introspection
node the introspection plane (its local diagnostics lane pair ships its
own pipelines' diagnostics; every node ships its own pair since B1
and the central poller is retired; charter direction: scheduled inward
detection passes over the `ocsf.*` tables), and the intel node
the CTI factory plane (its opencti-taxii-factory-walk / -poll pipelines pull
OpenCTI TAXII threat intel into the ClickHouse OCSF store on the rc
engine; core's opencti-osint-loader is the consumer half). Narrative:
[`.agents/context/tenzir.md`](./.agents/context/tenzir.md); full story and
manifest wiring: [`README.md`](./README.md).

The v6→v7 transition is underway: v7 pipeline content (the source of
truth) lives in [`config/`](./config/README.md) — the v6 half is frozen,
every change lands there — and the v7 platform workloads live in
[`deployments/`](./deployments/README.md).

## Routing

Start at the [context hub](./.agents/context/README.md), then open the
module the task needs:

| If you're…                                   | Then read                                                    |
| -------------------------------------------- | ------------------------------------------------------------ |
| New to Tenzir in this repo                   | [`tenzir.md`](./.agents/context/tenzir.md)                   |
| Changing v7 pipelines, contexts, or packages | [`config/README.md`](./config/README.md)                     |
| Touching the v7 platform workloads           | [`deployments/README.md`](./deployments/README.md)           |
| Touching pipelines, bus, write path, metrics | [`architecture.md`](./.agents/context/architecture.md)       |
| Writing TQL operators or package tests       | [`packages.md`](./.agents/context/packages.md)               |
| Trusting a pipeline, test, or detection      | [`traps.md`](./.agents/context/traps.md)                     |
| Writing TQL or pipeline syntax               | [`tenzir` skill](./.agents/skills/tenzir/SKILL.md)           |
| Normalizing to OCSF classes                  | [`tenzir-ocsf` skill](./.agents/skills/tenzir-ocsf/SKILL.md) |

## Vendored skills

Reference docs for this stack, vendored from
[github.com/tenzir/skills](https://github.com/tenzir/skills) @
`568c838d6d32bfc734e0dd09967768f7eb54be9f` (2026-11-20), Apache-2.0:

| Skill                                                  | Covers                                                                         |
| ------------------------------------------------------ | ------------------------------------------------------------------------------ |
| [`tenzir`](./.agents/skills/tenzir/SKILL.md)           | Tenzir docs: TQL, operators, functions, deployment; integrations on tenzir.com |
| [`tenzir-ocsf`](./.agents/skills/tenzir-ocsf/SKILL.md) | OCSF schema: classes, objects, attributes, profiles                            |

Both are generated upstream (synced from tenzir.com docs): never
hand-edit; refresh by re-copying from the pinned-or-newer upstream commit
([refresh procedure](./.agents/skills/README.md)). They are local to this
subtree, not in the repo-root `.agents/skills/` pool, so they never land in
general agent context: agents arrive via the root `AGENTS.md` routing row.
Follow each skill's doc-map links on demand. Folder map:
[`.agents/README.md`](./.agents/README.md).
