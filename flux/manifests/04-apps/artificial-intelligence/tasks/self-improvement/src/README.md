# self-improvement (Python)

Runner for the hourly self-improve iteration. `invoke.py` collects
MR-board facts via the GitLab REST API (open MRs with pipeline and thread
state, merged-since, failed default-branch pipelines), sends the task
prompt plus fact sheet to homelab-agent over kagent A2A (the agent runs
the ported self-improve loop: find, pick one AFK-safe item, implement via
the GitLab API, ship an MR), validates the returned iteration json,
verifies the claimed MR exists in the `agent/*` lane, and rewrites the
work-log issue body in place. `selfcheck.py` runs the built-in checks
(pure logic, no network).

> **Navigation**: [← Back to self-improvement README](../README.md)

## Pipeline

```text
find-or-create work-log issue (label: self-improvement)
  -> open MRs + head pipelines + unresolved threads + merged-since + failed main pipelines
  -> homelab-agent iteration turns (task.md + fact sheet; continuation.md follow-ups)
  -> validate iteration json (schema, clamps)
  -> verify the claimed MR exists and is in the agent/* lane
  -> rewrite the work-log issue body (checked-at/claim state markers)
```

A2A unavailable, a bad iteration block, or an unparseable reply: the prior
log body stands and the job exits nonzero (visible in job history),
mirroring the dependency-review lesson that a failed agent turn must not
overwrite a good prior record. Reply parsing takes the LAST fenced json
object (the parsed reply is every turn joined together; an earlier turn's
draft block must not shadow the final one), tolerates fence-tag
case/spelling variance, fences inside json string values, and trailing
commas, and a parse failure logs the full reply at ERROR — the old 300-char
window hid the actual breakage twice (2026-11-23 19:11Z fire, both pods). A busy agent session (kagent's
"input was not accepted" rejection) is the one waited-out exception: the
runner re-attempts acceptance every 60s up to `SESSION_WAIT_BUDGET_S`
before failing, so an orphaned server-side task no longer costs the tick.
A claimed MR that cannot be verified
(missing or outside `agent/*`) is logged as unverified with the MR
de-linked, not recorded as fact.

## Environment

| Variable                | Default                     | Description                                      |
| ----------------------- | --------------------------- | ------------------------------------------------ |
| `A2A_URL`               | (required)                  | homelab-agent A2A endpoint                       |
| `GITLAB_TOKEN`          | (required)                  | token with MR/pipeline reads + issue read/write  |
| `GITLAB_API`            | `https://gitlab.com/api/v4` | GitLab REST base                                 |
| `GITLAB_PROJECT`        | `Apocrathia/homelab`        | project path                                     |
| `PROMPT_PATH`           | `/scripts/task.md`          | first-turn prompt                                |
| `CONTINUATION_PATH`     | `/scripts/continuation.md`  | follow-up turns                                  |
| `MAX_TURNS`             | `8`                         | max `message/send` calls                         |
| `HTTP_TIMEOUT_S`        | `600`                       | per-turn A2A read timeout                        |
| `SESSION_WAIT_BUDGET_S` | `2400`                      | per-send cap on waiting out a busy agent session |
| `DRY_RUN`               | `false`                     | log the work-log update, write nothing           |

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
