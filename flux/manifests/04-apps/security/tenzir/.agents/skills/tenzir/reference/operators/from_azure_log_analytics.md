---
title: "from_azure_log_analytics"
canonical: https://tenzir.com/docs/reference/operators/from_azure_log_analytics
source: https://tenzir.com/docs/reference/operators/from_azure_log_analytics.md
section: "Docs"
---

# from_azure_log_analytics

> Runs a KQL query against an Azure Log Analytics workspace and reads its results.

Runs a KQL query against an Azure Log Analytics workspace and reads its results.

```tql
from_azure_log_analytics query:string, workspace_id=string|secret,
  azure_auth=record, [start=time, end=time, timeout=duration, tls=bool|record,
  pushdown=bool]
```

## Description

The `from_azure_log_analytics` operator is a finite source that queries the [Azure Monitor Logs Query API](https://learn.microsoft.com/en-us/rest/api/logsquery/query/execute). It sends your Kusto Query Language (KQL) string, with [appended stages](from_azure_log_analytics.md#optimizations) for downstream operators, to `https://api.loganalytics.azure.com/v1/workspaces/{workspace_id}/query` and emits the returned rows as events. It doesn’t normalize the events to OCSF or ASIM.

Use this operator to read data already stored in a Log Analytics workspace, including tables used by Microsoft Sentinel. Unlike [`to_azure_log_analytics`](to_azure_log_analytics.md), it needs a workspace ID rather than a data collection endpoint, data collection rule, or ingestion stream. Ingestion transformations, delays, and retention mean that reading a table doesn’t necessarily reproduce the original uploaded events. For native Microsoft Defender advanced hunting without workspace targeting, use [`from_microsoft_defender`](from_microsoft_defender.md).

Each result table produces separate event batches with the schema name `azure_log_analytics.<result-table-name>`, typically `azure_log_analytics.PrimaryResult`. A query with several tabular statements returns a table for each, all named `PrimaryResult`, and the operator emits them in order. The result-table name is not necessarily the name of the stored table queried by KQL. The operator doesn’t inject metadata fields into your events. Documented query statistics and visualization metadata aren’t emitted as events.

### Errors and limits

The operator validates the entire response before emitting any rows. Empty results, including `204 No Content`, succeed without events. Invalid JSON, invalid column descriptions, incompatible values, and service errors fail the pipeline. An HTTP `200` response containing a `PartialError` other than a truncation, such as an overflow or a query that exceeds its memory budget, also fails, because the rows may be wrong and not just short. Diagnostics omit response bodies, credentials, and result values, and include a safe service request ID when available.

The operator retries throttling and transient HTTP failures with a bounded retry budget and honors `Retry-After`. It checks token freshness before every attempt, including after a retry delay. Permanent query and authorization errors aren’t retried. Retries reuse the original query and explicit time range, but relative KQL expressions such as `ago()` are evaluated by Azure on each attempt.

The operator also bounds response buffering to 128 MiB, accepts at most 64 result tables and 1,024 columns per table, and applies a decoded-value budget of 2,097,152 nodes across scalar and nested values. Deeply nested dynamic values are rejected. A response that exceeds a local limit fails rather than emitting a prefix.

There is no pagination, automatic time-window splitting, live polling, or durable cursor. Restarting the pipeline, including restoration from an executor snapshot, reruns the query and can replay events. A successful query isn’t a guarantee of complete historical extraction: availability depends on retention, table access, ingestion delay, and the query itself. Bound large queries with time predicates and projections. Splitting arbitrary KQL queries can change the meaning of aggregations, joins, and global limits.

### Result limits

Azure [documents query API limits](https://learn.microsoft.com/en-us/azure/azure-monitor/fundamentals/service-limits#query-api) of 500,000 rows and 64 MiB of data per query by default. When a result exceeds either limit, Log Analytics truncates it and reports a partial error. The operator then emits the rows that it received and warns that the result is incomplete. To get the complete result, narrow the query or its time range, return fewer columns, or limit or aggregate rows in the query, for example with `take` or `summarize`.

Other partial errors still fail the pipeline, and so do responses larger than 128 MiB.

Operators that Log Analytics takes over run before it applies these limits, so a [`head`](head.md), [`where`](where.md), [`select`](select.md), or [`summarize`](summarize.md) shrinks the result before truncation, whereas with `pushdown=false` they only see the truncated rows. See [Optimizations](from_azure_log_analytics.md#optimizations).

### Result types

Column names and capitalization are preserved. The Azure column descriptions, not inference from string contents, control conversion:

| Azure type       | Tenzir type                                                      |
| ---------------- | ---------------------------------------------------------------- |
| `bool`           | `bool`                                                           |
| `int`, `long`    | `int64`                                                          |
| `real`           | `double`                                                         |
| `datetime`       | `time`                                                           |
| `timespan`       | `duration`                                                       |
| `string`, `guid` | `string`                                                         |
| `decimal`        | Exact string representation, without conversion through `double` |
| `dynamic`        | Records, lists, or scalar values according to the JSON value     |

Nulls remain null, and all-null fixed-type columns retain their declared type. KQL strings have no null value and arrive as empty strings. Integer values must fit their declared signed 32-bit or 64-bit type. Log Analytics sends `long` values in double precision, so values beyond 2^53 arrive rounded, which Tenzir can’t undo. Values within 512 of either end of the range round to ±2^63 and become the largest or smallest signed 64-bit integer. Floating-point values must be finite. Numbers and booleans encoded as strings are accepted only in their corresponding numeric or boolean columns. Ordinary string columns stay strings even when they look like timestamps, IP addresses, or numbers.

KQL timespans use `[-][days.]hh:mm:ss[.fraction]`; values must fit Tenzir’s nanosecond-resolution duration range. Decimal values retain their exact textual representation, whether Azure encodes them as JSON numbers or strings.

Log Analytics sends dynamic numbers, records, and lists as JSON text in a string, booleans and null as JSON values, and strings as they are. The operator decodes a dynamic string that holds the JSON text of a number, a record, or a list, and keeps every other string, such as `"true"`, `"null"`, or `"\"42\""`, as a string. Log Analytics sends the dynamic number `42` and the dynamic string `"42"` alike, so both arrive as the number `42`; the same holds for a record and a string that holds its JSON text. Nested strings don’t undergo additional inference. Heterogeneous lists keep each element with its own type, so a list can mix strings, numbers, and records. Duplicate object keys and out-of-range dynamic integers are rejected.

### `query: string`

The required, nonempty KQL query. You can select tables, filter events, join, aggregate, and project computed columns. The operator keeps your query text as is and only appends stages after it, as [Optimizations](from_azure_log_analytics.md#optimizations) describes.

### `workspace_id = string | secret`

The required Log Analytics workspace GUID, available in the workspace’s **Properties** page in the Azure portal. This isn’t an Azure resource ID, tenant ID, DCR ID, or workspace name.

### `azure_auth = record`

Required Microsoft Entra application credentials:

| Field           | Type                 | Description                                         |
| --------------- | -------------------- | --------------------------------------------------- |
| `tenant_id`     | `string` or `secret` | Tenant ID or domain. Required.                      |
| `client_id`     | `string` or `secret` | Application client ID. Required.                    |
| `client_secret` | `string` or `secret` | Application client secret. Required.                |
| `scope`         | `string` or `secret` | Defaults to `https://api.loganalytics.io/.default`. |
| `authority`     | `string` or `secret` | Defaults to `https://login.microsoftonline.com`.    |

The endpoint targets Azure public cloud. The token audience retains the `api.loganalytics.io` hostname even though requests use `api.loganalytics.azure.com`. It differs from the ingestion API’s `https://monitor.azure.com/.default` scope.

Follow Microsoft’s [API authentication instructions](https://learn.microsoft.com/en-us/azure/azure-monitor/logs/api/access-api) to register an application and grant it query access to your workspace. A workspace role such as **Log Analytics Reader** provides read access; a custom role can restrict the accessible tables. DCR ingestion permissions alone don’t grant workspace query access. The operator supports app-only client-secret authentication, not ambient credentials, delegated tokens, or `web_identity`.

### `start = time`, `end = time` (optional)

Specify both arguments or neither. The start must precede the end. The operator encodes them as a single ISO 8601 `timespan` interval and reuses it for retries. Azure applies this range in addition to time restrictions in your KQL query. The operator doesn’t inject a `TimeGenerated` predicate.

When omitted, the request doesn’t specify a time range and Azure queries all available data subject to the query’s own filters.

### `timeout = duration` (optional)

The server-side query timeout. Defaults to `3min`; must be positive and at most `10min`. The operator rounds up to whole seconds for the `Prefer: wait` header. The HTTP attempt timeout includes an additional 30 seconds for transport. Retry delays and additional attempts can make total execution take longer.

### `tls = bool | record` (optional)

TLS configuration for the query endpoint, following the standard Tenzir TLS options. HTTPS and certificate verification are enabled by default. Use a record to configure a custom trust store, for example with `cacert`.

The options also apply to token requests to the OAuth authority, except for `certfile` and `keyfile`: only the query endpoint receives the client certificate.

### `pushdown = bool` (optional)

Whether Log Analytics takes over the operators that follow the operator. With `pushdown=false`, they stay in the pipeline and run with TQL semantics, and the operator only appends a `project` of the fields that they read to your query. See [Optimizations](from_azure_log_analytics.md#optimizations).

Defaults to `true`.

## Optimizations

The operator hands Log Analytics the operators that follow it, as far as KQL can spell them, by appending stages to your query: [`where`](where.md), [`select`](select.md), [`drop`](drop.md), [`summarize`](summarize.md) with `count()`, `count(x)`, `min`, `max`, and `sum`, including [`top`](top.md) and [`rare`](rare.md), [`sort`](sort.md), and [`head`](head.md). Those operators leave the pipeline and run with KQL’s semantics, which can differ from TQL. For example, a field that your query doesn’t return fails the query, and strings are never `null`. The stages apply to the table that your query returns, and your query text stays as is. Without a [`select`](select.md) or [`summarize`](summarize.md), a final `project` keeps the fields that the pipeline reads, and a field that your query doesn’t return becomes `null`, also with `pushdown=false`. Use `pushdown=false` to keep every operator in the pipeline.

The operator never narrows the `start` and `end` window, and sends queries that use `render`, `fork`, `facet`, or a `set` statement, that have several tabular statements, or that end in `;` or `|`, unchanged. The page on [KQL optimizations](../optimizations/kql.md) describes which operators the service takes over and where KQL’s semantics differ.

## Examples

### Read security events for a bounded interval

```tql
from_azure_log_analytics "SecurityEvent | project TimeGenerated, Computer, EventID",
  workspace_id=secret("azure-workspace-id"),
  azure_auth={
    tenant_id: secret("azure-tenant-id"),
    client_id: secret("azure-client-id"),
    client_secret: secret("azure-client-secret"),
  },
  start=2026-01-01,
  end=2026-01-02
```

### Aggregate custom-table events

```tql
from_azure_log_analytics "MyLogs_CL | summarize Count=count() by Computer",
  workspace_id=secret("azure-workspace-id"),
  azure_auth={
    tenant_id: secret("azure-tenant-id"),
    client_id: secret("azure-client-id"),
    client_secret: secret("azure-client-secret"),
  },
  start=2026-01-01,
  end=2026-01-02,
  timeout=5min
```

## See also

* [Azure Log Analytics](https://tenzir.com/product/integrations/microsoft/azure-log-analytics.md)
* [Azure Authentication](../azure-authentication.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
