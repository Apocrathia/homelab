---
title: "from_loki_storage"
canonical: https://tenzir.com/docs/reference/operators/from_loki_storage
source: https://tenzir.com/docs/reference/operators/from_loki_storage.md
section: "Docs"
---

# from_loki_storage

> Reads Grafana Loki 4 archives directly from object storage or local filesystems without running a Loki server.

Reads Grafana Loki 4 archives directly from object storage or local filesystems without running a Loki server.

```tql
from_loki_storage url:string,
  [query=string, tenant=string|list<string>, start=time, end=time,
   pushdown=bool, mode=string, deletes=string, deduplicate=bool,
   verify_checksums=bool, index_cache=string,
   aws_iam=record, anonymous=bool, account_key=secret, azure_auth=record]
```

## Description

The `from_loki_storage` operator reads Grafana Loki 4 archives directly from object storage (`s3://`, `gs://`, `az://`, `abfs://`, `abfss://`, and Azure HTTPS endpoints) or local filesystems (`file://`, local directories, or a single carved chunk file) without running a Loki server. Access is strictly read-only: the operator never writes, modifies, or deletes objects in the archive. To query or stream a live Loki server over HTTP instead, use [`from_loki`](from_loki.md).

The reader decodes TSDB v2 to v4 indexes (including gzip-compressed `.tsdb.gz` files), reads MemChunk v1 to v4 objects across all Loki compression codecs (all nine wire IDs, including `none`, `gzip`, `lz4`, `snappy`, `flate`, and `zstd`) with v4 structured metadata and CRC32C verification, deduplicates replicated chunks, and falls back to direct chunk scanning when no `index/` directory is present.

The operator also reads Loki 4 delete-request stores in both SQLite (`delete_requests.sqlite.gz`) and BoltDB (`delete_requests.gz`) formats so you can enforce deletions, annotate matching log lines, or inspect the delete requests themselves.

### `url: string`

The archive root URL, local directory path, or path to a single chunk file.

The URL is resolved as a [secret](../../explanations/secrets.md), so you can pass a secret expression when credentials are embedded in the URI. Supported schemes include:

* Amazon S3 and S3-compatible stores: `s3://bucket[/prefix]`
* Google Cloud Storage: `gs://bucket[/prefix]`
* Azure Blob Storage and Data Lake Storage Gen2: `az://...`, `abfs://...`, `abfss://...`, `https://<account>.blob.core.windows.net/...`, and `https://<account>.dfs.core.windows.net/...`
* Local filesystem: `file:///path/to/archive`, a local directory path, or a single chunk file

### `query = string (optional)`

A LogQL stream selector that filters streams before reading chunks, for example `r#"{env="prod", app=~"nginx|envoy"}"#`.

Only stream selectors (`=`, `!=`, `=~`, `!~`) are accepted here. Use downstream TQL [`where`](where.md) predicates for line filtering.

Only valid when `mode` is `"logs"`.

### `tenant = string | list<string> (optional)`

Restricts reading to one tenant ID or a list of tenant IDs. When omitted, the operator reads every tenant present in the archive.

Tenant IDs follow Loki’s tenant-ID rules (1 to 150 bytes of ASCII letters, digits, or `!-_.*'()`, rejecting empty strings, `.`, and `..`, matching [`to_loki`](to_loki.md)).

### `start = time (optional)`

Inclusive lower bound of the half-open time interval `[start, end)`, matching Loki `query_range` semantics.

In `mode="logs"`, bounds both period discovery and decoded entries. In `mode="delete_requests"` and `mode="inventory"`, keeps records whose time range overlaps `[start, end)`.

### `end = time (optional)`

Exclusive upper bound of the half-open time interval `[start, end)`, matching Loki `query_range` semantics. Must not be earlier than `start`.

### `pushdown = bool (optional)`

