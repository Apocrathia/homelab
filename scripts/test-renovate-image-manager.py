#!/usr/bin/env python3
"""Regression check for the Renovate image-ref custom manager.

Run from anywhere in the repo (worktree or primary checkout):
python3 scripts/test-renovate-image-manager.py

Asserts every image-ref extraction carries a :tag or @sha256 digest. A bare
value means the matchStrings were widened again: a bare version tag
(v4.95.0) then parses as an image repository, and Renovate's
autoReplaceStringTemplate writes <old>:latest@<digest> on the next digest
pin, which Kubernetes rejects as InvalidImageName (fleet helmrelease,
2026-12-03).
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def in_scope(rel_parts):
    return ".git" not in rel_parts and ".worktrees" not in rel_parts


def main():
    cfg = json.loads((ROOT / "renovate.json").read_text())
    mgr = next(m for m in cfg["customManagers"] if m.get("depTypeTemplate") == "image")
    patterns = [re.compile(ms.replace("(?<", "(?P<")) for ms in mgr["matchStrings"]]

    files = [
        f for f in ROOT.rglob("*")
        if f.is_file() and in_scope(f.relative_to(ROOT).parts)
        and any(
            re.search(
                (fp[1:-1] if fp.startswith("/") and fp.endswith("/") else fp).replace(r"\/", "/"),
                f.relative_to(ROOT).as_posix(),
            )
            for fp in mgr["managerFilePatterns"]
        )
    ]

    total = 0
    bare = []
    for f in sorted(files):
        content = f.read_text()
        for pat in patterns:
            for m in pat.finditer(content):
                total += 1
                gd = m.groupdict()
                if not gd.get("currentValue") and not gd.get("currentDigest"):
                    line = content[: m.start()].count("\n") + 2
                    bare.append(f"{f.relative_to(ROOT)}:{line}")
    if bare:
        print("FAIL: image-ref manager extracted bare values (no :tag, no @digest):")
        for b in bare:
            print("  " + b)
        return 1
    print(f"OK: {total} image refs extracted, all carry a tag or digest")
    return 0


if __name__ == "__main__":
    sys.exit(main())
