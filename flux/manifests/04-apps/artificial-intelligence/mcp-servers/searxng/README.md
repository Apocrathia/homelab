# SearXNG MCP Server

Web search via the internal SearXNG instance, exposed over MCP.

> **Navigation**: [← Back to MCP Servers README](../README.md)

## Overview

This deployment includes:

- SearXNG MCP server for web search queries
- kmcp MCPServer (`searxng`) with the app's native streamable-http listener
- Internal access only via LiteLLM proxy
- Connection to internal SearXNG instance

**Endpoint:** `http://searxng.mcp-searxng.svc.cluster.local:8080/mcp`

## Configuration

### Transport

`transportType: http` with the app's native streamable-http listener on `/mcp` (port 8080). The app runs as the container's main process, so the per-session process respawn that applies to `stdio` targets does not apply here.

### Environment Variables

| Variable        | Value                                           | Description                                  |
| --------------- | ----------------------------------------------- | -------------------------------------------- |
| `SEARXNG_URL`   | `http://searxng.searxng.svc.cluster.local:8080` | Internal SearXNG instance                    |
| `MCP_HTTP_PORT` | `8080`                                          | Selects HTTP transport mode (absent = stdio) |
| `MCP_HTTP_HOST` | `0.0.0.0`                                       | Listener bind host (default `127.0.0.1`)     |

### Security

- **Permission Profile**: Network access for search queries
- **Authentication**: None required

## Access

This server is accessible only through the LiteLLM proxy. See the [main README](../README.md) for details.

## Available MCP Tools

Tools:

1. **searxng_web_search**

   - Execute web searches with pagination
   - **Input**: `{"query": "kubernetes best practices", "pageno": 1}`
   - **Optional**: `time_range` (day/month/year), `language`, `safesearch`

2. **web_url_read**
   - Read and convert URL content to markdown
   - **Input**: `{"url": "https://example.com/article"}`
   - **Optional**: `startChar`, `maxLength`, `section`, `paragraphRange`, `readHeadings`

## Troubleshooting

```bash
# Pod status
kubectl get pods -n mcp-searxng

# MCP server logs
kubectl logs -n mcp-searxng deployment/searxng -f

# Test SearXNG connectivity
kubectl exec -n mcp-searxng deployment/searxng -- \
  curl -s http://searxng.searxng.svc.cluster.local:8080/healthz
```

## References

- [SearXNG](https://docs.searxng.org/) - Privacy-respecting metasearch engine
- [mcp-searxng](https://github.com/ihor-sokoliuk/mcp-searxng) - MCP server repository
- [MCP Specification](https://spec.modelcontextprotocol.io/) - Model Context Protocol documentation
