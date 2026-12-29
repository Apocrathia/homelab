# `.agents/context/`

Sixty-second model of this repository, plus the map of context modules. Full
stack story: [`README.md`](../../README.md). Start here, then open the module
your task needs ([`loading.md`](./loading.md) for load vs skip).

## What this is

A home Kubernetes cluster on Talos, managed with Flux GitOps. Manifests in
`flux/` are the source of truth for tunable config. Fun, learning, and fewer
manual chores. Not a fake enterprise platform.

## Shape of the tree

| Area              | What lives there                                                                               |
| ----------------- | ---------------------------------------------------------------------------------------------- |
| `talos/`          | Node OS / machine config                                                                       |
| `flux/manifests/` | Cluster workloads and bootstrap (GitOps)                                                       |
| `helm/`           | Charts (including shared `generic-app`)                                                        |
| `terraform/`      | OpenTofu/Terragrunt for Proxmox VMs and related infra                                          |
| `fleet/`          | Fleet DM GitOps YAML (org settings, policies; applied via `fleetctl gitops` CI)                |
| `ansible/`        | Host GitOps for non-Kubernetes Linux hosts (playbooks, roles, CI)                              |
| `third-party/`    | Git submodules: SigmaHQ sigma rules, YARA signature-base                                       |
| `secrets/`        | Local operator secrets (gitignored credentials; not GitOps CRs)                                |
| `scripts/`        | Operator helper scripts                                                                        |
| `docs/`           | Human docs + agent ledgers (`issues/`, `plans/`, `research/`); no tunable limits/versions here |
| `.gitlab/`        | GitLab CI/CD pipelines and related config                                                      |
| `.agents/`        | Portable agent config (this tree)                                                              |
| `.claude/`        | Claude Code adapter: discovery symlinks                                                        |
| `.prime/`         | Prime Agent adapter: generated always-on rule surface                                          |
| `.scratch/`       | Throwaway renders and dumps (gitignored)                                                       |
| `.worktrees/`     | Linked git worktrees for agent edits (gitignored; see [`worktrees.md`](../rules/worktrees.md)) |

## Nested `.agents/` trees

App folders can carry their own `.agents/` tree: a nested `AGENTS.md`
router plus `context/` modules and/or vendored `skills/`, isolated from the
root skill pool and loaded only when working inside that subtree. Four
instances so far:

- Grafana tooling, the first folder-scoped module with a hand-authored skill:
  [`flux/manifests/03-services/observability/grafana/AGENTS.md`](../../flux/manifests/03-services/observability/grafana/AGENTS.md)
- Renovate, context-only with no skills yet:
  [`flux/manifests/03-services/renovate-operator/AGENTS.md`](../../flux/manifests/03-services/renovate-operator/AGENTS.md)
- Tenzir stack, the first vendored upstream-skills instance:
  [`flux/manifests/04-apps/security/tenzir/AGENTS.md`](../../flux/manifests/04-apps/security/tenzir/AGENTS.md)
- Fleet MDM tree: [`fleet/AGENTS.md`](../../fleet/AGENTS.md)

## How agents should behave here

Permissions and hard stops: root [`AGENTS.md`](../../AGENTS.md) and
[`constraints.md`](./constraints.md). Tone (yes, including profanity):
[`voice.md`](./voice.md). Domain detail is in [`../rules/`](../rules/README.md)
(Flux, Helm, Talos, secrets); other agents should still follow the constraints
and the skill they invoked.

## Modules

Reconcile this inventory when adding or removing modules
([`reconcile-context`](../skills/reconcile-context/SKILL.md)).

| File                                                 | Purpose                                                 | If wrong                                      |
| ---------------------------------------------------- | ------------------------------------------------------- | --------------------------------------------- |
| [`README.md`](./README.md)                           | Hub: orientation + this map                             | Agents miss the entrypoint                    |
| [`loading.md`](./loading.md)                         | Load vs skip                                            | Context bloat or missing cues                 |
| [`context-management.md`](./context-management.md)   | Keep the window thin: compact / fork / delegate / write | Fat context, lost state                       |
| [`constraints.md`](./constraints.md)                 | Non-negotiables                                         | Unsafe cluster or GitOps behavior             |
| [`traps.md`](./traps.md)                             | Recurring footguns                                      | Repeat known failures                         |
| [`nomenclature.md`](./nomenclature.md)               | Naming vocabulary                                       | Inconsistent resource / path names            |
| [`tools.md`](./tools.md)                             | MCP and CLI preferences                                 | Wrong tool, noisy ops                         |
| [`questions.md`](./questions.md)                     | How to ask the operator                                 | Markdown question walls / guessing            |
| [`voice.md`](./voice.md)                             | Chat tone + doc prose                                   | Sterile or fake-corporate agents              |
| [`output.md`](./output.md)                           | How agents structure replies                            | Unreadable dump replies                       |
| [`development-loop.md`](./development-loop.md)       | Find → rank → Launch brief → ship                       | Agents invent busywork or skip stop gates     |
| [`agent-orchestration.md`](./agent-orchestration.md) | Hermes / A2A need→agent vs MCP fallback                 | Wrong namespace, invented agents, no fallback |
| [`vertical-slices.md`](./vertical-slices.md)         | How to size plans / briefs / MRs                        | Horizontal layer dumps                        |
| [`learning-loop.md`](./learning-loop.md)             | Patterns → rules → enforcement                          | Lessons lost; no promotion path               |
| [`enforcement.md`](./enforcement.md)                 | Hooks/CI over hope                                      | Rules without mechanical teeth                |

This README is excluded from "must appear in every routing row"; it is the map.

## Living context

When the repo changes in a way that makes a module wrong, update the module in
the same change. If you spot drift you cannot fix now, leave an HTML comment:

```html
<!-- drift: short note about what moved -->
```

Stale context text is worse than none: it is confidently wrong. Use
[`reconcile-context`](../skills/reconcile-context/SKILL.md) to sync.
