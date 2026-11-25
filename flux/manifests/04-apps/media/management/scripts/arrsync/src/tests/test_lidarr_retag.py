"""Behavior test for arrsync's Lidarr metadata-update (retag) pass.

Runs the real LidarrClient.sync_all code path against a local fake Lidarr
v1 HTTP API and asserts the retag contracts:

- after an artist's rename, the pass fetches /api/v1/retag?artistId= and
  submits ONE RetagFiles command carrying exactly the retag preview's
  trackFileIds (the API behind the UI's "Write Metadata Tags")
- an artist with no retag preview entries gets no RetagFiles command, and
  an artist with no rename entries still gets its retag pass
- a RetagFiles command that outlives the client-side wait is DELETEd from
  the queue and the item lands in failed_retag (rename failures skip the
  retag for that item; the next run retries it)
- dry-run logs the would-be tag writes and posts nothing
- Sonarr/Radarr stay no-op for retag: no commands, no HTTP (their APIs
  have no command that writes metadata into media files)

A fake clock replaces arrsync.time so the waits advance without blocking;
every poll is still a real HTTP round-trip against the fake server.
Stdlib only beyond arrsync itself; runs standalone or under pytest.

    cd src && python3 tests/test_lidarr_retag.py
"""

import contextlib
import json
import logging
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import arrsync  # noqa: E402


class _FakeClock:
    """Stands in for arrsync.time: sleep advances fake time, never blocks."""

    def __init__(self):
        self.now = 1_000_000.0

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class _LogCapture(logging.Handler):
    """Collects arrsync log messages for assertions."""

    def __init__(self):
        super().__init__(level=logging.INFO)
        self.messages = []

    def emit(self, record):
        self.messages.append(record.getMessage())


@contextlib.contextmanager
def _capture_logs():
    # Pin the logger's own level: under pytest the root logger sits at
    # WARNING, which would filter the INFO records asserted on below.
    capture = _LogCapture()
    arrsync.logger.addHandler(capture)
    original_level = arrsync.logger.level
    arrsync.logger.setLevel(logging.INFO)
    try:
        yield capture
    finally:
        arrsync.logger.setLevel(original_level)
        arrsync.logger.removeHandler(capture)


class _LidarrHandler(BaseHTTPRequestHandler):
    """Fake Lidarr v1 API; state and scripted behavior live on the server."""

    def _send_json(self, payload, status=200):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.server.requests.append(("GET", self.path))
        path = urllib.parse.urlparse(self.path).path
        query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if path == "/api/v1/artist":
            self._send_json(self.server.artists)
        elif path == "/api/v1/rename":
            artist_id = int(query["artistId"][0])
            self._send_json(self.server.previews.get(artist_id, []))
        elif path == "/api/v1/retag":
            artist_id = int(query["artistId"][0])
            self._send_json(self.server.retag_previews.get(artist_id, []))
        elif path == "/api/v1/command":
            self._send_json([])
        elif path.startswith("/api/v1/command/"):
            command_id = int(path.rsplit("/", 1)[1])
            name = self.server.commands.get(command_id, "Unknown")
            if name in self.server.stuck_names:
                status = "queued"
            else:
                # Scripted commands walk their status sequence, then complete.
                sequence = self.server.poll_sequence.get(name, [])
                polls = self.server.poll_counts.get(command_id, 0) + 1
                self.server.poll_counts[command_id] = polls
                status = sequence[polls - 1] if polls <= len(sequence) else "completed"
            self._send_json({"id": command_id, "name": name, "status": status})
        else:
            self._send_json({}, status=404)

    def do_POST(self):
        length = int(self.headers["Content-Length"])
        command = json.loads(self.rfile.read(length))
        command_id = self.server.next_command_id
        self.server.next_command_id += 1
        self.server.commands[command_id] = command.get("name")
        self.server.requests.append(("POST", "/api/v1/command", command))
        self._send_json({"id": command_id, "name": command.get("name"), "status": "started"})

    def do_DELETE(self):
        self.server.requests.append(("DELETE", self.path))
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        pass


def _start_server(artists, previews, retag_previews, stuck_names=(), poll_sequence=None):
    server = ThreadingHTTPServer(("127.0.0.1", 0), _LidarrHandler)
    server.requests = []
    server.artists = artists
    server.previews = previews
    server.retag_previews = retag_previews
    server.commands = {}
    server.stuck_names = set(stuck_names)
    server.poll_sequence = poll_sequence or {}
    server.poll_counts = {}
    server.next_command_id = 101
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def _run_sync(server, dry_run=False):
    """sync_all() against the fake server on a fake clock; returns (result, logs)."""
    original_time = arrsync.time
    arrsync.time = _FakeClock()
    try:
        with _capture_logs() as capture:
            client = arrsync.LidarrClient(f"http://127.0.0.1:{server.server_address[1]}", "test-key", dry_run)
            result = client.sync_all()
    finally:
        arrsync.time = original_time
        server.shutdown()
        server.server_close()
    return result, capture.messages


def _posted_commands(server, name):
    return [request[2] for request in server.requests if request[0] == "POST" and request[2]["name"] == name]


GOJIRA = {"id": 7, "artistName": "Gojira"}
HAKEN = {"id": 8, "artistName": "Haken"}
GOJIRA_RENAMES = [
    {"trackFileId": 11, "existingPath": "/media/Gojira/01-old.flac", "newPath": "/media/Gojira/01-new.flac"},
]
GOJIRA_RETAGS = [
    {"trackFileId": 21, "path": "/media/Gojira/01-new.flac", "changes": {"album": ["Old", "New"]}},
    {"trackFileId": 22, "path": "/media/Gojira/02.flac", "changes": {"title": ["Old", "New"]}},
]


