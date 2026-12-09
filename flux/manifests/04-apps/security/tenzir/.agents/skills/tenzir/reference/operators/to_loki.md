---
title: "to_loki"
canonical: https://tenzir.com/docs/reference/operators/to_loki
source: https://tenzir.com/docs/reference/operators/to_loki.md
section: "Docs"
---

# to_loki

> Sends events to Grafana Loki’s HTTP Push API.

Sends events to Grafana Loki’s HTTP Push API.

```tql
to_loki url:string,
  [labels=record, line=any, timestamp=time, structured_metadata=record,
   tenant=string, encoding=string, compress=bool, headers=record,
   tls=record, timeout=duration, connection_timeout=duration,
   max_retry_count=int, retry_delay=duration, flush_interval=duration,
   max_batch_size=int, max_batch_bytes=int, parallel=int]
```

## Description

The `to_loki` operator batches incoming events and sends them to Grafana Loki’s HTTP Push API (`POST /loki/api/v1/push`). It supports both Snappy-compressed protobuf (`encoding="protobuf"`, the default) and JSON (`encoding="json"`, gzip-compressed by default).

The default input shape is:

```tql
{
  labels: {
    app: "api-gateway",
    env: "prod",
  },
  line: "GET /v1/health 200",
  timestamp: 2026-11-28T12:00:00Z,
  structured_metadata: {
    trace_id: "4bf92f3577b34da6a3ce929d0e0e4736",
  },
}
```

You can override any field with an expression, such as `line=this` to serialize each structured event as compact JSON or `tenant=org_id` to route events across multiple Loki tenants.

### Batching, ordering, and response handling

The operator groups buffered entries by tenant and canonical stream labels, sorts entries within each stream by ascending timestamp, and splits oversized batches to stay within `max_batch_size` and `max_batch_bytes`.

Across different tenants, `to_loki` sends up to `parallel` HTTP requests concurrently while keeping at most one request in flight per tenant. This per-tenant serialization ensures retries never reorder batches for the same tenant or stream.

Loki signals push success with HTTP `204 No Content`. The operator treats HTTP `204` as the only success status:

* HTTP `200` fails the pipeline with a hint that the URL may target a web page or misconfigured proxy rather than a Loki push endpoint.
* HTTP `260` fails the pipeline immediately without retrying because Loki blocked log ingestion for the server or tenant.
* HTTP `429`, HTTP `5xx`, and transient transport errors are retried with exponential backoff and `Retry-After` header support up to `max_retry_count`.

### `url: string`

The Loki base URL or push endpoint URL, using the `http` or `https` scheme.

If the URL path is empty or `/`, Tenzir automatically appends `/loki/api/v1/push`. Explicit custom paths (for example behind a reverse proxy) are preserved as written, and URL fragments are stripped.

The URL is resolved as a [secret](../../explanations/secrets.md), so you can store sensitive endpoints as secrets.

### `labels = record (optional)`

Expression evaluating to a record of Loki stream labels. Field names become label names and values are converted to strings.

Defaults to `labels`.

### `line = any (optional)`

Expression for the log line payload. String values are sent as-is; non-string values (such as `this` or a nested record) are serialized as compact single-line JSON. Events whose `line` evaluates to `null` are skipped with a warning.

Defaults to `line`.

### `timestamp = time (optional)`

Expression for the log entry timestamp. Accepts a TQL `time` value or a nanosecond Unix epoch integer. When the field is absent or evaluates to `null`, Tenzir uses the current processing time.

Defaults to `timestamp`.

### `structured_metadata = record (optional)`

Expression evaluating to a record of Loki v3+ structured metadata key-value pairs attached to each log entry.

Defaults to `structured_metadata`.

### `tenant = string (optional)`

Expression evaluating to the Loki tenant ID sent in the `X-Scope-OrgID` HTTP header for each batch.

Tenant IDs must be 1 to 150 bytes long, consist of ASCII letters, digits, or `!-_.*'()`, and must not be `.` or `..`. Cannot be combined with a static `X-Scope-OrgID` entry in `headers`.

### `encoding = string (optional)`

Wire format for push requests:

* `"protobuf"`: Loki protobuf format (Snappy-compressed).
* `"json"`: Loki JSON push format.

Defaults to `"protobuf"`.

### `compress = bool (optional)`

Compresses the HTTP request body. Uses Snappy when `encoding="protobuf"` and gzip when `encoding="json"`.

Setting `compress=false` is only supported with `encoding="json"` because Loki requires Snappy compression for protobuf push requests.

Defaults to `true`.

### `headers = record (optional)`

Additional HTTP headers to send with every push request. Values may be strings or [secrets](../../explanations/secrets.md).

