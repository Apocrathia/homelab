# self-improvement

> **Navigation**: [← Back to Agent Tasks README](../README.md)

## Overview

Every hour, a **fresh agent runs one full iteration of the self-improve
loop**: find work, pick ONE AFK-safe item, implement it via the GitLab
API, ship a merge request, and record the outcome. This is v2, correcting
v1 (the first commit of this MR): the operator's ask was never the hourly
supervisor — it was the self-improvement agent itself, autonomously working
the process of `/skill:self-improve` every hour. v1's supervision layer
(triage + a queue of operator-owned next actions) is gone; its queue issue
becomes the agent's own **work log and claim surface**.

| Layer             | Owner                                | Does                                                              |
| ----------------- | ------------------------------------ | ----------------------------------------------------------------- |
| cluster (this)    | `self-improvement` CronJob, hourly   | find → pick → implement → MR (CI-gated) → work log                |
| laptop / sessions | checkout-backed prime-agent sessions | local-toolchain laps: worktrees, kustomize build, protected paths |

## The ported loop (skill → cluster agent)

Ported from
[`.agents/skills/self-improve/SKILL.md`](../../../../../../.agents/skills/self-improve/SKILL.md)
("What one lap is", "Picking a brief"), with
[`find-work`](../../../../../../.agents/skills/find-work/SKILL.md) tiers
and autonomous gates, and the
[development loop](../../../../../../.agents/context/development-loop.md)
state machine. Each skill step and its cluster-side shape:

