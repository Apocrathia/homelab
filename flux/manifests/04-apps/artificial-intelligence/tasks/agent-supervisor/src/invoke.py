#!/usr/bin/env python3
"""Hourly agent-supervisor tick (hybrid self-improve lap, v1).

Pipeline: find-or-create the queue issue -> collect MR-board facts (GitLab
REST) -> A2A judgment turn (homelab-agent) -> validate the queue JSON ->
rewrite the queue issue body in place. The supervisor reports only: it
never merges, approves, or mutates the cluster; implementation stays with
checkout-backed prime-agent sessions.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

import httpx
from a2a.client import ClientConfig, ClientFactory
from a2a.client.card_resolver import A2ACardResolver
from a2a.helpers.proto_helpers import get_artifact_text, get_message_text
from a2a.types import Message, Part, Role, SendMessageRequest, TaskState

LOG = logging.getLogger("agent-supervisor")

QUEUE_LABEL = "agent-supervisor"
QUEUE_TITLE = "Agent work queue"
# Body marker for adoption checks; the checked-at line is the state store.
QUEUE_MARKER = "<!-- agent-supervisor:queue -->"
_CHECKED_AT_RE = re.compile(r"^checked-at: (\S+)", re.MULTILINE)
# First run (or a failed prior tick) has no usable checked-at: show the
# last day of merges instead of nothing.
FIRST_RUN_WINDOW = timedelta(hours=24)
# Cap on how much of the prior queue body rides along in the fact sheet.
PRIOR_QUEUE_CHARS = 4000


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return default
    return raw in ("1", "true", "yes", "on")


def _dt(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


# --- GitLab API --------------------------------------------------------------


class GitLab:
    def __init__(self, base: str, token: str, project: str) -> None:
        self.http = httpx.AsyncClient(
            base_url=base.rstrip("/"),
            headers={"PRIVATE-TOKEN": token},
            timeout=30.0,
        )
        self.project = quote(project, safe="")

    async def default_branch(self) -> str:
        r = await self.http.get(f"/projects/{self.project}")
        r.raise_for_status()
        return r.json().get("default_branch") or "main"

    async def open_mrs(self) -> list[dict]:
        r = await self.http.get(
            f"/projects/{self.project}/merge_requests",
            params={"state": "opened", "per_page": 100, "order_by": "updated_at"},
        )
        r.raise_for_status()
        return r.json()

    async def merged_since(self, since: datetime) -> list[dict]:
        r = await self.http.get(
            f"/projects/{self.project}/merge_requests",
            params={
                "state": "merged",
                "updated_after": since.isoformat(),
                "per_page": 100,
                "order_by": "updated_at",
                "sort": "desc",
            },
        )
        r.raise_for_status()
        return r.json()

    async def failed_pipelines(self, ref: str, since: datetime) -> list[dict]:
        r = await self.http.get(
            f"/projects/{self.project}/pipelines",
            params={"ref": ref, "status": "failed", "updated_after": since.isoformat(), "per_page": 10},
        )
        if r.status_code >= 300:
            return []
        return r.json()

    async def head_pipeline_status(self, sha: str) -> str | None:
        r = await self.http.get(f"/projects/{self.project}/pipelines", params={"sha": sha, "per_page": 3})
        if r.status_code >= 300 or not r.json():
            return None
        return r.json()[0].get("status")

    async def find_queue_issue(self) -> dict | None:
        r = await self.http.get(
            f"/projects/{self.project}/issues",
            params={"labels": QUEUE_LABEL, "state": "opened", "per_page": 20},
        )
        if r.status_code >= 300:
            return None
        issues = r.json()
        return issues[0] if issues else None

    async def create_queue_issue(self, body: str) -> dict:
        r = await self.http.post(
            f"/projects/{self.project}/issues",
            json={"title": QUEUE_TITLE, "labels": QUEUE_LABEL, "description": body},
        )
        r.raise_for_status()
        return r.json()

    async def update_issue_body(self, iid: int, body: str) -> bool:
        r = await self.http.put(f"/projects/{self.project}/issues/{iid}", json={"description": body})
        if r.status_code >= 300:
            LOG.warning("queue issue update failed: %s %s", r.status_code, r.text[:120])
            return False
        return True

    async def close(self) -> None:
        await self.http.aclose()


# --- Queue state and rendering -------------------------------------------------


def parse_checked_at(body: str) -> datetime | None:
    """Last successful tick timestamp from the queue body, or None."""
    m = _CHECKED_AT_RE.search(body or "")
    if not m or m.group(1) == "pending":
        return None
    try:
        return _dt(m.group(1))
    except ValueError:
        return None


def pending_body(reason: str) -> str:
    """Body for a queue issue that has no successful tick yet."""
    return "\n".join(
        [
            QUEUE_MARKER,
            "checked-at: pending",
            "",
            f"# {QUEUE_TITLE}",
            "",
            reason,
            "",
            "_Generated by the agent-supervisor CronJob; the first successful tick rewrites this body._",
        ]
    )


def _clamp_list(obj: dict, key: str, required: tuple[str, ...], limit: int) -> list[dict]:
    out: list[dict] = []
    for item in obj.get(key) or []:
        if not isinstance(item, dict):
            continue
        if all(isinstance(item.get(f), str) and item.get(f, "").strip() for f in required):
            out.append({f: item[f].strip()[:400] for f in required})
        if len(out) >= limit:
            break
    return out


def validate_queue(obj: object) -> dict:
    """Shape-check the agent's queue block; raise ValueError on garbage."""
    if not isinstance(obj, dict):
        msg = "queue block is not a json object"
        raise ValueError(msg)
    summary = obj.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        msg = "queue block missing string summary"
        raise ValueError(msg)
    escalations = []
    for item in _clamp_list(obj, "escalations", ("item", "why", "action", "evidence"), 20):
        if item["action"] not in ("operator", "prime-session"):
            item["action"] = "operator"  # unknown routing defaults to the operator
        escalations.append(item)
    watching = _clamp_list(obj, "watching", ("item", "why"), 30)
    merged_notes = []
    for item in _clamp_list(obj, "merged_notes", ("iid", "title", "note"), 30):
        try:
            item["iid"] = int(item["iid"])
        except ValueError:
            continue
        merged_notes.append(item)
    next_actions = [a.strip()[:400] for a in (obj.get("next_actions") or []) if isinstance(a, str) and a.strip()][:10]
    return {
        "summary": summary.strip()[:500],
        "escalations": escalations,
        "watching": watching,
        "merged_notes": merged_notes,
        "next_actions": next_actions,
    }


