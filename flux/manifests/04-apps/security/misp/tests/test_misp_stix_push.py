"""Behavior test for misp_stix_push.py: black-box subprocess against fakes.

Runs the real script with env pointing at a fake MISP (canned /events/index
minimal rows and per-event stix2 bundles) and a fake OpenTAXII (scripted
202-clean / dirty-202 / 504 / hang responses), then asserts exit codes,
stdout counts, stderr failure lines, the scope filters in the MISP request
bodies, the Authorization header split (MISP-authed, TAXII-anonymous), and
the POSTed TAXII 2.1 envelopes including byte-budget chunking. Stdlib only;
also collectable by pytest if run from this directory.
"""

import json
import os
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "misp_stix_push.py"
API_ROOT = "9d2329b4-6a06-4f01-9c94-a2c3e6d1a501"
COLLECTION = "952c801c-e4c8-4316-a565-5f97221e799f"
OBJECTS_PATH = f"/taxii2/{API_ROOT}/collections/{COLLECTION}/objects/"
MISP_KEY = "test-misp-auth-key"

CLEAN_JOB = {
    "id": "11111111-1111-1111-1111-111111111111",
    "status": "complete",
    "request_timestamp": "2026-11-21T14:41:51.000000Z",
    "total_count": 1,
    "success_count": 1,
    "failure_count": 0,
    "pending_count": 0,
}
DIRTY_JOB = {**CLEAN_JOB, "failure_count": 1, "success_count": 0}


def minimal_event(event_id, timestamp):
    """One /events/index minimal row (flat Event fields + orgc_uuid)."""
    return {
        "id": event_id,
        "timestamp": timestamp,
        "sighting_timestamp": "0",
        "published": True,
        "uuid": f"00000000-0000-4000-8000-{event_id:012d}",
        "orgc_uuid": "22222222-2222-4222-8222-222222222222",
    }


def stix_object(suffix):
    """One MISP-derived STIX 2.1 object (indicator--<misp uuid> shape)."""
    return {
        "type": "indicator",
        "spec_version": "2.1",
        "id": f"indicator--33333333-3333-4333-8333-3333333333{suffix}",
        "created": "2026-11-21T00:00:00.000000Z",
        "modified": "2026-11-21T00:00:00.000000Z",
        "indicator_types": ["malicious-activity"],
        "pattern": "[domain-name:value = 'evil.example']",
        "pattern_type": "stix",
        "pattern_version": "2.1",
        "valid_from": "2026-11-21T00:00:00.000000Z",
    }


def bundle(objects):
    """One restSearch returnFormat=stix2 response body."""
    return {
        "type": "bundle",
        "id": "bundle--44444444-4444-4444-8444-444444444444",
        "objects": objects,
    }


class MispHandler(BaseHTTPRequestHandler):
    """Fake MISP; serves server.index_rows (POST /events/index) and
    server.fetch_script keyed by eventid (POST /events/restSearch).

    Script entries: ("bundle", objects) | ("500", None) | ("hang", None).
    Records every request body and Authorization header."""

    def do_POST(self):
        length = int(self.headers["Content-Length"])
        body = json.loads(self.rfile.read(length))
        self.server.requests.append(
            {
                "path": self.path,
                "authorization": self.headers.get("Authorization"),
                "body": body,
            }
        )
        if self.path == "/events/index":
            if getattr(self.server, "index_status", 200) != 200:
                self.send_response(self.server.index_status)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            out = json.dumps(self.server.index_rows).encode()
        else:
            kind, payload = self.server.fetch_script.pop(body["eventid"])
            if kind == "hang":
                # Sleep past the test's MISP_STIX_FETCH_TIMEOUT; the client
                # aborts first, so the response below is never read.
                time.sleep(10)
                kind, payload = "bundle", []
            if kind == "500":
                self.send_response(500)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            out = json.dumps(bundle(payload)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *args):
        pass


