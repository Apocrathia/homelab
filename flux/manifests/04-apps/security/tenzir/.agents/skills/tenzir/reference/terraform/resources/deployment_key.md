---
title: "tenzir_deployment_key"
description: "The tenzir_deployment_key resource of the Tenzir Terraform provider."
canonical: https://tenzir.com/docs/reference/terraform/resources/deployment_key
source: https://tenzir.com/docs/reference/terraform/resources/deployment_key.md
section: "Docs"
---

# tenzir_deployment_key

> The tenzir_deployment_key resource of the Tenzir Terraform provider.

The key a self-hosted deployment connects with, which it presents as `x-tenzir-deployment-key`. The deployment reads it from the file that its `--key-file` option names, together with `--id` for the deployment ID. Creating this resource mints a new key, which stops the previous one working: a deployment connected with it stays connected, but cannot reconnect until it has the new one. Changing `triggers` mints another.

The platform shows a key only once, so the state holds it and it cannot be imported. Destroying the resource only removes the key from the state: the deployment keeps connecting with it until a new key is minted or the deployment is deleted. A hosted deployment’s key belongs to the platform, which refuses to rotate it.

Needs `Deployment.rotateKey` and `Deployment.read`; parents given by slug also need `Workspace.read`.

## Example usage

```hcl
resource "tenzir_deployment_key" "edge" {
  organization_id = tenzir_deployment.edge.organization_id
  workspace_id    = tenzir_deployment.edge.workspace_id
  deployment_id   = tenzir_deployment.edge.id
  # Change this to mint a new key.
  triggers = {
    rotation = "2026-11"
  }
}


# The deployment reads its key from the file that `tenzir-up --key-file` names.
resource "local_sensitive_file" "edge_key" {
  filename = "${path.module}/edge.key"
  content  = tenzir_deployment_key.edge.key
}
```

## Schema

### Required

* `deployment_id` (String) The ID of the self-hosted deployment.
* `organization_id` (String) The ID or slug of the organization.
* `workspace_id` (String) The ID or slug of the deployment’s workspace.

### Optional

* `triggers` (Map of String) Arbitrary values whose change mints a new key, for rotating it on a schedule or after a leak.

### Read-only

* `id` (String) The deployment ID.
* `key` (String, Sensitive) The key.

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
