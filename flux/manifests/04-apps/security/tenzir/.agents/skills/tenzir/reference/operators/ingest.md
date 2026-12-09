---
title: "ingest"
canonical: https://tenzir.com/docs/reference/operators/ingest
source: https://tenzir.com/docs/reference/operators/ingest.md
section: "Docs"
---

# ingest

> Reads the events that an ingest endpoint received.

Reads the events that an ingest endpoint received.

```tql
ingest name:string
```

## Description

The `ingest` operator reads the requests that senders sent to an [ingest endpoint](../../explanations/platform.md#ingest-endpoints). The endpoint must allow the deployment to read it.

Tenzir-hosted deployments only

Only [Tenzir-hosted deployments](../../guides/add-a-deployment.md) in the same cloud and region as the endpoint can read it. On any other deployment, the operator fails with an error that says so. Running `tenzir run` outside a deployment does not offer the operator at all.

Each request becomes one event:

```tql
{
  received_at: time,
  method: string,
  path: string,
  query: record,
  headers: record,
  body: string,
}
```

The `method` is in lowercase, and `headers` leaves out the `authorization` header. Parse the `body` in the pipeline that follows, for example with [`parse_json`](../functions/parse_json.md).

Every pipeline that reads an endpoint receives every event. A deployed pipeline resumes where it left off when it restarts, and starts with the events that arrive from then on the first time it runs or after you rename its file. If a deployed pipeline falls behind the endpoint’s 24-hour or 10 GB buffer, it skips ahead to the events that arrive next. When a deployment loses access to an endpoint or is deleted, the platform discards its pipelines’ positions. An ad-hoc pipeline, such as one in the Explorer, reads only the events that arrive while it runs.

### `name: string`

The name of the ingest endpoint.

## Examples

### Parse JSON webhooks

```tql
ingest "app-events"
where method == "post"
this = body.parse_json()
```

### Route requests by their path

```tql
ingest "alerts"
where path == "/firewall"
this = body.parse_json()
publish "firewall-alerts"
```

## See Also

* [`accept_http`](accept_http.md)
* [Platform](../../explanations/platform.md#ingest-endpoints)
* [Receive events with ingest endpoints](../../guides/collect/receive-events-with-ingest-endpoints.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