def render_queue_body(queue: dict, checked_at: datetime) -> str:
    """The machine-owned queue issue body. Rewrite-in-place, not append."""
    lines = [
        QUEUE_MARKER,
        f"checked-at: {checked_at.isoformat(timespec='seconds')}",
        "",
        f"# {QUEUE_TITLE}",
        "",
        queue["summary"],
        "",
    ]
    lines.append("## Escalations (act now)")
    if queue["escalations"]:
        for e in queue["escalations"]:
            lines.append(f"- **{e['item']}** — {e['why']} (action: {e['action']}; evidence: {e['evidence']})")
    else:
        lines.append("- none")
    lines += ["", "## Watching"]
    if queue["watching"]:
        for w in queue["watching"]:
            lines.append(f"- **{w['item']}** — {w['why']}")
    else:
        lines.append("- none")
    lines += ["", "## Merged since last check"]
    if queue["merged_notes"]:
        for m in queue["merged_notes"]:
            lines.append(f"- !{m['iid']} {m['title']} — {m['note']}")
    else:
        lines.append("- none")
    lines += ["", "## Next actions (operator-owned)"]
    if queue["next_actions"]:
        lines += [f"{i}. {a}" for i, a in enumerate(queue["next_actions"], 1)]
    else:
        lines.append("1. none")
    lines += [
        "",
        "---",
        "_Machine-owned by the `agent-supervisor` CronJob (hourly). Every tick "
        "rewrites this body; prior snapshots live in the issue edit history. "
        "The supervisor never merges, approves, or mutates the cluster._",
    ]
    return "\n".join(lines)


