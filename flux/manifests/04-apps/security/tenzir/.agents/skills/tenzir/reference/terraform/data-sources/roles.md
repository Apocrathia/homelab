---
title: "tenzir_roles"
description: "The tenzir_roles data source of the Tenzir Terraform provider."
canonical: https://tenzir.com/docs/reference/terraform/data-sources/roles
source: https://tenzir.com/docs/reference/terraform/data-sources/roles.md
section: "Docs"
---

# tenzir_roles

> The tenzir_roles data source of the Tenzir Terraform provider.

The built-in and custom roles of an organization. Needs `Organization.listRoles`.

## Example usage

```hcl
data "tenzir_roles" "acme" {
  organization_id = data.tenzir_organization.acme.id
}


output "custom_roles" {
  value = [for r in data.tenzir_roles.acme.roles : r.label if !r.builtin]
}
```

## Schema

### Required

* `organization_id` (String) The ID or slug of the organization.

### Read-only

* `roles` (Attributes List) The roles, built-in ones first. (see [nested schema](roles.md#nestedatt--roles))

[]()

### Nested schema for `roles`

Read-only:

* `builtin` (Boolean) Whether the platform defines the role.
* `color` (String) The display color.
* `id` (String) The role ID, such as `org.owner` for a built-in role.
* `label` (String) The display name.

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
