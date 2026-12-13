#!/usr/bin/env python3
"""Sync the tenzir platform config to the platform, one branch per
deployment. A branch already holding the repo's content is success: the
sync skips the publish instead of failing on the platform's empty-commit
refusal (the hourly schedule runs this even with nothing to sync).
Stdlib only: the runner's job pods run as a nonroot UID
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
    # Audited: the URL is the API constant plus platform-returned IDs
    # and the fixed deployment names; no user input controls scheme or
    # path.
    # nosemgrep: dynamic-urllib-use-detected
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
        # depth-1 files (e.g. packages/README.md) are repo docs, not package
        # content; the platform rejects them ("not inside a package")
        if p.is_file() and p.parent != root / "packages"
    ]
    dep_dir = root / "deployments" / deployment
    for p in sorted(dep_dir.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(dep_dir)
        # only the shapes the platform builds: pipelines/**/*.tql and
        # contexts/*.yaml; repo docs (README.md) must not ship to the branch
        if (rel.parts[0] == "pipelines" and p.suffix == ".tql") or (
            rel.parts[0] == "contexts" and p.suffix == ".yaml"
        ):
            files.append((str(rel), p))
    return [{"type": "put", "path": rel, "text": p.read_text()} for rel, p in files]


def main() -> int:
    account = call("GET", "/account")
    user = account["user"]["id"]
    # The key reaches every org it was granted (e.g. the Demo organization),
    # and policy entries are [target, grants] pairs, so orgId sits under
    # entry[0]["target"]. Pick the org that actually holds the workspace.
    org = ws = None
    for entry in account["policy"]:
        target = entry[0].get("target", {}) if entry else {}
        if target.get("_tag") != "Organization":
            continue
        for w in call("GET", f"/organizations/{target['orgId']}/workspaces"):
            if w["slug"] == "homelab":
                org, ws = target["orgId"], w["id"]
                break
        if ws:
            break
    if not ws:
        raise RuntimeError("no organization with a 'homelab' workspace")

    failed = 0
    drafts = f"/organizations/{org}/workspaces/{ws}/users/{user}/drafts"
    for deployment in DEPLOYMENTS:
        try:
            changes = changes_for(deployment)
            # Get-or-create the personal draft at the branch's current head;
            # the save carries the draft's headSha, not the branch tip, and
            # the revision rides save["draft"]["revision"].
            draft = call("POST", drafts, {"branch": deployment})
            save = call(
                "POST",
                f"{drafts}/{deployment}/save",
                {
                    "headSha": draft["headSha"],
                    "message": f"sync {deployment} config from homelab repo @ {SHA}",
                    "changes": changes,
                },
            )
            revision = save.get("draft", {}).get("revision")
            if revision is None:
                raise RuntimeError("save returned no revision")
            # The platform refuses to publish a draft whose tree matches the
            # branch tip (400 Validation, "The draft has no changes to
            # commit."), and the hourly schedule runs this job even when the
            # config has not changed. The saved draft's head is a commit on
            # the branch tip, so its changeset is exactly what a commit would
            # publish: empty means the branch already holds this repo's
            # content. In sync is success; never attempt the publish.
            staged = call(
                "GET",
                f"/organizations/{org}/workspaces/{ws}/commits"
                f"/{save['draft']['headSha']}",
            )
            if not staged["files"]:
                print(f"{deployment}: in sync ({len(changes)} files), nothing to publish")
                continue
            call(
                "POST",
                f"{drafts}/{deployment}/commit",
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
