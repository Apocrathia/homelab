# Firecrawl MCP Server

Web scraping and content extraction via self-hosted Firecrawl backend.

> **Navigation**: [← Back to MCP Servers README](../README.md)

## Configuration

- **Backend**: Self-hosted Firecrawl at `http://firecrawl.firecrawl.svc.cluster.local:3002`
- **Access**: Internal only via LiteLLM proxy
- **Endpoint**: `http://firecrawl.mcp-firecrawl.svc.cluster.local:8080/mcp`

### Transport

`transportType: http` with the app's native streamable-http listener on `/mcp` (port 8080). The app runs as the container's main process, so the per-session process respawn that applies to `stdio` targets does not apply here.

### Environment Variables

| Variable                      | Value                                               | Description                                                            |
| ----------------------------- | --------------------------------------------------- | ---------------------------------------------------------------------- |
| `FIRECRAWL_API_URL`           | `http://firecrawl.firecrawl.svc.cluster.local:3002` | Self-hosted Firecrawl backend                                          |
| `HTTP_STREAMABLE_SERVER`      | `true`                                              | Selects the app's streamable-http transport (absent = stdio)           |
| `HOST`                        | `0.0.0.0`                                           | Listener bind host (default `localhost`)                               |
| `PORT`                        | `8080`                                              | Listener port (default `3000`)                                         |
| `FIRECRAWL_MCP_ALLOWED_HOSTS` | `firecrawl.mcp-firecrawl.svc.cluster.local`         | Host-header allowlist for in-cluster clients (loopback always allowed) |

## Tools Available

- Web page scraping with JavaScript rendering
- Content extraction and markdown conversion
- Batch URL processing
- Site crawling

## Notes

Requires self-hosted Firecrawl deployment in `firecrawl` namespace.

## Troubleshooting

```bash
# MCPServer resource status
kubectl get mcpserver.kagent.dev firecrawl -n mcp-firecrawl

# Pod status
kubectl get pods -n mcp-firecrawl

# Server logs
kubectl logs -n mcp-firecrawl -l app.kubernetes.io/name=firecrawl --tail=50
```

## References

- **[Firecrawl Documentation](https://docs.firecrawl.dev/)** - Primary documentation source
- **[GitHub Repository](https://github.com/mendableai/firecrawl)** - Source code and issues
