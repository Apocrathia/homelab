---
title: "tenzir_deployment_types"
description: "The tenzir_deployment_types data source of the Tenzir Terraform provider."
canonical: https://tenzir.com/docs/reference/terraform/data-sources/deployment_types
source: https://tenzir.com/docs/reference/terraform/data-sources/deployment_types.md
section: "Docs"
---

# tenzir_deployment_types

> The tenzir_deployment_types data source of the Tenzir Terraform provider.

The sizes and regions a deployment that Tenzir hosts can have in a workspace, and what each size costs. Needs `Workspace.listDeploymentTypes`.

## Example usage

```hcl
data "tenzir_deployment_types" "soc" {
  organization_id = data.tenzir_organization.acme.id
  workspace_id    = tenzir_workspace.soc.id
}


output "hosted_sizes" {
  value = [for t in data.tenzir_deployment_types.soc.types : t.size]
}
```

## Schema

### Required

* `organization_id` (String) The ID or slug of the organization.
* `workspace_id` (String) The ID or slug of the workspace.

### Read-only

* `availability` (String) Whether the organization can have hosted deployments: `available`, `requiresEnterprise` or `unavailable`.
* `default_size` (String) The size a deployment gets when none is given.
* `edition` (String) The organization’s edition: `community`, `enterprise` or `sovereign`.
* `regions` (List of String) The cloud regions on offer, the default first.
* `types` (Attributes List) The sizes on offer, from smallest to largest. (see [nested schema](deployment_types.md#nestedatt--types))

[]()

### Nested schema for `types`

Read-only:

* `credits_per_hour` (String) What a running hour costs, as a decimal; null where usage has no price.
* `size` (String) The size, such as `small`.

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
