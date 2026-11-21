# MISP -> OpenTAXII STIX push script. Consumed via the configMapGenerator
# (name: misp-stix-push-script) in kustomization.yaml, which mounts it
# read-only at /app/misp_stix_push.py in the misp-stix-push CronJob. Kept
# a raw .py file so the repo's ruff pre-commit hooks lint and format it.
import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid

# In-cluster Services only, same direct-to-Service path as the sibling misp
# cronjobs. urllib honors file:// and other schemes, so validate anyway
# (mirroring prune_events.py: a bad env value cannot turn the push into an
# arbitrary-file read).
misp_url = os.environ["MISP_URL"].rstrip("/")
taxii_url = os.environ["TAXII_URL"].rstrip("/")
for name, url in (("MISP_URL", misp_url), ("TAXII_URL", taxii_url)):
    scheme = urllib.parse.urlsplit(url).scheme
    if scheme not in ("http", "https"):
        sys.exit(f"{name} must be http(s), got scheme {scheme!r}")
misp_key = os.environ["MISP_KEY"]
# Path segments are the live-bootstrapped TAXII 2.1 api root and collection
# UUIDs (opentaxii README, "TAXII 2.1 bootstrap"; the collection alias is
# NULL in the live DB, so the UUID is the only anonymous-write address that
# needs no live mutation). Parsing them as UUIDs fails fast on a typo and
# proves no path traversal can reach urllib (canary-lane pattern).
try:
    objects_url = (
        f"{taxii_url}/taxii2/{uuid.UUID(os.environ['TAXII_API_ROOT'])}"
        f"/collections/{uuid.UUID(os.environ['TAXII_COLLECTION'])}/objects/"
    )
except ValueError:
    sys.exit("TAXII_API_ROOT and TAXII_COLLECTION must be UUIDs")

# First-push dedup gate (docs/issues/opentaxii-feed-sources.md): the direct
# MISP -> OpenCTI connector already imports everything MISP holds every 5
# min, so how much this lane drops into stix-feed stays an operator
# decision. The scope knob, in widening order:
#   latest - default; ONE event, the most recently modified published one,
#            window-less so the first manual run always pushes exactly one
#            event for the double-import verdict.
#   window - published events modified within MISP_STIX_WINDOW (default
#            2h, i.e. 2x the hourly cadence for overlap like the canary
#            lane's 20 min / 15 min); the steady-state posture.
#   all    - every published event; the one-time backfill (live corpus:
#            94 events / 245k attributes - see the chunking notes below).
#   tag:X  - published events carrying tag X; the curated-subset fallback
#            if the verdict says the two import routes do not merge.
parser = argparse.ArgumentParser()
parser.add_argument(
    "--scope",
    default=os.environ.get("MISP_STIX_SCOPE", "latest"),
    help="latest | window | all | tag:<name> (default env MISP_STIX_SCOPE)",
)
scope = parser.parse_args().scope
window = os.environ.get("MISP_STIX_WINDOW", "2h")
if scope not in ("latest", "window", "all") and not (
    scope.startswith("tag:") and scope[4:]
):
    sys.exit(f"unknown scope {scope!r}")

# misp-docker's nginx caps a single request at FASTCGI_READ_TIMEOUT=300s
# (the STIX conversion of one event runs inside the restSearch request),
# and gunicorn (the opentaxii image CMD) kills a worker at --timeout=300,
# so 330 lets each server's own verdict arrive instead of a client-side
# abort mid-transfer - the same discipline as prune_events.py's 600 above
# nginx's 300. Env-overridable only so the behavior tests can exercise the
# timeout paths quickly; the manifest leaves both at the default.
fetch_timeout = float(os.environ.get("MISP_STIX_FETCH_TIMEOUT", "330"))
push_timeout = float(os.environ.get("TAXII_PUSH_TIMEOUT", "330"))
# One TAXII envelope per POST, byte-capped well under the api root's
# max_content_length of 200 MB (live-verified): the budget bounds every
# request the job emits (a future mega-event cannot produce a POST the
# server rejects) and keeps push failures granular per chunk.
envelope_budget = 16 * 1024 * 1024

# Candidate listing: POST /events/index with minimal=true returns flat
# {id, timestamp, ...} rows (the endpoint and response shape the prune
# script already consumes). The scope filters ride the same call. window
# uses the `timestamp` filter on Event.timestamp: the automation guide's
# `last` filter maps to Event.publish_timestamp in the 2.5.44 source
# (Event::set_filter_timestamp), and content changes (feed pulls,
# attribute edits) bump Event.timestamp while publish_timestamp only moves
# on (re)publish - so `timestamp` is the net that catches every content
# change an `Event.timestamp >= now - window` window should catch.
index_body = {"published": 1, "minimal": True}
if scope == "window":
    index_body["timestamp"] = window
elif scope.startswith("tag:"):
    index_body["tags"] = scope[4:]
# semgrep flags the urllib calls below as
# python.lang.security.audit.dynamic-urllib-use-detected (audit rule: any
# non-literal urlopen arg; it matches by pattern and has no sanitizer).
# The URLs are the manifest-fixed, scheme-validated Service URLs; the
# TAXII path segments are UUID-validated and the MISP request bodies are
# json-encoded filters with int-cast event ids, so no user-controlled data
# reaches urllib and the audit closes here (same suppression discipline as
# prune_events.py and the canary stix_push.py).
index_req = urllib.request.Request(
    f"{misp_url}/events/index",
    data=json.dumps(index_body).encode(),
    headers={
        "Authorization": misp_key,
        "Accept": "application/json",
        "Content-Type": "application/json",
    },
    method="POST",
)
with urllib.request.urlopen(  # nosemgrep
    index_req, timeout=120
) as resp:
    events = json.load(resp)
