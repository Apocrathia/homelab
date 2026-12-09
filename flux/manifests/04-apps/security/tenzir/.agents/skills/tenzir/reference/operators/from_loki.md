---
title: "from_loki"
canonical: https://tenzir.com/docs/reference/operators/from_loki
source: https://tenzir.com/docs/reference/operators/from_loki.md
section: "Docs"
---

# from_loki

> Queries and streams logs and metrics from a live Grafana Loki server over HTTP.

Queries and streams logs and metrics from a live Grafana Loki server over HTTP.

```tql
from_loki url:string,
  [query=string, tenant=string|list<string>, start=time, end=time, time=time,
   direction=string, step=duration, page_size=int, live=bool,
   poll_interval=duration, delay=duration, headers=record, tls=record,
   timeout=duration, connection_timeout=duration, max_retry_count=int,
   retry_delay=duration, pushdown=bool]
```

## Description

The `from_loki` operator queries a live Grafana Loki 4 or Grafana Cloud Logs server over HTTP and emits each log entry or metric sample as a Tenzir event. Range queries call `GET /loki/api/v1/query_range`, and instant queries (when `time` is set) call `GET /loki/api/v1/query`.

By default, `from_loki` reads in forward timestamp order across the last hour and transpiles downstream [`where`](where.md) filters and [`head`](head.md) limits into LogQL stream selectors, line filters, time bounds, and `X-Scope-OrgID` headers. To read Loki 4 archives directly from object storage or local files without a running Loki server, use [`from_loki_storage`](from_loki_storage.md).

### Categorized JSON and pagination

The operator sends `X-Loki-Response-Encoding-Flags: categorize-labels` on every request so Loki returns stream labels, parsed pipeline labels, and `structured_metadata` separately. Parsed labels from LogQL parser stages such as `| json` or `| logfmt` merge into `labels`, overriding any stream label with the same key, while structured metadata stays in `structured_metadata`.

For log stream queries, `from_loki` paginates automatically across Loki’s per-query entry cap (`page_size`) in both `"forward"` and `"backward"` directions. At page boundaries, it deduplicates repeated entries sharing the boundary timestamp and guards against stalled pagination when more than `page_size` entries share the exact same nanosecond timestamp.

### `url: string`

The Loki base URL or query endpoint URL, using the `http` or `https` scheme.

The URL is resolved as a [secret](../../explanations/secrets.md), so you can pass a secret expression when credentials are embedded in the URI. When the URL path is empty or `/`, Tenzir appends `/loki/api/v1/query_range` (or `/loki/api/v1/query` when `time` is set). Explicit reverse-proxy base paths and non-Loki query parameters are preserved verbatim, and URL fragments are stripped. Push endpoints (`/loki/api/v1/push`), local paths, and object-storage schemes (`s3://`, `gs://`, `az://`) are rejected.

### `query = string (optional)`

A LogQL query expression, for example `r#"{app="nginx"}"#`.

How `query` interacts with downstream operators depends on its form:

* **Omitted**: `from_loki` builds the LogQL selector and line filters from downstream [`where`](where.md) predicates on `labels.<k>` and `line`. Loki requires at least one stream label matcher that does not match the empty string.
* **Plain stream selector** (for example `r#"{app="nginx"}"#`): composes with downstream `labels.<k>` matchers, `line` filters, `timestamp` bounds, `tenant` filters, and `head` limits.
* **Log pipeline** (for example `r#"{app="nginx"} | json"#`): keeps the LogQL expression unchanged while still pushing `timestamp` bounds, `tenant`, and `head` limits.
* **Metric query** (for example `r#"sum(rate({app="nginx"}[5m])) by (level)"#`): runs verbatim with no pushdown.

Required when `pushdown=false`. Must not be empty when specified.

### `tenant = string | list<string> (optional)`

One Loki tenant ID or a list of tenant IDs for federated multi-tenant queries sent in the `X-Scope-OrgID` HTTP header (for example `tenant=["team-a", "team-b"]` sends `X-Scope-OrgID: team-a|team-b`).

Tenant IDs must be 1 to 150 bytes of ASCII letters, digits, or `!-_.*'()`, and must not be `.` or `..`. Cannot be combined with an `X-Scope-OrgID` entry in `headers`. When querying a single tenant, Tenzir assigns that tenant authoritatively to every emitted event’s `tenant` field. In multi-tenant federated queries, Tenzir populates `tenant` from Loki’s `__tenant_id__` federation label when it matches one of the requested tenants.

