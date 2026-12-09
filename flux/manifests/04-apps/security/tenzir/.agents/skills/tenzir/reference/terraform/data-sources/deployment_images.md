---
title: "tenzir_deployment_images"
description: "The tenzir_deployment_images data source of the Tenzir Terraform provider."
canonical: https://tenzir.com/docs/reference/terraform/data-sources/deployment_images
source: https://tenzir.com/docs/reference/terraform/data-sources/deployment_images.md
section: "Docs"
---

# tenzir_deployment_images

> The tenzir_deployment_images data source of the Tenzir Terraform provider.

The deployment images that match the platform. The list is empty when the platform cannot ask its registry.

## Example usage

```hcl
data "tenzir_deployment_images" "all" {}


output "default_image" {
  value = data.tenzir_deployment_images.all.default
}
```

## Schema

### Read-only

* `default` (String) The image a new deployment starts on unless told otherwise; null when no matching image is available.
* `images` (Attributes List) The images since the platform’s release, newest first. (see [nested schema](deployment_images.md#nestedatt--images))

[]()

### Nested schema for `images`

Read-only:

* `reference` (String) The full image reference.
* `tag` (String) The image tag.
* `title` (String) A human-readable title.

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
