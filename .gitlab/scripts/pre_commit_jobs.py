#!/usr/bin/env python3
"""Generate one GitLab CI job per pre-commit repo (dynamic child pipeline).

Parses .pre-commit-config.yaml and emits a child-pipeline YAML with one
job per repo, running that repo's hooks via one
``pre-commit run <hook-id> --all-files`` script line each (GitLab fails
the job on the first non-zero line). Hooks scoped to other stages
(e.g. pre-push) are skipped, matching what ``pre-commit run --all-files``
does locally. The image and PRE_COMMIT_VERSION pin are copied from the
generate job in .gitlab/pre-commit.gitlab-ci.yml, so Renovate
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
GENERATE_JOB = "generate"
HOOK_JOB_STAGE = "pre-commit"
JOB_TIMEOUT = "15m"

# Repo slugs double as job names and cache-key fragments; hook ids appear
# in generated script lines.
_SLUG_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]*$")
# Top-level child-config keys a repo slug must not shadow.
_RESERVED = {"workflow", "stages", "include", "default", "variables"}


def _repo_slug(repo: str) -> str:
    """Last URL path segment (or ``local``) as the job name."""
    slug = repo.rstrip("/").removesuffix(".git").rsplit("/", 1)[-1]
    if not _SLUG_RE.match(slug) or slug in _RESERVED:
        raise ValueError(f"repo slug is not job-name-safe: {slug!r}")
    return slug


def ci_hook_groups(config: dict) -> list[tuple[str, list[str]]]:
    """Return (repo_slug, hook_ids) per repo with pre-commit-stage hooks.

    A hook without explicit ``stages`` inherits the config's
    ``default_stages``; when that is unset too it runs at every stage
    (pre-commit's default), so it is included. Repos whose hooks are all
    stage-excluded are skipped. Hook ids must stay unique because the
    generated script lines address hooks by id.
    """
    default_stages = config.get("default_stages")
    groups: list[tuple[str, list[str]]] = []
    seen_ids: set[str] = set()
    for repo in config.get("repos", []):
        ids: list[str] = []
        for hook in repo.get("hooks", []):
            stages = hook.get("stages", default_stages)
            if stages is not None and "pre-commit" not in stages:
                continue
            hook_id = hook["id"]
            if not _SLUG_RE.match(hook_id):
                raise ValueError(f"hook id is not script-safe: {hook_id!r}")
            if hook_id in seen_ids:
                raise ValueError(f"duplicate hook id: {hook_id!r}")
            seen_ids.add(hook_id)
            ids.append(hook_id)
        if ids:
            groups.append((_repo_slug(repo.get("repo", "local")), ids))
    slugs = [slug for slug, _ in groups]
    if len(slugs) != len(set(slugs)):
        raise ValueError(f"duplicate repo slug: {slugs!r}")
    return groups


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
    groups: list[tuple[str, list[str]]], image: dict, variables: dict
) -> dict:
    """Build the child pipeline: one job per repo, running its hooks."""
    jobs: dict = {}
    for slug, hook_ids in groups:
        job_vars = dict(variables)
        job_vars["PRE_COMMIT_HOME"] = "$CI_PROJECT_DIR/.cache/pre-commit"
        jobs[slug] = {
            "stage": HOOK_JOB_STAGE,
            "image": image,
            "variables": job_vars,
            "cache": {
                "key": {
                    "files": [".pre-commit-config.yaml"],
                    "prefix": f"pre-commit-bookworm-{slug}",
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
                *[
                    f"pre-commit run {hook_id} --all-files"
                    " --show-diff-on-failure"
                    for hook_id in hook_ids
                ],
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
        ci_hook_groups(config), template["image"], variables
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
