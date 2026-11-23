#!/usr/bin/env python3
"""Hourly self-improve iteration (the self-improvement agent itself, v2).

Pipeline: find-or-create the work-log issue -> collect board facts (GitLab
REST) -> A2A iteration turns (homelab-agent runs the ported self-improve
loop: find work, pick ONE AFK-safe item, implement, ship an MR) -> validate
the iteration JSON -> verify the claimed MR exists and is in the agent/*
lane -> rewrite the work-log issue body in place. The agent authors MRs; it
never merges, approves, or mutates the cluster.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import sys
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

import httpx
from a2a.client import ClientConfig, ClientFactory
from a2a.client.card_resolver import A2ACardResolver
from a2a.helpers.proto_helpers import get_artifact_text, get_message_text
from a2a.types import Message, Part, Role, SendMessageRequest, TaskState

LOG = logging.getLogger("self-improvement")

LOG_LABEL = "self-improvement"
LOG_TITLE = "Agent work log"
# Body marker for adoption checks; the checked-at line is the state store.
LOG_MARKER = "<!-- self-improvement:log -->"
_CHECKED_AT_RE = re.compile(r"^checked-at: (\S+)", re.MULTILINE)
# claim: agent/branch | !iid | taken-at (or "claim: none")
_CLAIM_RE = re.compile(r"^claim: (agent/\S+) \| !(\d+) \| (\S+)$", re.MULTILINE)
# - [at] outcome | item | mr branch | note
_LOG_ROW_RE = re.compile(r"^- \[([^\]]+)\] (\S+) \| (.*?) \| ([^|]*) \| (.*)$")
MAX_LOG_ROWS = 15
# First run (or a failed prior tick) has no usable checked-at: show the
# last day of merges instead of nothing.
FIRST_RUN_WINDOW = timedelta(hours=24)
# Cap on how much of the prior log body rides along in the fact sheet.
PRIOR_LOG_CHARS = 4000
OUTCOMES = ("opened", "advanced", "empty-pass", "blocked")
# A claim older than this with no MR movement is stale (agent-side rule,
# surfaced in the log body's coordination section).
CLAIM_STALE_AFTER = timedelta(hours=24)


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

    async def get_mr(self, iid: int) -> dict | None:
        r = await self.http.get(f"/projects/{self.project}/merge_requests/{iid}")
        if r.status_code >= 300:
            return None
        return r.json()

    async def unresolved_threads(self, iid: int) -> int | None:
        """Count unresolved resolvable notes on an MR (one page, 100 max)."""
        r = await self.http.get(
            f"/projects/{self.project}/merge_requests/{iid}/discussions",
            params={"per_page": 100},
        )
        if r.status_code >= 300:
            return None  # unknown, not zero
        count = 0
        for discussion in r.json():
            for note in discussion.get("notes") or []:
                if note.get("resolvable") and not note.get("resolved"):
                    count += 1
        return count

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

    async def find_log_issue(self) -> dict | None:
        r = await self.http.get(
            f"/projects/{self.project}/issues",
            params={"labels": LOG_LABEL, "state": "opened", "per_page": 20},
        )
        if r.status_code >= 300:
            return None
        issues = r.json()
        return issues[0] if issues else None

    async def create_log_issue(self, body: str) -> dict:
        r = await self.http.post(
            f"/projects/{self.project}/issues",
            json={"title": LOG_TITLE, "labels": LOG_LABEL, "description": body},
        )
        r.raise_for_status()
        return r.json()

    async def update_issue_body(self, iid: int, body: str) -> bool:
        r = await self.http.put(f"/projects/{self.project}/issues/{iid}", json={"description": body})
        if r.status_code >= 300:
            LOG.warning("work-log issue update failed: %s %s", r.status_code, r.text[:120])
            return False
        return True

    async def close(self) -> None:
        await self.http.aclose()


# --- Log state and rendering -------------------------------------------------


def parse_checked_at(body: str) -> datetime | None:
    """Last successful tick timestamp from the log body, or None."""
    m = _CHECKED_AT_RE.search(body or "")
    if not m or m.group(1) == "pending":
        return None
    try:
        return _dt(m.group(1))
    except ValueError:
        return None


def parse_claim(body: str) -> dict | None:
    """The current claim line: {branch, mr, taken_at} or None."""
    m = _CLAIM_RE.search(body or "")
    if not m:
        return None
    try:
        taken_at = _dt(m.group(3))
    except ValueError:
        return None
    return {"branch": m.group(1), "mr": int(m.group(2)), "taken_at": taken_at}


def parse_log_rows(body: str) -> list[dict]:
    """Prior iteration rows from the body (newest first, as rendered)."""
    rows: list[dict] = []
    for line in (body or "").splitlines():
        m = _LOG_ROW_RE.match(line.strip())
        if m:
            rows.append(
                {"at": m.group(1), "outcome": m.group(2), "item": m.group(3), "mr": m.group(4), "note": m.group(5)}
            )
    return rows[:MAX_LOG_ROWS]


def pending_body(reason: str) -> str:
    """Body for a work-log issue that has no successful tick yet."""
    return "\n".join(
        [
            LOG_MARKER,
            "checked-at: pending",
            "claim: none",
            "",
            f"# {LOG_TITLE}",
            "",
            reason,
            "",
            "_Generated by the self-improvement CronJob; the first successful tick rewrites this body._",
        ]
    )


def _clamp_list(obj: dict, key: str, required: tuple[str, ...], limit: int) -> list[dict]:
    out: list[dict] = []
    for item in obj.get(key) or []:
        if not isinstance(item, dict):
            continue
        if all(isinstance(item.get(f), str) and item.get(f, "").strip() for f in required):
            out.append({f: item[f].strip()[:400].replace("|", "/") for f in required})
        if len(out) >= limit:
            break
    return out


def _clean(value: object, limit: int) -> str:
    return (value if isinstance(value, str) else "").strip()[:limit].replace("|", "/")


def validate_iteration(obj: object) -> dict:
    """Shape-check the agent's iteration block; raise ValueError on garbage."""
    if not isinstance(obj, dict):
        msg = "iteration block is not a json object"
        raise ValueError(msg)
    summary = obj.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        msg = "iteration block missing string summary"
        raise ValueError(msg)
    raw_it = obj.get("iteration")
    if not isinstance(raw_it, dict):
        msg = "iteration block missing iteration object"
        raise ValueError(msg)
    outcome = _clean(raw_it.get("outcome"), 40)
    if outcome not in OUTCOMES:
        msg = f"iteration outcome must be one of {OUTCOMES}, got {outcome!r}"
        raise ValueError(msg)
    mr = raw_it.get("mr")
    if mr is not None:
        try:
            mr = int(mr)
        except (TypeError, ValueError):
            mr = None
    iteration = {
        "outcome": outcome,
        "item": _clean(raw_it.get("item"), 200) or "unnamed",
        "source": _clean(raw_it.get("source"), 200),
        "branch": _clean(raw_it.get("branch"), 120),
        "mr": mr,
        "note": _clean(raw_it.get("note"), 600),
    }
    escalations = []
    for item in _clamp_list(obj, "escalations", ("item", "why", "action", "evidence"), 20):
        if item["action"] not in ("operator", "prime-session"):
            item["action"] = "operator"  # unknown routing defaults to the operator
        escalations.append(item)
    next_actions = [a.strip()[:400] for a in (obj.get("next_actions") or []) if isinstance(a, str) and a.strip()][:10]
    return {
        "summary": summary.strip()[:500],
        "iteration": iteration,
        "escalations": escalations,
        "next_actions": next_actions,
    }


