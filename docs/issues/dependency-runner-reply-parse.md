---
title: "Dependency runners share the self-improvement parse bug (first-match fenced block)"
kind: bug
status: open
severity: medium
source: review
found_at: 2026-11-23
found_by: sustained-run handoff
area: agents
slice: afk
---

# Dependency runners share the self-improvement parse bug (first-match fenced block)

## Problem / desired state

`dependency-review` and `dependency-merge` parse the kagent agent reply with
the same first-match fenced-block regex that broke the self-improvement runner
until !6269 (commit `2a0134d596`, merged 2026-11-23) fixed it. Both runners
join a multi-turn A2A reply and take the FIRST fenced JSON array, so an
earlier turn's draft shadows the final verdict block.

- `tasks/dependency-review/src/invoke.py:327-342` — `parse_agent_verdicts`:
  `_JSON_BLOCK.search` with a lazy `(\[.*?\])` capture.
- `tasks/dependency-merge/src/invoke.py:195-212` — `parse_agent_json`:
  `_JSON_BLOCK.search` with `(\[[^`]\*?\])` (also breaks on backticks inside
  string values).

Confirmed breakage classes from the self-improvement incidents (same reply
shapes hit these runners): draft-shadow (an invalid earlier draft yields an
empty parse; a stale-valid draft yields a silently WRONG parse), fences nested
inside JSON string values truncating the lazy capture, fence-tag variants
(upper-case or suffixed tags such as JSON or jsonc) never matching, and trailing commas failing `json.loads`.

Blast radius:

- `dependency-merge` (invoke.py:310-318): a parse miss empties `decisions` and
  every merge candidate is skipped as "no decision" — the sweep stalls, fails
  safe. A stale-valid draft drives merge/skip decisions from stale data —
  fails dangerous.
- `dependency-review` (invoke.py:588): a miss drops all agent verdicts for the
  sweep's MRs.

## Repro

Not reproducible on demand (intermittent; the self-improvement runner parsed
cleanly at 20:11Z and failed at 18:11/19:11/21:11/22:11Z on the same deployed
code). Unit-level: feed `parse_agent_verdicts` / `parse_agent_json` a joined
reply containing an earlier fenced draft plus a final fenced verdict block.

## Acceptance

- Both runners select the final fenced block: tiered candidates (json-tagged >
  other-tagged > bare, last-first within tier), object/array extent via
  `json.JSONDecoder.raw_decode` at the bracket (string-aware), strict parse
  first with a trailing-comma retry only after strict failure.
- Unfenced prose still fails loudly; parse failures log the full reply, not a
  truncated window.
- Selfchecks cover draft-shadow, nested fences, fence-tag variants, and
  trailing commas for both runners.

## Feedback loop

- `uv run selfcheck.py` in both `tasks/dependency-review/src/` and
  `tasks/dependency-merge/src/`
- `pre-commit run --files` on the touched files
- `kustomize build flux/manifests/04-apps/artificial-intelligence/tasks/`

## Implementation hint

Port !6269's parser shape (`tasks/self-improvement/src/invoke.py`,
`parse_iteration_block` + `_FENCE_OBJ_RE` tier sort) and adapt the extent
decoder from `{` to `[`. Keep each runner's parse function signature.

## Notes

Flagged out-of-scope in the !6269 MR body: "The sibling runners
(dependency-review/merge) carry the same fragile first-match pattern — the
same fix applies when wanted." Runners: CronJobs `dependency-review-sweep`
(`23 */6 * * *`) and `dependency-merge-sweep` (`47 */6 * * *`), `agent-tasks`
namespace. Failure evidence: the 2026-11-23 self-improvement format-fail
streak (both attempts of the 19:11Z and 21:11Z fires, "no iteration json
block in agent reply" on replies ending in valid-looking JSON); full watch
log cites MRs !6258/!6264/!6269 and the runner ConfigMap roll at 22:25Z.
