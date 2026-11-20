"""Sync the tenzir platform config mirror to the platform's config repo.

Reads flux/manifests/04-apps/security/tenzir/config/ and pushes every file
to the homelab workspace's configuration repository via the platform REST
API. The platform auto-deploys to the deployment from there.

Flow: create-or-get the branch draft, save the file changes against it,
commit the draft. Requires TENZIR_PLATFORM_API_KEY.
"""

import json
import os
import pathlib
import sys
import urllib.error
import urllib.request

API = "https://platform.tenzir.com/api"
CONFIG_DIR = pathlib.Path("flux/manifests/04-apps/security/tenzir/config")
BRANCH = "main"


def request(method, path, body=None):
    req = urllib.request.Request(
        API + path,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "x-tenzir-api-key": os.environ["TENZIR_PLATFORM_API_KEY"],
            "Content-Type": "application/json",
        },
        method=method,
    )
    try:
        # nosemgrep: python.lang.security.audit.dynamic-urllib-use-detected
        # Audited: the URL is the API constant plus platform-returned IDs;
        # no user input controls the scheme or path.
        with urllib.request.urlopen(req, timeout=60) as resp:
            text = resp.read().decode()
            return json.loads(text) if text else {}
    except urllib.error.HTTPError as e:
        detail = e.read().decode()[:500]
        sys.exit(f"platform API {method} {path} failed: {e.code} {detail}")


def main():
    if not os.environ.get("TENZIR_PLATFORM_API_KEY"):
        sys.exit("TENZIR_PLATFORM_API_KEY is not set")

    account = request("GET", "/account")
    user = account["user"]["id"]
    orgs = {
        target["orgId"]
        for block, _ in account["policy"]
        for target in [block.get("target", block)]
        if "orgId" in target
    }
    org, ws = next(
        (org, w["id"])
        for org in orgs
        for w in request("GET", f"/organizations/{org}/workspaces")
        if w["slug"] == "homelab"
    )
    drafts = f"/organizations/{org}/workspaces/{ws}/users/{user}/drafts"

    changes = [
        {
            "type": "put",
            "path": str(p.relative_to(CONFIG_DIR)),
            "text": p.read_text(),
        }
        for p in sorted(CONFIG_DIR.rglob("*"))
        if p.is_file() and ".git" not in p.parts
    ]
    if not changes:
        sys.exit("no files found in the config mirror")

    # Get-or-create the branch draft at its current head.
    draft = request("POST", drafts, {"branch": BRANCH})
    head = draft["headSha"]

    message = f"sync from homelab repo @ {os.environ.get('CI_COMMIT_SHORT_SHA', 'local')}"
    saved = request(
        "POST",
        f"{drafts}/{BRANCH}/save",
        {"headSha": head, "message": message, "changes": changes},
    )
    revision = saved.get("draft", {}).get("revision")

    request("POST", f"{drafts}/{BRANCH}/commit", {"revision": revision})
    print(f"synced {len(changes)} files to the platform config")


if __name__ == "__main__":
    main()
