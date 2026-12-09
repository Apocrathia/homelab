---
title: "tenzir_workspace"
description: "The tenzir_workspace resource of the Tenzir Terraform provider."
canonical: https://tenzir.com/docs/reference/terraform/resources/workspace
source: https://tenzir.com/docs/reference/terraform/resources/workspace.md
section: "Docs"
---

# tenzir_workspace

> The tenzir_workspace resource of the Tenzir Terraform provider.

A workspace of an organization. It holds deployments, secrets and a git repository with their configuration.

Needs `Organization.createWorkspace` and `Workspace.read`, `Workspace.update` and `Workspace.delete`. The platform refuses to delete a workspace that still holds deployments.

## Example usage

```hcl
data "tenzir_organization" "acme" {
  slug = "acme"
}


resource "tenzir_workspace" "soc" {
  organization_id = data.tenzir_organization.acme.id
  slug            = "soc"
  name            = "Security Operations"
}
```

## Schema

### Required

* `organization_id` (String) The ID or slug of the organization that owns the workspace.
* `slug` (String) The workspace’s name in URLs: lowercase letters, digits and single dashes.

### Optional

* `icon_url` (String) The URL of the workspace icon.
* `name` (String) The display name. Defaults to the slug.

### Read-only

* `id` (String) The workspace ID.

## Import

Import an existing object with [`terraform import`](https://developer.hashicorp.com/terraform/cli/commands/import):

```sh
# <organization>/<workspace>, each an ID or a slug.
terraform import tenzir_workspace.soc acme/soc
```

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
