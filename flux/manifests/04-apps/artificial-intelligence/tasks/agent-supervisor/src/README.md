# agent-supervisor (Python)

Runner for the hourly supervisor tick. `invoke.py` collects MR-board facts
via the GitLab REST API, sends the fact sheet to homelab-agent over kagent
A2A for triage, validates the returned queue json, and rewrites the queue
issue body in place. `selfcheck.py` runs the built-in checks (pure logic,
no network).

> **Navigation**: [← Back to agent-supervisor README](../README.md)

## Pipeline

```text
find-or-create queue issue (label: agent-supervisor)
  -> open MRs + head pipelines + merged-since-checked + failed main pipelines
  -> homelab-agent judgment turn (task.md + fact sheet)
  -> validate queue json (schema, clamps)
  -> rewrite the queue issue body (checked-at: state marker)
```

A2A unavailable or a bad queue block: the prior queue body stands and the
job exits nonzero (visible in job history), mirroring the dependency-review
lesson that a failed judgment turn must not overwrite a good prior record.

## Environment

| Variable            | Default                     | Description                            |
| ------------------- | --------------------------- | -------------------------------------- |
| `A2A_URL`           | (required)                  | homelab-agent A2A endpoint             |
| `GITLAB_TOKEN`      | (required)                  | token with MR reads + issue read/write |
| `GITLAB_API`        | `https://gitlab.com/api/v4` | GitLab REST base                       |
| `GITLAB_PROJECT`    | `Apocrathia/homelab`        | project path                           |
| `PROMPT_PATH`       | `/scripts/task.md`          | first-turn prompt                      |
| `CONTINUATION_PATH` | `/scripts/continuation.md`  | follow-up turns                        |
| `MAX_TURNS`         | `6`                         | max `message/send` calls               |
| `HTTP_TIMEOUT_S`    | `300`                       | A2A HTTP timeout                       |
| `DRY_RUN`           | `false`                     | log the queue update, write nothing    |

## Local dev

```bash
cd src
uv sync
uv run python selfcheck.py
DRY_RUN=true A2A_URL=http://127.0.0.1:8083/agents/kagent/homelab-agent/ \
  GITLAB_TOKEN=... uv run python invoke.py
```

After changing dependencies: `uv lock` (then re-check the cp315
wheel-only install; see the 33bdf3c24 OOM lesson).