The following headers are managed by `to_loki` and cannot be set:

* `Content-Encoding`
* `Content-Length`
* `Content-Type`
* `Host`
* `Transfer-Encoding`
* `X-Scope-OrgID` (when `tenant` is also specified)

### `tls = record (optional)`

TLS configuration. Provide an empty record (`tls={}`) to enable TLS with defaults or set fields to customize it.

```tql
{
  skip_peer_verification: bool, // skip certificate verification.
  cacert: string,               // CA bundle to verify peers.
  certfile: string,             // client certificate to present.
  keyfile: string,              // private key for the client certificate.
  min_version: string,          // minimum TLS version (`"1.0"`, `"1.1"`, `"1.2"`, "1.3"`).
  ciphers: string,              // OpenSSL cipher list string.
  client_ca: string,            // CA to validate client certificates.
  require_client_cert: bool,    // require clients to present a certificate.
}
```

The `client_ca` and `require_client_cert` options are only valid for operators that accept incoming client connections.

A field that the record leaves out takes its value from the deployment’s `TENZIR_TLS__*` environment variables, as our reference on [deployment settings](../deployment.md#tls-for-operators) describes. Without such a variable, the operator doesn’t use the field.

### `timeout = duration (optional)`

Timeout for each HTTP request. Must be a positive duration.

Defaults to `30s`.

### `connection_timeout = duration (optional)`

Timeout for establishing the TCP/TLS connection. Must be a positive duration.

Defaults to `5s`.

### `max_retry_count = int (optional)`

Maximum number of retry attempts on transient transport failures, HTTP `429`, and HTTP `5xx` responses.

Defaults to `5`.

### `retry_delay = duration (optional)`

Base delay for exponential backoff between retries. Must be non-negative. A `Retry-After` header from the server overrides this delay.

Defaults to `1s`.

### `flush_interval = duration (optional)`

Maximum duration to buffer entries before flushing a batch. Must be positive.

Defaults to `1s`.

### `max_batch_size = int (optional)`

Maximum number of log entries per push request. Must be positive.

Defaults to `1000`.

### `max_batch_bytes = int (optional)`

Maximum payload size in bytes per push request. Must be positive.

Defaults to `1Mi`.

### `parallel = int (optional)`

Maximum number of concurrent HTTP push requests across distinct tenants. Must be between `1` and `1024`. At most one request is kept in flight per tenant to preserve per-tenant batch order.

Defaults to `8`.

## Examples

### Send canonical log events

Send events that already have `labels`, `line`, `timestamp`, and optional `structured_metadata` fields:

```tql
from {
  labels: {app: "checkout", env: "prod"},
  line: "order confirmed id=9812",
  timestamp: 2026-11-28T12:00:00Z,
  structured_metadata: {trace_id: "4bf92f3577b34da6"},
}
to_loki "https://loki.example.com"
```

### Ship structured events with authentication and multi-tenancy

Map existing event fields into Loki labels, serialize the full event as compact JSON with `line=this`, attach structured metadata, and fan out per tenant using a bearer token from secrets:

```tql
from_kafka "app-logs" {
  read_json
}
to_loki "https://loki.example.com",
  labels={app: service, env: environment},
  line=this,
  timestamp=ts,
  structured_metadata={trace_id: trace_id, host: hostname},
  tenant=org_id,
  headers={Authorization: "Bearer " + secret("loki-token")}
```

### Send uncompressed JSON to a local Loki instance

Switch to JSON encoding without compression when debugging against a local receiver:

```tql
from {
  labels: {job: "test"},
  line: "hello loki",
}
to_loki "http://127.0.0.1:3100",
  encoding="json",
  compress=false
```

### Rehydrate a filtered slice from a Loki 4 archive

Read historical logs directly from an S3 Loki 4 archive with [`from_loki_storage`](from_loki_storage.md) and push a filtered slice into a live Loki cluster for dashboarding:

```tql
from_loki_storage "s3://loki-cold-archive",
  start=2026-10-01T00:00:00Z,
  end=2026-10-02T00:00:00Z
where tenant == "prod-eu" and labels.app == "auth-service"
to_loki "https://loki-ir.example.com",
  labels=labels,
  line=line,
  timestamp=timestamp,
  structured_metadata=structured_metadata,
  tenant=tenant,
  headers={Authorization: "Bearer " + secret("loki-ir-token")}
```

## See also

* [`from_loki`](from_loki.md)
* [`from_loki_storage`](from_loki_storage.md)
* [Grafana Loki](https://tenzir.com/product/integrations/grafana-loki.md)
* [Send to destinations](../../guides/route/send-to-destinations.md)
* [Secrets](../../explanations/secrets.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
