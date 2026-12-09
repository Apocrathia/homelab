---
title: "Set up your agent"
description: "Give an AI agent what it needs to try Tenzir before you sign up, operate your deployments, write and test pipelines on your machine, and map events to security schemas."
canonical: https://tenzir.com/docs/guides/set-up-your-agent
source: https://tenzir.com/docs/guides/set-up-your-agent.md
section: "Docs"
---

# Set up your agent

> Give an AI agent what it needs to try Tenzir before you sign up, operate your deployments, write and test pipelines on your machine, and map events to security schemas.

An AI agent can do real work with Tenzir: operate your deployments, write and test pipelines on your machine, and map events to security schemas. Three building blocks make that work. The platform’s MCP server lets the agent act on your deployments and read our documentation, the `tenzir` skill gives it the documentation without MCP, and the `tenzir` command lets it run pipelines locally and check its own work. Your agent doesn’t even need you to sign up first: it can sign up by itself and try Tenzir in a sandbox.

What you need

* **Operate deployments, work with live data, and read our docs:** connect the platform via MCP.
* **Try Tenzir before you sign up:** point the agent at the platform’s auth.md.
* **Write and test pipelines and packages on your machine:** install the `tenzir` command, and the `tenzir` skill if your agent works without MCP.
* **Map events to OCSF, ASIM, CIM, ECS, UDM, or EDM, or produce CEF or LEEF:** use the schema skills, which the MCP server serves, or install them locally.

## Connect via MCP

An agent connected via MCP operates your deployments on your behalf: it starts and stops pipelines, runs ad-hoc pipelines on live data, and changes and deploys configurations. It also reads our documentation and schema references for the Tenzir release of your deployment through the server, so it needs no skills installed.

For Claude Code, add the server, then start Claude Code and run `/mcp` to sign in:

```sh
claude mcp add --transport http tenzir https://platform.tenzir.com/mcp
```

Our guide on [connecting to Tenzir](connect-to-tenzir.md) sets up Codex and other clients.

## Let your agent sign up by itself