class TaxiiHandler(BaseHTTPRequestHandler):
    """Fake OpenTAXII objects POST; pops scripted responses, records
    requests (body, headers, raw length).

    Script entries: ("202", job_dict) | ("504", None) | ("hang", None).
    """

    def do_POST(self):
        length = int(self.headers["Content-Length"])
        raw = self.rfile.read(length)
        self.server.requests.append(
            {
                "path": self.path,
                "authorization": self.headers.get("Authorization"),
                "content_type": self.headers.get("Content-Type"),
                "accept": self.headers.get("Accept"),
                "length": length,
                "body": json.loads(raw),
            }
        )
        kind, payload = self.server.script.pop(0)
        if kind == "hang":
            # Sleep past the test's TAXII_PUSH_TIMEOUT; the client aborts
            # first, so the response below is never read.
            time.sleep(10)
            kind, payload = "202", CLEAN_JOB
        if kind == "504":
            self.send_response(504)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        out = json.dumps(payload).encode()
        self.send_response(202)
        self.send_header("Content-Type", "application/taxii+json;version=2.1")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *args):
        pass


def start_server(handler, **attrs):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    for key, value in attrs.items():
        setattr(server, key, value)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def run_script(misp_server, taxii_server, *args, **env):
    env = {
        **os.environ,
        "MISP_URL": f"http://127.0.0.1:{misp_server.server_address[1]}",
        "MISP_KEY": MISP_KEY,
        "TAXII_URL": f"http://127.0.0.1:{taxii_server.server_address[1]}",
        "TAXII_API_ROOT": API_ROOT,
        "TAXII_COLLECTION": COLLECTION,
        # 1s so the hang scripts fail fast instead of 330s
        "MISP_STIX_FETCH_TIMEOUT": "1",
        "TAXII_PUSH_TIMEOUT": "1",
        **env,
    }
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def test_scope_latest_pushes_only_newest_event():
    """Default scope: only the most recently modified published event is
    fetched and pushed; the index body carries published+minimal and no
    window; the MISP requests are authed and the TAXII POST is anonymous."""
    objects = [stix_object(1), stix_object(2), stix_object(3)]
    misp = start_server(
        MispHandler,
        index_rows=[
            minimal_event(11, 1_700_000_000),
            minimal_event(22, 1_700_999_999),
        ],
        fetch_script={11: ("bundle", [stix_object(9)]), 22: ("bundle", objects)},
        requests=[],
    )
    taxii = start_server(TaxiiHandler, requests=[], script=[("202", CLEAN_JOB)])
    try:
        result = run_script(misp, taxii)
        assert result.returncode == 0, (result.returncode, result.stdout, result.stderr)
        assert (
            "published events (scope=latest): 2 candidates, pushing 1" in result.stdout
        )
        assert "pushed 1 events, 0 push failures, 0 skipped events" in result.stdout
        assert "event 22: pushed 3 objects in 1 envelope(s)" in result.stdout
        index, rest = misp.requests
        assert index["path"] == "/events/index"
        assert index["body"] == {"published": 1, "minimal": True}
        assert index["authorization"] == MISP_KEY
        assert rest["body"] == {"returnFormat": "stix2", "eventid": 22}
        assert rest["authorization"] == MISP_KEY
        (post,) = taxii.requests
        assert post["path"] == OBJECTS_PATH
        assert post["authorization"] is None
        assert post["content_type"] == "application/taxii+json;version=2.1"
        assert post["accept"] == "application/taxii+json;version=2.1"
        # pass-through: the envelope holds the bundle objects unchanged
        assert post["body"] == {"objects": objects}
    finally:
        misp.shutdown()
        misp.server_close()
        taxii.shutdown()
        taxii.server_close()


