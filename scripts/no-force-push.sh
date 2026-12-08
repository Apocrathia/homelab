#!/usr/bin/env bash
# pre-push guard: reject pushes that rewrite already-pushed history.
# Wired in .pre-commit-config.yaml (stages: [pre-push]); pre-commit
# exports PRE_COMMIT_FROM_REF (remote's current tip) and
# PRE_COMMIT_TO_REF (tip being pushed).
# Human bypass for one push: HUMAN=1 git push ...
set -euo pipefail

if [[ "${HUMAN:-}" == "1" ]]; then
    exit 0
fi

from="${PRE_COMMIT_FROM_REF:-}"
to="${PRE_COMMIT_TO_REF:-}"
if [[ -z "$from" || -z "$to" ]]; then
    exit 0
fi

# Fast-forward: the remote's current tip is an ancestor of the push.
if git merge-base --is-ancestor "$from" "$to" 2>/dev/null; then
    exit 0
fi

cat >&2 <<'EOF'
push rejected: this push rewrites already-pushed history

Force pushes are forbidden in this repo. Retrying with --force or
--force-with-lease fails the same way.

Correct move: push a NEW branch.
    git switch -c <type>/<slug>
    git push -u origin <type>/<slug>

If this push genuinely must rewrite the remote branch, stop and ask
the operator.
EOF
exit 1
