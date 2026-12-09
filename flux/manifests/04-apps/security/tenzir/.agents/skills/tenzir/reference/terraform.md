---
title: "Overview"
canonical: https://tenzir.com/docs/reference/terraform
source: https://tenzir.com/docs/reference/terraform.md
section: "Docs"
---

# Overview

> The Tenzir Terraform provider manages the platform as code: organizations, workspaces, access, secrets, ingest endpoints, deployments, and the files of a workspace’s configuration. It calls the platform’s API under the same permissions as the app, the CLI, and the MCP server. This page lists how to install and configure the provider and what it manages. Each resource and data source has its own page with every argument and attribute.

The [Tenzir Terraform provider](https://registry.terraform.io/providers/tenzir/tenzir/latest) manages the [platform](../explanations/platform.md) as code: organizations, workspaces, access, secrets, ingest endpoints, deployments, and the files of a workspace’s configuration. It calls the platform’s [API](api.md) under the same permissions as the app, the [CLI](cli.md), and the [MCP server](mcp.md). This page lists how to install and configure the provider and what it manages. Each resource and data source has its own page with every argument and attribute.

## Install

The provider lives in the Terraform Registry as `tenzir/tenzir`. Declare it in your configuration and run `terraform init`:

```hcl
terraform {
  required_providers {
    tenzir = {
      source  = "tenzir/tenzir"
      version = "~> 1.0"
    }
  }
}


provider "tenzir" {}
```

Write-only arguments, which [`tenzir_secret`](terraform/resources/secret.md) uses so that secret values never reach the state, need Terraform 1.11 or later.

Upgrading from 0.x

Version 1.0 targets the current platform and shares no resources with 0.x, which managed the previous platform. There is no state migration: remove the old resources from your state, then import or recreate them with the new ones. To stay on the previous platform, pin `version = "~> 0.1"`.

## Settings

The provider reads these settings from its configuration block, or from the environment when the attribute is absent:

| Attribute    | Environment           | Default                       |
| ------------ | --------------------- | ----------------------------- |
| `url`        | `TENZIR_PLATFORM_URL` | `https://platform.tenzir.dev` |
| `api_key`    | `TENZIR_API_KEY`      | none                          |
| `token`      | `TENZIR_TOKEN`        | none                          |
| `token_file` | `TENZIR_TOKEN_FILE`   | none                          |

The provider finds the API through `/.well-known/tenzir-platform` at `url`. Set exactly one of the credentials:

* **`api_key`**: A user API key (`tnzu_…`), sent as `x-tenzir-api-key`. Create one with `tenzir platform api-key create` from the [CLI](cli.md#manage-the-platform), or with [`tenzir_api_key`](terraform/resources/api_key.md).
* **`token`**: An OIDC bearer token that the platform accepts, sent as `Authorization: Bearer`.
* **`token_file`**: A file that holds such a token. The provider reads the file again for every request, so a job can replace a token that expires during an apply, such as an ID token from GitHub Actions.

```hcl
# Reads TENZIR_API_KEY from the environment.
provider "tenzir" {
  url = "https://platform.tenzir.dev"
}
```

## Permissions

The provider acts as the user behind its credential. An API key’s [policy](iam.md#policies) narrows that user’s permissions further, so the user and the key both need every action that the managed resources use. Each resource and data source page names the [actions](iam.md) it needs.

## Identifiers

Arguments such as `organization_id` and `workspace_id` accept an ID or a slug. A slug costs one extra lookup, which needs the parent’s `read` action. Import IDs join the parents and the object with slashes, such as `acme/soc` for the workspace `soc` of the organization `acme`. Each page shows its import format.

## Resources

The provider manages these resources:

| Resource                                                                                                     | Manages                                                                                                     |
| ------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------- |
| [`tenzir_organization`](terraform/resources/organization.md)               | An organization, either a Community organization that you own or one that a platform administrator sets up. |
| [`tenzir_organization_member`](terraform/resources/organization_member.md) | The account that manages an organization set up by a platform administrator.                                |
| [`tenzir_demo_organization`](terraform/resources/demo_organization.md)     | The organization that new users join on signing up. Tenzir-internal.                                        |
| [`tenzir_workspace`](terraform/resources/workspace.md)                     | A workspace with its deployments, secrets, and configuration repository.                                    |
| [`tenzir_role`](terraform/resources/role.md)                               | A custom role of an organization.                                                                           |
| [`tenzir_role_assignment`](terraform/resources/role_assignment.md)         | One role of one member.                                                                                     |
| [`tenzir_api_key`](terraform/resources/api_key.md)                         | A user API key and its policy.                                                                              |
| [`tenzir_secret`](terraform/resources/secret.md)                           | A secret of an organization, a workspace, or a deployment.                                                  |
| [`tenzir_ingest_endpoint`](terraform/resources/ingest_endpoint.md)         | An ingest endpoint and the deployments that may read it.                                                    |
| [`tenzir_deployment`](terraform/resources/deployment.md)                   | A self-hosted deployment.                                                                                   |
| [`tenzir_deployment_key`](terraform/resources/deployment_key.md)           | The key a self-hosted deployment connects with.                                                             |
| [`tenzir_hosted_deployment`](terraform/resources/hosted_deployment.md)     | A deployment that Tenzir runs.                                                                              |
| [`tenzir_configuration_file`](terraform/resources/configuration_file.md)   | One file on a branch of a workspace’s configuration, such as a pipeline.                                    |

## Data sources

The provider reads these data sources:

| Data source                                                                                                 | Reads                                                                 |
| ----------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------- |
| [`tenzir_current_user`](terraform/data-sources/current_user.md)           | The user that the provider’s credential acts as.                      |
| [`tenzir_organization`](terraform/data-sources/organization.md)           | An organization, by ID or slug.                                       |
| [`tenzir_workspace`](terraform/data-sources/workspace.md)                 | A workspace, by ID or slug.                                           |
| [`tenzir_members`](terraform/data-sources/members.md)                     | The members of an organization, their roles, and pending invitations. |
| [`tenzir_roles`](terraform/data-sources/roles.md)                         | The built-in and custom roles of an organization.                     |
| [`tenzir_deployment`](terraform/data-sources/deployment.md)               | Whether a deployment is connected, and what it last reported.         |
| [`tenzir_deployment_types`](terraform/data-sources/deployment_types.md)   | The sizes, regions, and prices of hosted deployments in a workspace.  |
| [`tenzir_deployment_images`](terraform/data-sources/deployment_images.md) | The deployment images that match the platform.                        |

## Example

This configuration creates a workspace with a hosted deployment, a secret that the deployment reads, and a pipeline that it runs:

```hcl
data "tenzir_organization" "acme" {
  slug = "acme"
}


resource "tenzir_workspace" "soc" {
  organization_id = data.tenzir_organization.acme.id
  slug            = "soc"
  name            = "Security Operations"
}


resource "tenzir_hosted_deployment" "cloud" {
  organization_id = data.tenzir_organization.acme.id
  workspace_id    = tenzir_workspace.soc.id
  name            = "Cloud"
}


variable "splunk_token" {
  type      = string
  sensitive = true
  ephemeral = true
}


resource "tenzir_secret" "splunk" {
  organization_id = data.tenzir_organization.acme.id
  workspace_id    = tenzir_workspace.soc.id
  name            = "splunk-hec-token"
  value           = var.splunk_token
  value_version   = 1
}


resource "tenzir_configuration_file" "forward" {
  organization_id = data.tenzir_organization.acme.id
  workspace_id    = tenzir_workspace.soc.id
  path            = "pipelines/forward.tql"
  content         = <<-TQL
    ---
    name: Forward alerts to Splunk
    ---
    subscribe "alerts"
    to_splunk "https://splunk.example.com:8088",
      hec_token=secret("splunk-hec-token")
  TQL
  commit_message = "Forward alerts to Splunk"
}
```

The hosted deployment follows the `main` branch of the workspace’s configuration, so it starts the pipeline once the commit lands.

## See also

* [Control access](../guides/control-access.md)
* [Add a deployment](../guides/add-a-deployment.md)
* [IAM](iam.md)
* [API](api.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