def render_log_row(it: dict, at: datetime) -> str:
    """One machine-parseable iteration row (pipes are stripped at validate)."""
    mr_part = f"!{it['mr']} {it['branch']}".strip() if it["mr"] else (it["branch"] or "-")
    stamp = at.isoformat(timespec="seconds")
    return f"- [{stamp}] {it['outcome']} | {it['item']} | {mr_part} | {it['note']}"


def render_log_body(iteration: dict, prior_rows: list[dict], checked_at: datetime) -> str:
    """The machine-owned work-log body. Rewrite-in-place, not append."""
    it = iteration["iteration"]
    claimable = it["outcome"] in ("opened", "advanced", "blocked")
    claimed = claimable and it["mr"] is not None and it["branch"].startswith("agent/")
    taken_at = checked_at.isoformat(timespec="seconds")
    claim_line = f"claim: {it['branch']} | !{it['mr']} | {taken_at}" if claimed else "claim: none"

    lines = [
        LOG_MARKER,
        f"checked-at: {checked_at.isoformat(timespec='seconds')}",
        claim_line,
        "",
        f"# {LOG_TITLE}",
        "",
        iteration["summary"],
        "",
        "## Coordination",
        "",
        "This issue is the claim surface for the hourly `self-improvement` CronJob.",
        "",
        "- The agent works only from `agent/*` branches and takes one item per tick.",
        f"- A claim with no MR movement for {int(CLAIM_STALE_AFTER.total_seconds() // 3600)} hours is stale; "
        "the next tick may retake or drop it.",
        "- Prime-agent sessions: check this log and open `agent/*` MRs before picking the same slice.",
        "- The agent never merges, approves, or mutates the cluster; the operator merges.",
        "",
        "## Current claim",
        "",
    ]
    if claimed:
        lines.append(f"- **{it['item']}** ({it['source']}) — branch `{it['branch']}`, MR !{it['mr']} — {it['note']}")
    else:
        reason = f"{it['item']}: {it['note']}" if it["outcome"] == "empty-pass" else it["note"]
        lines.append(f"- none — {reason}")
    lines += ["", "## Iterations (newest first; prior rows in the issue edit history)", ""]
    carried = [
        f"- [{r['at']}] {r['outcome']} | {r['item']} | {r['mr']} | {r['note']}" for r in prior_rows[: MAX_LOG_ROWS - 1]
    ]
    rows = [render_log_row(it, checked_at)] + carried
    lines += rows
    lines += ["", "## Escalations"]
    if iteration["escalations"]:
        for e in iteration["escalations"]:
            lines.append(f"- **{e['item']}** — {e['why']} (action: {e['action']}; evidence: {e['evidence']})")
    else:
        lines.append("- none")
    lines += ["", "## Next actions (operator-owned)"]
    if iteration["next_actions"]:
        lines += [f"{i}. {a}" for i, a in enumerate(iteration["next_actions"], 1)]
    else:
        lines.append("1. none")
    lines += [
        "",
        "---",
        "_Machine-owned by the `self-improvement` CronJob (hourly). Every tick "
        "rewrites this body; prior snapshots live in the issue edit history. The "
        "agent ships MRs but never merges, approves, or mutates the cluster._",
    ]
    return "\n".join(lines)