### `start = time (optional)`

Inclusive lower bound of the half-open time interval `[start, end)`.

When `start` is omitted in range mode, `from_loki` defaults to 1 hour before `end` (or 1 hour before the current time when `end` is also omitted). In `live=true` mode, omitting `start` begins at `now() - delay`. Mutually exclusive with `time`.

### `end = time (optional)`

Exclusive upper bound of the half-open time interval `[start, end)`. Must be later than `start`.

Defaults to the current time when omitted in range mode. Mutually exclusive with `time` and `live=true`.

### `time = time (optional)`

Evaluation timestamp for an instant query against `GET /loki/api/v1/query`.

Mutually exclusive with `start`, `end`, `step`, `live=true`, and `direction`.

### `direction = string (optional)`

Result order for log stream queries:

* `"forward"`: oldest entries first.
* `"backward"`: newest entries first.

Must be `"forward"` when `live=true`. Mutually exclusive with `time`.

Defaults to `"forward"`.

### `step = duration (optional)`

Query resolution step width for LogQL metric range queries (for example `5m` or `30s`). Must be at least `1ms`.

Mutually exclusive with `time` and `live=true`.

### `page_size = int (optional)`

Maximum number of log entries requested per HTTP call. Must be between `2` and `1000000`.

Defaults to `5000`.

### `live = bool (optional)`

Enables continuous forward polling for new log entries. Each poll queries up to `now() - delay`, drains all pages in that window, advances the cursor, and waits `poll_interval` before the next poll.

Cannot be used with metric queries, `end`, `direction="backward"`, `step`, or `time`.

Defaults to `false`.

### `poll_interval = duration (optional)`

Pause between live polling cycles. Must be a positive duration. Requires `live=true`.

Defaults to `1s`.

### `delay = duration (optional)`

Safety lag behind wall-clock time during live polling so late-arriving log entries within `delay` are not skipped. Must be a non-negative duration. Requires `live=true`.

Defaults to `5s`.

### `headers = record (optional)`

Additional HTTP headers to send with every query request. Values may be strings or [secrets](../../explanations/secrets.md).

The following headers are managed by `from_loki` and cannot be set:

* `Accept`
* `Content-Length`
* `Host`
* `Transfer-Encoding`
* `X-Loki-Response-Encoding-Flags`
* `X-Scope-OrgID` (when `tenant` is set or pushed down from `where tenant`)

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

Base delay for exponential backoff between retries. Must be non-negative.

Defaults to `1s`.

### `pushdown = bool (optional)`

Controls whether downstream [`where`](where.md) predicates and [`head`](head.md) limits transpile into Loki requests. Setting `pushdown=false` requires `query=` and runs every downstream operator in Tenzir with TQL semantics.

Defaults to `true`.

## Output schemas

### Log streams (`tenzir.loki`)

Log queries (`resultType == "streams"`) emit one event per log entry:

| Field                 | Type     | Description                                                                                     |
| --------------------- | -------- | ----------------------------------------------------------------------------------------------- |
| `timestamp`           | `time`   | Nanosecond-precision log entry timestamp.                                                       |
| `labels`              | `record` | Stream labels merged with any parsed pipeline labels as strings.                                |
| `line`                | `string` | Raw log line text.                                                                              |
| `structured_metadata` | `record` | Loki structured metadata key-value pairs, or `null` when empty.                                 |
| `tenant`              | `string` | Authoritative tenant ID for single-tenant or federated queries, or `null` when unauthenticated. |

### Metric queries (`tenzir.loki.metric`)

Metric range (`matrix`) and instant (`vector`) queries emit one event per sample:

| Field       | Type     | Description                                                                                     |
| ----------- | -------- | ----------------------------------------------------------------------------------------------- |
| `timestamp` | `time`   | Sample timestamp.                                                                               |
| `labels`    | `record` | Metric label key-value pairs as strings.                                                        |
| `value`     | `double` | Metric sample value (including `NaN`, `+Inf`, and `-Inf`).                                      |
| `tenant`    | `string` | Authoritative tenant ID for single-tenant or federated queries, or `null` when unauthenticated. |

## Optimizations

