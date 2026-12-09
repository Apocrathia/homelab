---
title: "tenzir_members"
description: "The tenzir_members data source of the Tenzir Terraform provider."
canonical: https://tenzir.com/docs/reference/terraform/data-sources/members
source: https://tenzir.com/docs/reference/terraform/data-sources/members.md
section: "Docs"
---

# tenzir_members

> The tenzir_members data source of the Tenzir Terraform provider.

The members of an organization and their roles, pending invitations included. Needs `Organization.listMembers`.

## Example usage

```hcl
data "tenzir_members" "acme" {
  organization_id = data.tenzir_organization.acme.id
}


output "owners" {
  value = [for m in data.tenzir_members.acme.members : m.email if contains(m.role_ids, "org.owner")]
}
```

## Schema

### Required

* `organization_id` (String) The ID or slug of the organization.

### Read-only

* `members` (Attributes List) The members. (see [nested schema](members.md#nestedatt--members))

[]()

### Nested schema for `members`

Read-only:

* `email` (String) The user’s email address, if known.
* `id` (String) The member ID, which [`tenzir_role_assignment`](../resources/role_assignment.md) takes.
* `invitation_label` (String) The label of the member’s invitation, if it joined by one.
* `name` (String) The user’s name, if known.
* `role_ids` (List of String) The IDs of the assigned roles.
* `user_id` (String) The user ID, unless the member is an invitation nobody redeemed yet.

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
