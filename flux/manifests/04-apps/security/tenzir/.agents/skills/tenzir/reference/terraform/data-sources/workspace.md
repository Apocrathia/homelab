---
title: "tenzir_workspace"
description: "The tenzir_workspace data source of the Tenzir Terraform provider."
canonical: https://tenzir.com/docs/reference/terraform/data-sources/workspace
source: https://tenzir.com/docs/reference/terraform/data-sources/workspace.md
section: "Docs"
---

# tenzir_workspace

> The tenzir_workspace data source of the Tenzir Terraform provider.

A workspace, looked up by ID or slug. Needs `Workspace.read`.

## Example usage

```hcl
data "tenzir_workspace" "default" {
  organization_id = data.tenzir_organization.acme.id
  slug            = "default"
}
```

## Schema

### Required

* `organization_id` (String) The ID or slug of the organization that owns the workspace.

### Optional

* `id` (String) The workspace ID. Set this or `slug`.
* `slug` (String) The workspace’s name in URLs. Set this or `id`.

### Read-only

* `icon_url` (String) The URL of the workspace icon.
* `name` (String) The display name.

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
