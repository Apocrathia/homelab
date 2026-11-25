"""Behavior test for arrsync's Lidarr pass against a fake Lidarr.

Runs the real LidarrClient.sync_all code path against a local fake Lidarr
v1 HTTP API and asserts the queue-handling contracts:

- the pass opens with ONE bulk RefreshArtist (no artistId = every artist,
  one full-root SMB scan) that is polled to completion before any rename
  work starts; no per-artist refresh runs and no per-artist idle wait runs
  (per-artist refresh would starve renames behind Lidarr's full-root SMB
  rescan per artist)
- a bulk refresh stuck past its budget is DELETEd from the queue and the
  pass degrades to rename-only, loudly logged; the renames still run and
  the degradation is not an item failure
- RenameFiles carries exactly the rename preview's trackFileIds (never a
  full trackfile listing, and /trackfile is never read)
- a rename command that outlives the client-side wait is DELETEd from the
  queue (and a rejected DELETE stays best-effort: warning, item still failed)
- a busy command queue at pass start gets one bounded wait and one clear
  log line, then the pass proceeds instead of skipping
- Sonarr/Radarr never bulk refresh; their per-item refresh is unchanged

A fake clock replaces arrsync.time so the 60/120/300/2700 s waits advance
without blocking; every poll is still a real HTTP round-trip against the
fake server. Stdlib only beyond arrsync itself; runs standalone or under
pytest.

    cd src && python3 tests/test_lidarr_rename.py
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
            if self.server.busy:
                self._send_json([{"id": 900, "name": "RssSync", "status": "started"}])
            else:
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
        if self.server.reject_delete:
            # e.g. a command that already started cannot be removed
            self._send_json({"message": "Command is already running"}, status=400)
        else:
            self.send_response(204)
            self.end_headers()

    def log_message(self, *args):
        pass


def _start_server(
    artists, previews, stuck_names=(), busy=False, reject_delete=False, poll_sequence=None, retag_previews=None
):
    server = ThreadingHTTPServer(("127.0.0.1", 0), _LidarrHandler)
    server.requests = []
    server.artists = artists
    server.previews = previews
    server.retag_previews = retag_previews or {}  # rename-file tests: retag phase stays empty
    server.commands = {}
    server.stuck_names = set(stuck_names)
    server.busy = busy
    server.reject_delete = reject_delete
    server.poll_sequence = poll_sequence or {}
    server.poll_counts = {}
    server.next_command_id = 101
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def _run_sync(server):
    """sync_all() against the fake server on a fake clock; returns (result, logs)."""
    original_time = arrsync.time
    arrsync.time = _FakeClock()
    try:
        with _capture_logs() as capture:
            client = arrsync.LidarrClient(f"http://127.0.0.1:{server.server_address[1]}", "test-key")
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
GOJIRA_PREVIEWS = [
    {"trackFileId": 11, "existingPath": "/media/Gojira/01-old.flac", "newPath": "/media/Gojira/01-new.flac"},
    {"trackFileId": 12, "existingPath": "/media/Gojira/02-old.flac", "newPath": "/media/Gojira/02-new.flac"},
]


def test_rename_submits_preview_track_file_ids():
    """RenameFiles carries the preview's trackFileIds only; one bulk refresh, never per-artist."""
    server = _start_server(artists=[GOJIRA, HAKEN], previews={7: GOJIRA_PREVIEWS, 8: []})
    result, messages = _run_sync(server)

    assert result.success_count == 2, messages
    assert result.failure_count == 0
    assert result.renames_needed == 2
    assert result.renamed_count == 2

    renames = _posted_commands(server, "RenameFiles")
    assert len(renames) == 1  # Haken has no preview entries: no rename command
    assert renames[0]["files"] == [11, 12]
    assert renames[0]["artistId"] == 7
    # ONE bulk RefreshArtist ahead of the pass (no artistId = every artist);
    # never a per-artist refresh
    refreshes = _posted_commands(server, "RefreshArtist")
    assert len(refreshes) == 1
    assert "artistId" not in refreshes[0]
    assert not any(request[1].startswith("/api/v1/trackfile") for request in server.requests)
    assert not any("still busy" in message for message in messages)


def test_bulk_refresh_waits_for_completion_before_renames():
    """The bulk RefreshArtist is polled to completion before any rename work starts."""
    server = _start_server(
        artists=[GOJIRA, HAKEN],
        previews={7: GOJIRA_PREVIEWS, 8: []},
        poll_sequence={"RefreshArtist": ["queued", "started"]},
    )
    result, messages = _run_sync(server)

    assert result.success_count == 2, messages
    assert result.renamed_count == 2

    refresh_id = next(cid for cid, name in server.commands.items() if name == "RefreshArtist")
    refresh_polls = [
        index for index, request in enumerate(server.requests) if request == ("GET", f"/api/v1/command/{refresh_id}")
    ]
    assert len(refresh_polls) == 3  # queued -> started -> completed

    first_rename_work = next(
        index
        for index, request in enumerate(server.requests)
        if (request[0] == "GET" and request[1].startswith("/api/v1/rename"))
        or (request[0] == "POST" and request[2]["name"] == "RenameFiles")
    )
    assert max(refresh_polls) < first_rename_work