# --- A2A iteration turns -----------------------------------------------------


def looks_like_tool_stub_text(text: str) -> bool:
    t = text.strip()
    return bool(t) and t.startswith("{") and '"name"' in t and '"arguments"' in t


# kagent answers a send to a busy session with code -32004 ("input was not
# accepted; retry after the session becomes available", ErrorInfo reason
# KAGENT_SEND_NOT_ACCEPTED). Nothing was dispatched, so the same input may be
# re-sent; kagent's own client retry contract keys on that reason. A
# deadline-killed job leaves the session busy ~34 min while the orphaned
# server-side task drains (2026-11-23 16:11Z tick: both pod attempts rejected,
# job dead at 3m16s), so each turn send waits that drain out in-runner instead
# of burning the pod backoffLimit on it.
SESSION_WAIT_INTERVAL_S = 60.0  # re-attempt acceptance this often while busy
SESSION_WAIT_BUDGET_S = 40 * 60.0  # observed drain ~34 min; the job deadline bounds the rest
_BUSY_REASON = "KAGENT_SEND_NOT_ACCEPTED"
_BUSY_MESSAGE = "input was not accepted"


def is_busy_rejection(exc: BaseException) -> bool:
    """True for kagent's busy-session send rejection: safe to re-send.

    Primary signal is the ErrorInfo reason the a2a-sdk surfaces as
    ``exc.data``; the message fallback covers servers that omit the metadata.
    A turn-active conflict (reason KAGENT_TURN_ACTIVE, "resource conflict") is
    a different refusal and stays fail-fast.
    """
    data = getattr(exc, "data", None)
    if isinstance(data, dict) and data.get("reason") == _BUSY_REASON:
        return True
    return _BUSY_MESSAGE in str(exc)