# --- A2A judgment turn --------------------------------------------------------


def looks_like_tool_stub_text(text: str) -> bool:
    t = text.strip()
    return bool(t) and t.startswith("{") and '"name"' in t and '"arguments"' in t


async def agent_judgment(a2a_url: str, prompt: str, continuation: str, max_turns: int, timeout_s: float) -> str:
    """Send the fact sheet to the agent, return its final text (may be empty)."""
    timeout = httpx.Timeout(timeout_s, connect=15.0)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as httpx_client:
        resolver = A2ACardResolver(httpx_client=httpx_client, base_url=a2a_url)
        card = await resolver.get_agent_card()
        client = ClientFactory(config=ClientConfig(httpx_client=httpx_client)).create(card=card)
        context_id = None
        collected: list[str] = []
        for turn in range(max_turns):
            text = prompt if turn == 0 else continuation
            msg = Message(
                message_id=str(uuid4()),
                role=Role.ROLE_USER,
                parts=[Part(text=text)],
                context_id=context_id,
            )
            last_state, saw_text, next_context = None, False, None
            try:
                async for event in client.send_message(SendMessageRequest(message=msg)):
                    if event.HasField("message"):
                        t = (get_message_text(event.message) or "").strip()
                        if t and not looks_like_tool_stub_text(t):
                            collected.append(t)
                            saw_text = True
                    elif event.HasField("artifact_update"):
                        t = (get_artifact_text(event.artifact_update.artifact) or "").strip()
                        if t:
                            collected.append(t)
                            saw_text = True
                    elif event.HasField("task"):
                        c = getattr(event.task, "context_id", None)
                        if c:
                            next_context = c
                    elif event.HasField("status_update"):
                        last_state = TaskState.Name(event.status_update.status.state).removeprefix("TASK_STATE_")
            except Exception as e:  # noqa: BLE001
                LOG.warning("A2A turn %s transport error: %s", turn + 1, e)
                return ""
            if next_context:
                context_id = next_context
            state = (last_state or "").lower()
            if state in ("failed", "canceled", "cancelled"):
                LOG.warning("A2A task state %s", state)
                return ""
            if state == "completed" and saw_text:
                break
        return "\n".join(collected)


_JSON_BLOCK = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)


def parse_queue_block(text: str) -> dict | None:
    """First json object in a fenced block, or None."""
    if not text:
        return None
    m = _JSON_BLOCK.search(text)
    if not m:
        return None
    try:
        obj = json.loads(m.group(1))
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


# --- Fact collection ------------------------------------------------------------


async def collect_board(gl: GitLab, since: datetime) -> dict:
    """Deterministic MR-board facts for the judgment turn."""
    branch = await gl.default_branch()
    mrs = await gl.open_mrs()
    sem = asyncio.Semaphore(4)

    async def row(m: dict) -> dict:
        async with sem:
            sha = m.get("sha") or ""
            pipeline = await gl.head_pipeline_status(sha) if sha else None
        return {
            "iid": m["iid"],
            "title": m["title"][:120],
            "branch": m.get("source_branch", ""),
            "labels": m.get("labels") or [],
            "draft": bool(m.get("draft") or m.get("work_in_progress")),
            "updated_at": m.get("updated_at", ""),
            "merge_status": m.get("detailed_merge_status") or m.get("merge_status") or "",
            "pipeline": pipeline,
        }

    board = await asyncio.gather(*[row(m) for m in mrs])
    merged = [
        {"iid": m["iid"], "title": m["title"][:120], "merged_at": m.get("merged_at") or m.get("updated_at", "")}
        for m in await gl.merged_since(since)
    ]
    failed = [
        {
            "id": p.get("id"),
            "ref": p.get("ref"),
            "sha": (p.get("sha") or "")[:12],
            "created_at": p.get("created_at", ""),
        }
        for p in await gl.failed_pipelines(branch, since)
    ]
    return {"default_branch": branch, "open_mrs": list(board), "merged_since_last": merged, "failed_pipelines": failed}


