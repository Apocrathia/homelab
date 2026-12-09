---
title: "Create workspace"
description: "Creates a workspace in an organization."
canonical: https://tenzir.com/docs/reference/api/workspaces/create-workspace
source: https://tenzir.com/docs/reference/api/workspaces/create-workspace.md
section: "Docs"
---

# Create workspace

> Creates a workspace in an organization.

`POST /api/organizations/{org}/workspaces`

Creates a workspace in an organization. Community organizations are limited to 1 workspace; creating another fails with 402 UpgradeRequired. Requires Organization.createWorkspace.

Authentication: `bearer` + `session` + `apiKey`.

## Path parameters

* `org` (`Id / Slug`, required): An organization identified by its ID or slug

  Any of:

  * **Id** (`string`)
  * **Slug** (`string`)

## Request body (`application/json`, required)

* `slug` (`string`, required) Length: `<= 40`.
* `name` (`string | null`, optional) Length: `>= 1`.
* `iconUrl` (`string | null`, optional)

## Responses

### `201`: The unit a user works in, holding the deployments, pipelines, and secrets that belong together

Media type: `application/json`

* `id` (`string`, required): A UUID
* `slug` (`string`, required) Length: `<= 40`.
* `name` (`string`, required) Length: `>= 1`.
* `iconUrl` (`string | null`, optional)
* `orgId` (`string`, required): A UUID
* `createdAt` (`string`, required)
* `protectedBranches` (`array<string>`, required): The patterns naming the protected branches of a workspace. A branch is protected when any pattern matches its whole name. Items: `<= 100`.

### `400`: CredentialConflict | Validation

Media type: `application/json`

Any of:

* **CredentialConflict** (`CredentialConflict`)

  * `_tag` (`"CredentialConflict"`, required)
  * `message` (`string`, required)

* **Validation** (`Validation`)

  * `_tag` (`"Validation"`, required)
  * `message` (`string`, required)

### `401`: Unauthenticated

Media type: `application/json`

* `_tag` (`"Unauthenticated"`, required)
* `message` (`string`, required)

### `402`: UpgradeRequired

Media type: `application/json`

* `_tag` (`"UpgradeRequired"`, required)
* `message` (`string`, required)

### `403`: Unauthorized

Media type: `application/json`

* `_tag` (`"Unauthorized"`, required)
* `message` (`string`, required)

### `404`: NotFound

Media type: `application/json`

* `_tag` (`"NotFound"`, required)

### `409`: SlugTaken | UsageRestricted

Media type: `application/json`

Any of:

* **SlugTaken** (`SlugTaken`)

  * `_tag` (`"SlugTaken"`, required)
  * `message` (`string`, required)

* **UsageRestricted** (`UsageRestricted`)

  * `_tag` (`"UsageRestricted"`, required)
  * `message` (`string`, required)
  * `resolution` (`string`, required)
  * `state` (`enum`, required): The state of a deployment, from least to most restricted. `locked`: its pipelines keep running, but no configuration change reaches it, which includes starting, stopping, pausing and deleting pipelines, no ad-hoc pipeline starts on it, and it cannot run as a larger type; deleting it and downsizing it still work. It ends on its own once usage is back within limits. `suspended`: what a locked deployment refuses, and it runs no pipelines, and a Tenzir-hosted one does not run at all. It ends only when the deployment is resumed, which the usage limit allows once usage is back within limits. Allowed values: `active`, `locked`, `suspended`.
  * `operation` (`enum`, required): What the state of a deployment or an ingest endpoint admits or refuses on it: delivering a configuration to it, changing the branch it follows, starting an ad-hoc pipeline on it, creating it, running it as a larger type, resuming it from a suspension, accepting events at an ingest endpoint, and creating one. Allowed values: `deliverConfiguration`, `changeTracker`, `startAdhocPipeline`, `createDeployment`, `upsize`, `resume`, `ingest`, `createIngestEndpoint`.

### `500`: InternalServerError

Media type: `application/json`

* `_tag` (`"InternalServerError"`, required)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
