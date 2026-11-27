# Tenzir subtree router

Four Tenzir v7 deployments in namespace `tenzir` (engine pin
`v7.0.0-rc.8`), one pod each, on the hosted `homelab` workspace at
platform.tenzir.com: the core deployment is the detection plane plus
the enrichment / intel / introspection factory pipelines merged in, the
tetragon deployment the flood isolate, the netflow deployment the
NetFlow collector isolate, the investigations deployment the agent
investigations plane. The deployment is the isolation unit in v7; the
v6 seven-node tree and its HelmReleases are deleted. Pipeline content
lives in [`config/`](./config/README.md) (the source of truth, synced
one branch per deployment by the `tenzir-config-sync` CI job); the platform
workloads live in [`deployments/`](./deployments/README.md). Narrative:
[`.agents/context/tenzir.md`](./.agents/context/tenzir.md); full story
and manifest wiring: [`README.md`](./README.md).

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
