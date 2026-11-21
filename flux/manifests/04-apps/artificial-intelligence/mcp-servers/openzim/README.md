# OpenZIM MCP Server

Offline knowledge base queries against ZIM archives.

> **Navigation**: [← Back to MCP Servers README](../README.md)

## Overview

This deployment includes:

- OpenZIM MCP server for querying ZIM knowledge bases
- kmcp MCPServer (`openzim`) with the app's native streamable-http listener
- Internal access only via LiteLLM proxy

**Endpoint:** `http://openzim.mcp-openzim.svc.cluster.local:8080/mcp`

## Configuration

### Transport

`transportType: http` with the app's native streamable-http listener on `/mcp` (port 8080). The app runs as the container's main process, so the per-session process respawn that applies to `stdio` targets does not apply here.

### Storage

The OpenZIM process reads ZIM archives from `/data`. The `openzim-zim` PVC
mounts the read-only SMB-backed storage defined in `storage.yaml`; the
OnePasswordItem there supplies SMB credentials to the CSI driver.

### Environment Variables

| Variable                 | Value       | Description                                                  |
| ------------------------ | ----------- | ------------------------------------------------------------ |
| `OPENZIM_MCP_TOOL_MODE`  | `advanced`  | Tool mode: `simple` (default) or `advanced`                  |
| `OPENZIM_MCP_TRANSPORT`  | `http`      | Native streamable-http mode                                  |
| `OPENZIM_MCP_HOST`       | `0.0.0.0`   | Listener bind host (default `127.0.0.1`)                     |
| `OPENZIM_MCP_PORT`       | `8080`      | Listener port (default `8000`)                               |
| `OPENZIM_MCP_AUTH_TOKEN` | from secret | Bearer token; required for the non-loopback bind (see below) |

### 1Password Secrets

`vaults/Secrets/items/openzim-mcp-secrets`:

| Field           | Description                                                 |
| --------------- | ----------------------------------------------------------- |
| `auth-token`    | Bare token; exported to `OPENZIM_MCP_AUTH_TOKEN` at startup |
| `authorization` | Full `Bearer <token>` header value for consumers            |

Create this 1Password item **before merging** (operator action): the vault
item must exist when Flux reconciles, or the server pod cannot mount its
secret volume, litellm's `valuesFrom` is blocked, and kagent's
`headersFrom` has no source — openzim stays down until it exists.

The MCPServer mounts the Secret read-only and exports the `auth-token` file to `OPENZIM_MCP_AUTH_TOKEN` at startup. Consumers read the same vault item: kagent's `openzim-mcp-client-secrets` (`RemoteMCPServer` `headersFrom`) and litellm's `openzim-mcp-secrets` (`static_headers` via `OPENZIM_AUTHORIZATION`).

## Security

- **Permission Profile**: Network access
- **Authentication**: Bearer token required. openzim-mcp refuses a non-loopback bind without `OPENZIM_MCP_AUTH_TOKEN`; with no `OPENZIM_MCP_ALLOWED_HOSTS` it disables DNS-rebinding Host validation and the token is the access gate. Health endpoints (`/healthz`, `/readyz`) are exempt.

## Available MCP Tools

The OpenZIM MCP server runs in advanced mode; exposed tools:

- **list_zim_files** - List available ZIM files with names and paths
- **search_zim_file** - Search content within a ZIM file
- **get_zim_entry** - Retrieve full article content by path
- **get_search_suggestions** - Get autocomplete suggestions for partial queries

Additional advanced tools are available but not exposed to agents (server diagnostics, namespace browsing, etc.).

## Troubleshooting

```bash
# MCPServer resource status
kubectl get mcpserver.kagent.dev openzim -n mcp-openzim

# Pod status
kubectl get pods -n mcp-openzim

# Server logs
kubectl logs -n mcp-openzim -l app.kubernetes.io/name=openzim --tail=50
```

## References

- [openzim-mcp](https://github.com/cameronrye/openzim-mcp) - MCP server repository
- [OpenZIM](https://wiki.openzim.org/) - ZIM file format documentation
- [MCP Specification](https://spec.modelcontextprotocol.io/) - Model Context Protocol documentation
