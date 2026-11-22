# Knowledge Agent

> **Navigation**: [← Back to Agents README](../README.md)

## Overview

The knowledge agent stores, retrieves, and synthesizes information across sources:

- Qdrant vector store for semantic storage and retrieval
- Offline encyclopedic content through OpenZIM
- GitHub repository documentation through DeepWiki
- Called by other agents for knowledge queries

## Tools

| Tool           | Source       | Purpose                                           |
| -------------- | ------------ | ------------------------------------------------- |
| `qdrant-store` | Qdrant MCP   | Store memories/knowledge with semantic embeddings |
| `qdrant-find`  | Qdrant MCP   | Semantic search across stored knowledge           |
| OpenZIM tools  | OpenZIM MCP  | Query offline encyclopedic content                |
| DeepWiki tools | DeepWiki MCP | GitHub repository documentation and Q&A           |

## Usage

Other agents (like homelab-agent) call it to store and recall knowledge, look up encyclopedic facts, and answer GitHub repository questions.

## Configuration

- **Model**: via LiteLLM (pinned in `modelconfig.yaml`)
- **OpenZIM auth**: the `openzim-mcp` RemoteMCPServer injects the bearer token via `headersFrom` from `openzim-mcp-client-secrets` (same vault item as the mcp-openzim server)
- **Namespace**: `kagent` (the consolidated agent fleet): behavior in
  `agenttemplate.yaml`, thin `Agent` wrapper in `agent.yaml`. homelab-agent
  binds this agent as a same-namespace subAgent tool; this template binds no
  subAgents of its own — kagent 1.0 forbids consecutive shared-template
  levels, and homelab-agent's binding already uses one. Callers that need
  web search invoke `search-agent` directly over A2A; knowledge-agent itself
  has no path to it.

## Troubleshooting

```bash
# Check agent status
kubectl get agents knowledge-agent --namespace kagent

# Controller logs (substrate agents run on the shared worker pool)
kubectl logs --namespace kagent deployment/kagent-controller -f
```

## References

- **[Qdrant MCP Server](../../mcp-servers/qdrant/README.md)** - Vector database integration
- **[OpenZIM MCP Server](../../mcp-servers/openzim/README.md)** - Encyclopedic content
