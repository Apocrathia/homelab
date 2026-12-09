---
title: "tenzir_organization"
description: "The tenzir_organization data source of the Tenzir Terraform provider."
canonical: https://tenzir.com/docs/reference/terraform/data-sources/organization
source: https://tenzir.com/docs/reference/terraform/data-sources/organization.md
section: "Docs"
---

# tenzir_organization

> The tenzir_organization data source of the Tenzir Terraform provider.

An organization, looked up by ID or slug. Needs `Organization.read`.

## Example usage

```hcl
data "tenzir_organization" "acme" {
  slug = "acme"
}
```

## Schema

### Optional

* `id` (String) The organization ID. Set this or `slug`.
* `slug` (String) The organization’s name in URLs. Set this or `id`.

### Read-only

* `icon_url` (String) The URL of the organization icon.
* `member_count` (Number) How many users are members.
* `name` (String) The display name.

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