def test_retag_runs_after_rename_with_preview_ids():
    """One RetagFiles per artist after its rename, carrying the preview's trackFileIds."""
    server = _start_server(
        artists=[GOJIRA, HAKEN],
        previews={7: GOJIRA_RENAMES, 8: []},
        retag_previews={7: GOJIRA_RETAGS, 8: []},
    )
    result, messages = _run_sync(server)

    assert result.success_count == 2, messages
    assert result.failure_count == 0
    assert result.renames_needed == 1
    assert result.renamed_count == 1
    assert result.retags_needed == 2
    assert result.retagged_count == 2

    retags = _posted_commands(server, "RetagFiles")
    assert len(retags) == 1
    assert retags[0]["files"] == [21, 22]
    assert retags[0]["artistId"] == 7

    # The retag preview and command both come after that artist's rename command
    rename_post = next(
        index
        for index, request in enumerate(server.requests)
        if request[0] == "POST" and request[2]["name"] == "RenameFiles"
    )
    retag_work = next(
        index
        for index, request in enumerate(server.requests)
        if (request[0] == "GET" and request[1].startswith("/api/v1/retag"))
        or (request[0] == "POST" and request[2]["name"] == "RetagFiles")
    )
    assert rename_post < retag_work


def test_no_retag_preview_means_no_retag_command():
    """Artists whose tags already match get no RetagFiles; renames still run."""
    server = _start_server(
        artists=[GOJIRA, HAKEN],
        previews={7: GOJIRA_RENAMES, 8: GOJIRA_RENAMES},
        retag_previews={7: [], 8: []},
    )
    result, messages = _run_sync(server)

    assert result.success_count == 2, messages
    assert result.retags_needed == 0
    assert result.retagged_count == 0
    assert len(_posted_commands(server, "RenameFiles")) == 2
    assert _posted_commands(server, "RetagFiles") == []


def test_retag_runs_for_artist_without_renames():
    """An artist with nothing to rename still gets its metadata updated."""
    server = _start_server(
        artists=[GOJIRA],
        previews={7: []},
        retag_previews={7: GOJIRA_RETAGS},
    )
    result, messages = _run_sync(server)

    assert result.success_count == 1, messages
    assert result.renames_needed == 0
    assert result.renamed_count == 0
    assert result.retags_needed == 2
    assert result.retagged_count == 2
    assert _posted_commands(server, "RenameFiles") == []
    retags = _posted_commands(server, "RetagFiles")
    assert retags[0]["files"] == [21, 22]


def test_retag_timeout_cancels_command_and_fails_item():
    """A RetagFiles stuck in the queue past the client timeout is DELETEd; item fails."""
    server = _start_server(
        artists=[GOJIRA],
        previews={7: GOJIRA_RENAMES},
        retag_previews={7: GOJIRA_RETAGS},
        stuck_names={"RetagFiles"},
    )
    result, messages = _run_sync(server)

    assert result.failed_retag == ["Gojira"]
    assert result.failed_rename == []
    assert result.success_count == 0
    assert result.renamed_count == 1  # the rename itself succeeded

    retag_ids = [command_id for command_id, name in server.commands.items() if name == "RetagFiles"]
    deletes = [request for request in server.requests if request[0] == "DELETE"]
    assert len(retag_ids) == 1
    assert deletes == [("DELETE", f"/api/v1/command/{retag_ids[0]}")]

    assert any("timed out after 300s" in message for message in messages)
    assert any("Failed to update metadata: Gojira" in message for message in messages)


def test_rename_failure_skips_retag_for_that_item():
    """A failed rename counts the item once and skips its retag; no half-processed artist."""
    server = _start_server(
        artists=[GOJIRA],
        previews={7: GOJIRA_RENAMES},
        retag_previews={7: GOJIRA_RETAGS},
        stuck_names={"RenameFiles"},
    )
    result, messages = _run_sync(server)

    assert result.failed_rename == ["Gojira"]
    assert result.failed_retag == []
    assert not any(request[0] == "GET" and request[1].startswith("/api/v1/retag") for request in server.requests)
    assert _posted_commands(server, "RetagFiles") == []


def test_dry_run_previews_retag_without_commands():
    """Dry-run counts and logs the would-be tag writes; nothing is posted."""
    server = _start_server(
        artists=[GOJIRA],
        previews={7: GOJIRA_RENAMES},
        retag_previews={7: GOJIRA_RETAGS},
    )
    result, messages = _run_sync(server, dry_run=True)

    assert result.success_count == 1, messages
    assert result.retags_needed == 2
    assert result.retagged_count == 0
    assert result.renamed_count == 0
    assert not any(request[0] == "POST" for request in server.requests)
    assert sum("Would update metadata" in message for message in messages) == 2


def test_sonarr_and_radarr_retag_is_noop():
    """Sonarr/Radarr keep out of the retag phase: no commands, no HTTP."""
    for client_cls in (arrsync.SonarrClient, arrsync.RadarrClient):
        client = client_cls("http://arr.example", "test-key")
        http_calls = []

        def _record(method, url, **kwargs):
            http_calls.append((method, url))

        client.session.request = _record
        assert client.get_retag_previews(1) == []
        assert client.retag_item(1, []) is True
        assert http_calls == []


if __name__ == "__main__":
    tests = [
        test_retag_runs_after_rename_with_preview_ids,
        test_no_retag_preview_means_no_retag_command,
        test_retag_runs_for_artist_without_renames,
        test_retag_timeout_cancels_command_and_fails_item,
        test_rename_failure_skips_retag_for_that_item,
        test_dry_run_previews_retag_without_commands,
        test_sonarr_and_radarr_retag_is_noop,
    ]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"{len(tests)} tests passed")
