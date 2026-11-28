# Git Agent

> **Navigation**: [← Back to Agents README](../README.md)

## Overview

Git platform agent for GitHub and GitLab repository management.

## Configuration

The behavior lives in the `AgentTemplate` CR (`agenttemplate.yaml`) in the
`kagent` namespace (the consolidated agent fleet); `agent.yaml` is a thin
`Agent` wrapper on the chart Harness. Model wiring in `modelconfig.yaml`; MCP
tools via `remotemcpserver.yaml` — all in `kagent`. homelab-agent binds this
agent as a same-namespace subAgent tool.

## Tools

- **github-mcp**: GitHub API integration (direct RemoteMCPServer to the
  in-cluster server)
- **gitlab-mcp**: GitLab API integration via LiteLLM's MCP gateway
  (`http://litellm-mcp.litellm.svc.cluster.local:4000/mcp/gitlab`), which fronts
  the official GitLab MCP server (`https://gitlab.com/api/v4/mcp`) and holds
  its credential. The URL rides the session-affinity Service
  ([mcp-affinity-service.yaml](../../litellm/mcp-affinity-service.yaml)):
  LiteLLM keeps MCP session state
  per worker, and kagent's client rejects the session-id re-mint a
  round-robin hop causes, so each calling pod is pinned to one broker
  worker. LiteLLM prefixes every tool name with the server alias, so
  the whitelists and prompts use `gitlab-<tool>` names.

## Capabilities

- Repository and code search
- Issue and pull/merge request management
- CI/CD pipeline status
- Branch and commit operations
- Release management
- **MR change-summary**: posts the self-updating `<!-- mr-change-summary -->` comment on MRs (see [.gitlab/README.md](../../../../../../.gitlab/README.md#mr-change-summary)). The GitLab CI job `mr-change-summary` invokes the dedicated `mr-summary-agent` below; `git-agent` keeps the skill for ad-hoc runs. Protocols live in the respective `systemMessage` ("MR Change Summary" section).

## mr-summary-agent

Dedicated CI-only agent for MR change summaries (same namespace, separate
`Agent`/`ModelConfig`: `summary-agent.yaml` + `summary-modelconfig.yaml`).

- **Purpose**: the GitLab CI job `mr-change-summary` invokes this agent directly
  over A2A (kagent controller) with a pre-filtered diff — version-pin hunks,
  changed-files list, numstat list — and it upserts the
  `<!-- mr-change-summary -->` comment.
- **Model**: `glm-5.3-prime` (same upstream as git-agent) with low reasoning
  effort set natively on its ModelConfig (`spec.openAI.reasoningEffort: low`)
  — cuts the CI job from 3-30 min of high-effort reasoning to minutes. No
  fallbacks; the job is `allow_failure`.
- **Why separate from git-agent**: `git-agent` has four other consumers
  (dependency-review CronJob, homelab-agent, hermes-agent, the LiteLLM A2A
  proxy) that need its full prompt and default reasoning effort. This agent
  carries only the MR Change Summary skill and a trimmed tool whitelist.
- **Not exposed**: deliberately absent from hermes-agent config and the
  LiteLLM `agents:` A2A proxy list — CI talks to kagent directly.
- **Secrets**: reuses `kagent-secrets` (same LiteLLM API key); see
  [Secrets](#secrets) below.

> **Deploy-order note**: until Flux deploys these manifests, the
> `mr-change-summary` job on the introducing MR itself will 404 on the new
> A2A URL; `allow_failure: true` absorbs it.

## Secrets

Requires 1Password item `git-agent-secrets` in Secrets vault with:

| Field             | Description     |
| ----------------- | --------------- |
| `litellm-api-key` | LiteLLM API key |

Also syncs `github-mcp-secrets` into `kagent` as `github-mcp-client-secrets`.
The git-agent RemoteMCPServer sends that value as the `Authorization` header on
every call to github-mcp (the MCP server itself stores no PAT).

| Field           | Description                                                           |
| --------------- | --------------------------------------------------------------------- |
| `authorization` | GitHub PAT **including the `Bearer ` prefix** (e.g. `Bearer ghp_...`) |

The gitlab-mcp RemoteMCPServer authenticates to LiteLLM with
`kagent-secrets`/`litellm-mcp-authorization` — the full
`Authorization` header value (`Bearer ` + the LiteLLM master key), because
`headersFrom` injects verbatim and LiteLLM's MCP endpoint requires the Bearer
scheme (the bare `litellm-api-key` the ModelConfigs use gets
401 `authentication_required` here; their OpenAI client adds the prefix
itself). kagent holds no GitLab credential: the fine-grained PAT lives in
`litellm-secrets` (`gitlab-mcp-pat`, wired as `GITLAB_MCP_PAT`). Operator
prerequisites outside git (both landed 2026-11-28): the top-level group
`apocrathia-labs` carries the MCP client-access gate (user namespaces like
Apocrathia have no such setting), and the fine-grained PAT (MCP tool
resource, Execute) is minted into `litellm-secrets`stream
(403 insufficient_scope from gitlab.com).

## Troubleshooting

```bash
# Check agent status
kubectl get agents git-agent --namespace kagent

# Controller logs (substrate agents run on the shared worker pool)
kubectl logs --namespace kagent deployment/kagent-controller -f
```

## References

- **[GitHub MCP Server](../../mcp-servers/github/README.md)** - GitHub integration
- **[Official GitLab MCP server](https://docs.gitlab.com/user/model_context_protocol/mcp_server/)** - upstream behind LiteLLM's `mcp_servers.gitlab`
- **[LiteLLM MCP gateway](https://docs.litellm.ai/docs/mcp)** - what kagent's gitlab-mcp points at
