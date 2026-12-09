---
title: "tenzir_ingest_endpoint"
description: "The tenzir_ingest_endpoint resource of the Tenzir Terraform provider."
canonical: https://tenzir.com/docs/reference/terraform/resources/ingest_endpoint
source: https://tenzir.com/docs/reference/terraform/resources/ingest_endpoint.md
section: "Docs"
---

# tenzir_ingest_endpoint

> The tenzir_ingest_endpoint resource of the Tenzir Terraform provider.

An ingest endpoint: a URL that turns every request sent to it with its token into one event, for pipelines on the deployments of the organization that may read it. Destroying it drops the events it buffers.

Needs `Organization.createIngestEndpoint` and `IngestEndpoint.read`, `IngestEndpoint.readToken`, `IngestEndpoint.update` and `IngestEndpoint.delete`.

## Example usage

```hcl
resource "tenzir_ingest_endpoint" "webhooks" {
  organization_id = data.tenzir_organization.acme.id
  name            = "webhooks"
  description     = "Alerts from the ticketing system"
  readable_by = {
    workspaces = [tenzir_workspace.soc.id]
  }
}


output "webhook_url" {
  value = tenzir_ingest_endpoint.webhooks.url
}
```

## Schema

### Required

* `name` (String) The name pipelines refer to the endpoint by: 3 to 21 lowercase letters, digits and single dashes. Changing it replaces the endpoint.
* `organization_id` (String) The ID or slug of the organization.

### Optional

* `description` (String) What the endpoint receives.
* `readable_by` (Attributes) Restricts which deployments may read the endpoint. Without it, every deployment that the owner reaches may read; with it, only those listed, and none when both lists are empty. (see [nested schema](ingest_endpoint.md#nestedatt--readable_by))

### Read-only

* `id` (String) The endpoint ID.
* `token` (String, Sensitive) The token senders authenticate with.
* `url` (String) Where senders post events, at any path. Null when the platform has no host for ingest endpoints.

[]()

### Nested schema for `readable_by`

Optional:

* `deployments` (Set of String) IDs of deployments that may read.
* `workspaces` (Set of String) IDs of workspaces whose deployments, including future ones, may read.

## Import

Import an existing object with [`terraform import`](https://developer.hashicorp.com/terraform/cli/commands/import):

```sh
# <organization ID or slug>/<endpoint ID>
terraform import tenzir_ingest_endpoint.webhooks acme/01a1a206-0623-7ac3-b6c8-7cbce7b57de2
```

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