# minimal rows: {id, timestamp, sighting_timestamp, published, uuid,
# orgc_uuid}; only id and timestamp matter here.
rows = [(int(event["id"]), int(event["timestamp"])) for event in events]
del events
if scope == "latest":
    # Most recently modified, ties broken by the higher id: deterministic
    # single-event pick for the dedup gate. No published events at all is
    # a clean nothing-to-do run, not an error.
    selected = [max(rows, key=lambda row: (row[1], row[0]))[0]] if rows else []
else:
    selected = sorted(event_id for event_id, _ in rows)
print(
    f"published events (scope={scope}): {len(rows)} candidates, pushing {len(selected)}"
)
del rows


def post_envelope(payload, event_id):
    # The stix-feed collection has is_public_write, so the request is
    # anonymous - no Authorization header, no OpenTAXII account, and the
    # MISP key never leaves the MISP-facing requests above.
    post_req = urllib.request.Request(
        objects_url,
        data=payload.encode(),
        headers={
            "Content-Type": "application/taxii+json;version=2.1",
            "Accept": "application/taxii+json;version=2.1",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(  # nosemgrep
            post_req, timeout=push_timeout
        ) as resp:
            job = json.load(resp)
        # The 202 body is the TAXII 2.1 status resource. OpenTAXII's sqldb
        # add_objects completes the job before responding (verified in the
        # 0.10.0b1 source), so "complete" with failure_count 0 is the
        # success contract; anything else means objects may not be stored.
        if job.get("status") != "complete" or job.get("failure_count"):
            print(f"push job not clean for event {event_id}: {job}", file=sys.stderr)
            return False
        return True
    except urllib.error.HTTPError as err:
        print(f"push failed for event {event_id}: HTTP {err.code}", file=sys.stderr)
        return False
    except OSError as err:
        # Same count-and-continue contract as the fetch path: urllib raises
        # socket timeouts (TimeoutError) and dropped connections as bare
        # OSErrors, not HTTPError.
        print(f"push failed for event {event_id}: {err!r}", file=sys.stderr)
        return False


pushed = failed = skipped = 0
for event_id in selected:
    # Response chunking: one restSearch per event id. The stix2 response
    # is a single STIX 2.1 bundle ({"type": "bundle", "objects": [...]}
    # assembled server-side by Stix2Export + misp2stix2.py) holding every
    # STIX object of that event, so per-event fetches bound the parsed
    # response at the biggest single event (live: 12,126 attributes)
    # instead of the whole 94-event / 245k-attribute corpus, and a failed
    # event costs one event, not the backfill.
    fetch_req = urllib.request.Request(
        f"{misp_url}/events/restSearch",
        data=json.dumps({"returnFormat": "stix2", "eventid": event_id}).encode(),
        headers={
            "Authorization": misp_key,
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(  # nosemgrep
            fetch_req, timeout=fetch_timeout
        ) as resp:
            bundle = json.load(resp)
        objects = bundle["objects"]
        if not objects:
            raise ValueError("empty objects array")
    except urllib.error.HTTPError as err:
        failed += 1
        print(f"fetch failed for event {event_id}: HTTP {err.code}", file=sys.stderr)
        continue
    except OSError as err:
        # urllib raises socket timeouts (TimeoutError) and dropped
        # connections as bare OSErrors, not HTTPError. Count-and-continue
        # like prune_events.py: the event stays unpushed and the next run
        # (window overlap, or the operator's re-trigger) retries it.
        failed += 1
        print(f"fetch failed for event {event_id}: {err!r}", file=sys.stderr)
        continue
    except (ValueError, KeyError) as err:
        # A 200 whose body is not a bundle with objects (an error
        # document, or an export with nothing STIX-able in it): loud skip
        # and non-zero exit, nothing pushed for this event.
        skipped += 1
        print(f"skipping event {event_id}: {err!r}", file=sys.stderr)
        continue
    # misp-stix derives STIX ids from MISP uuids (report--<event uuid>,
    # indicator--<attribute uuid>, ...; MISPtoSTIX21Parser default mode),
    # so an unchanged event re-POSTs the same ids: OpenTAXII's add_objects
    # skips the insert when (stix id, collection, version) already exists,
    # and OpenCTI's taxii2 connector dedups by stix id on import as the
    # second net - the canary lane's idempotency, for free, because the
    # ids are MISP-derived rather than script-derived.
    #
    # Envelope building under the byte budget: serialize each object once,
    # batch until the next object would cross the budget, POST each batch
    # as one application/taxii+json;version=2.1 envelope.
    batches = []
    batch = []
    size = 0
    for obj in objects:
        encoded = json.dumps(obj)
        if batch and size + len(encoded) > envelope_budget:
            batches.append(batch)
            batch = []
            size = 0
        batch.append(encoded)
        size += len(encoded)
    if batch:
        batches.append(batch)

    # all() short-circuits: once an envelope fails, the remaining chunks
    # of this event are not posted; the next run re-pushes the whole event
    # and the already-stored objects are no-ops server-side.
    if all(
        post_envelope('{"objects": [' + ", ".join(batch) + "]}", event_id)
        for batch in batches
    ):
        pushed += 1
        print(
            f"event {event_id}: pushed {len(objects)} objects "
            f"in {len(batches)} envelope(s)"
        )
    else:
        failed += 1
print(f"pushed {pushed} events, {failed} push failures, {skipped} skipped events")
sys.exit(1 if failed or skipped else 0)
