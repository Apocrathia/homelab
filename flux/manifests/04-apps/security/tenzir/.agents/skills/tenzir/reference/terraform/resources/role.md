---
title: "tenzir_role"
description: "The tenzir_role resource of the Tenzir Terraform provider."
canonical: https://tenzir.com/docs/reference/terraform/resources/role
source: https://tenzir.com/docs/reference/terraform/resources/role.md
section: "Docs"
---

# tenzir_role

> The tenzir_role resource of the Tenzir Terraform provider.

A custom role of an organization. Assign it with [`tenzir_role_assignment`](role_assignment.md).

Needs `Organization.createRole` and `OrganizationRole.read`, `OrganizationRole.update` and `OrganizationRole.delete`. The platform refuses a change that leaves no member able to restore access to the organization.

## Example usage

```hcl
resource "tenzir_role" "soc_reader" {
  organization_id = data.tenzir_organization.acme.id
  label           = "SOC reader"
  color           = "blue"
  description     = "Reads the SOC workspace."
  policy = jsonencode([
    [
      {
        target        = { _tag = "Workspace", orgId = data.tenzir_organization.acme.id, workspaceId = tenzir_workspace.soc.id }
        relationships = []
      },
      ["Workspace.read", "Workspace.readFileTree", "Workspace.readFile"],
    ],
  ])
}
```

## Schema

### Required

* `label` (String) The display name.
* `organization_id` (String) The ID or slug of the organization.
* `policy` (String) What the role grants, as JSON: an array of `[constraints, actions]` pairs, such as `[[{"target":{"_tag":"Workspace"},"relationships":[]},["Workspace.read"]]]`. The platform normalizes policies, merging grants with equal constraints and dropping actions a broader grant covers; a policy that normalizes alike shows no difference. Use `jsonencode` to write one.

### Optional

* `color` (String) The display color: one of `neutral`, `blue`, `green`, `lightblue`, `purple`, `pink`, `orange`, `yellow` or `red`. Defaults to `neutral`.
* `description` (String) What the role is for.

### Read-only

* `id` (String) The role ID.

## Import

Import an existing object with [`terraform import`](https://developer.hashicorp.com/terraform/cli/commands/import):

```sh
# <organization>/<role ID>, the organization an ID or a slug.
terraform import tenzir_role.soc_reader acme/01a1a205-ecd2-7121-a807-dc3038b41fed
```

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
