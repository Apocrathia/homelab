# Qdrant MCP Server

MCP server for knowledge storage and semantic search via Qdrant vector database.

> **Navigation**: [← Back to MCP Servers README](../README.md)

**Endpoint:** `http://qdrant.mcp-qdrant.svc.cluster.local:8080/mcp`

## Overview

Semantic memory and knowledge retrieval:

- Store information with automatic embedding generation
- Semantic search across stored knowledge
- Local embedding model (no external API calls)
- Persistent storage via Qdrant database

## Tools

| Tool           | Description                              |
| -------------- | ---------------------------------------- |
| `qdrant-store` | Store information with metadata          |
| `qdrant-find`  | Semantic search for relevant information |

## Configuration

### Transport

`transportType: http` (fields in `mcpserver.yaml`). mcp-server-qdrant serves native streamable-http on `/mcp` (port 8080), so the app runs as the container's main process and the per-session process respawn that applies to `stdio` targets does not apply here.

### Environment Variables

| Variable              | Value                                         | Description                                                  |
| --------------------- | --------------------------------------------- | ------------------------------------------------------------ |
| `QDRANT_URL`          | `http://qdrant.qdrant.svc.cluster.local:6333` | Qdrant service URL                                           |
| `COLLECTION_NAME`     | `knowledge`                                   | Default collection                                           |
| `EMBEDDING_PROVIDER`  | `fastembed`                                   | Local embedding provider                                     |
| `EMBEDDING_MODEL`     | `sentence-transformers/all-MiniLM-L6-v2`      | Embedding model                                              |
| `FASTMCP_SERVER_HOST` | `0.0.0.0`                                     | Listener bind host (fastmcp 2.7 prefix; default `127.0.0.1`) |
| `FASTMCP_SERVER_PORT` | `8080`                                        | Listener port (default `8000`)                               |

### 1Password Secrets

Uses same secret as Qdrant database (`vaults/Secrets/items/qdrant-secrets`):

| Field     | Description                       |
| --------- | --------------------------------- |
| `api-key` | API key for Qdrant authentication |

The MCPServer mounts the existing Secret read-only and exports the `api-key` file to `QDRANT_API_KEY` at startup.

## Usage Examples

### Store Knowledge

```text
Store this information: "Kubernetes uses etcd as its backing store for all cluster data"
```

### Query Knowledge

```text
Find information about Kubernetes storage
```

## Troubleshooting

### Check Server Status

```bash
# MCPServer status
kubectl get mcpserver -n mcp-qdrant

# Pod logs
kubectl logs -n mcp-qdrant deployment/qdrant -f
```

### Test Connection to Qdrant

```bash
# From MCP server pod
kubectl exec -n mcp-qdrant deployment/qdrant -- \
  curl -s http://qdrant.qdrant.svc.cluster.local:6333/readyz
```

## References

- **[mcp-server-qdrant](https://github.com/qdrant/mcp-server-qdrant)** - Official Qdrant MCP server
- **[Qdrant Documentation](https://qdrant.tech/documentation/)** - Vector database documentation