def test_scope_window_and_tag_filters():
    """scope=window adds the MISP_STIX_WINDOW value as the index timestamp
    filter; scope=tag:<name> adds the tag filter; both push every listed
    event."""
    rows = [minimal_event(3, 100), minimal_event(1, 200), minimal_event(2, 300)]
    fetch_script = {
        1: ("bundle", [stix_object(1)]),
        2: ("bundle", [stix_object(2)]),
        3: ("bundle", [stix_object(3)]),
    }
    for scope_env, expected_filter in (
        ({"MISP_STIX_SCOPE": "window", "MISP_STIX_WINDOW": "3h"}, {"timestamp": "3h"}),
        ({"MISP_STIX_SCOPE": "tag:stix-hub"}, {"tags": "stix-hub"}),
    ):
        misp = start_server(
            MispHandler, index_rows=rows, fetch_script=dict(fetch_script), requests=[]
        )
        taxii = start_server(TaxiiHandler, requests=[], script=[("202", CLEAN_JOB)] * 3)
        try:
            result = run_script(misp, taxii, **scope_env)
            assert result.returncode == 0, (result.returncode, result.stderr)
            assert "pushing 3" in result.stdout
            assert "pushed 3 events, 0 push failures, 0 skipped events" in result.stdout
            assert misp.requests[0]["body"] == {
                "published": 1,
                "minimal": True,
                **expected_filter,
            }
            # ascending-id backfill order
            assert [r["body"]["eventid"] for r in misp.requests[1:]] == [1, 2, 3]
        finally:
            misp.shutdown()
            misp.server_close()
            taxii.shutdown()
            taxii.server_close()


def test_scope_all_via_flag_and_unknown_scope():
    """--scope all (the CLI flag the env knob mirrors) pushes every listed
    event with no extra index filter; an unknown scope exits non-zero
    before any request."""
    rows = [minimal_event(5, 100)]
    misp = start_server(
        MispHandler,
        index_rows=rows,
        fetch_script={5: ("bundle", [stix_object(5)])},
        requests=[],
    )
    taxii = start_server(TaxiiHandler, requests=[], script=[("202", CLEAN_JOB)])
    try:
        result = run_script(misp, taxii, "--scope", "all")
        assert result.returncode == 0, (result.returncode, result.stderr)
        assert misp.requests[0]["body"] == {"published": 1, "minimal": True}
        assert "event 5: pushed 1 objects" in result.stdout
    finally:
        misp.shutdown()
        misp.server_close()
        taxii.shutdown()
        taxii.server_close()
    misp = start_server(MispHandler, index_rows=[], fetch_script={}, requests=[])
    taxii = start_server(TaxiiHandler, requests=[], script=[])
    try:
        result = run_script(misp, taxii, "--scope", "bogus")
        assert result.returncode != 0
        assert "unknown scope" in result.stderr
        assert misp.requests == []
        assert taxii.requests == []
    finally:
        misp.shutdown()
        misp.server_close()
        taxii.shutdown()
        taxii.server_close()


def test_mixed_outcomes():
    """202-clean pushes; dirty 202, 504, and push-timeout events count as
    push failures; a restSearch 500 and a fetch-timeout count as fetch
    failures; an objects-less bundle skips; exit non-zero."""
    misp = start_server(
        MispHandler,
        index_rows=[
            minimal_event(1, 100),
            minimal_event(2, 100),
            minimal_event(3, 100),
            minimal_event(4, 100),
            minimal_event(5, 100),
            minimal_event(6, 100),
        ],
        fetch_script={
            1: ("bundle", [stix_object(1)]),  # pushed
            2: ("bundle", [stix_object(2)]),  # dirty 202
            3: ("bundle", [stix_object(3)]),  # 504
            4: ("bundle", [stix_object(4)]),  # hang -> push timeout
            5: ("500", None),  # fetch HTTP failure
            6: ("bundle", []),  # empty objects -> skipped
        },
        requests=[],
    )
    taxii = start_server(
        TaxiiHandler,
        requests=[],
        script=[
            ("202", CLEAN_JOB),
            ("202", DIRTY_JOB),
            ("504", None),
            ("hang", None),
        ],
    )
    try:
        result = run_script(misp, taxii, "--scope", "all")
        assert result.returncode == 1, (result.returncode, result.stdout, result.stderr)
        assert "pushed 1 events, 4 push failures, 1 skipped events" in result.stdout
        assert "push job not clean" in result.stderr
        assert "push failed for event 3: HTTP 504" in result.stderr
        assert "push failed for event 4: TimeoutError" in result.stderr
        assert "fetch failed for event 5: HTTP 500" in result.stderr
        assert "skipping event 6" in result.stderr
        assert len(taxii.requests) == 4
    finally:
        misp.shutdown()
        misp.server_close()
        taxii.shutdown()
        taxii.server_close()