When `pushdown` is `true` (the default), `from_loki` transpiles leading [`where`](where.md) predicates on `timestamp`, `labels.<k>` (and `labels["<k>"]`), `line`, and `tenant`, along with trailing [`head`](head.md) limits, directly into LogQL stream selectors, line filters, time bounds, `limit`, and `X-Scope-OrgID` headers. Downstream [`select`](select.md) and [`drop`](drop.md) projections also avoid materializing unused top-level fields.

Pushed stages run with Loki’s native LogQL semantics. See our [LogQL optimizations reference](../optimizations/logql.md) for exact transpilation rules, LogQL spellings, and semantic differences from TQL.

To inspect which stages `from_loki` transpiles for a pipeline, run `tenzir --dump-opt-ir` as described in our explanation of [inspecting a transpiled pipeline](../../explanations/transpilation.md#inspect-a-transpiled-pipeline):

```sh
tenzir --dump-opt-ir '
  from_loki "https://loki.example.com"
  where tenant == "team-a" and labels.app == "nginx" and "error" in line
  where timestamp >= 2026-11-01T00:00:00Z and timestamp < 2026-11-01T01:00:00Z
  head 100
'
```

## Examples

### Query logs with automatic LogQL pushdown

Filter by tenant, stream label, substring match, and time window without writing LogQL by hand. The `where` predicates and `head` transpile into a single Loki range query:

```tql
from_loki "https://loki.example.com",
  headers={Authorization: "Bearer " + secret("loki-token")}
where tenant == "team-a" and labels.app == "nginx" and "error" in line
where timestamp >= 2026-11-01T00:00:00Z and timestamp < 2026-11-02T00:00:00Z
head 100
```

### Compose a LogQL stream selector with downstream TQL filters

Start from a LogQL stream selector and narrow it with downstream TQL predicates. The `labels.env` and `line` checks push down into Loki while the `structured_metadata.trace_id` check runs locally in Tenzir:

```tql
from_loki "https://loki.example.com",
  query=r#"{app="api-gateway"}"#,
  headers={Authorization: "Bearer " + secret("loki-token")}
where labels.env == "prod" and "502 Bad Gateway" in line
where structured_metadata.trace_id == "4bf92f3577b34da6a3ce929d0e0e4736"
select timestamp, labels, line, structured_metadata
```

### Stream new logs continuously in live mode

Poll Loki every two seconds with a ten-second arrival-lateness buffer and emit parsed JSON error logs as they arrive:

```tql
from_loki "https://loki.example.com",
  tenant="prod-eu",
  live=true,
  poll_interval=2s,
  delay=10s,
  headers={Authorization: "Bearer " + secret("loki-token")}
where labels.app == "checkout" and "timeout" in line
parsed = line.parse_json()
select timestamp, labels.app, parsed.request_id, parsed.message
```

### Run LogQL metric range and instant queries

Compute five-minute error rates over a six-hour window using a metric range query:

```tql
from_loki "https://loki.example.com",
  query=r#"sum(rate({app="nginx", env="prod"} |= "error" [5m])) by (instance)"#,
  start=2026-11-01T00:00:00Z,
  end=2026-11-01T06:00:00Z,
  step=5m,
  headers={Authorization: "Bearer " + secret("loki-token")}
where value > 1.0
sort -value
```

Evaluate a LogQL metric expression at a single point in time using `time`:

```tql
from_loki "https://loki.example.com",
  query=r#"sum(count_over_time({app="nginx"}[1h])) by (level)"#,
  time=2026-11-01T12:00:00Z,
  headers={Authorization: "Bearer " + secret("loki-token")}
```

### Query multiple tenants in one federated request

Pass a list to `tenant` to query multiple Loki tenants in one request and inspect each row’s `tenant` field:

```tql
from_loki "https://loki.example.com",
  tenant=["team-a", "team-b"],
  direction="backward",
  headers={Authorization: "Bearer " + secret("loki-token")}
where labels.env == "prod" and "panic" in line
select timestamp, tenant, labels.app, line
head 50
```

## See also

* [`from_loki_storage`](from_loki_storage.md)
* [`to_loki`](to_loki.md)
* [Grafana Loki](https://tenzir.com/product/integrations/grafana-loki.md)
* [LogQL](../optimizations/logql.md)
* [Push queries to data stores](../../guides/search/push-queries-to-data-stores.md)
* [Transpilation](../../explanations/transpilation.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