| Skill step                         | Cluster-side shape (what changed)                                                                                                                                                                                                                                                                                                              |
| ---------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. Discover (find-work, read-only) | Fact sheet pre-collected by the runner (open MRs with pipeline/merge/thread state, merged-since-last, failed default-branch pipelines) + the agent's own read-only GitLab reads (issues ledger `docs/issues/`, plans, research) via git-agent; k8s-agent for cluster state. No Flux/Grafana scouts: the A2A lane has no kube context for them. |
| 2. Pick (one brief, AFK gates)     | Walk ranked candidates, first eligible wins; same gates (no `slice: hitl`, no alignment rows, no protected paths, dedupe, empty-pass valid). ONE item per tick (run-loop's "one lap max per session").                                                                                                                                         |
| 3. Execute (implement-change)      | No local checkout → GitLab API: branch `agent/<type>-<slug>` from default-branch HEAD, file commits via the repository API, one MR per lap, thin slice.                                                                                                                                                                                        |
| 4. Review (review-loop)            | Local gates don't exist cluster-side → **the MR's CI pipeline is the review gate** (see below).                                                                                                                                                                                                                                                |
| 5. Reconcile docs                  | Same MR: delete satisfied issue files (ledger delete-on-ship rule).                                                                                                                                                                                                                                                                            |
| 6. Reconcile context               | **Stays with prime sessions** — `.agents/**` is a protected path; the cluster agent never edits it.                                                                                                                                                                                                                                            |
| 7. Ship (ship-work)                | The MR is the ship: MR authoring is pre-authorized for these laps (operator's standing approval). `watch-mr` is the cron itself: maintain-eligible own MRs (red CI, conflicts, threads) gate new work next tick.                                                                                                                               |
| 8. Retrospective / clock-out       | The work-log entry is the retro (outcome + evidence + next). No worktree to tear down; branch dies at merge.                                                                                                                                                                                                                                   |
| 9. Loop                            | The CronJob fires hourly; each tick is a fresh agent — the skill's "new session after a full lap", for free.                                                                                                                                                                                                                                   |

## Authority and hard bans

- **MR authoring: yes.** The operator's standing full approval to ship MRs
  extends to this agent's laps. It works only from `agent/*` branches.
- **Never merge or approve** any MR — the operator merges, always.
- **Never mutate the cluster** (no `kubectl apply`/`delete`, no
  `flux reconcile`); read-only inspection is fine.
- **Never edit protected paths**: `.agents/**`, `.claude/**`,
  `.prime/agent/**`, `AGENTS.md`, `CLAUDE.md`, `talos/**`,
  `helm/generic-app/**`, `flux/manifests/01-bootstrap/**`.
- **Never invent facts**; empty-pass when nothing is pickable.

The full set lives in `prompts/task.md` (the agent reads it every tick);
the runner enforces the writable surface (the work-log issue only) and
verifies the claimed MR exists in the `agent/*` lane before logging it.

## The CI gate story

The MR pipeline is the review gate — grounded in what this repo's CI
actually runs on `merge_request_event` pipelines
([`.gitlab-ci.yml`](../../../../../../.gitlab-ci.yml)):

| Job              | Hard gate (`allow_failure: false`) | Covers                                                                                                                            |
| ---------------- | ---------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| `pre-commit`     | yes                                | yamllint `--strict`, Prettier, kube-linter (flux/), gitleaks, YAML checks, shellcheck, context-links                              |
| `gitleaks`       | yes                                | MR commit range, secret scan                                                                                                      |
| `kube-linter`    | yes (flux/helm changes)            | manifest security lint                                                                                                            |
| `trivy`          | yes (flux/helm YAML changes)       | IaC misconfig, CRITICAL/HIGH                                                                                                      |
| `semgrep`        | yes (py/go/js/ts changes)          | SAST on MR-introduced findings                                                                                                    |
| `kustomize-diff` | **no** (`allow_failure: true`)     | renders `kustomize build` into an MR comment; a build failure writes `# Build failed` into the comment instead of failing the job |

**Honest gap, flagged:** `kustomize build` is not a hard CI gate. An MR
with a broken kustomization (bad generator path, missing file reference)
can go green. Consequences, carried in the task prompt:

- The agent prefers change classes CI hard-gates (YAML values under
  `flux/`, docs, ledger files).
- Any change touching a `kustomization.yaml` or files it references must
  state the expected render in the MR body, flagged for the operator's
  merge check (the `kustomize-diff` comment is where a break shows).
- Structural manifest changes that need a real render check belong to
  prime sessions (they run `kustomize build` locally).

## What one tick does

1. **Find the work-log issue** (GitLab, label `self-improvement`);
   create it on first run. The issue body is machine-owned state.
2. **Collect facts** (GitLab REST, deterministic): open MRs with
   head-pipeline status, unresolved-thread counts, and merge state; MRs
   merged since the last `checked-at:` marker; failed pipelines on the
   default branch; the prior log body (claims + iterations).
3. **Iterate** (homelab-agent over kagent A2A, multi-turn): the ported
   loop above. `MAX_TURNS=8`, `HTTP_TIMEOUT_S=600`, 30m job deadline.
4. **Verify**: the runner validates the returned iteration JSON and
   checks the claimed MR exists and lives in the `agent/*` lane;
   unverified claims are marked and de-linked, not logged as fact.
5. **Publish**: rewrite the work-log issue body in place. Edit history is
   the archive. On A2A failure the prior log stands and the job exits 1.

Turn sizing, honestly: 8 turns × 600s worst-case exceeds the 30m deadline
on purpose. The deadline is the real bound; a deadline kill costs only the
log row — MRs are durable GitLab state, and the next tick re-derives the
claim from the board. 600s per turn (vs the sweeps' 300s judgment budget)
gives implementation turns room for minutes of MCP tool work; typical
iterations finish in 2-4 turns.

Busy sessions: a deadline kill can orphan the server-side A2A task, and
kagent keeps rejecting new input ("input was not accepted; retry after the
session becomes available") until it drains — the 2026-11-23 16:11Z tick
died on exactly that at 3m16s, both pods, while the orphan ran ~34 min
more. The runner now waits that rejection class out in-process:
re-attempting acceptance every 60s, up to `SESSION_WAIT_BUDGET_S` (40m
default, the observed drain plus margin; the job deadline bounds
everything). Every other transport error still fails fast, and
`backoffLimit` stays 1 — the in-runner wait replaces the re-pod path for
this class.

```text
:11  self-improvement         (homelab-agent)  one iteration, hourly
:23  dependency-review-sweep    (git-agent)      verdicts, labels, approvals
:47  dependency-merge-sweep     (homelab-agent)  merge green, triage the rest
```

## The work log (claim surface)

One GitLab issue in `Apocrathia/homelab`, titled **Agent work log**, label
`self-improvement`. Every tick rewrites the body:

- `checked-at:` — state marker; also the merged-since window start
- `claim:` — the current claim (branch, MR, taken-at) or `none`
- **Coordination** — the rules, for prime sessions and the operator
- **Current claim** / **Iterations** — newest first, capped at 15 rows;
  prior rows live in the issue edit history
- **Escalations** / **Next actions** — operator-owned steps only

Coordination rules (this lap overlaps prime sessions working the same
queue):

- The cluster agent claims by writing this log; it works only from
  `agent/*` branches, one item per tick.
- A claim with no MR movement for 24 hours is stale; the next tick may
  retake or drop it.
- Prime sessions: check this log and open `agent/*` MRs before picking
  the same slice (their find-work dedupe already checks open MRs; this
  log adds the claimed-but-not-yet-MR window). They do not write claims
  here — their branches and MRs are the visible claim.

Job logs are not durable (`successfulJobsHistoryLimit: 1`); Discord is
notify-only by repo convention; the issue is the durable home. The repo
convention "agents do not create GitLab issues unless the operator asks"
is satisfied by this lap being that ask: one machine-owned log issue,
created once.

## Why this shape (the run-loop lesson)

`run-loop-agent-invoke/` is the prior attempt at a constant in-cluster
loop: born suspended and never enabled (123 days, zero fires). Its
ceiling was `mode=scout` — in-cluster A2A has no git checkout, so it
could only post Discord summaries and propose issues the operator had to
file by hand. No durable output, no authority, nothing worth enabling.

v2 clears both ceilings with what the cluster does have: the GitLab API
(homelab-agent → git-agent → gitlab MCP with `repositories` toolset:
branch, commit, MR authoring) and CI as the validation gate. The output
is durable (MRs + the work log), the authority is real (MR authoring,
pre-authorized), so the job ships **live** (`suspend: false`) with work
worth doing every hour. What the cluster cannot gate (renders,
protected-path context, local toolchain) stays with prime sessions by
design, not by omission.

## Configuration

| env                     | default                     | notes                                             |
| ----------------------- | --------------------------- | ------------------------------------------------- |
| `A2A_URL`               | homelab-agent               | empty = no iteration, job fails                   |
| `GITLAB_TOKEN`          | `dependency-review-secrets` | runner needs MR/pipeline reads + issue read/write |
| `MAX_TURNS`             | `8`                         | max `message/send` calls                          |
| `HTTP_TIMEOUT_S`        | `600`                       | per-turn A2A read timeout                         |
| `SESSION_WAIT_BUDGET_S` | `2400`                      | per-send cap on waiting out a busy agent session  |
| `DRY_RUN`               | `false`                     | log the work-log update, write nothing            |

The runner token and the agent's gitlab-MCP PAT are the SAME credential
(one vault item, `api` scope — shared with the dependency sweeps). The
separation is enforced by the runner's call surface, not the token: its
GitLab client implements board reads + work-log issue read/write only,
with no MR-write/merge/approve endpoints, and the task prompt bans
them outright. A genuinely scoped runner token (no merge/approve
scope) is the hardening follow-up if wanted — operator-minted, one new
vault field.

## Suspend / resume

```yaml
spec:
  suspend: true # in cronjob.yaml; Flux applies on the next reconcile
```

```bash
kubectl get cronjob self-improvement -n agent-tasks
kubectl get jobs -n agent-tasks
kubectl logs -n agent-tasks job/<job-name>
```

Ships `suspend: false` (live) — the point of the lap. The first fire
lands within the hour of the merge rolling out and creates the work-log
issue on its first successful tick.

## Post-merge verify

1. `kubectl get cronjob self-improvement -n agent-tasks` — schedule
   `11 * * * *`, not suspended, last schedule sane.
2. After the first tick: a job in `agent-tasks` completed, and the
   **Agent work log** issue exists (label `self-improvement`) with a
   `checked-at:` line from this runner.
3. `kubectl logs -n agent-tasks job/<job-name>` ends with
   `done: outcome ...`.
4. If the first tick found eligible work: an open MR from an `agent/*`
   branch with its CI pipeline running or green.
