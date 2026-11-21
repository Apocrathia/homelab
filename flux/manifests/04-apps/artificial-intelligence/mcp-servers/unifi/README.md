# UniFi Network MCP Server

UniFi network management over the Model Context Protocol.

> **Navigation**: [← Back to MCP Servers README](../README.md)

## Overview

This deployment includes:

- UniFi Network MCP server for network management operations
- kmcp MCPServer (`unifi`) with the app's native streamable-http listener
- Internal access only via LiteLLM proxy
- Connection to internal UniFi Controller instance

**Endpoint:** `http://unifi.mcp-unifi.svc.cluster.local:8080/mcp`

## Configuration

### Transport

`transportType: http` with the app's native streamable-http listener on `/mcp` (port 8080). The app runs as the container's main process and the Service routes to its listener directly, so no per-session process respawn applies (the per-session stdio spawns were what OOM-killed the pod every few hours).

### Environment Variables

| Variable                                    | Source                    | Description                                                                                     |
| ------------------------------------------- | ------------------------- | ----------------------------------------------------------------------------------------------- |
| `UNIFI_HOST`                                | Secret (`host` key)       | Hostname or IP only (no `https://`)                                                             |
| `UNIFI_USERNAME`                            | Secret                    | UniFi administrator username                                                                    |
| `UNIFI_PASSWORD`                            | Secret                    | UniFi administrator password                                                                    |
| `UNIFI_PORT`                                | Config (default: 443)     | HTTPS port of UniFi Controller                                                                  |
| `UNIFI_SITE`                                | Config (default: default) | Site name to manage                                                                             |
| `UNIFI_VERIFY_SSL`                          | Config (default: false)   | Verify SSL certificates                                                                         |
| `UNIFI_MCP_HTTP_ENABLED`                    | Config (`true` here)      | Serves MCP over native streamable-http instead of stdio                                         |
| `UNIFI_MCP_HOST`/`UNIFI_MCP_PORT`           | Config                    | Listener bind address and port (`0.0.0.0:8080` here)                                            |
| `UNIFI_MCP_ENABLE_DNS_REBINDING_PROTECTION` | Config (`false`)          | Off; in-cluster DNS Hosts, Cilium policy is the access control                                  |
| `UNIFI_TOOL_REGISTRATION_MODE`              | Optional (default `lazy`) | `lazy` (meta-tools only at list time), `eager` (register many tools at startup), or `meta_only` |

### Secrets

The `OnePasswordItem` `unifi-mcp-secrets` supplies:

- `host`: Controller hostname (not a full URL)
- `username`: UniFi administrator username
- `password`: UniFi administrator password

The Secret is mounted at `/var/run/secrets/mcp` and maps `host`, `username`, and `password` to the required `UNIFI_*` variables before the MCP process starts.

### Tool lists (lazy vs eager)

Upstream defaults to **`lazy`**: `tools/list` exposes only the **meta-tools** (`unifi_tool_index`, `unifi_execute`, `unifi_batch`, `unifi_batch_status`, `unifi_load_tools`). The remaining tools exist but are loaded when used. Gateways that expect dozens of named tools at once can look “empty” compared to other MCPs.

- **Leave lazy** if clients support `unifi_execute` / `unifi_load_tools` (recommended for context size).
- **Use eager** to populate `tools/list` broadly: set `UNIFI_TOOL_REGISTRATION_MODE=eager` and usually `UNIFI_ENABLED_CATEGORIES` (comma-separated) so you do not register all ~166 tools. See [upstream configuration](https://github.com/sirkirby/unifi-network-mcp/blob/main/apps/network/docs/configuration.md).

**LiteLLM** may prefix tool names with the server key (for example `unifi_…`). **kagent** `infrastructure-agent` whitelists four UniFi tool names; that is intentional for lazy mode.

### Security

- **Permission Profile**: Network access for UniFi API
- **Authentication**: UniFi credentials via Kubernetes secrets

## Available MCP Tools

Tools:

1. **Client Management** - Query and manage UniFi clients
2. **Device Management** - Monitor and configure network devices
3. **Network Configuration** - Manage networks and WLANs
4. **Firewall & Security** - Configure firewall rules and security policies
5. **VPN Management** - Configure VPN connections
6. **QoS Configuration** - Manage Quality of Service settings
7. **Statistics** - Query network statistics and metrics
8. **System Operations** - System-level operations and monitoring

## Troubleshooting

If logs show `https://https://…`, `UNIFI_HOST` incorrectly includes a scheme; use the bare hostname only.

```bash
# Pod status
kubectl get pods --namespace=mcp-unifi

# MCP server logs
kubectl logs deployment/unifi --namespace=mcp-unifi -f
```

## References

- [unifi-network-mcp](https://github.com/sirkirby/unifi-network-mcp) - MCP server repository
- [UniFi Network](https://www.ui.com/software/) - UniFi Network Controller documentation
- [MCP Specification](https://spec.modelcontextprotocol.io/) - Model Context Protocol documentation
