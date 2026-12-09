---
title: "from_clickhouse"
canonical: https://tenzir.com/docs/reference/operators/from_clickhouse
source: https://tenzir.com/docs/reference/operators/from_clickhouse.md
section: "Docs"
---

# from_clickhouse

> Fetches data from a ClickHouse server.

Fetches data from a ClickHouse server.

```tql
from_clickhouse [table=string, sql=string,
                 uri=string, host=string, port=int, user=string, password=string,
                 tls=bool|record, pushdown=bool]
```

## Description

The [`from_clickhouse`](from_clickhouse.md) operator issues a query to a ClickHouse server. You can either provide a `table` to read or an `sql` query.

### `uri = string (optional)`

A ClickHouse connection URI in the format:

```text
clickhouse://[user[:password]@]host[:port][/database]
```

When present, the URI supplies the connection endpoint and optionally the current database.

Use `tls` separately to control TLS.

Use either `uri` or the explicit connection arguments `host`, `port`, `user`, and `password`.

### `table = string`

The table to read from.

You can qualify the table as `<database>.<table>`. If you omit the database, ClickHouse uses the current database selected by the URI or server defaults.

Use this mode when you want to read a table and preserve named tuple fields from the table schema. Tenzir pushes filters, field selections, and limits from the rest of the pipeline into the query it sends; see [Optimizations](from_clickhouse.md#optimizations).

If the table has a [catch-all column](from_clickhouse.md#catch-all-tables), the operator returns the events that [`to_clickhouse`](to_clickhouse.md) wrote instead of the raw columns.

Note

By default, ClickHouse omits `ALIAS` and `MATERIALIZED` columns from `SELECT *`, so the `table` option does not include them. To read them, use `sql` with an explicit column list.

Use exactly one of `table` or `sql`.

### `sql = string`

A custom SQL query to execute.

Use this mode when you need SQL features that `table` mode does not express, such as sorting, joins, aggregations, or casts. Tenzir sends the query as is and does not rewrite it.

For metadata queries such as `SHOW TABLES`, `DESCRIBE TABLE`, or queries against `system.tables` and `system.columns`, use `sql`.

Use exactly one of `table` or `sql`.

### `host = string (optional)`

The hostname for the ClickHouse server.

Defaults to `"localhost"`.

Mutually exclusive with `uri`.

### `port = int (optional)`

The port for the ClickHouse server.

Defaults to `9000` without TLS and `9440` with TLS.

Mutually exclusive with `uri`.

### `user = string (optional)`

The user to use for authentication.

Defaults to `"default"`.

Mutually exclusive with `uri`.

### `password = string (optional)`

The password for the given user.

Defaults to `""`.

Mutually exclusive with `uri`.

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

### `pushdown = bool (optional)`

Whether ClickHouse takes over the operators that follow the operator in table mode. With `pushdown=false`, they stay in the pipeline and run with TQL semantics. See [Optimizations](from_clickhouse.md#optimizations).

Defaults to `true`.

## Catch-all tables

When you read a table with a [catch-all column](https://tenzir.com/product/integrations/clickhouse.md#catch-all-columns) in `table` mode, the operator reverses how [`to_clickhouse`](to_clickhouse.md) split each event across the columns:

* The fields of the catch-all column move back to the top level of the event, and the catch-all column itself disappears.
* A column with a dotted name, such as `src_endpoint.ip`, becomes the nested field at that path and merges with the other fields of `src_endpoint`.
* Other `JSON` columns become records again.

If a column and the catch-all hold a value at the same path, the column wins. Tenzir infers the types of JSON values like [`parse_json`](../functions/parse_json.md) does, so IP addresses, subnets, timestamps, and durations come back with their types. Literal dotted keys such as `"a.b"` stay apart from nested fields such as `a.b`.

Some differences from the original events remain:

* ClickHouse sorts the keys of JSON values, so fields from the catch-all keep neither their original order nor their position relative to other columns.
* Blobs in the catch-all come back as Base64 strings.
* A non-nullable column receives its default value for an event without the field, such as `0`, `""`, or `{}`, and the event comes back with that value.

If a column is added after the operator reads the table schema but before a query with pushed filters starts, the query can fail to avoid filtering against an outdated field layout. Retry the query to use the updated schema.

The `sql` mode and tables without a catch-all column return the columns as they are.

## Types

Tenzir maps ClickHouse types to Tenzir types as follows:

| ClickHouse                                        | Tenzir      | Comment                                                                                                                                       |
| ------------------------------------------------- | ----------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| `Bool`                                            | `bool`      |                                                                                                                                               |
| `Int8`, `Int16`, `Int32`, `Int64`                 | `int64`     |                                                                                                                                               |
| `UInt8`, `UInt16`, `UInt32`, `UInt64`             | `uint64`    |                                                                                                                                               |
| `Int128`, `UInt128`                               | `string`    | Emitted as integer text to preserve precision.                                                                                                |
| `Time`, `Time64`                                  | `duration`  |                                                                                                                                               |
| `LowCardinality(T)`                               | Same as `T` | Dictionary encoding does not change the resulting type.                                                                                       |
| `Float32`, `Float64`                              | `double`    |                                                                                                                                               |
| `String`, `FixedString(N)`                        | `string`    |                                                                                                                                               |
| `JSON`                                            | `string`    | Emitted as one-line JSON text, except in [catch-all tables](from_clickhouse.md#catch-all-tables). |
| `UUID`                                            | `string`    | Emitted as canonical UUID text.                                                                                                               |
| `Enum8`, `Enum16`                                 | `string`    | Emitted as the enum label.                                                                                                                    |
| `Decimal`, `Decimal32`, `Decimal64`, `Decimal128` | `string`    | Emitted as decimal text to preserve precision.                                                                                                |
| `Date`, `Date32`, `DateTime`, `DateTime64`        | `time`      |                                                                                                                                               |
| `IPv4`, `IPv6`                                    | `ip`        |                                                                                                                                               |
| `Tuple(...)`                                      | `record`    |                                                                                                                                               |
| `Array(T)`                                        | `list<T>`   |                                                                                                                                               |
| `Array(UInt8)`                                    | `blob`      |                                                                                                                                               |
| `Nullable(T)`                                     | `T`         | Null values stay null.                                                                                                                        |
| `Map(K, V)`                                       | `record`    | One field per key; see below.                                                                                                                 |

Date and timestamp values outside Tenzir’s nanosecond timestamp range become null with a warning.

JSON in [tables with a catch-all](https://tenzir.com/product/integrations/clickhouse.md#preserve-dotted-json-keys) is written with `json_type_escape_dots_in_keys=1`. The `table` form enables this setting for such tables to restore literal dotted keys. With `sql`, add `SETTINGS json_type_escape_dots_in_keys=1` to your query. Otherwise, ClickHouse returns escaped keys such as `"a%2Eb"`.

A `Map(K, V)` becomes a record with one field per key, named by the key’s text, such as `200` for a `UInt16` key. The values convert like a column of type `V`. Rows can have different keys, an empty map becomes an empty record, and if a key repeats, the last value wins. Filters on map fields aren’t pushed down to ClickHouse, and since rows may lack a key, use `?` to access map fields, as in `where attributes.status? == "ok"`.

The operator drops columns of other unsupported types, such as geo types, with a warning. Cast them in `sql` or omit them from the query result.

## Optimizations

When the operator reads a table, it hands ClickHouse the operators that follow it, as far as ClickHouse can spell them: [`where`](where.md), [`select`](select.md), [`drop`](drop.md), [`summarize`](summarize.md) with `count`, `min`, and `max`, including [`top`](top.md) and [`rare`](rare.md), [`sort`](sort.md), and [`head`](head.md). Those operators leave the pipeline and run with ClickHouse’s semantics, which can differ from TQL. For example, ClickHouse fails a comparison of an `Int64` column with a string. When the pipeline runs, the operator binds every field that ClickHouse uses to a column of the table, and fails before running a query if it cannot. Use `pushdown=false` to keep every operator in the pipeline. The page on [ClickHouse optimizations](../optimizations/clickhouse.md) describes which operators ClickHouse takes over and how its semantics differ, and the [optimizations overview](../optimizations.md) explains how Tenzir optimizes pipelines in general.

In a [catch-all table](from_clickhouse.md#catch-all-tables), ClickHouse computes filters, sorts, and limits on columns and on fields in the catch-all, such as `src_endpoint.port` or `metadata.product.name`. A [`select`](select.md), [`drop`](drop.md), or [`summarize`](summarize.md) needs the rebuilt events, so the pipeline fails with a hint to use `pushdown=false`, which runs them in Tenzir. The [ClickHouse optimizations](../optimizations/clickhouse.md#catch-all-tables) page lists the details.

## Examples

### Read all rows from a table

```tql
from_clickhouse table="events", tls=false
```

### Use a connection URI

```tql
from_clickhouse uri="clickhouse://default:secret@clickhouse.example.com:9000/security",
                table="events",
                tls=false
```

### Filter and select on the server

```tql
from_clickhouse table="events", tls=false
where severity >= 3 and source == "fw"
select time, message
head 50
```

ClickHouse evaluates the filter, returns only `time` and `message`, and stops after 50 matching rows.

### Summarize on the server

```tql
from_clickhouse table="events", tls=false
where severity >= 3
summarize source, alerts=count(), last=max(time)
```

ClickHouse filters and groups the rows and returns one row per source.

### Keep the top groups on the server

```tql
from_clickhouse table="events", host="clickhouse.example.com", tls=false
where severity >= 3
summarize src_ip, events=count()
where events >= 10
sort -events, src_ip
head 20
```

ClickHouse also takes over the `where`, `sort`, and `head` after the summary, runs them with its own semantics, and returns at most 20 groups. If the limits of the session, such as `max_result_rows` with `result_overflow_mode='break'`, would truncate an aggregated query, the query fails instead of returning a partial result.

### Read events from a catch-all table

```tql
from_clickhouse table="security.events", tls=false
where metadata.product.name == "Demo"
```

The fields of the catch-all column, such as `metadata`, are part of each event again, so you can filter on them directly.

### Run a custom SQL query

```tql
from_clickhouse sql="SELECT * FROM events WHERE severity >= 3 ORDER BY time DESC",
                tls=false
```

### List tables in the current database

```tql
from_clickhouse sql="SHOW TABLES", tls=false
```

### Show the columns for a table

```tql
from_clickhouse sql="DESCRIBE TABLE events", tls=false
```

## See Also

* [`to_clickhouse`](to_clickhouse.md)
* [Read from data stores](../../guides/collect/read-from-data-stores.md)
* [ClickHouse](https://tenzir.com/product/integrations/clickhouse.md)
* [nano](https://tenzir.com/product/integrations/nano.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
