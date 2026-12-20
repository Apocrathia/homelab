#!/usr/bin/env python3
"""Self-test for pre_commit_jobs (stdlib-only; no PyYAML required).

Run from the repo root:

    python3 .gitlab/scripts/pre_commit_jobs_test.py

The module under test imports PyYAML only inside main(), so the pure
helpers can be checked on a bare python. When PyYAML is available, an
end-to-end check runs the real generator against the repo's actual
.pre-commit-config.yaml and .gitlab/pre-commit.gitlab-ci.yml.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

MODULE_PATH = Path(__file__).with_name("pre_commit_jobs.py")

SAMPLE_CONFIG = {
    "repos": [
        {
            "repo": "https://github.com/pre-commit/pre-commit-hooks",
            "hooks": [{"id": "check-yaml"}, {"id": "detect-private-key"}],
        },
        {
            "repo": "local",
            "hooks": [
                {"id": "context-links", "stages": ["pre-commit", "pre-push"]},
                {"id": "no-force-push", "stages": ["pre-push"]},
            ],
        },
    ]
}


def _load_module():
    spec = importlib.util.spec_from_file_location("pre_commit_jobs", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    m = _load_module()

    # ci_hook_groups: stage filter mirrors `pre-commit run --all-files`;
    # repos whose hooks are all stage-excluded disappear.
    assert m.ci_hook_groups(SAMPLE_CONFIG) == [
        ("pre-commit-hooks", ["check-yaml", "detect-private-key"]),
        ("local", ["context-links"]),
    ]

    # default_stages applies to hooks without explicit stages.
    gated = {
        "default_stages": ["pre-push"],
        "repos": [
            {
                "repo": "https://github.com/x/aaa",
                "hooks": [{"id": "a"}, {"id": "b", "stages": ["pre-commit"]}],
            }
        ],
    }
    assert m.ci_hook_groups(gated) == [("aaa", ["b"])]

    # duplicate hook ids and unsafe/reserved repo slugs fail loudly.
    try:
        m.ci_hook_groups({"repos": [{"repo": "x/a", "hooks": [{"id": "x"}, {"id": "x"}]}]})
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate hook id was accepted")
    for bad_repo in ("evil repo", "https://github.com/x/stages"):
        try:
            m.ci_hook_groups({"repos": [{"repo": bad_repo, "hooks": [{"id": "x"}]}]})
        except ValueError:
            pass
        else:
            raise AssertionError(f"unsafe repo was accepted: {bad_repo!r}")

    # build_pipeline: one job per repo, pin copied, per-repo cache key,
    # one run line per hook after the shared prelude.
    image = {"name": "python:3.15-bookworm@sha256:deadbeef", "entrypoint": [""]}
    pipeline = m.build_pipeline(
        [("gitleaks", ["gitleaks"])], image, {"PRE_COMMIT_VERSION": "4.7.0"}
    )
    assert pipeline["stages"] == ["pre-commit"]
    # workflow:rules workaround for gitlab-org/gitlab#594093 (see module)
    assert pipeline["workflow"] == {
        "rules": [{"if": '$CI_PIPELINE_SOURCE == "parent_pipeline"'}]
    }
    assert set(pipeline) == {"workflow", "stages", "gitleaks"}
    job = pipeline["gitleaks"]
    assert job["stage"] == "pre-commit"
    assert job["image"] == image
    assert job["variables"]["PRE_COMMIT_VERSION"] == "4.7.0"
    assert job["variables"]["PRE_COMMIT_HOME"] == "$CI_PROJECT_DIR/.cache/pre-commit"
    assert job["cache"]["key"]["prefix"] == "pre-commit-bookworm-gitleaks"
    assert job["cache"]["key"]["files"] == [".pre-commit-config.yaml"]
    assert job["script"][0].startswith("pip install --quiet --break-system-packages")
    assert job["script"][1] == 'export PATH="${HOME}/.local/bin:${PATH}"'
    assert job["script"][2] == "pre-commit run gitleaks --all-files --show-diff-on-failure"

    multi = m.build_pipeline(
        [("ruff-pre-commit", ["ruff", "ruff-format"])], image, {}
    )["ruff-pre-commit"]["script"]
    assert multi[2:] == [
        "pre-commit run ruff --all-files --show-diff-on-failure",
        "pre-commit run ruff-format --all-files --show-diff-on-failure",
    ]

    # End-to-end: real config -> real child-pipeline YAML.
    try:
        import yaml  # noqa: F401
    except ImportError:
        print("  pyyaml missing: skipping end-to-end check")
    else:
        proc = subprocess.run(
            [sys.executable, str(MODULE_PATH)], capture_output=True, text=True
        )
        assert proc.returncode == 0, proc.stderr
        child = yaml.safe_load(proc.stdout)
        assert child["stages"] == ["pre-commit"]
        assert child["workflow"]["rules"][0]["if"] == (
            '$CI_PIPELINE_SOURCE == "parent_pipeline"'
        )
        jobs = {k: v for k, v in child.items() if k not in ("stages", "workflow")}
        # one job per repo from the real config, named by repo slug
        assert set(jobs) == {
            "pre-commit-hooks",
            "gitleaks",
            "mirrors-prettier",
            "yamllint",
            "kube-linter",
            "shellcheck-py",
            "ruff-pre-commit",
            "local",
        }, set(jobs)
        for name, job in jobs.items():
            assert job["stage"] == "pre-commit", name
            run_lines = [l for l in job["script"] if l.startswith("pre-commit run ")]
            assert run_lines, name
            for line in run_lines:
                assert line.endswith(" --all-files --show-diff-on-failure"), name
        # pre-push-only hooks stay out
        assert all(
            "no-force-push" not in l for j in jobs.values() for l in j["script"]
        )
        # the local repo's only pre-commit-stage hook is context-links
        assert jobs["local"]["script"][-1] == (
            "pre-commit run context-links --all-files --show-diff-on-failure"
        )
        # pin copied from the CI template, not hardcoded in the generator
        gen_pin = yaml.safe_load(
            (MODULE_PATH.parents[1] / "pre-commit.gitlab-ci.yml").read_text()
        )["generate"]["variables"]["PRE_COMMIT_VERSION"]
        for name, job in jobs.items():
            assert job["variables"]["PRE_COMMIT_VERSION"] == gen_pin, name

    print("pre_commit_jobs_test: all assertions passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
