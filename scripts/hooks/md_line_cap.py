#!/usr/bin/env python3
"""Markdown line-length ratchet: cap new and changed lines at 120 columns.

Policy (operator decision 2026-11-26): 120-column cap on markdown,
`proseWrap: "preserve"` (no hard wraps baked into prose), enforced as a
ratchet — existing long lines on main are grandfathered (a one-time
repo-wide reflow was explicitly rejected) and decay via touch-it-fix-it.
A line is grandfathered when its exact rstripped content exists in the
file at `git merge-base HEAD <base>`, so a line whose only delta from
base is trailing whitespace stays grandfathered. Lines are measured
after rstrip(): width counts content, and trailing whitespace itself is
the trailing-whitespace hook's problem.

Base ref resolution: $MD_LINE_CAP_BASE, then origin/main, then main; if
none resolves the hook fails closed (exit 2) rather than passing
silently. The anchor is a merge-base with origin/main, so a stale
branch can over-flag lines current main already carries — fetch and
rebase if the hits look wrong.

Exempt at any width: fenced code blocks (the ``` / ~~~ fence lines and
their content), YAML frontmatter (the leading --- block), table rows
(first non-space char is `|`), and link-only lines — after an optional
list marker, a single [text](target) token, a bare URL, or an <autolink>.

Stdlib only. --self-test runs the built-in assertions.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

DEFAULT_MAX = 120

FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
LIST_MARKER = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
INLINE_LINK = re.compile(r"^\[[^\]]*\]\([^)]*\)$")
BARE_URL = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*://\S+$")
AUTOLINK = re.compile(r"^<[^>]+>$")


class BaseError(Exception):
    """No usable base ref; the hook must fail closed."""


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], capture_output=True, text=True, errors="replace"
    )


def resolve_base_ref() -> str:
    candidates = []
    if env := os.environ.get("MD_LINE_CAP_BASE"):
        candidates.append(env)
    candidates += ["origin/main", "main"]
    for ref in candidates:
        if _git("rev-parse", "--verify", "--quiet", ref + "^{commit}").returncode == 0:
            return ref
    raise BaseError(
        "no base ref resolves (tried: %s); refusing to pass silently"
        % ", ".join(candidates)
    )


def merge_base(base_ref: str) -> str:
    proc = _git("merge-base", "HEAD", base_ref)
    if proc.returncode != 0 or not proc.stdout.strip():
        raise BaseError(
            "git merge-base HEAD %s failed: %s" % (base_ref, proc.stderr.strip())
        )
    return proc.stdout.strip()


def repo_root() -> str:
    proc = _git("rev-parse", "--show-toplevel")
    if proc.returncode != 0:
        raise BaseError("not a git repository: %s" % proc.stderr.strip())
    return proc.stdout.strip()


def base_content(root: str, sha: str, path: str) -> str | None:
    """File content at the merge-base commit, or None if absent there."""
    rel = os.path.relpath(os.path.abspath(path), root)
    proc = _git("show", "%s:%s" % (sha, rel))
    if proc.returncode != 0:
        return None  # new or renamed file: empty grandfather set
    return proc.stdout


def frontmatter_end(lines: list[str]) -> int | None:
    """Index of the closing --- of a leading YAML frontmatter block."""
    if not lines or lines[0].rstrip() != "---":
        return None
    for i in range(1, len(lines)):
        if lines[i].rstrip() == "---":
            return i
    return None


def is_link_only(stripped: str) -> bool:
    match = LIST_MARKER.match(stripped)
    rest = (stripped[match.end():] if match else stripped).strip()
    return bool(
        INLINE_LINK.fullmatch(rest)
        or BARE_URL.fullmatch(rest)
        or AUTOLINK.fullmatch(rest)
    )


def iter_lines(lines: list[str]):
    """Yield (lineno, rstripped, exempt) for each line, 0-indexed."""
    front_end = frontmatter_end(lines)
    fence: tuple[str, int] | None = None  # (marker char, opening run length)
    for i, raw in enumerate(lines):
        stripped = raw.rstrip()
        if front_end is not None and i <= front_end:
            yield i, stripped, True
            continue
        match = FENCE_RE.match(raw)
        if fence is not None:
            yield i, stripped, True
            if (
                match
                and match.group(1)[0] == fence[0]
                and len(match.group(1)) >= fence[1]
                and not match.group(2).strip()
            ):
                fence = None
            continue
        if match:
            fence = (match.group(1)[0], len(match.group(1)))
            yield i, stripped, True
            continue
        if stripped.lstrip().startswith("|"):
            yield i, stripped, True
            continue
        yield i, stripped, is_link_only(stripped)


def check_lines(
    lines: list[str], grandfather: set[str], max_len: int
) -> list[tuple[int, int]]:
    """Return (lineno, width) for flaggable lines over the cap."""
    hits = []
    for i, stripped, exempt in iter_lines(lines):
        if exempt or len(stripped) <= max_len:
            continue
        if stripped in grandfather:
            continue
        hits.append((i, len(stripped)))
    return hits


def split_content(text: str) -> list[str]:
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()  # drop the phantom line after a trailing newline
    return lines


def check_file(path: str, root: str, sha: str, max_len: int) -> list[str]:
    try:
        text = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []  # deleted between listing and run: nothing to check
    old = base_content(root, sha, path)
    grandfather = (
        {line.rstrip() for line in old.split("\n")} if old is not None else set()
    )
    return [
        "%s:%d: line is %d columns (cap %d)" % (path, i + 1, width, max_len)
        for i, width in check_lines(split_content(text), grandfather, max_len)
    ]


def self_test() -> int:
    long_prose = "prose " * 25  # 150 columns
    base_lines = [
        "---",
        "title: base",
        "---",
        "",
        long_prose + " kept",  # grandfathered verbatim
        long_prose + " ws   ",  # base copy carries trailing whitespace
    ]
    current_lines = [
        "---",
        "title: current, frontmatter value padded to " + "y" * 130,
        "---",
        "",
        long_prose + " kept",  # identical to base: grandfathered
        long_prose + " ws",  # only delta is base's trailing whitespace
        long_prose + " new",  # not in base: must flag
        "```",
        "fenced " + "f" * 130,  # fence content: exempt
        "```",
        "~~~",
        "tilde fenced " + "t" * 130,
        "~~~",
        "| table | " + "c" * 130 + " |",  # table row: exempt
        "- [link text](https://example.com/" + "l" * 130 + ")",  # list link: exempt
        "[bare link](https://example.com/" + "m" * 130 + ")",  # link-only: exempt
        "https://example.com/" + "u" * 130,  # bare URL: exempt
        "<https://example.com/" + "a" * 130 + ">",  # autolink: exempt
        "- list item " + "i" * 130,  # list item, not link-only: must flag
        "plain " + "p" * 130,  # must flag
        "short line with trailing whitespace" + " " * 40,  # rstrip keeps it under
    ]
    grandfather = {line.rstrip() for line in base_lines}
    hits = check_lines(current_lines, grandfather, DEFAULT_MAX)
    assert [i for i, _ in hits] == [6, 18, 19], hits

    assert check_lines(current_lines, grandfather, 200) == []
    assert [i for i, _ in check_lines(base_lines, set(), DEFAULT_MAX)] == [4, 5]
    print("md-line-cap: self-test ok")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Ratchet-check markdown lines against a column cap."
    )
    parser.add_argument("--max", type=int, default=DEFAULT_MAX)
    parser.add_argument(
        "--self-test", action="store_true", help="run built-in assertions and exit"
    )
    parser.add_argument("files", nargs="*", help="markdown files to check")
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()
    if not args.files:
        return 0

    try:
        base_ref = resolve_base_ref()
        sha = merge_base(base_ref)
        root = repo_root()
    except BaseError as exc:
        print("md-line-cap: error: %s" % exc, file=sys.stderr)
        return 2

    violations: list[str] = []
    for path in args.files:
        violations += check_file(path, root, sha, args.max)
    for violation in violations:
        print(violation)
    return 1 if violations else 0


if __name__ == "__main__":
    sys.exit(main())
