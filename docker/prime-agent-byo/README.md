# prime-agent BYO harness image

Container image that runs [prime-agent](https://github.com/PrimeIntellect-ai/prime-agent)
as a kagent `byo` harness. It implements kagent's A2A gRPC contract and maps
the AgentTemplate onto prime-agent's headless mode.

> **Navigation**: [← Back to the kagent manifests](../../flux/manifests/04-apps/artificial-intelligence/kagent/prime-agent)

The bridge imports kagent's runtime helper from the v1.0.1 tag commit
(`github.com/kagent-dev/kagent/go` has no semver tags, so `go.mod` pins the
pseudo-version). Keep it on the same release as the controller: the helper
reads the bootstrap bundle the controller of that release writes.

## What it does

- Serves `lf.a2a.v1.A2AService` over gRPC on port 80 and `GET /readyz` on
  port 8081 via kagent's `go/adk/pkg/app` helper (v1.0.1).
- Materializes the revision bootstrap bundle to `/config`, then reads
  `config.json` and `agent-card.json`.
- Writes prime-agent's `settings.json` and `models.json` from the compiled
  `ModelConfig`: provider endpoint, model id, MCP servers, tool allowlists.
  The API key stays a placeholder; kagent's egress gateway injects the real
  credential.
- Maps the AgentTemplate instruction onto `--append-system-prompt`. It never
  replaces prime-agent's base prompt.
- Runs one `prime-agent --mode json -p` turn per A2A task, resuming the
  session id persisted under `/data/prime/contexts/`. Substrate discards
  process memory at every turn boundary (Data-scope snapshots), so the
  session id is the continuity.

## Build and push

The Harness rejects a tag, so the workflow is: build, push, resolve the
manifest digest, pin it in `harness.yaml`.

```bash
cd docker/prime-agent-byo
docker buildx build --platform linux/amd64 \
  -t registry.gitlab.com/apocrathia/homelab/prime-agent-byo:0.1.0 --push .
docker buildx imagetools inspect \
  registry.gitlab.com/apocrathia/homelab/prime-agent-byo:0.1.0 \
  | awk '$1 == "Digest:" { print $2; exit }'
```

Then replace `@__IMAGE_DIGEST__` in
`flux/manifests/04-apps/artificial-intelligence/kagent/prime-agent/harness.yaml`.

## What maps from the AgentTemplate

| kagent                            | prime-agent                                  |
| --------------------------------- | -------------------------------------------- |
| `modelConfig`                     | `models.json` provider + `--model`           |
| `systemPrompt` / `promptTemplate` | `--append-system-prompt`                     |
| `tools[].mcp` (HTTP/SSE)          | `settings.json` `mcpServers` (`type: http`)  |
| `tools[].mcp` (stdio)             | `settings.json` `mcpServers` (`type: stdio`) |
| `tools[].mcp.tools`               | `enabledTools`                               |
| `description`                     | agent card (kagent-compiled)                 |
| `tools[].subAgent`                | **not mapped** (v1)                          |
| `skills` / `plugins`              | **not mapped** (v1)                          |
| `outputSchema`                    | rejected by the `byo` harness                |

## Known limits

- **Subagents**: kagent compiles them in-process with their own model and tool
  set. prime-agent's `rlm.spawn` children inherit the parent's tools. Map them
  to A2A calls (the homelab `a2a` extension) before moving `homelab-agent`.
- **Tool approval**: `requireApproval` is ignored. prime-agent has no approval
  surface in print mode.
- **Token passthrough**: `token_passthrough` is ignored. Use an
  `actorJWT`-backed RemoteMCPServer or a header from the egress policy.
- **Runtime Python installs** land on the image layer and do not survive a
  suspend. The kernel venv is baked; add packages to the Dockerfile.
- **Warm start**: the first Python use after a resume may rebuild the kernel
  venv if the bootstrap marker drifted. Keep the venv on the image and avoid
  adding skills at runtime.

## Local checks

```bash
go test ./...
go vet ./...
docker build --platform linux/arm64 -t prime-agent-byo:dev .
```
