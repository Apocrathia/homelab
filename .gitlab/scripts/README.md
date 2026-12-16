# `.gitlab/scripts/`: CI job scripts

CI-side Python, stdlib-only self-tests for each. `pre_commit_jobs.py`
generates the per-hook pre-commit child pipeline from
`.pre-commit-config.yaml` (image + version pin copied from
`pre-commit-generate` in `../pre-commit.gitlab-ci.yml`, so Renovate keeps
managing one pin). The MR change-summary job is the other consumer:
`mr_change_summary_prompt.py` renders the agent prompt from `CI_*`
variables, filtering the MR diff to version-pin hunks; the invoke side,
`mr_change_summary_invoke.py`, calls the `mr-summary-agent` over A2A,
posts the MR note, and skips inference when a hash trailer says the
filtered diff has not changed.

> **Navigation**: [← Home](../README.md)
