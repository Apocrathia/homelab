---
title: "tenzir_deployment"
description: "The tenzir_deployment data source of the Tenzir Terraform provider."
canonical: https://tenzir.com/docs/reference/terraform/data-sources/deployment
source: https://tenzir.com/docs/reference/terraform/data-sources/deployment.md
section: "Docs"
---

# tenzir_deployment

> The tenzir_deployment data source of the Tenzir Terraform provider.

A deployment as it is right now: whether it is connected, and what it last reported. Needs `Deployment.read` and `Deployment.readTracker`; a workspace given by slug also needs `Workspace.read`.

## Example usage

```hcl
data "tenzir_deployment" "edge" {
  organization_id = tenzir_deployment.edge.organization_id
  workspace_id    = tenzir_deployment.edge.workspace_id
  id              = tenzir_deployment.edge.id
}


output "edge_connected" {
  value = data.tenzir_deployment.edge.reachable
}
```

## Schema

### Required

* `id` (String) The deployment ID.
* `organization_id` (String) The ID or slug of the organization.
* `workspace_id` (String) The ID or slug of the workspace the deployment belongs to.

### Read-only

* `auto_deploy` (Boolean) Whether new commits deploy on their own.
* `branch` (String) The branch it follows.
* `created_at` (String) When it was created.
* `hosting` (String) Who runs it: `tenzir` or `customer`.
* `last_seen` (String) When it was last connected.
* `name` (String) The display name.
* `reachable` (Boolean) Whether it is connected to the platform.
* `region` (String) The cloud region it runs in; null unless Tenzir runs it.
* `runtime` (String) What ran it when it last connected: `kubernetes`, `ecs`, `compose`, `docker`, `systemd` or `unmanaged`.
* `size` (String) The size it runs as; null unless Tenzir runs it.
* `source` (String) The source tag of the build it ran when it last connected, such as `src-<hash>`.
* `upgrade_image` (String) The image the platform starts deployments on, when this deployment runs an older build; null when it runs that build or a later one, or the platform cannot tell.
* `version` (String) The version it reported when it last connected.

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