def test_bulk_refresh_timeout_cancels_and_falls_back_to_rename_only():
    """A stuck bulk refresh is cancelled; the pass degrades to rename-only, loudly."""
    server = _start_server(artists=[GOJIRA], previews={7: GOJIRA_PREVIEWS}, stuck_names={"RefreshArtist"})
    result, messages = _run_sync(server)

    # Rename-only fallback: the renames still ran; the degradation is not an item failure
    assert result.success_count == 1, messages
    assert result.failure_count == 0
    assert result.renamed_count == 2

    refresh_id = next(cid for cid, name in server.commands.items() if name == "RefreshArtist")
    deletes = [request for request in server.requests if request[0] == "DELETE"]
    assert deletes == [("DELETE", f"/api/v1/command/{refresh_id}")]

    assert any(f"timed out after {arrsync.LidarrClient.BULK_REFRESH_TIMEOUT}s" in message for message in messages)
    assert any("falling back to rename-only" in message for message in messages)

    # the fallback happened before the rename work started
    first_rename_work = next(
        index
        for index, request in enumerate(server.requests)
        if (request[0] == "GET" and request[1].startswith("/api/v1/rename"))
        or (request[0] == "POST" and request[2]["name"] == "RenameFiles")
    )
    delete_index = next(index for index, request in enumerate(server.requests) if request[0] == "DELETE")
    assert delete_index < first_rename_work


def test_sonarr_and_radarr_do_not_bulk_refresh():
    """Sonarr/Radarr keep their per-item refresh: the bulk hook is a no-op there."""
    for client_cls in (arrsync.SonarrClient, arrsync.RadarrClient):
        client = client_cls("http://arr.example", "test-key")
        http_calls = []

        def _record(method, url, **kwargs):
            http_calls.append((method, url))

        client.session.request = _record
        assert client._bulk_refresh_library() is True
        assert http_calls == []


def test_timeout_removes_command_from_queue():
    """A rename command stuck in the queue past the client timeout is DELETEd."""
    server = _start_server(artists=[GOJIRA], previews={7: GOJIRA_PREVIEWS}, stuck_names={"RenameFiles"})
    result, messages = _run_sync(server)

    assert result.failed_rename == ["Gojira"]
    assert result.renamed_count == 0
    assert result.success_count == 0

    rename_ids = [command_id for command_id, name in server.commands.items() if name == "RenameFiles"]
    deletes = [request for request in server.requests if request[0] == "DELETE"]
    assert len(rename_ids) == 1
    assert len(deletes) == 1
    assert deletes[0][1] == f"/api/v1/command/{rename_ids[0]}"

    assert any("timed out after 300s" in message for message in messages)
    assert any("removed from the queue after timeout" in message for message in messages)


def test_busy_queue_start_proceeds_after_bounded_wait():
    """A busy queue at pass start: one bounded wait, one clear log, pass continues."""
    server = _start_server(artists=[GOJIRA], previews={7: GOJIRA_PREVIEWS[:1]}, busy=True)
    result, messages = _run_sync(server)

    assert result.success_count == 1, messages
    assert result.failure_count == 0
    assert result.renamed_count == 1  # the rename still ran despite the busy queue
    assert sum("still busy after 120s" in message for message in messages) == 1
    # Rename-only pass: no per-artist idle wait, so no per-artist warnings.
    assert not any("not idle; proceeding to rename anyway" in message for message in messages)


def test_cancel_rejection_still_fails_item():
    """A DELETE the queue rejects stays best-effort: warning logged, item failed."""
    server = _start_server(
        artists=[GOJIRA], previews={7: GOJIRA_PREVIEWS}, stuck_names={"RenameFiles"}, reject_delete=True
    )
    result, messages = _run_sync(server)

    assert result.failed_rename == ["Gojira"]
    assert [request for request in server.requests if request[0] == "DELETE"]
    assert any("could not be removed" in message for message in messages)


if __name__ == "__main__":
    tests = [
        test_rename_submits_preview_track_file_ids,
        test_bulk_refresh_waits_for_completion_before_renames,
        test_bulk_refresh_timeout_cancels_and_falls_back_to_rename_only,
        test_sonarr_and_radarr_do_not_bulk_refresh,
        test_timeout_removes_command_from_queue,
        test_busy_queue_start_proceeds_after_bounded_wait,
        test_cancel_rejection_still_fails_item,
    ]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"{len(tests)} tests passed")