class SessionBusyTimeout(Exception):
    """The agent session stayed busy for the whole wait budget."""

    def __init__(self, waited_s: float, budget_s: float) -> None:
        super().__init__(f"agent session busy for the full {budget_s:.0f}s wait budget")
        self.waited_s = waited_s
        self.budget_s = budget_s


async def send_with_busy_retry(
    make_stream: Callable[[], AsyncIterator[object]],
    interval_s: float = SESSION_WAIT_INTERVAL_S,
    budget_s: float = SESSION_WAIT_BUDGET_S,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> AsyncIterator[object]:
    """Yield events from make_stream(), waiting out a busy agent session.

    A busy rejection before any event retries after interval_s, re-calling
    make_stream() with the same request identity, until budget_s of waiting is
    spent (then SessionBusyTimeout). Any other error, or a rejection after
    events already arrived, propagates immediately.
    """
    waited = 0.0
    while True:
        saw_event = False
        try:
            async for event in make_stream():
                saw_event = True
                yield event
            return
        except Exception as e:  # noqa: BLE001
            if saw_event or not is_busy_rejection(e):
                raise
            if waited >= budget_s:
                raise SessionBusyTimeout(waited, budget_s) from e
            pause = min(interval_s, budget_s - waited)
            LOG.warning(
                "agent session busy (%s); %.0fs of the %.0fs budget spent, retrying in %.0fs",
                e,
                waited,
                budget_s,
                pause,
            )
            await sleep(pause)
            waited += pause


async def agent_iteration(
    a2a_url: str,
    prompt: str,
    continuation: str,
    max_turns: int,
    timeout_s: float,
    session_wait_budget_s: float = SESSION_WAIT_BUDGET_S,
) -> str:
    """Send the task prompt to the agent, return its final text (may be empty).

    A busy agent session (kagent KAGENT_SEND_NOT_ACCEPTED rejection) is waited
    out per send for up to session_wait_budget_s before giving up.
    """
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
            request = SendMessageRequest(message=msg)
            last_state, saw_text, next_context = None, False, None
            try:
                async for event in send_with_busy_retry(
                    lambda req=request: client.send_message(req),
                    budget_s=session_wait_budget_s,
                ):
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
            except SessionBusyTimeout as e:
                LOG.error("A2A turn %s: %s", turn + 1, e)
                return ""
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


# A fence opener: 3+ backticks, an optional info tag (``json``, ``JSON``,
# ``jsonc``, ...), whitespace, then the object's opening brace. The object
# extent never comes from a closing fence, so fences inside json string
# values cannot truncate a block.
_FENCE_OBJ_RE = re.compile(r"`{3,}[ \t]*(?P<tag>[\w.+-]+)?\s*\{")
# Chronic near-miss shape; the lenient retry only runs after a strict parse failed.
_TRAILING_COMMA_RE = re.compile(r",(\s*[}\]])")


def _decode_object_at(text: str, pos: int) -> dict | None:
    """The json object starting at text[pos], or None if it does not parse.

    Strict first, then a trailing-comma-stripped retry (the strip can touch
    `,}`/`,]` inside string values, but that input already failed the
    strict parse, so nothing valid is lost).
    """
    try:
        obj, _ = json.JSONDecoder().raw_decode(text, pos)
        return obj if isinstance(obj, dict) else None
    except ValueError:
        pass
    try:
        obj, _ = json.JSONDecoder().raw_decode(_TRAILING_COMMA_RE.sub(r"\1", text[pos:]), 0)
        return obj if isinstance(obj, dict) else None
    except ValueError:
        return None


def parse_iteration_block(text: str) -> dict | None:
    """The iteration json object from the agent reply, or None.

    The parsed text is every turn's reply joined together, so the block to
    take is the LAST fenced object, not the first: an earlier turn's draft
    block must not shadow the final one (2026-11-23 19:11Z fire: both pod
    attempts exited "no iteration json block" on replies that ended in a
    valid-looking block). Fence info tags are tolerated in any case or
    spelling, and candidates are tried json-tagged fences first, then other
    tags, then bare fences (a bare fence is usually a closer).
    """
    if not text:
        return None

    def tier(m: re.Match[str]) -> tuple[int, int]:
        tag = (m.group("tag") or "").lower()
        return (0 if tag.startswith("json") else 1 if tag else 2, -m.start())

    for m in sorted(_FENCE_OBJ_RE.finditer(text), key=tier):
        obj = _decode_object_at(text, m.end() - 1)
        if obj is not None:
            return obj
    return None


def log_unparsed_reply(text: str) -> None:
    """Full reply at ERROR before the parse-failure exit.

    The old 300-char window hid the actual breakage twice (2026-11-23
    19:11Z fire, both pod attempts): the tails looked like valid json
    endings while the real defect sat earlier in the joined reply.
    """
    LOG.error("no iteration json block in agent reply (full reply, %d chars):\n%s", len(text), text)


# --- Fact collection ------------------------------------------------------------


async def collect_board(gl: GitLab, since: datetime) -> dict:
    """Deterministic MR-board facts for the iteration turn."""
    branch = await gl.default_branch()
    mrs = await gl.open_mrs()
    sem = asyncio.Semaphore(4)

    async def row(m: dict) -> dict:
        async with sem:
            sha = m.get("sha") or ""
            pipeline = await gl.head_pipeline_status(sha) if sha else None
            threads = await gl.unresolved_threads(m["iid"])
        return {
            "iid": m["iid"],
            "title": m["title"][:120],
            "branch": m.get("source_branch", ""),
            "author": (m.get("author") or {}).get("username", ""),
            "labels": m.get("labels") or [],
            "draft": bool(m.get("draft") or m.get("work_in_progress")),
            "updated_at": m.get("updated_at", ""),
            "merge_status": m.get("detailed_merge_status") or m.get("merge_status") or "",
            "pipeline": pipeline,
            "unresolved_threads": threads,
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


# --- Claim verification --------------------------------------------------------


async def verify_claim(gl: GitLab, iteration: dict) -> bool:
    """The claimed MR must exist and live in the agent/* lane.

    Guards the log against hallucinated or out-of-lane MR ids: the board
    next tick would expose them anyway, but the operator reads this issue
    now.
    """
    it = iteration["iteration"]
    if it["mr"] is None:
        return True
    mr = await gl.get_mr(it["mr"])
    if mr is None:
        LOG.warning("claimed MR !%s not found; marking iteration unverified", it["mr"])
        return False
    if mr.get("state") not in ("opened", "merged") or not str(mr.get("source_branch", "")).startswith("agent/"):
        LOG.warning(
            "claimed MR !%s state=%s branch=%s outside the agent/* lane",
            it["mr"],
            mr.get("state"),
            mr.get("source_branch"),
        )
        return False
    return True


# --- Main ------------------------------------------------------------------------


async def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s", stream=sys.stdout)
    dry_run = _env_bool("DRY_RUN", False)
    gl = GitLab(
        os.environ.get("GITLAB_API", "https://gitlab.com/api/v4"),
        os.environ["GITLAB_TOKEN"],
        os.environ.get("GITLAB_PROJECT", "Apocrathia/homelab"),
    )

    # 1. Work-log issue home (find-or-create). The body is machine-owned state.
    issue = await gl.find_log_issue()
    prior_body = (issue or {}).get("description") or ""
    if issue and LOG_MARKER not in prior_body and prior_body.strip():
        # labeled but not ours: do not adopt foreign content, start fresh
        LOG.warning("labeled issue #%s lacks the log marker; rewriting as machine-owned", issue["iid"])
    if issue is None:
        issue = await gl.create_log_issue(pending_body("Work log created; first self-improve iteration pending."))
        LOG.info("work-log issue #%s created", issue["iid"])
        prior_body = ""

    checked_at = parse_checked_at(prior_body)
    window_start = checked_at or (datetime.now(UTC) - FIRST_RUN_WINDOW)
    prior_rows = parse_log_rows(prior_body)
    prior_claim = parse_claim(prior_body)
    LOG.info(
        "window: since %s%s, %d prior iterations, claim: %s",
        window_start,
        "" if checked_at else " (first run)",
        len(prior_rows),
        prior_claim or "none",
    )

    # 2. Deterministic facts.
    sheet = await collect_board(gl, window_start)
    sheet["prior_log"] = prior_body.strip()[:PRIOR_LOG_CHARS]
    LOG.info(
        "board: %s open, %s merged since last, %s failed default-branch pipelines",
        len(sheet["open_mrs"]),
        len(sheet["merged_since_last"]),
        len(sheet["failed_pipelines"]),
    )

    # 3. Iteration turns. A2A unavailable -> prior log stands, job fails loudly.
    a2a_url = os.environ.get("A2A_URL", "").strip()
    if not a2a_url:
        LOG.error("A2A_URL empty: no iteration possible, log left untouched")
        return 1
    prompt_tmpl = Path(os.environ.get("PROMPT_PATH", "/scripts/task.md")).read_text(encoding="utf-8")
    continuation = Path(os.environ.get("CONTINUATION_PATH", "/scripts/continuation.md")).read_text(encoding="utf-8")
    prompt = prompt_tmpl + "\n\n## Fact sheet\n\n```json\n" + json.dumps(sheet, indent=1) + "\n```\n"
    text = await agent_iteration(
        a2a_url,
        prompt,
        continuation,
        int(os.environ.get("MAX_TURNS", "8")),
        float(os.environ.get("HTTP_TIMEOUT_S", "600")),
        float(os.environ.get("SESSION_WAIT_BUDGET_S", str(SESSION_WAIT_BUDGET_S))),
    )
    obj = parse_iteration_block(text)
    if obj is None:
        log_unparsed_reply(text)
        return 1
    try:
        iteration = validate_iteration(obj)
    except ValueError as e:
        LOG.error("agent iteration block invalid: %s (parsed block: %s)", e, json.dumps(obj)[:2000])
        return 1

    # 4. Verify the claimed MR before it enters the operator-readable log.
    verified = await verify_claim(gl, iteration)
    if not verified:
        unverified_note = iteration["iteration"]["note"] + " (unverified: MR missing or outside agent/* lane)"
        iteration["iteration"]["note"] = unverified_note[:700]
        iteration["iteration"]["mr"] = None

    # 5. Rewrite the log body in place (the idempotency, like the review note).
    now = datetime.now(UTC)
    body = render_log_body(iteration, prior_rows, now)
    if dry_run:
        LOG.info("DRY RUN log update for issue #%s:\n%s", issue["iid"], body)
    elif await gl.update_issue_body(issue["iid"], body):
        LOG.info("work-log issue #%s updated", issue["iid"])
    else:
        return 1

    await gl.close()
    it = iteration["iteration"]
    LOG.info(
        "done: outcome %s, item %r, mr %s, %s escalations",
        it["outcome"],
        it["item"],
        it["mr"],
        len(iteration["escalations"]),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
