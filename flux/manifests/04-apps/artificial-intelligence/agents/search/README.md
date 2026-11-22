# Search Agent

Web search specialist powered by kagent, backed by SearXNG.

> **Navigation**: [← Back to Agents README](../README.md)

## Overview

This deployment includes:

- `AgentTemplate` + thin `Agent` in the `kagent` namespace (the consolidated
  agent fleet) with a search-focused system prompt
- Connection to the SearXNG and Firecrawl MCP servers for web search
- Integration with LiteLLM for model access
- Reached over direct A2A via its LiteLLM registration; no fleet agent binds
  it as a subAgent tool

```mermaid
sequenceDiagram
    autonumber
    participant C as Caller (A2A)
    participant K as kagent
    participant S as SearXNG MCP
    participant L as LiteLLM

    C->>K: A2A send_message()
    K->>L: LLM request
    L-->>K: Response (tool call)
    K->>S: searxng_web_search / web_url_read
    S-->>K: Search results / URL content
    K->>L: LLM request with results
    L-->>K: Final response
    K-->>C: Stream events
```

## Tools

### SearXNG MCP

The agent uses the kagent `MCPServer` in `mcp-searxng` namespace:

- **Tools**:
  - `searxng_web_search` - Web search with pagination, time filtering, language selection
  - `web_url_read` - Read and convert URL content to markdown
- **Backend**: SearXNG instance at `http://searxng.searxng.svc.cluster.local:8080`

### Firecrawl MCP

The agent uses the kagent `MCPServer` in `mcp-firecrawl` namespace:

- **Tools**:
  - `firecrawl_scrape` - Scrape a single URL
  - `firecrawl_map` - Map a site's link structure
  - `firecrawl_search` - Web search returning page content
  - `firecrawl_crawl` - Crawl a site from a starting URL
  - `firecrawl_check_crawl_status` - Check crawl job progress
  - `firecrawl_extract` - Structured extraction from pages
  - `firecrawl_agent` - Agentic browsing task
  - `firecrawl_agent_status` - Check agent task progress
- **Backend**: Firecrawl instance at `http://firecrawl.firecrawl.svc.cluster.local:3002`
- **Usage**: systemPrompt-gated escape hatch (explicit scraping, crawling, or structured-extraction requests, or SearXNG failure)

## Configuration

### 1Password Secrets

Model access uses the shared `kagent-secrets` item (`litellm-api-key`) — the
same one every fleet ModelConfig reads. The per-agent
`search-agent-secrets` item (`vaults/Secrets/items/search-agent-secrets`) is
still synced by `secret.yaml` but nothing consumes it.

### Access

- **kagent A2A Endpoint**: `http://kagent-controller.kagent.svc.cluster.local:8083/agents/kagent/search-agent`
- **kagent UI**: `https://kagent.gateway.services.apocrathia.com`

## Agent-to-Agent Integration

No agent binds search-agent as a subAgent tool. `knowledge→search` is
deliberately not a subAgent edge: kagent 1.0 forbids consecutive
shared-template levels (homelab-agent binds knowledge-agent), so the binding
would nest two levels.

Callers reach this agent over direct A2A instead. LiteLLM registers it as an
A2A peer (`agents:` in [`litellm.yml`](../../litellm/litellm.yml)) and brokers
JSON-RPC A2A at `POST /a2a/search-agent`:

```yaml
agents:
  - agent_name: "search-agent"
    agent_card_params:
      name: "Search Agent"
      url: "http://kagent-controller.kagent.svc.cluster.local:8083/agents/kagent/search-agent"
      protocolVersion: "1.0"
```

knowledge-agent itself has no path to it.

## Troubleshooting

### Common Issues

1. **Agent not responding**

   ```bash
   # Check agent status
   kubectl get agent search-agent --namespace kagent

   # Worker pool the substrate agents share (output shows the sandbox class)
   kubectl get workerpool -n kagent
   ```

2. **MCP Server not working**

   ```bash
   # Check MCPServer status
   kubectl get mcpserver -n mcp-searxng searxng

   # View MCP server pod logs
   kubectl logs -n mcp-searxng -l app.kubernetes.io/instance=searxng
   ```

### Health Checks

```bash
# Overall status
kubectl get agent,modelconfig --namespace kagent

# Test A2A endpoint
curl -s http://kagent-controller.kagent.svc.cluster.local:8083/agents/kagent/search-agent/.well-known/agent-card.json
```

## References

- **[kagent Documentation](https://kagent.dev/docs)** - Agent orchestration platform
- **[A2A Protocol](https://a2a-protocol.org)** - Agent-to-Agent communication protocol
- **[SearXNG](https://docs.searxng.org/)** - Privacy-respecting metasearch engine
