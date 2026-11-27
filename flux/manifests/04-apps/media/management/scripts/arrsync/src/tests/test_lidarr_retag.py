"""Behavior test for arrsync's Lidarr metadata-update (retag) pass.

Runs the real LidarrClient.sync_all code path against a local fake Lidarr
v1 HTTP API and asserts the bulk-retag contracts:

- after the LAST rename of the loop, the pass submits ONE RetagArtist
  command carrying every artist ID - no per-artist /retag previews (the
  preview re-reads every file's tags over SMB and blew the 30s HTTP
  timeout on the biggest catalogs), no per-artist RetagFiles commands
- a RetagArtist that outlives the client-side budget is DELETEd from the
  queue and the pass degrades loudly via retag_status="incomplete" - it
  is NOT an item failure, so it can no longer trip the failure-threshold
  abort that once left half the library untouched
- an aborted rename loop still fires the bulk retag (artist IDs are
  stable, so the one command covers the skipped tail)
- dry-run posts nothing and reports retag_status="dry-run"
- Sonarr/Radarr stay out of the retag phase entirely (no command, no
  HTTP - their APIs have no command that writes metadata into media
  files)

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
        elif path == "/api/v1/command":
            self._send_json([])
        elif path.startswith("/api/v1/command/"):
            command_id = int(path.rsplit("/", 1)[1])
            name = self.server.commands.get(command_id, "Unknown")
            if name in self.server.stuck_names:
                status = "queued"
            else:
                status = "completed"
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


def _start_server(artists, previews, stuck_names=()):
    server = ThreadingHTTPServer(("127.0.0.1", 0), _LidarrHandler)
    server.requests = []
    server.artists = artists
    server.previews = previews
    server.commands = {}
    server.stuck_names = set(stuck_names)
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
HAKEN_RENAMES = [
    {"trackFileId": 21, "existingPath": "/media/Haken/01-old.flac", "newPath": "/media/Haken/01-new.flac"},
]


def test_one_bulk_retag_artist_after_the_renames():
    """ONE RetagArtist with every artist ID, after the last rename; no previews, no RetagFiles."""
    server = _start_server(artists=[GOJIRA, HAKEN], previews={7: GOJIRA_RENAMES, 8: HAKEN_RENAMES})
    result, messages = _run_sync(server)

    assert result.success_count == 2, messages
    assert result.failure_count == 0
    assert result.renamed_count == 2
    assert result.retag_status == "completed"

    retags = _posted_commands(server, "RetagArtist")
    assert len(retags) == 1
    assert retags[0]["artistIds"] == [7, 8]
    assert _posted_commands(server, "RetagFiles") == []
    assert not any(request[0] == "GET" and request[1].startswith("/api/v1/retag") for request in server.requests)

    last_rename = max(
        index
        for index, request in enumerate(server.requests)
        if request[0] == "POST" and request[2]["name"] == "RenameFiles"
    )
    retag_post = next(
        index
        for index, request in enumerate(server.requests)
        if request[0] == "POST" and request[2]["name"] == "RetagArtist"
    )
    assert last_rename < retag_post


def test_retag_timeout_cancels_and_degrades_without_item_failures():
    """A stuck RetagArtist is DELETEd; the run degrades via retag_status, not item failures."""
    server = _start_server(
        artists=[GOJIRA, HAKEN],
        previews={7: GOJIRA_RENAMES, 8: HAKEN_RENAMES},
        stuck_names={"RetagArtist"},
    )
    result, messages = _run_sync(server)

    assert result.success_count == 2, messages
    assert result.failure_count == 0  # degradation is not an item failure
    assert result.renamed_count == 2  # the renames still ran and counted
    assert result.retag_status == "incomplete"

    retag_ids = [command_id for command_id, name in server.commands.items() if name == "RetagArtist"]
    deletes = [request for request in server.requests if request[0] == "DELETE"]
    assert len(retag_ids) == 1
    assert deletes == [("DELETE", f"/api/v1/command/{retag_ids[0]}")]

    assert any(f"timed out after {arrsync.LidarrClient.RETAG_TIMEOUT}s" in message for message in messages)
    assert any("Library retag incomplete" in message for message in messages)


def test_aborted_loop_still_retags_the_skipped_tail():
    """A threshold-aborted rename loop still fires the bulk retag for every artist."""
    artists = [{"id": i, "artistName": f"Artist {i}"} for i in range(1, 13)]
    previews = {artist["id"]: GOJIRA_RENAMES for artist in artists}
    server = _start_server(artists=artists, previews=previews, stuck_names={"RenameFiles"})
    result, messages = _run_sync(server)

    assert result.aborted
    assert result.failed_rename  # the renames failed up to the threshold
    retags = _posted_commands(server, "RetagArtist")
    assert len(retags) == 1
    assert retags[0]["artistIds"] == [artist["id"] for artist in artists]
    assert result.retag_status == "completed"


def test_dry_run_posts_nothing_and_reports_dry_run():
    """Dry-run sends no commands at all; retag_status reports the dry run."""
    server = _start_server(artists=[GOJIRA, HAKEN], previews={7: GOJIRA_RENAMES, 8: HAKEN_RENAMES})
    result, messages = _run_sync(server, dry_run=True)

    assert result.success_count == 2, messages
    assert result.renamed_count == 0
    assert result.retag_status == "dry-run"
    assert not any(request[0] == "POST" for request in server.requests)
    assert any("[DRY-RUN] Would send command" in message and "RetagArtist" in message for message in messages)


def test_empty_library_skips_retag():
    """No artists means no retag command and no retag status."""
    server = _start_server(artists=[], previews={})
    result, messages = _run_sync(server)

    assert result.success_count == 0, messages
    assert result.retag_status is None
    assert _posted_commands(server, "RetagArtist") == []
    assert _posted_commands(server, "RenameFiles") == []


def test_sonarr_and_radarr_have_no_retag():
    """Sonarr/Radarr keep out of the retag phase: no command, no HTTP."""
    for client_cls in (arrsync.SonarrClient, arrsync.RadarrClient):
        client = client_cls("http://arr.example", "test-key")
        http_calls = []

        def _record(method, url, **kwargs):
            http_calls.append((method, url))

        client.session.request = _record
        assert client._retag_library([1, 2]) is None
        assert http_calls == []


if __name__ == "__main__":
    tests = [
        test_one_bulk_retag_artist_after_the_renames,
        test_retag_timeout_cancels_and_degrades_without_item_failures,
        test_aborted_loop_still_retags_the_skipped_tail,
        test_dry_run_posts_nothing_and_reports_dry_run,
        test_empty_library_skips_retag,
        test_sonarr_and_radarr_have_no_retag,
    ]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"{len(tests)} tests passed")