Your agent can sign up for Tenzir by itself and try it for a day, before you create an account. It reads the platform’s [auth.md](https://platform.tenzir.com/auth.md), a file that walks agents through signing up, and gets a sandbox of its own. When you like what it built, you claim the agent and keep its sandbox.

### Start your agent in a sandbox

Ask your agent to sign up without your email address:

```prompt
Read https://platform.tenzir.com/auth.md and sign up for Tenzir without my email address. Then create a Tenzir-hosted deployment in your sandbox and show me how a TQL pipeline filters and reshapes a few sample firewall events.
```

The agent gets a **sandbox**: an organization of its own with one workspace, room for one Tenzir-hosted deployment of the smallest type, and free credits that run it for about a day. It works there through the API, the `tenzir` command, or MCP, with short-lived tokens instead of your sign-in. In the sandbox, the agent can change and deploy configurations and run pipelines, but it can’t manage billing or members, create API keys or secrets, or use Git, as our reference on [agent sandboxes](../reference/iam.md#agent-sandboxes) details.

The auth.md protocol, which WorkOS published in 2026, is new, and few agents know it yet. Naming the file in your prompt is enough: it holds every command that the agent runs.

### Claim your agent

Claim the agent within 24 hours of its first request, or the platform removes its sandbox. Ask your agent:

```prompt
I want to keep what you built in Tenzir. Let me claim you with my email address you@example.com.
```

The agent gives you a link. Open it, sign in or create an account, and tell the agent the code that the page shows. From then on, every token that the agent requests acts as you, with exactly your permissions. Through MCP, it gets the same [confirmations](../reference/mcp.md#confirmations) as an agent that you sign in. Through the API or the `tenzir` command, it acts like you in a terminal: it deploys without asking and can handle secrets and API keys.

Once it made a request as you, the agent appears under **Settings** → **Sessions** → **Agent sessions** with a **Claim** badge. **Disconnect** there refuses its next request for good: to come back, it has to sign up and be claimed again. Deleting your account disconnects every agent that you claimed.

The sandbox becomes yours when the agent makes its next request with a new token, or when you next sign in to the platform. It moves to Community and keeps its workspace, its deployment, and the committed configuration, but not the agent’s uncommitted drafts. With a new account, it becomes your first organization. With an existing one, it becomes one more, named `Agent sandbox (<date>)`. If neither happens within the 24 hours, the platform removes the sandbox anyway.

### Sign up with your email address

With an account already, give your agent your email address when it signs up, and it skips the sandbox:

```prompt
Read https://platform.tenzir.com/auth.md and sign up for Tenzir with my email address you@example.com.
```

The agent can’t act until you confirm the claim with the link and the code. After that, it acts as you, like an agent that you [sign in via MCP](../reference/mcp.md#permissions), and you disconnect it the same way.

### Fix a refused request

The platform tells the agent why it refuses a request:

| The message begins with                                 | What to do                                                                                         |
| ------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| Too many agents signed up                               | Wait an hour, or claim the agent.                                                                  |
| A person claimed this agent                             | Have the agent request a new access token, which acts as you.                                      |
| This agent was not claimed in time                      | Have the agent sign up again, which starts a new sandbox.                                          |
| This platform takes no agent that nobody claimed        | Claim the agent first. Sovereign installations create no sandboxes.                                |
| The person who claimed this agent has no Tenzir account | Sign up on the website or via the CLI, then let the agent retry.                                   |
| This agent was disconnected                             | You disconnected it or deleted your account. To bring it back, have it sign up again and claim it. |

## Give your agent the docs

An agent connected via MCP reads our documentation through the server’s `read_docs` tool, and that beats any local copy: it answers for the Tenzir release that your deployment runs, searches across every page, and also serves the schema references for OCSF, ASIM, CIM, ECS, UDM, EDM, CEF, and LEEF. An agent in a sandbox gets the tool too, so it needs nothing installed.

### Search the docs via MCP

Ask your agent about Tenzir, and it searches the docs and reads the pages it needs:

```prompt
Search the Tenzir docs for how to drop duplicate events, and write me a pipeline for the release that my deployment runs.
```

The tool selects the docs of a deployment’s release or a schema reference, searches with a query, and reads single pages, as our MCP reference on the [documentation tool](../reference/mcp.md#documentation) details.

### Use the tenzir skill

Without MCP, such as on your machine or offline, the `tenzir` skill gives your agent our entire documentation, packaged with progressive disclosure: the agent reads a map first and loads individual pages only when it needs them. Install the skill into the current project:

* gh skill

  ```bash
  gh skill install tenzir/skills tenzir
  ```

* uvx skeel

  ```bash
  uvx skeel add tenzir/skills tenzir
  ```

* npx skills

  ```bash
  npx skills add tenzir/skills@tenzir
  ```

Your agent loads the skill when a request is about Tenzir. To make sure that it does, name the skill in your prompt:

```prompt
Use the tenzir skill to explain the difference between the summarize and top operators.
```

For the `tenzir` command itself, an agent needs no skill: `tenzir help --all` lists every command, and `tenzir help <command>` describes its flags.

### Use the schema skills

The schema skills document the security schemas and formats that pipelines map events to. The MCP server serves them through `read_docs`; install them locally for agents without MCP:

| Skill         | What it covers                                                                                                |
| ------------- | ------------------------------------------------------------------------------------------------------------- |
| `tenzir-asim` | Microsoft Sentinel ASIM schemas, normalized fields, aliases, and roles, for mapping events and entities.      |
| `tenzir-cef`  | ArcSight CEF headers, escaping rules, the predefined extension keys, and the ESM event schema behind them.    |
| `tenzir-cim`  | Splunk CIM data models, datasets, fields, tags, constraints, and lookups.                                     |
| `tenzir-ecs`  | Elastic Common Schema fields, fieldsets, categorization values, custom fields, and the OpenTelemetry mapping. |
| `tenzir-edm`  | The FortiSIEM Event Data Model: data models, event attributes, their types, and their names.                  |
| `tenzir-leef` | IBM QRadar LEEF 1.0 and 2.0 headers, delimiters, predefined event attributes, and timestamps.                 |
| `tenzir-ocsf` | OCSF event classes, objects, attributes, profiles, and extensions, across OCSF versions.                      |
| `tenzir-udm`  | Google SecOps UDM fields, event types, and entities, for ingestion payloads and detection logic like YARA-L.  |

Install all of our skills at once, or a single one by its name:

```bash
npx skills add tenzir/skills
npx skills add tenzir/skills@tenzir-ocsf
```

## Let your agent run pipelines

With the `tenzir` command installed, your agent runs TQL on your machine, without a deployment or an account. It can iterate on a pipeline against sample data until the output is what you want, then hand you the result or add it to your configuration.

Install the command as our guide on [installing Tenzir](installation.md) shows. In an environment without a package manager, the agent can also run it ad hoc with [uv](https://docs.astral.sh/uv/):

```sh
uvx tenzir run 'from {x: 42}'
```

The agent runs a pipeline on a file, on standard input, or from a file that holds the pipeline:

```sh
tenzir run 'from_file "events.json" { read_json } | where severity > 3'
cat input.yaml | tenzir run 'read_yaml | select x | write_csv'
tenzir run -f pipeline.tql
```

In a configuration or package directory, the agent can call the operators of its packages once `tenzir package fetch` downloaded them, and test them with `tenzir-test`, as our guide on [writing tests](write-tests.md) shows.

Ask for a result that the agent can check by running it:

```prompt
Write a pipeline that parses these firewall logs into OCSF Network Activity, run it with tenzir run on sample.log until the output validates, then show me the pipeline.
```

The same engine runs in your deployments, so a pipeline that works on your machine runs there too. Our CLI reference lists how [`tenzir run`](../reference/cli.md#tenzir-run) completes a pipeline with standard input and output.
