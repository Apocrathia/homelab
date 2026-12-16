#!/usr/bin/env python3
"""Generate one GitLab CI job per pre-commit hook (dynamic child pipeline).

Parses .pre-commit-config.yaml and emits a child-pipeline YAML where each
hook that runs at the pre-commit stage becomes its own job running
``pre-commit run <hook-id> --all-files``. Hooks scoped to other stages
(e.g. pre-push) are skipped, matching what ``pre-commit run --all-files``
does locally. The image and PRE_COMMIT_VERSION pin are copied from the
pre-commit-generate job in .gitlab/pre-commit.gitlab-ci.yml, so Renovate
keeps managing a single pin.

Paths resolve from this file, so any cwd works:

    python3 .gitlab/scripts/pre_commit_jobs.py > pre-commit-jobs.yml
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = REPO_ROOT / ".pre-commit-config.yaml"
CI_TEMPLATE_PATH = REPO_ROOT / ".gitlab" / "pre-commit.gitlab-ci.yml"
GENERATE_JOB = "pre-commit-generate"
HOOK_JOB_STAGE = "pre-commit"
JOB_TIMEOUT = "15m"

# Hook ids double as job-name suffixes and cache-key fragments.
_HOOK_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]*$")


def ci_hooks(config: dict) -> list[str]:
    """Return hook ids that run at the pre-commit stage, in config order.

    A hook without explicit ``stages`` inherits the config's
    ``default_stages``; when that is unset too it runs at every stage
    (pre-commit's default), so it is included.
    """
    default_stages = config.get("default_stages")
    ids: list[str] = []
    for repo in config.get("repos", []):
        for hook in repo.get("hooks", []):
            stages = hook.get("stages", default_stages)
            if stages is not None and "pre-commit" not in stages:
                continue
            hook_id = hook["id"]
            if not _HOOK_ID_RE.match(hook_id):
                raise ValueError(f"hook id is not job-name-safe: {hook_id!r}")
            if hook_id in ids:
                raise ValueError(f"duplicate hook id: {hook_id!r}")
            ids.append(hook_id)
    return ids


# Workaround for gitlab-org/gitlab#594093: on MR (detached) parent
# pipelines, a child whose jobs carry no rules gets the implicit
# only: [branches, tags] default; the child inherits the parent's MR
# association, branch? is false, and every job is filtered out
# (bridge fails with downstream_pipeline_creation_failed). A matching
# workflow:rules block drops that implicit default and includes the jobs.
WORKFLOW = {
    "rules": [{"if": '$CI_PIPELINE_SOURCE == "parent_pipeline"'}]
}


def build_pipeline(
    hook_ids: list[str], image: dict, variables: dict
) -> dict:
    """Build the child pipeline: one job per hook id."""
    jobs: dict = {}
    for hook_id in hook_ids:
        job_vars = dict(variables)
        job_vars["PRE_COMMIT_HOME"] = "$CI_PROJECT_DIR/.cache/pre-commit"
        jobs[f"pre-commit-{hook_id}"] = {
            "stage": HOOK_JOB_STAGE,
            "image": image,
            "variables": job_vars,
            "cache": {
                "key": {
                    "files": [".pre-commit-config.yaml"],
                    "prefix": f"pre-commit-bookworm-{hook_id}",
                },
                "paths": [".cache/pre-commit/"],
            },
            "timeout": JOB_TIMEOUT,
            "retry": {
                "max": 1,
                "when": [
                    "stuck_or_timeout_failure",
                    "job_execution_timeout",
                ],
            },
            "script": [
                "pip install --quiet --break-system-packages "
                "\"pre-commit==${PRE_COMMIT_VERSION}\"",
                "export PATH=\"${HOME}/.local/bin:${PATH}\"",
                f"pre-commit run {hook_id} --all-files --show-diff-on-failure",
            ],
            "allow_failure": False,
        }
    return {"workflow": WORKFLOW, "stages": [HOOK_JOB_STAGE], **jobs}


def main(argv: list[str]) -> int:
    import yaml  # behind this boundary so the stdlib-only self-test needs no deps

    class _NoAliasDumper(yaml.SafeDumper):
        def ignore_aliases(self, data: object) -> bool:
            return True


    config_path = Path(argv[1]) if len(argv) > 1 else CONFIG_PATH
    ci_path = Path(argv[2]) if len(argv) > 2 else CI_TEMPLATE_PATH

    config = yaml.safe_load(config_path.read_text())
    ci = yaml.safe_load(ci_path.read_text())
    template = ci.get(GENERATE_JOB)
    if not isinstance(template, dict) or "image" not in template:
        raise ValueError(
            f"{ci_path}: job {GENERATE_JOB!r} with an image is required"
        )
    variables = dict(template.get("variables") or {})
    if "PRE_COMMIT_VERSION" not in variables:
        raise ValueError(
            f"{ci_path}: {GENERATE_JOB} must define PRE_COMMIT_VERSION"
        )

    pipeline = build_pipeline(
        ci_hooks(config), template["image"], variables
    )
    yaml.dump(
        pipeline,
        sys.stdout,
        Dumper=_NoAliasDumper,
        sort_keys=False,
        default_flow_style=False,
        width=100,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