def test_envelope_byte_budget_chunking():
    """Objects past the 16 MiB budget split into multiple envelopes, each
    under the budget; contents pass through unchanged."""
    # ~7 MB each: two fit the 16 MiB budget, the third starts a new envelope
    padded = lambda suffix: {**stix_object(suffix), "description": "A" * 7_000_000}
    objects = [padded(1), padded(2), padded(3)]
    misp = start_server(
        MispHandler,
        index_rows=[minimal_event(7, 100)],
        fetch_script={7: ("bundle", objects)},
        requests=[],
    )
    taxii = start_server(
        TaxiiHandler, requests=[], script=[("202", CLEAN_JOB), ("202", CLEAN_JOB)]
    )
    try:
        result = run_script(misp, taxii)
        assert result.returncode == 0, (result.returncode, result.stderr)
        assert "event 7: pushed 3 objects in 2 envelope(s)" in result.stdout
        first, second = taxii.requests
        assert first["path"] == OBJECTS_PATH
        assert len(first["body"]["objects"]) == 2
        assert len(second["body"]["objects"]) == 1
        budget = 16 * 1024 * 1024
        assert first["length"] <= budget
        assert second["length"] <= budget
        assert first["body"]["objects"] == objects[:2]
        assert second["body"]["objects"] == [objects[2]]
    finally:
        misp.shutdown()
        misp.server_close()
        taxii.shutdown()
        taxii.server_close()


def test_no_candidates_and_index_error():
    """Empty candidate set: no fetches, no POSTs, exit 0. An index 5xx is a
    run-level failure: non-zero exit, no silent skip."""
    misp = start_server(MispHandler, index_rows=[], fetch_script={}, requests=[])
    taxii = start_server(TaxiiHandler, requests=[], script=[])
    try:
        result = run_script(misp, taxii)
        assert result.returncode == 0, (result.returncode, result.stderr)
        assert "0 candidates, pushing 0" in result.stdout
        assert "pushed 0 events, 0 push failures, 0 skipped events" in result.stdout
        assert misp.requests[0]["path"] == "/events/index"
        assert len(misp.requests) == 1
        assert taxii.requests == []
    finally:
        misp.shutdown()
        misp.server_close()
        taxii.shutdown()
        taxii.server_close()
    misp = start_server(
        MispHandler, index_rows=[], fetch_script={}, requests=[], index_status=500
    )
    taxii = start_server(TaxiiHandler, requests=[], script=[])
    try:
        result = run_script(misp, taxii)
        assert result.returncode == 1
        assert "HTTPError" in result.stderr
        assert taxii.requests == []
    finally:
        misp.shutdown()
        misp.server_close()
        taxii.shutdown()
        taxii.server_close()


if __name__ == "__main__":
    tests = [
        test_scope_latest_pushes_only_newest_event,
        test_scope_window_and_tag_filters,
        test_scope_all_via_flag_and_unknown_scope,
        test_mixed_outcomes,
        test_envelope_byte_budget_chunking,
        test_no_candidates_and_index_error,
    ]
    for test in tests:
        test()
        print(f"PASS {test.__name__}")
    print(f"{len(tests)} tests passed")
