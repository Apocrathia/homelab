#!/usr/bin/env python3
"""Sync the tenzir platform config to the platform, one branch per
deployment. Stdlib only: the runner's job pods run as a nonroot UID
(pod_security_context in the runner config.toml), so the job image
installs nothing and this script replaces the old curl+jq+apk shell."""

import json
import os
import pathlib
import sys
import urllib.error
import urllib.request

API = "https://platform.tenzir.com/api"
KEY = os.environ["TENZIR_PLATFORM_API_KEY"]
SHA = os.environ["CI_COMMIT_SHORT_SHA"]
CONFIG_DIR = pathlib.Path("flux/manifests/04-apps/security/tenzir/config")
DEPLOYMENTS = ("core", "tetragon", "netflow", "investigations")


def call(method: str, path: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(
        API + path,
        data=json.dumps(body).encode() if body else None,
        headers={
            "x-tenzir-api-key": KEY,
            "Content-Type": "application/json",
        },
        method=method,
    )
    # nosemgrep: python-lang-security-audit-dynamic-urllib-use-detected
    # Audited: the URL is the API constant plus platform-returned IDs and
    # the fixed deployment names; no user input controls scheme or path.
    with urllib.request.urlopen(req) as resp:
        return json.load(resp)


def changes_for(deployment: str) -> list[dict]:
    root = CONFIG_DIR
    files: list[tuple[str, pathlib.Path]] = [
        (rel, root / rel) for rel in ("package.yaml", "package.lock")
    ]
    files += [
        (str(p.relative_to(root)), p)
        for p in sorted((root / "packages").rglob("*"))
        if p.is_file()
    ]
    files += [
        (str(p.relative_to(root / "deployments" / deployment)), p)
        for p in sorted((root / "deployments" / deployment).rglob("*"))
        if p.is_file()
    ]
    return [{"type": "put", "path": rel, "text": p.read_text()} for rel, p in files]


def main() -> int:
    account = call("GET", "/account")
    org = account["policy"][0][0]["orgId"]
    user = account["user"]["id"]
    workspaces = call("GET", f"/organizations/{org}/workspaces")
    ws = next(w["id"] for w in workspaces if w["slug"] == "homelab")

    failed = 0
    for deployment in DEPLOYMENTS:
        try:
            changes = changes_for(deployment)
            head = call(
                "GET",
                f"/organizations/{org}/workspaces/homelab/file-tree?branch={deployment}",
            )["commit"]
            save = call(
                "POST",
                f"/organizations/{org}/workspaces/{ws}/users/{user}/drafts/{deployment}/save",
                {
                    "headSha": head,
                    "message": f"sync {deployment} config from homelab repo @ {SHA}",
                    "changes": changes,
                },
            )
            revision = save.get("revision")
            if revision is None:
                raise RuntimeError("save returned no revision")
            call(
                "POST",
                f"/organizations/{org}/workspaces/{ws}/users/{user}/drafts/{deployment}/commit",
                {"revision": revision},
            )
            print(f"synced {len(changes)} files to the {deployment} branch")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                print(
                    f"{deployment}: branch does not exist yet — bootstrap it "
                    "empty on the platform first (deployments/README.md)",
                    file=sys.stderr,
                )
            else:
                print(f"{deployment}: HTTP {e.code}: {e.reason}", file=sys.stderr)
            failed += 1
        except RuntimeError as e:
            print(f"{deployment}: {e}", file=sys.stderr)
            failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
