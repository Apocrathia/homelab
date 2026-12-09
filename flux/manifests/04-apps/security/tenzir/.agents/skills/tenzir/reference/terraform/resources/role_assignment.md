---
title: "tenzir_role_assignment"
description: "The tenzir_role_assignment resource of the Tenzir Terraform provider."
canonical: https://tenzir.com/docs/reference/terraform/resources/role_assignment
source: https://tenzir.com/docs/reference/terraform/resources/role_assignment.md
section: "Docs"
---

# tenzir_role_assignment

> The tenzir_role_assignment resource of the Tenzir Terraform provider.

Assigns a built-in or custom role to a member of an organization. Removing the resource revokes the role but keeps the membership and other roles.

Needs `OrganizationRole.assignToMember` and `OrganizationRole.revokeFromMember` on the role, and `Organization.listMembers`.

## Example usage

```hcl
data "tenzir_members" "acme" {
  organization_id = data.tenzir_organization.acme.id
}


locals {
  alice = one([for m in data.tenzir_members.acme.members : m.id if m.email == "alice@example.com"])
}


resource "tenzir_role_assignment" "alice_soc_reader" {
  organization_id = data.tenzir_organization.acme.id
  member_id       = local.alice
  role_id         = tenzir_role.soc_reader.id
}
```

## Schema

### Required

* `member_id` (String) The ID of a member, which is not its user’s ID; see the [`tenzir_members`](../data-sources/members.md) data source.
* `organization_id` (String) The ID or slug of the organization.
* `role_id` (String) A built-in role ID, `org.owner` or `org.member`, or a custom role’s ID.

### Read-only

* `id` (String) `<organization_id>/<member_id>/<role_id>`.

## Import

Import an existing object with [`terraform import`](https://developer.hashicorp.com/terraform/cli/commands/import):

```sh
# <organization ID>/<member ID>/<role ID>
terraform import tenzir_role_assignment.alice_soc_reader 01a1a205-9e4b-76ab-a7ba-cb8a5c23e632/01a1a205-9e50-7d13-bac1-3f47f9cc4297/org.member
```

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
