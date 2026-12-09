---
title: "tenzir_deployment"
description: "The tenzir_deployment resource of the Tenzir Terraform provider."
canonical: https://tenzir.com/docs/reference/terraform/resources/deployment
source: https://tenzir.com/docs/reference/terraform/resources/deployment.md
section: "Docs"
---

# tenzir_deployment

> The tenzir_deployment resource of the Tenzir Terraform provider.

A self-hosted deployment: a Tenzir node that runs where you install it and connects to the platform. It cannot connect until it has a key, which [`tenzir_deployment_key`](deployment_key.md) mints, or which the install command in the web UI fetches. Destroying it hands a connected deployment an empty configuration, so it stops its pipelines. For a deployment that Tenzir runs, use [`tenzir_hosted_deployment`](hosted_deployment.md); for its connection status, the [`tenzir_deployment`](../data-sources/deployment.md) data source.

Needs `Workspace.createDeployment` and `Deployment.read`, `Deployment.readTracker`, `Deployment.rename`, `Deployment.changeTracker` and `Deployment.delete`; parents given by slug also need `Workspace.read`.

## Example usage

```hcl
resource "tenzir_deployment" "edge" {
  organization_id = data.tenzir_organization.acme.id
  workspace_id    = tenzir_workspace.soc.id
  name            = "Edge collector"
  branch          = "main"
  auto_deploy     = true
}
```

## Schema

### Required

* `name` (String) The display name. Renaming keeps the deployment’s ID and key.
* `organization_id` (String) The ID or slug of the organization.
* `workspace_id` (String) The ID or slug of the workspace the deployment belongs to.

### Optional

* `auto_deploy` (Boolean) Whether new commits on `branch` deploy on their own. Defaults to `true`. When false, the deployment keeps the configuration it has until someone deploys a commit.
* `branch` (String) The branch of the workspace repository whose configuration the deployment runs. Defaults to `main`. The platform refuses to switch to a branch without commits.

### Read-only

* `created_at` (String) When the deployment was created.
* `id` (String) The deployment ID.

## Import

Import an existing object with [`terraform import`](https://developer.hashicorp.com/terraform/cli/commands/import):

```sh
# <organization>/<workspace>/<deployment>, the first two each an ID or a slug.
terraform import tenzir_deployment.edge acme/soc/0b3c5d1e-7f8a-4b2c-9d0e-1f2a3b4c5d6e
```

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
