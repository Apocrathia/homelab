---
title: "tenzir_current_user"
description: "The tenzir_current_user data source of the Tenzir Terraform provider."
canonical: https://tenzir.com/docs/reference/terraform/data-sources/current_user
source: https://tenzir.com/docs/reference/terraform/data-sources/current_user.md
section: "Docs"
---

# tenzir_current_user

> The tenzir_current_user data source of the Tenzir Terraform provider.

The user that the provider’s credential acts as, such as to make the account that manages an organization its owner with [`tenzir_organization_member`](../resources/organization_member.md). Needs no permission; fails for a credential that is no user’s.

## Example usage

```hcl
data "tenzir_current_user" "me" {}
```

## Schema

### Read-only

* `email` (String) The email address, if known.
* `id` (String) The user ID.
* `name` (String) The name, if known.

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
