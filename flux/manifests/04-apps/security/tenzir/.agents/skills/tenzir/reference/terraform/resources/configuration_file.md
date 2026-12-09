---
title: "tenzir_configuration_file"
description: "The tenzir_configuration_file resource of the Tenzir Terraform provider."
canonical: https://tenzir.com/docs/reference/terraform/resources/configuration_file
source: https://tenzir.com/docs/reference/terraform/resources/configuration_file.md
section: "Docs"
---

# tenzir_configuration_file

> The tenzir_configuration_file resource of the Tenzir Terraform provider.

One text file on one branch of a workspace’s configuration repository, such as a pipeline at `pipelines/<name>.tql`. Deployments that follow the branch run what it declares.

Every create, update and delete is one commit by the credential’s user, which the provider makes against the branch tip it read the file at. When the branch moves in between, it reads the file again and retries, up to three attempts. Writes to the same branch wait for each other within one Terraform run. The provider does not touch configuration drafts, so edits that someone has not published in the web UI stay as they are.

Creating a file that exists with other content fails; import it instead. Deleting a file that is gone succeeds. Package files (`package.yaml`, `package.lock`, `src/`) are refused, because deployments do not run them yet. After a write, the provider warns when the branch holds something no deployment would take.

Needs a user’s credential and `Workspace.read`, `Workspace.readFileTree`, `Workspace.readFile`, `Workspace.readConfiguredPipelines`, and `WorkspaceBranch.commitChanges` on the branch, which branch protection governs.

## Example usage

```hcl
resource "tenzir_configuration_file" "ingest" {
  organization_id = data.tenzir_organization.acme.id
  workspace_id    = tenzir_workspace.soc.id
  branch          = "main"
  path            = "pipelines/ingest.tql"
  content         = <<-TQL
    ---
    name: Ingest Suricata alerts
    ---
    from_file "/var/log/suricata/eve.json", follow=true {
      read_suricata
    }
    publish "suricata"
  TQL
  commit_message = "Ingest Suricata alerts"
}


resource "tenzir_configuration_file" "settings" {
  organization_id = data.tenzir_organization.acme.id
  workspace_id    = tenzir_workspace.soc.id
  path            = "tenzir.yaml"
  content         = file("${path.module}/tenzir.yaml")
}
```

## Schema

### Required

* `content` (String) The file’s text. A pipeline file is TQL, optionally after YAML frontmatter between `---` lines that sets `name` or `disabled`.
* `organization_id` (String) The ID or slug of the organization.
* `path` (String) The file’s path in the repository, such as `pipelines/ingest.tql` or `tenzir.yaml`.
* `workspace_id` (String) The ID or slug of the workspace whose repository holds the file.

### Optional

* `branch` (String) The branch that holds the file. Defaults to `main`, which every new workspace has. The branch must exist.
* `commit_message` (String) The message of the commits that create and update the file. Defaults to `terraform: create <path>` or `terraform: update <path>`; deleting says `terraform: delete <path>`. Changing only the message commits nothing.

### Read-only

* `commit` (String) The commit that holds the content: the one the last write made, or the branch tip when the content was already there. It does not follow later commits to other files.
* `id` (String) `<organization ID>/<workspace ID>/<branch>:<path>`.

## Import

Import an existing object with [`terraform import`](https://developer.hashicorp.com/terraform/cli/commands/import):

```sh
# <organization>/<workspace>/<branch>:<path>, the first two each an ID or a
# slug. The first colon ends the branch, which may contain slashes.
terraform import tenzir_configuration_file.ingest acme/soc/main:pipelines/ingest.tql
```

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
