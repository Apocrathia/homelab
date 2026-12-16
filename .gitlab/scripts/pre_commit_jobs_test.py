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

    # ci_hooks: stage filter mirrors `pre-commit run --all-files`.
    assert m.ci_hooks(SAMPLE_CONFIG) == [
        "check-yaml",
        "detect-private-key",
        "context-links",
    ]

    # default_stages applies to hooks without explicit stages.
    gated = {
        "default_stages": ["pre-push"],
        "repos": [{"hooks": [{"id": "a"}, {"id": "b", "stages": ["pre-commit"]}]}],
    }
    assert m.ci_hooks(gated) == ["b"]

    # duplicate and job-name-unsafe ids fail loudly.
    try:
        m.ci_hooks({"repos": [{"hooks": [{"id": "x"}, {"id": "x"}]}]})
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate hook id was accepted")
    try:
        m.ci_hooks({"repos": [{"hooks": [{"id": "evil job"}]}]})
    except ValueError:
        pass
    else:
        raise AssertionError("unsafe hook id was accepted")

    # build_pipeline: one job per hook, pin copied, per-hook cache key.
    image = {"name": "python:3.15-bookworm@sha256:deadbeef", "entrypoint": [""]}
    pipeline = m.build_pipeline(["check-yaml"], image, {"PRE_COMMIT_VERSION": "4.7.0"})
    assert pipeline["stages"] == ["pre-commit"]
    # workflow:rules workaround for gitlab-org/gitlab#594093 (see module)
    assert pipeline["workflow"] == {
        "rules": [{"if": '$CI_PIPELINE_SOURCE == "parent_pipeline"'}]
    }
    assert set(pipeline) == {
        "workflow",
        "stages",
        "pre-commit-check-yaml",
    }
    job = pipeline["pre-commit-check-yaml"]
    assert job["stage"] == "pre-commit"
    assert job["image"] == image
    assert job["variables"]["PRE_COMMIT_VERSION"] == "4.7.0"
    assert job["variables"]["PRE_COMMIT_HOME"] == "$CI_PROJECT_DIR/.cache/pre-commit"
    assert job["cache"]["key"]["prefix"] == "pre-commit-bookworm-check-yaml"
    assert job["cache"]["key"]["files"] == [".pre-commit-config.yaml"]
    assert (
        job["script"][-1]
        == "pre-commit run check-yaml --all-files --show-diff-on-failure"
    )
    assert job["script"][0].startswith("pip install --quiet --break-system-packages")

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
        # every emitted job runs one hook and is stage-consistent
        for name, job in child.items():
            if name in ("stages", "workflow"):
                continue
            assert name.startswith("pre-commit-"), name
            assert job["stage"] == "pre-commit", name
            assert job["script"][-1] == (
                f"pre-commit run {name.removeprefix('pre-commit-')}"
                " --all-files --show-diff-on-failure"
            ), name
        # pre-push-only hooks stay out; known pre-commit-stage hooks are in
        assert "pre-commit-no-force-push" not in child
        for expected in (
            "pre-commit-check-yaml",
            "pre-commit-prettier",
            "pre-commit-ruff",
            "pre-commit-context-links",
        ):
            assert expected in child, expected
        # pin copied from the CI template, not hardcoded in the generator
        gen_pin = yaml.safe_load(
            (MODULE_PATH.parents[1] / "pre-commit.gitlab-ci.yml").read_text()
        )["pre-commit-generate"]["variables"]["PRE_COMMIT_VERSION"]
        for name, job in child.items():
            if name not in ("stages", "workflow"):
                assert job["variables"]["PRE_COMMIT_VERSION"] == gen_pin, name

    print("pre_commit_jobs_test: all assertions passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