Controls whether downstream [`where`](where.md) filters and [`head`](head.md) limits optimize archive reads. See [Optimizations](from_loki_storage.md#optimizations).

Defaults to `true`.

### `mode = string (optional)`

Selects what the operator emits:

* `"logs"`: decodes and emits log lines (`tenzir.loki`).
* `"delete_requests"`: emits Loki delete requests stored in the archive (`tenzir.loki.delete_request`).
* `"inventory"`: summarizes discovered periods, tenants, index files, series, chunks, byte sizes, and overlapping delete-request counts without decoding chunk payloads (`tenzir.loki.inventory`).

Defaults to `"logs"`.

### `deletes = string (optional)`

Controls how Loki delete requests affect emitted log lines:

* `"apply"`: hides log lines covered by pending or processed delete requests. Fails closed with an error if the archive’s delete-request store is unreadable, uses WAL-mode SQLite, or contains unsupported LogQL pipeline stages so deleted records cannot silently leak. Reading a standalone single chunk file has no delete-request store and requires `deletes="ignore"`.
* `"annotate"`: keeps every log line and adds the `deleted_by` field with the list of matching delete requests (or `null` when none match).
* `"ignore"`: skips reading delete-request stores and omits `deleted_by`.

Only valid when `mode` is `"logs"`. Defaults to `"apply"`.

### `deduplicate = bool (optional)`

Deduplicates replicated log entries across overlapping chunks within the same stream.

Only valid when `mode` is `"logs"`. Defaults to `true`.

### `verify_checksums = bool (optional)`

Verifies CRC32C checksums on TSDB index files and MemChunk objects. Set to `false` when recovering data from damaged or partially carved chunks.

Defaults to `true`.

### `index_cache = string (optional)`

A local directory path for caching downloaded TSDB index files across runs. Must not be empty when specified.

### `aws_iam = record (optional)`

Configures explicit AWS credentials or IAM role assumption. If not specified, the operator uses the AWS SDK’s default credential chain.

```tql
{
  region: string,            // AWS region for API requests.
  access_key_id: string,     // AWS access key ID.
  secret_access_key: string, // AWS secret access key.
  session_token: string,     // session token for temporary credentials.
  assume_role: string,       // ARN of IAM role to assume.
  session_name: string,      // session name for role assumption.
  external_id: string,       // external ID for role assumption.
  web_identity: record,      // OIDC web identity token configuration.
}
```

See [AWS Authentication](../aws-authentication.md) for a description of every field, the default credential chain, web identity configuration, and local authentication with the AWS CLI.

### `anonymous = bool (optional)`

Uses unsigned requests for public S3 buckets without credentials.

Cannot be combined with `aws_iam`. Defaults to `false`.

### `account_key = secret (optional)`

Account key for authenticating with Azure Blob Storage. Resolved as a [secret](../../explanations/secrets.md).

Cannot be combined with `azure_auth`.

### `azure_auth = record (optional)`

Microsoft Entra ID credentials for Azure Blob Storage, either an application client secret or a federated OIDC token. Our [Azure Authentication](../azure-authentication.md) reference describes every field.

Cannot be combined with `account_key`.

## Output schemas

### `mode="logs"` (`tenzir.loki`)

Each emitted event represents one log entry:

| Field                 | Type           | Description                                                                                                                                                                                                                      |
| --------------------- | -------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `timestamp`           | `time`         | Nanosecond-precision log entry timestamp.                                                                                                                                                                                        |
| `labels`              | `record`       | Stream label key-value pairs as strings.                                                                                                                                                                                         |
| `line`                | `string`       | Raw log line text.                                                                                                                                                                                                               |
| `structured_metadata` | `record`       | Loki v4 structured metadata key-value pairs, or `null` when empty.                                                                                                                                                               |
| `tenant`              | `string`       | Tenant ID from the chunk or index.                                                                                                                                                                                               |
| `chunk`               | `record`       | Source chunk metadata: `key`, `fingerprint`, `from`, `through`, `checksum`, `version`, and `codec`.                                                                                                                              |
| `deleted_by`          | `list<record>` | Only emitted when `deletes="annotate"`. List of matching delete requests (`request_id`, `query`, `start`, `end`, `status`, `created_at`, `exact`), or `null` when none match. Omitted when `deletes` is `"apply"` or `"ignore"`. |

### `mode="delete_requests"` (`tenzir.loki.delete_request`)

Each emitted event represents one delete request recorded in the archive:

| Field        | Type     | Description                                                                                   |
| ------------ | -------- | --------------------------------------------------------------------------------------------- |
| `request_id` | `string` | Loki delete request identifier.                                                               |
| `tenant`     | `string` | Target tenant ID.                                                                             |
| `query`      | `string` | LogQL selector or filter query of the delete request.                                         |
| `start`      | `time`   | Inclusive start timestamp of the deletion window.                                             |
| `end`        | `time`   | End timestamp of the deletion window.                                                         |
| `status`     | `string` | Recorded delete request status (for example `"processed"` or `"received"`).                   |
| `created_at` | `time`   | Timestamp when the delete request was created.                                                |
| `exact`      | `bool`   | Whether the delete request could be evaluated exactly without unsupported line-filter stages. |

### `mode="inventory"` (`tenzir.loki.inventory`)

Each emitted event summarizes one `(tenant, period)` slice of the archive:

| Field                | Type     | Description                                                                                 |
| -------------------- | -------- | ------------------------------------------------------------------------------------------- |
| `tenant`             | `string` | Tenant ID.                                                                                  |
| `period`             | `string` | TSDB period directory name, or `null` for indexless scans.                                  |
| `from`               | `time`   | Earliest chunk start timestamp in the slice.                                                |
| `through`            | `time`   | Latest chunk end timestamp in the slice.                                                    |
| `index_files`        | `int`    | Number of TSDB index files in the slice.                                                    |
| `series`             | `int`    | Distinct stream count, or `null` in indexless mode.                                         |
| `chunks`             | `int`    | Number of chunks in the slice.                                                              |
| `entries`            | `int`    | Entry count when available from index metadata, otherwise `null`.                           |
| `uncompressed_bytes` | `int`    | Uncompressed size in bytes when available, otherwise `null`.                                |
| `compressed_bytes`   | `int`    | Compressed size in bytes when available, otherwise `null`.                                  |
| `delete_requests`    | `int`    | Number of delete requests for the tenant overlapping this slice’s `[from, through)` window. |

## Optimizations

When `mode` is `"logs"` and `pushdown` is `true` (the default), `from_loki_storage` absorbs leading [`where`](where.md) predicates and an optional trailing [`head`](head.md) limit into the reader, and uses downstream column projections to skip building unused fields. Unlike remote SQL or SPL backends, `from_loki_storage` still evaluates residual TQL predicates locally on decoded batches, so exact TQL semantics are always preserved.

The reader extracts pruning constraints from downstream `where` predicates on these fields:

* **`timestamp`**: comparisons with `==`, `<`, `<=`, `>`, `>=`, `not`, `and`, and `or` (when both branches bound the same side) prune TSDB periods, chunk time ranges, and decoded entries.
* **`tenant`**: comparisons with `==`, `!=`, `in`, `not`, and `or` (when both branches restrict tenants) limit which tenant partitions and chunks are scanned.
* **`labels.<k>` and `labels["<k>"]`**: comparisons with `==`, `!=`, `in`, `not`, and `match_regex` (including `case_insensitive=true`) push down into TSDB posting lookups and chunk pruning. Reserved Loki labels starting with `__` and comparisons against empty strings (`== ""`, `!= ""`) stay local to preserve TQL `null` semantics for absent labels.

Additional optimizations:

* **Limit (`head`)**: stops scanning and decoding as soon as enough matching rows are emitted, and reduces chunk prefetch concurrency to a single chunk in flight for small limits (64 or fewer rows).
* **Column projection (`select`, `drop`)**: constructs only the top-level fields referenced by downstream operators and filters.

Set `pushdown=false` to keep all downstream `where` and `head` operators outside `from_loki_storage`. Pushdown is automatically declined when `mode` is `"delete_requests"` or `"inventory"`.

To inspect which stages `from_loki_storage` absorbs for a pipeline, run `tenzir --dump-opt-ir` as described in our explanation of [inspecting a transpiled pipeline](../../explanations/transpilation.md#inspect-a-transpiled-pipeline):

```sh
tenzir --dump-opt-ir '
  from_loki_storage "s3://loki-archive", deletes="ignore"
  where tenant == "team-a" and labels.app == "nginx"
  head 5
'
```

## Examples

### Query a production S3 archive with filter pushdown

Read error logs for a specific service and tenant during a one-hour window. The `where` predicates push down into TSDB period and posting lookups, and `head` stops chunk fetching after 100 matching lines:

```tql
from_loki_storage "s3://loki-prod-archive",
  index_cache="/var/cache/tenzir/loki-tsdb"
where timestamp >= 2026-11-01T10:00:00Z and timestamp < 2026-11-01T11:00:00Z
where tenant == "prod-eu" and labels.app == "api-gateway"
where line.contains("502 Bad Gateway")
select timestamp, labels, line, structured_metadata
head 100
```

### Inspect archive inventory before a large search

Summarize every tenant and period in an archive without downloading or decoding any chunk payloads:

```tql
from_loki_storage "s3://loki-prod-archive", mode="inventory"
sort tenant, period
```

### Audit delete requests and keep forensic evidence

Inspect all recorded delete requests for a tenant:

```tql
from_loki_storage "s3://loki-prod-archive",
  mode="delete_requests",
  tenant="prod-eu"
```

Read logs while flagging entries covered by a delete request instead of hiding them, which is useful during incident response and compliance audits:

```tql
from_loki_storage "s3://loki-prod-archive",
  query=r#"{env="prod"}"#,
  start=2026-11-01T00:00:00Z,
  deletes="annotate"
where deleted_by != null
select timestamp, tenant, labels, line, deleted_by
```

By default (`deletes="apply"`), matching lines are hidden and the operator fails closed if the delete-request store cannot be verified.

### Read a single carved chunk file during DFIR

Decode an isolated Loki chunk file extracted from a disk image or snapshot without an index or delete-request store:

```tql
from_loki_storage "/cases/ir-2026-041/carved-chunk",
  deletes="ignore",
  verify_checksums=false
select timestamp, tenant, labels, line
```

## See also

* [`from_loki`](from_loki.md)
* [`to_loki`](to_loki.md)
* [Grafana Loki](https://tenzir.com/product/integrations/grafana-loki.md)
* [Query open archives in place](../../guides/search/query-open-archives-in-place.md)
* [Read from data stores](../../guides/collect/read-from-data-stores.md)
* [Transpilation](../../explanations/transpilation.md)

Stability: Evolving. Ready to use. Its interface may change or go away in any release, and the changelog announces each change.