# --- Main ------------------------------------------------------------------------


async def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s", stream=sys.stdout)
    dry_run = _env_bool("DRY_RUN", False)
    gl = GitLab(
        os.environ.get("GITLAB_API", "https://gitlab.com/api/v4"),
        os.environ["GITLAB_TOKEN"],
        os.environ.get("GITLAB_PROJECT", "Apocrathia/homelab"),
    )

    # 1. Queue issue home (find-or-create). The body is machine-owned state.
    issue = await gl.find_queue_issue()
    prior_body = (issue or {}).get("description") or ""
    if issue and QUEUE_MARKER not in prior_body and prior_body.strip():
        # labeled but not ours: do not adopt foreign content, start fresh
        LOG.warning("labeled issue #%s lacks the queue marker; rewriting as machine-owned", issue["iid"])
    if issue is None:
        issue = await gl.create_queue_issue(pending_body("Queue issue created; first supervisor tick pending."))
        LOG.info("queue issue #%s created", issue["iid"])
        prior_body = ""

    checked_at = parse_checked_at(prior_body)
    window_start = checked_at or (datetime.now(UTC) - FIRST_RUN_WINDOW)
    LOG.info("window: since %s%s", window_start, "" if checked_at else " (first run)")

    # 2. Deterministic facts.
    sheet = await collect_board(gl, window_start)
    sheet["prior_queue"] = prior_body.strip()[:PRIOR_QUEUE_CHARS]
    LOG.info(
        "board: %s open, %s merged since last, %s failed default-branch pipelines",
        len(sheet["open_mrs"]),
        len(sheet["merged_since_last"]),
        len(sheet["failed_pipelines"]),
    )

    # 3. Judgment turn. A2A unavailable -> prior queue stands, job fails loudly.
    a2a_url = os.environ.get("A2A_URL", "").strip()
    if not a2a_url:
        LOG.error("A2A_URL empty: no judgment possible, queue left untouched")
        return 1
    prompt_tmpl = Path(os.environ.get("PROMPT_PATH", "/scripts/task.md")).read_text(encoding="utf-8")
    continuation = Path(os.environ.get("CONTINUATION_PATH", "/scripts/continuation.md")).read_text(encoding="utf-8")
    prompt = prompt_tmpl + "\n\n## Fact sheet\n\n```json\n" + json.dumps(sheet, indent=1) + "\n```\n"
    text = await agent_judgment(
        a2a_url,
        prompt,
        continuation,
        int(os.environ.get("MAX_TURNS", "6")),
        float(os.environ.get("HTTP_TIMEOUT_S", "300")),
    )
    obj = parse_queue_block(text)
    if obj is None:
        LOG.error("no queue json block in agent reply (last 300 chars): %s", text[-300:])
        return 1
    try:
        queue = validate_queue(obj)
    except ValueError as e:
        LOG.error("agent queue block invalid: %s", e)
        return 1

    # 4. Rewrite the queue body in place (the idempotency, like the review note).
    now = datetime.now(UTC)
    body = render_queue_body(queue, now)
    if dry_run:
        LOG.info("DRY RUN queue update for issue #%s:\n%s", issue["iid"], body)
    elif await gl.update_issue_body(issue["iid"], body):
        LOG.info("queue issue #%s updated", issue["iid"])
    else:
        return 1

    await gl.close()
    LOG.info(
        "done: %s escalations, %s watching, %s merged notes",
        len(queue["escalations"]),
        len(queue["watching"]),
        len(queue["merged_notes"]),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
