---
title: "tenzir_organization"
description: "The tenzir_organization resource of the Tenzir Terraform provider."
canonical: https://tenzir.com/docs/reference/terraform/resources/organization
source: https://tenzir.com/docs/reference/terraform/resources/organization.md
section: "Docs"
---

# tenzir_organization

> The tenzir_organization resource of the Tenzir Terraform provider.

An organization.

Without `plan`, the provider’s authenticated user becomes the sole owner of a new Community organization; this needs `User.createOrganization` on that user. Terraform leaves subsequent plan changes to its owners.

With `plan = "provisioned"`, a platform administrator sets the organization up, such as Tenzir’s demo organization: the platform creates it on the provisioned plan, which has everything Enterprise has and bills nothing, and which nobody in the organization can change. It has no members; add the account that manages it as its owner with [`tenzir_organization_member`](organization_member.md). This needs `Root.createOrganization`, which only platform administrators hold.

Changing it needs `Organization.update`, and deleting it `Organization.delete`. The platform refuses to delete an organization that still holds workspaces or ingest endpoints, and refuses to move the slug of an organization on Community.

## Example usage

```hcl
# A platform administrator sets up an organization on the provisioned plan.
# It starts without members: see tenzir_organization_member for making the
# managing account its owner.
resource "tenzir_organization" "demo" {
  slug = "demo"
  name = "Demo"
  plan = "provisioned"
}


# Omit the plan to create a Community organization with the authenticated
# user as its sole owner (User.createOrganization).
resource "tenzir_organization" "acme" {
  slug = "acme"
}
```

## Schema

### Required

* `slug` (String) The organization’s name in URLs: lowercase letters, digits and single dashes, unique across the platform.

### Optional

* `icon_url` (String) The URL of the organization icon.
* `name` (String) The display name. Defaults to the slug.
* `plan` (String) `provisioned` to set the organization up as a platform administrator; the only value. Unset, Terraform does not manage the plan. The platform cannot move an organization onto or off the provisioned plan, so changing this replaces the organization.

### Read-only

* `id` (String) The organization ID, which the platform picks.

## Import

Import an existing object with [`terraform import`](https://developer.hashicorp.com/terraform/cli/commands/import):

```sh
# An ID or a slug.
terraform import tenzir_organization.demo demo
```

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
